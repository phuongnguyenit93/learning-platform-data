# Canonical Query: Normalizing the Query String for HMAC Signing

> **Chapter:** Canonical request  
> **Topic:** Canonical query  
> **Scope:** Designing HTTP request authentication using HMAC with a shared secret. Sender and receiver must identically reconstruct the canonical request comprising method, URI, headers, or body per the signing contract. This lesson focuses on **canonical query**: representing the query as a byte sequence that can be signed and verified consistently, even when parameter order or percent-encoding varies. Replay protection via timestamp/nonce, key rotation, proxy/gateway handling, and authorization remain independent protective layers.

## 1. What Is a Canonical Query?

The **query** is the part of the URI after the first `?` in the request target. Queries typically carry filtering, pagination, identifier, or endpoint-behavior parameters:

~~~http
GET /v1/orders?status=PAID&page=2&sort=createdAt HTTP/1.1
Host: api.example.test
~~~

In this example:

~~~text
Method:         GET
Path:           /v1/orders
Raw query:      status=PAID&page=2&sort=createdAt
Request target: /v1/orders?status=PAID&page=2&sort=createdAt
~~~

A **canonical query** is the query representation produced after applying **a fixed set of rules understood by both sender and receiver**. Rules may include parameter parsing, strict percent-decoding, re-encoding UTF-8 bytes, deterministic sorting, and defining duplicate parameter handling.

If two query strings differ in representation yet carry the same contract meaning:

~~~text
page=2&status=PAID
status=PAID&page=2
~~~

a contract **with a parameter-sorting step** turns both into:

~~~text
page=2&status=PAID
~~~

Conversely, a contract **signing the raw query** treats those first two strings as distinct byte sequences. **There is no single canonical query standard across all HMAC HTTP APIs**: rules must be documented, tested, and applied uniformly. Always follow a provider's published contract when integrating with external systems rather than substituting your own application's "auto-normalization" algorithm.

### 1.1. Why Must the Query Be Included in the Signature?

Suppose a client sends:

~~~http
GET /v1/payments?merchantId=17&limit=20 HTTP/1.1
X-Client-Id: partner-17
X-Signature: <hmac-tag>
~~~

If the application signs only the method and path while omitting the query, an attacker can change `merchantId=17` to `merchantId=42` or raise `limit` to a large value and the MAC will still verify. **Any query affecting which data is read or which action is executed must be protected** by the signature or an equivalent protocol-defined control.

Signing the query enables **tamper detection** yet does not prove the client is permitted to read merchant 42's transactions. After HMAC succeeds, the server must still enforce **authorization** on the actual resource.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish path, query, raw query, decoded query, canonical query, and framework query parameter maps.
2. Explain the effects of parameter ordering, percent-encoding, `+` characters, empty parameters, duplicate keys, and Unicode on HMAC signatures.
3. Define a byte-precise canonical query contract with test vectors and rejection policies for ambiguous input.
4. Write a Java 17 implementation performing strict percent-decoding → UTF-8 validation → canonical encoding → sorting, then signing with `Mac.getInstance("HmacSHA256")`.
5. Design tests across gateways/proxies and isolate canonical query errors from algorithm, secret, replay, and authorization failures.

## 2. Query Is Not Path, Fragment, or Parameter Map

In the URI model, the query begins after `?` and runs up to `#` (fragment), if present. Fragments are typically client-side only and are **not** sent in a normal HTTP request target.

~~~text
https://api.example.test/v1/orders?status=PAID&page=2#latest
        authority        path       query          fragment
~~~

In HTTP/1.1 origin-form, the request line carries **path + `?` + query**. In HTTP/2/3, the `:path` pseudo-header similarly holds path and query. The query **excludes** host, scheme, and fragment.

| Concept | Example | Key point when signing |
|---|---|---|
| Path | `/v1/orders` | Selects resource/route; signed per dedicated path rules |
| Raw query | `z=9&a=1` | Exact string seen by receiver at the verification boundary |
| Decoded query parameter | `a` → `1` | Value after parsing and decoding per a grammar |
| Canonical query | `a=1&z=9` | Deterministic contract representation |
| Query map | `Map<String,String>` or multi-map | May lose order, duplicate keys, or distinction between `x` and `x=` |
| Fragment | `#latest` | Not normally transmitted to the origin server |
| Full URL | `https://.../v1/orders?x=1` | Contains scheme and authority; never treat as raw query |

**Do not use a framework's query map as signing input without verifying its semantics.** Frameworks often:

- Apply form-urlencoded rules: turning `+` into space.
- Collapse repeated keys into a list, picking the first or last value.
- Perform a single percent-decoding pass or apply a configured charset.
- Blur the distinction between `flag`, `flag=`, and empty-named parameters.
- Normalize or rewrite the request target before business code runs.

If sender, verifier, gateway, and router disagree, the MAC can fail even with the right secret, or worse: **the verifier signs one interpretation while the business handler executes another**.

## 3. Rules Prone to Ambiguity

### 3.1. Parameter Order

~~~text
a=1&b=2
b=2&a=1
~~~

If the contract sorts by name then value, both normalize to the same string. If the contract signs the raw query, they differ. **Sorting parameters when a provider specifies raw-query signing invalidates signatures.**

