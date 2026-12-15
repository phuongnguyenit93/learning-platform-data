# Canonical Headers

## 1. Why Canonicalize Headers Before HMAC Signing?

In **HMAC HTTP request authentication**, client and server share a secret. The client computes a signature over a **canonical request** composed of agreed components such as method, URI, selected headers, and a body hash. The server reconstructs the exact same data from the received request and compares HMACs.

**Canonical headers** provide a **consistent, unambiguous representation** of the HTTP headers included in the *signature input*. For example, the header names `Content-Type` and `content-type` are equivalent under HTTP field name rules; if one side signs uppercase and the other signs lowercase, the HMAC will differ even though the HTTP semantics did not change.

The issue goes beyond letter casing. Headers can be added, dropped, folded, whitespace-adjusted, or mutated across reverse proxies and gateways. If the verifier interprets headers one way while the backend interprets them another, an attacker can exploit the **gap between "what was signed" and "what was executed."**

The **Canonical headers** lesson belongs to the *Canonical request* chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. By the end of this lesson, you should be able to:

- Distinguish **received HTTP headers**, the **required signed header set**, **normalized header values**, and the **signed header names list**.
- Design a contract normalizing names, values, ordering, whitespace, and duplicate headers.
- Identify which headers must be signed for business/security reasons and which should be handled separately due to proxies or HTTP framing.
- Construct canonical headers in Java 17 and compute/verify HMAC-SHA256 over **exact bytes**.
- Test across HTTP/1.1, HTTP/2, proxies/gateways, key rotation, timestamps/nonces, and authorization.

## 2. Which Headers Have Security Significance?

Suppose partner `merchant-42` sends a transfer creation request:

```http
POST /v1/transfers?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-42
X-Key-Id: k-2026-11
X-Idempotency-Key: tr-101
X-Timestamp: 1790000000
X-Nonce: Rk8t15Yv0jOa8Pn6
X-Signature: <base64url-hmac-sha256>

{"transferId":"tr-101","amount":250000}
```

The value `1790000000` is illustrative only and may be expired at test time; the signature in angle brackets is a placeholder, not a real signature.

| Header / component | Role | Decision in illustrative contract |
| --- | --- | --- |
| `Content-Type` | Tells the server which content type to expect for body bytes | **Sign**; v1 accepts only exact `application/json` |
| `X-Client-Id` | Selects client/credential identity for key lookup | **Sign** and verify credential owner |
| `X-Key-Id` | Selects shared secret version; supports rotation | **Sign**; must belong to client and be valid |
| `X-Idempotency-Key` | Identifies business intent to prevent duplicate processing | **Sign** so it cannot be changed post-signing; still enforce idempotency |
| `X-Timestamp` | Limits request freshness | **Sign**, then verify time window |
| `X-Nonce` | Per-request random identifier; aids replay defense | **Sign**, then atomically claim nonce |
| `X-Signature` | Carries HMAC output | **Do not sign itself**, avoiding circular dependency |
| `Host` / HTTP/2 `:authority` | Specifies authority/target; may affect routing and tenant | **Protect** as a separate `authority` field in canonical request |
| `Content-Length` / `Transfer-Encoding` | Framing, may change when proxies forward requests | Do not sign raw framing; **sign hash of defined body bytes** |
| `Connection`, `Keep-Alive`, `TE`, `Via` | Hop-by-hop or intermediary headers | Exclude from canonical headers for business authn |
| `X-Forwarded-For`, `X-Forwarded-Host` | Proxy-supplied metadata | Never trust externally supplied values; dedicated trust policy |
| `User-Agent`, `Accept-Encoding` | Display info and HTTP negotiation | Sign only if altering them has real security or request-meaning impact |

**Design principle:** every header the backend uses to determine **principal, resource, permissions, routing, or operation intent** must be bound into the signature **or** set/verified by an equivalent trust boundary. Never omit a sensitive header from signing merely because gateways often touch it.

For example, if `X-Target-Account` determines the beneficiary account while the verifier signs only the body, an attacker can alter `X-Target-Account` while the signature stays valid. Either include that header in the signing contract or move the target into another protected payload field.

## 3. Header Names, Values, and Ordering: Three Layers to Normalize

### 3.1. Header Names Are Case-Insensitive

In HTTP, field names are **case-insensitive**:

```http
X-Client-Id: merchant-42
x-client-id: merchant-42
X-CLIENT-ID: merchant-42
```

All three *name* spellings represent the same field name. The example contract normalizes names to **ASCII lowercase**:

```text
x-client-id:merchant-42
```

