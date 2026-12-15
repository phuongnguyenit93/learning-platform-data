# Encoding Keys in Query Canonicalization for HMAC Request Authentication

## 1. "Key" Here Means Query Parameter Name, Not Shared Secret

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, an HTTP client and server use a **shared secret** to compute/verify an HMAC over a **canonical request**: method, URI, headers, and/or hash of the raw body according to a signing contract. When a URI has a query string, the server must decide **how to represent those parameters as bytes before signing**. The topic **"Encode key"**, under the **"Query canonicalization"** chapter, specifically addresses **encoding query parameter names** (query parameter keys/names), such as `tenantId`, `page`, or `filter[name]`—not how to encode an HMAC secret key.

Three different concepts that all contain the word "key":

| Concept | Example | Role |
| --- | --- | --- |
| **Query key** / parameter name | `tenantId`, `sort`, `tên` | Client-chosen data in the URI; must be parsed/encoded per rules before signing and business processing. |
| **HMAC key ID** | `partner-17:v4` | Identifier allowing the server to look up the authorized secret/algorithm/version record; this header alone does not prove identity. |
| **HMAC shared secret** | 32 securely provisioned random bytes | Secret used to compute the MAC; **never** placed in URLs, queries, source code, or logs. |

A request might look like this:

```http
GET /v1/orders?z=2&na%6De=An%20B%C3%ACnh&flag=a+b HTTP/1.1
Host: api.example.test
X-HMAC-Key-Id: partner-17:v4
X-HMAC-Timestamp: 1795838400
X-HMAC-Nonce: 39e219abdf954bf0bfeadfc14986ba02
X-HMAC-Signature: <base64-full-hmac-tag>
```

In this example, the query has three **raw keys**: `z`, `na%6De`, and `flag`. To perform canonicalization, a protocol may require:

1. Parse the query into name/value pairs per the contract.
2. Percent-decode names **once**, using UTF-8 with strict parse error checking.
3. Re-encode names strictly per **RFC 3986 unreserved**.
4. Sort pairs by **encoded key**, then join into the canonical query.
5. Include the canonical query (with the chosen method/path/headers/body) in the HMAC input.

Result for the example:

```text
flag=a%2Bb&name=An%20B%C3%ACnh&z=2
```

The system is safe only when **the server produces the exact same canonical query** and **the router/authorizer understands the same keys and values**. If the verifier decodes the `tenant` name one way while the service decodes it another way, a valid HMAC signature can still accompany an incorrect authorization decision.

### After This Lesson, You Should Be Able To

- Distinguish **raw query**, **decoded query key**, and **percent-encoded canonical key**.
- Encode query names using **UTF-8** and consistent percent-encoding rules; avoid confusing `+` and spaces.
- Identify duplicate names after decoding/normalization, empty keys, malformed escapes, double encoding, and ambiguous Unicode.
- Sort by **encoded key**, without implicitly using duplicate-dropping maps or form parsers.
- Implement Java 17+ code with strict error checking and integrate the canonical query into HMAC requests.
- Test proxies/gateways, timestamp/nonce replay protection, key rotation, and tenant/resource authorization.

## 2. Raw, Decoded, and Encoded Keys Are Three Distinct States

Consider the raw query:

```text
?na%6De=An%20B%C3%ACnh&flag=a+b
```

The `?` only separates the path from the query; it is **not part of the raw query** received by the parser. States of the name:

| Raw key on request target | After single percent-decode | Canonical encoded key |
| --- | --- | --- |
| `na%6De` | `name` | `name` |
| `flag` | `flag` | `flag` |
| `t%C3%AAn` | `tên` | `t%C3%AAn` |
| `filter%5Bname%5D` | `filter[name]` | `filter%5Bname%5D` |
| `user+name` | `user+name` (not `user name`) | `user%2Bname` |
| `user%20name` | `user name` | `user%20name` |
| `percent%25` | `percent%` | `percent%25` |
| `a%2Fb` | `a/b` | `a%2Fb` |

The **raw key** is the characters/bytes transmitted in the request target, e.g., `na%6De`. The **decoded key** is the logical value identifying the parameter, e.g., `name`. The **canonical encoded key** is the unique contract representation, e.g., `name`. Keeping raw input untouched does not automatically yield the canonical key.

### 2.1 Percent-Encoding Operates at the UTF-8 Byte Level

Under the common RFC 3986 rule, the **unreserved** character group is left untouched:

```text
ALPHA    A-Z a-z
DIGIT    0-9
- . _ ~
```

Other bytes are represented as `%HH`, where `HH` are **two uppercase hex digits** in this lesson's contract. Encoding steps for a logical key:

```text
Unicode String
  -> UTF-8 bytes
  -> keep ASCII unreserved bytes as-is
  -> encode other bytes as %HH (uppercase hex)
```

Example key `tên`:

```text
String:        tên
UTF-8 bytes:   74 C3 AA 6E
Encoded key:   t%C3%AAn
```

A single Unicode character can span multiple UTF-8 bytes, so never percent-encode Java UTF-16 `char` code units directly. Encoding `ê` as `%EA` using a non-UTF-8 encoding can cause the client and server to decode it differently.

### 2.2 Characters Prone to Disagreement