### 3.2. Percent-Encoding

URI percent-encoding encodes a byte as `%` followed by two hex digits:

~~~text
q=caf%C3%A9    # UTF-8 string for "café", bytes of é encoded
path=%2Fv1     # Parameter value containing an encoded slash
x=%41          # Byte 0x41, corresponding to character A
x=A            # Character A in unreserved form
~~~

A canonical contract may require **decoding percent-escapes exactly once**, validating UTF-8, and re-encoding: *unreserved* characters remain unescaped while other bytes become `%HH` with **uppercase** hex. Under that rule, both `x=%41` and `x=A` canonicalize to `x=A`.

Never **double-decode**: `%252F` (an encoded percent sign followed by "2F") differs from `%2F`. Decoding once and re-encoding once per contract preserves this distinction.

### 3.3. Plus Sign and Space

This is one of the most common sources of HMAC mismatches:

~~~text
q=hello+world
q=hello%20world
q=1%2B2
~~~

In `application/x-www-form-urlencoded`, `+` represents a space. In general URI query syntax, `+` can be a literal plus sign. **Never assume `+` and `%20` are equivalent in every signing contract.**

The learning example in Section 4 **rejects raw `+` signs**; callers must use:

- Space: `%20`.
- Literal plus in value: `%2B`.

Thus `q=hello+world` is rejected rather than silently converted to `q=hello%20world`. If an integrated system relies on form semantics, design a **dedicated** contract and ensure verifier and business parser share those exact semantics.

### 3.4. Valueless Parameters and Duplicate Parameters

~~~text
flag
flag=
flag=&page=2
role=user&role=admin
role=user&%72ole=admin
~~~

These forms require explicit policy:

- `flag` without `=`: treated as `flag=` by some systems, yet **rejected** in this lesson's example to avoid ambiguity.
- `flag=`: parameter exists with an empty value, **permitted**.
- `role=user&role=admin`: duplicate key; frameworks may take first, last, or full list.
- `role=user&%72ole=admin`: two different raw names resolving to the same decoded name `role`; also a duplicate.

For sensitive APIs, a strict policy is **rejecting duplicate parameter names after canonicalization**. If an endpoint needs multi-value parameters like `tag=a&tag=b`, contract and backend parser must agree on whether order matters, how name/value sorting works, and how **every** value is validated. Never silently relax test rules.

### 3.5. Absent Query vs. Empty Query

~~~text
/v1/orders       # No ? marker
/v1/orders?      # ? marker present with no query content
/v1/orders?a=    # Parameter a with empty value
~~~

These are three distinct raw request targets. The example below specifies:

- **No query**: canonical query is the empty string.
- **Trailing `?` with empty query**: rejected.
- **With `a=`**: canonical query is `a=`.

Another protocol might equate the first two cases; decide upfront rather than inferring from a framework's `null`/empty string behavior.

### 3.6. Unicode and Control Characters

Unicode can represent identical-looking text at different code points, e.g., **precomposed characters** versus **base letter + combining mark**. A contract may enforce Unicode NFC or **apply no Unicode normalization**. This lesson chooses **no Unicode normalization**: decode valid UTF-8 and re-encode the exact code points received. Thus visually similar Unicode forms can yield different canonical queries.

Reject invalid percent-encoding (e.g., `%G1`, `%A`), malformed UTF-8 byte sequences, control characters, and oversized strings. Never substitute malformed bytes with replacement characters (`�`): if sender and receiver "repair" data differently, the signing contract breaks consistency.

## 4. Defining a Testable Canonical Query Contract

The following contract is named **`hmac-v1-query`** and is solely for this lesson. It is **not** RFC 9421, nor implicitly compatible with AWS SigV4 or any third-party API standard.

### 4.1. Rules

1. **Input:** raw query at the verification point, never a pre-parsed query map. Absent query is represented as `null`.
2. **Length:** e.g., cap raw query at **8,192 ASCII characters** and parameter count at **100**; real systems may choose different limits.
3. **Splitting pairs:** split on `&`; each pair must have exactly one literal `=`. Data characters `=` or `&` must be percent-encoded.
4. **Names:** cannot be empty; **values:** may be empty. Reject empty pairs from `&&` or a trailing `&`.
5. **Raw component:** allow only `A-Z a-z 0-9 - . _ ~` and `%HH`. Other data characters (plus, space, slash, `&`, `=`) must be percent-encoded.
6. **Decoding:** convert `%HH` to bytes, then decode the entire component with **strict UTF-8**, without replacing bad bytes. No double-decoding, no Unicode normalization.
7. **Canonical encoding:** ASCII unreserved characters are written literally; all remaining UTF-8 bytes are written as `%HH` with **uppercase** hex digits.
8. **Duplicates:** reject parameters sharing a **canonical name**, even if raw names differed (`name` and `%6Eame`).
9. **Sorting:** ascending by canonical encoded name; if an implementation supports multi-values, add canonical value sorting rules and explicit semantics. The example still defines `(name, value)` comparison while rejecting duplicate keys.
10. **Joining:** each pair formatted as `name=value`, joined with `&`, with no trailing `&`. No query ⇒ canonical query is empty string; `?` with empty query ⇒ rejected.

