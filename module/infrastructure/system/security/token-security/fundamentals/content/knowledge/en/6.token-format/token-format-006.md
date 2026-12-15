# Token size and header limits

An access token can be completely valid in signature, `iss`, `aud`, `exp`, and `scope`, yet a request carrying it is still rejected **before reaching the API**. A common cause is an overly long token, excessive total cookie size, or an intermediate component along the path (CDN, reverse proxy, API gateway, ingress, web server) enforcing HTTP header size limits. In that situation, users may see `431 Request Header Fields Too Large`, `400 Bad Request`, or proxy-generated errors rather than a `401` authentication response.

In the **Token format** chapter, this lesson explains **how many bytes a token occupies on the wire, where limits are enforced, and how to design tokens that are compact, purpose-built, and safely verifiable**. This knowledge applies to JWTs, opaque access tokens, ID tokens, refresh tokens, session cookies, and OAuth 2.0/OpenID Connect (OIDC) flows.

## 1. Why does token size affect the system?

Tokens are typically sent by the client **repeatedly on every request**:

~~~http
GET /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
~~~

If a token is 12 KiB long, every API call carries at least 12 KiB of authentication data, excluding header names and other headers. Across hundreds of requests, bandwidth overhead, header parsing, error logging, and resource limits can become problematic. Even over HTTP/2 or HTTP/3, **decompressed header list size limits can still cause requests to be rejected**.

Common causes of token bloat include:

- Embedding excessive `roles`, `groups`, `permissions`, user attributes, or tenant data inside JWTs.
- Using verbose claim names and JSON structures, repeating values, or stuffing data better fetched from a dedicated API.
- Selecting signing algorithms with large signatures; using JWE or multi-layer encryption/token wrapping.
- Sending login cookies, analytics cookies, application cookies, and an `Authorization` access token all at once.
- Storing multiple separate tokens/credentials in cookies so the browser automatically attaches all of them.

**A longer token does not mean a more secure token.** What matters is opaque token entropy, JWT protection algorithms/keys, intended audience, permission scope, lifetime, storage, and revocation. Do not inflate token size merely to pack UI-convenience data.

## 2. Where does token size live in HTTP?

### 2.1. Request headers, response headers, and bodies are separate regions

| Location | Example | Impact of size |
| --- | --- | --- |
| **Request header** | `Authorization: Bearer ...` | Per-field or total request header limits; blocked at edge/gateway/server |
| **Request header Cookie** | `Cookie: session=...; theme=...` | Multiple cookies accumulate; browser attaches them automatically on matching requests |
| **Response header** | `Set-Cookie: session=...` | Browser, proxy, and upstream response header/cookie limits |
| **Response body** | Token endpoint JSON containing `access_token` | Primarily governed by body limits and client parsers; not constrained by API request header limits when received |
| **Request body** | Form `grant_type=...`, `refresh_token=...` at token endpoint | Token endpoint body limits and policy; does not automatically become a request header |
| **URL/query string** | `?access_token=...` | May exceed URI limits (`414`), and leaks easily via history, logs, and referrers |

An access token inside the authorization server's **JSON response** does not trigger request header errors yet. Failure strikes **on the subsequent request** when the client puts that token into `Authorization` or a cookie. Measure the exact failing step.

In **HTTP/1.1**, request headers are formatted as `Header-Name: value\r\n` lines. In **HTTP/2** and **HTTP/3**, headers are encoded into blocks using HPACK/QPACK compression; however, components still evaluate **the decoded header field list size** or apply equivalent implementation bounds. Hence you cannot conclude "we moved to HTTP/2, so a 20 KiB token will always go through".

### 2.2. There is no single universal "HTTP header limit"

Limits depend on:

- HTTP server and its version/configuration: e.g., per-field, single-line, total request headers, or field-count limits.
- Reverse proxies, CDNs, API gateways, load balancers, ingresses, and web application firewalls (WAFs).
- Limits in HTTP clients, browsers, HTTP libraries, and maximum cookie counts.
- HTTP/1.1, HTTP/2, HTTP/3 protocols and how components advertise/enforce header-list limits.

**Never assume "max header is always 8 KB" or "every proxy allows 16 KB".** Some products default to several KiB, yet exact configurations, versions, platforms, and hops differ. Often **one oversized field** fails before total headers hit the cap, or **total headers** breach the cap even while every individual field looks small.

