# Query Parameters

## 1. Query Parameters in HMAC HTTP Request Authentication

A request sent to an API may contain **query parameters** to specify how it should be processed:

```http
GET /v1/transfers?status=pending&page=2&limit=20 HTTP/1.1
Host: api.example.test
X-Client-Id: merchant-42
X-Key-Id: key-2026-11
X-Timestamp: <unix-epoch-seconds>
X-Nonce: <unique-random-nonce>
X-Signature: <base64url-hmac-sha256>
```

In this example, `status=pending`, `page=2`, and `limit=20` are three **name–value** pairs (*query parameters*); the entire `status=pending&page=2&limit=20` portion is the **query string**. The question of this lesson is not just "whether to sign the query or not?", but also:

> When the same list of parameters can be written in multiple different ways, **how do the client and server canonicalize each query parameter so that HMAC always signs the exact content the backend actually uses?**

The `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module designs HTTP authentication using **HMAC with a shared secret**, over a canonical request containing the method, URI, headers, or body according to a signing contract. The **Query Parameters** lesson belongs to the *Query canonicalization* chapter and dives into parsing, validating, normalizing, and sorting parameters before placing them into the **signature input**.

Objectives:

- Distinguish between *raw query string*, *parameter name/value*, *decoded parameter*, and *canonical parameter*.
- Define rules for `&`, `=`, percent-encoding (`%XX`), the plus character `+`, whitespace, empty values, duplicate names, ordering, and Unicode.
- Design **a deterministic canonical query contract** strict enough to prevent *parameter pollution* or *parser disagreement*.
- Implement Java 17 code to canonicalize query parameters and use the result in HMAC-SHA256 request signing.
- Test client–gateway–service flows, timestamp/nonce replay protection, key rotation, and the boundary between **authentication** and **authorization**.

## 2. A Query String Is Not Synonymous with a Parsed Parameter List

A URL can contain a query string with the syntax:

```text
/v1/transfers?status=pending&page=2&limit=20
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
             raw query string (excluding the ? character)
```

In the common `name=value&name=value` convention:

| Level | Example | Meaning |
| --- | --- | --- |
| Raw query | `status=pending&page=2&limit=20` | The string read by the HTTP adapter from the request target |
| Raw pair | `page=2` | A segment split by `&`, not yet decoded |
| Raw name | `page` | The part before the first `=` in the pair |
| Raw value | `2` | The part after the first `=` |
| Decoded name/value | `page` / `2` | The result of decoding percent-encoding according to policy |
| Canonical name/value | `page` / `2` | The result of re-encoding according to the contract's single standard |
| Canonical query | `limit=20&page=2&status=pending` | Representation of all parameters after sorting and joining |

Note: **HTTP URI queries themselves are not required to follow name–value map syntax.** Using `&` and `=` is a common API/form query convention. When choosing this convention for HMAC signing, it must be documented as **the API contract**, rather than assuming every URL can be parsed with the same algorithm.

### 2.1. Forms That Look Similar but Have Different Bytes

```text
?x=1             -> one parameter: name "x", value "1"
?x=              -> name "x", empty value
?x               -> has name "x" but no "="
?x=1&x=2         -> two occurrences with the same name
?x=1&            -> trailing "&" creates an empty segment
?%78=1           -> percent-encoded name; decodes to "x"
?name=Mai%20Anh  -> uses %20 for space
?name=Mai+Anh    -> raw plus sign: may be interpreted differently across parsers
```

One framework may treat `?x` as equivalent to `?x=`, keep the first value of `x=1&x=2`, or choose the last value. If the verifier signs one parsed result while the backend uses another, the HMAC signature **no longer proves the exact behavior being executed**.

### 2.2. "Absent Query" vs. "Empty Query"

```text
GET /v1/transfers    -> raw query is absent (null in the adapter)
GET /v1/transfers?   -> raw query is present but 0 characters long ("")
GET /v1/transfers?x= -> raw query "x=", one parameter with an empty value
```

Some frameworks strip a trailing `?` when forwarding. The signing contract must decide whether to **distinguish** the first two cases. The illustrative contract below distinguishes them with two separate markers: `query-absent:` and `query-present:`.

## 3. Two Strategies: Signing the Raw Query vs. Signing Canonical Query Parameters

### 3.1. Signing the Raw Query

The client keeps the query string exactly as actually sent:

```text
/v1/transfers?b=2&a=1
    rawQuery = "b=2&a=1"

/v1/transfers?a=1&b=2
    rawQuery = "a=1&b=2"
```

When signing the **raw query**, the two requests above produce **different signature inputs** even though the business handler may read the same two parameters. This strategy is viable when the client and verifier agree to preserve the raw request target and the gateway does not alter the query representation before the verification point.

**Pros:** byte-level simplicity; verbatim protection of query order and spelling.

**Trade-offs:** a URL builder reordering parameters, a proxy normalizing percent-encoding, or a framework parsing and rebuilding the query can cause HMAC verification to fail. Raw signing must still check for duplicate-parameter ambiguity; HMAC does not automatically fix mismatches between a parser and business logic.

### 3.2. Signing Canonical Query Parameters

Client and server:

1. Parse the raw query into name–value pairs according to explicit rules.
2. Decode percent-encoding **exactly once** using strict UTF-8.
3. Validate the schema, duplicate names, forbidden characters, and size limits.
4. Re-encode each name/value using **a single percent-encoding rule set**.
5. Sort in the defined order and join into the canonical query.

Example:

```text
Request A raw: page=2&status=pending&limit=20
Request B raw: limit=20&page=2&status=pending

