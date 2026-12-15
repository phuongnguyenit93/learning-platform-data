# Canonical Path

A **canonical path** is an HTTP path representation defined by a uniform contract so that the client and server compute **the exact same byte sequence** when signing and verifying requests with HMAC. If a client signs `/v1/orders/42` yet a gateway or router dispatches the request to a different resource, either the signature fails or the verifier validates one path while the handler executes another.

This lesson belongs to the **Canonical request** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. In HMAC request authentication using a shared secret, the canonical path is one component of the canonical request alongside the HTTP method, query, signed headers, body digest, timestamp, nonce, and audience. HMAC verifies the integrity of the **signed bytes**; the server must still manage key rotation, replay protection, and authorization on the actual target resource.

> **Principle:** No single path normalization is safe for every HTTP API. Define precisely which path representations are accepted, enforce the exact same contract across client–gateway–verifier–router, and reject requests that different components could interpret differently.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish raw path, decoded path, canonical path, query, authority, and the route executed by the framework.
2. Explain bugs arising from duplicate slashes, dot segments, percent-encoding, Unicode, and double decoding.
3. Design a versioned canonical path contract with explicit acceptance and rejection rules.
4. Build a Java validator that preserves path bytes under a strict contract.
5. Incorporate the canonical path into an HMAC request signature alongside method, query, headers, and body digest.
6. Verify path handling at proxy/gateway boundaries and reconcile it with the actual router.
7. Separate path integrity guarantees from replay protection, key rotation, and authorization.

## 2. Where Does the Path Sit in an HTTP Request?

Consider this request:

~~~http
POST /v1/orders/42?dryRun=false HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"status":"confirmed"}
~~~

| Component | Value | Part of canonical path? |
| --- | --- | --- |
| Method | `POST` | No, signed as its own component |
| Authority/host | `api.example.test` | No; can be protected via audience or authority policy |
| **Path** | `/v1/orders/42` | **Yes** |
| Query | `dryRun=false` | No; signed as canonical query |
| Body | JSON `{"status":"confirmed"}` | No; typically bound via body digest |
| Fragment | `#section` | No; URL fragments are not transmitted to the HTTP server in a normal request-target |

In HTTP/1.1, a normal request-target uses **origin-form** `/path?query`. Proxies may receive **absolute-form** such as `https://api.example.test/path?query`. HTTP/2 generally represents path and query inside the `:path` pseudo-header. Forms like `CONNECT host:port` and `OPTIONS *` have different semantics; a REST API contract may forbid them.

The essential requirement is selecting one consistent logical path after handling the request-target form properly—**never turning the full URL or query into the path**.

### 2.1. Raw Path Differs from Decoded Path

~~~text
Raw path:      /v1/files/a%2Fb
Decoded path:  /v1/files/a/b
~~~

If `%2F` is an encoded byte inside a filename, the two strings can have different segment counts and meanings. If the router treats `/` as a delimiter, `a/b` ceases to be a single segment value.

| Data source | What must be verified |
| --- | --- |
| Raw request-target at HTTP edge | Whether the exact URI representation sent by the client was preserved |
| `HttpServletRequest.getRequestURI()` | Usually returns the undecoded path per Servlet API, though proxies/containers may still rewrite it |
| `java.net.URI.getRawPath()` | Preserves percent escapes on the URI object |
| `java.net.URI.getPath()` | Returns the decoded path, which can lose distinguishing information |
| Framework route variable | May have undergone decoding, matching, path normalization, or context-path stripping |

**Never use a parsed route variable as proof that the path bytes received from the internet had that form.** Define the boundary state in which the verifier receives the path.

## 3. Canonical Path Is a Security Decision

HMAC-SHA256 or HMAC-SHA384 operates strictly on bytes. It does not know whether `/v1/orders/./42` is equivalent to `/v1/orders/42`. That equivalence depends on the URI contract, gateway, and router.

Three problem categories to distinguish:

- **Same resource, different bytes:** `/users/%7Ealice` and `/users/~alice` may reach the same resource yet produce different HMACs if both sides use differing raw paths.
- **Different resources collapsed into one canonical path:** the verifier collapses `//` or lowercases characters while the router distinguishes those paths.
- **Verifier and handler interpret differently:** the verifier validates a path containing `%2E%2E`, then the routing layer decodes it to `..` and dispatches to another route.