Consider an example request path:

~~~mermaid
flowchart LR
    B["Browser / mobile client"] -->|"Authorization + Cookie"| E["CDN / WAF"]
    E --> P["Reverse proxy / ingress"]
    P --> G["API gateway"]
    G --> A["Application server"]
    A -->|"Verify JWT / opaque token"| R["Authorization logic"]
~~~

A request reaches `Authorization logic` only when **every preceding hop** accepts the header size. Raising the limit on the application server **will not fix** rejections occurring at the CDN or ingress.

## 3. Why are JWTs usually longer than opaque tokens?

### 3.1. Opaque tokens: random lookup values

Opaque tokens have no mandatory fixed format or size. A system can generate 32 random bytes with a CSPRNG and encode them in **unpadded** Base64url, yielding a **43-character ASCII** string:

~~~text
32 random bytes
    -> unpadded Base64url
    -> 43 ASCII characters (length example, not a real token)
~~~

Clients do not decode users, roles, or scopes from it; resource servers typically use lookup or token introspection to obtain status and permissions. **43 characters is only an example**: opaque tokens can be longer if a system uses another format, longer nonces, or extra wrapped metadata.

The size advantage is that **permissions and metadata stay on the issuer/store side rather than repeating inside the token**. The trade-off may involve introspection/lookup latency, caching, and availability planning.

### 3.2. JWS compact JWT: three Base64url segments

A common JWT is **JWS Compact Serialization**:

~~~text
BASE64URL(UTF8(protected-header))
.
BASE64URL(UTF8(payload))
.
BASE64URL(signature)
~~~

Three segments separated by **two dots**, without `=` padding in JOSE Base64url. Braces, commas, quotes, claim names, JSON values, and the signature all contribute to the final size.

Example access token claims structure (payload illustration only, **not a valid JWT**):

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "https://api.example.com/orders",
  "scope": "orders:read",
  "client_id": "orders-web",
  "iat": 1795410600,
  "exp": 1795411500
}
~~~

A signed JWT **does not encrypt its content**: anyone with the token can read Base64url-encoded claims. Never stuff private or sensitive data into the payload just to save a database query.

### 3.3. Unpadded Base64url length formula

For `n` input bytes, the **unpadded** Base64url character count is:

\[
L(n) = 4\left\lfloor\frac{n}{3}\right\rfloor +
\begin{cases}
0 & n \bmod 3 = 0 \\
2 & n \bmod 3 = 1 \\
3 & n \bmod 3 = 2
\end{cases}
\]

Length of a compact JWS JWT:

\[
L_{\mathrm{JWT}} = L(H) + 1 + L(P) + 1 + L(S)
\]

Where `H` is the UTF-8 byte count of the protected header JSON, `P` is the UTF-8 byte count of the payload JSON, and `S` is the binary signature byte count. Each character in a Base64url string occupies **1 ASCII byte**. Saying "Base64 increases size by ~33%" is approximate; when budgeting, include **both dots and the signature**.

Specifically, if the payload contains accented characters (such as Vietnamese diacritics), count **UTF-8 bytes**, not Unicode character count. The string `"Đặng"` has few characters yet takes more bytes than an ASCII string of the same character count.

### 3.4. Signatures also carry a size cost

Suppose the protected header JSON is **48 bytes** and payload JSON is **900 bytes**. Then `L(H)=64`, `L(P)=1,200`:

| Illustrative JWS signature | Binary signature | After Base64url | Total JWT |
| --- | ---: | ---: | ---: |
| **HS256** | 32 bytes | 43 chars | **1,309 bytes** |
| **ES256** | 64 bytes (JOSE `R || S` form) | 86 chars | **1,352 bytes** |
| **RS256** with 2048-bit RSA key | 256 bytes | 342 chars | **1,608 bytes** |

The assumptions in this table are solely for **length comparison**. Never switch to HS256 or another algorithm just to shorten tokens. Choose algorithms based on trust model, key-protection capability, and issuer/resource server policy; **never let an untrusted token's `alg` header dictate allowed algorithms**.

For the 1,608-byte RS256 example, this single HTTP/1.1 line alone takes:

~~~text
Authorization: Bearer <1608 byte JWT>\r\n

Prefix "Authorization: Bearer " =   22 ASCII bytes
Token value                     = 1608 bytes
CRLF                            =    2 bytes
Single-line total               = 1632 bytes
~~~

This **excludes** the request line, `Host`, `Cookie`, `Accept`, `User-Agent`, `traceparent`, `baggage`, `x-request-id`, and other headers.

### 3.5. Encrypted JWE JWTs add further overhead

JWE Compact Serialization has **five segments** separated by **four dots**:

~~~text
protected-header.encrypted-key.iv.ciphertext.authentication-tag
~~~

Size depends on key management and content encryption algorithms, IV, authentication tag, ciphertext, and header; `encrypted-key` can sometimes be empty while its separators remain. JWE can make tokens larger than JWS, while **content encryption** addresses confidentiality rather than **signatures**.

Do not confuse JWT, JWS, and JWE:

- **JWT** describes a set of claims represented as a JSON token.
- **JWS** provides a signature/MAC protecting integrity and signing origin.
- **JWE** encrypts content to restrict who can read the data.

If a token is both signed and encrypted (nested JWT), size can grow substantially due to multi-layer wrapping.

## 4. How are headers totaled?

### 4.1. Many small headers can add up to a large request

Suppose a typical request carries:

| Component | Illustrative size |
| --- | ---: |
| `Authorization` holding JWT | 2,500 bytes |
| `Cookie` with session, analytics, and preferences | 3,500 bytes |
| `User-Agent`, `Accept`, `Accept-Language`, `Origin` | 700 bytes |
| Trace, correlation ID, forwarded headers | 1,500 bytes |
| Header names, separators, and other overhead | 300 bytes |
| **Illustrative total** | **8,500 bytes** |

These numbers are **not default limits** of any product. They show that even a 2.5 KB token can push a request past a hop's header budget when combined with other headers. HTTP/2/3 compute header-list size differently from HTTP/1.1, so never use HTTP/1.1 line byte counts alone to guarantee an HTTP/2 request will succeed.

### 4.2. Cookies silently inflate total header size

Browsers automatically attach cookies matching host/domain, path, `Secure`, and `SameSite` in the `Cookie` header. Keeping each cookie individually under browser limits **does not guarantee the total `Cookie` header is small**:

~~~http
GET /dashboard HTTP/1.1
Host: app.example.com
Cookie: __Host-session=<id>; analytics=<value>; preferences=<value>; auth=<large-jwt>
~~~

Common compatibility limits for **a single cookie** are around **4 KiB**, though actual counts and thresholds vary by browser. Do not treat "4 KiB" as a cap on the entire `Cookie` header or on all servers.

Both directions must be accounted for:

1. **Response `Set-Cookie`:** placing a large ID token/JWT in a cookie may breach browser policies or proxy response header caps.
2. **Request `Cookie`:** the same cookies are automatically resent on every matching request, even requests needing no authentication.

Splitting a large JWT across multiple cookies usually **fails to bypass** total header limits while adding ordering, reassembly, security, and partial-delivery bugs. If cookies grow large, revisit token structure or session design.

### 4.3. Clients and intermediate hops enforce independent limits

~~~mermaid
sequenceDiagram
    participant C as Browser / Client
    participant E as CDN / Ingress
    participant G as API Gateway
    participant A as API
    C->>E: Request + Authorization + Cookie
    alt Exceeds limit at edge
        E-->>C: 431 / 400 (implementation-dependent)
    else Accepted at edge
        E->>G: Forward request
        alt Exceeds limit at gateway
            G-->>C: 431 / 400 or proxy error
        else Valid headers
            G->>A: Forward request
            A->>A: Verify token + authorize
            A-->>C: 200 / 401 / 403 per result
        end
    end
~~~

When a request fails before reaching the application, **controller logs may show nothing at all**. Collect edge and gateway metrics/status logs recording only **header length**, route, request ID, and error codes; never log token values.

## 5. Distinguishing size errors from authentication errors

