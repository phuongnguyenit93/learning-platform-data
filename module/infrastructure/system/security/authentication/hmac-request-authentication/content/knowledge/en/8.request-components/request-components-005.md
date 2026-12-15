# Headers

## 1. The Role of HTTP Headers in HMAC Request Authentication

An HTTP request consists of a **method**, **URI**, **headers**, and optionally a **body**. In HMAC-based authentication, the client uses a **shared secret** to sign an agreed representation of the components settled by both parties, known as the **canonical request**. The server reconstructs that exact representation and compares the HMAC to detect modifications and authenticate the holder of the secret.

Headers are especially important because they can carry both **security parameters** and **information controlling how the request is processed**. For example:

```http
POST /v1/payments?merchantId=m-42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: client-42
X-Key-Id: key-2026-11
X-Timestamp: 1795856400
X-Nonce: Xo0hNWXh3NgFhNz71xtsqQ
X-Signature: <base64-hmac-sha256>

{"orderId":"O-42","amount":250000,"currency":"VND"}
```

Values in `<...>` are **placeholders**; the timestamp and nonce are illustrative data. In practice, the sender must use the current timestamp and a fresh nonce for every signature.

In the **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`** module, we design HTTP request authentication with HMAC using a shared secret and a canonical request comprising method, URI, headers, or body per the signing contract, while addressing replay protection with timestamp/nonce, key rotation, proxies/gateways, and the distinction between authentication and authorization. This **Headers** lesson in the **Request components** chapter clarifies **which headers must be signed**, **how to convert headers into canonical bytes**, and **how to avoid discrepancies across client–gateway–server**.

One point to keep clear from the outset: **a header present in an HTTP request is not automatically protected by HMAC**. If a header affects how the request is interpreted or executed in business logic yet is excluded from the signing contract, an external actor can alter its value without changing the HMAC.

## 2. Classifying Headers by Security Responsibility

| Header or Header Group | Role | Should It Be in the Signing Input? |
| --- | --- | --- |
| `X-Client-Id` | Identifies the client to look up key configuration | **Yes** in the illustrative contract; must also be bound to the corresponding key |
| `X-Key-Id` | Selects the shared secret version | **Yes**, to bind the key version to the request |
| `X-Timestamp` | Signing time, supports replay bounding | **Yes**, if used for replay protection |
| `X-Nonce` | Fresh value for a single signing | **Yes**, if used for replay protection |
| `Content-Type` | Specifies how the server interprets the body | **Yes**, when it affects parsing/content validation |
| `Idempotency-Key` | Identifies a single business intent | **Yes or equivalent protection** when it affects actions |
| `X-Merchant-Id`, `X-Tenant-Id` if present | Selects resource/tenant | **Yes**, if used for routing or authorization |
| `Host` / HTTP/2 `:authority` | Identifies public authority/target | Protect when meaningful for tenant/routing; requires a proxy-handling contract |
| `Content-Encoding` | Specifies body content encoding | Protect or lock down policy; critical when body is compressed |
| `X-Signature` | Carries the generated HMAC tag | **Do not include directly in the message being signed** as it creates a circular dependency |
| `Connection`, `Transfer-Encoding`, `Via` | Hop-by-hop framing or network metadata | Usually not signed directly in application contracts; must still be validated at the HTTP stack |
| `X-Forwarded-For`, `X-Forwarded-Host` | Metadata potentially set by proxies | Do not trust self-declared data from the Internet; use only under a defined trust boundary |
| `User-Agent`, `Accept-Encoding` | Client info/content negotiation | Sign only when genuinely needed and governed by stable rules |

This table is a **design guide**, not a universal standard requiring every HMAC API to use these header names. `X-*` names are illustrative only. A real protocol may use `Authorization` or another schema; what matters is that **both parties use the same contract and the same signature length/encoding**.

### 2.1. Signed headers vs. unsigned headers

**Signed headers** are the set of headers whose names and values go into the canonical request. A header outside that set can still be processed by the server, yet changing it **does not invalidate the HMAC**.

For example, if the server selects the tenant via `X-Tenant-Id` while the client signs only method, path, and body, an attacker can alter `X-Tenant-Id` in a signed request. The signature remains valid, yet the affected target has changed. The fix is to protect the tenant field with the signature or derive the tenant solely from the **authenticated principal** and reject any contradiction.

An unsigned header can also be **legitimately** modified by a proxy, such as `Via`. Do not sign every header "just to be safe," because values that change per network hop frequently cause valid requests to fail across gateways. Classify headers based on your **threat model and request path**.

### 2.2. Can the signature header sign itself?

Suppose a client wants to put `X-Signature` into the canonical request without knowing the signature yet: the signature in turn depends on the canonical request. That creates a circular dependency with no well-defined generation process.

In practice, signing contracts **exclude the signature header itself** from the signed input, while optionally protecting other related parameters such as `keyId`, algorithm version, signed header list, and timestamp. The server must **not** trust an algorithm name or tag length requested arbitrarily by the client and downgrade signature verification.

## 3. Canonicalization Issues: Header Names and Header Values

HTTP field names are case-insensitive. For many headers, values may contain optional leading/trailing whitespace; frameworks may render fields differently. Meanwhile, HMAC operates on **exact bytes**. Consequently, client and verifier need canonicalization rules detailed enough to produce identical output.

### 3.1. Normalizing header names

These two lines represent the same HTTP field name:

```http
Content-Type: application/json
content-type: application/json
```

A common choice for signing contracts is to convert **header names to ASCII lowercase**:

```text
Content-Type       -> content-type
X-Client-Id        -> x-client-id
X-Key-Id           -> x-key-id
X-Timestamp        -> x-timestamp
X-Nonce            -> x-nonce
```

A header name is an HTTP token and must not contain spaces, newlines, or illegal delimiters. **Normalizing the name** does not mean you may also convert the **value** to lowercase.

### 3.2. Normalizing header values

`Content-Type: application/json` and `Content-Type: APPLICATION/JSON` may be interpreted identically by software under media-type rules, yet the two values have different bytes. An HMAC contract can accept them under the same signature only if it **explicitly specifies** a corresponding value normalization step.

Decisions that must be written down clearly:

- Are leading/trailing `SP`, `HTAB` whitespace stripped? How?
- Are consecutive spaces inside a value collapsed? For which headers?
- Is a comma-containing value a list or a single string? May it be sorted?
- Which values are case-sensitive? May Unicode encoding be changed?
- For multiple lines with the same field name, are they treated as a list, rejected, or is one selected?
- How is an absent header represented differently from an empty-valued header?

**Rule for this lesson:** to keep complexity bounded, the sample contract signs only **five mandatory headers**, each **appearing exactly once**, with values restricted to printable ASCII, stripping only leading/trailing ASCII `SP`, **without collapsing internal spaces**, and rejecting `CR`, `LF`, `HTAB`, and control characters. This is an **example rule** and should not be applied mechanically to every valid HTTP header value.

Normalize only values designated by the contract. A library that automatically calls `String.trim()`, `strip()`, or lowercases values outside the contract can break signature compatibility.

## 4. Duplicate Headers, List Values, and the Risk of Divergent Interpretation

HTTP allows certain fields to have list syntax, so intermediaries sometimes **combine multiple lines with the same name** into a comma-separated value. However, **not every header is permitted to be combined**; for sensitive headers such as timestamp, nonce, key ID, signature, and Content-Type, accepting multiple values without an explicit contract can create contradictions between verifier, gateway, and business layer.

Suspicious request example:

```http
X-Client-Id: client-A
x-client-id: client-B
X-Timestamp: 1795856400
X-Timestamp: 1795856500
```

If the verifier picks the first value while the business application or gateway picks the last value, the layers will **authenticate different data**. Do not write logic that "takes the first header" for sensitive fields and hope another framework does the same.

Under the illustrative contract:

1. After comparing names in ASCII lowercase, **each signed header must appear exactly once**.
2. If a required header is missing, illegally empty, or multi-valued, **reject the request**.
3. If the HTTP framework already merged values before your code inspects them, determine whether it still exposes enough information to detect duplicates. When safe detection is impossible, configure the **gateway/HTTP server to reject duplicates at the earliest boundary**.
4. Do not split on commas for a header specified as single-valued; for list-type headers, define a **dedicated algorithm** if you decide to sign them.

Beyond duplicates, the parser must block **CR/LF injection** and obsolete header line folding (*obs-fold*) if unsupported by the contract. An illegal newline can inject a synthetic "new header" into the canonical sequence, breaking boundaries between signed fields.

## 5. Illustrative Signing Contract with a Fixed Set of Signed Headers

Consider the API:

```http
POST /v1/payments?merchantId=m-42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: client-42
X-Key-Id: key-2026-11
X-Timestamp: 1795856400
X-Nonce: Xo0hNWXh3NgFhNz71xtsqQ
X-Signature: <base64-hmac-sha256>

