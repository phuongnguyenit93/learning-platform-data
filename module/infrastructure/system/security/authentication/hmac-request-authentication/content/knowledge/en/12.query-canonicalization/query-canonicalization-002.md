# Sorting Parameters in Query Canonicalization

> **Chapter:** Query canonicalization  
> **Lesson:** Sorting parameters (*query parameter sorting*) so that client and server produce the same canonical request before computing or verifying an HMAC.  
> **Context:** HTTP request authentication using a shared secret, signing the method, URI, headers, and body under a specific contract; combined with timestamp/nonce replay protection, key rotation, proxies/gateways, and authorization.

## 1. The Problem: Same Query, Different Order

Suppose a client sends:

```http
POST /v1/orders?source=partner&region=vn HTTP/1.1
Host: orders.example.test
Content-Type: application/json
X-Client-Id: partner-01
X-Key-Id: key-2026-11
X-Timestamp: 1795800000
X-Nonce: Bph1bgR7mMYnUnkY_UY6NA
X-Signature: <base64url-hmac-sha256>

{"orderId":"ORD-1024","quantity":2}
```

If another client sends the same two parameters in reverse order as `?region=vn&source=partner`, many backends still process them equivalently. However, HMAC signs **bytes**, so two differently ordered query strings produce different messages and MACs if the contract signs the raw query.

A conditional solution is **query canonicalization**: applying a shared algorithm to turn the parameter list into a deterministic representation before computing the HMAC.

```text
Query A: source=partner&region=vn
Query B: region=vn&source=partner

Canonical query of both:
region=vn&source=partner
```

When the sorted canonical query is placed in the same position inside the canonical request, both requests produce the same bytes **if and only if** all other signed fields (method, path, headers, body hash, timestamp, nonce, audience, key) are also identical.

**Prerequisite:** Reordering may only be treated as equivalent when *the endpoint semantics and the entire proxy/backend chain* also treat them as equivalent. If the backend applies "first parameter wins", "last parameter wins", or treats repeated-parameter order as meaningful, sorting can mask business-logic differences. In those cases, **preserve the original order in the signature or reject such queries** instead of sorting mechanically.

## 2. How Do Query Parameters Differ from a Raw Query?

The query portion of a URI is the character string after the first `?` and before the fragment (fragments are not sent in a standard HTTP request-target). Given:

```text
/v1/orders?region=vn&source=partner
```

we have:

- Raw path: `/v1/orders`.
- Raw query: `region=vn&source=partner`.
- Two parameter pairs under **the illustrative contract**: (`region`, `vn`) and (`source`, `partner`).

HTTP/URI specifications **do not require** every query to be a set of `name=value` pairs separated by `&`. That is simply a convention of many APIs. For example, a search application's query might be an arbitrary string, or a backend might interpret `;`, multiple `=` signs, repeated parameters, or various array encodings.

Therefore, before signing with HMAC, you must define a **concrete query contract**, rather than calling a default URL parser and hoping different languages yield the same result.

### 2.1 Two Valid Canonicalization Strategies That Cannot Be Mixed

| Strategy | Canonical query | Suitable for | Risk if misused |
| --- | --- | --- | --- |
| **Sign raw query** | Preserves exact query bytes/order at the trust point | APIs where order or percent-encoding form is meaningful; exact request preservation needed | Client and server must see the exact same raw target; proxy rewrites easily break the MAC |
| **Parse, normalize, sort** | Interprets pairs per contract, re-encodes, then sorts | APIs treating the query as an order-independent set or multiset | Differing parsers, duplicate keys, `+`/`%20`, Unicode, and form encoding cause *canonicalization ambiguity* |

This lesson focuses on **the second strategy**. It is *an illustrative profile* and must be agreed upon upfront; do not silently upgrade an endpoint signing raw queries to sorted form under the old version name.

## 3. Defining Parameter Sorting Rules

So learners can implement and test it, we choose the `query-sort-v1` profile with an **intentionally strict** rule set.

### 3.1 The `query-sort-v1` Contract

