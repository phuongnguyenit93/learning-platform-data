# Trim Whitespace

## 1. The Problem: How Does Whitespace in HTTP Headers Affect an HMAC Signature?

In a client–server model, an HTTP request may pass through an HTTP client, load balancer, reverse proxy, API gateway, and framework before reaching the HMAC verifier. Each layer may represent **whitespace around HTTP header values** differently. If the client signs a value with leading/trailing whitespace directly, but the server strips that whitespace before recomputing the HMAC, both sides produce **byte-different signature inputs**, even though at the business level it appears to be the same header.

For example, the three value spellings below might be understood by the application as the same `merchant-42`:

```http
X-Client-Id: merchant-42
X-Client-Id:   merchant-42
X-Client-Id: merchant-42  
```

At the string level, they are not identical if you take everything after the colon verbatim. In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, client and server use a **shared secret** to authenticate HTTP requests via **HMAC over a canonical request**. Therefore, the signing contract must define precisely **whether whitespace is trimmed, which characters are trimmed, at what positions, and at which layer**.

The *Trim whitespace* lesson belongs to the **Header canonicalization** chapter. After this lesson, you should be able to:

- Understand *optional whitespace* (**OWS**) in HTTP and distinguish leading/trailing whitespace from whitespace inside the value.
- Build a **byte-level explicit** trimming rule for signed headers.
- Know why `String.trim()`, `String.strip()`, `replaceAll("\\s+", " ")`, and picking a value from a header map can violate the contract or conceal malicious data.
- Check for missing headers, case-insensitive duplicate headers, control characters, CR/LF, and obs-fold.
- Write Java 17 code to canonicalize signed headers, construct a canonical request, and verify HMAC-SHA256.
- Test proxy/gateway behavior, timestamp/nonce, key rotation, and distinguish **authentication** from **authorization**.

**Key message:** trimming is not merely formatting. It is **part of the cryptographic protocol**: if the two sides disagree, verification fails; if trimming is overly aggressive, two messages with different meanings can accidentally turn into the same signed message.

## 2. What Is OWS? Where Is It Trimmed?

In HTTP syntax rules, **OWS** stands for *optional whitespace*, using two characters:

| Character | Name | ASCII byte code | Representation in Java |
| --- | --- | --- | --- |
| Space | **SP** | `0x20` | `' '` |
| Horizontal tab | **HTAB** | `0x09` | `'\t'` |

The crucial point is that **OWS is not synonymous with every Unicode character that visually looks like whitespace**. For example, non-breaking space (NBSP, U+00A0), em space (U+2003), line breaks `CR` (`\r`), or `LF` (`\n`) **must not automatically be treated as OWS** under this lesson's contract.

An illustrative HTTP/1.1 header field:

```text
X-Client-Id:  merchant-42  \t
           ^^^^^^^^^^^^^^^^
           Value from parser may have leading/trailing SP/HTAB
```

In the text above, the escaped `\t` represents **one actual HTAB character** sent on the wire, not the two characters `\` and `t`.

### 2.1. Leading/Trailing OWS vs. Internal Whitespace

Suppose the parser supplies the value string:

```text
" \tmerchant-42 \t"
```

Under a **trim both ends** contract, the canonical value is:

```text
"merchant-42"
```

However:

```text
"monthly  settlement"
```

has **two SP characters in the middle**. An algorithm that only trims both ends **must preserve** them. You must not silently collapse them into `"monthly settlement"` if the contract does not specify doing so.

| Input value from parser | Trim OWS on both ends | Why? |
| --- | --- | --- |
| `"merchant-42"` | `"merchant-42"` | No extra OWS |
| `"  merchant-42  "` | `"merchant-42"` | Remove leading/trailing SP |
| `"\t merchant-42 \t"` | `"merchant-42"` | Remove leading/trailing HTAB/SP |
| `"monthly  settlement"` | `"monthly  settlement"` | Two internal SPs are **not collapsed** |
| `"monthly \t settlement"` | **Reject in v1 contract** | V1 does not support HTAB inside a value |
| `"merchant-42\r\nX-Role: admin"` | **Reject** | Contains CR/LF, not valid for trimming |
| `"merchant-42\u00A0"` | **Reject in v1** | Contains non-ASCII Unicode character |
| `"\t \t"` | Empty string, then **reject for required header** | Header name exists but has no meaningful value |

**Successful trimming** and **schema-valid header** are two separate decisions. For example, an `X-Client-Id` containing internal spaces after trimming might pass the trim step but must be rejected at the ID format validation step.

### 2.2. At Which Layer Should Trimming Happen?

A sound pipeline:

```mermaid
flowchart TD
    A["Raw HTTP headers at ingress"] --> B["Parse HTTP syntax; enforce size limits"]
    B --> C["Detect duplicates of signed headers before coalescing"]
    C --> D["Select headers whose names are published in contract"]
    D --> E["Check control/CR/LF and charset"]
    E --> F["Trim SP/HTAB at both ends of value"]
    F --> G["Validate per-header schema"]
    G --> H["Assemble canonical header lines in fixed order"]
    H --> I["Build canonical request and compute HMAC"]