{"orderId":"O-42","amount":250000,"currency":"VND"}
```

Define contract **`HMAC-SHA256-V1`** with these rules:

1. Body is the **exact JSON UTF-8 bytes sent**; `bodyHash` is lowercase hex of `SHA-256(bodyBytes)`.
2. Method is `POST`. Path and query in the example are the agreed **raw public request target**: `/v1/payments` and `merchantId=m-42`. The gateway does not alter them before the verification point. For percent-encoded characters or complex queries, the protocol needs clearer rules.
3. Required headers, ordered **lexicographically in ASCII** by lowercase name: `content-type`, `x-client-id`, `x-key-id`, `x-nonce`, `x-timestamp`.
4. Each header has exactly one value; trim leading/trailing `SP` spaces, do not change internal whitespace. `Content-Type` must equal `application/json` exactly.
5. The signed headers list is joined with semicolons, in the exact order above.
6. The canonical request consists of **11 lines**, joined by `LF` bytes, **with no trailing LF**.
7. Sign with `HMAC-SHA-256(sharedSecret, UTF8(canonicalRequest))`; transmit the **full 32-byte tag** as standard padded Base64 in `X-Signature`.

Canonical request:

```text
HMAC-SHA256-V1
POST
/v1/payments
merchantId=m-42
content-type:application/json
x-client-id:client-42
x-key-id:key-2026-11
x-nonce:Xo0hNWXh3NgFhNz71xtsqQ
x-timestamp:1795856400
content-type;x-client-id;x-key-id;x-nonce;x-timestamp
<sha256-hex-of-bodyBytes>
```

**Note:** the placeholder on the last line must be replaced with the actual digest. Do not use this simulated data as a currently valid request. In the contract above, `Content-Type` and all five headers enter the signature, whereas `X-Signature` **does not enter** the message used to generate the signature itself.

### 5.1. Why is there a `signedHeaders` line?

The header-name list line explicitly states the exact set of fields both sides intend to sign. When a contract uses a fixed set, the server already knows this set from version `HMAC-SHA256-V1`, yet recording it in the canonical request makes test vectors explicit.

**Never let the client drop important headers** by sending an arbitrary `signedHeaders` list. If multiple signed header sets are supported, the server must enforce a **fixed allowlist per version, endpoint, and client**, disallowing arbitrary protection downgrades.

### 5.2. How should other fields be handled?

The example does not yet sign `Host` and `Idempotency-Key` because this contract illustrates five headers only. **In a real payment integration**, if host/public authority, idempotency key, or other headers affect routing/target/business effect, you must **extend the contract version to sign them** or prove they are derived from authenticated data and cannot be spoofed.

Do not silently add headers to the V1 canonical request before the verifier supports them; release a corresponding version and test vector.

## 6. Java 17+: Canonicalizing Headers per Contract

A canonicalization function should be **pure**: it takes headers parsed at the proper boundary, validates them, and returns a deterministic string. It does not fetch secrets itself, compute HMAC before all required data is known, or silently alter out-of-contract values.

The Java 17+ code below implements **the headers portion** of the `HMAC-SHA256-V1` contract above. The `Map<String, List<String>>` input assumes **duplicate values are preserved**. Real applications must ensure the HTTP stack/gateway does not merge duplicates prior to calling it.

```java
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.regex.Pattern;