| Logical key to encode | Canonical key in sample contract | Reason |
| --- | --- | --- |
| `client_id` | `client_id` | Underscore is unreserved. |
| `sort~by` | `sort~by` | Tilde `~` is unreserved. |
| `a-b.c` | `a-b.c` | `-` and `.` are unreserved. |
| `user name` | `user%20name` | Space is byte `0x20`, **never converted to `+`**. |
| `a+b` | `a%2Bb` | Plus sign means literal plus in URI queries. |
| `a&b` | `a%26b` | Raw `&` typically separates two parameters. |
| `x=y` | `x%3Dy` | Raw `=` separates name and value per the sample contract. |
| `a/b` | `a%2Fb` | Slash is not unreserved; encode inside **query keys**. |
| `filter[name]` | `filter%5Bname%5D` | Square brackets are not unreserved. |
| `a:b` | `a%3Ab` | Colon is encoded since it is not unreserved. |
| `a%v` | `a%25v` | Percent sign must be encoded to avoid ambiguous escapes. |
| `mã` | `m%C3%A3` | Letter `ã` is encoded as UTF-8 bytes. |

These are **normalization rules of the example protocol**, not a claim that all URIs must percent-encode all reserved characters everywhere. What matters is that **the client and server use the exact same contract** and distinguish query keys from paths, authority, or form payloads.

### 2.3 Why Not Use `URLEncoder` / `URLDecoder` Directly?

Java's `java.net.URLEncoder` and `URLDecoder` are designed for **HTML form encoding**, where spaces are represented as `+` and raw `+` decodes to space. That is **not** the same rule as **RFC 3986 key percent-encoding** in the sample contract.

Example:

```text
Logical name:    user name
RFC3986 encode:  user%20name
Form encode:     user+name

Logical name:    a+b
RFC3986 encode:  a%2Bb
Form encode:     a%2Bb
```

If the server runs `URLDecoder.decode(rawKey, UTF_8)` on query key `user+name`, it may interpret it as `user name`. Yet this lesson's contract specifies `+` **is strictly plus**, not a space. Therefore, **do not use a form decoder as a general URI canonicalizer**. `URLEncoder`/`URLDecoder` may be used for an **explicitly specified** form protocol, provided the two contracts are never mixed.

## 3. Defining Contract QK-V1: Exact Key Encoding

To eliminate ambiguous rules, we define the **illustrative contract `HMAC-REQUEST/QK-V1`** for query canonicalization. QK-V1 **is not an automatic standard for every HMAC system**, but a self-contained design for study and practice.

### 3.1 Input and Parsing Rules

| Component | QK-V1 rule |
| --- | --- |
| Request target | HTTP **origin-form**: raw path and raw query; adapter captures them before any out-of-contract proxy rewrite. |
| `?` character | Separates path and query. Raw query passed to the parser **excludes `?`**. |
| Absent query | `/v1/orders` ⇒ canonical query is the empty string. |
| Empty query with `?` | `/v1/orders?` ⇒ **rejected** to avoid ambiguity with an absent query. |
| Pair separator | Raw `&` only; do not treat `;` as a secondary delimiter. |
| Name/value split | Requires at least one raw `=`; split on **the first `=`**. Value may be empty. |
| Key name | Non-empty after decoding; may contain valid UTF-8 if business policy permits. |
| Percent-decoding | Each escape must be `%` + 2 ASCII hex digits; decode **once** into bytes, then strict UTF-8. |
| Raw `+` sign | Interpreted as **literal plus**, not converted to space. |
| Charset/Unicode | UTF-8; do not silently apply NFC/NFD, lowercasing, or case-folding on key names. |
| Key encoding | Keep RFC 3986 unreserved; encode all other bytes as **uppercase** hex `%HH`. |
| Value encoding | This sample applies the **same** percent-encoding rules to produce canonical values. |
| Duplicate keys | **Reject** if two raw keys decode + encode to **the same canonical key**. |
| Sorting | Sort **by canonical-encoded key**, ascending ASCII order; encoded keys contain only ASCII. |
| Limits | Example: raw query max 4096 ASCII characters, max 64 pairs, key/value bounded per application. |

QK-V1 intentionally **forbids duplicate keys**, because one backend might read the first value while another reads the last. Real APIs needing `tag=one&tag=two` require a **different contract version** specifying key/value sorting, multimaps, and how the authorizer interprets repeated parameters—not just switching to `List` in code implicitly.

### 3.2 A Key Canonicalization Pipeline

```mermaid
flowchart TD
    A[Raw query from ingress] --> B[Check limits/ASCII/escapes]
    B --> C[Split raw &, split first =]
    C --> D[Percent-decode each key once]
    D --> E[Strict UTF-8; check empty/control keys]
    E --> F[Percent-encode key per unreserved and uppercase %HH]
    F --> G{Duplicate canonical key?}
    G -- Yes --> X[Reject ambiguous input]
    G -- No --> H[Decode/encode value per contract]
    H --> I[Sort pairs by encoded key]
    I --> J[Join key=value with &]
    J --> K[Canonical query bytes for HMAC]
```

If raw key `%74enant` arrives, percent-decoding produces `tenant` and the canonical encoder produces `tenant`. Another raw key `tenant` yields the same canonical name. When both appear together, **they must be rejected** before reaching the router/service; one layer must never treat `%74enant` and `tenant` as distinct.

### 3.3 Signing the Raw Query vs. Signing the Canonical Query

These are two distinct strategies:

- **Signing raw query:** ordering, `%2f`/`%2F` escape casing, and `na%6De`/`name` spelling all become preserved bytes. Even meaning-preserving proxy rewrites can break the MAC.
- **Signing canonical query:** multiple raw spellings can map to **the same canonical bytes** (e.g., `na%6De` and `name` when appearing alone). This is **intentional in normalization**, provided the verifier, router, and authorizer all use the same parsed values without parser differentials.

If the goal is to prove **the exact original raw request target** traversed the network byte-for-byte unchanged, choose raw-target signing instead of assuming canonical query preserves every difference. If choosing canonical query, every representation normalized to the same meaning must have **deterministic, auditable rules**.

## 4. Step-by-Step Walkthrough with a Raw Query

Input:

```text
z=2&na%6De=An%20B%C3%ACnh&flag=a+b
```

Split pairs:

| Raw key | Raw value | Decoded key | Decoded value |
| --- | --- | --- | --- |
| `z` | `2` | `z` | `2` |
| `na%6De` | `An%20B%C3%ACnh` | `name` | `An Bình` |
| `flag` | `a+b` | `flag` | `a+b` |

Encode keys and values:

| Encoded key | Encoded value | Canonical pair |
| --- | --- | --- |
| `z` | `2` | `z=2` |
| `name` | `An%20B%C3%ACnh` | `name=An%20B%C3%ACnh` |
| `flag` | `a%2Bb` | `flag=a%2Bb` |

Sort by **ASCII encoded key**: `flag`, `name`, `z`.

Result:

```text
flag=a%2Bb&name=An%20B%C3%ACnh&z=2
```

Notice: the client sent `flag=a+b` and the server signed **`flag=a%2Bb`** per QK-V1. If the controller then runs a form decoder on the raw URL and interprets `flag` as `a b`, business data **diverges** from what the verifier authenticated. That is why **the decoded values accepted by the canonicalizer** should be passed directly into authorization logic rather than letting the controller re-parse with a different library.

### 4.1 Canonical Key Ordering Is Case-Sensitive

Suppose keys `A`, `a`, `z`, `%5Fid` appear. After decoding/encoding:

```text
A
a
z
_id
```

Ascending ASCII order: `A`, `_id`, `a`, `z` (because `A` is 65, `_` is 95, `a` is 97). **Do not lowercase keys** unless the contract allows it; one layer treating `Tenant` and `tenant` as identical while the verifier treats them as distinct creates authorization discrepancies.

**Sort by the encoded key, not the raw key.** For example, `na%6De` canonicalizes to `name`, so its sort position must be based on `name`. QK-V1 uses ascending ASCII order of the encoded string; since unreserved characters and `%HH` consist solely of ASCII, Java's `String.compareTo` matches this ASCII ordering.

### 4.2 Input Pairs That Must Not Be Silently Merged

| Raw input | QK-V1 handling | Reason |
| --- | --- | --- |
| `tenant=t42&%74enant=t99` | **Reject** | Two keys canonicalize to `tenant`. |
| `a+b=1&a%2Bb=2` | **Reject** | Raw `+` keeps plus meaning, so both keys canonicalize to `a%2Bb`. |
| `x=1&x=2` | **Reject** | Explicit duplicate key. |
| `=empty-key` | **Reject** | Empty key. |
| `flag` | **Reject** | Missing raw `=` per QK-V1. |
| `flag=` | **Accept** | Empty value explicitly represented. |
| `a=%GG` | **Reject** | Malformed escape, invalid hex. |
| `name=%FF` | **Reject** | Percent byte does not form valid UTF-8. |
| `q=%252F` | **Accept** if value allowed | Decoded once to `%2F`, re-encoded as `%252F`; **never decoded a second time to slash**. |
| `x=1&&y=2` | **Reject** | Empty pair between two `&`. |
| `x=1;admin=1` | Value of `x` contains `;`, encoded as `%3B` | Do not treat `;` as a delimiter; business layer must keep the same rule. |

This is an **application security boundary**: if a controller or gateway double-decodes, treats `;` as a delimiter, or resolves duplicates via "last wins," a matching MAC does not guarantee policy was enforced on the right resource.

## 5. Unicode, Character Normalization, and Visually Similar Names

### 5.1 Visually Identical Strings May Have Different UTF-8 Bytes

A displayed name "é" has at least two Unicode representations:

- **NFC/precomposed:** `é` is code point U+00E9, UTF-8 `C3 A9`, encoded as `%C3%A9`.
- **Decomposed:** `e` + U+0301, UTF-8 `65 CC 81`, encoded as `e%CC%81`.

QK-V1 **does not apply implicit Unicode normalization**. Hence two keys can look alike to a reader yet produce different encoded keys. If a framework, database, or service applies NFC, lowercasing, or accent-folding during lookup, they may collapse into one key downstream of the verifier.

**Two safe approaches:**

1. Keep QK-V1 without Unicode normalization, but require layers handling security-sensitive keys to use **the exact decoded string** without altering comparison rules; consider restricting names like `tenantId`, `role`, and `resourceId` to an **ASCII allowlist**.
2. Define a different canonical version **with deterministic Unicode normalization** (e.g., NFC before encoding), paired with duplicate detection **after normalization**, golden vectors, and consistent rules from client to database.

Never add `Normalizer.normalize(...)` to a published V1 implementation without changing the version if doing so alters canonical bytes. Writing "Unicode is usually normalized" is under-specified.

### 5.2 Restricting Authorization-Sensitive Keys

