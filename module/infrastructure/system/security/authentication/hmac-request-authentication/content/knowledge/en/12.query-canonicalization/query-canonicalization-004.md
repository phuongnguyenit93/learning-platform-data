# Encode Value: Consistently Encoding Query Values When Signing HTTP Requests with HMAC

## 1. Why Does Value Encoding Determine the HMAC Signature?

A **query value** is the value part of a URL parameter pair; for example, `q=C%2B%2B%20API` has name `q` and logical value `C++ API`. When authenticating HTTP requests with HMAC, the client and server must compute the MAC over **the exact same sequence of bytes**. If the two sides represent query values differently, the same secret and the same business request can still produce different signatures.

The **Encode value** lesson belongs to the **Query canonicalization** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module teaches how to design HTTP request authentication using a **shared secret** and a **canonical request** containing the method, URI, headers, or body per a contract; verifying signatures, preventing replays with timestamps/nonces, managing key rotation, testing proxies/gateways, and distinguishing **authentication** from **authorization**. In this lesson, the focus is determining **how to convert a query value from its logical form into a deterministically signable byte form**.

For example, a search application needs to call:

```text
GET /v1/search?q=C%2B%2B%20API&tag=a%2Fb&limit=20
```

From the user's perspective:

- `q` is the string `C++ API`, where the `+` signs are **literal plus signs**.
- `tag` is the string `a/b`, where the `/` is **part of the parameter's value**, not a path separator.
- `limit` is the string `20`.

If the client encodes spaces as `%20` while the server uses a form-style parser that treats `+` as space, or if a gateway decodes `%2F` and re-encodes it under different rules, HMAC verification can fail. More dangerously, if the authentication filter signs one query while the handler processes a re-interpreted query, a valid signature **is no longer bound to the actual behavior**.

**Security goal:** the client builds the canonical query, the server reconstructs or verifies the exact canonical query **from the received request**, and the router/handler uses the exact verified set of values. Never simply compare a client-declared query string while ignoring the actual URL.

## 2. Where Does Encode Value Fit in Canonicalization?

Signature generation typically includes:

```mermaid
flowchart TD
    A["Logical value: q = C++ API"] --> B["Validate syntax, Unicode NFC, and limits"]
    B --> C["UTF-8: convert value to bytes"]
    C --> D["Percent-encode every byte outside unreserved set"]
    D --> E["q=C%2B%2B%20API"]
    E --> F["Canonicalize full query: names, order, duplicates"]
    F --> G["Canonical request: method + path + query + headers + body digest"]
    G --> H["HMAC-SHA256 over UTF-8 canonical request"]
```

**Encode value** is one step in this chain, not the entirety of canonicalization. You must also specify:

1. Which rule **encodes parameter names**?
2. How do **missing values and empty values** differ?
3. Are **duplicate parameter names** allowed, sorted, or rejected?
4. Is **pair ordering** based on encoded names, encoded values, or request arrival order?
5. **Where does the server obtain the raw query**, and does any layer decode or reorder it before verification?

Changing even a small rule in these steps usually alters the canonical bytes, so an explicit **signature version** is required. Never treat switching away from `URLEncoder` as a harmless implementation detail if clients are already deployed.

## 3. Value Encoding Contract: UTF-8 and RFC 3986-Style Percent-Encoding

For this lesson's example, we select **an illustrative character profile** based on the *unreserved* set of RFC 3986:

```text
ALPHA / DIGIT / "-" / "." / "_" / "~"
```

For each logical value:

1. The input value must be a valid Unicode string in **NFC**. This lesson chooses to **reject non-NFC values** rather than having the server silently rewrite data after verification. NFC is **a decision of this contract**, not a universal obligation for all URLs.
2. Convert the Unicode string to **UTF-8 bytes** using an encoder that reports errors on invalid surrogates; do not use the platform default charset.
3. Each ASCII byte in the unreserved set is written **as-is as a single character**.
4. Every other byte is written as `%HH`, where `HH` are **two uppercase hex digits**. For example, space byte `0x20` becomes `%20`, and plus byte `0x2B` becomes `%2B`.
5. Do not quote, trim, lowercase, or further decode after this step. If control-character checks, length limits, or per-parameter schemas are needed, enforce them explicitly before placing the value into the canonical request.