public final class SignedHeaderCanonicalizer {
    // Fixed ASCII lowercase order in contract V1.
    private static final List<String> SIGNED = List.of(
            "content-type",
            "x-client-id",
            "x-key-id",
            "x-nonce",
            "x-timestamp");

    private static final Pattern ID =
            Pattern.compile("[A-Za-z0-9._-]{1,80}");
    private static final Pattern NONCE =
            Pattern.compile("[A-Za-z0-9_-]{22}");
    private static final Pattern SECONDS =
            Pattern.compile("[0-9]{1,20}");

    private SignedHeaderCanonicalizer() {}

    public static String canonicalLines(
            Map<String, List<String>> inputHeaders) {

        Map<String, String> canonical = new HashMap<>();

        for (Map.Entry<String, List<String>> entry
                : inputHeaders.entrySet()) {
            String name = entry.getKey().toLowerCase(Locale.ROOT);
            if (!SIGNED.contains(name)) {
                continue;
            }

            // Reject duplicate headers (even with different casing).
            List<String> values = entry.getValue();
            if (canonical.containsKey(name)
                    || values == null || values.size() != 1
                    || values.get(0) == null) {
                throw new IllegalArgumentException(
                        "Duplicate/malformed signed header: " + name);
            }

            canonical.put(name, normalizeValue(values.get(0)));
        }

        if (canonical.size() != SIGNED.size()) {
            throw new IllegalArgumentException(
                    "Missing required signed headers");
        }

        if (!"application/json".equals(canonical.get("content-type"))
                || !ID.matcher(canonical.get("x-client-id")).matches()
                || !ID.matcher(canonical.get("x-key-id")).matches()
                || !NONCE.matcher(canonical.get("x-nonce")).matches()
                || !SECONDS.matcher(canonical.get("x-timestamp")).matches()) {
            throw new IllegalArgumentException("Invalid signed header");
        }

        StringBuilder result = new StringBuilder();
        for (int i = 0; i < SIGNED.size(); i++) {
            if (i > 0) {
                result.append('\n');
            }
            String name = SIGNED.get(i);
            result.append(name).append(':').append(canonical.get(name));
        }
        return result.toString();
    }