Convert only the **field name** to lowercase. Never lowercase all **values**: `merchant-A` may differ from `merchant-a` in an identity system. In Java, process ASCII names using HTTP rules rather than relying on the JVM's default locale.

### 3.2. Header Values and Whitespace

In HTTP header parsing, leading/trailing `SP` or `HTAB` around values is called *optional whitespace* (**OWS**). However, a signing contract cannot merely state "normalize whitespace" vaguely and leave each library to do its own thing.

This lesson's `HTTP-HMAC-HEADERS-V1` contract specifies:

1. **Signed header** values must be printable ASCII: allow bytes from `0x20` (SP) to `0x7E`; **reject HTAB**, CR, LF, DEL, control characters, and non-ASCII characters.
2. Trim leading and trailing **ASCII SP**; preserve **internal whitespace verbatim**.
3. Never collapse double spaces to a single space; never percent-decode, change value casing, or apply Unicode normalization.
4. After trimming, identifier fields must match published regexes. For instance, `X-Client-Id` matches `[A-Za-z0-9._-]{1,64}` and `Content-Type` must equal exact `application/json`.
5. All normalization must occur **before computing HMAC on both client and verifier** and be documented as test vectors.

Examples:

| Received value | Normalized value | Outcome |
| --- | --- | --- |
| `" application/json "` | `"application/json"` | Valid |
| `"merchant-42"` | `"merchant-42"` | Valid |
| `"merchant-42  "` | `"merchant-42"` | Valid |
| `"merchant -42"` | Internal space preserved | Subsequently **rejected** by client ID regex |
| `"a  b"` | `"a  b"` | Double space preserved; allowed or rejected depends on field schema |
| Value containing TAB or CR/LF | Not normalized | **Rejected** under v1 contract |

This rule is **intentionally stricter than general HTTP syntax** to avoid differing behavior across clients, proxies, and frameworks. If a system needs complex header values or Unicode, publish specific normalization rules and interoperability tests; never relax rules ad hoc when signatures fail.

### 3.3. Wire Header Order Is Unstable

A client may send:

```http
X-Key-Id: k-2026-11
Content-Type: application/json
X-Client-Id: merchant-42
```

or:

```http
x-client-id: merchant-42
content-type: application/json
x-key-id: k-2026-11
```

If the contract treats content as identical, both requests must produce the **same canonical headers section**. In v1, we define a **fixed** set of signed headers and **sort by ASCII lowercase name** (independent of wire arrival order):

```text
content-type:application/json
x-client-id:merchant-42
x-idempotency-key:tr-101
x-key-id:k-2026-11
x-nonce:Rk8t15Yv0jOa8Pn6
x-timestamp:1790000000
```

The signed name set is then represented as a **single list line**:

```text
content-type;x-client-id;x-idempotency-key;x-key-id;x-nonce;x-timestamp
```

This line documents that the contract covers the exact required fields. Because v1 has an immutable name set, both client and server must produce this exact line; **clients cannot arbitrarily declare fewer "signed headers"** to drop a field from inspection.

## 4. Duplicate Headers: When to Reject Instead of Guessing

HTTP allows certain fields to hold multiple values with specific folding rules. However, headers such as `X-Client-Id`, `X-Key-Id`, `X-Timestamp`, `X-Nonce`, and `Content-Type` in v1 are **singleton fields**: each name may appear **at most once** under case-insensitive matching.

Inputs that must be rejected:

```http
X-Client-Id: merchant-42
x-client-id: admin
```

Also reject identical duplicate values:

```http
X-Nonce: abcdefghijklmnop
x-nonce: abcdefghijklmnop
```

**Why reject even identical duplicates?** One component might take the first value, another the last, or comma-join them. Even if values happen to match today, allowing duplicates creates ambiguous processing paths and makes the contract harder to audit.

Typical risks:

- **Header smuggling / parser disagreement:** gateway verifies the first client ID; backend uses the last client ID.
- **Comma-joined values:** proxy merges two `X-Key-Id` headers into `k1,k2` while the client signed another value.
- **Case-insensitive duplication:** `X-Timestamp` and `x-timestamp` must be treated as the same name.
- **HTTP/2 → HTTP/1.1 conversion:** headers may be normalized or merged during protocol translation.

**Critical boundary:** if a framework has already merged or deduplicated headers **before** the verification adapter inspects them, counting entries in a `Map<String,String>` is insufficient. Check duplicates at request ingestion before merging, or place the verifier at a gateway that enforces these invariants. The backend must never infer from "the map has one value" that the original request lacked duplicates.

For genuinely multi-valued fields outside the v1 set, a separate contract must define whether each occurrence is signed individually, folded per that header's HTTP rules, or structurally canonicalized. **Never apply blanket comma-joining to all headers.**