1. **Input:** Raw query taken from the request-target at the agreed verification point. Do not take it from an already-parsed `Map<String, String>`, because a Map typically discards duplicate keys, raw encoding, and order.
2. **Splitting:** Split the query by the ASCII byte `&`, keeping all elements including empty ones so they can be rejected. Each element must contain **exactly one unencoded `=`**; the name must be non-empty, while the value may be empty.
3. **Limits:** For example, at most 32 pairs and 4 KiB raw query; production applications choose appropriate bounds. An empty query with a `?` is rejected; a request with no query is signed as an empty query string.
4. **Syntax:** Names and values may only use literal ASCII *unreserved* characters `A-Z a-z 0-9 - . _ ~` or percent-escape sequences `%HH`. Other characters—including spaces, `+`, `;`, `/`, `&`, and `=` inside names/values—must be percent-encoded. `&` and `=` serve as structural delimiters.
5. **Decoding:** Percent-decode **exactly once** into bytes, then decode UTF-8 in a mode that rejects invalid byte sequences. Do not automatically apply `application/x-www-form-urlencoded` rules that turn `+` into a space.
6. **Encoding normalization:** From the resulting valid Unicode string, encode back to UTF-8; keep unreserved characters as-is, and encode other bytes as `%HH` with **uppercase hex**. Do not automatically apply Unicode NFC/NFD; if business logic requires normalization, version the rule and test it independently.
7. **Sorting:** Compare **canonical-encoded names** in lexicographical ASCII byte order; if names are equal, compare **canonical-encoded values**. Thus, the order of two repeated values is changed according to a deterministic rule.
8. **Reassembly:** Each pair is `name=value`, joined with `&`; no leading/trailing `&` and no `?` in the canonical query string.
9. **Duplicate parameters:** By default, use this profile only with endpoints confirmed to treat multiple values of the same name as **order-independent**. For endpoints allowing only one value per key, or backends with "first wins/last wins" rules, **reject duplicate keys before verification/passing to business logic**. Duplicate policy must be consistent across gateway, verifier, and handler.
10. **Versioning:** Include the `query-sort-v1` label or an equivalent canonical request version label inside the HMAC-protected bytes to isolate it from other contracts.

**This is not a universal HTTP standard.** A system may choose a different sorting algorithm, but it must describe it precisely and never let HTTP layers interpret the query differently.

### 3.2 Illustrating Key-and-Value Sorting

```text
Raw query:
z=9&b=2&a=3&a=1&b=1

After parse/encode and sort:
a=1&a=3&b=1&b=2&z=9
```

In a profile that permits repeated parameters, the input list is a **multiset of `(name, value)` pairs**. Identical repeated elements are preserved: `a=1&a=1` does not silently collapse into `a=1`. If the business logic allows only a single value for `a`, the request must be rejected instead of picking a value arbitrarily.

### 3.3 Why Sort by the **Percent-Encoded** String?

There are multiple sorting options: by decoded Unicode code points, by UTF-8 bytes, by percent-encoded string, or by the original raw query. These options are **not always equivalent**.

For example, percent-escaped bytes start with `%`, so the ordering of `%2F` relative to a name starting with `a` may differ from the ordering of the decoded Unicode string. To prevent two implementations from choosing different comparators, the `query-sort-v1` profile specifies **sorting by the canonical-encoded ASCII string**, comparing character by character (since all characters are ASCII).

Both the signer and the verifier must use **the exact same comparator**. Do not use locale-specific collation, `Collator`, case-insensitive sorting, or a comparator that checks only keys while ignoring values when keys repeat.

## 4. Edge Cases Requiring an Explicit Contract

| Raw query | Canonical query / decision in `query-sort-v1` | Explanation |
| --- | --- | --- |
| `b=2&a=1` | `a=1&b=2` | Ascending name sort |
| `a=1&b=2` | `a=1&b=2` | Already sorted |
| `tag=blue&tag=amber` | `tag=amber&tag=blue` if endpoint supports multisets | Sort by value when keys match |
| `tag=blue&tag=amber` | **Reject** if endpoint allows only one value/key | Do not let parser pick first/last |
| `a=&b=2` | `a=&b=2` | Empty value is allowed |
| `a` | **Reject** | Missing `=`; avoids confusion with `a=` |
| `=x` | **Reject** | Empty names disallowed |
| `a=1&&b=2` | **Reject** | Empty element; do not silently drop |
| `a=1&` | **Reject** | Trailing delimiter |
| `q=a+b` | **Reject** | Raw `+` violates profile; use `%2B` for plus sign |
| `q=a%2Bb` | `q=a%2Bb` | Literal `+` encoded as `%2B` |
| `q=a%20b` | `q=a%20b` | Space encoded as `%20` |
| `q=a%2fb` | `q=a%2Fb` | Hex escape normalized to uppercase |
| `%61=1` | `a=1` | Escaped unreserved character decoded and re-encoded |
| `x=%252F` | `x=%252F` | Decoded exactly once: data contains literal `%`, does not become a slash |
| `q=%C0%AF` | **Reject** | Invalid UTF-8 byte sequence |
| `q=abc%` or `q=%2` | **Reject** | Truncated percent-encoding |
| `a=1;b=2` | **Reject** | `;` is not a separator in this profile |
| `a=1=2` | **Reject** | Second `=` must be encoded as `%3D` |
| `a=1&a=2` | Allow or reject per published **duplicate policy** | Do not silently collapse into a Map |
| No query component | Empty canonical query string | Distinguished from an empty query with `?`, which is rejected by the profile |