    public static String signedHeadersList() {
        return String.join(";", SIGNED);
    }

    private static String normalizeValue(String raw) {
        // Sample contract: sign printable ASCII only and trim SP at both ends only.
        int start = 0;
        int end = raw.length();
        while (start < end && raw.charAt(start) == ' ') {
            start++;
        }
        while (end > start && raw.charAt(end - 1) == ' ') {
            end--;
        }
        String result = raw.substring(start, end);
        if (result.isEmpty()) {
            throw new IllegalArgumentException("Empty signed header");
        }
        for (int i = 0; i < result.length(); i++) {
            char c = result.charAt(i);
            if (c < 0x20 || c > 0x7e) {
                // Includes CR, LF, HTAB, and non-ASCII characters.
                throw new IllegalArgumentException(
                        "Unsupported header character");
            }
        }
        return result;
    }
}
```

Example constructing sender-side header input:

```java
import java.util.List;
import java.util.Map;

Map<String, List<String>> headers = Map.of(
        "Content-Type", List.of("application/json"),
        "X-Client-Id", List.of("client-42"),
        "X-Key-Id", List.of("key-2026-11"),
        "X-Timestamp", List.of("1795856400"),
        "X-Nonce", List.of("Xo0hNWXh3NgFhNz71xtsqQ"));

String headerLines =
        SignedHeaderCanonicalizer.canonicalLines(headers);
String signedHeaderNames =
        SignedHeaderCanonicalizer.signedHeadersList();
```

**Intentional limitations of the example:** the function checks only the five signed headers and does not replace an HTTP parser or request-smuggling detection layer. Some frameworks merge duplicates into a single string `a,b`; if so, the backend cannot reliably infer how many original fields existed. The gateway or HTTP server must **reject ambiguous representations before information is lost**.

The nonce rule in the code enforces 22 unpadded Base64URL characters from 16 random bytes, yet **checks syntax only**; it does not prove the nonce has entropy or has never been used. Production systems need a CSPRNG on the sender and a replay store on the server.

### 6.1. Assembling header lines into the canonical request and HMAC

The next example illustrates joining the prepared parts into the exact **11 lines** of contract V1:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

// method/path/query come from the original request per contract at signing point.
// bodyBytes are the exact bytes sent, not re-serialized after signing.
String method = "POST";
String publicPath = "/v1/payments";
String rawQuery = "merchantId=m-42";

String bodyHash = HexFormat.of().formatHex(
        MessageDigest.getInstance("SHA-256").digest(bodyBytes));

String canonical = String.join("\n",
        "HMAC-SHA256-V1",
        method,
        publicPath,
        rawQuery,
        SignedHeaderCanonicalizer.canonicalLines(headers),
        SignedHeaderCanonicalizer.signedHeadersList(),
        bodyHash);

Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(secretBytes, "HmacSHA256"));
byte[] tag = mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8));
String signatureHeader =
        Base64.getEncoder().encodeToString(tag);
```

`bodyBytes` and `secretBytes` are supplied by the caller; the example omits the key resolver and timestamp/nonce checks. `String.join` receives `headerLines` containing internal LFs; the result still has **11 physical lines**, because the five header lines are already joined inside that element.

