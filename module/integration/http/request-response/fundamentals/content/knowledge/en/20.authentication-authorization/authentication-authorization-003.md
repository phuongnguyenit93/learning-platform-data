# Basic authentication: representation and why transport protection is required

Suppose an application calls `GET /v1/reports/weekly` and the server requires a username and password before returning the report. A long-standing HTTP mechanism for this scenario is **Basic authentication** (*HTTP Basic*). The client places a string of the form `user-id:password` into the `Authorization` request header after converting it into bytes and encoding it in **Base64**:

```http
GET /v1/reports/weekly HTTP/1.1
Host: api.example.test
Authorization: Basic ZGVtbzpwYXNzMTIz
Accept: application/json

```

The value `ZGVtbzpwYXNzMTIz` above decodes to `demo:pass123`. This is **public training data**, not a real credential. Anyone who reads the header can recover the original string using the Base64 algorithm; **Base64 is not security encryption**.

Therefore, the critical question of this lesson is not just “how to build a Basic header,” but also **“how must the transport, server, proxy, logs, and client protect credentials?”**.

This lesson belongs to the **Authentication and Authorization** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. Following the module goals, we trace the HTTP request–response journey from URL, method, headers, status code, and body through HTTP versions, connections, caching, redirects, content negotiation, and transport errors. The direct focus is **Basic representation per RFC 7617, HTTP challenge mechanics, why TLS is required, and the limits of TLS**.

> **Remember first:** Basic sends a **reversible** representation of `user-id:password`. Properly verified HTTPS/TLS is an essential safeguard when transmitting credentials, but it does not replace permission checks, does not protect data already written to logs, and does not permit storing raw passwords on the server.

The `example.test` hostnames, account names, and passwords in this lesson are hypothetical examples.

## 1. Where does Basic sit in the HTTP authentication system?

HTTP defines a general **authentication framework**, described in RFC 9110. Within this framework, **authentication schemes** such as `Basic`, `Bearer`, or `Digest` define how clients represent and servers verify credentials.

| Concept | Meaning | With Basic |
|---|---|---|
| `Authorization` | Request header sending credentials for the target resource (*origin*) | `Authorization: Basic ...` |
| `auth-scheme` | Authentication mechanism name | `Basic` |
| `credentials` | Data portion formatted per the scheme | Base64 of the byte sequence `user-id:password` |
| `WWW-Authenticate` | Response header providing an authentication challenge | `Basic realm="reports"` |
| `401 Unauthorized` | Request lacks valid authentication information for the protected resource | Invites client to supply/update credentials |
| `403 Forbidden` | Server refuses to authorize the request | Credential may be valid, but lacks permission |
| `407 Proxy Authentication Required` | Proxy requires authentication | Uses `Proxy-Authenticate` and `Proxy-Authorization` |

**The `Authorization` header name does not mean “the client is authorized.”** It is simply where the client presents credentials under a supported scheme. The server still has to verify the credential and evaluate authorization for the specific method, resource, and context.

### 1.1. Authentication differs from authorization

Suppose:

```text
Request: GET /v1/orders/812
Authorization: Basic <BASE64_CREDENTIAL>

Server authenticates:
    user-id = alice
    password valid
    => principal = alice              (authentication PASS)

Server checks permissions:
    order 812 belongs to Bob in tenant B
    alice belongs to tenant A
    => deny                           (authorization FAIL)
```

In this situation, Basic authentication **succeeded**, yet the server must still deny access. Depending on the data disclosure policy, the response is typically `403` or `404` to avoid confirming the existence of a private resource.

### 1.2. Basic is an origin mechanism, not a full-application login system

Basic commonly appears when protecting a specific HTTP resource, a simple service, or a legacy integration environment. It does not inherently provide systems for:

- Account registration, password reset/change, or multi-factor authentication (MFA).
- Authorization by tenant, record, role, or action.
- Credential expiration like short-lived access tokens.
- Consistent logout UI across all browsers/HTTP clients.
- Session management or failed login rate-limiting.

Those capabilities are designed separately by the **identity system, application policies, and operational components**. Basic defines only how credentials are carried in a request and how it interacts with HTTP challenges.

## 2. Basic representation: from `user-id:password` to Authorization

RFC 7617 defines how Basic credentials are constructed. With an ASCII-only example:

```text
user-id        = demo
password       = pass123
combined       = demo:pass123
bytes          = 64 65 6d 6f 3a 70 61 73 73 31 32 33   (hexadecimal)
Base64         = ZGVtbzpwYXNzMTIz
HTTP header    = Authorization: Basic ZGVtbzpwYXNzMTIz
```

The process has **four steps**:

1. Obtain `user-id` and `password` per the authentication system.
2. Join with **a single separating colon**: `user-id + ":" + password`.
3. Convert the string to an **octet sequence** according to the encoding supported by the mechanism/challenge.
4. Base64-encode the byte sequence and place it after the `Basic` scheme name in the `Authorization` header.

Do not URL-encode before Base64 just because it is an HTTP request, and do not add JSON quotes to the credentials. Never append `?user=...&password=...` to the URL as a substitute for Authorization.

### 2.1. Base64 encodes representation, not secrecy

Base64 aims to turn byte data into characters safely transportable across text-oriented environments. It uses no secret key and has a public decoding algorithm.