Under this rule, the `+` character is **not** used to represent a space. `+` is encoded as `%2B`, while space becomes `%20`.

| Logical value | UTF-8/meaning | Encoded value per contract |
| --- | --- | --- |
| `hello world` | Space `0x20`. | `hello%20world` |
| `C++ API` | Two plus signs `+` and one space. | `C%2B%2B%20API` |
| `a/b` | Slash is byte `0x2F`. | `a%2Fb` |
| `a=b&c` | `=` and `&` act as query delimiters unless encoded. | `a%3Db%26c` |
| `a?b#c` | `?` and `#` are reserved characters. | `a%3Fb%23c` |
| `x%2Fy` | Logical string contains **a percent sign** and the characters `2F`. | `x%252Fy` |
| `a~b_c-d.e` | Unreserved only. | `a~b_c-d.e` |
| `cà phê` | Unicode encoded via UTF-8. | `c%C3%A0%20ph%C3%AA` |
| `🧪` | 4-byte UTF-8 `F0 9F A7 AA`. | `%F0%9F%A7%AA` |
| Empty string `""` | Zero bytes. | Empty string after `=`, if schema permits. |

**Do not treat `%XX` inside a logical string as already encoded.** If the real value is `a/b`, the encoder produces `a%2Fb`; if the real value is the six characters `a%2Fb`, the encoder produces `a%252Fb`. This is a meaningful distinction: two logical values must never be ambiguous.

### Distinguishing Percent-Encoding from `application/x-www-form-urlencoded`

In Java, `java.net.URLEncoder` has a misleading name: it is designed for **HTML form encoding**, not as a general RFC 3986 encoder for all URI components.

```java
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

System.out.println(URLEncoder.encode("C++ API", StandardCharsets.UTF_8));
// C%2B%2B+API
```

The value `C%2B%2B+API` may be valid under **form-encoding rules**, but it is **incorrect** under this lesson's contract, which requires `C%2B%2B%20API`. Likewise, `URLDecoder` interprets `+` as a space when form-decoding; do not use it directly to parse raw queries for this profile.

**There is no single right encoding for every protocol:** an application can choose form encoding if both client and server explicitly agree and sign that exact format. The security requirement is **never mixing multiple rule sets within the same signature version**.

## 4. Unicode, Empty Values, and Ambiguous Edge Cases

### Unicode NFC and Invalid Encodings

Two strings can look identical while containing different code points. For instance, `é` can be a single code point or `e` plus a combining acute accent. If raw UTF-8 is signed, the two spellings yield different bytes; if one side silently applies NFC while the other does not, requests easily hit signature mismatches.

The illustrative contract in this lesson **mandates NFC** on both request creation and verification. The client must prepare NFC values **before signing**, and the server verifies the value is NFC after strict UTF-8 decoding before verifying the signature. Do not carelessly call `String.getBytes(UTF_8)` on strings with invalid surrogates, since by default it can substitute invalid characters; strict encoders/decoders must **reject** malformed input.

### Missing, Empty, and Null

Three raw query forms can be interpreted differently by different frameworks:

```text
?q
?q=
?               # no q pair
```

This lesson's sample contract requires every query pair to have **exactly one unencoded `=`** separating key and value:

- `q` is rejected because it **has no `=`**.
- `q=` is **a present `q` pair with an empty value**; accepted only if the endpoint schema allows it.
- Absent `q` is **a missing parameter**, not synonymous with `q=`.
- `q=null` is a four-character string `null`, not a Java null value.

In the illustrative search endpoint in the next section, `q` is required to be **non-empty**, unlike a general encoding rule that can encode empty values. This distinction must be validated **before HMAC** or at the validation layer over the verified data.

### Delimiters Inside Values

The value `a=b&c` must be encoded as `a%3Db%26c`. If a client concatenates raw values into the URL:

```text
?filter=a=b&c
```