```

If the gateway has already **merged two headers with the same name** or **transformed the value content** before the verifier reads it, the exact original input cannot always be reconstructed. Therefore, the contract must clearly state **where** the verifier sits on the request path and which layer is authorized to normalize.

## 3. What Not to Do When Trimming

### 3.1. Do Not Use `String.trim()` as a Substitute for Contract Definition

In Java, `String.trim()` strips leading/trailing characters with code points less than or equal to U+0020 according to Java's own rule, which is **broader** than HTTP OWS's two characters SP/HTAB. For instance, `\r`, `\n`, or certain edge control characters may be stripped by `trim()` instead of causing the input to be rejected.

```java
String dangerous = "\r\nmerchant-42\r\n";

// WRONG if the contract requires rejecting CR/LF:
String value = dangerous.trim(); // May become "merchant-42".
```

An input containing line breaks must **be rejected**, not sanitized into an apparently valid identity. Especially with data traversing different HTTP parsers, accepting and repairing CR/LF can mask header injection or parser disagreement.

### 3.2. Do Not Blindly Use `String.strip()`

`String.strip()` relies on Java's definition of Unicode whitespace; that is **not identical** to OWS. Different platforms/language runtimes may also handle Unicode whitespace differently.

The signing contract should specify exact bytes to trim, such as **leading/trailing ASCII SP/HTAB**, instead of vaguely stating "strip whitespace" without defining "whitespace".

### 3.3. Do Not Collapse Internal Whitespace When the Contract Only Specifies Trimming

The following code modifies **internal whitespace as well**:

```java
// WRONG for a contract that only trims edge OWS.
String normalized = value.trim().replaceAll("\\s+", " ");
```

`"monthly  settlement"` differs from `"monthly settlement"` on the wire, yet replacement makes them yield the same canonical value. This might be harmless for a display label header, but very dangerous for headers carrying tokens, delimited values, or strings interpreted by handlers under specific rules.

### 3.4. Do Not Trim Components That Do Not Have That Rule

Header field name, HTTP method, path, raw query, authority, and body are **different types of data**. For example:

- Header names are validated as HTTP tokens, which does not mean "arbitrarily trim the field name" and accept malformed syntax.
- HTTP method `POST` is a case-sensitive token, not a string to `strip()` or unconditionally uppercase.
- URI path `/v1/items/%20` contains meaningful percent-encoded bytes; trimming the path string can alter or hide errors.
- JSON body `{"note":"a  b"}` has two SPs inside a value; hashing **exact body bytes** forbids arbitrary trimming or re-serialization.
- Base64url signatures and nonces/key IDs have their own schemas; arbitrarily trimming a signature header can accept an encoding different from the published protocol.

**Correct mindset:** each component of the canonical request must have its **own canonicalization rule**, recorded in a specific protocol version.

## 4. Attack Scenarios: Trimming and Parser Disagreement

### 4.1. Duplicate Header Names with Different Casing

```http
X-Client-Id: merchant-42
x-client-id: admin
```

If the gateway signs/verifies the first value while the backend reads the last value, an attacker can cause identity confusion. The contract must treat these two header names as **the same field** because HTTP names are case-insensitive, and reject when a required field has multiple occurrences.

Even when both values are identical:

```http
X-Nonce: abcdefghijklmnop
x-nonce: abcdefghijklmnop
```

v1 still rejects it. Allowing duplicates creates dependency on how parsers merge them and makes detection/auditing harder. Count occurrences **before** the framework turns them into a `Map<String,String>`.

### 4.2. Comma-Joined Headers

An intermediary might transform:

```http
X-Client-Id: merchant-42
X-Client-Id: admin
```

into:

```http
X-Client-Id: merchant-42, admin
```

Do not try to split this string and pick one value to compute HMAC. `X-Client-Id` is a singleton header in the contract and commas **do not belong to the schema**; the result must be rejected. HTTP fields that genuinely have list syntax require **dedicated rules**, not a generic merge function.

### 4.3. Obs-fold, CRLF, and Request/Header Smuggling

Legacy HTTP syntax once had *obs-fold* (header folding using a newline followed by whitespace). In modern HTTP deployments, it should not be used to transmit signed headers, because parsers may **reject, unfold, or replace** it inconsistently.

```text
X-Client-Id: merchant-42\r\n
 \tX-Role: admin