Canonical A:   limit=20&page=2&status=pending
Canonical B:   limit=20&page=2&status=pending
```

Two queries with different ordering **can produce the same signature input** under the canonical parameters strategy. This is **only safe if the backend also processes both requests with identical semantics**. If a query has duplicate names and parsers pick elements differently, sorting alone will not solve the problem.

This lesson builds a concrete **parsed canonical query contract**. It is a custom educational example, not a default standard of JCA, HTTP, or all request-signing systems.

## 4. Specific Risks of Query Parameters

### 4.1. Duplicate Parameters and HTTP Parameter Pollution

```http
GET /v1/transfers?limit=10&limit=10000 HTTP/1.1
```

If the verification layer checks `limit=10` while the handler uses `limit=10000`, the system may process a larger amount of data or cost than permitted. With `accountId`, `owner`, or `tenant`, such a discrepancy can even lead to access control bypasses.

Duplicates do not only appear with identical raw spellings:

```text
?x=1&x=2
?x=1&%78=2
?%78=1&x=2
```

After percent-decoding, both `x` and `%78` become the same name `x`. The contract must check for **duplicates after decoding**, not just compare raw name strings.

In the illustrative contract, **all decoded duplicate names are rejected**. This is an intentional choice suited for endpoints that take one value per key. If the business logic genuinely requires multiple values (e.g., multiple `tag` values), a different contract must be designed specifying exact ordering, sorting, duplicate semantics, and how the handler consumes the value array.

### 4.2. Plus Signs, Whitespace, and Delimiters

The `+` sign has different meanings depending on parsing rules:

- In some `application/x-www-form-urlencoded` parsers, `+` is converted into a space.
- Under general URI interpretation, `+` may be a literal plus sign.
- `%20` is the percent-encoding of a space, whereas `%2B` is the encoding of a literal plus sign.

```text
name=Mai%20Anh   -> "Mai Anh" after percent-decoding
name=Mai+Anh     -> depends on parser rules
math=1%2B2       -> "1+2" after percent-decoding
```

The example contract **rejects raw `+`**. Whitespace must be `%20`, and a literal plus must be `%2B`. This reduces the chance that the client, gateway, and backend use different parsers while still producing a valid HMAC.

Similarly, **raw `&` and `=` are syntax delimiters**; an `&` or `=` character that is part of a **value** must be percent-encoded as `%26` or `%3D`. Example:

```text
filter=type%3DA%26active%3Dtrue
decoded name  = "filter"
decoded value = "type=A&active=true"
```

You must not decode the entire query first and then split by `&`: the `%26` sequence could then be misinterpreted as a parameter separator.

### 4.3. Percent-Encoding and Double Decoding

Each percent triplet has the form `%HH` with two hex characters. Different raw representations can decode to the same bytes:

```text
%2f  -> byte 0x2F
%2F  -> byte 0x2F
/    -> slash character if the parser permits raw slashes
```

In the example contract, characters outside the *unreserved* set in a value **must be percent-encoded**. After decoding exactly once, they are re-encoded using **uppercase hex**, so `%2f` and `%2F` share the same canonical form `%2F`.

```text
raw value:    %252F
decode once:  %2F        (three characters: %, 2, F)
re-encode:    %252F

raw value:    %2F
decode once:  /
re-encode:    %2F
```

**Do not decode a second time.** If one layer decodes `%252F` into `%2F` and another layer decodes it again into `/`, the verifier and handler may use two different meanings. You must standardize the decode point, validate data after decoding, and prevent downstream double decoding.

### 4.4. Unicode and UTF-8

Accented names or values must be encoded consistently:

```text
city=H%E1%BB%93%20Ch%C3%AD%20Minh
```

The contract decodes percent bytes using **strict error-checking UTF-8**. Inputs such as a truncated percent escape `%A`, invalid hex `%G0`, or an invalid UTF-8 byte sequence must be rejected rather than replaced with `U+FFFD` and signed anyway.

**Unicode normalization** is a separate decision. For example, an accented letter represented in *precomposed* form versus a *combining sequence* may render identically yet have different UTF-8 bytes. In contract v1, **no NFC/NFD normalization is performed**; two byte-distinct representations are treated as two distinct values. If the business logic considers them equivalent for IDs or resources, validation/normalization must be added at the same layer and an appropriate contract version must be defined.

### 4.5. Empty Values, Missing Equals Signs, and Empty Segments

```text
?filter=    -> name "filter", empty value: allowed at the syntax layer
?filter     -> missing "=": rejected in v1
?=value     -> empty name: rejected in v1
?x=1&       -> contains empty segment: rejected in v1
?&x=1       -> contains empty segment: rejected in v1
```

Being **syntactically** allowed does not mean being **business-valid**. A transfer endpoint may forbid `currency=` or `accountId=` during schema validation; the verifier must not silently supply default values that cause the signed value and the value used by business logic to diverge.

## 5. Query Parameter Canonicalization Contract v1

We define the educational contract **`HTTP-HMAC-QPARAM-V1`**. The goal is **a single canonical string for a valid set of query parameters** and the prevention of parser ambiguity.

### 5.1. Mandatory Rules

1. The query is taken from the **raw request target** at the authentication boundary, not from a parameter map decoded and re-joined by middleware. Absent (`null`) and present-empty (`""`) are distinguished.
2. The raw query length is capped at **4,096 ASCII characters** and at most **64 parameters**. Larger inputs are rejected before the expensive HMAC step.
3. If the query is present-empty, the canonical marker is `query-present:`. If completely absent, the marker is `query-absent:`.
4. For a non-empty query, split on **raw `&`**, preserving empty segments to detect errors. Each pair must have a first `=` with a non-empty name; the value may be empty.
5. Within raw names/values, only ASCII *unreserved* characters (`A-Z`, `a-z`, `0-9`, `-._~`) or percent triplets `%HH` are allowed. Reserved characters, spaces, plus signs, `#`, and raw Unicode must be percent-encoded.
6. Decode each component's `%HH` into bytes, decode UTF-8 **strictly**, and reject control characters. Do not decode more than once.
7. Do not perform Unicode NFC/NFD normalization, and do not change the case of decoded names/values. Forbid **decoded duplicate names** using code-point string comparison. Additionally, endpoints may forbid aliases/case collisions such as `AccountId` vs. `accountId`.
8. Encode decoded names/values back to UTF-8 and percent-encode every non-unreserved ASCII byte using **uppercase hex**.
9. Sort pairs by **encoded name string**, and if needed by encoded value, in **ascending ASCII byte order**. Because the encoded output uses only ASCII, standard string comparison in Java yields the same order.
10. Join each pair with `=` and pairs with `&`, with no trailing `&`. The canonicalized string is placed on a single line: `query-present:<pairs>`.