Two invariants to achieve:

**Invariant 1 — verify the right resource:** Requests the router treats as distinct actions or resources must never accidentally share the same canonical request due to overly broad normalization.

**Invariant 2 — execute what was verified:** After the HMAC check, no out-of-contract rewrite may divert the request to an unverified route or resource.

A canonical path contract must be tested against the real HTTP router. Unit testing only the string-concatenation helper is insufficient.

## 4. Common Sources of Ambiguity

### 4.1. Duplicate Slashes and Trailing Slashes

~~~text
/v1/orders/42
/v1//orders/42
/v1/orders/42/
~~~

One framework may collapse these into the same route; another treats them as distinct. Unless the API needs to support them, **reject duplicate slashes** and trailing slashes (except root `/`) rather than silently rewriting the request.

### 4.2. Dot Segments

~~~text
/v1/orders/./42
/v1/orders/../admin
/v1/orders/%2E%2E/admin
~~~

`.` and `..` path elements can be processed by URI dot-segment removal rules. An encoded dot `%2E` can become `.` after decoding. If the verifier and router apply operations in different orders, a request can pass a path check yet reach a different resource.

For APIs that do not need dot segments, reject both literal forms and escaped forms that could become dot segments; never allow multi-pass decoding that later turns `%252E%252E` into `..`.

### 4.3. Percent-Encoding

Percent-encoding represents a byte as `%HH` with two hexadecimal digits. Notable cases:

| Path | Issue |
| --- | --- |
| `/files/a%2Fb` | Encoded slash can alter segment structure |
| `/files/a%5Cb` | Encoded backslash may be treated as a separator by some components |
| `/users/%7Ealice` | Escaped unreserved character (`~`) may be normalized |
| `/files/%252F` | Encoded percent sign risks double decoding |
| `/x/%2e%2e/y` | Escaped dot can become a parent segment |
| `/x/%ZZ` | Invalid percent escape |
| `/x/%00` | Encoded NUL poses risks to parsers and native layers |

Under URI rules, **unreserved characters** are `A-Z`, `a-z`, `0-9`, `-`, `.`, `_`, `~`. Reserved characters such as `/` have structural meaning in paths; never auto-decode reserved escapes if doing so alters routing.

A contract supporting encoded paths must specify hex letter casing, whether escaped unreserved characters are decoded, how reserved characters, UTF-8, and escaped percent/dot/slash are handled, and the exact number of decoding passes allowed. **Normally, multiple passes of percent-decoding should never occur.**

### 4.4. Unicode and Normalization

Two visually identical strings can have different Unicode byte sequences: precomposed characters (NFC) versus a base letter plus combining mark. When placed in a URI, UTF-8 bytes are typically percent-encoded.

If an API permits Unicode paths, it must define **valid UTF-8**, whether Unicode normalization (e.g., NFC) applies, escaping rules, and resource name comparison. When only technical IDs are used, an ASCII-only contract is far easier to implement and audit.

Never apply path lowercasing, `trim()`, or Unicode normalization on one side unless the other side enforces the exact same rule.

### 4.5. Semicolons, Backslashes, and Character Casing

~~~text
/v1/orders;active=true/42
/v1/orders/42
/V1/Orders/42
~~~

Some frameworks treat `;` as matrix parameters, or handle backslashes differently. Many routers treat paths as case-sensitive. The contract must state explicitly whether `;`, backslashes, whitespace, and control characters are allowed or rejected, and whether case is **preserved or folded**. To avoid ambiguity, reject unnecessary forms.

### 4.6. Query Is Not Canonical Path

~~~text
/v1/orders?status=open
/v1/orders?status=closed
~~~

These two requests share the **same path** yet differ in query. When `status` affects the data, the query must be signed in **canonical query**; never ignore query differences just because canonical paths match.

## 5. Choosing a Canonicalization Policy

There are two main approaches:

| Approach | Handling | Benefit | Trade-off |
| --- | --- | --- | --- |
| **Accept only one canonical form** | Validate raw path; reject variants | Clear contract, minimizes parser differentials | May not support Unicode or escaped paths |
| **Normalize equivalent forms** | Parse/normalize into one canonical path | Flexible for diverse clients | Must prove every decode/encode step matches the router and gateway |