### 4.1 The Plus Sign Is a Classic Trap

In URL queries under some form-encoding applications, `+` can represent a space. Under standard URI syntax, however, `+` does not automatically carry that meaning. If the client uses `java.net.URLEncoder` (form encoding) while the server uses an RFC 3986 percent-encoding parser, one side may read `a+b` as `a b` and the other as `a+b`.

This profile **forbids raw `+`**. To sign a plus sign, use `%2B`; to sign a space, use `%20`. If a system must use form encoding, define a separate profile, explicitly specify at which step `+` is decoded, and test through the gateway.

### 4.2 Duplicate Keys and Parameter Pollution

Example:

```text
role=user&role=admin
```

Suppose the verifier canonicalizes all pairs, but the backend reads only `role=admin` (last wins), while an authorization layer reads `role=user` (first wins). The two layers can reach different decisions even though the MAC is valid for the entire query. That is a **parser differential / HTTP parameter pollution** flaw.

Signing all pairs is necessary but **insufficient**: the verifier must share the exact semantics the handler actually uses. For critical APIs with single-valued parameters (`amount`, `account`, `tenant`, `redirectUri`), the easiest-to-verify choice is **rejecting repeated parameter names**, even when their percent-encodings differ, such as `a=1&%61=2`.

If an endpoint supports ordered multi-valued parameters, such as `sort=price&sort=createdAt` where the order of the two sort keys determines priority, do not re-sort values as a multiset. You can build a canonical query that preserves pair order or use a different contract to preserve business meaning; do not erase the distinction between requests.

### 4.3 Unicode and Percent Escapes

Two strings that look identical may have different UTF-8 bytes:

```text
q=%C3%A9      (U+00E9: é)
q=e%CC%81     (U+0065 followed by U+0301)
```

Under the current profile, they are **not** Unicode-normalized into the same string. If the backend normalizes before comparing or uses the query as a resource key under different rules, adjust the contract and test those cases. Percent-decoding must occur **once**, and invalid UTF-8 must be rejected rather than replaced with `U+FFFD`.

## 5. Placing the Sorted Query into the HMAC Canonical Request

Suppose the orders API selects the `request-hmac-query-sort-v1` profile. Fields are signed in a fixed order using UTF-8 and LF byte `0x0A` between lines, with **no trailing LF**:

```text
request-hmac-query-sort-v1
orders-api-prod
POST
/v1/orders
region=vn&source=partner
application/json
partner-01
key-2026-11
<unix-timestamp>
<base64url-random-nonce>
<sha256-hex-of-raw-body-bytes>
```

In this example:

- `POST` is the method actually received at the verifier; do not use a client-supplied `X-HTTP-Method-Override`.
- `/v1/orders` is the path extracted per the contract; **do not** append the original raw query to the path since the canonical query has its own line.
- `region=vn&source=partner` is the sorted query result after decoding/encoding under `query-sort-v1`.
- `application/json` is the signed Content-Type. Other headers affecting business processing must be signed or bound by a trusted source.
- `partner-01`, `key-2026-11`, and the audience bind the key to the client/environment; identification headers are trusted only after the MAC is verified with an authorized key.
- Timestamp and nonce must be included in the signed bytes so the system can resist replay attacks.
- Body digest is the SHA-256 of **raw body bytes**; do not parse JSON and re-serialize it before hashing.

```text
bodyHash       = lowercase_hex(SHA256(rawBodyBytes))
sortedQuery    = canonicalizeQuery(rawQuery)
canonicalBytes = UTF8(joinFieldsWithLF(..., sortedQuery, ..., bodyHash))
tag            = HMAC_SHA256(sharedSecret, canonicalBytes)
signature      = BASE64URL_NO_PADDING(tag)
```

The server must **reconstruct** the bytes itself from the actually received request's method, path, raw query, signed headers, and raw body. If it merely verifies the HMAC of a client-supplied `X-Canonical-Query` string while the backend reads a different query, an attacker can exploit that mismatch.

### 5.1 Should the Whole Query Be Sorted, or Only Specific Parameters?