a parser may treat it as multiple parameters or parse `filter` as `a=b`. The issue is not only an invalid signature, but that **the parser can receive a query structure different from the intended one**. Therefore, encode **each name and each value first**, then assemble `name=value` and join pairs with `&`.

## 5. Illustrative Canonical Query: Encode First, Sort After

Suppose endpoint `GET /v1/search` permits exactly three **single-valued** parameters:

```text
limit = "20"
q     = "C++ API"
tag   = "a/b"
```

Contract `hmac-query-v1` establishes these rules:

1. **Exactly three names** `limit`, `q`, `tag`; no out-of-schema parameters or duplicate names.
2. Each name and value is **individually encoded using UTF-8 + percent-encoding** as described. Both names and values must be NFC; in this example, the names use only ASCII unreserved characters.
3. Form each `encodedName=encodedValue` pair. Sort pairs **by `encodedName` in ascending ASCII order**; since names are unique, no sorting rule for repeated values is needed.
4. Join pairs with `&`, without adding `?` to the canonical query string itself. `?` is used only when joining the query to the path in the URL.
5. The server requires the **received raw query to exactly equal the reconstructed canonical string**. Forms that are valid HTTP but non-canonical—such as different order, `+`, lowercase hex in `%xx`, or percent-encoded unreserved characters—are rejected.
6. The business values passed to the handler are the **validated decoded values**. Never decode them again in controllers, mappers, or database adapters.

Result:

```text
limit=20&q=C%2B%2B%20API&tag=a%2Fb
```

Outgoing request:

```http
GET /v1/search?limit=20&q=C%2B%2B%20API&tag=a%2Fb HTTP/1.1
Host: api.example.test
Accept: application/json
```

**Order matters:** in a different contract allowing multiple values with the same name, you must additionally publish rules for duplicates and value order, or specify order as semantically meaningful. **Never silently collapse repeated parameters into `Map<String,String>`** if the API must distinguish `tag=a&tag=b` from `tag=b&tag=a`. The sample contract chooses **rejecting duplicates**, which is safer and easier to test.

### Why Require a Strict Canonical Raw Query Instead of Accepting All Equivalent Spellings?

For instance, the same logical value `C++ API` can be sent as several strings depending on the parser:

```text
q=C%2B%2B%20API   # canonical per contract
q=C%2b%2b%20API   # different hex escape casing
q=C%2B%2B+API     # form encoding using + for space
q=C%2B%2B%20%41PI # percent-encoding A even though A is unreserved
```

If the verifier silently normalizes all forms to one string, yet a gateway or downstream application decodes them inconsistently, **signature wrapping/canonicalization confusion** can occur. Requiring the raw query to match a single canonical form shrinks the ambiguity surface. This is **a protocol choice**, not a mandatory requirement for all HMAC solutions; if accepting multiple input spellings, you must prove that **the parser, verifier, and handler interpret them identically** and test across gateways.

## 6. Java 17+: Value Encoding, Strict Decoding, and Canonical Query Construction

The following Java code focuses on **Encode value**, while providing enough context to trace *decoded value → canonical query → raw query received → decoded value*. The profile's security decisions:

- UTF-8 **reports errors** on malformed Unicode/bytes instead of silently substituting `U+FFFD`.
- Unicode must be **NFC**, free of ISO control characters, and within length bounds.
- Unreserved ASCII stays as-is; all other bytes become **uppercase** `%HH`.
- The parser permits only raw unreserved characters or `%HH`, rejecting raw `+`, `/`, spaces, `#`, non-ASCII characters, or unencoded `=` inside values.
- The raw query must **match verbatim** the query canonicalized from decoded pairs. Duplicate names are rejected.