## 5. Complete Contract: `HTTP-HMAC-HEADERS-V1`

To avoid vagueness, we establish an **illustrative contract dedicated to this lesson** named `HTTP-HMAC-HEADERS-V1`. It is not a JCA default format or a mandatory standard for all APIs.

### 5.1. Data and General Rules

- Algorithm is **HMAC-SHA256**. High-entropy secret provisioned per client/environment and stored in a secret manager. `X-Key-Id` is a lookup identifier, **not a secret**.
- Build signature input at **ingress before rewrites**; if verified at the service, use a trusted representation with the exact published semantics.
- Method `POST`, raw path `/v1/transfers`, raw query `currency=VND`, and canonical authority `api.example.test` are signed outside the header block; path/query/authority normalizations must be defined separately.
- This contract accepts only `Content-Type: application/json` and **forbids any request body content coding other than identity**, avoiding cases where a proxy decompresses and changes the hash.
- Required signed headers: `content-type`, `x-client-id`, `x-idempotency-key`, `x-key-id`, `x-nonce`, and `x-timestamp`. Each name appears exactly once, with no case-variant duplicates.
- Field names are normalized to ASCII lowercase; values trim leading/trailing ASCII SP, preserve internal spaces, and reject TAB/CR/LF/control/non-ASCII.
- Body digest is **lowercase hex SHA-256** of the exact body bytes after HTTP transfer decoding and before JSON parsing/serialization; HMAC signs this digest inside the canonical input.
- Join lines strictly with LF (`\n`), UTF-8 encoded, **no trailing LF**. If query is absent, the raw query line is empty. V1 treats absent query and `?` with empty query as equivalent; if an application must distinguish them, define a separate version.
- The HMAC signature is sent in `X-Signature` as **unpadded Base64url** (32-byte HMAC-SHA256 → 43 chars). `X-Signature` is absent from the input because it carries the **output** of signing.

### 5.2. 13-Line Canonical Request

```text
HTTP-HMAC-HEADERS-V1
POST
/v1/transfers
currency=VND
api.example.test
content-type:application/json
x-client-id:merchant-42
x-idempotency-key:tr-101
x-key-id:k-2026-11
x-nonce:Rk8t15Yv0jOa8Pn6
x-timestamp:1790000000
content-type;x-client-id;x-idempotency-key;x-key-id;x-nonce;x-timestamp
<sha256-lowercase-hex-of-exact-body-bytes>
```

These are **13 lines**:

| Line | Meaning |
| --- | --- |
| 1 | `HTTP-HMAC-HEADERS-V1`: domain/version |
| 2–4 | Method, raw path, raw query |
| 5 | Canonical authority |
| 6–11 | **Six canonical signed headers** in ascending name order |
| 12 | Signed header name list separated by `;` |
| 13 | Hex SHA-256 of exact body bytes |

The last line is a descriptive placeholder; in execution, replace it with the **64-character hex digest**. The timestamp is illustrative; real requests must use a current valid timestamp. This is the HMAC input, **not** the entire HTTP request, and excludes raw header framing and `X-Signature`.

### 5.3. Why Include Both the Canonical Headers Block and the Name List?

Suppose two clients hold secrets, and one drops `x-idempotency-key` from the input. If the server accepted an arbitrary client-supplied header list, that field could be altered post-signing without verifier detection. In v1, the name list is **immutable**, so missing any required field fails prior to HMAC. Any version allowing optional headers must define a **required set**, rules for adding names, sorting, and preventing sensitive fields from being dropped.

Adding an unsigned header such as `X-Debug: true` leaves the v1 HMAC unchanged. That is safe only when the backend **never relies on unsigned header values for sensitive decisions**. If `X-Debug` accidentally bypasses validation or redirects payment targets, that is an application vulnerability to fix, not an HMAC flaw.

## 6. Java 17: Building Canonical Headers and Verifying HMAC

The Java sample below implements key `HTTP-HMAC-HEADERS-V1` rules: case-insensitive header names, duplicate detection, ASCII SP trimming, fixed ordering, canonical byte construction, HMAC computation, and constant-time tag comparison.