```mermaid
flowchart LR
    A["user-id and password"] --> B["Concatenate user-id:password"]
    B --> C["Convert to bytes"]
    C --> D["Base64 encode"]
    D --> E["Authorization: Basic ..."]
    E -. "Anyone who sees the value can Base64 decode it" .-> F["Recover user-id:password"]
```

| Mechanism | Can `user-id:password` be recovered verbatim from the transmitted value alone? |
|---|---|
| Basic Base64 | **Yes**, if the credential string is observed |
| Transport encryption via TLS at connection layer | A network observer without the session keys cannot trivially decode it like Base64 |
| Server-side password hashing | Used to verify passwords without storing plaintext; not the content of a Basic header |

These three purposes are completely different. Never state that “Basic encrypts the password” in a security sense. The accurate phrasing is **Basic represents credentials using Base64**.

### 2.2. Verifying the encoding/decoding example

An illustrative command on a Unix shell:

```bash
# Hypothetical data, not a real password.
printf '%s' 'demo:pass123' | base64
# ZGVtbzpwYXNzMTIz

printf '%s' 'ZGVtbzpwYXNzMTIz' | base64 --decode
# demo:pass123
```

This command demonstrates that both the **forward and reverse** directions of Base64 are trivial. Never pass real passwords into commands that could be recorded in shell history, terminal logs, or transcripts.

### 2.3. Is the part after `Basic` an access token?

No. In Basic:

```http
Authorization: Basic ZGVtbzpwYXNzMTIz
```

the server interprets the credentials portion as a representation of **user-id and password** under the Basic scheme.

In Bearer:

```http
Authorization: Bearer <ACCESS_TOKEN>
```

the server interprets that portion as an **access token** issued per contract. An access token may be a JWT or an opaque token and is not equivalent to a username/password pair.

**Do not** use a single `decodeBase64AndSplitColon()` function for all schemes. You must identify the scheme and apply the appropriate parser/validator.

## 3. Colons and charset: where DIY Basic implementations break most easily

### 3.1. The first colon is the delimiter

Because `user-id:password` uses `:` as the boundary:

- `user-id` **must not contain a colon**.
- `password` **may contain colons**.
- The server splits at the **first colon**, rather than splitting everywhere and discarding trailing parts.

Example:

```text
user-id    = demo
password   = p:a:ss
user-pass  = demo:p:a:ss

Correct split:
    user-id  = demo
    password = p:a:ss
```

**Control characters** in user-id or password are invalid under Basic. When building middleware, handle invalid input via a secure rejection policy; do not invent custom header names or ad-hoc escaping schemes.

### 3.2. Why care about encoding?

With ASCII, converting `demo:pass123` to bytes is unambiguous. However, user-ids and passwords may contain Vietnamese characters, diacritics, or other Unicode characters. If client and server use different encodings, the same visual string becomes **different byte sequences**, causing Basic validation to fail.

RFC 7617 does not mandate a single fixed default charset for all legacy cases, though it requires an encoding compatible with US-ASCII. A Basic challenge can advertise:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="reports", charset="UTF-8"
Content-Length: 0

```

The `charset="UTF-8"` parameter in the **challenge** is a way to signal encoding policy; the client processes user-id/password under RFC 7617 UTF-8 rules, including **Unicode Normalization Form C (NFC)** where applicable. Do not arbitrarily inject `charset="UTF-8"` into `Authorization: Basic ...` as if it were part of the normal credential format.

Diagram example:

```text
Server:
    WWW-Authenticate: Basic realm="reports", charset="UTF-8"

Client:
    normalize/encode user-id:password in UTF-8 appropriately
    Base64-encode bytes
    Authorization: Basic <BASE64_DUOC_TAO>
```

### 3.3. When should Unicode characters be avoided in examples?

In foundational practice exercises, use ASCII pairs like `demo:pass123` so learners can verify Base64 independently of charset issues. When implementing real systems, if internationalized usernames/passwords are needed, verify compatibility across the HTTP client, identity store, and standard challenge; never silently strip diacritics to convert Unicode into ASCII.

## 4. Basic challenge–response: server challenges, client responds

Basic can operate as a standard HTTP authentication cycle:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Origin Server
    C->>S: GET /v1/reports/weekly (no Authorization yet)
    S-->>C: 401 + WWW-Authenticate: Basic realm="reports"
    Note over C: Obtain credentials securely
    C->>S: GET + Authorization: Basic <BASE64_CREDENTIAL>
    Note over S: Decode Basic + authenticate + check permissions
    S-->>C: 200 if allowed, or 401/403/404 depending on scenario
```

Steps:

1. Client requests a protected resource.
2. Server sees no valid credential and returns **`401 Unauthorized`**.
3. Response includes **`WWW-Authenticate`** with an appropriate Basic challenge, e.g., `realm="reports"`.
4. A Basic-capable client collects/prepares credentials and sends a **new request** with `Authorization: Basic ...`.
5. Server verifies credentials against the identity system and evaluates policy on the request/resource.
6. Server returns an HTTP response reflecting the outcome, not necessarily `200`.

### 4.1. Example initial request and response

```http
GET /v1/reports/weekly HTTP/1.1
Host: api.example.test
Accept: application/json

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="reports"
Cache-Control: no-store
Content-Length: 0

```