```java
import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class CanonicalQueryValueDemo {
    private static final char[] HEX = "0123456789ABCDEF".toCharArray();
    private static final Set<String> REQUIRED_KEYS =
            Set.of("limit", "q", "tag");

    private static boolean unreserved(int b) {
        return (b >= 'A' && b <= 'Z')
                || (b >= 'a' && b <= 'z')
                || (b >= '0' && b <= '9')
                || b == '-' || b == '.' || b == '_' || b == '~';
    }

    private static void validateDecoded(String value) {
        if (value == null || !Normalizer.isNormalized(
                value, Normalizer.Form.NFC)) {
            throw new IllegalArgumentException("Value must be NFC");
        }
        if (value.codePointCount(0, value.length()) > 256) {
            throw new IllegalArgumentException("Value too long");
        }
        for (int i = 0; i < value.length();) {
            int cp = value.codePointAt(i);
            if (Character.isISOControl(cp)) {
                throw new IllegalArgumentException("Control character");
            }
            i += Character.charCount(cp);
        }
    }

    // Use strict UTF-8: invalid surrogates must not be silently replaced.
    private static byte[] strictUtf8(String value)
            throws CharacterCodingException {
        ByteBuffer buffer = StandardCharsets.UTF_8.newEncoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .encode(CharBuffer.wrap(value));
        byte[] bytes = new byte[buffer.remaining()];
        buffer.get(bytes);
        return bytes;
    }

    public static String encodeValue(String decoded)
            throws CharacterCodingException {
        validateDecoded(decoded);
        byte[] bytes = strictUtf8(decoded);
        StringBuilder encoded = new StringBuilder(bytes.length * 3);
        for (byte raw : bytes) {
            int b = raw & 0xFF; // Java byte is signed: mask to 0..255.
            if (unreserved(b)) {
                encoded.append((char) b);
            } else {
                encoded.append('%');
                encoded.append(HEX[b >>> 4]);
                encoded.append(HEX[b & 0x0F]);
            }
        }
        return encoded.toString();
    }

    private static int nibble(char c) {
        if (c >= '0' && c <= '9') return c - '0';
        if (c >= 'A' && c <= 'F') return c - 'A' + 10;
        if (c >= 'a' && c <= 'f') return c - 'a' + 10;
        return -1;
    }

    public static String decodeValue(String raw)
            throws CharacterCodingException {
        if (raw == null) throw new IllegalArgumentException("Null raw");
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        for (int i = 0; i < raw.length(); i++) {
            char c = raw.charAt(i);
            if (c == '%') {
                if (i + 2 >= raw.length()) {
                    throw new IllegalArgumentException("Incomplete %XX");
                }
                int high = nibble(raw.charAt(i + 1));
                int low = nibble(raw.charAt(i + 2));
                if (high < 0 || low < 0) {
                    throw new IllegalArgumentException("Bad %XX");
                }
                bytes.write((high << 4) | low);
                i += 2;
            } else if (c < 128 && unreserved(c)) {
                bytes.write((int) c);
            } else {
                // Raw '+', '/', '&', '=', '#', space, and Unicode are rejected.
                throw new IllegalArgumentException("Noncanonical raw byte");
            }
        }

        String decoded = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(bytes.toByteArray()))
                .toString();
        validateDecoded(decoded);
        return decoded;
    }

    private static void validateQuerySchema(Map<String, String> values) {
        if (!values.keySet().equals(REQUIRED_KEYS)) {
            throw new IllegalArgumentException("Wrong query parameters");
        }
        String limit = values.get("limit");
        if (!limit.matches("[1-9][0-9]{0,2}")
                || Integer.parseInt(limit) > 100
                || values.get("q").isEmpty()
                || values.get("tag").isEmpty()) {
            throw new IllegalArgumentException("Invalid parameter value");
        }
    }

    public static String canonicalQuery(Map<String, String> values)
            throws CharacterCodingException {
        validateQuerySchema(values);
        List<String> pairs = new ArrayList<>();
        for (Map.Entry<String, String> entry : values.entrySet()) {
            pairs.add(encodeValue(entry.getKey())
                    + "=" + encodeValue(entry.getValue()));
        }
        // Names are unique; sort by encoded name (all ASCII).
        Collections.sort(pairs);
        return String.join("&", pairs);
    }

    public static Map<String, String> parseCanonicalQuery(String rawQuery)
            throws CharacterCodingException {
        if (rawQuery == null || rawQuery.isEmpty()
                || rawQuery.length() > 4096) {
            throw new IllegalArgumentException("Missing/oversized query");
        }
        String[] parts = rawQuery.split("&", -1);
        if (parts.length != REQUIRED_KEYS.size()) {
            throw new IllegalArgumentException("Wrong pair count");
        }
        Map<String, String> parsed = new HashMap<>();
        for (String pair : parts) {
            int equals = pair.indexOf('=');
            if (equals <= 0 || pair.indexOf('=', equals + 1) >= 0) {
                throw new IllegalArgumentException("Invalid key=value");
            }
            String name = decodeValue(pair.substring(0, equals));
            String value = decodeValue(pair.substring(equals + 1));
            if (parsed.putIfAbsent(name, value) != null) {
                throw new IllegalArgumentException("Duplicate parameter");
            }
        }
        validateQuerySchema(parsed);
        if (!rawQuery.equals(canonicalQuery(parsed))) {
            throw new IllegalArgumentException("Query not canonical");
        }
        return Map.copyOf(parsed);
    }

    public static void main(String[] args) throws Exception {
        Map<String, String> values = Map.of(
                "q", "C++ API", "tag", "a/b", "limit", "20");
        String canonical = canonicalQuery(values);
        System.out.println(canonical);
        // limit=20&q=C%2B%2B%20API&tag=a%2Fb

        Map<String, String> received = parseCanonicalQuery(canonical);
        System.out.println(received.get("q"));   // C++ API
        System.out.println(received.get("tag")); // a/b

        System.out.println(encodeValue("hello world")); // hello%20world
        System.out.println(encodeValue("x%2Fy"));       // x%252Fy
        System.out.println(encodeValue("🧪"));          // %F0%9F%A7%AA

        try {
            parseCanonicalQuery(
                    "q=C%2B%2B+API&tag=a%2Fb&limit=20");
            throw new AssertionError("Must reject noncanonical query");
        } catch (IllegalArgumentException expected) {
            System.out.println("Rejected raw plus/unsorted query");
        }
    }
}
```