These rules are **stricter** than general URI grammar to keep inputs verifiable. For instance, raw `q=a/b` is rejected even though generic URI queries allow slashes; the client must send `q=a%2Fb`. That is a **signing contract choice**, not a claim that all URIs with slashes in queries are invalid.

### 4.2. Algorithm Pseudocode

~~~text
canonicalQuery(rawQuery):
    if rawQuery is absent:
        return ""
    verify rawQuery is non-empty and within size limit
    split on "&", preserving empty elements to detect errors
    for each segment:
        require exactly one "="
        rawName  = part before "="
        rawValue = part after "="
        name  = canonicalComponent(rawName)
        value = canonicalComponent(rawValue)
        require non-empty name and name not seen before
        add (name, value)
    sort by name, then value
    join pairs as "name=value" with "&"

canonicalComponent(raw):
    copy ASCII unreserved characters verbatim
    parse %HH into an exact byte
    reject other raw chars, malformed escapes, invalid UTF-8, control chars
    decode strict UTF-8 exactly once
    re-encode each UTF-8 byte:
        unreserved ASCII -> literal
        other byte       -> uppercase %HH
~~~

Never rely on `HashMap` iteration order. Never call `URLEncoder.encode` directly for this RFC 3986-style contract because `URLEncoder` applies form-encoding rules (e.g., spaces become `+`). If using a URI library, verify its **exact** encoding/decoding behavior using golden fixtures.

### 4.3. Input and Output Examples

| Raw query | Canonical query / outcome | Reason |
|---|---|---|
| `z=9&a=1` | `a=1&z=9` | Name sorting |
| `a=1&z=9` | `a=1&z=9` | Already ordered |
| `item=caf%C3%A9&z=9` | `item=caf%C3%A9&z=9` | UTF-8 preserved, uppercase hex |
| `x=%41` | `x=A` | Encoded unreserved restored to literal |
| `x=%2f` | `x=%2F` | Hex normalized to uppercase |
| `q=hello%20world` | `q=hello%20world` | Space encoded as %20 |
| `q=1%2B2` | `q=1%2B2` | Data plus sign encoded |
| `q=hello+world` | **Reject** | Raw plus sign disallowed |
| `flag=` | `flag=` | Empty value permitted |
| `flag` | **Reject** | Missing equals sign |
| `a=1&a=2` | **Reject** | Duplicate canonical name |
| `a=1&%61=2` | **Reject** | Duplicate name after decode/canonicalize |
| `x=%C3%28` | **Reject** | Malformed UTF-8 |
| `x=%252F` | `x=%252F` | No double-decoding |
| No query (`null`) | Empty string | Absent-field rule |
| Empty query (`""` after `?`) | **Reject** | Trailing question mark disallowed |

**Important note:** Two requests producing the same canonical query **should only be treated as equivalent** if the business endpoint also treats them as equivalent. If downstream logic depends on parameter order or raw escapes, never use this sort/decode contract for that endpoint.

## 5. Placing Canonical Query into the Canonical Request for Signing

A signing contract must protect multiple request components, not only the query. The `hmac-v1-query` example uses ten ordered lines:

| Line | Component | Rule |
|---|---|---|
| 1 | Version | Literal `hmac-v1-query` |
| 2 | Method | HTTP token, e.g., `GET` |
| 3 | Path | **Raw encoded path** at verification point, per separate path contract |
| 4 | Canonical query | Output of Section 4 algorithm |
| 5 | Content-Type | Single header, trimmed and lowercased per `Locale.ROOT`; absent ⇒ empty string |
| 6 | Client ID | `X-Client-Id`, signed |
| 7 | Key ID | `X-Key-Id`, signed |
| 8 | Timestamp | `X-Timestamp`, canonical epoch seconds |
| 9 | Nonce | `X-Nonce`, unpadded Base64URL of 16–32 CSPRNG bytes |
| 10 | Body digest | SHA-256 of **raw body bytes**, lowercase hex |

Lines are joined by **LF** (`\n`), with no trailing LF, using UTF-8 bytes. The signature is the **full 32-byte HMAC-SHA-256** of the canonical bytes, sent as unpadded Base64URL in `X-Signature`. `X-Signature` itself is absent from the signed string in this example.

### 5.1. Illustrative HTTP Request

~~~http
GET /v1/orders?z=9&note=hello%20world&item=caf%C3%A9 HTTP/1.1
Host: api.example.test
X-Client-Id: merchant-17
X-Key-Id: key-2026-11
X-Timestamp: 1795824000
X-Nonce: b75sZVQmhTBcfnX-bNbGqw
X-Signature: <base64url-hmac-tag>

~~~

The body here is **empty**, and no `Content-Type` is sent. Canonical query is:

~~~text
item=caf%C3%A9&note=hello%20world&z=9
~~~

The canonical request has **one blank line** for `Content-Type`:

~~~text
hmac-v1-query
GET
/v1/orders
item=caf%C3%A9&note=hello%20world&z=9

merchant-17
key-2026-11
1795824000
b75sZVQmhTBcfnX-bNbGqw
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
~~~