| Signal | Root cause to check | Action |
| --- | --- | --- |
| **`431 Request Header Fields Too Large`** | One or more fields / total request headers exceeded accepted threshold | Measure size and identify failing hop; shrink payload/headers |
| **`400 Bad Request`** | Can stem from oversized headers or syntax errors, depending on server/proxy | Check receiving-tier logs and config; do not assume the JWT is invalid |
| **`414 URI Too Long`** | Request target/URL too long, potentially from putting a token in the URL | Remove token from query; use standard credential channels |
| **`413 Content Too Large`** | Request body exceeded limit; distinct from request header limits | Check request body payload and corresponding endpoint |
| **`401 Unauthorized`** | Missing/expired/invalid token or failed authentication challenge | Inspect `WWW-Authenticate`, issuer, audience, expiration, token type |
| **`403 Forbidden`** | Credential accepted, yet policy denies access | Check scope, role, tenant, resource ownership |
| **`502 Bad Gateway` / proxy error** | Possible upstream issue, occasionally oversized response headers | Check proxy/upstream logs before concluding |

**`431` is not `invalid_token`.** A cryptographically valid access token can still fail transport limits. Conversely, shrinking a token **does not make an expired or wrong-audience token valid**.

## 6. Which claims should a JWT contain?

A JWT access token needs enough data for the resource server to authenticate and authorize under an **agreed profile**, not to serve as a full user profile database.

A typical design needs:

- **Issuer (`iss`)** so the API identifies the trusted issuing party.
- **Audience (`aud`)** matching the intended API/resource.
- **Subject/principal (`sub`)** and client info when used by the profile.
- **Timestamps (`exp`, `iat`, `nbf` when present)** to enforce lifecycle bounds.
- **Minimum required scopes/permissions** so the API knows which functions were granted.
- **Standard/profile claims** agreed by issuer and API; avoid renaming or dropping required fields merely to save bytes.

Example of a bloat-prone design:

~~~json
{
  "sub": "user-42",
  "groups": [
    "department-sales-apac-team-a",
    "department-sales-apac-team-b",
    "department-sales-eu-team-a"
  ],
  "permissions": [
    "orders.read.all",
    "orders.write.all",
    "reports.read.all",
    "users.manage.all"
  ],
  "full_profile": {
    "email": "user@example.com",
    "address": "Profile details unnecessary for API"
  }
}
~~~

When a user belongs to hundreds of groups, the claims string can blow past size budgets. Beyond size, roles/groups embedded in a JWT become **stale** after permissions are revoked while the token stays valid.

A leaner design for an orders read-only API might look like:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "https://api.example.com/orders",
  "scope": "orders.read",
  "iat": 1795410600,
  "exp": 1795411500
}
~~~

This is an illustrative payload, **not a signed token**. Shrinking claims must never omit **object-level authorization**: `orders.read` does not allow a user to read every order unless the backend checks ownership/tenant.

### 6.1. Sound ways to reduce size

| Approach | Benefit | Conditions/risks to manage |
| --- | --- | --- |
| Trim claims to what the API actually needs | Smaller token, less data exposure | Retain required profile fields |
| Use short, stable identifiers for principal/tenant | Reduces repeated strings | API resolves identity reliably; never use guessable IDs as credentials |
| Offload profile data to UserInfo or dedicated API | Avoids resending display fields on every call | Auth and access control on UserInfo/API must be sound |
| Use targeted scopes per audience | Avoids "all permissions, all APIs" tokens | API enforces both scope and object-level permissions |
| Use opaque tokens + introspection/lookup | Client carries a compact credential | Adds lookup/caching, availability, and revocation-latency trade-offs |
| Use BFF + short session cookie | Browser sends session ID; backend holds API tokens | Manage session store, CSRF/XSS defenses, and backend token security |
| Shorten TTL on privileged tokens | Narrows replay window | Maintain proper re-issuance and step-up flows |

Never shrink tokens by **dropping `aud`**, dropping `iss`, skipping signature checks, widening coarse permissions to avoid listing scopes, or trusting unverified client-sent authorization headers. Size optimization **must never compromise the trust model**.

### 6.2. Should JWTs be compressed?

Do not treat compression as a default fix for oversized tokens:

- **Standard JWS compact does not offer a standard `zip` mechanism to compress payloads while preserving universal JWT/JWS semantics.** Ad-hoc encoding changes break compatibility with standard validators.
- **JWE** supports content compression parameters in some configurations, yet requires compatibility checks and evaluating **compression side-channel** risks when secrets and attacker-controlled inputs are compressed together.
- **HPACK/QPACK** is transport-layer header compression; it does not eliminate post-decompression header-list limits and does not solve oversized JWT data.
- **Splitting tokens across multiple headers/cookies** still hits aggregate caps and introduces security, synchronization, and proxy bugs.