By default, sign **all parameters that can affect processing decisions**, including routing, tenant, filter, paging, idempotency, result limits, and flags. If an endpoint excludes certain parameters from the signature (e.g., tracking parameters with no business impact), you must prove they do not affect authorization, routing, body interpretation, caching, or side effects.

Do not exclude `debug=true`, `role=admin`, or `mode=commit` from the signed string as "just auxiliary query parameters." If the backend actually uses them, requests can be altered while keeping a valid MAC.

### 5.2 Versioning and Keys

Query sorting is part of **the protocol specification**. Changing from raw-query signing to sorted-query signing requires a new version and independent test vectors; a single request must not "try both ways" unless server policy explicitly permits it for a specific client/key/endpoint.

Key rotation typically changes only the secret and `keyId`; it does not require changing the sorting algorithm. However, a previously weaker signing profile must not be kept indefinitely when stronger security is required; block *downgrades* via server-side key policy rather than relying on an arbitrary client-supplied version header.

## 6. Java 17 Hands-On: Sorting Queries per Contract and Signing with HMAC

This example uses Java 17/JCA with no external libraries. The code demonstrates:

1. Parsing the raw query and **strictly validating** syntax; avoiding `URLDecoder` because it can accidentally convert `+` into a space.
2. Percent-decoding into bytes, decoding UTF-8 in error-reporting mode, and canonical percent-encoding.
3. Sorting by canonical name and canonical value; optionally **rejecting duplicate names** per endpoint.
4. Placing the sorted query into the canonical request and computing HMAC-SHA256; comparing tags using `MessageDigest.isEqual`.

This is **logic demonstration code**, not a production HTTP filter; a real adapter must extract raw query/path/body from the agreed trust boundary and handle duplicate HTTP headers, key lookup, timestamp/nonce, and business authorization.

