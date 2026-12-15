# Header size limits

## 1. Scenario: valid token, yet the API rejects it

A sales system uses OAuth 2.0/OIDC. When issuing initial access tokens, the authorization server (AS) attaches basic claims such as `iss`, `sub`, `aud`, `exp`, and `scope`. The Orders API receives the token over HTTP:

```http
GET /orders HTTP/1.1
Host: orders-api.example.com
Authorization: Bearer <access_token>
```

Initially, everything works. Later, the development team embeds lists of hundreds of groups, roles, and per-tenant permissions into the JWT. Locally, requests still succeed; in production, some requests are rejected before reaching the application, potentially surfacing as **431 Request Header Fields Too Large** or other proxy errors.

Notice: **the token may be unexpired, validly signed, and have the right audience**, yet the request still fails in the transport layer because header sizes exceed an HTTP component's limit.

The opposite also happens: headers are small enough to pass the proxy, yet the token has the wrong `aud` or lacks scope. **Size limits and token verification are two distinct control layers.**

> **Principle:** A token sent in an HTTP header must fit within the size budget **of the entire request path**, not just a single server's limit. Never escalate privileges, arbitrarily split credentials, or move access tokens into URLs to "bypass" header-size errors.

The **Header size limits** lesson belongs to the **Token transport** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. It connects token transport mechanisms with JWT/opaque tokens, access/refresh tokens, claims, scopes, audiences, OAuth 2.0/OIDC, storage, revocation, and protection against theft or replay.

## 2. Lesson Objectives

After this lesson, you should be able to:

1. Distinguish **raw token size**, **header value**, **single header field**, and **total HTTP field section**.
2. Understand why claim-heavy JWTs, long `Cookie` strings, or gateway-added metadata push requests over thresholds.
3. Recognize that header limits **have no single fixed number across all servers or HTTP versions**.
4. Trace traffic across **browser → CDN/WAF → reverse proxy → API gateway → backend** to pinpoint which component actually rejects.
5. Distinguish `431`, `400`, `413`, `414`, and indirect proxy errors.
6. Design a **header budget**, input limits, safe logs/metrics, threshold tests, and error handling.
7. Shrink credentials safely instead of weakening token validation or leaking secrets.

## 3. Which "header size" are we actually measuring?

In HTTP, a request can carry multiple header fields:

```http
GET /orders?status=pending HTTP/1.1
Host: orders-api.example.com
Authorization: Bearer <access_token>
Cookie: session=<session_id>; locale=vi; preference=<value>
Accept: application/json
User-Agent: <browser_or_client>
Traceparent: <trace_context>
```

Distinguish these quantities:

| Metric | Measurement Scope | Why Does It Matter? |
| --- | --- | --- |
| **Token bytes** | Actual `<access_token>` string presented | Access token length varies by format and claims |
| **Header field value** | E.g., full `Bearer <token>` | Adds scheme prefix and whitespace |
| **Header field** | Field name `Authorization` plus value and protocol framing | A layer may enforce a **per-field** limit |
| **Header field section/list** | All header fields (and pseudo-headers where applicable) | Many layers limit the **aggregate size** |
| **HTTP request line / request target** | Method, path, and query in HTTP/1.1 | Has its own limit; tokens in URLs are risky design |
| **Request body** | JSON/form/multipart payload | Not a header; governed by separate limits and policies |
| **Response headers** | `Set-Cookie`, `WWW-Authenticate`, metadata, etc. | Responses can also hit hop limits |

**Not all limits are calculated with the same formula.** An HTTP/1.1 server may enforce limits per header line or across total request headers; HTTP/2 and HTTP/3 define field sections with compression and separate accounting rules.

### 3.1. Example overhead of a Bearer token

For an access token of **4,500 ASCII characters**, the header value:

```text
Bearer <4500 ASCII characters>
```

has a value length of roughly **4,507 bytes**: 7 bytes for `Bearer ` plus 4,500 token bytes. An HTTP/1.1 header line also adds the `Authorization` field name, `: `, and line termination; HTTP/2 and HTTP/3 account for field sections using different rules.

**Token length differs from total headers length.** Cookies, `User-Agent`, tracing metadata, and proxy-injected headers can push the aggregate request past the limit even when `Authorization` alone fits comfortably.

### 3.2. Bytes and characters are not always equal

Compact JWTs and most opaque bearer tokens use syntax-safe ASCII characters; in those cases, character count typically matches byte count for the **token value** in the HTTP representation.

Other headers, however, may follow different encoding rules; never treat `String.length()` of arbitrary Unicode strings as an exact byte measurement across all protocols. **Product-configured thresholds must be interpreted according to that product's own documentation**, including how it counts field-section totals and overhead.

## 4. HTTP limits are not a single global constant

There is no universal rule like **"every Authorization header is always allowed up to 8 KB"** across all HTTP deployments.

HTTP standards define syntax and operational mechanics; **servers, proxies, frameworks, CDNs, WAFs, and HTTP clients enforce different limits**. Values like 8 KiB, 16 KiB, or 32 KiB appear frequently in configurations and examples, yet must be treated as **implementation values**, never a standard-guaranteed transport allowance.

### 4.1. HTTP/1.1

HTTP/1.1 transmits a request line and header lines prior to the body. A server may limit:

- Length of each individual header line.
- Total bytes in the header section.
- Total number of header fields.
- Request-target length.
- Time allowed to receive headers, particularly to mitigate slow-header DoS.

Suppose a request contains:

```text
Authorization: 4.5 KiB
Cookie:        2.3 KiB
Other headers: 1.8 KiB
---------------------
Total approx.: 8.6 KiB (+ framing/overhead)
```

A hop with an **8 KiB** aggregate budget may reject it even though `Authorization` alone is around 4.5 KiB. This is an arithmetic illustration, **not the default threshold of Nginx, Tomcat, or any specific product**.