This lesson illustrates the first approach with **CanonicalPathV1**. This is an intentionally restrictive sample contract; it does not imply every HTTP URI must obey these constraints.

## 6. CanonicalPathV1 Contract: Unreserved ASCII, No Percent-Encoding

Suppose a REST API uses only technical resource IDs and routes:

~~~text
GET    /v1/orders/42
POST   /v1/orders
DELETE /v1/orders/42
GET    /v1/health
~~~

Rules of `CanonicalPathV1`:

1. Must begin with `/`; root `/` is valid.
2. Segments cannot be empty; allow only ASCII `A-Z`, `a-z`, `0-9`, `-`, `.`, `_`, `~`.
3. No `//` and no trailing slash except root.
4. Whole segments `.` or `..` are rejected; dots inside a segment such as `report.v2` are permitted.
5. **Reject all `%` signs**: V1 forbids percent-encoding and performs no URL decoding.
6. Reject backslashes, `;`, whitespace, control characters, NUL, and non-ASCII characters.
7. Query marker `?` and fragment marker `#` must not appear in the path validator's input.
8. Paths are case-sensitive; never auto-lowercase.
9. Maximum length, e.g., **2,048 ASCII bytes**, checked before computing HMAC.
10. **The canonical path is the validated path verbatim.** Never mutate input and sign a path the client did not send.

### 6.1. Accepted and Rejected Examples

| Input path | V1 result | Reason |
| --- | --- | --- |
| `/` | Accepted | Root |
| `/v1/orders/order-42` | Accepted | Unreserved segments |
| `/v1/files/report.v2` | Accepted | Dot inside segment is valid |
| `/V1/Orders` | Syntactically accepted | Case preserved; router may return 404 |
| `/v1/orders/` | Rejected | Trailing slash |
| `/v1//orders` | Rejected | Empty segment |
| `/v1/./orders` | Rejected | `.` segment |
| `/v1/../admin` | Rejected | `..` segment |
| `/v1/%2E%2E/admin` | Rejected | Contains percent escape |
| `/v1/files/a%2Fb` | Rejected | Encoded slash unsupported |
| `/v1/files/%252Fb` | Rejected | Double encoding unsupported |
| `/v1/orders;active=true` | Rejected | `;` outside allowed character set |
| `/v1/đơn-hàng` | Rejected | Unicode outside V1 scope |
| `/v1/orders?status=open` | Rejected if fed raw into path validator | Query must be handled separately |

**Syntax validation does not imply a valid route or authorized access.** `/v1/admin` can conform to V1 syntax yet still receive 404 from the router or 403 from authorization.

### 6.2. Why Reject Instead of "Fixing" the Path?

Suppose `/v1/orders/../admin` is received. Stripping `..` automatically and signing `/v1/admin` causes the verifier to alter the resource requested by the client. That might be valid under another protocol, yet in V1 we **explicitly reject**.

Important limitation: If a proxy already collapsed `..` into another path before the verifier sees the request, the backend validator cannot recover the original bytes. Therefore, define the raw-path extraction boundary and configure the gateway accordingly.

## 7. When a Real System Needs Percent-Encoding or Unicode Paths

A `CanonicalPathV2` supporting filenames or Unicode can follow these steps:

1. Read the raw path at a trusted boundary; validate the syntax of each `%HH` before decoding.
2. Standardize uppercase hex for signing (`%2F` instead of `%2f`) or reject non-canonical forms.
3. Optionally normalize escaped unreserved bytes to literal characters per contract.
4. **Do not automatically decode encoded slashes/backslashes** into path separators; if unnecessary, reject `%2F` and `%5C`.
5. Handle escaped dots, percent signs, and double encoding so they cannot become dot segments under any subsequent decoding pass.
6. Reject NUL, control characters, and invalid UTF-8 byte sequences.
7. If Unicode is allowed, specify UTF-8/NFC or alternative comparison rules explicitly; re-encode into a deterministic URI form.
8. Ensure verifier and router process the exact same representation, with no additional decoding passes downstream.
9. Run differential tests on every pair of equivalent or non-equivalent representations.
10. Version changes to path parsing/canonicalization instead of silently altering code.