For decoded values containing control characters (such as `%0D`, `%0A`, or `%00`), reject them before including them in the canonical input. These restrictions help prevent injection, parser errors, and ambiguous data usage in the backend.

### 5.2. Examples of Parameter-by-Parameter Canonicalization

| Raw query | Decoded pairs | Canonical query marker |
| --- | --- | --- |
| `page=2&status=pending&limit=20` | page=2, status=pending, limit=20 | `query-present:limit=20&page=2&status=pending` |
| `b=2&a=1` | b=2, a=1 | `query-present:a=1&b=2` |
| `q=hello%20world` | q="hello world" | `query-present:q=hello%20world` |
| `math=1%2b2` | math="1+2" | `query-present:math=1%2B2` |
| `x=%2f` | x="/" | `query-present:x=%2F` |
| `x=%252F` | x="%2F" | `query-present:x=%252F` |
| `filter=` | filter="" | `query-present:filter=` |
| `city=H%E1%BB%93` | city="Hồ" | `query-present:city=H%E1%BB%93` |
| `null` (query absent) | No pairs | `query-absent:` |
| `""` (query present but empty) | No pairs | `query-present:` |

This table shows examples of **canonical text**, not yet the HMAC signature. Sorting causes `a=1&b=2` and `b=2&a=1` to produce the same canonical marker; this is intentional behavior, valid only when both routing and business logic treat them as equivalent.

### 5.3. Inputs That Must Be Rejected

| Input | Reason |
| --- | --- |
| `x=1&x=2` | Duplicate decoded name |
| `x=1&%78=2` | `%78` decodes to `x`, still a duplicate name |
| `x` | Missing `=` |
| `=1` | Empty name |
| `x=1&` | Empty segment |
| `x=hello+world` | Raw `+` is forbidden to avoid form-vs-URI ambiguity |
| `x=a/b` | Raw slash inside a component must be `%2F` in v1 |
| `x=%Q0` | Invalid percent escape |
| `x=%C3%28` | Invalid UTF-8 byte sequence |
| `x=%0D%0A` | Control characters after decoding |
| `x=1#fragment` | Raw `#` is not an allowed query parameter character |
| Name contains raw Unicode characters | V1 requires non-unreserved bytes to be percent-encoded |

**Important:** rejecting a non-contract request does not mean every URL containing the characters above is invalid under HTTP/URI specifications. It is **the syntactic policy of this specific signing protocol** to ensure both sides interpret it identically.

## 6. Including the Canonical Query in the HMAC Request Signature

For query parameters to be protected, the canonical marker must be part of the **MAC-protected signature input**, alongside the fields that determine behavior:

```http
GET /v1/transfers?status=pending&page=2&limit=20 HTTP/1.1
Host: api.example.test
Accept: application/json
X-Client-Id: merchant-42
X-Key-Id: key-2026-11
X-Timestamp: <unix-epoch-seconds>
X-Nonce: <unique-random-nonce>
X-Signature: <base64url-hmac-sha256>
```

Contract `HTTP-HMAC-QPARAM-V1` specifies **11 lines**, joined by LF (`\n`), with no trailing LF, encoded in UTF-8:

```text
HTTP-HMAC-QPARAM-V1
GET
/v1/transfers
query-present:limit=20&page=2&status=pending
authority:api.example.test
accept:application/json
x-client-id:merchant-42
x-key-id:key-2026-11
x-timestamp:<unix-epoch-seconds>
x-nonce:<unique-random-nonce>
<64-lowercase-hex-characters-of-SHA256(exactBodyBytes)>
```

For a GET request with no request body under the example contract, the last line is the lowercase hex SHA-256 of **zero bytes**; it is not an empty string. The method, raw path, authority, signed headers, and body digest must all follow the agreed contract. If authority affects routing/tenant selection, use only the authority **verified by ingress**; do not take an `X-Forwarded-Host` value supplied by the caller.

`X-Client-Id` and `X-Key-Id` are used for initial credential lookup, yet they must **be included in the signature input** so an attacker cannot swap the owner/key ID while keeping an old signature. The signature output is the HMAC tag, e.g., `Base64url(HMAC_SHA256(secret, UTF8(canonical)))`; do not include `X-Signature` itself in the canonical input, as that would create a circular dependency.

**Do not conflate three distinct mechanisms:**