### 4.2. HTTP/2

HTTP/2 represents headers as a **field section** and uses HPACK for wire compression. Header names are typically lowercase, such as `authorization`, alongside pseudo-headers like `:method`, `:scheme`, `:authority`, and `:path`.

**Never use compressed HPACK wire bytes as the logical header size for limit checks.** In HTTP/2, header-list limit negotiation/configuration (such as `SETTINGS_MAX_HEADER_LIST_SIZE`) applies to the **uncompressed size of the field list**, including name/value lengths and protocol-defined per-entry overhead.

In other words, if a repetitive token compresses well on the wire under HPACK, that **does not mean** the application or HTTP/2 endpoint must accept an oversized decoded header.

### 4.3. HTTP/3

HTTP/3 uses QPACK and exposes `SETTINGS_MAX_FIELD_SECTION_SIZE` to advertise field-section size limits under HTTP/3 rules.

As with HTTP/2, never conflate:

- Compressed bytes on the wire.
- Decoded field-section size.
- Memory/parser limits of servers, gateways, and backends.

A deployment might receive requests at a CDN over HTTP/3, forward them over HTTP/2, and finally reach the backend over HTTP/1.1. **Each leg can enforce different limits.**

### 4.4. Header compression is not a workaround for limits

```mermaid
flowchart TD
    A["Large Authorization and Cookie strings"] --> B["HTTP/2 HPACK or HTTP/3 QPACK"]
    B --> C["Wire header bytes may compress"]
    C --> D["Proxy/server decodes back into field section"]
    D --> E{"Decoded fields within limit?"}
    E -- "No" --> F["Reject / protocol error per implementation"]
    E -- "Yes" --> G["Proceed to verify access token"]
```

Never let header sizes grow unbounded assuming "HTTP/2 compresses it." Field-size limits also serve **resource protection, parser safety, and interoperability**.

## 5. Why do JWTs grow larger than expected?

### 5.1. Compact JWTs and Base64url

JWTs commonly appear in **JWS Compact Serialization**:

```text
BASE64URL(UTF8(protected_header_json)).
BASE64URL(UTF8(claims_json)).
BASE64URL(signature_bytes)
```

Three segments are joined by two dots. With unpadded Base64url, encoding raw bytes expands length by roughly **4/3×**, before adding header/segment separators.

Simple example:

- JSON payload is roughly **3,000 bytes** after UTF-8 serialization.
- The Base64url payload segment is roughly **4,000 characters**.
- Protected header and signature add further segments.
- The HTTP `Authorization` value also adds `Bearer `.

Therefore, **3 KB of JSON does not equal a 3 KB Authorization header**.

### 5.2. Signatures add size

Signature length varies with algorithm and key size. Example for standard JWS:

| Illustrative Signature Type | Typical Signature Bytes | Unpadded Base64url Length |
| --- | ---: | ---: |
| ECDSA P-256 / ES256 (JWS `R \|\| S` format) | 64 bytes | 86 chars |
| RSA 2048-bit / RS256 | 256 bytes | 342 chars |

This is purely a **size illustration**, not advice to pick algorithms solely for brevity. Algorithms must comply with **cryptographic policy, key management, and trusted profiles** with proper validation. Never switch to `alg: none` or weak algorithms to shrink headers.

### 5.3. JWE and opaque formats

Encrypted JWTs in **JWE Compact** format typically have **five segments**; total size depends on header, ciphertext, initialization vector, authentication tag, and encrypted key (by algorithm).

An **opaque access token** can be a shorter random secret string than a self-contained JWT, though **not necessarily**: length is defined by the AS and profile. Opaque tokens normally require introspection or authoritative lookup, shifting trade-offs toward latency, freshness, and revocation control.

**Never assume an opaque token is inherently safer merely because it is shorter.** It still requires high entropy, TTLs, audience binding, transport security, and state verification.

### 5.4. Claim bloat is usually the root cause

Common culprits:

| Token Content | Why Does It Bloat? | Risks Beyond Size |
| --- | --- | --- |
| `groups` with hundreds of entries | Repeated string array | Stale permissions, leaks org structure |
| `roles` across every tenant | Duplicates multiple role sets | Token may be misused across tenant boundaries |
| Per-object `permissions` | Huge ACL lists | Goes stale immediately when permissions change |
| Full `profile` | Name, email, address, metadata | Leaks personal data in readable JWTs |
| `aud` listing every API | Numerous resource identifiers | Expands blast radius if token is stolen |
| Expanded `authorization_details` | Detailed structured transaction rights | Bloated or mismatched profile claims when stuffed carelessly |
| `x5c` or key metadata in JOSE header | Long certificate/key chains | Increases header size and parser attack surface |
| Verbose claim names and values | Repeated long JSON strings | Parsing latency and log overflows |

The primary fix is **data minimization and least privilege**: which claims does the resource server genuinely need to validate the token and make a decision? Never embed entire user profiles or permission directories "to avoid calling a database" without evaluating size, freshness, and privacy.

## 6. Authorization, Cookie, body, and URL are not interchangeable

### 6.1. `Authorization: Bearer`

The standard way to present an access token to an API under OAuth 2.0 Bearer Token Usage (RFC 6750):

```http
GET /orders HTTP/1.1
Host: orders-api.example.com
Authorization: Bearer <access_token>
```

Use HTTPS/TLS, preserve the exact token value, and validate it at the resource server. Treat this header as **sensitive** in logs and traces. If a token exceeds thresholds, **shrink the token or adjust architecture/config deliberately**—never truncate the string.

### 6.2. Cookies and sessions

In web apps using a BFF, browsers can send a session cookie instead of holding OAuth access tokens directly:

```http
Cookie: __Host-session=<opaque_session_id>; locale=vi
```