```java
import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Base64;
import java.util.Comparator;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.List;
import java.util.Set;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class QuerySortHmacDemo {
    private static final String MAC_ALGO = "HmacSHA256";
    private static final String VERSION = "request-hmac-query-sort-v1";
    private static final String AUDIENCE = "orders-api-prod";
    private static final int MAX_PAIRS = 32;
    private static final int MAX_QUERY_CHARS = 4096;

    private QuerySortHmacDemo() {}

    private record Pair(String name, String value) {}

    private static boolean unreserved(char c) {
        return (c >= 'A' && c <= 'Z')
                || (c >= 'a' && c <= 'z')
                || (c >= '0' && c <= '9')
                || c == '-' || c == '.' || c == '_' || c == '~';
    }

    private static int hexDigit(char c) {
        if (c >= '0' && c <= '9') return c - '0';
        if (c >= 'a' && c <= 'f') return 10 + c - 'a';
        if (c >= 'A' && c <= 'F') return 10 + c - 'A';
        return -1;
    }

    // Each name/value: decode once, then encode per RFC3986
    // unreserved using uppercase %HH hex. Do not form-decode '+'.
    private static String canonicalComponent(String raw) {
        ByteArrayOutputStream bytes =
                new ByteArrayOutputStream(raw.length());

        for (int i = 0; i < raw.length();) {
            char c = raw.charAt(i);
            if (c == '%') {
                if (i + 2 >= raw.length()) {
                    throw new IllegalArgumentException("Bad percent escape");
                }
                int hi = hexDigit(raw.charAt(i + 1));
                int lo = hexDigit(raw.charAt(i + 2));
                if (hi < 0 || lo < 0) {
                    throw new IllegalArgumentException("Bad percent escape");
                }
                bytes.write((hi << 4) | lo);
                i += 3;
            } else {
                // Reserved or non-ASCII characters must be percent-encoded.
                if (!unreserved(c)) {
                    throw new IllegalArgumentException(
                            "Unescaped query character");
                }
                bytes.write((byte) c);
                i++;
            }
        }

        final String value;
        try {
            value = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(bytes.toByteArray()))
                    .toString();
        } catch (CharacterCodingException invalidUtf8) {
            throw new IllegalArgumentException("Invalid UTF-8", invalidUtf8);
        }

        if (value.codePoints().anyMatch(Character::isISOControl)) {
            throw new IllegalArgumentException("Control character");
        }

        StringBuilder encoded = new StringBuilder();
        final char[] upperHex = "0123456789ABCDEF".toCharArray();
        for (byte b : value.getBytes(StandardCharsets.UTF_8)) {
            int unsignedByte = b & 0xff;
            if (unreserved((char) unsignedByte)) {
                encoded.append((char) unsignedByte);
            } else {
                encoded.append('%');
                encoded.append(upperHex[unsignedByte >>> 4]);
                encoded.append(upperHex[unsignedByte & 0x0f]);
            }
        }
        return encoded.toString();
    }

    // rejectDuplicates=true for single-valued parameter endpoints.
    // false is only appropriate when the endpoint treats duplicates as a multiset.
    static String canonicalQuery(
            String rawQuery, boolean rejectDuplicates) {

        if (rawQuery == null) return "";  // No '?' present.
        if (rawQuery.isEmpty()
                || rawQuery.length() > MAX_QUERY_CHARS) {
            throw new IllegalArgumentException("Invalid raw query size");
        }

        String[] pieces = rawQuery.split("&", -1);
        if (pieces.length > MAX_PAIRS) {
            throw new IllegalArgumentException("Too many pairs");
        }

        List<Pair> pairs = new ArrayList<>();
        Set<String> seenNames = new HashSet<>();

        for (String piece : pieces) {
            int equals = piece.indexOf('=');
            if (equals <= 0 || piece.indexOf('=', equals + 1) >= 0) {
                throw new IllegalArgumentException(
                        "Each pair must be name=value");
            }

            String name = canonicalComponent(
                    piece.substring(0, equals));
            String value = canonicalComponent(
                    piece.substring(equals + 1));

            if (rejectDuplicates && !seenNames.add(name)) {
                throw new IllegalArgumentException("Duplicate parameter");
            }
            pairs.add(new Pair(name, value));
        }

        pairs.sort(Comparator.comparing(Pair::name)
                .thenComparing(Pair::value));

        StringBuilder out = new StringBuilder();
        for (Pair pair : pairs) {
            if (out.length() != 0) out.append('&');
            out.append(pair.name()).append('=').append(pair.value());
        }
        return out.toString();
    }

    // Demo endpoint has single-valued query; fixed method/path/headers.
    static byte[] canonicalRequest(
            String rawQuery,
            String timestamp,
            String nonce,
            byte[] rawBody) throws GeneralSecurityException {

        if (timestamp == null
                || !timestamp.matches("[0-9]{10}")
                || nonce == null
                || !nonce.matches("[A-Za-z0-9_-]{22}")
                || rawBody == null || rawBody.length > 1_048_576) {
            throw new IllegalArgumentException("Bad request fields");
        }
        byte[] nonceBytes;
        try {
            nonceBytes = Base64.getUrlDecoder().decode(nonce);
        } catch (IllegalArgumentException malformed) {
            throw new IllegalArgumentException("Bad nonce", malformed);
        }
        if (nonceBytes.length != 16
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(nonceBytes).equals(nonce)) {
            throw new IllegalArgumentException("Bad nonce encoding");
        }

        String sortedQuery = canonicalQuery(rawQuery, true);
        String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(rawBody));

        String canonical = String.join("\n",
                VERSION,
                AUDIENCE,
                "POST",
                "/v1/orders",
                sortedQuery,
                "application/json",
                "partner-01",
                "key-2026-11",
                timestamp,
                nonce,
                bodyHash);

        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmac(byte[] secret, byte[] data)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance(MAC_ALGO);
        mac.init(new SecretKeySpec(secret, MAC_ALGO));
        return mac.doFinal(data);
    }

    static String sign(
            byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(hmac(secret, canonical));
    }

    static boolean verify(
            byte[] secret, byte[] canonical, String signature)
            throws GeneralSecurityException {
        if (signature == null
                || !signature.matches("[A-Za-z0-9_-]{43}")) {
            return false;
        }

        final byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder().decode(signature);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
        if (supplied.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(supplied).equals(signature)) {
            return false;
        }
        return MessageDigest.isEqual(
                hmac(secret, canonical), supplied);
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        byte[] secret = new byte[32];
        SecureRandom rng = new SecureRandom();
        rng.nextBytes(secret);

        byte[] nonceBytes = new byte[16];
        rng.nextBytes(nonceBytes);
        String nonce = Base64.getUrlEncoder()
                .withoutPadding().encodeToString(nonceBytes);
        String timestamp =
                Long.toString(Instant.now().getEpochSecond());
        byte[] body = "{\"orderId\":\"ORD-1024\"}"
                .getBytes(StandardCharsets.UTF_8);

        byte[] a = canonicalRequest(
                "source=partner&region=vn", timestamp, nonce, body);
        byte[] b = canonicalRequest(
                "region=vn&source=partner", timestamp, nonce, body);
        byte[] changed = canonicalRequest(
                "region=us&source=partner", timestamp, nonce, body);

        String signature = sign(secret, a);
        System.out.println("Sorted query: "
                + canonicalQuery("source=partner&region=vn", true));
        System.out.println("Order changes MAC bytes? "
                + !MessageDigest.isEqual(a, b));
        System.out.println("Reordered request valid: "
                + verify(secret, b, signature));
        System.out.println("Modified value valid: "
                + verify(secret, changed, signature));
        System.out.println("Multi-value sorted: "
                + canonicalQuery("tag=blue&tag=amber", false));

        try {
            canonicalQuery("role=user&%72ole=admin", true);
            System.out.println("Unexpected duplicate accepted");
        } catch (IllegalArgumentException expected) {
            System.out.println("Encoded duplicate rejected: true");
        }
    }
}
```