URI character rules and percent-encoding are defined in **RFC 3986**. However, deciding whether to permit encoded slashes, Unicode, or matrix parameters in a given API remains an **application contract** choice that no generic library function can make alone.

### 7.1. Avoid `URLDecoder` for Arbitrary Paths

In Java, `java.net.URLDecoder` is designed for form encoding and turns `+` into a space. That must not be imposed on arbitrary HTTP URI paths:

~~~text
Raw path:           /files/a+b
After form decode:  /files/a b
~~~

Similarly, `java.net.URI.normalize()` or `java.nio.file.Path.normalize()` cannot substitute for HTTP canonical path design. Filesystem paths and HTTP URI paths are distinct data types with different rules.

## 8. Canonical Path Inside the HMAC Signing Contract

HMAC protects the canonical request byte sequence. An illustrative contract using HMAC-SHA256 may specify:

~~~text
HMAC-REQUEST-V1
<UPPERCASE_METHOD>
<CANONICAL_PATH_V1>
<CANONICAL_QUERY>
audience:<SERVICE_ID>
content-type:<CANONICAL_CONTENT_TYPE>
x-key-id:<KEY_ID>
x-timestamp:<UNIX_SECONDS>
x-nonce:<NONCE>
body-sha256:<LOWERCASE_SHA256_HEX>
~~~

Lines are joined by **LF** (`\n`) with no trailing LF; the entire canonical text is UTF-8 encoded. `X-Signature` is the HMAC output and is excluded from the signed string itself.

The contract separately specifies canonicalization for query, signed headers, and body digest. Never assume "signing the path is enough" when query, method, or body can alter the resource or action.

### 8.1. HTTP Request Example

~~~http
POST /v1/orders/order-42?dryRun=false HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a-k3
X-Timestamp: 1790000000
X-Nonce: 6bfb21974a08417199273b09ca49a3ec
X-Signature: <base64url-hmac-sha256>

{"status":"confirmed"}
~~~

The canonical path is `/v1/orders/order-42`. Under the example query rules, the canonical query is `dryRun=false`. Canonical text:

~~~text
HMAC-REQUEST-V1
POST
/v1/orders/order-42
dryRun=false
audience:orders-api
content-type:application/json
x-key-id:partner-a-k3
x-timestamp:1790000000
x-nonce:6bfb21974a08417199273b09ca49a3ec
body-sha256:<64-hex-characters>
~~~

`<64-hex-characters>` must be replaced with the **actual SHA-256 of the raw UTF-8 body bytes**. The client uses the secret matching `partner-a-k3`:

~~~text
canonicalBytes = UTF8(canonicalText)
tag = HMAC-SHA256(K_mac, canonicalBytes)
X-Signature = Base64URLWithoutPadding(tag)
~~~

Changing `order-42` to `order-43` while keeping the old tag must fail verification. Even if the client holds a valid secret and computes a new signature for order 43, the server must still check **authorization to access order 43**.

## 9. Java 17: Validating `CanonicalPathV1`

A good V1 validator returns the string untouched if valid rather than altering input. Example:

~~~java
import java.util.regex.Pattern;

public final class CanonicalPathV1 {
    // "/" or unreserved ASCII segments separated by a single "/".
    private static final Pattern ALLOWED =
            Pattern.compile("/(?:[A-Za-z0-9._~-]+(?:/[A-Za-z0-9._~-]+)*)?");

    private static final int MAX_BYTES = 2048;

    private CanonicalPathV1() {}

    /**
     * rawPath must be separated from query by the HTTP adapter
     * without out-of-contract router decoding/normalization.
     */
    public static String validate(String rawPath) {
        if (rawPath == null
                || rawPath.length() < 1
                || rawPath.length() > MAX_BYTES
                || !ALLOWED.matcher(rawPath).matches()) {
            throw new IllegalArgumentException("Invalid canonical path");
        }

        if (!rawPath.equals("/")) {
            String[] segments = rawPath.substring(1).split("/", -1);
            for (String segment : segments) {
                if (segment.equals(".") || segment.equals("..")) {
                    throw new IllegalArgumentException("Invalid canonical path");
                }
            }
        }

        // ASCII-only, so UTF-8 byte count equals rawPath.length().
        return rawPath;
    }
}
~~~

Examples:

~~~java
CanonicalPathV1.validate("/");                    // valid
CanonicalPathV1.validate("/v1/orders/order-42");  // valid
CanonicalPathV1.validate("/v1/files/report.v2");  // valid

// The following calls throw IllegalArgumentException:
CanonicalPathV1.validate("/v1//orders");
CanonicalPathV1.validate("/v1/orders/");
CanonicalPathV1.validate("/v1/../admin");
CanonicalPathV1.validate("/v1/%2E%2E/admin");
CanonicalPathV1.validate("/v1/files/a%2Fb");
CanonicalPathV1.validate("/v1/orders?dryRun=false");
~~~

**Note:** Input to the validator must be the exact raw path at the chosen verifier boundary. If the gateway already stripped a prefix or decoded `%2F`, the validator cannot verify that the original client-sent path was unaltered.

### 9.1. Reading the Path from a Servlet Adapter

Example in a Servlet application:

~~~java
// Assumes gateway/container has not rewritten outside contract.
String rawPath = request.getRequestURI();
String canonicalPath = CanonicalPathV1.validate(rawPath);
String rawQuery = request.getQueryString(); // handled separately
~~~

`getRequestURI()` typically returns the URI without query, yet you must verify the behavior of your container, context path, and proxy. Never replace it with `getPathInfo()` or route variables that may already have been decoded or mapped.

### 9.2. Feeding the Validated Path into HMAC

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SignedCanonicalRequest {
    private SignedCanonicalRequest() {}

    public static byte[] canonicalBytes(
            String method,
            String rawPath,
            String canonicalQuery,
            String contentType,
            String keyId,
            long timestampSeconds,
            String nonce,
            byte[] rawBody) throws GeneralSecurityException {

        String path = CanonicalPathV1.validate(rawPath);
        String bodyHex = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(rawBody));

        // Components outside path must be validated/encoded first,
        // disallowing CR/LF from making the multi-line canonical text ambiguous.
        String text = String.join("\n",
                "HMAC-REQUEST-V1",
                method,
                path,
                canonicalQuery,
                "audience:orders-api",
                "content-type:" + contentType,
                "x-key-id:" + keyId,
                "x-timestamp:" + timestampSeconds,
                "x-nonce:" + nonce,
                "body-sha256:" + bodyHex);

        return text.getBytes(StandardCharsets.UTF_8);
    }

    public static String sign(
            byte[] secret, byte[] canonicalBytes)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        byte[] tag = mac.doFinal(canonicalBytes);
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(tag);
    }

    public static boolean verify(
            byte[] secret, byte[] canonicalBytes,
            String signature) throws GeneralSecurityException {

        if (signature == null ||
                !signature.matches("[A-Za-z0-9_-]{43}")) {
            return false;
        }

        byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder().decode(signature);
        } catch (IllegalArgumentException malformed) {
            return false;
        }

        if (supplied.length != 32 ||
                !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(supplied).equals(signature)) {
            return false;
        }

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        byte[] expected = mac.doFinal(canonicalBytes);
        return MessageDigest.isEqual(expected, supplied);
    }
}
~~~

This is **illustrative code**, not a complete HTTP verifier. `method`, `canonicalQuery`, `contentType`, `keyId`, and `nonce` must be validated and normalized separately; forbid CR/LF inside components placed into the multi-line format. Never accept the secret from the caller, never assign a principal merely upon path validation, and never proceed to business logic solely because `verify(...)` returns `true`.

In a real system, the server must also enforce key status, timestamp checks, atomic nonce claiming, and authorization. Requests with large bodies require streaming body hashes and size/timeout limits to prevent resource exhaustion.

## 10. Gateways, Proxies, and Trust Boundaries

~~~mermaid
flowchart LR
    C[Client] --> G[Reverse Proxy / API Gateway]
    G --> V[HMAC Verifier]
    V --> R[Router]
    R --> H[Business Handler]
~~~

Common gateway transformations:

- Stripping a `/public` prefix before forwarding to the backend.
- Decoding `%2F`, `%2E`, removing dot segments, or collapsing `//`.
- Stripping or adding trailing slashes; handling URL case differences.
- Translating HTTP/2 `:path` to an HTTP/1.1 request-target.
- Adding `X-Forwarded-Prefix` or `X-Original-URI` headers.
- Retrying requests to another node.