Here:

- `401` states that the request lacks valid credentials for this resource.
- `WWW-Authenticate` is a **response header**, not where passwords are sent.
- `Basic` is the challenged scheme.
- `realm="reports"` indicates the protection scope used by HTTP authentication, **not a reports role/permission**.
- `Content-Length: 0` means this response has no content.

**HTTP requires a 401 response to carry at least one appropriate WWW-Authenticate challenge.** If an API returns `401` without that header, it indicates an improperly implemented authentication framework.

### 4.2. Subsequent request carrying Basic credentials

```http
GET /v1/reports/weekly HTTP/1.1
Host: api.example.test
Authorization: Basic ZGVtbzpwYXNzMTIz
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Connection: close

{"week":"2026-W48","total":42}
```

The illustrative server accepts the dummy credential and permits the principal to read the report. Data is returned **only after proper authentication and authorization**; successfully Base64-decoding is never sufficient to return `200`.

### 4.3. Can Basic be sent before receiving a 401?

Yes. When a client already knows a resource uses Basic and holds valid credentials, it can send them preemptively:

```http
GET /v1/reports/weekly HTTP/1.1
Host: api.example.test
Authorization: Basic ZGVtbzpwYXNzMTIz

```

This saves one 401/challenge round-trip, but **increases security responsibility**: the client must ensure the origin, scheme, TLS, and credential scope are exact before sending.

Do not design an HTTP client that blindly attaches Basic credentials to **every URL or every redirect** merely because it used them previously with one endpoint.

### 4.4. Realm and protection space

In HTTP authentication, a **protection space** helps the client scope where credentials apply, considering scheme, URI, realm, and corresponding rules. `realm="reports"` is a server label used to partition protected resources, **not a database permission name**.

For example, the same origin could have:

```http
WWW-Authenticate: Basic realm="reports"
WWW-Authenticate: Basic realm="administration"
```

The two challenges here merely illustrate **two contexts**; do not assume having the same username/password automatically grants access to both. The client must restrict sending credentials to the right protection space, and the server still enforces permissions.

### 4.5. Multiple authentication schemes in one challenge

A server may provide options:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="legacy"
WWW-Authenticate: Bearer realm="api"
Content-Length: 0

```

The client should select a scheme aligned with policy (typically preferring more modern and secure mechanisms if supported), and never send **two conflicting Authorization values** in the same request. Challenge lists use syntax with commas and quoted-strings; avoid parsing `WWW-Authenticate` with a simple `split(",")`.

## 5. Distinguishing authentication and authorization outcomes via status codes

Assume the endpoint is protected by Basic:

| Scenario | Potentially appropriate status | What to understand |
|---|---|---|
| No credentials | **`401 Unauthorized`** | Server sends `WWW-Authenticate: Basic ...` |
| Broken Base64, missing delimiter, or invalid credential | Usually **`401`** per credential-handling rules | Do not disclose password-verification details |
| Wrong user-id/password | **`401`** | Client can correct credentials; do not retry infinitely |
| Valid credential, but role/scope denies action | **`403 Forbidden`** | Authentication may have succeeded; authorization was denied |
| Valid credential, but resource belongs to another tenant | **`403`** or **`404`** to conceal | Object-level permission check |
| Valid credential and read permitted | E.g., **`200 OK`** | Request succeeded at HTTP level; body per contract |
| Valid credential and update succeeded, no body needed | E.g., **`204 No Content`** | Do not parse JSON after 204 |
| Proxy requires proxy-specific credentials | **`407 Proxy Authentication Required`** | Do not confuse with origin 401 |
| TLS connection fails before any response | **No HTTP status** | Do not categorize as 401 or 500 |

### 5.1. 401 does not exclusively mean wrong password

`401 Unauthorized` has a historically confusing name. In the HTTP authentication framework, it states that the request **lacks or does not yet have valid authentication credentials**, without asserting that an account does not exist or that the user just typed a wrong password.

For instance, a server may return the same message for “unknown username,” “wrong password,” and “credential revoked” to limit **username enumeration**.

### 5.2. 403 after valid Basic authentication

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/insufficient-permission",
  "title": "Insufficient permission",
  "status": 403,
  "detail": "Not authorized to edit this report."
}
```

`application/problem+json` is a structured error format (RFC 9457). It **does not replace** the HTTP status; a client receiving `403` must know the request was denied even if it cannot parse JSON.

### 5.3. 404 to limit resource disclosure

A server can return `404 Not Found` when a principal is not permitted to know a resource exists. In multi-tenant systems, this policy avoids signaling “another tenant's report exists, and you lack permission.” However, this is **not a replacement for authorization**: the server must still verify permissions before returning any representation.

### 5.4. Gateway-generated responses

An API gateway, reverse proxy, or WAF can produce `401`/`403` **before the request ever reaches the origin**. If there is no trace in application logs, inspect gateway routing/authentication logs using request IDs and trust boundaries. A status code does not prove which component emitted the response.

## 6. Why must the transport be protected with HTTPS/TLS?

### 6.1. Unencrypted HTTP and easily observable Basic credentials

If sent:

```http
GET /v1/reports/weekly HTTP/1.1
Host: api.example.test
Authorization: Basic ZGVtbzpwYXNzMTIz

```