```

This is an *escaped character illustration*, not a valid header under the v1 contract. If CR, LF, control characters, obs-fold, or inconsistent header parsing forms appear, **reject at ingress**. Do not use trim/replace to "salvage" the data and grant an identity.

### 4.4. Visually Identical, Different Unicode Code Points

An ASCII space, NBSP, and Unicode space-like characters can look similar visually:

```text
"merchant-42 "       (trailing ASCII SP)
"merchant-42\u00A0"  (trailing NBSP)
```

The `HTTP-HMAC-TRIM-V1` contract below **permits only ASCII bytes** in signed header values; NBSP is rejected. This is a deliberate choice to eliminate ambiguity between bytes and visual rendering.

If Unicode in headers must be supported later, encoding, normalization, permitted characters, and a new contract version must be explicitly defined. **Do not** expand the set of trimmed whitespace merely because a library function makes it convenient.

## 5. Locking Down the `HTTP-HMAC-TRIM-V1` Contract

The following contract is a **concrete example for this lesson**, not a default standard applicable to every product. The client, API gateway, and verifier must use the **exact same contract version**. The goal is to allow OWS at both ends of certain signed header values while tightly binding meaningful content.

### 5.1. Header Rules

1. The required signed header set consists of **seven** names: `content-type`, `x-client-id`, `x-idempotency-key`, `x-key-id`, `x-nonce`, `x-purpose`, `x-timestamp`.
2. Names are read as HTTP field-name tokens and normalized to **ASCII lowercase**. Each signed header must appear **exactly once**, including across capitalization variants.
3. Each value before trimming has a maximum length of 1024 characters. Only ASCII SP (`0x20`), printable ASCII (`0x21–0x7E`), and HTAB (`0x09`) are permitted. All other control characters, CR/LF, DEL, and non-ASCII are rejected.
4. **Trim all consecutive SP/HTAB at both ends**. After trimming, **reject any HTAB remaining in the middle** of the value. Internal SPs are preserved without collapsing.
5. Validate post-trim schemas: `Content-Type` is exactly `application/json`; client ID, key ID, and idempotency key contain only allowed characters; timestamp is canonical decimal Unix seconds; nonce has sufficient length and matches the alphabet; purpose is an ASCII string that may contain internal spaces.
6. Only normalized and valid values enter the canonical header lines, each formatted as `lowercase-name:trimmed-value`.
7. Order headers according to the **fixed name list** in section 5.2, not wire order.
8. Header `X-Signature` is **not** included in signed header lines (it carries the HMAC result), but must have exactly one value with valid protocol encoding and length. Duplicate signatures must be rejected at the HTTP adapter.

For `X-Purpose`, for instance, the rule specifies a 1–64 character value from letters, digits, `.`, `_`, `-`, and ASCII SP; `"monthly  settlement"` is valid and **retains both internal SPs**. If another service decides to collapse them during business processing, that inconsistency must be resolved before using the header for security decisions.

### 5.2. Header Example Before and After Trimming

Request at public ingress:

```http
POST /v1/settlements?currency=VND HTTP/1.1
Host: api.example.test
Content-Type:   application/json
X-Client-Id:  merchant-42
X-Key-Id: k-2026-11
X-Idempotency-Key:  st-101
X-Purpose:  monthly  settlement
X-Timestamp: 1790000000
X-Nonce: Rk8t15Yv0jOa8Pn6
X-Signature: <base64url-hmac-sha256>

{"settlementId":"st-101","amount":250000}
```

The parser at ingress provides occurrences of the signed headers. After **checking structure, rejecting duplicates, and trimming OWS**, canonical lines in exact order are:

```text
content-type:application/json
x-client-id:merchant-42
x-idempotency-key:st-101
x-key-id:k-2026-11
x-nonce:Rk8t15Yv0jOa8Pn6
x-purpose:monthly  settlement
x-timestamp:1790000000
```

Signed-header names list line:

```text
content-type;x-client-id;x-idempotency-key;x-key-id;x-nonce;x-purpose;x-timestamp
```

**The spaces between `monthly` and `settlement` must be preserved**. Leading/trailing spaces are stripped only per the published OWS trim rule. The timestamp, nonce, key ID, and purpose values here are illustrative data; when sending real requests they must satisfy runtime policy.

### 5.3. Incorporating Canonical Headers into the Canonical Request

The `HTTP-HMAC-TRIM-V1` contract chooses **14 lines** (each joined by LF `\n`, no trailing LF; UTF-8 encoded):

```text
HTTP-HMAC-TRIM-V1
POST
/v1/settlements
currency=VND
api.example.test
content-type:application/json
x-client-id:merchant-42
x-idempotency-key:st-101
x-key-id:k-2026-11
x-nonce:Rk8t15Yv0jOa8Pn6
x-purpose:monthly  settlement
x-timestamp:1790000000
content-type;x-client-id;x-idempotency-key;x-key-id;x-nonce;x-purpose;x-timestamp
<lowercase-hex-sha256-of-exact-body-bytes>
```

| Line | Component |
| --- | --- |
| 1 | Domain separation / protocol version: `HTTP-HMAC-TRIM-V1` |
| 2–4 | HTTP method, raw URI path, raw query |
| 5 | Canonical authority |
| 6–12 | Seven canonical signed-header lines |
| 13 | List of seven signed names, `;`-delimited |
| 14 | Lowercase hex SHA-256 of **exact body bytes** |

The last line is a descriptive placeholder, not a real SHA-256. Actual signing must use the 64-hex digest of exact body bytes. For the rest of the request, v1 specifies:

- Method **`POST`** and path **`/v1/settlements`** are the actual received values per allowed endpoint.
- Raw query stays as `currency=VND` at ingress; if no query is present, use an empty line. The adapter must validate query and request target before signing; v1 does not auto-canonicalize queries via a map.
- Authority is `api.example.test` validated by ingress; do not use self-declared `X-Forwarded-Host` as a substitute.
- Body digest is computed from body bytes after HTTP transfer decoding, before a JSON parser or proxy alters content. V1 only accepts no content coding or identity.
- Shared secret is retrieved by `(clientId, keyId)` from the credential store, not from the HTTP request. Algorithm is fixed to **HmacSHA256** per server policy.
- Signature is transmitted in `X-Signature` as unpadded Base64url (32-byte HMAC-SHA256 → 43 characters). This header must not be included in the input as it creates a circular dependency.

**The contract must not "try multiple trimming methods" until HMAC matches.** Only one canonicalization method is published per protocol version. If a client is incompatible, fix the client or release a new protocol version, rather than relaxing the verifier with multiple guesses.

## 6. Java 17: Implementing OWS Trimming and Canonical Headers

The code below illustrates **a helper that trims only both ends** and a builder for the `HTTP-HMAC-TRIM-V1` contract. The input `List<Header>` must preserve all occurrences from the HTTP adapter, **before middleware coalesces duplicates**. Do not substitute `Map<String,String>` if the map source has already dropped repeated headers.

### 6.1. Validated OWS Trimming Algorithm

```java
public final class HttpSignedHeaderWhitespace {
    private HttpSignedHeaderWhitespace() {}