On the verifier side, **reconstruct the lines from the actually received request**, look up the secret by valid client and key ID, and compare the decoded tag bytes with the recomputed HMAC using a constant-time comparison such as `MessageDigest.isEqual`. Never share a single stateful `Mac` instance across concurrent requests.

## 7. Timestamp, Nonce, and Key ID Are Security-Critical Signed Headers

### 7.1. Timestamp must be signed and range-checked

`X-Timestamp` in the example is Unix time **in UTC seconds**. The server may accept when:

```text
abs(serverNowSeconds - signedTimestampSeconds) <= 300
```

Including timestamp in the canonical request prevents an adversary from **changing the timestamp while keeping the old signature**. However, a request with a valid signature can still be replayed multiple times **within the valid window** without a nonce store. Check for timestamps that are too old or too far in the future, seconds/milliseconds unit mismatches, integer overflow, and clock skew.

### 7.2. Nonce must be signed and stored for replay protection

The sender generates a fresh, unpredictable `X-Nonce`, such as 128 random bits encoded in Base64URL. After verifying the HMAC, the server must record the nonce using an **atomic insert-if-absent** operation scoped to the principal in a sufficiently consistent shared store. If the nonce already exists, the request is a replay within the protection scope and is rejected.

**Do not record the nonce before verifying the signature**, preventing attackers without the secret from consuming valid nonces. The nonce TTL must extend at least until the corresponding timestamp **can no longer be accepted by the server**, accounting for early requests and clock skew across machines.

### 7.3. Key ID supports rotation but does not prove identity

`X-Client-Id` and `X-Key-Id` are **key-lookup inputs**, not an authenticated principal before the HMAC matches. The server accepts only keys belonging to the client that are still valid. When rotating from `key-A` to `key-B`, the sender must send **matching key ID and secret versions**; using secret A with header B breaks the signature.

These fields are signed to bind key-selection metadata to the request. If a secret is compromised, an adversary can mint brand-new requests with new timestamps/nonces; replay protection does not replace key revocation and rotation procedures.

## 8. Headers Across Proxies, Gateways, and HTTP Versions

A request typically flows from client through load balancers, reverse proxies, and API gateways before reaching the backend. Each hop may **modify, add, or strip headers**. This affects the signature if any signed field is altered.

```mermaid
sequenceDiagram
    participant C as Sender
    participant G as API gateway
    participant S as Backend verifier
    C->>C: Prepare headers and canonical request
    C->>C: Sign HMAC
    C->>G: POST + signed headers + signature
    Note over G: May alter case, Host, path, or headers
    G->>S: Routed request
    S->>S: Build canonical request from specified data
    alt Same canonical bytes
        S-->>C: Signature may be valid
    else Different canonical bytes
        S-->>C: Invalid signature; inspect transformation point
    end
```

Key scenarios:

- **HTTP/1.1 and HTTP/2:** HTTP/2 uses pseudo-headers such as `:method`, `:path`, `:authority`; they are not regular header fields. The signing protocol should define **method, public target, and authority semantics** independently of how HTTP/1.1 or HTTP/2 represents them on the wire.
- **Header name casing changes:** if both sides lowercase names per contract, `Content-Type` and `content-type` yield the same canonical line.
- **Header value changes:** a gateway appending `charset=UTF-8` to `Content-Type`, stripping meaningful whitespace, or modifying business headers will break the HMAC if the rules disallow it.
- **Host and X-Forwarded-Host:** external callers can inject `X-Forwarded-Host`. The backend may use only the public authority provided by a **trusted gateway** after stripping/overwriting spoofed data from the Internet.
- **Duplicate or merged headers:** gateway and backend may interpret two values differently. For critical signed headers, reject duplicates at the boundary where original data is still visible.
- **Content-Encoding and body:** signing `SHA-256(bodyBytes)` requires both sides to agree whether body bytes are hashed **before or after decompression**. Changing encoding while keeping `Content-Type` can break the body hash or alter parsing behavior.
- **Content-Length/Transfer-Encoding:** these govern HTTP framing; they must be strictly validated by the HTTP stack/gateway to prevent inter-hop interpretation mismatches. Simply putting them into HMAC does not automatically prevent request smuggling.
- **Redirects, retries, and interceptors:** clients may modify Host, URI, or Content-Type after signing; senders should sign as close as possible to final transmission and re-sign every new request.