The BFF holds access/refresh tokens server-side and calls APIs per architecture. A session ID can be much shorter than a claim-heavy JWT, yet this is an **architectural trade-off**, not simply "shoving the JWT into a cookie."

Cookies face limits from both **browsers and servers**; sending many cookies together can swell the `Cookie` header. `HttpOnly`, `Secure`, and `SameSite` mitigate distinct threats, yet **do not increase header budgets**.

Responses emitting multiple `Set-Cookie` headers or large cookie values can also hit **response** or browser storage limits.

### 6.3. Request bodies

Under OAuth, refresh tokens are typically sent in the **form body** of requests to the token endpoint, e.g.:

```http
POST /token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<encoded_refresh_token>
```

Note:

- This is the **token endpoint protocol**, not a substitute for sending access tokens to the Orders API.
- Form bodies follow dedicated percent/form-encoding rules; never apply URL parsers blindly to `Authorization` headers.
- Moving credentials into the body **does not eliminate leakage risk**; bodies also require TLS, log masking, size limits, and policies.

RFC 6750 describes a form-encoded body method for presenting bearer tokens under strict conditions, yet **you should not alter an API's contract merely to dodge header limits**. Prefer the `Authorization` header whenever possible.

### 6.4. URL/query string: not a fix

**Never** move access tokens from headers to queries:

```text
DO NOT DO THIS:
https://orders-api.example.com/orders?access_token=<secret>
```

Tokens in URLs risk exposure in:

- Browser history and clipboards.
- Reverse proxy/CDN/access logs.
- Telemetry, analytics, screenshots, and issue trackers.
- Monitoring systems, caches, and certain `Referer` contexts.

URLs also have **their own length limits**, risking `414 URI Too Long`. Percent-encoding or Base64url never turns a URL into a secret.

### 6.5. Cookies, Authorization, and duplicate tokens

Never allow ambiguous authentication inputs to be mixed arbitrarily: a request carrying User A's `Authorization` alongside User B's cookie requires an **explicit authentication policy**. Avoid custom schemes that "stitch together" tokens or chunks from multiple headers or cookie fragments outside well-defined, secured profiles.

## 7. The effective limit is the **weakest hop** on the path

A production request typically traverses multiple components:

```mermaid
flowchart LR
    B["Browser / Client"] --> C["CDN / WAF"]
    C --> R["Reverse proxy / Load balancer"]
    R --> G["API gateway / Ingress"]
    G --> A["Backend / Framework"]
    A --> V["Token validator / Introspection"]
```

Each hop may:

- Cap total header bytes.
- Cap a single field or field count.
- Inject `Forwarded`, tracing, correlation IDs, or internal metadata.
- Translate HTTP/3 ↔ HTTP/2 ↔ HTTP/1.1.
- Strip, merge, or normalize fields per policy.
- Reject requests before they reach the application.

**The effective transport budget cannot exceed the tightest hop limit** minus actual accompanying headers and overhead.

### 7.1. Multi-layer illustrative example

Suppose a deployment has these **hypothetical** thresholds:

| Component | Total Request Header Limit (Illustrative) |
| --- | ---: |
| CDN/WAF | 16 KiB |
| API gateway | 8 KiB |
| Backend HTTP server | 12 KiB |

Along this path, the gateway has an **8 KiB** ceiling and may reject first. Still, verify whether each layer counts bytes/fields identically, and whether **the gateway or proxy injects extra headers before forwarding to the backend**. These numbers **are not defaults of any specific product**.

Raising only the backend from 12 KiB to 32 KiB leaves requests failing at the gateway's 8 KiB limit.

### 7.2. Gateway-added metadata consumes budget too

For instance, a gateway injects:

```http
X-Request-Id: <correlation_id>
Traceparent: <trace_id>
Forwarded: for=<client_identifier>;proto=https
X-Internal-Policy-Context: <signed_metadata>
```

These additions aid observability and routing while still consuming header space. If an external internet caller sends headers matching internal names, the gateway must **strip or authenticate origin** before minting trusted context; this touches both header size and **identity/authorization spoofing**.

Avoid exploding JWT claims into dozens of `X-User-*` headers or a huge JSON header. Besides inflating size, that introduces **spoofed-header trust risks** and widens data exposure.

### 7.3. Why does it pass locally yet fail in production?

Local testing often hits the backend directly, bypassing CDNs, WAFs, and gateways. A test targeting only a Servlet or Spring handler **cannot measure** upstream layer limits.

A request rejected by a proxy may **never appear in backend access logs**, so debugging solely inside controllers or JWT validators will miss the root cause.

## 8. Establish a header budget before optimizing

### 8.1. Approximate formula

For ASCII/Bearer requests over HTTP/1.1:

```text
Total request-header bytes
  ≈ Authorization field
  + Cookie field
  + client headers (Accept, User-Agent, Origin...)
  + tracing/forwarding fields
  + HTTP formatting overhead

Authorization value bytes
  ≈ len("Bearer ") + token ASCII bytes
  ≈ 7 + token bytes
```

In HTTP/2 and HTTP/3, apply the **corresponding field-section accounting rules**, never applying HTTP/1.1 line math to wire-compressed bytes.

Planning approach:

```text
Allowable token size
  <= smallest_effective_header_limit
     - worst_case_other_headers
     - gateway_added_headers
     - protocol/accounting_overhead
     - safety_margin
```

This is an **operational budget**, not a universal RFC formula. Measure and test actual thresholds in your concrete deployment.

### 8.2. Example with an 8 KiB threshold

Suppose a gateway **caps total decoded request headers around 8 KiB (8,192 bytes)**. The team budgets:

| Component | Example Budget |
| --- | ---: |
| Cookies and session headers | 2,200 bytes |
| Standard headers (Accept, User-Agent, Origin, etc.) | 900 bytes |
| Tracing and gateway metadata | 600 bytes |
| Reserve for variance/overhead | 1,000 bytes |
| **Remaining for Authorization** | **3,492 bytes** |