Save as `QuerySortHmacDemo.java` and run with JDK 17:

```bash
javac QuerySortHmacDemo.java
java QuerySortHmacDemo
```

Expected output:

```text
Sorted query: region=vn&source=partner
Order changes MAC bytes? false
Reordered request valid: true
Modified value valid: false
Multi-value sorted: tag=amber&tag=blue
Encoded duplicate rejected: true
```

Explanation:

- Two queries differing only in order and treated as equivalent by the endpoint produce identical **canonical bytes**; the MAC computed for the first ordering verifies against the second ordering.
- Changing `region=vn` to `region=us` alters the canonical value, so the old MAC is rejected.
- With a profile permitting multiset repeated parameters, `tag=blue&tag=amber` is sorted into `tag=amber&tag=blue`.
- With a single-valued endpoint, `role=user&%72ole=admin` must be rejected because `%72ole` canonicalizes to `role` and must not be treated as a distinct key.
- The code avoids `java.net.URLDecoder`, does not silently convert raw `+` to spaces, and rejects invalid UTF-8.

**Important limitation:** This is an illustrative query canonicalization/HMAC core. Method/path, content type, client/key ID, and audience are hardcoded rather than read from an HTTP framework. The `verify` function does **not** yet check whether the timestamp is within window, whether the nonce was already used, whether the key is active/belongs to the client, or whether the client is authorized. Production code must extract real data from the HTTP request, share the same parser with business logic, verify keys, enforce anti-replay and authorization, and test against real gateways.

## 7. Matching Queries Across Gateway, Verifier, and Backend

A system may process requests as follows:

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant G as Proxy/Gateway
    participant V as HMAC verifier
    participant B as Business handler
    C->>G: /v1/orders?b=2&a=1 + signature
    G->>V: Request target at trust boundary
    V->>V: Parse, percent-decode, encode, sort
    V->>V: HMAC(canonical request)
    alt Invalid MAC / ambiguous query
        V-->>C: Reject
    else Valid HMAC and anti-replay
        V->>B: Exact verified query, per contract
        B->>B: Authorization and business processing
    end
```

### 7.1 Transformations Prone to Causing Mismatches

- The gateway automatically **sorts the query** or rewrites percent-encoding before the verifier. If the transformation is allowed by the contract and preserves semantics, the canonical query may stay identical; however, if it drops duplicates or turns `+` into spaces, the verified data can differ from what was sent.
- A framework converts `Map<String, String[]>` into `Map<String, String>` and retains only the first/last value. The verifier might sign both values while the handler uses only one.
- A proxy double-decodes `%252F` into `/` while the verifier decodes once; there is a risk of diverging route or parameter interpretation.
- A client signs a sorted query but sends a different raw query and expects the server to check only an `X-Sorted-Query` header. That is **insufficient**; the server must construct the canonical string from the query actually received.
- HTTP/2 sends the query in `:path`; a proxy bridging to HTTP/1.1 may reconstruct the request-target or normalize the URI. This path must be tested as well.
- If a CDN/cache uses a different query ordering and duplicate policy than the application, cache keys may no longer correspond to the authenticated client data; configure cache/tenant scoping consistently.

**Principle:** The verifier must operate on **the exact data the backend actually processes**. It is not enough for both sides to sign the same canonical string; you must also prove canonicalization does not "collapse" requests that have different semantics across processing layers.

### 7.2 When Should You Never Sort?

Do not sort automatically if:

- The API defines an ordered list, such as `sort=price&sort=createdAt`.
- The backend interprets pair order as filter execution order or routing priority.
- The gateway and application disagree on `+`, `;`, percent-encoding, Unicode, or duplicate keys.
- You cannot access the raw query accurately enough to apply the contract parser.
- A legacy contract version specifies raw-target signing and no versioned migration plan exists yet.

In these situations, signing the raw query verbatim (with the exact target) or rejecting ambiguous queries is generally safer than "helpful" sorting that destroys semantics.

## 8. Key Management, Timestamp/Nonce, and Authorization

Parameter sorting **does not replace** other security checks.

### 8.1 Key Rotation and Policy

A typical key resolver must ensure:

```text
(clientId, keyId, audience, signingProfile)
    -> active shared secret + expiration/key policy