### 10.1. Verifying HMAC at the Gateway

The gateway can verify the **raw path before rewriting** and forward the authenticated principal to the backend. When doing so:

1. The gateway must use the exact canonical path contract and key records.
2. The gateway strips client-supplied principal headers and sets trusted internal identity metadata.
3. The gateway–backend connection is secured so callers cannot bypass the gateway.
4. Mapping between the signed path and post-rewrite handler must be tested; rewrites must never route requests to resources outside the verified scope.

### 10.2. Verifying HMAC at the Backend

If the backend verifies HMAC itself, the gateway must preserve the signed path components or provide an **explicitly defined mapping** known to both client and verifier.

Example:

~~~text
Client calls:       /public/v1/orders/42
Gateway forwards:   /v1/orders/42
~~~

If the client signs `/public/v1/orders/42` while the verifier uses `/v1/orders/42`, the MAC fails. Never resolve this by arbitrarily trying multiple prefixes until a signature matches.

`X-Original-URI`/`X-Forwarded-Prefix` may only be trusted if set by a trusted gateway that strips internet-supplied values over a protected internal channel. Never use client-declared "original path" headers as the signed path.

### 10.3. Parser Differential

~~~text
Client sends:  /v1/tenants/A/%2E%2E/B/orders/42
Verifier:      sees raw path containing %2E%2E
Router:        decodes and dispatches to /v1/tenants/B/orders/42
~~~

Such a request can cause the verifier and router to disagree on the resource. Under contract V1, **it must be rejected at the undecoded boundary**. If a proxy already transformed it before the boundary, fix the configuration/architecture so ingestion and processing share the same boundary.

## 11. Canonical Path Does Not Replace Replay Protection and Authorization

HMAC over a canonical path only protects the signed path bytes. A valid request can still be **replayed verbatim**.

### 11.1. Timestamp and Nonce

The contract should sign `X-Timestamp` and `X-Nonce` alongside path, method, and body digest. The server:

1. Verifies the timestamp falls within the allowed window and is protected by HMAC.
2. Only after the MAC passes, records the nonce in a **shared replay store** via an atomic put-if-absent operation.
3. Rejects reused nonces; TTL must cover the entire window during which the request remains acceptable.
4. When the store fails, enforces a defined security policy; sensitive operations should fail closed.

Even when retries generate fresh nonces and signatures, payment or order operations still need **idempotency** to avoid duplicate business execution.

### 11.2. Key Rotation

A principal may be issued two key IDs during key transition:

~~~text
partner-a-k2 -> secret v2, RETIRING
partner-a-k3 -> secret v3, ACTIVE
~~~

The verifier looks up the exact key ID, checks status/audience/algorithm, and selects the corresponding secret. Never probe all keys or multiple path normalizations to find a valid signature. When the canonicalization version changes, **version the contract and test the migration**, rather than silently changing rules on one side.

### 11.3. Authentication Differs from Authorization

Client A holding a genuine secret can validly sign a request:

~~~http
DELETE /v1/tenants/tenant-B/orders/42 HTTP/1.1
X-Key-Id: tenant-A-partner-k3
X-Timestamp: 1790000000
X-Nonce: 6bfb21974a08417199273b09ca49a3ec
X-Signature: <valid-tag>
~~~

The path can satisfy V1 and the HMAC can match key A. **That does not mean A is allowed to delete tenant B's order.** After authentication, the backend must check principal, action, tenant, and resource against server-side policy/ownership. HMAC and canonical path never grant permissions.

## 12. Canonical Path Test Matrix

Testing must cover the **validator**, the **HTTP verifier/router**, and the **real path through proxy/gateway**.