Simple arithmetic: `8,192 - 2,200 - 900 - 600 - 1,000 = 3,492` bytes.

Because the `Authorization` field includes its name, delimiters, and `Bearer `, the token itself **must stay comfortably below 3,492 bytes**—you cannot fill all 3,492 bytes with the token alone.

Moreover, if browsers send extra cookies or gateways add metadata, the budget shrinks. Some implementations also add fixed per-field overhead. **Measure actual worst cases** rather than treating this example as a production standard.

### 8.3. KB, KiB, and byte units

- `1 KB` typically denotes 1,000 bytes in decimal notation.
- `1 KiB` = 1,024 bytes.
- `8 KiB` = 8,192 bytes.

Product documentation uses `k`/`K` according to each vendor's convention. In operations, specify **exact bytes** and measurement rules to avoid off-by-unit surprises.

## 9. Shrinking JWT size with security priorities intact

### 9.1. Include only claims the resource server needs

An overly broad payload:

```json
{
  "iss": "https://auth.example.com",
  "sub": "employee-123",
  "aud": "https://orders-api.example.com",
  "scope": "orders:read",
  "roles": ["role-a", "role-b", "role-c"],
  "all_group_memberships": ["hundreds-of-groups"],
  "full_user_profile": {"address": "...", "phone": "..."},
  "permissions_for_every_tenant": {"...": ["..."]}
}
```

Not a real token; descriptive strings are abbreviated. In principle, the Orders API may only need:

```json
{
  "iss": "https://auth.example.com",
  "sub": "employee-123",
  "aud": "https://orders-api.example.com",
  "iat": 1900000000,
  "exp": 1900000900,
  "scope": "orders:read"
}
```

**Reminder:** This only illustrates claim reduction; JWT access tokens under RFC 9068 carry additional profile requirements that must be honored. Never strip `iss`, `aud`, `exp`, or mandatory fields just to save bytes.

### 9.2. Do not embed complete group/permission lists

Instead of embedding hundreds of groups/roles:

1. Define **minimal scopes** for the access token and specific audience.
2. Use a stable subject identifier such as `(iss, sub)` so the resource server maps to data when needed.
3. Look up business permissions from an **authoritative source** or policy service backed by caching with proper TTL/invalidation.
4. Include group/role claims **only when genuinely needed**, well-defined, and within tested budgets.
5. Strip sensitive attributes that do not serve API authorization decisions.

Removing a role claim from a token is an improvement only if **the API still performs proper authorization**. Never shrink JWTs by omitting permission checks.

### 9.3. Consider opaque access tokens

In architectures with suitable introspection, opaque tokens can:

- Keep the access token string short.
- Move claims and metadata out of HTTP requests.
- Let the AS manage token state centrally.

However, the RS must rely on **authenticated introspection/lookup**, checking audience, scope, `active` status, lifetime, and current policy. Introspection caching can introduce revocation lag and added complexity.

Self-contained JWTs excel at local verification; opaque tokens hide claim structure from clients and can shorten transport strings. Choose based on **security model and operations**, not character count alone.

### 9.4. BFF and server-side sessions

In browser apps, a BFF can keep OAuth access and refresh tokens **on the server**. The browser sends only an opaque session cookie with sufficient entropy:

```mermaid
sequenceDiagram
    participant Browser
    participant BFF
    participant API as Orders API
    Browser->>BFF: Cookie: session=<short_opaque_id>
    BFF->>BFF: Look up session and OAuth token server-side
    BFF->>API: Authorization: Bearer <access_token>
    API->>API: Verify token, aud, exp, scope, and permissions
    API-->>BFF: Result
    BFF-->>Browser: Data
```

A BFF can shrink credentials **on the browser → BFF leg**, yet BFF → Orders API must still fit `Authorization` within **backend path** limits. A BFF does not magically erase HTTP limits.

Session cookies require proper `Secure`, `HttpOnly`, `SameSite`, CSRF defense, and session/revocation controls. Never move a huge access token into a cookie assuming the problem vanished.

### 9.5. Should JWTs or claims be compressed?

Do not invent a "compressed JWT" expecting the RS to decompress upon receipt:

- Interoperability with standard libraries and token profiles breaks.
- Decompression introduces resource/parser DoS vectors.
- Compressing data alongside secrets carries side-channel leakage risks in certain contexts.
- Wire compression in HTTP/2 and HTTP/3 **does not bypass decoded field-section limits**.

Certain token standards define profile-specific compression, yet **you should never tack on ad-hoc compression** as a "patch" for bloated tokens. Prefer **claim minimization, vetted token profiles/formats, or architectural refactoring**.

## 10. HTTP responses when headers are too large

### 10.1. `431 Request Header Fields Too Large`

HTTP status **431** indicates the server refuses to process the request because **header fields are too large**, whether due to **a single field** or the aggregate of fields.

Generic response example:

```http
HTTP/1.1 431 Request Header Fields Too Large
Content-Type: application/json
Cache-Control: no-store

{
  "error": "request_header_too_large",
  "message": "Request exceeded header limits."
}
```

Illustrative response; servers or proxies may emit HTML, plaintext, empty responses, or protocol-level resets. Never assume every hop returns JSON or `431`. With size failures, the request **may never even reach application code**.

### 10.2. Easily confused status codes

| Code / Situation | Typical Meaning | Distinction |
| --- | --- | --- |
| **431** | Request header fields too large | Most accurate for header limits |
| **400** | Bad Request | May reflect header syntax errors or product-specific mapping of size limits |
| **413** | Content Too Large | Normally request **content/body**, not for general header overflows |
| **414** | URI Too Long | Request target/URL too long, e.g., bloated query string |
| **401** with `invalid_token` | API rejected invalid token | Bad signature, audience, expiry, etc., after receipt and validation |
| **403** with `insufficient_scope` | Valid token lacking granted permission | Not a size error |
| **5xx** from proxy | Upstream or configuration failure | Insufficient proof of header overflow; inspect traces/gateway logs |