**Intentional scope limits:** `RequestParts` must be built by a trusted HTTP adapter from the actually received request. The adapter must also enforce framing rules, duplicate checks before proxy merging, raw URI/query, allowlisted authority, body limits, HTTP content coding, and business parameter syntax. The Java code does not implement replay stores, key lookup, or authorization.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class CanonicalHeadersV1 {
    private static final String VERSION = "HTTP-HMAC-HEADERS-V1";
    private static final String MAC_ALGORITHM = "HmacSHA256";

    // Pre-sorted in ASCII lowercase: independent of input order.
    private static final List<String> SIGNED_NAMES = List.of(
        "content-type",
        "x-client-id",
        "x-idempotency-key",
        "x-key-id",
        "x-nonce",
        "x-timestamp"
    );

    public record Header(String name, String value) {}

    public record RequestParts(
        String method,
        String rawPath,
        String rawQuery,
        String canonicalAuthority,
        List<Header> headers,
        byte[] body
    ) {}

    private CanonicalHeadersV1() {}

    // Accept only valid ASCII HTTP token names.
    private static String lowerAsciiName(String name) {
        if (name == null || name.isEmpty()) {
            throw new IllegalArgumentException("Missing header name");
        }
        StringBuilder out = new StringBuilder(name.length());
        for (int i = 0; i < name.length(); i++) {
            char c = name.charAt(i);
            boolean alpha = (c >= 'A' && c <= 'Z')
                         || (c >= 'a' && c <= 'z');
            boolean digit = c >= '0' && c <= '9';
            boolean symbol = "!#$%&'*+-.^_`|~".indexOf(c) >= 0;
            if (!alpha && !digit && !symbol) {
                throw new IllegalArgumentException("Invalid header name");
            }
            out.append(c >= 'A' && c <= 'Z' ? (char) (c + 32) : c);
        }
        return out.toString();
    }

    // V1: allow leading/trailing ASCII SP; reject TAB/CR/LF/control.
    // Internal whitespace is preserved verbatim.
    private static String normalizeValue(String value) {
        if (value == null || value.length() > 1024) {
            throw new IllegalArgumentException("Invalid signed value length");
        }
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            if (c < 0x20 || c > 0x7E) {
                throw new IllegalArgumentException("Invalid signed value");
            }
        }
        int start = 0;
        int end = value.length();
        while (start < end && value.charAt(start) == ' ') start++;
        while (end > start && value.charAt(end - 1) == ' ') end--;
        return value.substring(start, end);
    }

    private static Map<String, String> signedValues(
            List<Header> requestHeaders) {
        if (requestHeaders == null) {
            throw new IllegalArgumentException("Headers missing");
        }
        Map<String, String> found = new HashMap<>();

        for (Header header : requestHeaders) {
            String name = lowerAsciiName(header.name());
            if (!SIGNED_NAMES.contains(name)) continue;

            String value = normalizeValue(header.value());
            if (found.putIfAbsent(name, value) != null) {
                throw new IllegalArgumentException(
                    "Duplicate signed header: " + name);
            }
        }

        for (String required : SIGNED_NAMES) {
            if (!found.containsKey(required)) {
                throw new IllegalArgumentException(
                    "Missing signed header: " + required);
            }
        }

        if (!"application/json".equals(found.get("content-type"))) {
            throw new IllegalArgumentException("Content-Type not allowed");
        }
        for (String field : List.of(
                "x-client-id", "x-key-id", "x-idempotency-key")) {
            if (!found.get(field).matches("[A-Za-z0-9._-]{1,64}")) {
                throw new IllegalArgumentException("Invalid ID field");
            }
        }
        if (!found.get("x-nonce").matches("[A-Za-z0-9_-]{16,128}")) {
            throw new IllegalArgumentException("Invalid nonce");
        }
        String time = found.get("x-timestamp");
        if (!time.matches("[1-9][0-9]{0,18}")) {
            throw new IllegalArgumentException("Noncanonical timestamp");
        }
        try {
            Long.parseLong(time);
        } catch (NumberFormatException e) {
            throw new IllegalArgumentException("Timestamp out of range", e);
        }

        return found;
    }

    private static String asciiRequestLine(String s) {
        if (s == null || s.length() > 4096) {
            throw new IllegalArgumentException("Invalid request component");
        }
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if (c < 0x21 || c > 0x7E) {
                throw new IllegalArgumentException(
                    "Invalid raw request component");
            }
        }
        return s;
    }

    public static byte[] canonicalBytes(RequestParts p)
            throws GeneralSecurityException {
        if (p == null || p.body() == null) {
            throw new IllegalArgumentException("Request/body missing");
        }
        if (!"POST".equals(p.method())) {
            throw new IllegalArgumentException("Method not permitted");
        }

        String path = asciiRequestLine(p.rawPath());
        if (!path.startsWith("/") || path.indexOf('?') >= 0
                || path.indexOf('#') >= 0) {
            throw new IllegalArgumentException("Invalid raw path");
        }
        String query = p.rawQuery() == null
                ? "" : p.rawQuery();
        // Allow empty line; reject CR/LF/control on non-empty query.
        if (!query.isEmpty()) asciiRequestLine(query);

        String authority = asciiRequestLine(p.canonicalAuthority());
        if (!authority.matches("[a-z0-9.-]{1,253}")) {
            throw new IllegalArgumentException("Invalid authority");
        }

        Map<String, String> values = signedValues(p.headers());
        String bodyHash = HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(p.body())
        );

        List<String> lines = new ArrayList<>();
        lines.add(VERSION);
        lines.add(p.method());
        lines.add(path);
        lines.add(query);
        lines.add(authority);

        for (String name : SIGNED_NAMES) {
            lines.add(name + ":" + values.get(name));
        }
        lines.add(String.join(";", SIGNED_NAMES));
        lines.add(bodyHash);

        // String.join does not append a trailing LF after the last line.
        return String.join("\n", lines).getBytes(StandardCharsets.UTF_8);
    }

    public static byte[] computeTag(byte[] secret, byte[] input)
            throws GeneralSecurityException {
        if (secret == null || secret.length < 32) {
            throw new IllegalArgumentException("Invalid HMAC secret");
        }
        Mac mac = Mac.getInstance(MAC_ALGORITHM);
        mac.init(new SecretKeySpec(secret, MAC_ALGORITHM));
        return mac.doFinal(input);
    }

    public static String sign(RequestParts p, byte[] secret)
            throws GeneralSecurityException {
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(computeTag(secret, canonicalBytes(p)));
    }

    public static boolean verify(
            RequestParts p, byte[] secret, String signature)
            throws GeneralSecurityException {
        // 32-byte HMAC-SHA256 => 43 Base64url chars without padding.
        if (signature == null
                || !signature.matches("[A-Za-z0-9_-]{43}")) {
            return false;
        }

        final byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder().decode(signature);
        } catch (IllegalArgumentException e) {
            return false;
        }
        if (supplied.length != 32) return false;
        String canonicalEncoding = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(supplied);
        if (!canonicalEncoding.equals(signature)) return false;

        byte[] expected = computeTag(secret, canonicalBytes(p));
        return MessageDigest.isEqual(expected, supplied);
    }
}
```

### 6.1. Using the Class with an Illustrative Request

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.List;

// Use a test secret; never copy production secrets into examples.
byte[] testSecret = new byte[32];
new SecureRandom().nextBytes(testSecret);

CanonicalHeadersV1.RequestParts request =
    new CanonicalHeadersV1.RequestParts(
        "POST",
        "/v1/transfers",
        "currency=VND",
        "api.example.test",
        List.of(
            new CanonicalHeadersV1.Header("X-Timestamp", "1790000000"),
            new CanonicalHeadersV1.Header("X-Nonce", "Rk8t15Yv0jOa8Pn6"),
            new CanonicalHeadersV1.Header("X-Key-Id", "k-2026-11"),
            new CanonicalHeadersV1.Header("X-Client-Id", "merchant-42"),
            new CanonicalHeadersV1.Header("Content-Type",
                                          " application/json "),
            new CanonicalHeadersV1.Header("X-Idempotency-Key", "tr-101")
        ),
        "{\"transferId\":\"tr-101\",\"amount\":250000}"
            .getBytes(StandardCharsets.UTF_8)
    );

// Input headers are shuffled relative to the table, yet canonical header order
// remains fixed per SIGNED_NAMES.
String tag = CanonicalHeadersV1.sign(request, testSecret);
boolean cryptoOk = CanonicalHeadersV1.verify(request, testSecret, tag);
// cryptoOk == true; time, nonce, key state, and permissions not yet checked.
```