An API may permit Unicode query names in search, yet authorization-controlling parameters like `tenantId`, `scope`, `userId`, and `action` rarely need arbitrary Unicode. Publish a **per-endpoint key allowlist**, such as `tenantId` or `limit`, and reject unknown security-sensitive keys if policy forbids them.

For example, `TenantId` and `tenantId` are treated as **two distinct keys** in QK-V1. If the business layer uses a case-insensitive map and merges them, either reject that pair at the boundary or standardize case folding **in a new contract**, rather than letting two layers disagree.

### 5.3 Never Substitute "Unicode Strings" for a Byte-Level Protocol

Java `String` uses UTF-16; a string with an **unpaired surrogate** is not a valid sequence of Unicode scalar values. `getBytes(UTF_8)` in some APIs may silently substitute unencodable characters, causing subtle bugs. For signature data, configure UTF-8 encoders/decoders with **`CodingErrorAction.REPORT`**, refusing to silently replace errors with ``.

## 6. Java 17+: Percent-Encoding Query Keys and Canonicalizing Pairs

The following code implements **contract QK-V1**: percent-decode raw components into bytes with strict UTF-8, encode per unreserved, reject duplicates **after canonicalization**, and sort by encoded key. The encoder applies to both **keys and values**, while the lesson centers on **keys**.

**Scope note:** this is a canonical query class, not a complete HTTP URL parser. The HTTP adapter must extract the **raw query** at a trusted point and validate origin-form/path/authority/fragments and HTTP header limits. The server must also enforce key policies, timestamp/nonce checks, and authorization at the appropriate layer.

### 6.1 Self-Contained Java Class

```java
import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.StringJoiner;

public final class QueryKeyCanonicalV1 {
    private static final char[] HEX = "0123456789ABCDEF".toCharArray();

    private QueryKeyCanonicalV1() {}

    public record Result(
            String canonicalQuery,
            Map<String, String> decodedParameters) {}

    private record Entry(
            String encodedKey,
            String encodedValue,
            String decodedKey,
            String decodedValue) {}

    // rawQuery EXCLUDES '?'; null means the query is absent.
    public static Result canonicalize(String rawQuery) {
        if (rawQuery == null) {
            return new Result("", Map.of());
        }
        if (rawQuery.isEmpty() || rawQuery.length() > 4096) {
            // "/path?" is forbidden; "/path" (null) is allowed.
            throw new IllegalArgumentException("Invalid raw query size");
        }

        String[] rawPairs = rawQuery.split("&", -1);
        if (rawPairs.length > 64) {
            throw new IllegalArgumentException("Too many query parameters");
        }

        List<Entry> entries = new ArrayList<>();
        Set<String> seenEncodedKeys = new HashSet<>();
        for (String rawPair : rawPairs) {
            int separator = rawPair.indexOf('=');
            if (separator <= 0) {
                // Empty key, empty pair, or missing '=' are forbidden.
                throw new IllegalArgumentException("Invalid query pair");
            }

            // Only the first '=' separates name and value.
            String decodedKey =
                    decodeRawComponent(rawPair.substring(0, separator));
            String decodedValue =
                    decodeRawComponent(rawPair.substring(separator + 1));
            if (decodedKey.isEmpty()) {
                throw new IllegalArgumentException("Empty query key");
            }

            String encodedKey = encodeUtf8(decodedKey);
            String encodedValue = encodeUtf8(decodedValue);
            if (encodedKey.length() > 768 || encodedValue.length() > 6144) {
                throw new IllegalArgumentException("Query field too long");
            }

            // Two different raw keys canonicalizing to the same key:
            // reject rather than letting a framework pick first/last.
            if (!seenEncodedKeys.add(encodedKey)) {
                throw new IllegalArgumentException("Duplicate query key");
            }
            entries.add(new Entry(
                    encodedKey, encodedValue, decodedKey, decodedValue));
        }

        // Encoded key is pure ASCII, so String.compareTo == ASCII order.
        entries.sort(Comparator.comparing(Entry::encodedKey));

        StringJoiner canonical = new StringJoiner("&");
        Map<String, String> decoded = new LinkedHashMap<>();
        for (Entry entry : entries) {
            canonical.add(entry.encodedKey() + "=" + entry.encodedValue());
            decoded.put(entry.decodedKey(), entry.decodedValue());
        }
        return new Result(
                canonical.toString(),
                Collections.unmodifiableMap(decoded));
    }

    // Raw URI query component, DO NOT use form URLDecoder:
    // '+' is plus; %HH produces a byte; raw non-ASCII is forbidden in this contract.
    private static String decodeRawComponent(String raw) {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        for (int i = 0; i < raw.length(); i++) {
            char ch = raw.charAt(i);
            if (ch == '%') {
                if (i + 2 >= raw.length()) {
                    throw new IllegalArgumentException("Incomplete % escape");
                }
                int hi = hexValue(raw.charAt(i + 1));
                int lo = hexValue(raw.charAt(i + 2));
                if (hi < 0 || lo < 0) {
                    throw new IllegalArgumentException("Invalid % escape");
                }
                bytes.write((hi << 4) | lo);
                i += 2;
            } else {
                if (ch < 0x21 || ch > 0x7E
                        || ch == '#' || ch == '\\') {
                    throw new IllegalArgumentException(
                            "Invalid raw query character");
                }
                bytes.write((byte) ch);
            }
        }

        final String decoded;
        try {
            decoded = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(bytes.toByteArray()))
                    .toString();
        } catch (CharacterCodingException ex) {
            throw new IllegalArgumentException("Invalid UTF-8", ex);
        }

        // Do not allow control characters inside logical names/values.
        if (decoded.codePoints().anyMatch(Character::isISOControl)) {
            throw new IllegalArgumentException("Control character in query");
        }
        return decoded;
    }

    // Encode Unicode scalar values via UTF-8, keeping only RFC3986 unreserved.
    public static String encodeUtf8(String logicalValue) {
        final ByteBuffer buffer;
        try {
            buffer = StandardCharsets.UTF_8.newEncoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .encode(CharBuffer.wrap(logicalValue));
        } catch (CharacterCodingException ex) {
            throw new IllegalArgumentException("Invalid Unicode string", ex);
        }

        StringBuilder out = new StringBuilder(buffer.remaining() * 3);
        while (buffer.hasRemaining()) {
            int b = buffer.get() & 0xFF;
            boolean unreserved =
                    (b >= 'A' && b <= 'Z')
                    || (b >= 'a' && b <= 'z')
                    || (b >= '0' && b <= '9')
                    || b == '-' || b == '.' || b == '_' || b == '~';
            if (unreserved) {
                out.append((char) b);
            } else {
                out.append('%');
                out.append(HEX[(b >>> 4) & 0xF]);
                out.append(HEX[b & 0xF]);
            }
        }
        return out.toString();
    }

    private static int hexValue(char c) {
        if (c >= '0' && c <= '9') return c - '0';
        if (c >= 'A' && c <= 'F') return c - 'A' + 10;
        if (c >= 'a' && c <= 'f') return c - 'a' + 10;
        return -1;
    }
}
```