- **Canonicalization** determines *which bytes are signed*.
- **HMAC verification** determines *whether the request was created using the secret belonging to a trusted credential*.
- **Authorization** determines *whether the authenticated principal is allowed to read/create/modify the resource with those query parameters*.

If a client signs `owner=other-tenant` with a valid secret, the HMAC may pass, yet the backend must still reject the request if the principal is not permitted to read another tenant's resources.

## 7. Java 17: Canonicalizing Query Parameters with Strict UTF-8

The following Java code implements the **query parameter** rules in Section 5. Notably, it uses `CharsetDecoder` with `CodingErrorAction.REPORT` to prevent malformed UTF-8 bytes from silently turning into replacement characters. Before calling it, the HTTP adapter must provide the **exact raw query received**, not form-decoded or URL-reencoded.

```java
import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class CanonicalQueryV1 {
    private static final char[] HEX = "0123456789ABCDEF".toCharArray();
    private static final int MAX_RAW_LENGTH = 4096;
    private static final int MAX_PARAMETERS = 64;

    private CanonicalQueryV1() {}

    private record Parameter(String nameEncoded, String valueEncoded) {}

    // ASCII unreserved per URI: ALPHA / DIGIT / "-" / "." / "_" / "~".
    private static boolean unreserved(int b) {
        return (b >= 'A' && b <= 'Z')
            || (b >= 'a' && b <= 'z')
            || (b >= '0' && b <= '9')
            || b == '-' || b == '.' || b == '_' || b == '~';
    }

    private static int hexValue(char c) {
        if (c >= '0' && c <= '9') return c - '0';
        if (c >= 'A' && c <= 'F') return c - 'A' + 10;
        if (c >= 'a' && c <= 'f') return c - 'a' + 10;
        return -1;
    }

    // Decode each component; DO NOT decode the whole query before splitting '&'.
    private static String decodeComponent(String raw) {
        if (raw.length() > 1024) {
            throw new IllegalArgumentException("Parameter component too long");
        }
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();

        for (int i = 0; i < raw.length(); i++) {
            char c = raw.charAt(i);
            if (c == '%') {
                if (i + 2 >= raw.length()) {
                    throw new IllegalArgumentException("Truncated percent escape");
                }
                int hi = hexValue(raw.charAt(i + 1));
                int lo = hexValue(raw.charAt(i + 2));
                if (hi < 0 || lo < 0) {
                    throw new IllegalArgumentException("Invalid percent escape");
                }
                bytes.write((hi << 4) | lo);
                i += 2;
            } else {
                // v1 convention: all reserved characters, '+', and non-ASCII
                // in a component must be percent-encoded.
                if (c > 0x7F || !unreserved(c)) {
                    throw new IllegalArgumentException(
                        "Raw character must be percent-encoded");
                }
                bytes.write((int) c);
            }
        }

        final String decoded;
        try {
            decoded = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(bytes.toByteArray()))
                .toString();
        } catch (CharacterCodingException e) {
            throw new IllegalArgumentException("Invalid UTF-8 sequence", e);
        }

        if (decoded.codePoints().anyMatch(Character::isISOControl)) {
            throw new IllegalArgumentException("Control character forbidden");
        }
        return decoded;
    }

    // UTF-8 percent-encoding: raw unreserved, uppercase percent triplets.
    private static String encodeComponent(String decoded) {
        StringBuilder out = new StringBuilder();
        for (byte b : decoded.getBytes(StandardCharsets.UTF_8)) {
            int u = b & 0xFF;
            if (unreserved(u)) {
                out.append((char) u);
            } else {
                out.append('%');
                out.append(HEX[u >>> 4]);
                out.append(HEX[u & 0x0F]);
            }
        }
        return out.toString();
    }

    // null = absent query, "" = present empty query.
    public static String canonicalQueryMarker(String rawQuery) {
        if (rawQuery == null) return "query-absent:";
        if (rawQuery.length() > MAX_RAW_LENGTH) {
            throw new IllegalArgumentException("Query too long");
        }
        if (rawQuery.isEmpty()) return "query-present:";

        String[] rawPairs = rawQuery.split("&", -1);
        if (rawPairs.length > MAX_PARAMETERS) {
            throw new IllegalArgumentException("Too many query parameters");
        }

        Set<String> seenNames = new HashSet<>();
        List<Parameter> parameters = new ArrayList<>();

        for (String rawPair : rawPairs) {
            int eq = rawPair.indexOf('=');
            if (eq <= 0) {
                // Avoid empty segments, missing '=', and empty names.
                throw new IllegalArgumentException("Invalid query pair");
            }
            String name = decodeComponent(rawPair.substring(0, eq));
            String value = decodeComponent(rawPair.substring(eq + 1));
            if (name.isEmpty() || !seenNames.add(name)) {
                throw new IllegalArgumentException(
                    "Empty or duplicate decoded parameter name");
            }
            parameters.add(new Parameter(
                encodeComponent(name), encodeComponent(value)));
        }

        parameters.sort(
            Comparator.comparing(Parameter::nameEncoded)
                      .thenComparing(Parameter::valueEncoded)
        );

        List<String> encodedPairs = new ArrayList<>();
        for (Parameter p : parameters) {
            encodedPairs.add(p.nameEncoded() + "=" + p.valueEncoded());
        }
        return "query-present:" + String.join("&", encodedPairs);
    }

    public static void main(String[] args) {
        String a = canonicalQueryMarker(
            "page=2&status=pending&limit=20");
        String b = canonicalQueryMarker(
            "limit=20&page=2&status=pending");

        if (!a.equals(b) ||
            !a.equals("query-present:limit=20&page=2&status=pending")) {
            throw new AssertionError("Canonical query mismatch");
        }
        if (!"query-present:math=1%2B2".equals(
                canonicalQueryMarker("math=1%2b2"))) {
            throw new AssertionError("Percent hex must be uppercase");
        }
        if (canonicalQueryMarker(null)
                .equals(canonicalQueryMarker(""))) {
            throw new AssertionError("Absent and empty must differ");
        }

        try {
            canonicalQueryMarker("x=1&%78=2");
            throw new AssertionError("Duplicate must fail");
        } catch (IllegalArgumentException expected) {
            // Duplicate decoded parameter rejected.
        }
    }
}
```