over plaintext HTTP, any party able to observe traffic along the path can read the header, decode Base64, and recover `demo:pass123`. If this is a real password reused across other services, the blast radius widens.

Key points to grasp:

- Base64 does not secure credentials.
- Plaintext HTTP does not provide proper confidentiality/integrity against on-path observers or tampering attackers.
- The same Basic credential may be resent by the client across multiple requests in a protection space, so **a single leak enables repeated reuse**.

### 6.2. What properties does TLS provide?

**HTTPS** is HTTP running over a TLS-protected connection with proper server verification rules. When the client validates TLS properly, TLS provides:

| Property | Meaning for Basic |
|---|---|
| **Confidentiality** | Network observers cannot trivially read HTTP headers/bodies containing Basic credentials |
| **Integrity** | Detects unauthorized modification of data during the protected communication session |
| **Server authentication** | Client verifies it is connected to the server matching the hostname/certificate rather than sending passwords to a spoofed endpoint |

TLS **does not turn a password into a short-lived access token**, does not restrict account permissions, and does not fix broken server authorization logic. TLS also does not protect credentials once a legitimate endpoint has decoded them for processing.

### 6.3. TLS must be verified, not just “showing a padlock icon”

When calling `https://api.example.test`, the client must validate certificates/hostnames against trust stores and security policies. If an application disables hostname verification, accepts any certificate, or enables “trust all certificates,” a man-in-the-middle attacker can impersonate the server and capture Basic credentials.

Never use TLS-verification bypass tricks to fix certificate errors in production. Fix DNS, hostnames, certificate chains, or trust stores properly.

### 6.4. HTTPS does not hide all metadata

Even when TLS protects HTTP content, certain network metadata (such as destination IP address, timing, and traffic volume) can remain observable depending on protocols/environments. That does not diminish TLS's value: the core goal is **keeping user-id/password from appearing as readable headers to network observers**.

Where TLS terminates at a proxy also matters: if a reverse proxy decrypts the request and forwards plaintext HTTP upstream, **the proxy–origin hop is no longer protected by the client–proxy TLS session**. Network trust, internal hop protection, and forwarding policies must be evaluated.

### 6.5. Downgrade and redirect risks

An HTTPS request receives a redirect:

```http
HTTP/1.1 302 Found
Location: http://api.example.test/insecure
Content-Length: 0

```

The client **must not** blindly replay Basic credentials over an insecure `http://` address. Even when the redirect stays on HTTPS but moves to a different origin, permission to send credentials to that origin must be checked.

Practical recommendations:

- Initiate requests over HTTPS and configure clients to allow only permitted schemes/hosts.
- Do not automatically send Basic credentials on cross-origin redirects without an explicit policy.
- Limit redirect hops, validate `Location`, and observe method rules.
- For browsers, HSTS helps prevent unwanted HTTP visits once a valid HTTPS policy is active; **HSTS does not replace TLS validation and credential scoping**.

## 7. TLS is necessary, but not sufficient to protect passwords

An endpoint with valid TLS can still leak credentials if the application mishandles them. Common leak vectors:

| Surface | Failure example | Mitigation |
|---|---|---|
| **Server access logs** | Logging the raw `Authorization` header | Redact/drop sensitive headers |
| **Reverse proxy/gateway logs** | Logging full request headers in debug mode | Restrict logging and enforce access control |
| **HTTP client traces** | Printing Basic headers to console or CI artifacts | Never print secrets; scrub logs before sharing |
| **Crash dumps/telemetry** | Capturing credentials in exceptions/contexts | Minimize secret lifetime; configure scrubbing |
| **Source code** | Hard-coding user-id/password in repository | Secret manager or secure config sources |
| **Command line/shell history** | Writing `curl -u demo:real-password` in commands | Avoid passwords on the command line |
| **Server password database** | Storing plaintext or Base64 passwords | Slow, salted, maintained password hashing |
| **Browser/automation** | Unintended credential caching, logout not clearing auth state | Understand browser/client mechanisms and session lifecycles |
| **Authorization bug** | AuthN succeeds but reads another user's records | Enforce per-resource and per-tenant permissions |

### 7.1. Do not store server passwords like received Basic values

The server can decode Basic credentials at request time for verification, yet the database **must not store plaintext or Base64 passwords**. Passwords must be stored using an **appropriate, salted password hashing algorithm with strong work parameters**, such as Argon2id or an organization-approved option, and verified securely upon login.

**Do not send a password hash over Authorization Basic** to be “more secure.” If a hash is used directly as a reusable credential, it becomes password-equivalent: an attacker who steals it can still replay it. Standard Basic contracts handle user-id/password, not PAKE or challenge–response protocols.

### 7.2. Basic lacks built-in logout/revocation like short-lived tokens

HTTP Basic does not define an access token with `exp` or a refresh token. As long as the client retains user-id/password, it can keep sending them across requests until the credential is changed/revoked or the client stops sending them.

Especially in browsers, built-in HTTP authentication UI may cache credentials per protection space; “clearing cookies” does not guarantee HTTP Basic credentials have been forgotten. If an application requires explicit login/logout, MFA, session management, and per-device revocation, consider sessions or modern mechanisms suited to those requirements.

### 7.3. Limiting blast radius when credentials are exposed

Beyond TLS:

1. Accounts using Basic should hold only the **minimum necessary permissions**.
2. Do not reuse passwords across multiple services/accounts.
3. Implement appropriate rate limiting and protections against credential stuffing/brute force.
4. Monitor failed login attempts and anomalous behavior without logging plaintext credentials.
5. Maintain procedures to rotate passwords/revoke credentials upon suspected leakage.
6. Require MFA or step-up verification for sensitive actions where the architecture supports it.

TLS reduces the risk of **in-transit eavesdropping**, while the rest of the credential lifecycle depends on operational controls.

## 8. Basic at the origin vs. Basic at a forward proxy

HTTP also defines an authentication mechanism for **proxies**. Both can use the Basic scheme, yet **credential recipient, header names, and response statuses differ**.

| Context | Client sends | Server/proxy challenge | Status requiring auth |
|---|---|---|---|
| Protected origin | `Authorization: Basic ...` | `WWW-Authenticate: Basic realm="..."` | `401 Unauthorized` |
| Protected forward proxy | `Proxy-Authorization: Basic ...` | `Proxy-Authenticate: Basic realm="..."` | `407 Proxy Authentication Required` |

Example of a client traversing a corporate proxy:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="office-proxy"
Content-Length: 0

```

The client can send a proxy-targeted request containing:

```http
GET http://docs.example.test/manual HTTP/1.1
Host: docs.example.test
Proxy-Authorization: Basic <BASE64_PROXY_USER_PASSWORD>

```

The absolute-URI request-target is a common form for HTTP/1.1 requests to a forward proxy; for HTTPS using `CONNECT`, the specific exchange differs and depends on proxy configuration. **Do not copy proxy credentials into `Authorization` sent to the origin**, and do not use origin passwords as proxy passwords.

### 8.1. Separate hops can have separate TLS

When a client connects through a proxy, where TLS terminates and how the proxy forwards traffic determine **who can inspect the HTTP Authorization header**. For example, a reverse proxy terminating TLS for an API can read Basic credentials for routing/inspection when needed; access and logs on the proxy must be protected.

If a proxy forwards a decrypted HTTP request upstream, the new hop must be protected per the trust model. **Never assume “client uses HTTPS” means every internal hop also uses TLS.**

### 8.2. Be careful with internally trusted headers

A gateway can validate Basic and forward identity context like `X-Authenticated-User` to the origin. In that setup, the gateway must **strip/overwrite client-supplied values**, the origin must trust context only from an authenticated and protected gateway, and services must still check authorization.

Never accept caller-injected `X-User-ID: alice` to bypass password verification. Self-declared headers are not trusted credentials.

## 9. Redirects, caching, and content negotiation with Basic

### 9.1. Redirects can send credentials to the wrong origin

Example:

```http
GET /v1/reports/weekly HTTP/1.1
Host: api.example.test
Authorization: Basic ZGVtbzpwYXNzMTIz

HTTP/1.1 302 Found
Location: https://other.example.test/redirect-target
Content-Length: 0

```

Following `Location` creates a **new HTTP request**. The client must evaluate scheme, host, port, authentication scope, and credential-forwarding policy. Even when the target uses HTTPS, sending user-id/password to a **different origin** leaks the password.

Do not label every `3xx` an authentication error, and do not blindly follow redirects outside permitted boundaries. With Basic or any sensitive credential, **disabling auto-follow redirects** is a safe choice in sample clients so `Location` can be inspected before deciding.

### 9.2. A resource using Basic is not implicitly publicly cacheable

Consider this response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Connection: close

{"reportId":42,"owner":"alice"}
```

`no-store` prevents storing the representation per cache rules; `private` also indicates the data is not meant for shared caches. Personal responses typically require stricter caching policies than public ones.

Under HTTP caching rules, shared caches impose specific restrictions when requests contain `Authorization`; stored responses may be reused only under explicit standard-permitted directives/conditions. **Do not believe Base64 or the mere presence of an Authorization header replaces caching policy**.

A `304 Not Modified` generated after a conditional GET also does not allow a cache to serve Alice's data to Bob. Authorization and tenant policies must still be considered when serving previously cached representations.

### 9.3. Content negotiation does not change credential meaning

A client may send:

```http
GET /v1/reports/weekly HTTP/1.1
Host: api.example.test
Authorization: Basic ZGVtbzpwYXNzMTIz
Accept: application/json
Accept-Language: vi

```

Where:

- `Authorization` supplies Basic credentials per the scheme.
- `Accept` indicates the client's preferred representation, not proof of permission.
- `Accept-Language` requests a language for response content.
- `Content-Type` and `Content-Language` in the response describe the data **actually returned**.

If the request is denied, the API may send `application/problem+json` per RFC 9457, though a gateway/WAF might return HTML or an empty body. HTTP clients must rely on the **actual status and Content-Type received**, rather than assuming JSON is always present.

### 9.4. HEAD has no content, yet still requires authentication

`HEAD /v1/reports/weekly` can require Basic just like `GET`, though a HEAD response **has no response body** even when the status is `401`. Headers such as `WWW-Authenticate` can still be present.

Likewise, `204 No Content` and `304 Not Modified` carry no content. Clients must not attempt to parse JSON after these statuses merely because Authorization was sent.

## 10. HTTP/1.1, HTTP/2, and HTTP/3 share the same Basic semantics