### 8.1. Where should verification sit?

There are two common options:

1. **Verify at the gateway before rewriting**: the gateway sees path/authority/headers under the public contract; after authentication, it passes the principal to the backend over a protected internal channel, ignoring self-declared client identity headers.
2. **Verify at the backend**: the gateway must preserve signed components or supply **trusted public-original metadata**; the backend uses the exact representation the client signed and rejects ambiguous metadata.

Do not use an arbitrary Internet-sent header like `X-Original-Host` as proof of the original URI. Trust must come from proxy configuration, internal channels, and stripping/overwriting disallowed headers.

## 9. HMAC Authentication Does Not Mean Authorization

HMAC can prove the client knows the shared secret, the canonical request is unmodified in signed fields, and the request satisfies time/nonce checks. Yet a valid client may still be **unauthorized** to access another merchant.

For example:

```http
POST /v1/payments?merchantId=m-99 HTTP/1.1
X-Client-Id: client-42
X-Key-Id: key-2026-11
X-Timestamp: <current-unix-seconds>
X-Nonce: <new-nonce>
X-Signature: <valid-signature>
```

If `client-42` is only permitted to create transactions for `m-42`, a request with a completely valid signature for `m-99` must still be **rejected at the authorization layer**. Do not infer permissions from self-declared headers like `X-Role`, `X-Tenant-Id`, or `X-Authenticated-User`. The principal is established after the server verifies the secret/key; permissions must be looked up from trusted policy or data.

Logical order:

```text
Validate input/headers -> locate candidate key
-> check timestamp -> build canonical request -> verify HMAC
-> atomically record nonce -> establish principal
-> check permissions on endpoint/merchant/resource
-> idempotency and business processing
```

**Idempotency-Key** is an example of a header that can affect business behavior after authentication. If the API allows payment-creation retries, protect the key value with a signature or equivalent trusted binding; nonce replay protection does not replace idempotency.

## 10. Common Header Pitfalls

| Symptom | Cause | Fix |
| --- | --- | --- |
| HMAC fails behind a proxy | Signed header was added/modified/removed | Compare canonical header lines at both boundaries in a test environment |
| `Content-Type` changed from `application/json` to `application/json; charset=utf-8` | Middleware appended a parameter | Agree on rules or sign after transformation |
| Signature fails only with uppercase header names | Code failed to lowercase names | Apply ASCII lowercase per contract |
| Duplicate `X-Timestamp` still accepted by verifier | Parser chose different values | Reject duplicates at ingress |
| Signature fails due to whitespace | Both sides trimmed/collapsed whitespace differently | Specify SP/HTAB rules precisely and sign exact bytes |
| Replay within 5 minutes succeeds despite valid HMAC | Has timestamp but no nonce store | Sign nonce and use an atomic replay store |
| Server reports expired timestamp | Client sent milliseconds instead of seconds | Lock down Unix seconds unit in contract |
| Fails immediately after key rotation | `keyId` mismatched with secret | Fetch key ID and secret as a pair, check validity |
| Invalid Base64 signature header | Proxy/client altered encoding or padding | Fix Base64/hex format, tag size, and syntax |
| Valid signature, modified body | Headers signed, body unprotected | Sign the body hash of raw body bytes |
| Valid signature, altered tenant | Business-relevant tenant header unsigned | Sign tenant or derive tenant from principal |
| Authorization header stripped at gateway | Verifier placed at wrong boundary | Clearly specify verification component, protect internal principal |
| Unusually long header | Missing size/length bounds | Enforce bounds at gateway and backend before HMAC |

## 11. Header Canonicalization Test Matrix

Maintain **independent test vectors** consisting of raw request, header set, canonical bytes, body hash, and expected HMAC from a test secret. This ensures Java SDKs and verifiers in other languages conform to the same contract. Letting a signing function test only its own signatures is insufficient: both sides could share the same canonicalization bug.