Prefer **reducing claims, using reference tokens, or adjusting state-storage architecture** first, before touching transport limits if genuinely warranted.

## 7. Where to place tokens to avoid errors and leaks?

### 7.1. Access tokens in the Authorization header

For OAuth 2.0 Bearer tokens, the standard pattern is:

~~~http
GET /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
~~~

The client explicitly attaches the header; browsers **do not automatically attach** access tokens to `Authorization` merely because a login session exists. The API verifies issuer, audience, expiration, scope, and permission policies.

If an oversized token causes `431`, shrink the token and audit the header budget. **Never move tokens into query parameters** just to dodge header limits without accounting for credential leakage.

### 7.2. Tokens or session IDs in cookies

A cookie can carry a session ID or a token. Example with server-side sessions:

~~~http
Set-Cookie: __Host-session=<random-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

A high-entropy random session ID is normally much shorter than a claims-heavy JWT. The backend queries the session store for state and permissions. Cookies must still be protected against session fixation, CSRF, XSS, and properly invalidated on logout.

Cookies do not self-authenticate; **the server must still verify the received value**. Putting a JWT in an `HttpOnly` cookie restricts direct JavaScript access, yet neither shrinks the JWT nor stops CSRF caused by automatic browser cookie submission.

### 7.3. Tokens in URLs or logs

Never put bearer access tokens, refresh tokens, or session IDs in query strings or URL paths. URLs are recorded in browser history, reverse proxy logs, monitoring, caches, and intermediary systems. Oversized URLs can also trigger `414 URI Too Long`.

When debugging header errors, **never print real tokens** into logs, traces, bug reports, console screenshots, or public examples. Log only **sizes, header names, hops, error codes, request IDs**, and properly sanitized metadata.

### 7.4. ID tokens and refresh tokens have separate places

- **OIDC ID tokens** are for the client to confirm the login event. Never send ID tokens to resource APIs as access tokens.
- **Refresh tokens** go to the token endpoint during token renewal, never to resource APIs.
- **Opaque access tokens** can be shorter than JWTs, yet still require bearer credential protection and status/scope/audience validation.

Never fix size problems by swapping token types: **each token has a distinct purpose and audience**.

## 8. Measuring sizes properly in Java

Measure **actual bytes**, not UI character counts or pre-Base64url JSON. For ASCII compact JWTs or opaque tokens, `token.length()` often matches byte length, yet the safe approach for headers is computing **UTF-8 bytes** of the transmitted string.

Java 17 example printing only measurements and **never printing credential contents**:

~~~java
import java.nio.charset.StandardCharsets;

public final class HeaderBudget {
    private HeaderBudget() {}

    private static int utf8Bytes(String value) {
        return value.getBytes(StandardCharsets.UTF_8).length;
    }

    // Unpadded Base64url character count for n raw bytes.
    public static int base64UrlLength(int n) {
        if (n < 0) {
            throw new IllegalArgumentException("n must be non-negative");
        }
        int full = (n / 3) * 4;
        return switch (n % 3) {
            case 1 -> full + 2;
            case 2 -> full + 3;
            default -> full;
        };
    }

    // token and cookieValue are passed internally; NEVER log these values.
    public static void measure(String accessToken, String cookieValue) {
        int tokenBytes = utf8Bytes(accessToken);
        int authValueBytes = utf8Bytes("Bearer ") + tokenBytes;

        // Uses HTTP/1.1 line sizing; HTTP/2 and HTTP/3 account differently.
        int authLineBytes =
            utf8Bytes("Authorization: ") + authValueBytes + 2; // CRLF

        int cookieLineBytes =
            (cookieValue == null || cookieValue.isEmpty())
                ? 0
                : utf8Bytes("Cookie: ") + utf8Bytes(cookieValue) + 2;

        System.out.printf(
            "token_bytes=%d auth_value_bytes=%d " +
            "auth_line_h1_bytes=%d cookie_line_h1_bytes=%d%n",
            tokenBytes, authValueBytes, authLineBytes, cookieLineBytes
        );
    }
}
~~~