Basic is an HTTP authentication mechanism, not an HTTP/1.1-only trick:

| Property | HTTP/1.1 | HTTP/2 / HTTP/3 |
|---|---|---|
| Request header | `Authorization: Basic ...` in text-line header block | `authorization: Basic ...` in version-encoded header block |
| Carrying status | `HTTP/1.1 401 Unauthorized` in status line | `:status: 401` (pseudo-header) |
| `WWW-Authenticate` | Challenge in response header | Same semantics |
| Connection lifecycle | TCP/TLS reusable | HTTP/2 multiplexed streams; HTTP/3 runs over QUIC |
| Credential security | Verified TLS and safe handling | Still requires TLS, log protection, and trust boundaries |

HTTP header names are case-insensitive; the `Basic` scheme name is also case-insensitive under the authentication framework. However, the **Base64 credential is data**, so never arbitrarily change its case or alter `=` padding.

Do not infer that HTTP/2/3 automatically makes Basic secure at the application layer: leaks via server logs, proxies, redirects, secret storage, and resource authorization bugs still occur if misimplemented. Changing protocol versions does not replace AuthN/AuthZ.

## 11. Java 11+ example: building a Basic header without logging passwords

The following example uses `java.net.http.HttpClient` (Java 11+). It reads username and password from **test-environment** variables rather than hard-coding them, and accepts ASCII only in this example to avoid confusion over Basic charsets. If a server challenge advertises `charset="UTF-8"`, handle encoding per RFC 7617.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Base64;

public class CallBasicProtectedApi {
    public static void main(String[] args) {
        String user = System.getenv("BASIC_USER");
        String password = System.getenv("BASIC_PASSWORD");
        if (user == null || password == null
                || user.isEmpty() || user.indexOf(':') >= 0) {
            System.err.println("Invalid BASIC_USER/BASIC_PASSWORD configuration.");
            return;
        }

        String userPass = user + ":" + password;
        if (!StandardCharsets.US_ASCII.newEncoder().canEncode(userPass)) {
            System.err.println("Example supports ASCII credentials only.");
            return;
        }

        String encoded = Base64.getEncoder().encodeToString(
                userPass.getBytes(StandardCharsets.US_ASCII));

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.test/v1/reports/weekly"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .header("Authorization", "Basic " + encoded)
                .GET()
                .build();

        try {
            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());
            int status = response.statusCode();
            System.out.println("HTTP status: " + status);

            if (status == 401) {
                System.out.println("Server requires/rejected "
                        + "Basic credentials.");
                System.out.println("WWW-Authenticate: "
                        + response.headers().allValues("WWW-Authenticate"));
            } else if (status == 403) {
                System.out.println("Credentials may be valid, "
                        + "but operation was denied permission.");
            } else if (status >= 300 && status < 400) {
                System.out.println("Inspect redirect Location; do not "
                        + "automatically resend Basic to an unfamiliar origin.");
            } else if (status >= 200 && status < 300) {
                System.out.println("Request succeeded at HTTP level.");
            } else {
                System.out.println("Handle per HTTP status and API contract.");
            }
        } catch (IOException e) {
            System.err.println("Network/response reading error: "
                    + e.getClass().getSimpleName());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("HTTP request interrupted.");
        }
        // Do not print userPass, encoded, or Authorization header.
    }
}
```

**Points to observe:**

1. `Base64.getEncoder()` produces only a **byte representation**; it does not verify the password.
2. The URI uses `https`; Java HttpClient performs TLS validation per valid configuration. Never install an “accept all” trust manager.
3. `Redirect.NEVER` prevents automatically following unverified URIs.
4. `BodyHandlers.discarding()` consumes and discards the body; suitable for examples observing status/headers only, though not recommended to drain very large/infinite streams.
5. `HttpClient.send()` does not throw exceptions on `401` or `403`. You must read `statusCode()` and response headers.
6. The program does not print credentials; **reading from environment variables still does not replace a secret manager or process memory hygiene** in production.

Note that `String userPass` and `encoded` remain in Java memory for some time; Java does not allow reliably wiping immutable `String` contents. For stricter security requirements, consider suitable credential APIs/architectures, minimize secret lifetimes, and avoid heap dumps and logging.

### 11.1. How does the server verify Basic?

A server handler might perform these conceptual steps:

```text
handle(request):
    require HTTPS and correct trust boundary
    raw = getSingleHeader(request, "Authorization")
    if raw missing:
        return 401 + WWW-Authenticate: Basic realm="reports"

    scheme, value = parseHttpAuthorization(raw)
    if scheme != "Basic" (case-insensitive):
        return 401 + suitable challenge

    octets = strictBase64Decode(value)
    userId, password = splitAtFirstColon(octets, agreedEncoding)
    if malformed or contains forbidden control chars:
        return 401 + suitable challenge

    account = findAccountByUserId(userId)
    if account missing or !verifyPasswordHash(password, account.passwordHash):
        return 401 + suitable challenge

    principal = authenticatedAccount(account)
    resource = findResourceWithinTenant(request.target, principal.tenantId)
    if resource not visible:
        return 404
    if !policyAllows(principal, request.method, resource):
        return 403 (or masked 404)

    return handleAuthorizedRequest(principal, resource)