An application receiving `431` **must not enter an infinite token-refresh loop**. If new tokens still carry bloated claims, the error simply repeats. Nor is `431` a signal that the token was revoked or needs broader scopes.

### 10.3. Securing error responses and logs

Never respond with:

```json
{
  "error": "header_too_large",
  "offending_header": "Authorization: Bearer <full_secret>"
}
```

Echoing tokens into error bodies or logs for "debugging" leaks credentials. Instead, record **byte sizes**, field group names if needed, request ID, and rejecting hop under internal access controls; never log raw `Authorization`, `Cookie`, or refresh tokens.

When guiding clients, return a generic "request headers exceeded limit" message and advise updating sessions/apps **without asking users to send tokens** to support.

## 11. Enforcing limits as a DoS defense layer

Header limits are not merely compatibility quirks. They protect systems against:

- Requests carrying **thousands of header fields** exhausting parser CPU/memory.
- Extremely long header fields driving excessive memory allocations.
- Oversized or malformed JWTs forcing decoders, crypto routines, and JSON parsers into heavy work.
- Many connections dripping headers slowly to tie up connection slots.
- Headers small on the wire under compression that expand dramatically upon decoding.
- Tracing/logging pipelines inadvertently persisting huge payloads and sensitive credentials.

Coordinated defense layers:

1. **Edge/proxy limits:** aggregate size, per-field size, field count, and timeouts.
2. **Backend HTTP parser limits:** never assume the edge is the sole entry path.
3. **Auth middleware limits:** accept only the expected scheme/profile and a single valid credential, enforcing token length caps before parsing/verification.
4. **JWT/JSON parser limits:** bound structure, size, algorithms, claim counts, and nesting depth where supported.
5. **Rate limits and resource quotas:** prevent malformed requests from exhausting CPU or crypto budgets.
6. **WAF/caching/logging policies:** protect secrets and prevent caching private responses out of context.

**Never configure unlimited thresholds just to "let every token pass."** Any limit increase requires threat modeling, capacity planning, and load testing.

### 11.1. Truncating headers is the wrong handling

If a token is truncated before reaching the validator, signature verification or opaque matching fails. Worse, it creates parser differentials:

- Proxy sees one value; backend sees another.
- One layer picks the first `Authorization` header; another picks the last or concatenates them.
- Cache keys or identity contexts become corrupted.

**Never silently truncate `Authorization` or `Cookie` to fit a buffer.** When headers exceed published thresholds, **reject explicitly** before business processing.

### 11.2. Duplicate Authorization headers

Malicious/ambiguous request example:

```http
Authorization: Bearer <token_A>
Authorization: Bearer <token_B>
```

Never write logic that "takes the first token if the second is too large" or "joins two fields into one token." HTTP layers handle duplicate fields differently; for `Authorization`, use standard middleware and **reject ambiguous credential requests** per policy to prevent gateway–backend confusion.

Cookies can also have duplicate names or values, causing session confusion across differing parsers. Security reviews must cover **ambiguous fields and parser differentials**, not merely length.

## 12. Application-level limits in Java: last line of defense, not a substitute for edge controls

Conceptual Java Servlet example:

```java
import jakarta.servlet.http.HttpServletRequest;
import java.util.Enumeration;

public final class HeaderBudgetExample {
    // EXAMPLE POLICY VALUE only, not a universal HTTP limit.
    private static final int MAX_AUTH_VALUE_ASCII_BYTES = 4096;

    private HeaderBudgetExample() {}

    public static boolean isAuthorizationHeaderWithinBudget(
            HttpServletRequest request
    ) {
        Enumeration<String> values =
                request.getHeaders("Authorization");

        if (!values.hasMoreElements()) {
            return true; // absence handled separately by authentication.
        }

        String value = values.nextElement();
        if (values.hasMoreElements()) {
            return false; // reject ambiguous duplicate credentials.
        }

        if (value == null ||
                value.length() > MAX_AUTH_VALUE_ASCII_BYTES) {
            return false;
        }

        // Illustrative ASCII check; rejects non-ASCII characters.
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            if (c < 0x20 || c > 0x7e) {
                return false;
            }
        }

        return true;
    }
}
```

**Limitations of this snippet:**

- Measures and checks **only one header value assuming ASCII**, not the entire field section or a full Bearer parser.
- Does not verify JWT signatures, issuer, audience, expiry, or scope.
- Cannot reveal whether headers were **rejected by a proxy/CDN before reaching the Servlet**.
- Does not replace HTTP server/parser **aggregate field** limits.
- `4096` is purely illustrative; applications must configure limits aligned with their real budget and token standards.

In production, use **authentication middleware/JWT validators supporting bounded input sizes**, paired with edge/server configuration. Never parse Bearer tokens via non-compliant manual string splitting.

### 12.1. Reject oversized tokens before the decoder

Defense sequence should be:

```text
Receive request
  -> HTTP field-section limit
  -> auth header count/length/syntax check
  -> JWT/JWE/opaque profile parser
  -> cryptographic verification or trusted introspection
  -> iss/aud/exp/token-type validation
  -> scope/permission validation
  -> business operation
```

If a token already exceeds the maximum allowed size, **never spend CPU Base64url-decoding, parsing JSON, or verifying signatures** before rejecting. However, **never treat a small/valid size as proof of trustworthiness**: a compact token can still be forged or unauthorized.

### 12.2. Audit every entry path

Deployments often expose:

- Public ingress to services.
- Internal service-to-service channels.
- Cron/batch jobs calling backends directly.
- Health/admin endpoints.
- HTTP/2 gRPC gateways or protocol adapters.

If limits exist only at one ingress, alternate paths remain exposed. Internal service calls using HTTP metadata still need dedicated size and authentication policies. Never move access tokens into arbitrary metadata fields just to evade standard checks.

## 13. Diagnosing oversized-header errors without leaking tokens

### 13.1. Investigation workflow

Suppose a client reports HTTP `431` while loading orders:

1. **Locate the rejecting hop:** CDN/WAF, gateway, backend HTTP server, or application? Check request IDs and hop logs.
2. **Identify the protocol:** HTTP/1.1, HTTP/2, or HTTP/3 on each leg. Is there protocol translation?
3. **Measure total headers** using the rejecting hop's accounting rules; distinguish per-field vs. aggregate limits.
4. **Compare `Authorization` length** before/after issuer or token-profile changes without saving raw tokens.
5. **Inspect `Cookie`:** number of cookies, size of session/preference/tracking cookies, and whether domain/path scope makes browsers send excess cookies.
6. **Inspect gateway-injected headers:** tracing, forwarded, identity context, and policy metadata.
7. **Check AS token issuance:** were roles/groups/claims added, or did algorithm/profile changes lengthen tokens?
8. **Reproduce across a production-like path** using test tokens of controlled byte lengths.
9. **Fix the root cause** by minimizing claims/cookies or tuning hop configs deliberately.
10. **Monitor regressions** via header-size and `431`-rate metrics.

If the failure hits only users belonging to many groups, the culprit is likely a **JWT bloated by group memberships**. If it triggers after browsers accumulate preferences/cookies, inspect the **`Cookie` header** before blaming JWT size.

### 13.2. Never ask users to paste live tokens for debugging

Never ask for:

- Raw JWT or opaque access tokens.
- Refresh tokens.
- Complete `Authorization` headers.
- Session cookies or unredacted browser HAR captures.
- Private keys, client secrets, or intact DPoP proofs.

Instead, collect safe metadata:

```json
{
  "request_id": "req-example-42",
  "http_version_at_edge": "HTTP/2",
  "authorization_value_length_bytes": 4200,
  "cookie_value_length_bytes": 2800,
  "total_decoded_header_budget_bytes": 8192,
  "rejection_layer": "gateway",
  "response_status": 431
}
```

This is **illustrative metadata**. Record only strictly necessary fields with controlled access and retention, never treating telemetry as public data.

### 13.3. When a token suddenly spikes in size

Audit AS changes:

- Added `groups`, `roles`, `permissions`, or tenant lists.
- Changed signature algorithms producing longer segments.
- Altered JOSE headers adding `kid`/certificate chains or custom metadata.
- Added audiences or `authorization_details`.
- Returned a different token type, e.g., sending an **ID token** in `Authorization` by mistake.
- Changed claim serialization or Unicode characters affecting byte lengths.

**Never manually edit a JWT payload to shorten and reuse it**: its signature will fail validation. To shrink tokens, update **AS issuance policy** or adopt a more suitable token profile.

## 14. What to do when header limits must be raised?

Sometimes raising limits is justified, particularly when legitimate metadata is needed after token optimization. Do so in a controlled way.

### 14.1. Configuration change checklist

1. Identify **which hop is rejecting** and how it accounts for size.
2. Profile real-world sizes by percentiles/worst-case using **secret-free** telemetry.
3. Estimate per-connection/per-request RAM, CPU, and parser impact of raising thresholds.
4. Configure **per-field, aggregate, field-count, and timeout limits** within product capabilities.
5. Align CDN, WAF, proxy, gateway, and backend; avoid mismatches like 32 KiB at one layer and 8 KiB at another.
6. Update WAF rules, rate limits, and logging to guard against header-bombing.
7. Test HTTP/1.1, HTTP/2, HTTP/3, and active protocol transitions.
8. Monitor post-rollout and prepare rollback steps if `431`/`400` rates spike unexpectedly.
9. Document maximum allocated budgets for `Authorization` and `Cookie`.
10. Never raise limits solely because one user holds 2,000 roles without first applying data minimization.

### 14.2. Product-agnostic illustrative configuration

```yaml
# Pseudo-config illustrating system budget; DO NOT run verbatim.
http_request_policy:
  max_total_decoded_header_bytes: 16384
  max_authorization_value_bytes: 6144
  max_cookie_value_bytes: 4096
  max_header_field_count: 100
  reject_ambiguous_authorization: true
  mask_sensitive_headers_in_logs:
    - authorization
    - cookie
    - proxy-authorization
```

Property names and numbers **illustrate design thinking only**. To implement, consult the documentation of your actual CDN, WAF, reverse proxy, and HTTP server, select matching settings, and verify how each counts bytes.

Never assume an application-level "max Authorization length" suffices when CDNs or backends enforce different ceilings. Many products also enforce separate limits on response headers and HTTP/2/3.

## 15. Controlling cookies and response headers

### 15.1. Large cookies can push requests over budget

Browsers attach cookies matching domain/path/`SameSite` policies. An app setting:

```text
session=...
preferences=...
feature_flags=...
analytics=...
legacy_identity=...
```

sends the sum of all matching pairs in `Cookie`. As cookies accumulate or duplicate across subdomains, **total `Cookie` size** can crowd out `Authorization`.

Improvements:

- Use a **short opaque session ID**, storing bulky state server-side.
- Never cram full profiles, roles, or large JSON blobs into session cookies.
- Restrict cookie domain/path scope to prevent unnecessary transmission.
- Expire legacy cookies with matching `Name/Domain/Path` to avoid duplicate names causing ambiguity.
- Govern cookie count and which teams/scripts may create cookies.
- Never move tokens from `Authorization` into `Cookie` just to dodge limits: it is still a header.