```

Only the secret belonging to the right client and profile is used to compute HMAC. During rotation, there may be a scheduled overlap accepting both the old and new key, while revoked keys are never accepted. If the query contract changes from raw to sorted, version it as `request-hmac-query-sort-v1` instead of silently falling back to the old contract.

A valid HMAC proves the request matches the shared secret within the defined trust boundary; it does not prove the client is permitted to act on every order or tenant. The backend must still enforce **authorization** per action/resource.

### 8.2 Timestamp and Nonce Anti-Replay

An attacker replaying an **exact** request with a sorted query, method, body, nonce, timestamp, and old tag will still produce a valid HMAC. Therefore:

- The timestamp must be included in the signed bytes and validated within a window, e.g., ±300 seconds.
- The nonce must be generated by a CSPRNG, included in the canonical bytes, and **atomically claimed** in a replay store shared across instances with a TTL covering the entire period the request could be accepted.
- A ±300-second window may require about 600 seconds from earliest receipt plus margin—for example, 660 seconds if clock assumptions align.
- If the replay store errors, times out, or is in an uncertain state, **fail closed** before business logic. Never skip the replay gate just because the HMAC matches.

Business idempotency keys require their own policy. Two requests with different nonces and signatures carrying the same payment command can still cause duplicate side effects unless a transaction ID/idempotency key is bound to the signed data and persisted durably.

## 9. Parameter Sorting Test Matrix

| Test case | Input / mutation | Expected outcome |
| --- | --- | --- |
| Different order, same pairs | `b=2&a=1` and `a=1&b=2` | Identical canonical query |
| Modify one value | `b=2` to `b=3` | Old MAC invalid |
| Modify one name | `mode=commit` to `step=commit` | Old MAC invalid |
| Duplicate key allowed | `tag=b&tag=a` | Canonical `tag=a&tag=b` if multiset |
| Duplicate key forbidden | `role=user&role=admin` | Rejected at single-valued endpoint |
| Duplicate key after decode | `role=user&%72ole=admin` | Rejected |
| Identical key/value repeated | `a=1&a=1` | Preserved both if multiset profile; single-valued rejects |
| Parameter without value separator | `flag` | Rejected per v1 grammar |
| Empty value | `flag=` | Valid if endpoint permits |
| Extra `&` | `a=1&&b=2` | Rejected; do not drop empty segment |
| Second `=` | `a=b=c` | Rejected; use `a=b%3Dc` |
| Raw plus sign | `q=a+b` | Rejected; do not form-decode |
| Encoded space / plus | `q=a%20b`, `q=a%2Bb` | Two distinct values |
| Lowercase hex escape | `q=%2f` | Canonical `q=%2F` |
| Escaped unreserved character | `%61=1` | Canonical `a=1` |
| Invalid percent | `x=%ZZ`, `x=%2` | Rejected |
| Invalid UTF-8 | `x=%C0%AF` | Rejected |
| Unicode normalization | `%C3%A9` vs. `e%CC%81` | Different bytes per v1 |
| Meaningful duplicate order | `sort=price&sort=date` | Do not use multiset profile if order matters |
| Oversized query | Exceeds byte/pair limits | Rejected before HMAC |
| Proxy-altered query | Proxy rewrites/decodes before verifier | Canonical matches contract/trust boundary or rejects |
| HTTP/2 via HTTP/1.1 | `:path` converted to request-target | Same canonical semantics |
| Duplicate header | Two `X-Client-Id`/`X-Timestamp` values | Rejected as ambiguous |
| Verbatim request replay | Same method/query/body/tag/nonce | HMAC may match; nonce store rejects |
| Replay store failure | Claim timeout | Fail closed |
| Valid MAC, unauthorized | Client uses query to access another tenant | Authorization denies |

### 9.1 Golden Vectors and Cross-Language Testing

Each vector should include a **test key**, exact raw path/query bytes, contract version, body bytes, and expected tag:

```text
profile: request-hmac-query-sort-v1
mac_algorithm: HmacSHA256
raw_path: /v1/orders
raw_query: source=partner&region=vn
expected_canonical_query: region=vn&source=partner
method: POST
signed_headers: content-type, client-id, key-id, timestamp, nonce
raw_body_utf8_hex: <hex-of-test-body>
expected_body_sha256_hex: <64-hex>
expected_canonical_utf8_hex: <hex-of-canonical-bytes>
expected_hmac_hex: <64-hex>
signature_base64url: <43-character-value>
```

Select vectors with empty values, multiple pairs, percent-encoded Unicode, escaped unreserved characters, repeated keys, and invalid encodings. Compare Java against at least one independent implementation (e.g., Go or Python). Testing only "Java client signs, Java server verifies" with the same canonicalization function can hide a shared bug.

### 9.2 Code Review Checklist

1. Is the **raw query extracted before a parser drops information**, rather than trusting a client-supplied "canonical" header instead?
2. Are the `name=value` grammar, `&`, blank values, empty queries, and duplicate policy explicitly specified?
3. Is percent-encoding decoded once and invalid UTF-8 rejected? Is `+` handled deliberately?
4. Does canonical encoding specify unreserved characters, uppercase hex, charset, and Unicode normalization?
5. Does the comparator sort strictly by **encoded name then encoded value**, without locale dependence?
6. Are duplicate names that collide **after canonicalization** handled properly?
7. Do the backend and gateway share the verifier's query semantics, especially for multi-valued parameters?
8. Is the canonical query included in the full canonical request alongside method, path, headers/body, audience, and signed timestamp/nonce?
9. Are key lookup/rotation, fail-closed replay protection, and independent authorization implemented?
10. Are there concrete test vectors for URL rewrites, HTTP/2, percent-encoding, replay, and parser mismatches?

## 10. Hands-On Exercises

**Exercise 1 — Writing a comparator:** Given `z=9&a=2&a=1&b=0`, apply the multiset profile and write the resulting sorted query. Why is sorting by key alone insufficient for a unique canonical order when keys repeat?

**Exercise 2 — Percent-encoding:** Canonicalize `q=a%2fb&%61=1`. Predict the output and explain why `%2f` becomes `%2F` and `%61` becomes `a`. Try `q=a+b` and explain why it is rejected.

**Exercise 3 — Parameter pollution:** With `role=user&%72ole=admin`, test a first-wins parser, a last-wins parser, and a parser returning a list. Design a rejection policy so the verifier and backend cannot disagree.

**Exercise 4 — Meaningful order:** An endpoint accepts `sort=price&sort=date` to apply sort precedence. Explain why the value-sorting multiset profile should not be used, and propose either raw-query signing or an order-preserving canonical format.

**Exercise 5 — HMAC:** Using Java 17, create two requests with queries `b=2&a=1` and `a=1&b=2` while keeping the same timestamp, nonce, key, and body. Verify the MACs are identical; then change `b=3` and predict the result.

**Exercise 6 — Proxy and replay:** Configure a gateway that normalizes queries and test the Java client through a real gateway. Replay the same HMAC/nonce; verify the HMAC may still be valid while the replay store rejects the request before business processing.

## 11. Self-Check Questions

1. Why can two differently ordered queries produce different HMACs under raw-query signing?
2. Under the `query-sort-v1` profile, do we sort by name/value before or after percent-encoding?
3. Why can't `Map<String, String>` safely reconstruct a canonical query when parameters repeat?
4. Why must `a=1&%61=2` be treated as a duplicate key after canonicalization?
5. Under the illustrative profile, are `flag` and `flag=` equivalent?
6. Why can using the default `URLDecoder` misinterpret the `+` character?
7. When the backend treats the order of `sort=a&sort=b` as meaningful, what risk does value sorting introduce?
8. Does sorting the query eliminate the need to sign the HTTP method, path, headers, and body?
9. How can a proxy cause an HMAC mismatch even when both client and server use HMAC-SHA256?
10. If a signed request is replayed verbatim, does query sorting prevent the replay?
11. When a secret is rotated or a canonical profile is upgraded, what policies must be preserved?
12. Do a valid MAC, timestamp, and nonce automatically authorize a client for any tenant/resource parameter?

**Key takeaway:** Sorting parameters is only safe when **the query contract explicitly defines syntax, percent-encoding, Unicode, duplicate handling, and the comparator**, and when the verifier and backend share the exact same semantics. In `query-sort-v1`, pairs are strictly UTF-8 decoded, re-encoded according to fixed rules, and sorted by **encoded name, encoded value**. The server then uses the canonical query along with the method, path, headers/body, and timestamp/nonce to verify the HMAC. Never let sorting mask business differences; authenticated requests must still pass replay protection and authorization.