Theoretical self-check example:

~~~text
Unpadded Base64url:
  32 bytes  -> 43 chars
  48 bytes  -> 64 chars
  64 bytes  -> 86 chars
  256 bytes -> 342 chars
  900 bytes -> 1200 chars

JWT with H=48, P=900, S=256 bytes:
  64 + 1 + 1200 + 1 + 342 = 1608 bytes

HTTP/1.1 Authorization line:
  22 + 1608 + 2 = 1632 bytes
~~~

**This measures only one header.** In real system testing, account for the full request across protocols and hops:

1. Measure bytes for **access token, `Authorization`, and total `Cookie`** using fixtures/sandboxes without real secrets.
2. Measure full request headers including `Host`, trace headers, proxy-added headers, cookies, and CORS-related headers where applicable.
3. Test through the **exact CDN → ingress → gateway → API chain** in an environment matching production config.
4. Record percentiles (e.g., p50, p95, p99, max) including users belonging to many roles/groups.
5. Test both HTTP/1.1 and HTTP/2/3 requests if both are actually used in production.

For mock tests, use dummy strings of **equivalent length** rather than live bearer credentials. When measuring internally with real credentials, keep values in memory and never write them to logs, shell history, or reports.

## 9. Building a system-wide header budget

There is no universal "standard token size for every app". Engineering targets like **compact JWTs around 1–2 KiB where practical** are reasonable guidelines, yet are **not mandated by OAuth, JWT, or HTTP specs**. Official budgets must derive from the **smallest limit across all hops** minus all other headers.

Example internal policy (all thresholds **hypothetical**):

~~~text
Smallest limit across hops:          12 KiB total request headers
Budget for Cookie:                   3 KiB
Budget for other/tracing headers:    3 KiB
Operational safety margin:           2 KiB
Remaining budget for Authorization:  4 KiB
~~~

Never push tokens right up against the threshold because headers and cookies grow over time with browser versions or proxy changes. Monitor size drift and enforce issuance ceilings directly at the AS.

### 9.1. Verify three limit categories

- **Per-header:** does a single `Authorization` or `Cookie` field exceed any hop's individual limit?
- **Aggregate:** does the entire header list exceed limits, including fields injected by proxies?
- **Application-specific:** are there browser cookie caps, request-target limits, response header caps, field-count caps, or route-specific settings?

When multiple services collaborate, the AS needs a **token issuance contract**: allowed claims, max group counts, intended audiences, token types, algorithms, and byte budgets. RS/gateways need an **acceptance contract**: header caps, validation rules, resource scopes, and error responses.

### 9.2. When is raising gateway limits appropriate?

Raising limits can make sense once tokens and headers are already lean yet valid traffic still exceeds caps; however, you must:

- Confirm which hop actually rejects requests, rather than blindly tweaking the application server.
- Synchronize limits across CDN, WAF, ingress, gateway, web server, and HTTP clients.
- Assess **CPU, memory, and DoS exposure**: large headers increase parsing, logging, and buffering overhead.
- Set deliberate caps, test boundary rejections, monitor p95/p99, and prepare a rollback plan.

**Never crank every limit up to hundreds of KiB** just to tolerate bloated JWTs carrying excessive authorization data.

## 10. Real-world scenarios

### Scenario A — User with many groups gets 431

A user belongs to 350 internal groups, and the AS embeds every group name in the JWT. Token size jumps from 2 KiB to 18 KiB. API requests hit `431` at ingress, while users with fewer groups work fine.

**Analysis:** failure stems from **claim bloat**, not wrong passwords, signatures, or scopes. Measure JWT and headers across ingress; cap/prune group claims, shift to audience-scoped least privilege, or look up permissions server-side. Before removing claims, ensure the RS has a timely, accurate way to verify permissions.

### Scenario B — 2 KiB JWT still fails

The access token is ~2 KiB, yet the domain sets several long cookies. Browsers send over 7 KiB of cookies alongside the request. The gateway rejects it even though `Authorization` alone is modest.

**Analysis:** account for **total headers**, especially `Cookie` and proxy-added headers. Prune unnecessary cookies, scope cookies to the right apps/paths, use short session IDs, or separate subdomains appropriately. Never strip `Secure`/`HttpOnly`/`SameSite` flags just to save a few bytes.