    private static boolean ows(char ch) {
        return ch == ' ' || ch == '\t';
    }

    public static String trimOwsV1(String value) {
        if (value == null || value.length() > 1024) {
            throw new IllegalArgumentException("Signed header length");
        }

        // Reject CR/LF, controls, DEL, and non-ASCII Unicode before trimming.
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            boolean printableAscii = c >= 0x20 && c <= 0x7E;
            if (!printableAscii && c != '\t') {
                throw new IllegalArgumentException(
                    "Invalid signed header character");
            }
        }

        int start = 0;
        int end = value.length();
        while (start < end && ows(value.charAt(start))) start++;
        while (end > start && ows(value.charAt(end - 1))) end--;

        // V1 accepts edge HTAB, rejects interior HTAB.
        for (int i = start; i < end; i++) {
            if (value.charAt(i) == '\t') {
                throw new IllegalArgumentException(
                    "Interior HTAB unsupported by v1");
            }
        }
        return value.substring(start, end);
    }
}
```

By **validating first and then trimming**, inputs containing `\r\n` are rejected immediately and cannot be "sanitized" into an apparently valid value. The algorithm also does not collapse internal SP spaces.

Note regarding **HTTP/2 and HTTP/3**: adapters/frameworks may have their own rules about values starting/ending with whitespace and reject inputs earlier. A canonicalization contract does not imply every protocol or proxy **is required to accept** all OWS variants on the wire. Always test with the exact HTTP stack and production configuration.

### 6.2. Builder and HMAC Verifier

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

public final class HmacTrimHeadersV1 {
    private static final String VERSION = "HTTP-HMAC-TRIM-V1";
    private static final String ALGORITHM = "HmacSHA256";

    // Seven required headers, fixed ASCII lowercase order.
    private static final List<String> SIGNED_NAMES = List.of(
        "content-type",
        "x-client-id",
        "x-idempotency-key",
        "x-key-id",
        "x-nonce",
        "x-purpose",
        "x-timestamp"
    );

    public record Header(String name, String value) {}

    public record RequestParts(
        String method,
        String rawPath,
        String rawQuery,
        String authority,
        List<Header> rawHeaders,
        byte[] body
    ) {}

    private HmacTrimHeadersV1() {}

    private static String lowercaseHttpName(String name) {
        if (name == null || name.isEmpty() || name.length() > 128) {
            throw new IllegalArgumentException("Invalid header name length");
        }
        StringBuilder result = new StringBuilder();
        String symbols = "!#$%&'*+-.^_`|~";
        for (int i = 0; i < name.length(); i++) {
            char c = name.charAt(i);
            boolean upper = c >= 'A' && c <= 'Z';
            boolean lower = c >= 'a' && c <= 'z';
            boolean digit = c >= '0' && c <= '9';
            if (!upper && !lower && !digit && symbols.indexOf(c) < 0) {
                throw new IllegalArgumentException("Invalid HTTP field name");
            }
            result.append(upper ? (char) (c + ('a' - 'A')) : c);
        }
        return result.toString();
    }

    private static Map<String, String> normalizedSignedHeaders(
            List<Header> occurrences) {
        if (occurrences == null || occurrences.size() > 100) {
            throw new IllegalArgumentException("Invalid header list");
        }
        Map<String, String> values = new HashMap<>();

        for (Header header : occurrences) {
            if (header == null) {
                throw new IllegalArgumentException("Null header");
            }
            String name = lowercaseHttpName(header.name());
            if (!SIGNED_NAMES.contains(name)) {
                continue;
            }
            String value = HttpSignedHeaderWhitespace.trimOwsV1(
                    header.value());
            if (values.putIfAbsent(name, value) != null) {
                throw new IllegalArgumentException(
                    "Duplicate signed header: " + name);
            }
        }

        for (String required : SIGNED_NAMES) {
            if (!values.containsKey(required)) {
                throw new IllegalArgumentException(
                    "Missing signed header: " + required);
            }
        }

        if (!"application/json".equals(values.get("content-type"))) {
            throw new IllegalArgumentException("Unsupported Content-Type");
        }

        for (String name : List.of(
                "x-client-id", "x-key-id", "x-idempotency-key")) {
            if (!values.get(name).matches("[A-Za-z0-9._-]{1,64}")) {
                throw new IllegalArgumentException("Invalid identifier");
            }
        }

        if (!values.get("x-nonce").matches("[A-Za-z0-9_-]{16,64}")) {
            throw new IllegalArgumentException("Invalid nonce format");
        }

        String ts = values.get("x-timestamp");
        if (!ts.matches("[1-9][0-9]{0,18}")) {
            throw new IllegalArgumentException("Invalid timestamp format");
        }
        try {
            Long.parseLong(ts);
        } catch (NumberFormatException e) {
            throw new IllegalArgumentException("Timestamp out of range", e);
        }

        String purpose = values.get("x-purpose");
        if (!purpose.matches("[A-Za-z0-9._ -]{1,64}")
                || purpose.isBlank()) {
            throw new IllegalArgumentException("Invalid purpose");
        }
        return values;
    }

    public static byte[] canonicalBytes(RequestParts p)
            throws GeneralSecurityException {
        if (p == null || p.body() == null) {
            throw new IllegalArgumentException("Missing request/body");
        }

        // Lab endpoint: fixed method, path, raw query, authority.
        // Production must have parser/validator matching the contract.
        if (!"POST".equals(p.method())
                || !"/v1/settlements".equals(p.rawPath())
                || !"currency=VND".equals(p.rawQuery())
                || !"api.example.test".equals(p.authority())) {
            throw new IllegalArgumentException(
                    "Unsupported method/target/authority");
        }

        Map<String, String> values =
                normalizedSignedHeaders(p.rawHeaders());
        String bodySha256 = HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(p.body())
        );

        List<String> lines = new ArrayList<>();
        lines.add(VERSION);
        lines.add(p.method());
        lines.add(p.rawPath());
        lines.add(p.rawQuery());
        lines.add(p.authority());

        for (String name : SIGNED_NAMES) {
            lines.add(name + ":" + values.get(name));
        }
        lines.add(String.join(";", SIGNED_NAMES));
        lines.add(bodySha256);
        return String.join("\n", lines).getBytes(StandardCharsets.UTF_8);
    }

    public static byte[] computeMac(byte[] secret, byte[] input)
            throws GeneralSecurityException {
        if (secret == null || secret.length < 32) {
            throw new IllegalArgumentException("Invalid HMAC secret");
        }
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(secret, ALGORITHM));
        return mac.doFinal(input);
    }

    public static String sign(RequestParts request, byte[] secret)
            throws GeneralSecurityException {
        byte[] tag = computeMac(secret, canonicalBytes(request));
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(tag);
    }

    public static boolean verify(
            RequestParts request, byte[] secret, String signedValue)
            throws GeneralSecurityException {
        if (signedValue == null
                || !signedValue.matches("[A-Za-z0-9_-]{43}")) {
            return false;
        }
        final byte[] received;
        try {
            received = Base64.getUrlDecoder().decode(signedValue);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
        if (received.length != 32) return false;

        // Reject multiple Base64url encodings for the same tag.
        String encoded = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(received);
        if (!encoded.equals(signedValue)) return false;

        byte[] expected = computeMac(secret, canonicalBytes(request));
        return MessageDigest.isEqual(expected, received);
    }
}
```

Explanation:

- Header names are validated for ASCII token syntax and converted from uppercase to lowercase **independent of locale**.
- `rawHeaders` must contain **each occurrence** of headers from the request at the boundary; if the gateway merged them earlier, the helper cannot detect original duplicates. Coordination between parser and verifier is required.
- Signed header values are **validated for control chars first**, trimmed of edge SP/HTAB, keep internal SPs, and validated against per-field schemas.
- Missing or duplicate headers are rejected. Authentication fields like `X-Client-Id` and `X-Key-Id` are **not yet trusted** merely for passing schema validation; credential lookup and HMAC verification must follow.
- The canonical request consists of exactly **14 lines**; the body digest is computed over **exact body bytes**. The HMAC signature is compared using `MessageDigest.isEqual`.
- Each computation creates its own `Mac` instance. Never share a stateful `Mac` across concurrent requests. JCA `NoSuchAlgorithmException` or `InvalidKeyException` must cause the verifier to fail closed.
- The builder supports only the single endpoint `POST /v1/settlements?currency=VND` at `api.example.test` to avoid hiding complex HTTP validation. When expanding routes, you must build a trusted URI/query/authority policy, test proxies/gateways, and keep the contract versioned.
- The snippet only computes/checks HMAC; it does not include credential lookup, timestamp freshness, atomic nonce store, key state, authorization, or business idempotency.

### 6.3. Usage Example and Invariants to Test

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.List;

byte[] secret = new byte[32];
new SecureRandom().nextBytes(secret); // Lab secret, do not use in production.

HmacTrimHeadersV1.RequestParts req =
    new HmacTrimHeadersV1.RequestParts(
        "POST",
        "/v1/settlements",
        "currency=VND",
        "api.example.test",
        List.of(
            new HmacTrimHeadersV1.Header("X-Timestamp", " 1790000000 "),
            new HmacTrimHeadersV1.Header("X-Purpose",
                                         "\t monthly  settlement \t"),
            new HmacTrimHeadersV1.Header("X-Nonce",
                                         "Rk8t15Yv0jOa8Pn6"),
            new HmacTrimHeadersV1.Header("X-Key-Id", " k-2026-11"),
            new HmacTrimHeadersV1.Header("X-Client-Id",
                                         " merchant-42 \t"),
            new HmacTrimHeadersV1.Header("Content-Type",
                                         " \tapplication/json \t"),
            new HmacTrimHeadersV1.Header("X-Idempotency-Key",
                                         "st-101")
        ),
        "{\"settlementId\":\"st-101\",\"amount\":250000}"
            .getBytes(StandardCharsets.UTF_8)
    );

String tag = HmacTrimHeadersV1.sign(req, secret);
boolean cryptoOk = HmacTrimHeadersV1.verify(req, secret, tag);
// cryptoOk == true; tests cryptography only, not replay/permissions.
```