```

This is **pseudocode**, not a production-ready implementation to copy verbatim. Production systems also need brute-force mitigation, header size limits, logging controls, uniform auth error handling, encoding/NFC validation, anomaly monitoring, and maintained password hashing.

### 11.2. Resource-level permission checks remain mandatory

A server must never treat successful Basic authentication as “this account can read every record.” For example, with the same user-id:

```text
GET /v1/reports/42  -> resource belongs to principal's tenant -> may return 200
GET /v1/reports/43  -> resource belongs to another tenant      -> 403/404
```

Never rely on frontend route hiding, and never trust self-declared `tenantId` in query parameters or request bodies. The principal must be established and resource policies enforced on the server.

## 12. cURL practice: letting cURL handle Basic properly

The commands use hypothetical hostnames with no live server. Syntax is for Unix shells; replace with endpoints **you control**.

```bash
# View 401 response and WWW-Authenticate before sending credentials.
curl --http1.1 -i \
  https://api.example.test/v1/reports/weekly

# Use Basic and pass only user-id on the command line.
# curl can prompt interactively for the password.
curl --http1.1 --basic --user demo -i \
  https://api.example.test/v1/reports/weekly

# Receive status only; body is consumed and discarded to /dev/null on Unix.
curl --http1.1 --basic --user demo \
  -sS -o /dev/null -w 'HTTP=%{http_code}\n' \
  https://api.example.test/v1/reports/weekly

# Inspect response metadata with HEAD (no response body).
curl --http1.1 --basic --user demo -I \
  https://api.example.test/v1/reports/weekly

# Do not blindly add -L to follow redirects carrying credentials to unverified hosts.
```

Notes:

- `curl --basic --user demo` prompts for or gathers the password per cURL behavior. **Never write real passwords directly into shell history** via `--user demo:real-password`.
- `-i` displays response headers and body; convenient for debugging small responses, though bodies may contain private data.
- `-I` sends HEAD, not GET. It cannot determine the body contents of a GET.
- `curl -v` or traces can reveal Authorization or sensitive info. If debugging, **redact** before sharing.
- cURL has many flags affecting redirects, credentials, and TLS; **never** add flags that disable TLS verification or send credentials to untrusted hosts.
- On Windows, line continuation, environment variable syntax, and `-o NUL` differ from Unix; adjust per your shell.

### 12.1. Checking the two-step exchange

To verify whether an endpoint genuinely supports Basic, observe:

1. What status does a request without Authorization return? If `401`, is `WWW-Authenticate: Basic ...` present?
2. With valid test credentials, did the client send `Authorization: Basic ...` to the right HTTPS origin?
3. Is the subsequent status `200`/`204`, `403`, or still `401`?
4. If still `401`, what `realm`/`charset` does the challenge have, and were credentials collected accurately?
5. If `403`, does the principal have the right permission and tenant/owner for the method/resource?
6. Did a proxy/gateway generate the response before the request reached the application?

Never conclude “the Basic server is broken” just because a request returns `403`; that may be the result of **proper authorization**.

## 13. Common mistakes when deploying Basic

| Mistake | Why wrong/dangerous? | Right approach |
|---|---|---|
| Calling Base64 secret encryption | Can be decoded immediately to user-id/password | Protect transport with TLS and treat credentials as secrets |
| Allowing Basic over plaintext HTTP | Credentials are easily sniffed | Use HTTPS with proper TLS verification |
| Disabling certificate validation to debug | Vulnerable to MITM password capture | Fix certificates/hostnames/trust stores |
| Sending passwords in URL/query | URLs get logged, saved in history, shared | Use Authorization per scheme, never put in URI |
| Hard-coding credentials in source | Leaked on code push or in build artifacts | Use secret management/secure config |
| Logging Authorization in access logs | Log readers can decode passwords | Redact/drop sensitive headers |
| Treating Base64 decoding as authentication | Any valid Base64 string decodes | Verify password against identity store |
| Splitting on every `:` in user-pass | Corrupts passwords containing `:` | Split at the first colon only |
| Assuming all Basic credentials are UTF-8 | Encoding may not have been negotiated | Follow RFC 7617 and challenge charset |
| Adding `charset` as a parameter in Authorization | Invalid Basic credential format | Charset is advertised in the challenge |
| Using `401` for all permission errors | 401 is an authentication challenge | Distinguish 401 and 403/404 |
| Omitting `WWW-Authenticate` when returning 401 | Missing challenge per HTTP auth | Send `WWW-Authenticate: Basic realm="..."` |
| Trusting role/tenant in request headers | Callers can self-declare them | Establish principal from trusted authentication |
| Forwarding Basic credentials on cross-origin redirect | Leaks user-id/password to other systems | Check Location, host/scheme, auth scope |
| Using `Proxy-Authorization` instead of `Authorization` | Credentials go to the wrong recipient | Distinguish origin 401 and proxy 407 |
| Publicly caching private representations | Can leak data across users | Choose appropriate cache directives and keys |
| Treating Basic as a session system with logout | Basic has no short-lived token lifecycle | Design proper identity/session mechanisms if needed |
| Protecting GET while leaving PATCH/DELETE unprotected | Permits unauthorized operations | Enforce policies across all methods/actions |

## 14. Self-check exercises

### A — Decoding does not mean security

```http
Authorization: Basic ZGVtbzpwYXNzMTIz
```

**Question:** What string does the part after `Basic` decode to? Why can anyone seeing the header learn the password? Can this be called “securely encrypted password”?

### B — Initial 401

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="reports", charset="UTF-8"
Content-Length: 0

```