The final line is the **SHA-256 of an empty body**; the example has no LF after this line. `<base64url-hmac-tag>` is a placeholder, not a computed tag. In production, the receiver must look up the secret matching client/key ID from a trusted key store and configured audience, **never reading the secret from the HTTP request**.

### 5.2. Why Sign the Path Alongside the Query?

If only canonical query is signed while path is omitted, a request to `/v1/orders?status=PAID` can be redirected to `/v1/refunds?status=PAID`. If only path is signed while query is omitted, an attacker can alter filters, IDs, limits, or target data. This design signs **method + path + canonical query + headers and body digest**. Real applications still need explicit rules for **Host/authority or audience**: if one secret spans multiple services, cross-service replay becomes possible. Isolate secrets per audience or sign a trusted contract-defined audience/authority.

## 6. Java 17: Strict Canonical Query and HMAC Verification

The Java 17 example below runs standalone. It implements the exact **`hmac-v1-query` contract** from Section 4 (a learning convention, not implicitly compatible with all HTTP APIs). It demonstrates strict UTF-8, canonical percent-encoding, sorting, duplicate detection, signing, and HMAC verification.

For conciseness and clarity, the example path allows only `/v1/...` with safe ASCII segments; a real HTTP adapter must validate request framing, duplicate signed headers, raw body size, and sign the exact representation at the verification boundary.