**Intentional choices in the code:**

1. **No form decoding of `+`.** ASCII `+` is preserved when decoding raw components and converted to `%2B` when encoding; spaces must be sent as `%20`.
2. **Strict UTF-8.** The decoder/encoder throws errors instead of substituting invalid bytes or surrogates with a replacement character.
3. **Unique canonical key.** After decoding + encoding, duplicate keys are rejected, including `tenant`/`%74enant` and `a+b`/`a%2Bb`.
4. **No Unicode or case normalization.** This is the QK-V1 contract; lower layers must not apply case-folding/NFC differently from the verifier.
5. **Split on the first `=`.** `x=a=b` is interpreted as value `a=b` and encoded as `x=a%3Db`. Key names containing `=` must be sent encoded as `%3D`.
6. **Absent `?` and empty query are distinct.** `rawQuery == null` produces an empty canonical query; `rawQuery.isEmpty()` is rejected.
7. **Resources:** limits query length and pair count to avoid memory/CPU-exhausting requests; real APIs need body/header/URL bounds at the gateway aligned with the backend.

This code **does not automatically block keys containing bidi-controls or Unicode confusables outside ISO controls**. For authorization-determining parameters, apply a separate **name allowlist** (usually ASCII) at the endpoint layer after canonicalization; if expanding to support Unicode names, define an anti-confusable policy consistent with the datastore.

### 6.2 Verifying with a Java Example

```java
QueryKeyCanonicalV1.Result result =
        QueryKeyCanonicalV1.canonicalize(
            "z=2&na%6De=An%20B%C3%ACnh&flag=a+b");

String expected = "flag=a%2Bb&name=An%20B%C3%ACnh&z=2";
if (!expected.equals(result.canonicalQuery())) {
    throw new AssertionError("Canonical query mismatch");
}
if (!"An Bình".equals(result.decodedParameters().get("name"))) {
    throw new AssertionError("Decoded query value mismatch");
}

String unicodeName = QueryKeyCanonicalV1.encodeUtf8("tên");
if (!"t%C3%AAn".equals(unicodeName)) {
    throw new AssertionError("RFC3986 UTF-8 encoding mismatch");
}

// Duplicate keys after normalization must be rejected.
try {
    QueryKeyCanonicalV1.canonicalize(
            "tenant=t42&%74enant=t99");
    throw new AssertionError("Duplicate query key was accepted");
} catch (IllegalArgumentException expectedRejection) {
    // PASS: contract QK-V1 rejects duplicate encoded keys.
}
```

The `try/catch` test above illustrates intent; in a real test suite, use `assertThrows` or a helper that does not accidentally catch `AssertionError`, and isolate each case into its own independent test. Add cross-language golden vectors to catch discrepancies in how Java, Go, Node, or Python interpret `+`, percent bytes, or UTF-8.

## 7. Including the Canonical Query in a Versioned HMAC Request

Suppose contract `HMAC-REQUEST/QK-V1` defines the **canonical query** as above, while method, path, audience, headers, and body are canonicalized by independent rules. The client sends:

```http
GET /v1/orders?z=2&na%6De=An%20B%C3%ACnh&flag=a+b HTTP/1.1
Accept: application/json
X-HMAC-Key-Id: partner-17:v4
X-HMAC-Timestamp: 1795838400
X-HMAC-Nonce: 39e219abdf954bf0bfeadfc14986ba02
X-HMAC-Signature: <base64-full-tag>
```

This example uses HMAC-SHA256 and an **empty body**. The canonical request specifies **10 lines**, exact ordering and `LF` delimiters, with no trailing LF:

```text
HMAC-REQUEST/QK-V1
HMAC-SHA256
GET
/v1/orders
canonical-query:flag=a%2Bb&name=An%20B%C3%ACnh&z=2
audience:orders-api/prod
x-hmac-key-id:partner-17:v4
x-hmac-timestamp:1795838400
x-hmac-nonce:39e219abdf954bf0bfeadfc14986ba02
body-sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

The final line is the SHA-256 hex of an **empty raw body byte array**. If the request has a body, compute SHA-256 over the **raw body bytes** without stringifying or re-serializing JSON. Signature computation:

```text
canonicalBytes = UTF8(10_lines_LF_no_trailing_LF)
macBytes       = HMAC_SHA256(secretBytes, canonicalBytes) // 32 bytes
signature      = Base64_Standard_Padded(macBytes)         // 44 chars
```

In Java, the validated components can be joined as follows:

```java
import java.nio.charset.StandardCharsets;
import java.util.List;

String canonicalQuery =
        QueryKeyCanonicalV1.canonicalize(rawQuery).canonicalQuery();

String canonicalText = String.join("\n",
        "HMAC-REQUEST/QK-V1",
        "HMAC-SHA256",
        "GET",
        rawPath, // path validated separately, not decoded path
        "canonical-query:" + canonicalQuery,
        "audience:orders-api/prod",
        "x-hmac-key-id:" + keyId,
        "x-hmac-timestamp:" + epochSeconds,
        "x-hmac-nonce:" + nonce,
        "body-sha256:" + bodyHashHex);

byte[] canonicalBytes =
        canonicalText.getBytes(StandardCharsets.UTF_8);