### 7.1. Reviewing What the Code Does

The code intentionally **does not use `URLDecoder`** to parse queries. `URLDecoder` follows form-encoding semantics where raw `+` is interpreted as a space, which conflicts with contract v1's prohibition of raw `+`.

Nor does the code take a `Map<String,String>` as input, because a map already loses information about order and duplicate occurrences. Instead, it accepts the raw string, splits before decoding, checks for **decoded duplicate names**, canonicalizes each component, and then sorts.

Implemented limits:

- Raw query up to 4,096 characters, up to 64 pairs; each raw component up to 1,024 characters.
- Only accepts raw unreserved characters and `%HH` inside each component; `&` and `=` serve strictly as delimiters.
- Malformed/unmappable UTF-8 and control characters are rejected.
- Decoded names must be non-empty, and duplicate decoded names are rejected; empty values are accepted at the syntax layer.
- Re-encodes as UTF-8 with uppercase hex percent-encoding; sorts by encoded name/value.
- Does not change case or normalize Unicode; the business validator must enforce the endpoint's exact schema.

**Still missing for production:** per-field decoded size limits, business schema checks, Unicode/case alias prevention across names treated as equivalent by the application, rate limits, raw request target control at the HTTP adapter, and parser/routing/framework tests in a real environment. V1 forbids duplicates; if an API design uses array parameters, a new contract version and dedicated tests are required.

### 7.2. Why Can't `getParameterMap()` Be Used Directly?

In Java servlet frameworks, `request.getParameterMap()` typically returns names–values **already parsed and decoded**, may merge query parameters with form data depending on context, and does not preserve the raw representation. If the verifier wants to sign the canonical query per contract v1, **inspect the raw query directly at ingress** before the framework or proxy drops duplicates, and ensure the downstream handler consumes **the exact validated parse result** or a semantically equivalent view.

A vulnerability arises if the verifier checks one set of values while the business handler executes another. A valid HMAC over canonical bytes is no substitute for **data flow consistency** from the verifier to business logic.

## 8. Java 17: Combining the Canonical Query with HMAC-SHA256

Once `CanonicalQueryV1.canonicalQueryMarker(...)` is available, the application can embed it into the canonical request and compute the HMAC signature.

The example below implements only **the cryptographic and input-formatting parts**. The `method`, `rawPath`, `authority`, `accept`, and signed headers fields must be extracted/validated by the adapter from the actually received request according to the contract; timestamp/nonce and key state are verified separately in the pipeline.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacQueryParamRequestV1 {
    private static final String ALGORITHM = "HmacSHA256";
    private static final String VERSION = "HTTP-HMAC-QPARAM-V1";

    public record SignedRequest(
        String method, String rawPath, String rawQuery,
        String authority, String accept, String clientId,
        String keyId, String timestamp, String nonce, byte[] body
    ) {}

    private HmacQueryParamRequestV1() {}

    private static String oneLine(String text) {
        if (text == null || text.indexOf('\r') >= 0
                || text.indexOf('\n') >= 0) {
            throw new IllegalArgumentException("Invalid signed component");
        }
        return text;
    }

    public static byte[] canonicalBytes(SignedRequest r)
            throws GeneralSecurityException {
        if (r == null || r.body() == null) {
            throw new IllegalArgumentException("Missing request/body");
        }
        String queryMarker =
            CanonicalQueryV1.canonicalQueryMarker(r.rawQuery());

        String bodyDigest = HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(r.body())
        );
        String canonicalText = String.join("\n",
            VERSION,
            oneLine(r.method()),
            oneLine(r.rawPath()),
            queryMarker,
            "authority:" + oneLine(r.authority()),
            "accept:" + oneLine(r.accept()),
            "x-client-id:" + oneLine(r.clientId()),
            "x-key-id:" + oneLine(r.keyId()),
            "x-timestamp:" + oneLine(r.timestamp()),
            "x-nonce:" + oneLine(r.nonce()),
            bodyDigest
        );
        return canonicalText.getBytes(StandardCharsets.UTF_8);
    }

    public static byte[] hmacSha256(byte[] secret, byte[] input)
            throws GeneralSecurityException {
        if (secret == null || secret.length < 32) {
            throw new IllegalArgumentException("Weak or missing secret");
        }
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(secret, ALGORITHM));
        return mac.doFinal(input);
    }

    public static String sign(SignedRequest request, byte[] secret)
            throws GeneralSecurityException {
        return Base64.getUrlEncoder().withoutPadding()
            .encodeToString(hmacSha256(secret, canonicalBytes(request)));
    }

    public static boolean verify(
            SignedRequest r, byte[] secret, String supplied)
            throws GeneralSecurityException {
        if (supplied == null || !supplied.matches("[A-Za-z0-9_-]{43}")) {
            return false;
        }

        final byte[] received;
        try {
            received = Base64.getUrlDecoder().decode(supplied);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
        if (received.length != 32) return false;

        String canonicalEncoding = Base64.getUrlEncoder()
            .withoutPadding().encodeToString(received);
        if (!canonicalEncoding.equals(supplied)) return false;

        byte[] expected = hmacSha256(secret, canonicalBytes(r));
        return MessageDigest.isEqual(expected, received);
    }
}
```

**Why not copy `rawQuery` directly into the signature?** Contract v1 chose **parsed canonical query**, intending for `a=1&b=2` and `b=2&a=1` to yield the same string. Putting the raw query directly into the signature would give these two requests different HMACs, violating the contract. Be consistent: **do not try both raw and canonical forms and accept whichever matches**.

Also, do not choose the algorithm from a caller-supplied header. `HmacSHA256` must be bound to the credential by server policy. `NoSuchAlgorithmException` or `InvalidKeyException` from JCA indicates a verification capability or key error and must not skip authentication.

### Signing Walkthrough

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;

byte[] testSecret = new byte[32];
new SecureRandom().nextBytes(testSecret);

HmacQueryParamRequestV1.SignedRequest r =
    new HmacQueryParamRequestV1.SignedRequest(
        "GET",
        "/v1/transfers",
        "status=pending&page=2&limit=20",
        "api.example.test",
        "application/json",
        "merchant-42",
        "key-2026-11",
        "1790000000", // illustrative: do not assume still valid
        "nQ4a0YQe1JdV6BhK",
        new byte[0]
    );

String tag = HmacQueryParamRequestV1.sign(r, testSecret);
boolean cryptographicallyValid =
    HmacQueryParamRequestV1.verify(r, testSecret, tag);
// true for HMAC, but has not yet verified key state, timestamp, nonce, or scope.
```