### Scenario C — Switching RS256 to HS256 to save token bytes

A team notices HS256 signatures are shorter than RS256 and proposes sharing the AS's secret key across all microservices for local JWT verification.

**Analysis:** this alters the **trust model**: any service holding the HS256 secret can mint valid MACs if compromised. With asymmetric signatures, resource servers need only the public key to verify. Never switch algorithms purely for length; evaluate ES256/EdDSA per policy and ecosystem support alongside claim pruning.

### Scenario D — API rejects ID token even though it is shorter

A client holds an 800-byte ID token and a 3 KiB access token. A developer puts the ID token in `Authorization` because it is "signed by the same issuer and shorter".

**Analysis:** **Wrong token type/audience**. ID tokens are issued to OIDC clients for identity assertion; APIs require access tokens with proper `aud`, scope, and profile. Fix the access token or authorization architecture instead of swapping tokens.

### Scenario E — Shorter token breaks authorization

The AS strips all group claims from JWTs, and the API falls back to `role=user` without checking tenant or ownership. Requests stop returning `431`, yet privilege escalation appears.

**Analysis:** size optimization must pair with **accurate authorization**. If permissions are fetched outside the token, the RS needs an authoritative permission source, sound caching, fail-closed behavior on lookup failures, and per-resource checks.

### Scenario F — Valid token rejected after switching to HTTP/2

An application upgrades from HTTP/1.1 to HTTP/2. Some users still see errors when sending massive `Cookie` and `Authorization` headers.

**Analysis:** HPACK compresses headers on the wire, yet gateways often enforce caps on **the decompressed header list**. Test real hop limits rather than assuming wire compression solves header size.

## 11. Implementation and operations checklist

1. **Identify where tokens travel:** `Authorization`, `Cookie`, `Set-Cookie`, or token endpoint bodies; measure the right request/response direction.
2. **Measure real bytes:** entire compact JWT including header, payload, signature, Base64url, and dots; never measure raw JSON or Unicode character counts alone.
3. **Check every hop:** CDN, WAF, reverse proxy, ingress, gateway, application server, browser, and HTTP client.
4. **Sum all headers:** tokens, cookies, tracing, forwarding, and custom headers, leaving headroom for growth.
5. **Track worst-case tokens:** test users with heavy group memberships, roles, tenants, and edge-case profiles.
6. **Keep essential security claims:** issuer, audience, timestamps, scope, and token type must still validate per profile.
7. **Trim excess payload:** remove non-essential UI/profile fields; consider opaque tokens, introspection, or BFF where appropriate.
8. **Preserve token boundaries:** ID tokens for OIDC clients; access tokens for RS; refresh tokens for AS; session IDs for session stores.
9. **Never move tokens to URLs or logs to "dodge headers":** prevent credential leaks/replay and privacy exposure.
10. **Separate error classes:** distinguish `431`/header parsing, `414`/URL, `413`/body from `401` authentication and `403` authorization.
11. **Re-verify security after format changes:** signing algorithm, key management, claim validation, revocation, and authorization policy post-optimization.
12. **Lock down AS–RS–gateway contracts:** token/header budgets, issuance caps, load testing, and p95/p99 alerts prior to release.

## 12. References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP fields, request handling, and codes `413`, `414`, `431`.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): header fields, limit handling, and HTTP/2 header compression.
- [RFC 9204 — QPACK: Field Compression for HTTP/3](https://www.rfc-editor.org/rfc/rfc9204): field compression in HTTP/3; does not replace header validation limits.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS Compact Serialization and Base64url.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): five-segment JWE compact, compression, and content encryption.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and claims.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): transmitting bearer access tokens, especially via `Authorization`.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT-profile access tokens and resource server verification requirements.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): guidance on protecting tokens, preventing leaks, and scoping access.

**Takeaway:** **Header limits are transport constraints, separate from cryptographic validity and access authorization.** A valid token can still be blocked before the API; JWTs incur Base64url and signature overhead, while cookies and other headers inflate total request size. Measure real bytes, find the tightest hop, trim superfluous claims, and preserve `iss`, `aud`, `exp`, `scope`, and resource-level checks while optimizing.