### 15.2. Response headers and `Set-Cookie`

If responses emit many `Set-Cookie` headers, proxies or browsers may hit response or per-cookie limits. Oversized or excessive cookies may be dropped or rejected by browsers.

Therefore, test the **OAuth/BFF/session response path**, not just API requests. An authorization server returning JWTs/ID tokens in a JSON response is governed by client/AS **body limits**, whereas header limits surface when the client presents the access token in a header to the RS.

## 16. Connection to scope, audience, refresh tokens, and replay

### 16.1. A compact token without authorization checks is still dangerous

Suppose a compact access token contains:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "aud": "https://orders-api.example.com",
  "exp": 1900000900,
  "scope": "orders:read orders:write"
}
```

The API must still verify:

- Issuer and signature/introspection.
- Audience matching Orders API specifically.
- Expiration and revocation status when required.
- Scope required for the action.
- Current permissions on the tenant, order, or record.
- DPoP/mTLS proof if the token is sender-constrained.

**Shrinking a JWT must never mean skipping mandatory security checks.** Removing groups/roles from the token may require live policy lookups at the RS.

### 16.2. Access tokens and refresh tokens take different paths

Refresh tokens are normally presented to the **AS token endpoint** in the request body per OAuth 2.0; they are not credentials for the Orders API. Never solve a header overflow at the RS by sending a **refresh token** instead of an access token.

Refresh tokens may enforce **rotation, reuse detection, and family revocation**. Those protect the refresh lifecycle, yet do not shorten the `Authorization` header of an already-issued access token.

### 16.3. Preventing theft and replay

Header size limits help mitigate certain DoS vectors, yet **do not prevent bearer token theft**. Other layers remain mandatory:

- HTTPS/TLS for requests carrying tokens.
- Keeping tokens out of URLs, logs, and telemetry.
- Access tokens with tight audience/scope and appropriate lifetimes.
- Revocation or state checks when needed.
- Sender-constraining such as **DPoP (RFC 9449)** or **mTLS-bound tokens (RFC 8705)** where supported by the profile.
- Validating proof/nonce replay protection, timestamps, and keys per PoP rules.

A shorter JWT sent over unencrypted HTTP or logged in access logs **is no safer**.

## 17. Header-size and token transport test matrix

Use **test tokens only**, never production credentials. Limits below illustrate a **test deployment**, not Internet-wide standards.

| Test Case | Expected Result | What It Verifies |
| --- | --- | --- |
| Compact JWT with valid `iss/aud/exp/scope` | Request reaches validator and passes authz | Transport and token validation |
| Compact JWT with wrong `aud` | RS rejects authentication | Valid size does not imply valid token |
| JWT exceeding per-Authorization limit | Rejected cleanly without truncation | Per-field limit |
| Authorization within limit combined with many cookies | May be rejected by aggregate limit | Total request headers |
| Single ultra-long field | Rejected before parser/token crypto | Resource protection |
| Many small fields exceeding aggregate limit | Rejected by field-section limit | Aggregate field section |
| Thousands of header fields | Rejected by count/size policy | Header-bombing |
| HTTP/1.1 header line near/above limit | Matches product config | Per-line vs. total |
| HTTP/2 HPACK compresses well yet decoded fields exceed limit | Cannot bypass decoded field-size limit | Compression does not bypass validation |
| HTTP/3 QPACK with decoded field section over limit | Rejected per HTTP/3 policy | Field-section size |
| CDN limit smaller than backend limit | CDN rejects; backend logs nothing | Identifying weakest hop |
| Gateway adds tracing pushing request over backend limit | Backend or upstream rejects | Budget accounts for added headers |
| Legacy cookies growing in size | Alert/cleanup functions properly | Cookie budget |
| Duplicate `Authorization` with two different tokens | Rejected per policy | Avoiding ambiguous credentials |
| Control characters / newlines in headers | Malformed request rejected | Header injection / parser hardening |
| Token truncated by misconfigured layer | Access denied, alert raised | No truncated tokens accepted |
| JWT payload with hundreds of groups | Byte growth measured; minimization prioritized | Claim bloat |
| JWS profile changes signature algorithm | Size re-measured; crypto policy intact | Signing-size budget |
| Switching JWT access tokens to opaque by design | RS uses trusted introspection and verifies audience | Format trade-off |
| API returns `431` | Client avoids infinite refresh loops | Error handling |
| API returns `401 invalid_token` | Client distinguishes auth failure | No confusion between 401 and 431 |
| API returns `403 insufficient_scope` | Client does not substitute refresh token at RS | Proper authorization |
| Token in query instead of header | Policy detects/rejects | No URL workarounds |
| Short BFF session cookie with large backend access token | Both Browser→BFF and BFF→API tested | No overlooked hops |
| Large `Set-Cookie` response | Response/browser limits observed | Bidirectional limits |
| Error handler exposes live token in response/log | Test **fails** | Zero credential leakage |
| Client trickles oversized headers slowly | Timeouts/rate limits block cleanly | Resource exhaustion |
| Request over alternate internal path | Limits and auth still enforced | No edge bypass |
| Raising gateway limit from 8 to 16 KiB | All hops and load re-tested | Change management |
| Connection dropped after edge rejection | Client handles error by category without sending secrets to debug | Safe client fallback |

### 17.1. Boundary testing

Suppose a hop enforces a limit of **L** bytes under its accounting rules. Issue requests **generated with test data** at:

```text
L - 2 bytes:  verify success path when other checks pass
L - 1 bytes:  verify just below threshold
L bytes:      verify exact boundary per actual policy
L + 1 bytes:  verify rejection
L + 2 bytes:  verify rejection and safe logging
```

Note that **HTTP layers count bytes differently**, so generate requests with test harnesses capable of measuring bytes before and after protocol translation. For validly signed JWTs, you cannot simply pad arbitrary characters onto a token; have a **test issuer mint real tokens with controlled claims**, or separate HTTP-limit tests from signature tests.

### 17.2. Integration tests must span multiple hops

Do not rely solely on MockMvc Java handler tests or unit tests on an `Authorization` string. Test through a production-like CDN/proxy/gateway chain (or equivalent staging) including `Cookie` headers and tracing metadata.

For HTTP/2 and HTTP/3, test **decoded field-section limits** and protocol transitions as well. Requests rejected before reaching the JVM will never show up in Java middleware logs.

## 18. Real-world scenario: user groups push tokens over the limit

An employee belongs to 20 groups at login:

```text
JWT payload:     small
Authorization:   small
Cookie:          stable
Outcome:         200 if authorized
```

An administrator is assigned 500 organizational groups:

```text
JWT payload:     large due to groups[]
Authorization:   grows significantly after Base64url
Cookie:          unchanged
Outcome:         431 at gateway (under illustrative config)
```

The team might feel tempted to raise limits system-wide. Better analysis asks:

1. Does the Orders API genuinely need 500 group names to evaluate `orders:read`?
2. Can the AS issue access tokens with **exact audience and scopes**, omitting the full group directory?
3. Can group memberships live in a policy service with proper caching and revocation?
4. Are ID tokens and access tokens being mixed up, or is profile data leaking into ATs?
5. Are unneeded cookies/sessions eating into the budget?
6. If limits truly must rise, are CDN/gateway/backend aligned and security/load-tested?

**Expected outcome:** Shorter tokens carrying less sensitive data, aligned with least privilege, while the API continues enforcing accurate data permissions. When the resource server needs live membership data, query a protected authority rather than stuffing everything into the token.

## 19. Operational checklist

1. **Right token:** Does the API accept only profile-compliant access tokens, rejecting ID/refresh tokens used to dodge header issues?
2. **Right location:** Are tokens sent in the Authorization header or standards-compliant contract, never in URLs?
3. **Right size:** Are per-field, aggregate headers, field count, and safety margins budgeted?
4. **Right protocols:** Have HTTP/1.1, HTTP/2, HTTP/3, and actual translations been tested?
5. **Right hops:** Are CDN/WAF/proxy/gateway/backend limits documented and coordinated?
6. **Minimal JWT:** Does the AS avoid embedding unnecessary full group/role/profile lists?
7. **Mandatory claims:** Does optimization preserve issuer, audience, expiry, token type/profile, and verifiable permissions?
8. **Cookies:** Are bloated session/cookie JSON blobs, legacy cookies, and wide domain/path scopes eliminated?
9. **DoS protection:** Are header limits paired with parser bounds, timeouts, and rate limits?
10. **No truncation:** Are oversized requests rejected cleanly rather than arbitrarily truncating/splitting `Authorization`?
11. **Ambiguous headers:** Are duplicate credentials or Cookie/Authorization conflicts blocked per policy?
12. **Secret safety:** Are logs, traces, and errors free of raw tokens, cookies, and `Authorization` headers?
13. **HTTP errors:** Do clients distinguish `431`/`400`/`414` from `401`/`403` without infinite refresh loops?
14. **Limit changes:** Are CPU/RAM/WAF impacts and load tests evaluated before raising thresholds?
15. **Least privilege:** Are access tokens scoped tightly in scope/audience/TTL while the API enforces live resource permissions?
16. **Observability:** Are header-size distributions, per-hop errors, JWT claim changes, and regression alerts monitored?
17. **End-to-end tests:** Have multi-group users, multi-cookie requests, proxy-injected headers, and internal bypass paths been tested?

## 20. Summary

**Header size limits are an HTTP security and interoperability constraint**, not a random JWT quirk. When JWT access tokens carry bloated claims, `Authorization: Bearer ...` grows faster than expected due to Base64url, signatures, and metadata. Simultaneously, `Cookie`, tracing, and gateway-injected headers consume the same budget. The effective ceiling is set by the **tightest hop**, varying across HTTP/1.1, HTTP/2, HTTP/3, and specific deployments.

The durable solution is **minimal token design, byte measurement at the right layer, full-path testing, and controlled limit configuration**. Never truncate tokens, move credentials into URLs, add ad-hoc JWT compression, or drop issuer/audience/scope validation to save bytes. Where appropriate, adopt **opaque tokens, policy lookups, or server-side BFF sessions** aligned with your threat model.

Finally, **fitting cleanly inside a header** only completes the transport layer. The resource server must still validate the issuer, signature or introspection, audience, expiration, scope, live permissions, and controls against stolen-token replay per policy.

## Standards for further reading

- **RFC 9110 — HTTP Semantics:** HTTP field semantics, operational limits, and response codes.
- **RFC 9112 — HTTP/1.1:** framing, request line, and header field representation.
- **RFC 9113 — HTTP/2:** field sections, HPACK, and `SETTINGS_MAX_HEADER_LIST_SIZE`.
- **RFC 9114 — HTTP/3:** QPACK and `SETTINGS_MAX_FIELD_SECTION_SIZE`.
- **RFC 6585 — Additional HTTP Status Codes:** `431 Request Header Fields Too Large`.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** presenting access tokens via HTTP Authorization and associated risks.
- **RFC 7515 — JSON Web Signature (JWS):** Base64url/JWS Compact Serialization and signatures.
- **RFC 7519 — JSON Web Token (JWT):** JWT claims, `iss`, `aud`, `exp`.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** appropriate claims/profile for JWT access tokens.
- **RFC 7662 — OAuth 2.0 Token Introspection:** verifying metadata for opaque tokens.
- **RFC 6265 — HTTP State Management Mechanism:** cookies and Cookie/Set-Cookie handling rules.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** protecting access/refresh tokens and preventing OAuth abuse.