**Notes on the sample code:**

- `encodeValue` works for **either names or values** because the contract chose identical percent-encoding for both; per-parameter business validation lives in `validateQuerySchema`.
- `decodeValue` accepts both lowercase and uppercase hex so it can parse, yet **the raw query is rejected** if it differs from the string obtained after re-encoding with uppercase hex. Thus `%2f` and `%2F` decode identically, but only `%2F` is canonical.
- `%61` decodes to `a`, and re-encoding an unreserved character produces `a`; raw `%61` is rejected.
- `%252F` decodes **once** to the logical string `%2F`; the handler must use that exact string and **must not decode it further** to `/`.
- `Map<String,String>` is suitable only because the schema **forbids duplicate names**. If the API permits lists/multi-values, a different data structure and canonicalizer are needed so elements are never silently lost.
- This code illustrates **query canonicalization**, not yet the HTTP parser, HMAC verifier, key store, replay protection, authorization, or overall request limits. In production, those parts must be connected across a trusted boundary.

### Quick Standalone Encoder Checks

In addition to `main`, test these vectors:

```text
value                  expected encoded
-----------------------------------------------------
"a+b"                  "a%2Bb"
"a b"                  "a%20b"
"a/b"                  "a%2Fb"
"a=b&c"                "a%3Db%26c"
"100%"                 "100%25"
"~._-"                 "~._-"
"cà phê"               "c%C3%A0%20ph%C3%AA"
"🧪"                    "%F0%9F%A7%AA"
```

For non-NFC Unicode, malformed surrogates, or invalid percent-encoded UTF-8 such as `%C3%28`, **you must reject** instead of silently replacing characters or signing a modified string.

## 7. Including the Canonical Query in the HMAC Request Signature

Once the canonical query is built, the client constructs the request target:

```text
method       = GET
origin       = https://api.example.test
rawPath      = /v1/search
rawQuery     = limit=20&q=C%2B%2B%20API&tag=a%2Fb
requestTarget= /v1/search?limit=20&q=C%2B%2B%20API&tag=a%2Fb
```

Example of **the custom-defined `hmac-query-v1` signing contract**:

```http
GET /v1/search?limit=20&q=C%2B%2B%20API&tag=a%2Fb HTTP/1.1
Host: api.example.test
Accept: application/json
X-Key-Id: client-search-2026-11
X-Signature-Version: hmac-query-v1
X-Timestamp: 2026-11-28T02:05:00Z
X-Nonce: wJ0Npw6W_Q7tWbX8Fkp0Sg
X-Signature: <64 lowercase hex characters>
```

The canonical request consists of lines in a fixed order:

```text
HMAC-QUERY-V1
GET
https://api.example.test
/v1/search
limit=20&q=C%2B%2B%20API&tag=a%2Fb
accept:application/json
x-key-id:client-search-2026-11
x-signature-version:hmac-query-v1
x-timestamp:2026-11-28T02:05:00Z
x-nonce:wJ0Npw6W_Q7tWbX8Fkp0Sg
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

This contract requires:

- Lines joined by **LF** (`0A`), the entire canonical message encoded in **UTF-8**, **with no trailing LF**.
- `GET` **has no body**; the last line is the lowercase hex of `SHA-256(empty)`, not the hash of `"{}"` or a newline.
- `Accept` and headers `X-Key-Id`, `X-Signature-Version`, `X-Timestamp`, `X-Nonce`, `X-Signature` must each have **exactly one valid value**; reject duplicate headers or headers containing CR/LF.
- `https://api.example.test` is the **audience confirmed from trusted routing configuration**, not blindly trusting caller-supplied `Host` or `X-Forwarded-Host`.
- `rawPath` must be `/v1/search`; the raw query must match the exact **canonical form** accepted by `parseCanonicalQuery`.
- The key ID must be looked up in a trusted secret store, be active, and be permitted to use `hmac-query-v1` for the target service/tenant.
- Signature is `lowercaseHex(HMAC-SHA256(secretBytes, UTF8(canonical)))`: a full 32-byte MAC, i.e., 64 lowercase hex characters. **Do not include `X-Signature` in the signed message.**

Java 17 MAC computation once `canonicalQuery` is ready:

```java
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

// canonical is the UTF-8 string prepared exactly per the layout above.
// secret is loaded from a secret manager, never transmitted over HTTP.
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(secret, "HmacSHA256"));
String signatureHex = HexFormat.of().formatHex(
        mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8)));
```

On the server, never accept a client-declared `canonical` string and assume the request is protected. Extract the **actually received method, raw path, raw query, signed headers, and body bytes**, run HTTP parser checks, rebuild the canonical bytes per `hmac-query-v1`, compute HMAC from the **server-managed secret**, compare MAC bytes with `MessageDigest.isEqual`, and then validate timestamp, nonce, and authorization.

**Note:** Including timestamp and nonce in the signed message **does not automatically prevent replay**. The timestamp must fall within the acceptance window (e.g., ±5 minutes); the nonce must be stored using an **atomic insert-if-absent** operation on storage shared across instances with a sufficient TTL. Claim the nonce only after the MAC verifies, preventing attackers from exhausting valid nonces with forged requests.

## 8. How Can Proxies/Gateways Alter Query Values?

In real systems, requests may traverse a CDN, load balancer, API gateway, reverse proxy, and servlet/web framework:

```text
Client:
  /v1/search?limit=20&q=C%2B%2B%20API&tag=a%2Fb
          |
          v
Gateway: decodes %XX? sorts parameters? replaces '+'? merges duplicates?
          |
          v
Backend verifier: is rawQuery truly intact or altered?
          |
          v
Handler: uses the exact verified decoded values?
```

Typical pitfalls:

| Transformation | Consequence | Prevention |
| --- | --- | --- |
| Gateway replaces `%20` with `+`. | Raw query violates contract; form parsers can skew semantics. | Do not normalize silently; verify at ingress before rewrite or share an explicit contract. |
| Converts `%2F` to `/`. | Logical value may keep meaning in one layer, but signature bytes change; another layer may parse differently. | Preserve one signed representation and do not re-decode in the handler. |
| Changes `%2b` to `%2B`. | Raw-byte MACs may differ; strict queries may reject the original input spelling. | Standardize hex casing and test across all hops. |
| Sorts `tag=a&tag=b` by value. | May alter semantics of a repeated parameter. | Forbid duplicates or define explicit ordering/array semantics. |
| Drops `q=` or adds empty parameters. | Changes the parameter set and sometimes default logic. | Specify present/absent/empty rules and enforce required schema. |
| Double-decodes `%252F`. | `%2F` on the first pass becomes `/` on the second. | Decode once; forbid post-verification decoding. |
| Decodes invalid UTF-8 to replacement characters. | Can merge two different inputs into the same logical value. | Use an error-reporting strict UTF-8 decoder; reject malformed bytes. |
| Framework parses query into `Map` and drops duplicates. | Validator sees one value while handler may see another. | Parse consistently once; reject duplicates or represent lists per contract. |
| CDN caches responses under differently normalized queries. | Cache key may no longer be bound to the caller or authorized content. | For private data, prevent auth cache bypass; consider `Cache-Control: no-store`. |

If the gateway has **already** altered the query before the backend verifies it, the backend may lack the exact data to reproduce the original signature. Two common architectures:

1. **Gateway verifies HMAC at ingress**, prior to any canonical-affecting rewrite, and passes the caller identity, route, and verified fields over a protected channel to the backend. The backend must block direct access and forged headers.
2. **Backend verifies against a logical canonical query** constructed identically by gateway and backend per the contract. When original URI metadata is needed, the gateway must strip caller-supplied headers and set fresh metadata over a trusted channel; the backend must never trust `X-Original-URI` from public clients.

The solution is never to **remove the query from the signature** to avoid mismatches. Queries carry filters, cursors, account IDs, or transaction values that dictate API behavior. Fix the verification boundary and canonical contract instead.

## 9. Implementation Mistakes to Avoid

### Mistake 1 — Encoding the Entire Query String as One Value

```text
Wrong:
  encode("q=C++ API&tag=a/b")
  => q%3DC%2B%2B%20API%26tag%3Da%2Fb

Right:
  encode("q") + "=" + encode("C++ API")
    + "&" + encode("tag") + "=" + encode("a/b")
  => q=C%2B%2B%20API&tag=a%2Fb
```

Encode **each component**, not a full string already containing syntax delimiters.

### Mistake 2 — Encoding Twice

```text
logical value = "a/b"
1st encode => a%2Fb
2nd encode => a%252Fb   # logical value has changed
```

`encodeValue` expects a **decoded logical value**. Never call it again on an already-encoded string assuming the value stays unchanged.

### Mistake 3 — Using a Parser That Does Not Match the Contract

`URLDecoder.decode("C++ API", UTF_8)` treats `+` as a space per form encoding. In this contract, raw `+` must be rejected; a logical plus sign must be sent solely as `%2B`.

### Mistake 4 — Dropping Duplicate Fields or Arbitrarily Picking First/Last

```text
?role=user&role=admin
```

If the verifier computes the signature based on `role=user` while the application picks `role=admin`, the HMAC does not protect the actual behavior. **Reject duplicates**, or use a canonical schema supporting value lists with identical parsing across every layer.

### Mistake 5 — Using Unchecked Values as Authority/Routing

A canonical query does not let the client choose the target service freely. If `Host`/audience, path, version, or key scope are unbound, a request with a valid query MAC can still reach the wrong service. Sign/bind **method, path, audience, signed headers, and body digest** per the contract, not only the query.

## 10. Encode Value Test Matrix

A **golden fixtures** suite should include logical values, encoded values, canonical raw queries, canonical UTF-8 request bytes, a test secret, and the expected MAC, shared across client, gateway, server, and handler.