| Test | Input or action | Expectation under V1 |
| --- | --- | --- |
| Root | `/` | Accepted |
| Valid path | `/v1/orders/order-42` | Preserved verbatim |
| Dot in segment | `/files/report.v3` | Accepted |
| Trailing slash | `/v1/orders/` | Rejected |
| Double slash | `/v1//orders` | Rejected |
| Dot segment | `/v1/./orders` | Rejected |
| Parent segment | `/v1/../admin` | Rejected |
| Encoded dot | `/v1/%2E%2E/admin` | Rejected |
| Encoded slash | `/v1/files/a%2Fb` | Rejected |
| Encoded backslash | `/v1/files/a%5Cb` | Rejected |
| Double encoding | `/v1/files/%252Fb` | Rejected |
| Invalid escape | `/v1/%ZZ` | Rejected |
| Unicode | `/v1/đơn-hàng` | Rejected per V1 |
| Matrix parameters | `/v1/orders;all=true` | Rejected |
| Backslash | Path containing backslash | Rejected |
| Different case | `/V1/Orders` | Case preserved; route policy decides |
| Overly long path | Exceeding 2,048 ASCII bytes | Rejected |
| Query inside path | `/v1/orders?status=open` | Rejected; query must be split separately |
| Path altered after signing | `/orders/42` changed to `/orders/43`, old tag kept | HMAC fails |
| Method/query altered | Old tag kept, signed method/query changed | HMAC fails |
| Body altered | Flip one raw body byte | HMAC fails when digest is signed |
| Expired timestamp | Request too old | Freshness rejected |
| Replay | Resend request twice with same nonce | Duplicate rejected |
| Concurrent replay | Two nodes receive same nonce | At most one passes atomic nonce gate |
| Revoked key | Properly signed with old secret | Rejected |
| Gateway strips prefix | External and internal paths differ | Contract handles explicitly or rejects |
| Gateway decodes encoded slash | Proxy turns `%2F` into `/` | Prevent non-V1 input from passing edge checks |
| Verifier/router mismatch | Verifier and handler receive different routes | Test must catch it |
| Valid MAC, wrong tenant | Client A accesses tenant B | Authorization denies |

### 12.1. Differential Tests Between Representations

Pairs to include in testing:

~~~text
/a/b     and /a//b
/a/b     and /a/./b
/a/b     and /a/%2e/b
/a/b     and /a%2Fb
/a/b     and /a%252Fb
/a/b     and /A/b
/a/~user and /a/%7Euser
~~~

V1 must reject forms with `%`, duplicate slashes, or dot segments; differing-case paths remain two distinct byte sequences. For V2, each pair needs an **explicit normalization or rejection decision tested at the router**.

### 12.2. End-to-End Observability

In test environments, compare:

~~~text
Raw request-target at gateway
    -> Raw path received by verifier
    -> Canonical path/bytes fed into HMAC
    -> Final route and resource ID
    -> Authorization decision
~~~

Internal telemetry may log a checksum of canonical bytes and error codes for debugging; avoid logging secrets, sensitive bodies, or full requests that remain replayable.

## 13. Scenario: Gateway Changes Prefix

A partner signs and sends:

~~~http
POST /public/v1/orders/42 HTTP/1.1
Host: api.example.test
X-Key-Id: partner-a-k3
X-Timestamp: 1790000000
X-Nonce: 6bfb21974a08417199273b09ca49a3ec
X-Signature: <base64url-tag>
~~~

Gateway rewrites:

~~~text
/public/v1/orders/42 -> /v1/orders/42
~~~

If the client signs the external path while the backend verifies the internal path, the tag mismatches. Two solutions exist:

**Verify before rewrite:** The gateway verifies the external signed path and passes a trusted principal to the backend. The gateway must also ensure the handler mapping is controlled.

**Verify after rewrite under a defined contract:** Client and verifier agree on which path is signed, the gateway forwards metadata strictly from a trusted boundary, and the final route corresponds to the verified path. Never trust self-declared "original path" headers from the internet.

In both approaches, test paths containing `%2F`, `..`, and `//` to prove a non-V1 input cannot be normalized away and accidentally accepted.

## 14. Common Mistakes

### 14.1. Using a Decoded Path in the Verifier While Signing Raw Path

**Consequence:** Signature mismatch or verifier/router disagreeing on the resource. **Fix:** Choose one path representation aligned with the contract and one clear signing/verification boundary.

### 14.2. Trying Multiple Normalizations Until MAC Matches

**Consequence:** Uncontrolled expansion of accepted request forms. **Fix:** Enforce exactly one canonical path contract per version; reject ambiguous forms.

### 14.3. Signing Only the Path, Omitting Method/Query

**Consequence:** Callers can alter the action or critical parameters while keeping the tag valid. **Fix:** Sign method, path, query, and all business-impacting signed fields.