| Test Case | Action | Expected Result |
| --- | --- | --- |
| Valid request | All five signed headers present and valid signature | Passes authentication; proceeds to replay/authorization |
| Change header name case | `Content-Type` → `content-type` | Identical canonical header lines |
| Leading/trailing SP | `X-Client-Id:  client-42  ` | Identical value after SP trim per contract |
| Contains HTAB, CR, or LF | Inject control chars into signed header | Rejected under sample policy |
| Missing header | Omit `X-Nonce` | Rejected before verification |
| Duplicate field | Two `X-Key-Id` or two `Content-Type` | Rejected; do not pick arbitrarily |
| Modify signed header | Alter timestamp or nonce while keeping tag | Invalid HMAC |
| Modify unsigned business header | Alter unsigned tenant/merchant | Test should expose design gap; add binding |
| Modify `Content-Type` | Add `charset` or change media type | Invalid HMAC under V1 contract |
| Reorder headers on wire | Keep names and values, reorder lines | Identical canonical request since order is contract-defined |
| Wrong signature length | Send Base64 tag too short or too long | Verifier rejects by fixed tag byte length |
| Old or far-future timestamp | Valid HMAC but outside time window | Rejected by timestamp check |
| Duplicate nonce across two requests | Replay an already-processed copy | Blocked as replay by shared store |
| Concurrent duplicate nonce | Two instances receive the same nonce | At most one instance accepts |
| Rotation | Use new key, valid overlapping old key, revoked key | Only permitted keys authenticate |
| HTTP/2 through gateway | Header casing altered, pseudo-headers mapped | Verifier yields same method/path/authority per contract |
| Gateway rewrites body/path | Send through real path | Verify at proper boundary or reject explicitly |
| Client with valid HMAC for wrong merchant | Access unauthorized resource | Authorization layer denies |

### 11.1. Byte-exact tests before end-to-end tests

Fix the values of the five signed headers, method, path, query, body bytes, and a dummy secret. Compare the canonical request **byte-for-byte** on sender and verifier. Only then compare the digest and tag. If you compare only the final Base64 string when a test fails, it is hard to tell whether the error came from header-name casing, duplicate handling, raw path differences, or JSON serialization.

When diagnostic logging is needed, log error codes, request IDs, and masked data; avoid logging shared secrets, intact signatures, or sensitive bodies. A leaked copy of a validly signed request in logs can be replayed within the allowed time window.

## 12. Hands-on Exercise

A development team is designing a payment API using HMAC with the five signed headers of the `HMAC-SHA256-V1` contract. The gateway receives HTTP/2 and forwards HTTP/1.1, and the backend is written in Java 17.

Analyze:

1. The client sends `Content-Type: application/json`, and the gateway changes it to `Content-Type: application/json; charset=UTF-8`. Why might the signature fail and where should this be fixed?
2. A request contains two different `X-Client-Id` lines, but a framework merged them. Should the verifier pick the first value?
3. `X-Timestamp` is signed, but `X-Nonce` is not signed. Can an attacker alter an old request's nonce and replay it?
4. The API selects the merchant from `X-Merchant-Id`, which is not in `signedHeaders`. Does a valid HMAC signature prove the merchant header was not tampered with?
5. When the backend receives `X-Forwarded-Host` from an Internet request, can it use it directly as the public authority to build the canonical request?
6. The same request has different uppercase/lowercase header field names on client and server. If both sides accurately lowercase field names, must the HMAC change?
7. After the HMAC request is verified, the client wants to create a payment for another merchant. Why is authorization still needed?
8. If the exact request is resent after a timeout with the old nonce, which layer will reject it? How can the client retry safely without creating a duplicate payment?

**Answer hints:** (1) Because the header value in the canonical bytes changed; adjust the signing/verification point or contract; (2) no, reject duplicates at a boundary where raw data is still visible; (3) yes, because the nonce is not bound by HMAC, so signing it is mandatory; (4) no, sign it or derive the merchant from the principal; (5) no, it requires metadata controlled by a trusted proxy; (6) no, canonical names are identical; (7) authentication is distinct from authorization; (8) the nonce store blocks replay; a new retry needs a fresh timestamp/nonce/signature while keeping the idempotency key of the same business intent.

## 13. Summary

In HMAC request authentication, **headers both carry authentication evidence and contain data that alters request semantics**. A proper signing contract must specify the exact set of signed headers, their names, order, value handling, whitespace, duplicates, and encoding. Method, URI, and body must also be protected under the same contract.

Security does not come from the HMAC algorithm alone: the client must sign **the exact bytes it will send**, the server must reconstruct **the exact bytes received**, proxies/gateways must maintain trust boundaries; timestamp/nonce must be signed and checked against replay; key rotation must bind client and key ID; finally, **authorization** and **idempotency** remain independent checks. When each of those details is controlled, headers become a reliable component in the **sender → gateway → verifier → business logic** chain.