### 6.2. What Did the Illustrative Code Do and Not Do?

The code above:

- Validates **header names** against ASCII token syntax, lowercases names, and selects the exact six required headers.
- Rejects **missing or duplicate** signed headers, including across differing letter cases.
- Preserves values except leading/trailing ASCII SP; restricts each field's values per contract and sorts by fixed name order.
- Joins the **13-line** canonical request, hashes the body, computes HMAC-SHA256, encodes Base64url, and compares results using `MessageDigest.isEqual`.

The code does **not** implement a full HTTP parser, percent-encoding validation, ingress request/body size limits, allowlisted authority checking, content coding checks, key/nonce stores, or authorization. It also assumes `RequestParts.headers()` holds **individual field occurrences prior to folding**. If the framework already lost duplicate information, place checks at a lower layer or at the gateway.

`Mac` holds internal state, so the example creates a fresh instance per computation; never share a static `Mac` instance across concurrent requests. Secrets must never be hardcoded or logged, and unavailable JCA provider exceptions (`NoSuchAlgorithmException`) must fail authentication safely—**never** fall through to accepting the request.

### 6.3. How to Build Proper Test Vectors

For cross-language testing, store vector sets containing:

```yaml
contractVersion: HTTP-HMAC-HEADERS-V1
method: POST
rawPath: /v1/transfers
rawQuery: currency=VND
authority: api.example.test
headers:
  Content-Type: "application/json"
  X-Client-Id: merchant-42
  X-Idempotency-Key: tr-101
  X-Key-Id: k-2026-11
  X-Nonce: Rk8t15Yv0jOa8Pn6
  X-Timestamp: "1790000000"
bodyUtf8: '{"transferId":"tr-101","amount":250000}'
expected:
  bodySha256Hex: <calculate-independent-test-vector>
  canonicalBytesHex: <calculate-independent-test-vector>
  hmacSha256Base64Url: <calculate-with-a-dedicated-test-key>
```