The code explicitly uses `getBytes(UTF_8)` to sign the exact bytes of the canonical text. Compute the `SHA-256` digest of the body **only after determining the exact body bytes per the contract**; if a proxy alters content-coding or middleware re-serializes JSON, the digest may differ even when the client and server understand the same business meaning.

## 9. Authentication Pipeline and Replay Protection

```mermaid
flowchart TD
    A["HTTPS request: raw query"] --> B["HTTP parser checks syntax/limits"]
    B --> C["CanonicalQueryV1: strict decode, reject duplicates, sort"]
    C --> D["Look up client ID + key ID, HmacSHA256 policy, key state"]
    D --> E{"Credential matches owner, ACTIVE?"}
    E -- "No" --> R["401 / reject authentication"]
    E -- "Yes" --> F["Build canonical request: method, URI, query, headers, body"]
    F --> G{"Valid HMAC?"}
    G -- "No" --> R
    G -- "Yes" --> H{"Signed timestamp within window?"}
    H -- "No" --> R
    H -- "Yes" --> I{"Atomic claim of signed nonce succeeded?"}
    I -- "No" --> R
    I -- "Yes" --> J["Verified principal from credential"]
    J --> K{"Authorization: scope + resource per query?"}
    K -- "No" --> Z["403 Forbidden"]
    K -- "Yes" --> L["Idempotency + business processing"]
```

Four non-negotiable points:

**1. Credential lookup is not authentication.** The `X-Client-Id` and `X-Key-Id` headers self-asserted by the caller only serve to select the **trusted credential record**. The verifier must verify the tag using the secret belonging to the right client, environment, algorithm, key ID, and state. Only after valid HMAC verification and replay checks should the principal be constructed from the verified credential.

**2. Timestamp and nonce must be included in the HMAC input.** The timestamp bounds the time window, e.g., the server allows ±300 seconds of skew. The nonce must be **atomically** claimed in a per-client shared store with a TTL long enough to cover the window during which the request can still be accepted. Claim the nonce only after the HMAC is verified so an attacker without the secret cannot burn valid nonces. On nonce store errors for sensitive endpoints, fail closed.

**3. Compromised secrets must be revoked.** An attacker possessing the secret can construct a new canonical query, timestamp, nonce, and HMAC; anti-replay only stops replaying old requests, not new requests signed with a leaked secret. Revoke the key ID, issue a new secret, and synchronize key state to gateways/replicas.

**4. HMAC is not authorization.** Even if `merchant-42` has a valid HMAC for `GET /v1/transfers?owner=merchant-73`, the server must still check whether the principal is authorized to view `merchant-73`'s transactions. Never use caller-signed `role=admin` or `owner=...` parameters to escalate privileges. Depending on policy, an authenticated but unauthorized principal receives `403 Forbidden` or an appropriate resource-hiding response.

## 10. Proxy/Gateway and Parser Consistency

An API gateway may transform a query:

```text
Client sends:
GET /v1/transfers?page=2&status=pending

Gateway forwards:
GET /v1/transfers?status=pending&page=2

CanonicalQueryV1 of both:
query-present:page=2&status=pending
```

**Under the canonical parsed-query contract**, reordering two parameters alone is safe if the business logic genuinely treats both requests as equivalent. However, not all transformations are safe.