In the lab request above, replacing `" \tapplication/json \t"` with `"application/json"` **does not** change canonical bytes; reordering headers and changing header name casing behave the same way. However, changing `"monthly  settlement"` to `"monthly settlement"` will change canonical bytes/HMAC because **the two internal SPs are protected data**.

**Note on test vectors:** do not merely test `sign` and then `verify` with the same implementation. Fix a **test secret**, full canonical bytes hex, body digest, and expected HMAC computed by an **independent implementation**. If client and server share the same trimming bug, self-round-trip tests can still pass.

## 7. Interaction with Gateways/Proxies and HTTP Versions

### 7.1. Common Transformation Chain

```mermaid
flowchart LR
    C["Client builds headers + canonical bytes"] -->|"HTTPS + HMAC"| G["Gateway: TLS/HTTP parser"]
    G --> V["Verify HMAC at public boundary"]
    V --> P["Verified principal"]
    P -->|"Authenticated internal channel"| S["Backend: authorization and business logic"]
    G -. "If modifying/merging headers before verify" .-> R["Parser disagreement risk"]
```

A gateway might lowercase field names or strip leading/trailing OWS. Under the **v1 trim contract**, these two transformations **do not change canonical values**, provided all other validation conditions still hold. However, the following transformations are dangerous:

| Transformation | What happens | Protection rule |
| --- | --- | --- |
| Adding/removing **edge** SP/HTAB | Canonical value stays identical under v1 | Accept only when parser/HTTP version is valid and unambiguous |
| Changing **internal** SP | Canonical value differs | Do not collapse; if altered after signing, HMAC must fail |
| Converting HTAB to SP **in the middle** | Can cause value reinterpretation | In v1, internal HTAB must be rejected, not converted to SP |
| Merging duplicate headers | Can lose occurrence info | Reject duplicates before they are merged |
| Obs-fold `CRLF SP` | Can be folded/unfolded differently | Reject at parser/ingress, do not normalize arbitrarily |
| Auto-adding `Content-Type` | Alters signed field or fills missing field | Missing headers must be rejected, not defaulted before verify |
| Changing hostname, port, or protocol | Authority may differ | Verify at ingress or pass trusted authority to verifier |
| Gzip decompression or JSON re-serialization | Body digest changes | Sign exact defined body representation |
| HTTP/1.1 → HTTP/2/3 | Header and OWS representations may change | Contract on semantic components; test with real protocol/stack |
| Injecting `X-Verified-Client` | Backend may trust spoofed identity | Strip external headers; only trusted gateway issues principal |

### 7.2. Verify Before or After the Proxy?

**Easier-to-control approach:** verify HMAC at the gateway/public ingress **before** meaningful bodies, URIs, or headers are rewritten. The gateway can check duplicates, normalize signed headers, and produce a verified principal.

If the verifier resides in the backend, the proxy must preserve the **exact contract representation** or supply original data via an **origin-authenticated, anti-spoofing** mechanism. Do not trust caller-supplied `X-Original-URI`, `X-Forwarded-Host`, or `X-Verified-Client`.

**Do not** let two layers use two different trimming rules or try multiple canonical forms when one fails to match. For example, a gateway trimming SP/HTAB while the backend uses `String.strip()` creates different sets of accepted requests. A contract is only meaningful when all verifiers execute the exact same algorithm.

### 7.3. HTTP/1.1, HTTP/2, and HTTP/3

HTTP header names are semantically **case-insensitive**; in HTTP/2/3, field names are transmitted in lowercase per protocol rules. Do not sign the entire raw HTTP/1.1 text framing because transitioning to HTTP/2/3 changes the wire representation.

The `Host` field in HTTP/1.1 and `:authority` pseudo-header in HTTP/2/3 must be handled under a **dedicated authority rule**, rather than simply treating `:authority` as an arbitrarily named signed header. When authority determines tenant/routing, it must be included in the canonical request under an agreed normalization or protected by another trusted mechanism.

## 8. Correct Trimming Alone Is Not Enough for Authentication and Authorization

```mermaid
flowchart TD
    A["Receive request over TLS"] --> B["Validate HTTP/header duplicates/limits"]
    B --> C["Trim OWS of signed header values + canonicalize"]
    C --> D["Look up credential by client ID + key ID"]
    D --> E{"Correct owner, ACTIVE key, HmacSHA256 algorithm?"}
    E -- "No" --> F["Reject authentication"]
    E -- "Yes" --> G["Build canonical request with trimmed headers"]
    G --> H{"Valid HMAC?"}
    H -- "No" --> F
    H -- "Yes" --> I{"Signed timestamp within window?"}
    I -- "No" --> F
    I -- "Yes" --> J{"Atomic claim of signed nonce succeeded?"}
    J -- "No" --> F
    J -- "Yes" --> K["Verified principal from checked credential"]
    K --> L{"Authorization by scope, action, resource?"}
    L -- "No" --> M["403 Forbidden"]
    L -- "Yes" --> N["Idempotency and business logic"]
```

**Credential:** `X-Client-Id` and `X-Key-Id` after trimming are still **caller-asserted data** until HMAC is verified. The server looks up the shared secret matching client/key ID, environment, algorithm, and key state. Avoid using trimmed header values directly as permissions.

**Replay:** `X-Timestamp` and `X-Nonce` must be inside the signed data. The server checks the time window (e.g., ±300 seconds) and claims the nonce via an **atomic operation in a shared store** scoped per client; TTL must cover the period during which the request remains acceptable. Do not claim the nonce before HMAC succeeds, because a caller lacking the key could occupy a legitimate client's nonce.