| Scenario | Expected outcome |
| --- | --- |
| `C++ API` | `C%2B%2B%20API` |
| `hello world` | `hello%20world`, never `hello+world`. |
| `a/b` | `a%2Fb`; raw `/` is disallowed in values per profile. |
| `x%2Fy` as **logical value** | `x%252Fy`; must not be misdecoded into `x/y`. |
| `a=b&c` | `a%3Db%26c`; must not change the query pair count. |
| Value with Vietnamese Unicode or emoji | Percent-encoded UTF-8 bytes, uppercase hex, strict decoding. |
| Invalid UTF-8 byte sequence `%C3%28` | Reject; do not replace with `U+FFFD`. |
| Non-NFC Unicode | Reject per this lesson's contract. |
| Raw `+`, space, `/`, `#`, `&`, or extra `=` in value | Reject non-canonical raw input. |
| `%2f`, `%61`, or `%20%41` | Reject because the raw query is not canonical after round-trip. |
| `q` missing `=`, empty `q=`, or missing `q` | Reject per illustrative endpoint schema. |
| `q=a&q=b` or `limit=20&limit=30` | Reject duplicates; do not pick a value based on framework order. |
| `q=C%2B%2B%20API&tag=a%2Fb&limit=20` | Reject because not in canonical order (even though individual values are valid). |
| `limit=20&q=C%2B%2B%20API&tag=a%2Fb` | Canonical query accepted; proceed to HMAC, replay, and authorization. |
| Change one encoded value byte while keeping old signature | MAC mismatch or parser rejection. |
| Timestamp outside window or nonce already claimed | Signature may be valid, but replay protection rejects. |
| Revoked Key ID, wrong version, or caller lacks permission | Reject per key policy/authorization despite valid query and MAC. |
| Gateway reorders/decodes/re-encodes query | Cross-proxy fixture detects mismatches or inconsistent semantics. |

### Exercises

1. Use `CanonicalQueryValueDemo` to encode `C++ API`, `a/b`, `100%`, `cà phê`, and `🧪`; write down every UTF-8 byte and corresponding `%HH`.
2. Given raw query `q=C%2B%2B+API`, identify **which character** violates the contract and explain why `URLDecoder` must not be used to "auto-fix" it.
3. Test `q=a%252Fb` and decode **once**; check how the logical value differs from `q=a%2Fb`.
4. Add `tag=b` to the sample query and explain why the parser rejects it before computing HMAC.
5. Compare canonical bytes and signatures of two requests differing only by `%2F` vs. `%2f`. Under the strict profile, which request is accepted?
6. Run the fixture through a gateway configured to sort queries or decode percent-encoding; observe the raw query at ingress, verifier, and handler.
7. Replay a valid HMAC request twice with the same nonce; explain why **correct Encode value** and **a valid MAC** still do not guarantee freshness or access rights.

## 11. Implementation Checklist

- [ ] Maintain a signature version specifying exact **UTF-8, unreserved set, uppercase `%HH`, `%20` for space, and `+` handling**.
- [ ] Encode only individual **logical names/values**, never an already-joined query; never double-encode already percent-encoded strings.
- [ ] Specify Unicode normalization, malformed UTF-8 handling, control characters, and value size/length limits.
- [ ] Distinguish missing parameters, parameters with empty values, and the string `"null"`; define duplicate/array semantics or reject.
- [ ] Sort pairs using a fixed rule after encoding, independent of `Map`, parser, or library ordering.
- [ ] Have the verifier use only the **actually received raw query**, strict decoding, and re-encoding; reject non-canonical raw queries rather than silently fixing them.
- [ ] Ensure the handler uses **the exact verified decoded values**, never re-decoding or picking a different duplicate value.
- [ ] Sign/bind method, path, query, audience, signed headers, and body/digest; look up secrets/key scope reliably on the server.
- [ ] Allowlist algorithm/canonicalizer selection by signature version; never fall back on MAC failure, and maintain clear key rotation/sunset procedures.
- [ ] Include timestamp/nonce in the signature and enforce replay protection with a shared atomic nonce store.
- [ ] Test proxies/gateways/CDNs, query rewrites, encodings, HTTP versions, golden fixtures, and authorization.
- [ ] Continue using HTTPS/TLS with server verification; HMAC neither encrypts requests nor replaces access control.

**Point to remember:** Safe *Encode value* in HMAC HTTP requests is not just "turning spaces into `%20`." It is **a unique byte-representation rule for every query value**, applied prior to assembling/sorting the query and verified by the server against the actually received URL. Only when the client, verifier, and handler agree on UTF-8, percent-encoding, Unicode, duplicates, and parameter order does the HMAC signature truly protect request behavior. Timestamp/nonce, key policy, TLS, and authorization remain mandatory independent security layers.