### 14.4. Trusting Caller-Sent `X-Original-URI`

**Consequence:** Verifier validates one path while backend processes another. **Fix:** Trust only metadata set by a trusted proxy, stripping untrusted input at the edge.

### 14.5. Using Filesystem Normalization for URIs

**Consequence:** `Path.normalize()` can behave differently from HTTP URIs and routers. **Fix:** Design a dedicated URI path contract; filesystem access still requires independent path-traversal controls.

### 14.6. Treating a Valid Canonical Path as Access Permission

**Consequence:** Clients holding a valid secret can still request out-of-scope resources. **Fix:** After HMAC and freshness checks, enforce authorization by principal, action, resource, and tenant.

## 15. Self-Practice Exercises

1. **Path classification:** Under V1, explain why `/v1/files/report.v3` is valid whereas `/v1/./files`, `/v1/%2E%2E/admin`, and `/v1/orders/` are rejected.
2. **Java unit tests:** Write tests for `CanonicalPathV1.validate()` covering root, different cases, Unicode, escaped slashes, dot segments, backslashes, and oversized paths.
3. **Golden canonical request:** Using the sample request in Section 8, compute the raw body SHA-256, build the UTF-8 canonical bytes, and verify client and server obtain identical bytes and signatures.
4. **Gateway:** Set up client → gateway rewriting `/public` → backend. Verify that the final route matches the signed path and that encoded/dot/slash variants are rejected per V1.
5. **Authorization:** When a tenant A principal calls `DELETE /v1/tenants/B/orders/42`, distinguish the conditions for a valid HMAC from the conditions requiring authorization denial.

## 16. Implementation Checklist

- [ ] Canonical path contract is versioned with explicit acceptance and rejection rules.
- [ ] Path is separated from method, authority, query, and body.
- [ ] Raw path extraction sits at a trusted boundary; all rewrites prior to the verifier are understood.
- [ ] Rules exist for duplicate slashes, trailing slashes, dot segments, casing, and semicolons.
- [ ] Rules exist for percent-encoding, encoded slash/dot/percent, double decoding, and Unicode.
- [ ] No silent input mutation in a contract that accepts only a single canonical form.
- [ ] Verifier, router, and handler share the same route/resource semantics.
- [ ] HMAC signs method, canonical path, query, audience, and key headers/body.
- [ ] Key ID and timestamp/nonce are signed; nonce store is atomic across instances.
- [ ] Key rotation has clear IDs/versions; secrets are protected and revoked per policy.
- [ ] TLS protects connections; original/forwarded headers are trusted only when set by a trusted proxy.
- [ ] Authorization by principal/action/resource/tenant runs before business logic.
- [ ] End-to-end tests through the real gateway compare signed paths against final handlers.

## 17. Self-Check Questions

1. **Is canonical path the same as canonical request?** No, it is one component inside the canonical request.
2. **Why shouldn't `/a%2Fb` automatically be treated as `/a/b`?** Because an encoded slash may be data inside a segment, whereas a literal slash is a segment separator.
3. **Why does V1 reject `/a/../b`?** To avoid altering path structure before signing and reduce divergence from the router.
4. **Should `URLDecoder` be used for all URI paths?** No; it applies form encoding rules such as turning `+` into a space.
5. **Why does canonicalization need versioning?** Because changing escaping or normalization alters the signed bytes.
6. **Does HMAC over a valid path prevent replay?** No; timestamp, nonce, and a replay store are required.
7. **What can gateway prefix stripping do to HMAC?** Cause the backend's path to differ from the path the client signed.
8. **Are a valid canonical path and valid HMAC sufficient for access?** No; resource and principal authorization are required.
9. **Why are unit tests for the canonicalizer insufficient?** Because gateways, HTTP parsers, and routers can handle paths differently.
10. **Does V1 permit Unicode or `%2F` in paths?** No; V1 accepts only unreserved ASCII literal segments.

**Conclusion:** The canonical path defines **exactly which path is bound into the HMAC request signature**. Security comes from an explicit byte contract enforced consistently across signer, verifier, gateway, and router. Test the real HTTP pipeline, sign all critical request components, and continue enforcing replay protection, key management, and authorization as distinct protective layers.