The `expected` fields here are **placeholders**, not precomputed vectors. Real test suites must fix a **test-only secret**, compute the digest, canonical bytes, and HMAC using an **independent implementation**, and store immutable outputs. Calling `sign` and `verify` on the same class can allow both functions to share a bug while tests remain green.

## 7. Canonical Headers Across Proxies and Gateways

```mermaid
flowchart LR
    C["Client signs canonical headers"] -->|"HTTPS + HMAC"| G["Gateway receives raw request"]
    G --> V["Verify HMAC before transform"]
    V --> P["Attach verified principal"]
    P -->|"Trusted internal channel"| S["Service checks permissions"]
    G -. "If rewrite/merge headers before verify" .-> E["Risk of signature mismatch or parser disagreement"]
```

Transformations to evaluate:

| Transformation | Consequence without a contract | Mitigation |
| --- | --- | --- |
| Header name case change | Both sides may build different strings | Canonicalize names to ASCII lowercase |
| Wire header reordering | Differing order alters MAC | Sort fixed name set, independent of wire order |
| Adding/stripping leading/trailing whitespace | MAC differs if trimming disagrees | Specify exact ASCII SP trim; reject TAB in v1 |
| Merging or splitting signed headers | Verifier and handler may select different values | Reject duplicates before framework merges |
| Gateway rewrites `Host` | Wrong authority/tenant or signature input | Verify before rewrite; determine authority from trusted ingress |
| HTTP/1.1 → HTTP/2 | Header names lowercased; `:authority` replaces `Host` | Sign normalized semantic components, not raw framing |
| Adding `X-Forwarded-*` | Callers can spoof origin if backend trusts headers | Gateway strips/overwrites external metadata; backend trusts only authenticated channel |
| Changing `Content-Type` or body | Signed header/body hash differs | Do not transform before verification or define explicit representation contract |
| Changing `Content-Length` across hops | MAC breaks if framing is signed | Do not sign raw framing; sign defined exact body bytes |
| Unsynchronized key rotation | Instances use different keys/states | Look up `clientId + keyId` and sync revocation states across verifiers |

### 7.1. Protecting Authority When a Proxy Rewrites Host

A proxy commonly receives `Host: api.example.test` yet routes internally to `transfer-service.internal`. If the client signs `api.example.test` while the service builds the canonical request from its internal host, both sides produce different inputs. The simplest controllable approach is **verifying at ingress before rewriting**, where the original authority is known, then establishing a verified principal.

If verification must occur at the service, the gateway must transmit the original authority representation over an **origin-authenticated, tamper-proof internal mechanism with explicit conventions**, never trusting externally supplied `X-Forwarded-Host`. In HTTP/2 or HTTP/3, `:authority` is a protocol-level pseudo-header and must be handled under protocol rules—**never treated as a regular header to concatenate arbitrarily**.

### 7.2. Propagating Identity After HMAC Verification

After gateway verification, the backend must not blindly trust `X-Verified-Client: merchant-42` if external callers can send a header with that name. The gateway must strip caller-sent headers, re-issue the principal inside a trusted context/metadata, restrict direct backend network access, and authenticate service-to-service channels (e.g., mTLS or signed internal assertions). The backend must still enforce **authorization by principal, scope, action, and resource**.

If both the gateway and service run HMAC verification and **both claim the same nonce**, valid requests will fail as replays at the second layer. Assign **a single owner of nonce state** for external credentials, or design a dedicated authentication protocol between the two tiers.

## 8. HMAC Verification Does Not Solve Replay or Authorization by Itself

The full flow should follow a sound logical order:

```mermaid
flowchart TD
    A["Receive request, validate HTTP and duplicate headers"] --> B["Lookup credential by client ID + key ID"]
    B --> C{"Correct owner, active, not revoked?"}
    C -- "No" --> X["Reject authn"]
    C -- "Yes" --> D["Build canonical request including signed headers"]
    D --> E{"HMAC-SHA256 valid?"}
    E -- "No" --> X
    E -- "Yes" --> F{"Signed timestamp still valid?"}
    F -- "No" --> X
    F -- "Yes" --> G{"Atomic claim of signed nonce succeeds?"}
    G -- "No" --> X
    G -- "Yes" --> H["Verified principal from credential"]
    H --> I{"Authorization for resource + scope?"}
    I -- "No" --> Y["403 Forbidden"]
    I -- "Yes" --> Z["Idempotency and business processing"]
```

**Timestamp and nonce:** both sit inside canonical headers so an attacker cannot alter them while keeping an old HMAC. The server checks the Unix seconds timestamp (e.g., ±300-second window) and claims the per-client nonce in a shared store via an **atomic** operation with a TTL covering the full acceptance window. Never claim nonces **before HMAC succeeds**, preventing secretless callers from pre-occupying client nonces.

**Compromised secret:** an attacker who holds an accepted secret can craft new requests, fresh timestamps, fresh nonces, and valid HMACs. At that point, **revoke the compromised key ID**, issue a new secret, and audit affected permissions/transactions; timestamps and nonces cannot cure a leaked secret.

**Key rotation:** key ID must be signed; the server resolves the secret by `clientId + keyId`, status, environment, and algorithm version. Planned rotations may define a finite overlap window; if a key is suspected compromised, do not keep the old key enabled merely to avoid disruption.

**Authorization:** a valid signature for `merchant-42` only authenticates the credential; it does not authorize transfers from arbitrary accounts or limit increases. Self-declared header or query data must never be used as default permissions. After authn, the backend checks action, resource, principal, scope, ownership, and business rules, applying separate idempotency to prevent duplicate transaction execution.

**Confidentiality:** HMAC authenticates and protects the integrity of signed fields; it does not encrypt headers or body. Use TLS over transport, never log shared secrets, and restrict logging full requests with signatures (which could aid replay if other controls fail).

## 9. Hands-On Lab and Test Matrix

Set up a Java 17 environment with a gateway and a test service. Use **random test secrets**, never production secrets; construct canonical requests per `HTTP-HMAC-HEADERS-V1`. Each test varies one factor and compares **both canonical bytes and verification outcomes**, not merely HTTP status codes.

| Test | Action | Expected result |
| --- | --- | --- |
| T1. Header name case | `Content-Type` → `cOnTeNt-TyPe` | Canonical headers **identical** |
| T2. Header order | Shuffle order of all signed headers | Canonical headers **identical** |
| T3. Leading/trailing OWS | `" application/json "` → `"application/json"` | Canonical value **identical** per v1 contract |
| T4. TAB | Signed header value contains HTAB | **Rejected** before HMAC |
| T5. CR/LF injection | Header value contains CR or LF | **Rejected** |
| T6. Case-variant duplicate | Same `x-client-id` repeated with different casing | **Rejected** |
| T7. Identical duplicate | Two identical `X-Key-Id: k1` headers | **Rejected**, even with matching values |
| T8. Missing signed header | Omit `X-Nonce` | **Rejected** |
| T9. Change client ID | `merchant-42` to `merchant-73`, keep signature | HMAC mismatch or credential lookup failure |
| T10. Change key ID | `k-2026-11` to another key ID, keep signature | HMAC mismatch or invalid key state |
| T11. Change timestamp | Alter timestamp value, keep signature | HMAC mismatch |
| T12. Change nonce | Alter nonce, keep signature | HMAC mismatch |
| T13. Change idempotency key | `tr-101` → `tr-102`, keep signature | HMAC mismatch |
| T14. Change content type | `application/json` → `text/plain` | Rejected by policy/contract |
| T15. Unsigned header | Add `User-Agent`, keep all meaningful inputs | HMAC unchanged; backend must not rely on it for permissions |
| T16. Modify body | Add JSON whitespace, keep signature | Body digest/HMAC changes |
| T17. Change raw path/query | Alter signed query or path | HMAC mismatch |
| T18. Change authority | Proxy swaps tenant-significant host | HMAC mismatch or rejected by authority policy |
| T19. HTTP/1.1 → HTTP/2 | Translate protocol, identical semantic headers | Canonical input matches if adapter builds exact representation |
| T20. Proxy folds duplicates | Gateway merges two signed headers into one | Blocked before duplicate info is lost |
| T21. Old timestamp | Valid HMAC, timestamp outside window | Rejected for freshness |
| T22. Nonce replay | Replay identical request twice | Second attempt rejected for used nonce |
| T23. Multi-instance nonce | Two replicas receive same nonce concurrently | At most one claim succeeds |
| T24. Revoked key | Valid HMAC computed with revoked secret | Not authenticated |
| T25. Missing permission | Validly signed request outside client scope | Authentication succeeds, **403** at authorization |
| T26. JCA provider error | Cannot instantiate `HmacSHA256` | Fail-closed; never skip signature verification |
| T27. Forged trusted principal header | Caller sends `X-Verified-Client: admin` | Gateway strips it, grants no forged privilege |
| T28. Raw Content-Length changes | Proxy alters framing while body bytes stay constant | Canonical input remains identical |