**Question:** Is `realm` a role/permission? At which step does `charset="UTF-8"` apply? What is the server asking for?

### C — Password with colons

```text
user-id: demo
password: p:a:ss
user-pass: demo:p:a:ss
```

**Question:** When decoding the Basic string, where does the server split to avoid corrupting the password?

### D — Right password, lacking permission

```text
User alice authenticated with Basic successfully.
GET /v1/reports/812: report belongs to another tenant.
API returns 403 Forbidden.
```

**Question:** Did authentication fail or did authorization fail? Should 200 be returned just because the password is right?

### E — Basic over plaintext HTTP

```http
GET /admin HTTP/1.1
Host: legacy.example.test
Authorization: Basic ZGVtbzpwYXNzMTIz

```

**Question:** What happens if the request is sent over a non-TLS HTTP connection? Can Base64-encoding it a second time save it?

### F — Redirect to another host

```http
HTTP/1.1 302 Found
Location: https://other.example.test/download
Content-Length: 0

```

**Question:** Should the client resend the Basic credentials used for `api.example.test` to the new host without checking?

### G — Proxy authentication

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="company-proxy"
Content-Length: 0

```

**Question:** Which credentials header is meant for the proxy? How does it differ from a `401` response?

### H — Running over HTTP/2

```text
Client -> origin: HTTP/2 stream
authorization: Basic ZGVtbzpwYXNzMTIz

Origin -> client:
:status: 401
www-authenticate: Basic realm="reports"
```

**Question:** Does Basic change its structure because of HTTP/2? Why must TLS and logs still be protected?

**Answers:**

1. **A:** Base64 decodes to `demo:pass123`. There is no secret key; anyone seeing the string can decode it. It must never be called secure password encryption.
2. **B:** `realm` is part of the protection space, not an application permission. `charset="UTF-8"` communicates proper Basic encoding handling; the client must build credentials for a new request per the challenge.
3. **C:** Split at the **first colon**: user-id `demo`, password `p:a:ss`.
4. **D:** Authentication succeeded; resource/tenant-level authorization failed. Data must not be returned as `200`.
5. **E:** Network observers can read the header and decode the password. Another Base64 pass remains reversible; proper HTTPS/TLS is needed, not multiple layers of Base64.
6. **F:** No. Check origin, scheme, redirect policy, and credential scope; avoid sending user-id/password to unfamiliar hosts.
7. **G:** Use `Proxy-Authorization` for the proxy per `Proxy-Authenticate` challenge and `407` status. Origin authentication uses `Authorization`, `WWW-Authenticate`, and `401`.
8. **H:** Basic preserves the same semantics; only HTTP/2 header/status encoding differs from HTTP/1.1. TLS, proxies, logs, and server authorization remain security responsibilities.

## 15. Checklist for safer Basic deployment

1. **Read the request target properly:** method and URL determine resource/action; Basic credentials do not implicitly grant rights.
2. **Format Basic syntactically:** `user-id:password`, convert bytes per valid encoding, Base64, then `Authorization: Basic ...`.
3. **Respect the delimiter:** username must not contain `:`, password may; reject control characters.
4. **Handle charsets explicitly:** ASCII for simple examples; use `charset="UTF-8"` in challenges when supported per RFC 7617.
5. **Transmit only over secure HTTPS:** verify certificates, hostnames, and trust chains; never disable TLS validation.
6. **Never log or expose credentials:** source code, URLs, logs, CI artifacts, monitoring, and crash dumps must all be controlled.
7. **Respond to challenges properly:** `401` carries `WWW-Authenticate: Basic realm="..."`; do not confuse with proxy `407`.
8. **Verify server-side:** Base64 decode is not authentication; verify passwords against a protected store and password hashing.
9. **Authorize after authenticating:** check resource, action, tenant, owner, and policy; use `403`/`404` when appropriate.
10. **Limit credential attacks:** rate limiting, failure monitoring, credential rotation/revocation, and least privilege.
11. **Do not auto-forward across redirects:** scheme, host, port, and protection space must match.
12. **Watch private caching:** `Cache-Control` and shared-cache policies for requests with Authorization.
13. **Respect HTTP status/body:** `204`/`304`/HEAD have no content; `401` may have JSON error or empty body; inspect actual Content-Type.
14. **Diagnose hop by hop:** gateways can generate 401/403, and TLS can fail before an HTTP response exists.
15. **Consider alternatives when needed:** if MFA, explicit session/logout, or short-lived scoped tokens are required, do not treat Basic as a complete solution.

**Conclusion:** HTTP Basic expresses credentials as **`Authorization: Basic BASE64(user-id:password)`**, not as secret encryption. `401` and `WWW-Authenticate` drive the challenge–response cycle; the server must verify credentials and then check permissions per resource. **HTTPS/TLS with proper server verification** protects credentials in transit, while **secret storage, redaction, redirect policies, caching policies, password hashing, and authorization** protect them before and after transport. Never confuse Base64 with encryption or successful authentication with unlimited access.