// Client side: HmacSHA256(secretBytes, canonicalBytes), then Base64 tag.
// Server side: rebuild from raw HTTP request and compare MAC bytes.
```

This snippet only shows **field assembly**; `rawPath` must come from a trusted ingress and be validated per the **path contract**, containing no CR/LF that could inject canonical lines. `keyId`, timestamp, nonce, digest, and signed headers must also be format/duplicate-checked by the adapter before joining; `bodyHashHex` must be computed from actual body bytes, never accepted pre-computed from the client.

**Note:** HMAC here protects the **canonical query**, not each original raw query byte. For example, keys `na%6De` and `name` appearing individually both produce canonical `name`, so they can yield **the same MAC** if all other components stay unchanged. That is QK-V1's intended semantics, not a cryptographic flaw. Consequently, the application **must use the exact same canonicalized query model as the verifier** so resource policies cannot be bypassed.

### 7.1 Why Must Timestamp and Nonce Be Signed Alongside the Query?

If an old request is captured and replayed verbatim, the HMAC will still match regardless of how accurately the query is encoded. The contract must include **timestamp + nonce inside the canonical bytes**. The server:

- Checks epoch-seconds timestamp against a window using a trusted clock.
- Verifies key/algorithm/version and HMAC over the exact canonical bytes.
- Reserves the nonce **atomically** in a shared store, e.g., `SET ... NX EX ...` with a TTL covering the entire period the timestamp remains valid; fails closed if the store errors.
- Constructs the principal from verified key metadata; performs **authorization** by action, tenant/resource, and server-side policy.
- Uses separate idempotency for side-effecting endpoints, because two valid requests with different nonces can still share the same business intent.

### 7.2 QK-V1 and Key Rotation

Canonical query version is not synonymous with key version. A client can rotate its secret `partner-17:v4` → `partner-17:v5` while keeping QK-V1, as long as the server pins **algorithm = HmacSHA256, canonicalVersion = QK-V1, audience = orders-api/prod** per key metadata.

When changing encoding rules (e.g., switching `%20` to `+`, adding NFC normalization, or permitting duplicate keys), create a **new canonical version and new golden vectors**. Never allow a client to send `X-Canonical-Version: v0` to force the server onto weaker rules; the server selects the version from the key record and blocks uncontrolled fallbacks.

## 8. Why Gateways and Frameworks Break Key Encoding

Many HTTP components can mutate the query before the application sees it: CDN, WAF, API gateway, load balancer, reverse proxy, HTTP/2-to-HTTP/1.1 bridge, servlet container, and client SDKs.

| Symptom | Risk | Control |
| --- | --- | --- |
| Gateway changes `%6D` to `m` in key | Breaks HMAC under raw-target signing; under QK-V1 may still yield the same canonical key. | Clarify whether signing raw or normalized query; capture exact raw target at verification point. |
| Proxy turns `+` into space | Canonical key/value and semantics may change; URI vs. form decoding ambiguity. | Do not substitute a form parser for an RFC3986 parser; reject if semantics aren't preserved. |
| Framework parses query into `Map<String,String>` | Drops duplicates, ordering, and `=`; `tenant` may be picked differently by an earlier layer. | Canonicalize before losing raw query; reject duplicates and use a consistent decoded model. |
| WAF or proxy lowercases query keys | `TenantId` and `tenantId` merge outside contract, potentially impacting permissions. | Never silently case-fold; test end-to-end. |
| Key collision after percent-decode `tenant`/`%74enant` | Verifier may authenticate one form while backend uses the other. | Reject after canonical encoding; align policy with router and authorizer. |
| Layer A decodes `%252F` once, layer B decodes again | Value turns from `%2F` into slash, changing path/ID in the service. | Enforce single decoding; never authorize on differently decoded values. |
| HTTP/2 `:path` pseudo-header rewritten on bridge | Original raw query bytes lost; canonical query may change. | Verify at ingress or pass original metadata over a trusted channel. |
| `?x` and `?x=` merged | In QK-V1, `?x` must be rejected while another parser may allow it. | One canonical parser validates input before business logic. |
| Client self-supplies `X-Original-URI` header | Attacker can spoof raw target to bypass checks if backend trusts header. | Gateway strips/overwrites, protects channel, and blocks gateway bypass. |

### 8.1 Two Verification Architectures

**Gateway verifies HMAC:** The gateway captures the raw target from ingress prior to rewrites, enforces QK-V1, key status, and timestamp/nonce, then forwards the **authenticated principal** to the backend over a trusted channel (mTLS or authenticated internal identity context). The backend must enforce **consistent resource/query semantics**, perform resource-level authorization, and reject internet-supplied "principal" headers.

**Backend verifies HMAC:** The gateway must preserve the signed raw request target and body, or pass original metadata over a protected channel, and the backend applies the canonical parser. Never let the gateway apply **last-wins** on duplicate query keys while the backend uses **first-wins**, especially for `tenantId`/`resourceId`.

A valid HMAC does not mean the client is authorized for any query value. For instance, a client holding `partner-17`'s valid secret can sign `tenantId=t-99` under QK-V1. **Authorization must check the principal against the actual queried tenant**, never treating a signed value as proof of permission.

## 9. Testing Key Encoding by Byte and by Behavior

Run at least two test tiers: **canonical query unit tests** and **full-path integration tests client → proxy/gateway → verifier → router → authorizer**. Test vectors must contain raw input, decoded key/value, canonical encoded string, canonical request bytes, and HMAC tag using a **test secret**. "Client signs and verifies itself" does not prove compatibility if both share the same rule bug.

| Case | Input/scenario | Outcome under QK-V1 |
| --- | --- | --- |
| Q01 | `na%6De=An%20B%C3%ACnh` | Canonical `name=An%20B%C3%ACnh`. |
| Q02 | `flag=a+b` | Canonical `flag=a%2Bb`; `+` is not space. |
| Q03 | `user%20name=a` | Canonical `user%20name=a`. |
| Q04 | `user+name=a` | Canonical `user%2Bname=a`; differs from Q03. |
| Q05 | `a%2Fb=1` | Logical key `a/b`; canonical key `a%2Fb`. |
| Q06 | `filter%5Bname%5D=v` | Canonical `filter%5Bname%5D=v`. |
| Q07 | `t%C3%AAn=Vi%E1%BB%87t` | Canonical keeps uppercase UTF-8 percent-encoding; decoded key `tên`. |
| Q08 | `a%2fb=1` | Canonical uppercase escape `a%2Fb=1`. |
| Q09 | `%74enant=t42&tenant=t99` | Reject: duplicate after decode/encode. |
| Q10 | `a+b=1&a%2Bb=2` | Reject: duplicate canonical key. |
| Q11 | `x=1&x=2` | Reject: duplicate raw key. |
| Q12 | `=value` | Reject: empty key. |
| Q13 | `flag` | Reject: missing `=`. |
| Q14 | `flag=` | Accept: empty value, canonical `flag=`. |
| Q15 | `name=%GG` or `name=%C3` | Reject: bad escape or incomplete UTF-8. |
| Q16 | `name=%FF` | Reject: invalid UTF-8 byte. |
| Q17 | `x=%252F` | Canonical `x=%252F`; no second decode. |
| Q18 | `x=1&&y=2` | Reject empty pair. |
| Q19 | `x=1;y=2` | Canonical `x=1%3By%3D2`; do not treat `;` as delimiter. |
| Q20 | `z=2&na%6De=An%20B%C3%ACnh&flag=a+b` | Sorts to `flag=a%2Bb&name=An%20B%C3%ACnh&z=2`. |
| Q21 | `A=1&a=2&_id=3` | ASCII sort `A=1&_id=3&a=2`; case-sensitive. |
| Q22 | Absent raw query (no `?`) | Canonical query is empty string. |
| Q23 | `?` present but query empty | Reject per QK-V1 contract. |
| Q24 | Raw query > 4096 chars or > 64 pairs | Reject per resource limit. |
| Q25 | Visually identical NFC and decomposed Unicode names | Encode into **two distinct strings** under QK-V1; app policy must not silently normalize. |
| Q26 | Gateway turns raw `%6D` into `m` in name | Same QK-V1 canonical key if decoded semantics unchanged; app must also see the same key. |
| Q27 | Gateway turns plus into space | Detect canonical/query semantics mismatch or reject; do not silently allow. |
| Q28 | HTTP/2-to-HTTP/1.1 bridges raw `:path` through proxy | Canonical query at verification point follows QK-V1; consistent route/resource. |
| Q29 | Timestamp in window, valid MAC, nonce already used | Replay blocked even with proper query encoding. |
| Q30 | HMAC key revoked despite valid canonical query | Authentication rejected. |
| Q31 | Valid HMAC/nonce but `tenantId=t-99` outside grant | Authentication passes; authorization denies. |
| Q32 | Two requests with distinct nonces sharing `Idempotency-Key` and business intent | Business idempotency prevents duplicate side effects. |

### 9.1 Cross-Language Test Vectors

At minimum, a golden vector suite should contain:

- **Raw URI**, including `?` and the raw query in the original request target string.
- List of **percent-decoded** keys/values (covering `+`, Unicode, and `%` cases).
- List of **normalized** encoded keys/values and sort order.
- **Canonical query string** and **canonical request bytes** with exact UTF-8/LF.
- Test secret, algorithm, full HMAC bytes, and expected Base64 signature.
- Cases that **must be rejected**: post-decode duplicates, broken UTF-8, truncated escapes, empty `?`.

Generate vectors using **two independent implementations** (e.g., Java and Go), rather than calling the same encode function on both sides and treating a round-trip as proof of correctness. For gateways, test HTTP/1.1, HTTP/2, percent-encoded Unicode queries, duplicate names, and rewritten raw URIs.

## 10. Common Design Mistakes

| Mistake | Why it is dangerous | How to fix |
| --- | --- | --- |
| Using `URLEncoder` on the whole URI | Form encoding uses `+` for space and ignores path/query context. | Percent-encode **components** per contract; never encode an entire URI with form rules. |
| Comparing raw keys before decoding | `tenant` and `%74enant` may look different while the backend sees one key. | Strict single decode, canonical encode, detect duplicates. |
| Sorting by decoded key while signing encoded key | Ordering may not match the published encoded representation sort. | Sort strictly by **encoded key** per QK-V1. |
| Lowercasing key names because HTTP headers are case-insensitive | **Query parameter names are not HTTP header names**; case semantics depend on the API. | Preserve case per contract and endpoint policy. |
| Double decoding `%252F` | Can turn literal `%2F` into a slash, altering resource IDs. | Decode once; reject/strictly configure downstream decoding paths. |
| Decoding bad UTF-8 with replacement characters | Can collapse two distinct byte sequences into the same name. | Use a strict UTF-8 decoder/encoder. |
| Building MAC from framework query maps | May lose duplicates, order, and `x`/`x=` distinction. | Parse from raw query; pass the verified model across layers. |
| Treating signed `X-Tenant-Id` or `tenantId` as authorization | A client with a secret can still sign another tenant. | Authorize against server-side principal/grants and the actual resource. |
| Changing encoding rules between deploys under the same version | MAC mismatches or replicas interpret differently. | Immutable canonical format, new version, golden vectors. |
| Trying multiple canonicalizations/algorithms until HMAC matches | Fallbacks create ambiguity and uncontrolled downgrade paths. | Pin algorithm and canonical version to server-side key metadata. |

## 11. Practice Scenario: One Query with Two Interpretations

A transfer API uses HMAC-SHA256 and has a `tenantId` query parameter. A client is issued a secret for `partner-17`, authorized only for `tenantId=t-42`. Request:

```http
POST /v1/transfers?%74enantId=t-42&tenantId=t-99 HTTP/1.1
X-HMAC-Key-Id: partner-17:v4
X-HMAC-Timestamp: <epoch-seconds>
X-HMAC-Nonce: <unique-nonce>
X-HMAC-Signature: <valid-signature-under-some-parser>
```

Suppose a gateway keeps the **first** value for authorization while the backend takes the **last** value to pick the destination account.

**Analysis:**

1. Both raw keys `%74enantId` and `tenantId` percent-decode to **`tenantId`**. QK-V1 must **reject before business verification** due to a duplicate canonical key.
2. You cannot conclude permission is valid just because the client "signed the whole query." HMAC proves the client knows the secret and signed the corresponding canonical bytes; it **does not prove permission for the chosen tenant**.
3. If the verifier ignores duplicates and takes the first value while the service takes the last, this is a **parser differential** risking BOLA/IDOR. Use the exact same verified parse model and query the resource for the authorized tenant.
4. Signed timestamp and nonce prevent tampering/replay of signed requests, but **cannot fix** two layers selecting different tenants.
5. For money transfers, additionally enforce idempotency keyed by principal + operation + payload; a client can sign **a new request with a fresh nonce** and still require protection against duplicate side effects.

### Self-Check Questions

1. In "Encode key," which key is encoded: the query parameter key, the key ID, or the shared secret?
2. Why are signing the raw query and signing the canonical query two different contracts?
3. How is the logical key `a+b` encoded under QK-V1? How does it differ from `a b`?
4. Why aren't `na%6De` and `name` counted as two distinct keys after canonicalization?
5. Is Java's `URLDecoder` suitable for decoding **raw URI query keys** in QK-V1?
6. If the raw query is `user%20name=a&user+name=b`, do the two keys collide canonically? Why?
7. When `tenantId`/`TenantId` are treated identically by the backend, what additional control is needed?
8. When a key has decomposed (NFD) vs. precomposed (NFC) Unicode, are the two encoded keys automatically identical?
9. Why is `%252F` decoded only once in QK-V1?
10. If a gateway alters query order and QK-V1 sorts keys, does the MAC necessarily change? What condition guarantees safety?
11. When rotating a key without changing canonical query rules, do we need to bump the QK-V1 version?
12. Why can a request with a valid HMAC and valid timestamp/nonce still receive `403 Forbidden`?
13. Which fields should an integration test check to ensure the verifier, router, and authorizer use the same resource?

**Key takeaway:** **Encode key** is the step that converts a **query parameter name** into a **deterministic UTF-8 percent-encoded representation**. Under QK-V1: parse from the raw query, percent-decode once strictly, use `%20` for spaces and `%2B` for pluses, encode non-unreserved bytes as uppercase `%HH`, **reject duplicates after canonicalization**, and **sort by encoded key**. Place the canonical query into a versioned HMAC message, protect timestamp/nonce, handle proxies/gateways consistently, and always **authorize by principal + actual resource**, never by the surface appearance of a signed URL.