### Scenario A — "Header Case Broke HMAC"

The client signs `X-Client-Id: merchant-42`, yet the gateway lowercases the name to `x-client-id` before the request reaches the server.

**Analysis:** If both sides follow v1, names normalize to ASCII lowercase before signing, so header casing **never changes HMAC**. If verification still fails, inspect whether the client is signing raw header lines, values, ordering, or framing against the contract.

### Scenario B — "Two `X-Client-Id` Headers and Admin Privilege"

A request contains `X-Client-Id: merchant-42` and `x-client-id: admin`. The gateway verifies using the first value; the backend reads the last value to assign the principal.

**Analysis:** This is a **parser disagreement** that can enable identity spoofing. Signed headers must be singletons, with case-insensitive name duplicates rejected **before** the framework merges values. The backend must trust only the principal issued by the verifier after HMAC, never reading caller headers directly.

### Scenario C — "Proxy Rewrites Host, Shouldn't MAC Still Match?"

The client signs external authority `api.example.test`; the proxy forwards to `transfer.internal` and the backend builds the canonical request from `Host: transfer.internal`.

**Analysis:** Both sides build different signature inputs, so MAC fails. The standard fix is **verifying at ingress before rewriting**, or forwarding the external authority via an authenticated, trusted internal mechanism. Never trust an arbitrary client-supplied forwarded host to fix the error.

### Scenario D — "Should `X-Signature` Be Inside Canonical Headers?"

A developer wants to add `X-Signature` to the signed headers list to "protect every header."

**Analysis:** No. The signature is the **output** of HMAC over the canonical request; making the signature depend on itself creates an unresolvable circular dependency. Instead, lock down the signed-header list and all security-relevant fields inside the input; `X-Signature` merely transports the tag.

### Scenario E — "Signed Nonce, Yet Duplicate Nonces"

A request carries two `X-Nonce` headers; the gateway uses nonce A to verify while the service uses nonce B for replay protection.

**Analysis:** Both checks may operate on **different data**. Never allow duplicate signed headers. Once HMAC succeeds, claim the **exact nonce that was signed and verified**, inside an atomic shared store.

## 10. Canonical Headers Design Checklist

- [ ] Contract specifies the **exact required signed headers** and order; clients cannot reduce the signed name list.
- [ ] Header names normalize to ASCII lowercase, independent of locale and wire arrival order.
- [ ] Values have strict normalization rules: OWS, internal whitespace, charset, control/CR/LF, length, and per-field schemas.
- [ ] Duplicate (including case-variant) or missing signed headers are **rejected before framework merging**.
- [ ] Only fields with security/business impact that are signed or equivalently protected are accepted.
- [ ] `Host`/`:authority` follows explicit routing/tenant rules; external `X-Forwarded-*` headers are never trusted.
- [ ] Arbitrary hop-by-hop/framing headers are excluded; exact body digest is signed and Content-Encoding controlled per contract.
- [ ] Canonical request defines version/domain separation, method, URI/query, authority, canonical header lines, signed names, body digest, and explicit LF/UTF-8 rules.
- [ ] Key ID/client ID bind to credential, algorithm, state, and environment; HMAC uses securely stored secrets.
- [ ] Timestamp + nonce sit in the input, checked for freshness and atomically claimed post-HMAC; rotation/revocation in place.
- [ ] Gateway/HTTP/2/backend tested for header casing, order, duplicates, whitespace, Host rewrites, body transforms, and principal spoofing.
- [ ] Successful HMAC authentication still passes through authorization for principal, scope, action, and resource; secrets never logged.

**Core takeaway:** *Canonical headers* means far more than "lowercasing header names." A secure HMAC contract defines **which headers are signed, how names and values are normalized, how they are ordered, how duplicate or missing headers are handled, and what proxies may change before verification**. Only when client and server produce identical canonical bytes does HMAC protect identity- and behavior-critical headers; timestamps/nonces, key rotation, and authorization must still be enforced independently.