**Rotation:** the key ID is signed and looked up against its corresponding secret. During periodic rotation, a bounded transition window can exist. If a key is compromised, it must be revoked immediately, propagating `REVOKED` state to all instances; **do not keep accepting a compromised secret** merely to avoid disruption.

**Authorization:** a valid request sent by `merchant-42` might only be allowed to create settlements for accounts owned by that merchant. HMAC proves possession of a credential, not permission across all resources. After authentication, check principal/permissions, scopes, account ownership, and business limits. Missing or invalid signatures typically return `401`; successful authentication lacking permissions typically returns `403`.

**Idempotency:** a signed `X-Idempotency-Key` prevents tampering with the retry identifier, but the system still needs an idempotency store and proper conflict handling. It does not replace nonces and does not automatically guarantee exactly-once business execution.

**Infrastructure errors:** when the verifier lacks the `HmacSHA256` provider or the nonce store malfunctions, sensitive endpoints must **fail closed**. Never turn a system error into "authentication succeeded".

## 9. Practice: Designing a Test Suite for Trim Whitespace

### 9.1. What Should a Test Vector Contain?

The test suite should not contain only expected HTTP statuses. To detect mismatches, include at least:

```yaml
contract: HTTP-HMAC-TRIM-V1
method: POST
rawPath: /v1/settlements
rawQuery: currency=VND
authority: api.example.test
headers:
  Content-Type: "  application/json  "
  X-Client-Id: " merchant-42 "
  X-Idempotency-Key: " st-101 "
  X-Key-Id: " k-2026-11 "
  X-Nonce: " Rk8t15Yv0jOa8Pn6 "
  X-Purpose: " monthly  settlement "
  X-Timestamp: " 1790000000 "
bodyUtf8: '{"settlementId":"st-101","amount":250000}'
expected:
  canonicalContentType: application/json
  canonicalClientId: merchant-42
  canonicalPurpose: "monthly  settlement"
  bodySha256Hex: <calculate-with-independent-test-tool>
  fullCanonicalBytesHex: <calculate-with-independent-test-tool>
  signatureBase64Url: <calculate-with-a-test-secret-only>
```

The `expected` fields in angle brackets above **have not been computed yet**, so this is only a **skeleton to complete yourself**, not a ready-to-use cryptographic vector. Use a dedicated test secret, compute canonical bytes/digest/HMAC independently, and "freeze" the results to test across Java, JavaScript, or another client language.

### 9.2. Test Case Matrix

| Test | Input / action | Expected outcome |
| --- | --- | --- |
| T01 | Header `X-Client-Id: merchant-42`, no extra OWS | Canonical = `x-client-id:merchant-42` |
| T02 | Leading SP `"  merchant-42"` | Canonical identical to T01 |
| T03 | Trailing SP `"merchant-42  "` | Canonical identical to T01 |
| T04 | Leading HTAB `"\tmerchant-42"` | Canonical identical to T01 if HTTP adapter accepts that syntax |
| T05 | Trailing HTAB `"merchant-42\t"` | Canonical identical to T01 if adapter accepts |
| T06 | Mixed OWS `" \t merchant-42 \t "` | Canonical identical to T01 |
| T07 | Value `"monthly  settlement"` | Preserves **two internal SPs**, no collapse |
| T08 | Changing `"monthly  settlement"` to `"monthly settlement"` after signing | HMAC mismatch |
| T09 | Internal HTAB in `"monthly\tsettlement"` | Reject per v1 |
| T10 | CR at start or end of value | Reject, do not trim into valid value |
| T11 | LF at start or end of value | Reject |
| T12 | CRLF/obs-fold in value | Reject at HTTP parser/adapter |
| T13 | NUL/DEL/control byte | Reject |
| T14 | NBSP or Unicode space at edges | Reject per ASCII policy |
| T15 | Header value containing only OWS | Trims to empty then rejected by required schema |
| T16 | `Content-Type: application/json` plus edge OWS | Identical canonical |
| T17 | `Content-Type: application/json; charset=utf-8` | Reject per v1 exact Content-Type |
| T18 | Header name `X-CLIENT-ID` with different case | Same canonical name `x-client-id` |
| T19 | Reordering the seven signed headers | Canonical input unchanged |
| T20 | Two `X-Client-Id` with different case and different values | Reject duplicate |
| T21 | Two `X-Key-Id` with identical value | Still reject duplicate |
| T22 | Missing `X-Nonce` | Reject missing header |
| T23 | Header already coalesced duplicates before verifier | Check must be upstream; test detects lack of visibility |
| T24 | Adding `X-Debug` not in signed list | HMAC unchanged; backend must not use it to alter permissions |
| T25 | Modifying key ID after signing without modifying signature | HMAC mismatch or invalid lookup |
| T26 | Modifying timestamp after signing | HMAC mismatch |
| T27 | Modifying nonce after signing | HMAC mismatch |
| T28 | Modifying amount in body after signing | Body digest/HMAC changes |
| T29 | Gateway only changes header name case | Still verifies under lowercase contract |
| T30 | Gateway only strips valid edge OWS | Still verifies if contract input matches |
| T31 | Gateway collapses internal SP | HMAC mismatch or blocked due to non-contract transform |
| T32 | Gateway rewrites authority/path before verifier | Detect canonical mismatch; verify at proper boundary |
| T33 | Replaying exact signed request, duplicate nonce | Mathematically valid HMAC but replay check rejects |
| T34 | Sending same nonce concurrently via two instances | At most one atomic nonce claim succeeds |
| T35 | Key ID is `REVOKED`, HMAC still matches old secret | Reject credential at all verifiers |
| T36 | Valid HMAC, principal lacks settlement permission | Authentication passes, authorization returns `403` |
| T37 | Client sends self-declared `X-Verified-Client: admin` | Do not grant permission; gateway strips fake header |
| T38 | Malformed Base64url signature or duplicate header | Reject, do not grant principal |
| T39 | JVM/provider lacks `HmacSHA256` | Fail closed, do not fall back to another algorithm |
| T40 | Nonce store cannot write/read | Fail closed for sensitive endpoints |