~~~java
import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.ArrayList;
import java.util.Base64;
import java.util.Comparator;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class CanonicalQueryDemo {
    private CanonicalQueryDemo() {}

    private record Pair(String name, String value) {}

    public record Request(
            String method,
            String rawPath,
            String rawQuery,
            String contentType,
            String clientId,
            String keyId,
            String timestamp,
            String nonce,
            byte[] rawBody) {}

    public static String canonicalQuery(String rawQuery) {
        if (rawQuery == null) return ""; // No question mark present.
        if (rawQuery.isEmpty() || rawQuery.length() > 8192) {
            throw new IllegalArgumentException("Invalid query size");
        }
        String[] segments = rawQuery.split("&", -1);
        if (segments.length > 100) {
            throw new IllegalArgumentException("Too many parameters");
        }
        List<Pair> pairs = new ArrayList<>(segments.length);
        Set<String> seenNames = new HashSet<>();
        for (String segment : segments) {
            int eq = segment.indexOf('=');
            if (eq <= 0 || segment.indexOf('=', eq + 1) >= 0) {
                throw new IllegalArgumentException("Invalid name=value pair");
            }
            String name = canonicalComponent(segment.substring(0, eq));
            String value = canonicalComponent(segment.substring(eq + 1));
            if (name.isEmpty() || !seenNames.add(name)) {
                throw new IllegalArgumentException("Duplicate/empty name");
            }
            pairs.add(new Pair(name, value));
        }
        pairs.sort(Comparator.comparing(Pair::name)
                .thenComparing(Pair::value));
        List<String> encoded = new ArrayList<>(pairs.size());
        for (Pair pair : pairs) {
            encoded.add(pair.name() + "=" + pair.value());
        }
        return String.join("&", encoded);
    }

    private static String canonicalComponent(String raw) {
        // Raw component accepts only ASCII unreserved or %HH.
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        for (int i = 0; i < raw.length(); i++) {
            char ch = raw.charAt(i);
            if (unreserved(ch)) {
                bytes.write((byte) ch);
            } else if (ch == '%') {
                if (i + 2 >= raw.length()) {
                    throw new IllegalArgumentException("Broken percent escape");
                }
                int hi = Character.digit(raw.charAt(i + 1), 16);
                int lo = Character.digit(raw.charAt(i + 2), 16);
                if (hi < 0 || lo < 0
                        || raw.charAt(i + 1) > 127
                        || raw.charAt(i + 2) > 127) {
                    throw new IllegalArgumentException("Invalid hex escape");
                }
                bytes.write((hi << 4) | lo);
                i += 2;
            } else {
                throw new IllegalArgumentException(
                        "Raw query character must be percent-encoded");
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
        if (decoded.codePoints().anyMatch(Character::isISOControl)) {
            throw new IllegalArgumentException("Control character in query");
        }

        StringBuilder result = new StringBuilder();
        for (byte b : decoded.getBytes(StandardCharsets.UTF_8)) {
            int v = b & 0xff;
            if (unreserved((char) v)) {
                result.append((char) v);
            } else {
                result.append('%');
                result.append("0123456789ABCDEF".charAt(v >>> 4));
                result.append("0123456789ABCDEF".charAt(v & 0x0f));
            }
        }
        return result.toString();
    }

    private static boolean unreserved(char c) {
        return (c >= 'A' && c <= 'Z')
                || (c >= 'a' && c <= 'z')
                || (c >= '0' && c <= '9')
                || c == '-' || c == '.' || c == '_' || c == '~';
    }

    public static byte[] canonicalRequest(Request r)
            throws GeneralSecurityException {
        if (r == null || r.rawBody() == null
                || !safe(r.method(), 16)
                || !r.method().matches("[A-Z]+")
                || !safe(r.rawPath(), 2048)
                || !r.rawPath().matches("/v1/[A-Za-z0-9_-]+"
                        + "(?:/[A-Za-z0-9_-]+)*")
                || !safe(r.clientId(), 64)
                || !r.clientId().matches("[A-Za-z0-9_-]+")
                || !safe(r.keyId(), 64)
                || !r.keyId().matches("[A-Za-z0-9_-]+")
                || !safe(r.timestamp(), 20)
                || !r.timestamp().matches("[1-9][0-9]{0,18}")
                || !safe(r.nonce(), 43)) {
            throw new IllegalArgumentException("Invalid signed fields");
        }
        String ct = r.contentType() == null ? ""
                : line(r.contentType(), 128).trim()
                        .toLowerCase(Locale.ROOT);
        String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                        .digest(r.rawBody()));
        String text = String.join("\n",
                "hmac-v1-query", r.method(), r.rawPath(),
                canonicalQuery(r.rawQuery()), ct,
                r.clientId(), r.keyId(), r.timestamp(),
                r.nonce(), bodyHash);
        return text.getBytes(StandardCharsets.UTF_8);
    }

    private static String line(String s, int max) {
        if (!safe(s, max)) {
            throw new IllegalArgumentException("Unsafe canonical field");
        }
        return s;
    }

    private static boolean safe(String s, int max) {
        return s != null && !s.isEmpty() && s.length() <= max
                && s.chars().noneMatch(c -> c < 0x20 || c == 0x7f);
    }

    public static byte[] hmac(byte[] secret, byte[] data)
            throws GeneralSecurityException {
        if (secret == null || secret.length != 32) {
            throw new IllegalArgumentException("Secret must be 32 bytes");
        }
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(data);
    }

    public static String sign(Request r, byte[] secret)
            throws GeneralSecurityException {
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(hmac(secret, canonicalRequest(r)));
    }

    public static boolean verifyMac(Request r, byte[] secret, String sig)
            throws GeneralSecurityException {
        if (sig == null || sig.length() != 43) return false;
        final byte[] received;
        try {
            received = Base64.getUrlDecoder().decode(sig);
        } catch (IllegalArgumentException ex) {
            return false;
        }
        if (received.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(received).equals(sig)) {
            return false;
        }
        byte[] expected = hmac(secret, canonicalRequest(r));
        return MessageDigest.isEqual(expected, received);
    }

    private static void expectInvalid(Runnable action) {
        try {
            action.run();
            throw new AssertionError("Expected validation failure");
        } catch (IllegalArgumentException expected) {
            // Pass: query rejected per contract.
        }
    }

    private static void require(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        String q1 = "z=9&note=hello%20world&item=caf%C3%A9";
        String q2 = "item=caf%C3%A9&z=9&note=hello%20world";
        String sorted = "item=caf%C3%A9&note=hello%20world&z=9";
        require(canonicalQuery(q1).equals(sorted), "Sort + UTF-8");
        require(canonicalQuery(q2).equals(sorted), "Order equivalence");
        require(canonicalQuery("x=%41").equals("x=A"), "Unreserved");
        require(canonicalQuery("x=%2f").equals("x=%2F"), "Uppercase hex");
        require(canonicalQuery("q=1%2B2").equals("q=1%2B2"), "Plus");
        require(canonicalQuery("x=").equals("x="), "Empty value");
        require(canonicalQuery(null).isEmpty(), "Absent query");

        expectInvalid(() -> canonicalQuery("x"));
        expectInvalid(() -> canonicalQuery(""));
        expectInvalid(() -> canonicalQuery("a=1&a=2"));
        expectInvalid(() -> canonicalQuery("a=1&%61=2"));
        expectInvalid(() -> canonicalQuery("q=hello+world"));
        expectInvalid(() -> canonicalQuery("q=%C3%28"));
        expectInvalid(() -> canonicalQuery("x=%G1"));

        byte[] secret = new byte[32];
        new SecureRandom().nextBytes(secret); // Test key.
        Request original = new Request(
                "GET", "/v1/orders", q1, null,
                "merchant-17", "key-2026-11", "1795824000",
                "b75sZVQmhTBcfnX-bNbGqw", new byte[0]);
        Request reordered = new Request(
                original.method(), original.rawPath(), q2,
                original.contentType(), original.clientId(),
                original.keyId(), original.timestamp(),
                original.nonce(), original.rawBody());
        String signature = sign(original, secret);
        require(verifyMac(reordered, secret, signature),
                "Sorted query must produce same MAC");

        Request changed = new Request(
                original.method(), original.rawPath(),
                "z=9&note=hello%21world&item=caf%C3%A9",
                original.contentType(), original.clientId(),
                original.keyId(), original.timestamp(),
                original.nonce(), original.rawBody());
        require(!verifyMac(changed, secret, signature),
                "Query modification must fail");
        System.out.println("PASS canonical query / HMAC checks");
    }
}
~~~

Save the program as `CanonicalQueryDemo.java`, then compile and run on JDK 17 or higher:

~~~bash
javac CanonicalQueryDemo.java
java CanonicalQueryDemo
~~~

Expected output:

~~~text
PASS canonical query / HMAC checks
~~~

### 6.1. Scope of the Program

The example primarily **proves canonical query and MAC compatibility when reordering parameters**, while rejecting ambiguous input. It is **not** a complete HMAC HTTP filter:

- `Request` is not deeply immutable because `byte[]` can be mutated via reference; an adapter must snapshot buffers at the proper boundary.
- `canonicalRequest` does not validate Base64URL syntax on the nonce nor verify the timestamp against the server clock. Production code must enforce both per contract.
- No HTTP-level `rawBody` size limit is enforced; the adapter must reject oversized requests before buffering or hashing.
- Does not itself guarantee path/query match downstream router semantics; extraction points for `rawPath` and `rawQuery` must be verified through the gateway and container.
- Canonicalized query names/values are not yet wired into the business parser; **the business handler must use a parser with matching semantics and never re-interpret data as form-urlencoded against the contract**.
- `verifyMac` checks only the tag; the receiver must also look up keys, check `ACTIVE/VERIFY_ONLY/REVOKED` state, audience, timestamp, nonce, and authorization.
- Generating the secret with `SecureRandom` in `main` is for testing only; in production, keys are provisioned and stored via a secret manager/KMS.

To verify the cryptographic primitive **independently** of both the sample sender and receiver, also run RFC 4231 test vectors for HMAC-SHA-256. A self-sign/self-verify test only proves both calls agree with each other, not that byte contracts match external systems.

## 7. Testing Canonical Query by Category

### 7.1. Golden Fixtures

| Input | Expected canonical | Meaning |
|---|---|---|
| `b=2&a=1` | `a=1&b=2` | Sorting |
| `a=1&b=2` | `a=1&b=2` | Idempotence |
| `name=%41lice` | `name=Alice` | Decoding unreserved |
| `path=%2fadmin` | `path=%2Fadmin` | Hex uppercase |
| `q=hello%20world` | `q=hello%20world` | Space |
| `q=%E1%BA%A1` | `q=%E1%BA%A1` | Valid UTF-8 |
| `q=%25` | `q=%25` | Encoded percent sign |
| `id=` | `id=` | Empty value |
| Query absent | Empty string | No query |

**Create golden fixtures independently** rather than generating expected values with the helper under test. If client and server share a sorting or encoding bug, sign–verify tests can still pass.

### 7.2. Negative Tests: Strings That Must Be Rejected

| Input | Reason |
|---|---|
| `a` | Missing equals sign |
| `=1` | Empty name |
| `a=1=2` | Second literal equals sign |
| `a=1&&b=2` | Empty segment |
| `a=1&` | Trailing ampersand |
| `a=1&a=2` | Duplicate name |
| `a=1&%61=2` | Duplicate after decoding |
| `q=hello+world` | Raw plus outside grammar |
| `q=hello world` | Raw space |
| `q=%ZZ` | Invalid escape |
| `q=%A` | Incomplete hex escape |
| `q=%C3%28` | Malformed UTF-8 |
| `q=%00` | NUL control character |
| Empty query after `?` | Out of contract |
| Query exceeding length/parameter count limits | Prevents excessive resource consumption |

### 7.3. Negative Tests: Post-Signing Tampering

Starting from a request with a valid MAC, alter **one** significant parameter while keeping the signature unchanged:

~~~text
Original: amount=150000&currency=VND
Changed:  amount=900000&currency=VND
Expected: invalid_signature
~~~

Other cases: add `admin=true`, drop `tenantId`, change `%2F` encoding to another data string, change method/path, or alter body or `X-Client-Id`/`X-Key-Id` metadata. If **only query order** changes under a parameter-sorting contract, the MAC **should remain valid**; that is intentional behavior, not a bug. If the application **depends on parameter order**, switch to an order-preserving contract or define a different grammar.

### 7.4. Property-Based and Fuzz Testing

Beyond fixed fixtures, verify these properties on valid inputs:

1. **Determinism:** same query → same canonical bytes.
2. **Idempotence on valid queries:** passing a canonical query back through the canonicalizer yields the identical string, i.e., `C(C(q)) = C(q)`.
3. **Order independence in this contract:** permuting unique-name pairs does not alter the output.
4. **Percent-encoding normalization:** equivalent escapes for unreserved characters produce the same output.
5. **Reject malformed input:** bad percent escapes, bad UTF-8, and post-decode duplicates must reject.
6. **MAC binding:** changing the canonical query changes the MAC with overwhelming probability, unless two different raw byte inputs yield the **same canonical query** under the contract.

A fuzzer can generate adversarial byte sequences/strings or oversized data; run only in test environments bounded by CPU, RAM, request size, and time. Never use production secrets.

## 8. Gateway/Proxy: When Can Canonical Query Change?

In distributed systems, requests traverse multiple layers:

~~~mermaid
sequenceDiagram
    participant S as Sender
    participant G as Gateway / Proxy
    participant V as HMAC verifier
    participant R as Router / Business
    S->>S: Canonicalize query and sign request
    S->>G: HTTPS path?rawQuery + signature
    G->>G: May rewrite URI, query, headers
    G->>V: Request at verifier boundary
    V->>V: Canonicalize with same contract
    V->>V: Check MAC, timestamp, nonce
    V->>R: Authenticated principal + request
    R->>R: Parse parameters and check permissions
~~~

| Proxy/framework mutation | Impact on signature or business logic | Mitigation |
|---|---|---|
| Reordering query pairs | Sorting contract may preserve MAC; raw-query contract will not | Fix the exact algorithm; test through real proxy |
| Changing `%2f` to `%2F` | Preserves canonical query in this contract | Confirm downstream reads the same value |
| Changing `%2F` to literal `/` | This example rejects literal slashes in components | Never skip validation; verify before mutation |
| Changing `+` to space | Form vs. URI query semantic mismatch | Reject raw plus or use explicit form contract |
| Collapsing duplicate params, taking last value | Can skip attacker-injected parameters | Reject duplicate names before business parser |
| Stripping/adding tracking params or rewriting `page` | Signed content changes | Verify before rewrite or sign specified representation |
| Changing encoded path | Canonical query matches yet canonical request still differs | Sign path and query at exact verification point |
| HTTP/2 → HTTP/1.1 | `:path` value converted into request-target | Verify path/query preservation at edge |

**Never trust `X-Original-URI` or `X-Forwarded-*` supplied by internet clients.** When forwarding the pre-rewrite request target, a trusted proxy must **strip client-supplied headers, attach controlled metadata itself**, and transmit over an authenticated internal connection. Consider verifying HMAC at the edge **before normalization** to minimize mismatch risk.

### 8.1. Both Layers Must Understand the Same Query

A dangerous bug:

~~~text
Verifier parses: role=user&role=admin -> picks role=user
Business parses: role=user&role=admin -> picks role=admin
~~~

If the verifier signs/extracts one value while the handler uses another, an attacker can exploit **HTTP parameter pollution** or bypass authorization even though HMAC succeeded over the string seen by the verifier. This lesson's rules **reject duplicate names after canonicalization** to eliminate the simple case. For endpoints with multi-value parameters, ensure **all values are signed and interpreted consistently**.

Never test only that the MAC passes behind a proxy: test the **final values received by the business handler**. If a query selects a tenant or resource ID, authorization must act on the ID parsed at the real handler, not another copy of the query.

## 9. Timestamp, Nonce, and Key Rotation: Canonical Query Does Not Replace Them

A properly signed query can still be **replayed**:

~~~text
Attacker captures valid request + tag
Attacker replays identical path, canonical query, timestamp, and nonce
HMAC still matches if receiver only computes MAC
~~~

The receiver should enforce a pipeline:

~~~mermaid
flowchart TD
    A["Receive request"] --> B["Validate URI/query/header/body framing"]
    B --> C["Lookup key by clientId/keyId/audience"]
    C --> D{"Key allowed to VERIFY?"}
    D -- No --> X["Reject auth"]
    D -- Yes --> E["Check timestamp within window"]
    E --> F{"Timestamp valid?"}
    F -- No --> X
    F -- Yes --> G["Canonical path + query + headers + body"]
    G --> H["HMAC-SHA-256 and compare tag"]
    H --> I{"MAC valid?"}
    I -- No --> X
    I -- Yes --> J["Atomic reserve nonce with TTL"]
    J --> K{"Nonce unused?"}
    K -- No --> X
    K -- Yes --> L["Authenticated principal"]
    L --> M["Authorization by action/resource/tenant"]
~~~

Example policy:

~~~text
nowSeconds - 300 <= signedTimestamp <= nowSeconds + 300
nonceScope = (clientId, keyId, nonce)
reserve atomically using SET nonceKey 1 NX EX 600
~~~

The nonce store must be shared across verifier nodes; if freshness cannot be checked, the system should **fail closed** per policy. Record the nonce only after signature verification succeeds so an attacker cannot exhaust or pre-claim nonces using bogus MACs. TTL must cover the full duration during which the timestamp remains valid. Anyone holding the secret can still sign fresh requests with new timestamps/nonces, so keep secrets strong and securely managed.

**Key rotation** is also a separate step: each `X-Key-Id` selects the client/audience's exact secret; `ACTIVE` verifies; `VERIFY_ONLY` verifies only during transition windows; `REVOKED` is rejected even if the MAC is valid. Never fall back to a default key or scan all tenants' keys when lookup fails.

## 10. Authentication Differs from Authorization for Queries

Example:

~~~http
GET /v1/payments?merchantId=42&status=PAID HTTP/1.1
X-Client-Id: merchant-17
X-Key-Id: key-2026-11
X-Timestamp: 1795824000
X-Nonce: b75sZVQmhTBcfnX-bNbGqw
X-Signature: <valid-hmac-for-this-exact-request>
~~~

Suppose merchant 17 **actually knows its own secret** and properly signed `merchantId=42`:

~~~text
Authentication:
    principal = merchant-17
    canonicalQuery = merchantId=42&status=PAID
    MAC = valid

Authorization:
    requestedMerchant = 42
    principalMerchant = 17
    policy = merchant may only read its own data
    decision = DENY
~~~

A valid HMAC means **query integrity is intact**, not that the query content is **authorized**. The server must check permissions against the actual resource, tenant, action, and parsed data. If business code assumes a valid HMAC grants permission to read any `merchantId`, that is an authorization vulnerability.

For state-creating requests, use a business-managed **idempotency key** to prevent valid retries (with new nonces) from creating duplicate transactions. Behavioral idempotency fields must be included in the signed data per contract.

## 11. Design and Testing Checklist

| Category | Check |
|---|---|
| **Contract** | Is query signed raw or canonical? Are sort, decode, NFC, duplicate, empty, and multi-value rules defined? |
| **Bytes** | Are UTF-8, percent-encoding, uppercase hex, and `+`/`%20` specified unambiguously? |
| **URI** | Are path, query, and Host/audience properly bound rather than signing only the body? |
| **Input validation** | Are malformed percent escapes, bad UTF-8, duplicate keys, oversized queries, and duplicate signed headers rejected? |
| **Cryptography** | Standard HMAC-SHA-256, high-entropy random secret, full 32-byte MAC, constant-time tag comparison? |
| **Key lookup** | Do client ID/key ID/audience match the exact record and rotation state? |
| **Replay** | Is timestamp signed, nonce fresh, and nonce store atomic and fail-closed across nodes? |
| **Gateway** | Does the proxy rewrite target/query, apply a form parser, or change encoding? |
| **Business** | Does the downstream parser interpret the query identically to the contract? |
| **Authorization** | Is the principal permitted for the resource/tenant selected by the query? |
| **Golden fixture** | Are expected canonical queries written independently of the sign/verify code? |

### 11.1. Common Implementation Mistakes

1. **Hashing the query only with SHA-256:** unkeyed hashes do not authenticate the sender.
2. **Omitting the query from signing:** limits, filters, or resource IDs can be altered while the body HMAC still matches.
3. **Sorting when the contract requires raw query:** signatures fail against partners.
4. **Using `URLEncoder`/`URLDecoder` without accounting for form semantics:** `+` turns into a space.
5. **Double-decoding percent-encoding:** `%252F` can be misinterpreted as a slash.
6. **Accepting duplicate keys with differing parsers:** verifier and handler check different values.
7. **Sorting raw encodings instead of canonical encoded names:** `%41` and `A` can sort or compare unexpectedly.
8. **Auto-normalizing Unicode when not in the contract:** both sides compute different bytes.
9. **Extracting request target after gateway rewrites without a plan:** signatures fail or bind the wrong request.
10. **Assuming a valid MAC implies access permission:** skips tenant/resource authorization.

## 12. Practice Exercises

**Exercise 1 — Sort and encode:** Given raw query `b=hello%20world&z=9&a=%41`, find the canonical query under `hmac-v1-query` and explain why `%41` becomes `A`.

**Exercise 2 — Plus signs:** Analyze `q=1+2`, `q=1%2B2`, and `q=1%202`. Which string is rejected by this lesson's contract, and do the remaining two share the same value?

**Exercise 3 — Duplicates:** The server receives `role=user&%72ole=admin`. Show the post-percent-decode names, why it must be rejected, and the risk if the gateway takes the first value while the service takes the last.

**Exercise 4 — Trailing question mark:** For `/v1/orders`, `/v1/orders?`, and `/v1/orders?x=`, state the canonical query or rejection reason.

**Exercise 5 — Cross-language:** A Java client signs `name=caf%C3%A9`, while a backend in another language parses as form-urlencoded and normalizes Unicode. Identify which bytes must be compared with a golden fixture and pick rules so both sides remain compatible.

**Exercise 6 — Gateway rewrite:** A client signs `POST /external/payments?b=2&a=1`; the gateway strips the prefix and reorders the query. Under a query-sorting contract, which mutation can preserve the canonical query and which alters the canonical request? Where would you place the verifier?

**Exercise 7 — Replay:** A request has a completely valid canonical query and HMAC yet an old timestamp. What must the receiver do? Why can't canonical query replace a nonce store?

**Exercise 8 — Authorization:** Merchant A signs `GET /payments?merchantId=B` with A's secret. The MAC is valid. Which check decides to return `403`?

## 13. Conclusion

A **canonical query** is a rule set turning query parameters into **a deterministic byte sequence** before feeding them into an HMAC signature. Rules must specify ordering, percent-encoding, UTF-8, plus signs, equals signs, empty parameters, duplicates, and input limits, while **matching router and business-handler semantics**. A sort-and-encode contract can let differently ordered equivalent raw queries share one MAC, whereas modifications affecting target resources must invalidate the signature. In HMAC request authentication, canonical query must operate alongside method/path/headers/body signing, secret/key-rotation management, timestamp/nonce replay defense, proxy/gateway testing, and **independent authorization**.

**References:**

- [RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): query syntax, percent-encoding, and unreserved characters.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): target URI, methods, and HTTP request semantics.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request-target and intermediaries.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): `:path` pseudo-header.
- [RFC 2104 — HMAC](https://www.rfc-editor.org/rfc/rfc2104): keyed-hash message authentication.
- [RFC 4231 — HMAC-SHA-256 test vectors](https://www.rfc-editor.org/rfc/rfc4231): reference values for independent MAC verification.
- [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): reference standard for signing HTTP components. The `hmac-v1-query` contract is a **custom example** and does not claim compliance with RFC 9421 or any vendor signature specification.