| Transformation between client and verifier | Risk | Mitigation |
| --- | --- | --- |
| Reordering unique parameters | Usually changes only the raw string; canonical sort preserves output | Test vectors proving identical canonical bytes |
| `%2f` to `%2F` | Different raw bytes but same decoded byte | Canonical encoder uses uppercase hex |
| `%2B` to raw `+` | May cause form parsers to treat it as a space | V1 **rejects raw `+`**; do not trust ambiguous transforms |
| `%20` to raw space | Violates contract syntax, may break parsing | Reject; do not guess |
| Adding `x=1` alongside `%78=2` | Duplicate after decoding; parsers may pick first/last | Reject decoded duplicate names |
| Stripping empty value `flag=` | Input changes schema semantics | Forbid silent transforms |
| Injecting default value `limit=20` | Client signed without field; backend receives extra field | Have a trusted default contract or reject discrepancies |
| Changing name case like `Owner` → `owner` | V1 is case-sensitive; changes canonical input | Do not alter case unless specified by contract |
| Double decoding `%252F` into `/` | Resource/ACL may interpret differently | Decode exactly once; validate across layers |
| Rebuilding query from a parameter map | May lose duplicates, encoding, or null/empty | Parse/verify early at ingress; do not rebuild from a map |
| Rewriting path or authority | Different signature input, may alter routing | Verify before rewrite or pass a trusted representation |
| HTTP/1.1 → HTTP/2 | Request target/header representation differs | Extract semantic components per contract; do not sign raw framing |

### Where to Verify HMAC

There are two valid approaches:

1. **Verify at the gateway before any behavior-affecting transform.** The gateway constructs the canonical request, checks HMAC/timestamp/nonce, and forwards the verified principal over a trusted internal channel to the backend. Strip/overwrite any caller-supplied `X-Verified-Client`, authenticate the workload/channel, and prevent direct backend access bypassing the gateway.
2. **Verify at the service.** The gateway must preserve sufficient raw HTTP components or supply a **source-authenticated, tamper-resistant** representation, ensuring the verifier and business logic use identical parameter semantics. Never trust `X-Original-URI` or `X-Forwarded-*` self-asserted by the caller.

Do not let both the gateway and the service **claim the same nonce** as two separate requests; designate one layer to own replay state or use an independent internal authentication protocol.

**TLS** protects confidentiality/integrity in transit up to the TLS termination point. HMAC protects the components included in the canonical request; it does not encrypt the URL, query, or body. Queries containing sensitive data can appear in logs, browser histories, or referrers. Therefore, avoid placing secrets or sensitive personal data in query parameters when safer alternatives exist, and do not log full signed requests along with their tags in production.

## 11. Test Vectors and Hands-On Practice

### 11.1. Test Vectors Must Pin "Canonical Bytes"

Do not just test `sign(...)` followed by `verify(...)` using the same class, because both functions could share the same bug and the test would still pass. Prepare **independent vectors** containing the raw query, expected canonical marker, exact canonical bytes (hex), a test secret, and the expected HMAC tag computed by another implementation.

Illustrative vector template:

```yaml
contract: HTTP-HMAC-QPARAM-V1
rawQuery: "status=pending&page=2&limit=20"
expectedCanonicalMarker: "query-present:limit=20&page=2&status=pending"
method: GET
rawPath: /v1/transfers
authority: api.example.test
accept: application/json
clientId: merchant-42
keyId: key-2026-11
timestamp: "1790000000"
nonce: nQ4a0YQe1JdV6BhK
bodyUtf8: ""
expected:
  bodySha256Hex: <calculate-with-independent-tool>
  fullCanonicalBytesHex: <calculate-with-independent-tool>
  hmacSha256Base64url: <calculate-with-test-key-only>
```

The `expected` values in angle brackets **have not been computed yet**, so this is a template to fill in rather than a finished vector. Never use production secrets or keys to generate test vectors.

### 11.2. Query Parameter Test Matrix

| Test | Request/query | Expected result |
| --- | --- | --- |
| T1. Baseline | `status=pending&page=2&limit=20` | Canonical = `limit=20&page=2&status=pending` |
| T2. Reordered | `limit=20&status=pending&page=2` | Canonical **identical to T1** |
| T3. Value altered after signing | `limit=20` → `limit=200`, keeping old HMAC | HMAC mismatch |
| T4. Name altered after signing | `status` → `state`, keeping old HMAC | HMAC mismatch |
| T5. Percent hex case | `x=%2f` and `x=%2F` | Same canonical `x=%2F` |
| T6. Percent unreserved | `%78=1` and `x=1` (in separate requests) | Same canonical `x=1` |
| T7. Literal plus | `math=1%2b2` | Canonical `math=1%2B2` |
| T8. Raw plus | `math=1+2` | Rejected per v1 |
| T9. Whitespace | `q=hello%20world` | Canonical preserves `q=hello%20world` |
| T10. Raw space | `q=hello world` | Rejected per v1 |
| T11. Ampersand in value | `filter=a%26b` | Decoded value `a&b`, canonical `filter=a%26b` |
| T12. Equals sign in value | `filter=a%3Db` | Decoded value `a=b`, canonical `filter=a%3Db` |
| T13. Duplicate raw name | `x=1&x=2` | Rejected |
| T14. Duplicate after decode | `x=1&%78=2` | Rejected |
| T15. Empty value | `filter=` | Accepted at syntax layer; schema may forbid |
| T16. Missing equals | `filter` | Rejected |
| T17. Empty name | `=1` | Rejected |
| T18. Empty segment | `x=1&` or `&x=1` | Rejected |
| T19. Malformed percent escape | `x=%Q0` or `x=%2` | Rejected |
| T20. Invalid UTF-8 | `x=%C3%28` | Rejected by strict decoder |
| T21. Control after decode | `x=%0D%0A` | Rejected |
| T22. Encoded non-ASCII | `city=H%E1%BB%93` | Decoded/encoded properly; canonical `city=H%E1%BB%93` |
| T23. Double encoding | `path=%252F` differs from `path=%2F` | Two distinct canonical values |
| T24. Absent vs. empty query | null vs. `""` | `query-absent:` differs from `query-present:` |
| T25. Too many pairs | 65 parameters | Rejected before HMAC |
| T26. Oversized query | Longer than 4096 characters | Rejected |
| T27. Key rotation | Valid HMAC under a `REVOKED` key ID | Authentication rejected across all replicas |
| T28. Replay | Re-sending the exact signed request with the same nonce | Valid HMAC but nonce already used; rejected |
| T29. Replay race | Two replicas receive the same nonce concurrently | At most one atomic claim succeeds |
| T30. Gateway transform | Reordering query while keeping same canonical semantics | Allowed under v1; still must verify router equivalence |
| T31. Parser inconsistency | Verifier reads first `x`, handler reads last `x` | Blocked by rejecting decoded duplicates |
| T32. Authorization | Valid HMAC for `owner=other-tenant` | Authn passes; authz denies unauthorized resource |
| T33. Modified header | Changing signed `X-Key-Id` or `X-Timestamp` after signing | HMAC mismatch or credential rejected |
| T34. Nonce store outage | Cannot confirm replay state | Sensitive endpoints fail closed |