### 9.3. Scenario A — "If SP Is Added, Must the Signature Change?"

A Java client signs `X-Client-Id: merchant-42`, but the HTTP library inserts two spaces after the colon before the value. The server still receives the correct client ID.

**Analysis:** Under the v1 contract, SPs at the **value edges** are trimmed, so the canonical header value is identical and HMAC can still succeed, provided other components remain unchanged. However, if the library inserts SP **inside** the signed value, HMAC will differ or the schema will reject it.

### 9.4. Scenario B — "Can `String.trim()` Fix CRLF?"

A gateway turns `"\r\nmerchant-42"` into `"merchant-42"` via `trim()` and then successfully verifies the HMAC.

**Analysis:** This is unsafe handling. CR/LF are control characters, not part of the permitted OWS set. The contract requires **validate then reject**, not letting a generic trim API turn anomalous input into a valid identity. Potential parser/header injection across layers must be investigated.

### 9.5. Scenario C — "One Header Name, Two Values"

A request has `X-Client-Id: merchant-42` and `x-client-id: admin`. The gateway uses the first value to verify, while the service uses the last value when recording the principal.

**Analysis:** This is a **parser disagreement** bug, unfixable by trimming alone. Reject any duplicate signed header before coalescing; the backend must not read client ID from the request directly when a principal has already been authenticated by the verifier.

### 9.6. Scenario D — "Valid HMAC, Yet Business Logic Uses Modified Header"

The client sends `X-Purpose: monthly  settlement` with two internal SPs. The gateway computes HMAC properly on this value, but downstream middleware collapses it to `monthly settlement`; the handler uses purpose to choose a different processing group.

**Analysis:** The field used by the handler was **altered after verification**, risking breaking the signature's meaning. Ensure the handler uses the exact signed canonical semantics or prevent middleware from modifying security/business-relevant values after authn.

### 9.7. Scenario E — "Does Successful Trimming Mean Permission to Create a Settlement?"

A client with a valid HMAC secret sends `X-Client-Id: merchant-42` with valid OWS and gets verified. The body requests creating a settlement for an account belonging to `merchant-73`.

**Analysis:** Trimming/canonicalization only makes signature computation consistent; HMAC authenticates `merchant-42`'s credential, **not authorization over another account**. Authorization must still check principal, scope, and resource ownership, returning `403` when unauthorized.

## 10. Trim Whitespace Implementation Checklist

- [ ] Define OWS precisely as edge **SP/HTAB** and explicitly state whether they are trimmed or forbidden; do not use a vague "whitespace" concept.
- [ ] Validate control/CR/LF/DEL/non-ASCII per protocol **before trimming**, rejecting obs-fold and parser ambiguity.
- [ ] Distinguish **trim** from **collapse** of internal whitespace; preserve exact business-meaningful bytes.
- [ ] Do not use `String.trim()`, `String.strip()`, or unconditional whitespace regexes as protocol definitions.
- [ ] Normalize header names to ASCII lowercase; required signed headers appear exactly once, including case variants.
- [ ] Duplicate signed headers must be detected before proxies/frameworks merge them; missing headers or empty values must not be auto-filled.
- [ ] Per-header schemas are checked after trimming: content-type, client ID, key ID, timestamp, nonce, idempotency key, and other sensitive fields.
- [ ] Canonical request includes consistent version/domain separation, method, URI/query, authority, canonical headers, signed name list, exact body digest, LF, and UTF-8.
- [ ] Accept only one canonicalization contract/version; do not try multiple trim/collapse methods to "cure" signature mismatches.
- [ ] Test proxies/gateways, HTTP/1.1→HTTP/2/3, casing, OWS, duplicates, obs-fold, Host rewrites, and body transforms.
- [ ] Shared secret is looked up by client ID/key ID in a trusted store, checking status, rotation/revocation, and never logged.
- [ ] Timestamp/nonce are inside the signed input; check freshness and claim nonce atomically after valid HMAC, failing closed when replay protection fails.
- [ ] Verified principal is issued only after successful authentication; independent authorization by scope/action/resource and business-level idempotency apply.
- [ ] Test vectors include **exact canonical bytes** and independent expected HMAC, not just round-trips within one implementation.

**Conclusion:** *Trim whitespace* in HMAC request authentication is a **byte-level rule of the signing contract**, not a cosmetic "string cleanup" operation. Only when client and verifier agree on which OWS characters are stripped from both ends, which characters must be rejected, and which internal spaces are preserved will canonical headers remain stable across HTTP layers. Controlling duplicates/parser disagreement, preventing replay, revoking keys, and enforcing authorization remain indispensable independent layers of defense.