### 11.3. Scenario A — "Same Logical Query, Different Signature"

A Java client sends `page=2&sort=createdAt`, and a Python client sends `sort=createdAt&page=2`. Both use the same secret, method, URI, and body, yet compute different HMACs.

**Analysis:** If **raw-query signing** is used, different order produces different input; that is the expected outcome under a raw contract. If `HTTP-HMAC-QPARAM-V1` from this lesson is used, both must sort canonical pairs into `page=2&sort=createdAt` before signing; if they still differ, compare expected canonical byte hex, newlines, charset, and encoding.

### 11.4. Scenario B — "Query Signed, Yet Limit Still Exceeded"

A request contains `limit=10&limit=10000`. The verifier selects the first value to check the limit, while the handler takes the last value.

**Analysis:** A valid signature over a raw string does not prove both layers use the same value. You must reject **duplicate decoded names**, unify the parser, and pass only validated data to business logic.

### 11.5. Scenario C — "`%252F` Becomes a Slash"

The gateway verifies `file=%252Fsecret` as the literal value `%2Fsecret`. The backend decodes it a second time and uses `/secret` to select a resource.

**Analysis:** The two layers interpret the value differently. Decoding must happen **exactly once** at the canonicalization boundary, with a defined data schema and a ban on downstream double decoding. An HMAC over canonical values does not fix an internal parser bug.

### 11.6. Scenario D — "Same Secret, Different Owner Requested"

Client `merchant-42` successfully signs `GET /v1/transfers?owner=merchant-73` with a fresh nonce. The backend only checks the HMAC and returns all transactions for `merchant-73`.

**Analysis:** This is **missing authorization**, not a query canonicalization bug. The HMAC authenticates `merchant-42`'s credential; the backend must check access rights to `merchant-73`'s data against the verified principal.

### 11.7. Scenario E — "Can We Just Try Multiple Canonicalizations?"

The system sequentially checks HMAC against the raw query, the sorted query, and the form-decoded query, accepting if any one matches.

**Analysis:** This is an **unsafe and hard-to-audit** design: a single request can have multiple valid interpretations, increasing the risk of parser disagreement and downgrade attacks. Each protocol version/credential must be bound to **a single canonicalization contract**; fix incompatible clients instead of relaxing the verifier with guesswork.

## 12. Query Parameter Canonicalization Design Checklist

- [ ] Distinguish raw query, raw pair, decoded name/value, and canonical name/value; explicitly choose between raw signing and parsed canonical signing.
- [ ] Document the contract version, where the raw query is obtained, and exact rules for `&`, `=`, empty values, and absent/empty queries.
- [ ] Decode percent-encoding exactly once with strict UTF-8; do not use form decoding with implicit `+` handling unless specified by the contract.
- [ ] Define percent-encoding policies for reserved characters, plus signs, spaces, Unicode, and hex case.
- [ ] Check for **duplicate names after decoding** to prevent parameter pollution and parser disagreement; ensure the handler uses the exact validated data.
- [ ] Pin the sort order and encode to ASCII/UTF-8 canonical bytes; never fall back to trying multiple canonicalizations.
- [ ] Enforce bounds on query length, parameter count, name/value size, and per-endpoint schema.
- [ ] Include the canonical query in the signature input alongside method, path, authority if needed, signed headers, and body hash.
- [ ] Have the server select the secret via `clientId + keyId` in a trusted credential store, verifying algorithm, key status, and revocation.
- [ ] Sign timestamp/nonce; perform atomic nonce claim **after valid HMAC**, shared across instances; support key rotation/revocation.
- [ ] Test gateway/proxy reordering, percent decode/re-encode, double decoding, path rewrites, forwarded headers, and HTTP protocol conversion.
- [ ] Construct the verified principal only after authn; perform independent authorization by owner/resource/action without trusting self-asserted roles/owners in the query.
- [ ] Never log shared secrets or sensitive query data; use TLS and byte-level test vectors computed independently across implementations.

**Conclusion:** *Query parameter canonicalization* is not merely "sorting parameter names." It is **a syntactic and semantic contract**: parse once, decode UTF-8 strictly, handle duplicates/empties/encoding explicitly, encode into a unique representation, and sign **the exact same canonical bytes** on both client and server. When the contract holds consistently across proxies/gateways, HMAC can protect business choices carried in the query; timestamp/nonce, key rotation, and authorization continue to protect against risks outside the signing operation itself.
