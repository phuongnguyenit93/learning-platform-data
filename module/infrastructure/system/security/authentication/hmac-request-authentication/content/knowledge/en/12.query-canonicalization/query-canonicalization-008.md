# Valueless Queries in Canonicalization and HMAC Authentication

> **Chapter:** Query canonicalization  
> **Topic:** Valueless queries  
> **Module scope:** HTTP request authentication using HMAC with a shared secret and a canonical request containing the method, URI, headers, or body per a signing contract. This lesson focuses on query parameters without values, unambiguous canonicalization, gateway testing, and the relationship to timestamps/nonces, key rotation, and authorization.

## 1. What Is a Valueless Query?

A URI can contain `name=value` query parameters, as well as forms lacking a value part or having an empty string value:

~~~text
/v1/orders?dryRun          # Has name dryRun, NO "=" sign
/v1/orders?dryRun=         # Has "=", value is empty string
/v1/orders?                # Has "?", 0-character query
/v1/orders                 # No "?", absent query
/v1/orders?note=&dryRun    # Combines empty value and flag
/v1/orders?=x             # Has "=", empty parameter name
~~~

These forms should be named accurately:

- **Valueless parameter / presence-only flag:** `?dryRun`. The parameter appears without `=`; an application may treat the name's presence as Boolean `true`.
- **Empty-value parameter:** `?dryRun=` or `?note=`. Has an equals sign and a **0-character** value string.
- **Empty query:** `/v1/orders?`. The question mark is present, with no parameter pairs.
- **Absent query:** `/v1/orders`. Neither a question mark nor a query component exists in the request target.
- **Empty-name parameter:** `?=x`, blank name; not equivalent to a valueless flag.

**No universal HTTP rule requires `flag` and `flag=` to carry the same business meaning.** RFC 3986 defines URI query structure; using `&` and `=` to parse parameters, and interpreting a valueless name as Boolean, null, or empty string, are **application or framework rules**.

### 1.1. Why Does This Distinction Matter to HMAC?

Consider this request:

~~~http
POST /v1/orders?dryRun HTTP/1.1
Host: api.example.test
X-Client-Id: merchant-17
X-Key-Id: key-2026-11
X-Signature: <hmac-base64url>

{"orderId":"o-123"}
~~~

In the sample business logic, `dryRun` means **validate the order without persisting it**. If a gateway strips `dryRun`, rewrites it to `dryRun=`, or the controller interprets it differently than the verifier, the request could flip from a **dry run** to a **real write operation**.

If HMAC signs only the body and omits the query, an attacker can toggle `dryRun` while the signature stays valid. If HMAC signs the query, yet the verifier treats `dryRun` and `dryRun=` as identical while the business handler distinguishes them, a valid MAC still **fails to guarantee the signed action is the executed action**.

**Core goal:** the sender, verifier, gateway, and business handler must share **the exact same byte definition and exact same semantics** for "valueless."

### 1.2. What Will Learners Be Able to Do After This Lesson?

1. Distinguish `?flag`, `?flag=`, `?`, absent query, and `?=x`.
2. Choose an explicit policy: reject, equate valueless with empty, or keep them distinct.
3. Write a signing contract for Boolean flags, empty strings, duplicate keys, plus signs, UTF-8, and percent-encoding.
4. Generate canonical bytes and use JCA HMAC-SHA-256 to sign/verify HTTP requests.
5. Test parsers and gateways with golden fixtures having independent expected outputs, not merely self-sign/self-verify tests.
6. Explain why timestamp/nonce, key rotation, and authorization lie outside canonical query responsibility.

## 2. Reading the Exact Raw Query Before Parsing

Example URL:

~~~text
https://api.example.test/v1/orders?dryRun&note=#receipt
        authority       path         query     fragment
~~~

- **Path:** `/v1/orders`, selects the resource/route.
- **Raw query:** `dryRun&note=`, the input to the canonicalizer.
- **Fragment:** `receipt`; not transmitted in normal HTTP request targets.
- **Request target (HTTP/1.1 origin-form):** `/v1/orders?dryRun&note=`.
- **HTTP/2/3:** the `:path` pseudo-header normally holds the corresponding path and query.

In Java Servlets, `getRequestURI()` gives the URI path as seen by the container; `getQueryString()` gives the query string without the question mark. **Do not blindly assume these two values match the raw bytes outside a gateway**, as proxies/containers may already have rewritten or normalized them.

### 2.1. A Query String Is Not a `Map<String,String>`

A parser/framework might map:

~~~text
dryRun  -> ("dryRun", null)
dryRun= -> ("dryRun", "")
~~~

or it might turn **both** into empty strings, drop flags, or apply form-urlencoded rules. Signing a query reconstructed from a parameter map can lose whether `=` was present, pair order, encoded names, and duplicate keys.

A clearer typed model:

~~~text
Flag(name="dryRun")           # no "=" sign
Value(name="note", value="")  # has "=" with 0-length value
Value(name="page", value="2")
~~~

Whenever possible, pass the **verifier-validated typed query** to the business handler rather than letting the controller re-parse the raw query with a different parser.

### 2.2. Cases That Must Be Decided Upfront

| Raw target | Classification | Question the contract must answer |
|---|---|---|
| `/v1/orders` | Absent query | Is it permitted? |
| `/v1/orders?` | Empty query | Reject or equate with absent? |
| `/v1/orders?dryRun` | Valueless flag | Does it mean Boolean true? |
| `/v1/orders?dryRun=` | Empty value | Does it mean the same as the flag? |
| `/v1/orders?dryRun=false` | Non-empty value | Are flag-only parameters allowed values? |
| `/v1/orders?note=` | Empty string | Is it accepted? |
| `/v1/orders?=x` | Empty name | Accept or reject? |
| `/v1/orders?dryRun&dryRun=` | Same name in two forms | Does the parser pick first/last or reject? |
| `/v1/orders?dry%52un` | Encoded name | Does it share the meaning of `dryRun`? |

Never guess from a parameter's name that `?token`, `?admin`, or `?delete` should default to true. Parameter types, value domains, and effects must be declared per endpoint.

## 3. Three Strategies for Canonicalizing Valueless Parameters

### 3.1. Strategy A: Reject Valueless Parameters

~~~text
?note=     -> accept
?note      -> reject
?dryRun    -> reject
~~~

The advantage is a simple schema where every parameter contains `=`. The limitation is inability to use presence-only flag syntax. Well suited for APIs accepting only name/value pairs and avoiding multiple interpretations.

### 3.2. Strategy B: Treat Valueless and Empty as Equivalent

~~~text
?flag   -> canonical "flag="
?flag=  -> canonical "flag="
~~~

Safe only if **the business parser truly treats both forms identically in every case**. If the handler treats `?flag` as true while treating `?flag=` as false or absent, two requests with different behaviors can collapse into **the same HMAC input**.

Never choose this strategy just because a library happens to return `""` for both forms.

### 3.3. Strategy C: Preserve the Distinction and Enforce a Schema

~~~text
?dryRun   -> canonical "dryRun"  (flag)
?note=    -> canonical "note="   (empty value)
?dryRun=  -> REJECT if dryRun allows only flag form
?note     -> REJECT if note requires name=value
~~~

**This lesson uses Strategy C** to demonstrate the full "valueless query" problem. It accepts declared flags, allows empty values on designated parameters, and rejects other forms.

| Criterion | Reject valueless | Collapse to empty | Preserve distinction + schema |
|---|---|---|---|
| Supports `?flag` | No | Yes | Yes, when name is allowlisted |
| `?flag` and `?flag=` yield same signature | N/A | Yes | No |
| Requires verifying downstream semantics | Yes | **Crucial** | Yes, via typed schema |
| Complexity | Low | Low | Medium |
| Risk of misinterpreting flags | None | Present | Reduced by rejecting out-of-schema input |

## 4. Formatting Issues to Handle Alongside Valueless Queries

### 4.1. Duplicate Parameters and HTTP Parameter Pollution

~~~text
dryRun&dryRun
dryRun&dryRun=
dryRun&dry%52un
note=&note=hello
~~~

`%52` percent-decodes to `R`, so `dryRun` and `dry%52un` collide on the canonical name. If the gateway takes only the first value while the backend takes the last, an attacker can cause **the verifier and handler to see two different requests**.

The illustrative contract will **reject duplicate canonical names**, even when raw names differ in encoding. For APIs needing multi-values such as `tag=a&tag=b`, define explicit rules covering retention of all values, order/sorting, signing, and business parsing.

### 4.2. Plus Signs and Whitespace

~~~text
note=hello+world
note=hello%20world
note=1%2B2
~~~

In `application/x-www-form-urlencoded`, `+` usually means space. In generic URI queries, `+` can mean a literal plus sign. This lesson's example **rejects raw plus signs**; clients must use `%20` for spaces and `%2B` for literal pluses.

Do not mechanically use `URLEncoder`/`URLDecoder` for an RFC 3986-based canonical query when those APIs apply form semantics. If a partner integration mandates form encoding, follow **the partner contract** instead of forcing this lesson's rule.

### 4.3. Percent-Encoding and Double Decoding

~~~text
dry%52un          -> canonical dryRun
note=%41          -> canonical note=A
note=%2f          -> canonical note=%2F
note=%252F        -> canonical note=%252F
note=caf%C3%A9    -> canonical note=caf%C3%A9
~~~

Rule: raw components accept only **ASCII unreserved** (`A-Z a-z 0-9 - . _ ~`) or `%HH`. Decode escaped bytes **once**, decode UTF-8 **strictly**, and re-encode non-unreserved ASCII bytes as uppercase `%HH`. Never apply automatic Unicode normalization or double decoding. `%252F` must retain the percent-encoded representation of `%` rather than turning into `/`.

Invalid UTF-8 bytes, `%ZZ`, `%A`, or control characters must be rejected. Never "repair" malformed input with replacement characters because sender and receiver could build different signed strings.

### 4.4. Absent Query and Trailing Question Mark

~~~text
/v1/orders      -> rawQuery = null  -> canonical query ""
/v1/orders?     -> rawQuery = ""    -> REJECT
/v1/orders?note=-> rawQuery = "note=" -> canonical "note="
~~~

This lesson's contract chooses to **reject trailing question marks** to avoid equating absent queries with present-but-empty queries. Another API may define both as equivalent; what matters is never letting the verifier and business handler decide differently.

### 4.5. Query Order

~~~text
page=2&dryRun&note=
note=&page=2&dryRun
~~~

This lesson's contract sorts by **canonical encoded name**, so both strings canonicalize to `dryRun&note=&page=2`. This is **valid only** when parameter order carries no business meaning. If the controller processes repeated values by order, or if the query is a specialized query string, do not sort: use a raw-query contract or another rule.

## 5. Illustrative Contract `hmac-flag-v1`

This is **a standalone educational example**, not inherently compatible with RFC 9421, AWS SigV4, or partner APIs.

### 5.1. Schema for Endpoint `/v1/orders`

| Parameter name | Type | Valid form | Invalid form | Illustrative meaning |
|---|---|---|---|---|
| `dryRun` | Presence-only flag | `dryRun` | `dryRun=`, `dryRun=true` | Test processing without persisting order |
| `includeMeta` | Presence-only flag | `includeMeta` | `includeMeta=` | Request additional metadata |
| `note` | Value, empty allowed | `note=`, `note=hello` | `note` | Note; empty differs from absent |
| `page` | Positive integer value | `page=2` | `page`, `page=`, `page=0` | Pagination |

Parameters outside the schema are rejected rather than silently ignored, preventing a business parameter from going unauthenticated accidentally.

### 5.2. Canonical Query Algorithm

1. Accept **raw query excluding `?`**, or `null` when query is absent.
2. `null` ⇒ canonical query `""`; raw query `""` ⇒ reject.
3. Bound to 8,192 ASCII characters and 50 parameters in this example.
4. Split on `&`, **keeping empty elements** to reject `&&`/trailing `&`.
5. A segment **without `=`** must be an allowlisted flag.
6. A segment with **exactly one `=`** must be a schema-listed value parameter. Empty values are valid only for `note`.
7. Canonicalize each name/value via single percent-decode, strict UTF-8, and re-encode with uppercase hex percent escapes.
8. Reject empty names and duplicate names **after canonicalization**.
9. Sort ascending by canonical name and join with `&`. Flags keep `name`; values keep `name=value`.
10. Pass **the exact parsed typed values** to the business handler, or use another parser proven compatible.

### 5.3. Golden Fixtures for the Contract

| Raw query | Canonical / outcome | Reason |
|---|---|---|
| `dryRun` | `dryRun` | Flag kept without `=` |
| `dry%52un` | `dryRun` | Encoded name normalized |
| `note=` | `note=` | Empty value |
| `page=2&dryRun&note=` | `dryRun&note=&page=2` | Sorted, preserving types |
| `note=&page=2&dry%52un` | `dryRun&note=&page=2` | Equivalent per contract |
| `includeMeta&dryRun` | `dryRun&includeMeta` | Flags sorted |
| `note=caf%C3%A9` | `note=caf%C3%A9` | UTF-8 |
| `note=%41` | `note=A` | Encoded unreserved |
| `note=%2f` | `note=%2F` | Uppercase hex |
| `note=1%2B2` | `note=1%2B2` | Encoded plus |
| `note=%252F` | `note=%252F` | No double-decoding |
| Absent query (`null`) | `""` | No query |
| `""` after question mark | **Reject** | Empty query |
| `dryRun=` | **Reject** | Flag passed as value |
| `note` | **Reject** | Value missing `=` |
| `dryRun&dry%52un` | **Reject** | Duplicate canonical name |
| `note=&note=x` | **Reject** | Duplicate value parameter |
| `page=0` | **Reject** | Value violates schema |
| `debug` | **Reject** | Flag not in allowlist |
| `=x` | **Reject** | Empty name |
| `note=hello+world` | **Reject** | Raw plus |
| `note=%C3%28` | **Reject** | Malformed UTF-8 |

**Key takeaway:** `dryRun` and `dryRun=` do not canonicalize to the same representation. `dryRun=` is rejected for violating schema. `note=` is accepted while `note` is rejected. These rules must align with the business layer parser.

## 6. Embedding the Query in the HMAC Canonical Request

The canonical query is only one component of the canonical request. Contract `hmac-flag-v1` specifies **10 lines**:

| Line | Field | Representation |
|---|---|---|
| 1 | Version | Literal `hmac-flag-v1` |
| 2 | Method | `GET` or `POST` matching actual request |
| 3 | Path | Raw encoded path, e.g., `/v1/orders` |
| 4 | Canonical query | From Section 5 algorithm |
| 5 | Content-Type | Signed header; trimmed, lowercased via `Locale.ROOT`, `""` if absent |
| 6 | Client ID | `X-Client-Id` |
| 7 | Key ID | `X-Key-Id` |
| 8 | Timestamp | `X-Timestamp`, canonical decimal Unix epoch seconds |
| 9 | Nonce | `X-Nonce`, unpadded Base64URL of 16–32 CSPRNG bytes |
| 10 | Body digest | SHA-256 of raw request body, lowercase hex |

Lines are joined by LF (`\n`), **with no trailing LF**; the canonical string is UTF-8 encoded. The tag is signed using **full 32-byte HMAC-SHA-256** and sent in `X-Signature` as unpadded Base64URL. The secret is a strong CSPRNG key provisioned per client/audience and **never sent in HTTP requests**.

### 6.1. Example Request with Flag and Empty Value

~~~http
POST /v1/orders?page=2&dryRun&note= HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-17
X-Key-Id: key-2026-11
X-Timestamp: 1795824000
X-Nonce: b75sZVQmhTBcfnX-bNbGqw
X-Signature: <base64url-hmac-tag>

{"orderId":"o-123"}
~~~

Canonical query:

~~~text
dryRun&note=&page=2
~~~

Canonical request:

~~~text
hmac-flag-v1
POST
/v1/orders
dryRun&note=&page=2
application/json
merchant-17
key-2026-11
1795824000
b75sZVQmhTBcfnX-bNbGqw
<sha256-hex-of-raw-body>
~~~

The last line in angle brackets is only a **placeholder**: compute the real SHA-256 from body bytes. For an empty body, the SHA-256 digest is:

~~~text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
~~~

When the request has no query, **the fourth line is blank**; when `?` is present with an empty query, the request **is rejected** before signing. The receiver looks up the secret by `(clientId, keyId, audience)` and validates the signed fields, never trusting a client-supplied secret.

### 6.2. Why Sign Method, Path, Headers, and Body Too?

If only the query `dryRun&note=` is signed without the method, an attacker could try flipping `GET` to `POST`. Without the path, the query could be moved to another endpoint. Without the body digest, the order payload could be altered. The signing policy must bind **every component that affects business execution**.

Only query order permutations (retaining the full validated name/value pairs) are accepted under a sorting contract. **Any non-equivalent change to signed components must invalidate the HMAC tag with overwhelming probability.**


## 7. Java 17: Preserving Flags and Empty Values When Signing HMAC

The JDK 17+ example below is runnable standalone Java code. Its goal is not to build a complete HTTP server, but to **preserve the difference between a valueless parameter and an empty-value parameter**, percent-decode accurately, validate schema, sort, and feed canonical bytes into HMAC-SHA-256.

### 7.1. Java Source Code

~~~java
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
import java.util.Locale;
import java.util.Set;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class ValuelessQueryHmacDemo {
    private static final String ALGORITHM = "HmacSHA256";
    private static final String VERSION = "hmac-flag-v1";
    private static final Set<String> FLAGS =
            Set.of("dryRun", "includeMeta");
    private static final Set<String> VALUES =
            Set.of("note", "page");

    private ValuelessQueryHmacDemo() {}

    // null value represents a flag; "" represents an empty value.
    public record Param(String name, String value, boolean flag) {}

    public record ParsedQuery(String canonical, List<Param> params) {}

    public record Request(
            String method, String rawPath, String rawQuery,
            String contentType, String clientId, String keyId,
            String timestamp, String nonce, byte[] rawBody) {
        public Request {
            if (rawBody == null) {
                throw new IllegalArgumentException("Missing body");
            }
            rawBody = rawBody.clone();
        }
        @Override
        public byte[] rawBody() {
            return rawBody.clone();
        }
    }

    private static boolean unreserved(char c) {
        return (c >= 'A' && c <= 'Z')
                || (c >= 'a' && c <= 'z')
                || (c >= '0' && c <= '9')
                || c == '-' || c == '.' || c == '_' || c == '~';
    }

    private static String canonicalComponent(String raw) {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        for (int i = 0; i < raw.length(); i++) {
            char c = raw.charAt(i);
            if (unreserved(c)) {
                bytes.write((byte) c);
            } else if (c == '%') {
                if (i + 2 >= raw.length()) {
                    throw new IllegalArgumentException("Broken escape");
                }
                char hi = raw.charAt(i + 1);
                char lo = raw.charAt(i + 2);
                if (hi > 127 || lo > 127
                        || Character.digit(hi, 16) < 0
                        || Character.digit(lo, 16) < 0) {
                    throw new IllegalArgumentException("Invalid %HH");
                }
                bytes.write((Character.digit(hi, 16) << 4)
                        | Character.digit(lo, 16));
                i += 2;
            } else {
                throw new IllegalArgumentException(
                        "Non-ASCII/raw symbols must be percent-encoded");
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
            throw new IllegalArgumentException("Bad UTF-8", ex);
        }
        if (decoded.codePoints().anyMatch(Character::isISOControl)) {
            throw new IllegalArgumentException("Control char");
        }

        String hex = "0123456789ABCDEF";
        StringBuilder canonical = new StringBuilder();
        for (byte rawByte : decoded.getBytes(StandardCharsets.UTF_8)) {
            int b = rawByte & 0xFF;
            if (unreserved((char) b)) {
                canonical.append((char) b);
            } else {
                canonical.append('%')
                        .append(hex.charAt(b >>> 4))
                        .append(hex.charAt(b & 0x0F));
            }
        }
        return canonical.toString();
    }

    public static ParsedQuery parseQuery(String query) {
        if (query == null) return new ParsedQuery("", List.of());
        if (query.isEmpty() || query.length() > 8192) {
            throw new IllegalArgumentException("Invalid query size");
        }

        String[] segments = query.split("&", -1);
        if (segments.length > 50) {
            throw new IllegalArgumentException("Too many parameters");
        }
        List<Param> params = new ArrayList<>();
        Set<String> unique = new HashSet<>();

        for (String segment : segments) {
            int equal = segment.indexOf('=');
            boolean isFlag = equal < 0;
            String name;
            String value = null;

            if (isFlag) {
                name = canonicalComponent(segment);
                if (!FLAGS.contains(name)) {
                    throw new IllegalArgumentException("Unknown flag");
                }
            } else {
                if (segment.indexOf('=', equal + 1) >= 0) {
                    throw new IllegalArgumentException("Extra raw equals");
                }
                name = canonicalComponent(segment.substring(0, equal));
                value = canonicalComponent(segment.substring(equal + 1));
                if (!VALUES.contains(name)) {
                    throw new IllegalArgumentException("Wrong value form");
                }
                if ("page".equals(name)
                        && !value.matches("[1-9][0-9]{0,3}")) {
                    throw new IllegalArgumentException("Bad page number");
                }
            }

            if (name.isEmpty() || !unique.add(name)) {
                throw new IllegalArgumentException(
                        "Duplicate or empty parameter name");
            }
            params.add(new Param(name, value, isFlag));
        }
        params.sort(Comparator.comparing(Param::name));
        List<String> pairs = new ArrayList<>();
        for (Param p : params) {
            pairs.add(p.flag()
                    ? p.name()
                    : p.name() + "=" + p.value());
        }
        return new ParsedQuery(
                String.join("&", pairs), List.copyOf(params));
    }

    private static String asciiField(String value, int max) {
        if (value == null || value.isEmpty()
                || value.length() > max
                || value.chars().anyMatch(c -> c < 0x21 || c > 0x7E)) {
            throw new IllegalArgumentException("Bad signed field");
        }
        return value;
    }

    public static byte[] canonicalBytes(Request r)
            throws GeneralSecurityException {
        if (r == null
                || (!"POST".equals(r.method())
                        && !"GET".equals(r.method()))
                || !"/v1/orders".equals(r.rawPath())) {
            throw new IllegalArgumentException("Bad method/path");
        }
        String client = asciiField(r.clientId(), 64);
        String keyId = asciiField(r.keyId(), 64);
        String time = asciiField(r.timestamp(), 20);
        String nonce = asciiField(r.nonce(), 43);
        if (!client.matches("[A-Za-z0-9_-]+")
                || !keyId.matches("[A-Za-z0-9_-]+")
                || !time.matches("[1-9][0-9]{0,18}")) {
            throw new IllegalArgumentException("Bad identity/time");
        }

        final byte[] nonceRaw;
        try {
            nonceRaw = Base64.getUrlDecoder().decode(nonce);
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException("Bad nonce", ex);
        }
        if (nonceRaw.length < 16 || nonceRaw.length > 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(nonceRaw).equals(nonce)) {
            throw new IllegalArgumentException("Bad nonce encoding");
        }

        String ct = r.contentType() == null ? "" : r.contentType();
        if (ct.length() > 128
                || ct.chars().anyMatch(c -> c < 0x20 || c > 0x7E)) {
            throw new IllegalArgumentException("Bad Content-Type");
        }
        ct = ct.trim().toLowerCase(Locale.ROOT);
        if (r.contentType() != null && ct.isEmpty()) {
            throw new IllegalArgumentException("Empty Content-Type");
        }

        String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                        .digest(r.rawBody()));
        String canonical = String.join("\n",
                VERSION,
                r.method(),
                r.rawPath(),
                parseQuery(r.rawQuery()).canonical(),
                ct,
                client,
                keyId,
                time,
                nonce,
                bodyHash);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmac(byte[] secret, byte[] data)
            throws GeneralSecurityException {
        if (secret == null || secret.length != 32 || data == null) {
            throw new IllegalArgumentException("Bad HMAC input");
        }
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(secret, ALGORITHM));
        return mac.doFinal(data);
    }

    public static String sign(Request r, byte[] secret)
            throws GeneralSecurityException {
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(hmac(secret, canonicalBytes(r)));
    }

    // MAC core only; does not yet perform key lookup, replay check, or authorization.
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
        return MessageDigest.isEqual(
                hmac(secret, canonicalBytes(r)), received);
    }

    private static void require(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    private static void rejected(Runnable action) {
        boolean failed = false;
        try {
            action.run();
        } catch (IllegalArgumentException expected) {
            failed = true;
        }
        require(failed, "Expected rejection");
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        String a = "page=2&dryRun&note=";
        String b = "note=&page=2&dry%52un";
        String canonical = "dryRun&note=&page=2";
        require(parseQuery(a).canonical().equals(canonical),
                "Flag + empty + sort");
        require(parseQuery(b).canonical().equals(canonical),
                "Equivalent encoded query");
        require(parseQuery("dryRun").canonical().equals("dryRun"),
                "Valueless flag");
        require(parseQuery("note=").canonical().equals("note="),
                "Explicit empty");
        require(parseQuery(null).canonical().isEmpty(), "Absent query");
        require(parseQuery("note=%41").canonical().equals("note=A"),
                "Unreserved escape");
        require(parseQuery("note=%2f").canonical().equals("note=%2F"),
                "Hex uppercase");
        require(parseQuery("note=%252F").canonical()
                .equals("note=%252F"), "No double-decode");
        rejected(() -> parseQuery(""));
        rejected(() -> parseQuery("dryRun="));
        rejected(() -> parseQuery("note"));
        rejected(() -> parseQuery("page="));
        rejected(() -> parseQuery("dryRun&dry%52un"));
        rejected(() -> parseQuery("note=&note=hello"));
        rejected(() -> parseQuery("dryRun&&page=2"));
        rejected(() -> parseQuery("note=%C3%28"));
        rejected(() -> parseQuery("note=hello+world"));
        rejected(() -> parseQuery("debug"));
        rejected(() -> parseQuery("=x"));

        byte[] secret = new byte[32];
        new SecureRandom().nextBytes(secret); // Demo only.
        byte[] nonceBytes = new byte[16];
        new SecureRandom().nextBytes(nonceBytes);
        String nonce = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(nonceBytes);
        String timestamp = Long.toString(Instant.now().getEpochSecond());
        Request r = new Request(
                "POST", "/v1/orders", a, "application/json",
                "merchant-17", "key-2026-11", timestamp, nonce,
                "{\"orderId\":\"o-123\"}"
                        .getBytes(StandardCharsets.UTF_8));
        String tag = sign(r, secret);
        require(verifyMac(r, secret, tag), "Valid MAC");

        Request reordered = new Request(
                r.method(), r.rawPath(), b, r.contentType(),
                r.clientId(), r.keyId(), r.timestamp(),
                r.nonce(), r.rawBody());
        require(verifyMac(reordered, secret, tag),
                "Equivalent order/encoding");

        Request modified = new Request(
                r.method(), r.rawPath(),
                "dryRun&note=changed&page=2", r.contentType(),
                r.clientId(), r.keyId(), r.timestamp(),
                r.nonce(), r.rawBody());
        require(!verifyMac(modified, secret, tag), "Tampered query");

        Request methodChanged = new Request(
                "GET", r.rawPath(), r.rawQuery(), r.contentType(),
                r.clientId(), r.keyId(), r.timestamp(),
                r.nonce(), r.rawBody());
        require(!verifyMac(methodChanged, secret, tag), "Method binding");
        System.out.println("PASS valueless query canonicalization/HMAC");
    }
}
~~~

Save the code as `ValuelessQueryHmacDemo.java` and run on JDK 17+:

~~~bash
javac ValuelessQueryHmacDemo.java
java ValuelessQueryHmacDemo
~~~

Expected output:

~~~text
PASS valueless query canonicalization/HMAC
~~~

### 7.2. Typed Representation and Example Limitations

Calling `parseQuery("dryRun&note=")` yields:

~~~text
ParsedQuery:
  canonical = dryRun&note=
  params:
    Param(name=dryRun, value=null, flag=true)
    Param(name=note, value="", flag=false)
~~~

This distinction is **intentional**. Internal null only marks a flag, not the literal string `null` or JSON null. An empty value is a 0-length string, not valueless.

Limitations to keep in mind:

- `verifyMac` is **the cryptographic core**, not a production HMAC request authentication filter.
- The code signs timestamp and nonce and validates nonce formatting, **but does not yet verify clock skew or whether the nonce was already used in a shared store**.
- The example supports only path `/v1/orders` and a closed query schema. Real endpoints require corresponding path, method, query, and access-control rules.
- Signed headers must be validated **as single-valued**, and raw body/framing must be bounded prior to hashing. The request's byte array is snapshotted, yet the HTTP adapter must still safeguard the original input.
- `MessageDigest.isEqual` compares **raw MAC bytes**; `String.equals` is used only for canonical Base64URL encoding and public fixtures.
- A self-sign-and-verify test can share the same bug on both sides. Use **independent golden fixtures** and RFC 4231 test vectors to confirm HMAC-SHA-256 across implementations.

## 8. Servlet/Spring: Avoiding Loss of Equals-Sign Presence

In an HTTP Servlet:

~~~java
String pathAtServlet = request.getRequestURI();
String rawQueryAtServlet = request.getQueryString();
String targetAtServlet = pathAtServlet
        + (rawQueryAtServlet == null ? "" : "?" + rawQueryAtServlet);

ValuelessQueryHmacDemo.ParsedQuery parsed =
        ValuelessQueryHmacDemo.parseQuery(rawQueryAtServlet);
~~~

`getRequestURI()` and `getQueryString()` reflect the request **as observed by the container**, without guaranteeing raw bytes remain untouched upstream of a gateway. Test specifically against the container, reverse proxy, ingress, and normalization/query-parsing rules.

**Never use `getParameter("dryRun")` or `getParameterMap()` as the canonical source** if the parser may equate `?dryRun` and `?dryRun=`, turn `+` into spaces, or merge duplicates. Spring MVC can bind Booleans/Optionals/Maps differently depending on version; test against the real schema.

An easy-to-audit design:

~~~text
Request adapter:
    capture raw target at trusted point
    parse query, reject out-of-schema data
    verify HMAC, timestamp, nonce, and key record
    pass typed ParsedQuery alongside principal to handler

Business handler:
    use verified typed params
    do not re-parse with different form semantics
    check authorization per action/resource/tenant
~~~

If you prefer `dryRun=true` or `dryRun=false` over a presence-only flag, **define a new schema and contract version** or perform a controlled protocol change; never conflate it ambiguously with `dryRun`.

## 9. Gateways, HTTP/2, and HTTP Parameter Pollution

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant V as HMAC Verifier
    participant N as Nonce Store
    participant B as Business
    C->>C: Sign canonical query + request
    C->>G: POST /v1/orders?dryRun&note=
    G->>V: Raw target possibly normalized
    V->>V: Validate flag/empty/duplicate and HMAC
    V->>V: Check timestamp
    V->>N: Reserve nonce atomically
    N-->>V: Fresh nonce
    V->>B: Authenticated principal + typed query
    B->>B: Authorization and dryRun logic
~~~

| Scenario | Risk | Test/mitigation |
|---|---|---|
| `?dryRun` turns into `?dryRun=` | Flag turns into empty value | Reject schema mismatch; do not rewrite |
| `?note=` turns into `?note` | Empty value turns valueless | Preserve raw query |
| Proxy drops valueless parameter | Business flag disappears | Verify before transformation |
| Proxy drops `note=` because it's empty | Signed data lost | Do not filter arbitrarily |
| Reordering distinct names | Sorting contracts may share HMAC | Business logic must not depend on order |
| Collapsing `dryRun&dryRun=` | HTTP parameter pollution | Reject duplicates after canonicalization |
| Changing `+` to space | Form vs. URI semantics | Strict parser rejects raw plus |
| HTTP/2 `:path` → HTTP/1.1 target | Representation may be lost | Test end-to-end through gateway |

Never trust caller-supplied `X-Original-URI` or `X-Forwarded-*`. If the original request target must travel from the gateway to the verifier, the trusted gateway must strip caller-declared headers, set internal values, and secure the link (mTLS/network policy as appropriate). Consider verifying HMAC at the edge **before** normalization.

An example of parameter pollution:

~~~text
Raw query:       dryRun&dryRun=
Verifier parser: takes first -> dryRun=true
Handler parser:  takes last  -> dryRun=false/empty
~~~

An HMAC over selectively picked data can omit the value the handler will execute. This lesson's contract rejects both `dryRun=` and duplicate canonical names; **verified typed params** must be used consistently for policy and business logic.

## 10. Anti-Replay and Key Rotation

**A canonical query does not prevent replay on its own.** A request with an entirely valid method/path/query/body and MAC can still be replayed verbatim.

### 10.1. Timestamp and Nonce

Illustrative rules:

~~~text
nowSeconds - 300 <= signedTimestamp <= nowSeconds + 300
Valid HMAC with secret for client/key/audience
nonceScope = (clientId, keyId, audience, nonce)
atomically reserve nonce after valid MAC
TTL long enough to cover timestamp acceptance window
~~~

For a ±300-second window, a shared nonce store can use a Redis primitive equivalent to `SET key 1 NX EX 600` per the designed policy. Never use `GET` then `SET` because two nodes could accept the same nonce concurrently. Never reserve before the MAC verifies: an attacker could exhaust legitimate request nonces with forged signatures. If the nonce store is unavailable and anti-replay is mandatory, **fail closed**.

For order-creation requests, a legitimate retry with a **fresh nonce** can still duplicate data writes. Add an **idempotency key**; if it influences behavior, include it in the signed data per the contract.

### 10.2. Key ID and Rotation

| Key state | What must the receiver do? |
|---|---|
| `ACTIVE` | May verify with provisioned secret |
| `VERIFY_ONLY` | Verify only during an overlap window with a deadline |
| `REVOKED` | Reject even if query/canonical bytes/MAC match |
| Not owned by client/audience | Reject; never try another tenant's secret |
| Non-existent Key ID | Reject; never fall back to a default secret |

Secrets are provisioned via a secret manager/KMS or appropriate secure vault, should have high entropy, and must be isolated per environment/partner/audience. Every time a key changes, `Mac.init` must load **the exact key for that request**; `mac.reset()` does not perform rotation.

## 11. Authentication Does Not Replace Authorization

Suppose merchant 17 knows its secret and validly signs `POST /v1/orders?includeMeta&note=`, yet the business operation attempts to read metadata belonging to merchant 42:

~~~text
Authentication:
    principal = merchant-17
    MAC = valid
    canonicalQuery = includeMeta&note=
    timestamp = valid
    nonce = fresh

Authorization:
    action = orders:metadata:read
    owner = merchant-42
    principal = merchant-17
    decision = DENY
~~~

HMAC proves the sender possesses the corresponding secret; it does not grant permission to use `includeMeta`, read another tenant's resources, or write orders. Authorization must evaluate **the principal, action, actual resource, and tenant**, even when the query is signed flawlessly.

## 12. Test Matrix

### 12.1. Query Fixtures

| Raw query | Expected |
|---|---|
| `null` | Empty canonical, no params |
| `""` | Reject |
| `dryRun` | Flag=true, value=null |
| `note=` | Flag=false, empty value |
| `dryRun=` | Reject |
| `note` | Reject |
| `page=2&dryRun&note=` | `dryRun&note=&page=2` |
| `dry%52un` | `dryRun` |
| `dryRun&dry%52un` | Reject duplicate |
| `note=&note=x` | Reject duplicate |
| `dryRun&dryRun=` | Reject schema/duplicate |
| `=x` | Reject empty name |
| `dryRun&&note=` | Reject empty segment |
| `note=%C3%28` | Reject malformed UTF-8 |
| `note=%00` | Reject control char |
| `note=hello+world` | Reject raw plus |
| `note=1%2B2` | Accept percent-encoded plus |
| `page=0` / `page=` | Reject invalid page |
| 51 parameters | Reject per limit |

### 12.2. Tampering with a Generated Signature

Starting from a valid signature on `POST /v1/orders?dryRun&note=&page=2`:

| Post-signing change | Expectation |
|---|---|
| Remove `dryRun` | HMAC fail |
| Change `dryRun` to `dryRun=` | Reject query |
| Change `note=` to `note=x` | HMAC fail |
| Change `note=` to `note` | Reject query |
| Add `includeMeta` | HMAC fail |
| Change `page=2` to `page=3` | HMAC fail |
| Reorder query per contract sort | MAC remains valid |
| Change `POST` to `GET` | HMAC fail |
| Change path, client ID, key ID, or signed body/headers | HMAC fail or reject key/route |
| Replay same timestamp/nonce | Nonce store rejects |
| Valid MAC but resource in another tenant | Authorization denies |

Cases rejected directly during validation need not return `invalid_signature`; assert **the business handler is never entered** and the error code matches the API contract.

### 12.3. Gateway Integration Tests

Send identical inputs over HTTP/1.1 and HTTP/2 through the real gateway and container:

~~~text
GET /v1/orders
GET /v1/orders?
GET /v1/orders?dryRun
GET /v1/orders?dryRun=
GET /v1/orders?note=
GET /v1/orders?dryRun&note=
GET /v1/orders?dry%52un&note=
GET /v1/orders?dryRun&dry%52un
GET /v1/orders?note=hello%20world
GET /v1/orders?note=hello+world
~~~

Compare all three layers: **raw target at verifier**, **typed canonical query**, and **final values used by controller/authorization**. Also verify cache hits/misses, route rewrites, duplicate signed headers, and multiple verifier nodes if used in production.

### 12.4. Property-Based Tests

- Determinism: identical valid raw query → identical canonical bytes.
- Idempotence: canonicalizing the result again does not alter output.
- Order independence: permuting distinct names does not change canonical output.
- Flag preservation: `dryRun` never becomes `dryRun=`.
- Empty value preservation: `note=` never becomes `note`.
- Strict decoding: reject malformed percent escapes, UTF-8, and post-decode duplicates.
- MAC binding: any meaningful change to canonical bytes changes the tag with overwhelming probability.

Use **independent golden fixtures**, RFC 4231 test vectors for HMAC, and test credentials rather than production secrets. Fuzzing must enforce time, size, and resource bounds.

## 13. Implementation Checklist

1. **Define schema:** which names are flags, which take values; are empty values allowed?
2. **Decide trailing `?`:** are `/path` and `/path?` equivalent or rejected?
3. **Validate raw input:** post-decode duplicates, empty names, plus signs, invalid percent/UTF-8, size bounds.
4. **Define equivalence:** sort or sign raw query; which rules govern Unicode and encoding?
5. **Preserve semantics:** verifier and handler consume consistent typed params.
6. **Sign sufficient components:** method, path, query, headers, and raw body digest; bind trusted audience.
7. **Protect secrets:** look up exact client/key/audience, support rotation, revocation, no fallback.
8. **Prevent replay:** timestamp, random nonce, shared store atomic write, fail closed.
9. **Authorize:** verify action/resource/tenant even for flags like `includeMeta`.
10. **End-to-end tests:** gateway, servlet/Spring, business controller, cache, and multi-node.
11. **Safe observability:** classify `invalid_query`, `invalid_signature`, `replayed_nonce`, `permission_denied`; never log secrets, expected tags, or sensitive bodies.

You may return `400` for malformed queries, `401` for failed authentication, `403` for missing permissions, `413` for oversized bodies, and `503` when a mandatory auth dependency is unavailable; exact codes depend on the API contract and information-disclosure requirements.

## 14. Exercises

**Exercise 1 — Classification:** Determine the outcomes for `/orders`, `/orders?`, `/orders?dryRun`, `/orders?dryRun=`, `/orders?note=`, and `/orders?=x` under this lesson's contract.

**Exercise 2 — Parser mismatch:** A parser returns `""` for both `?dryRun` and `?dryRun=`. Why is using it to build an HMAC unsuitable? Propose a typed representation preserving equals-sign presence.

**Exercise 3 — Sorting:** Compare `page=2&dryRun&note=` with `note=&page=2&dryRun`. When do they canonicalize identically, and when do they not?

**Exercise 4 — Duplicates:** Why must `dryRun&dry%52un` be rejected? Describe how first-value/last-value disagreement between proxy and handler creates a vulnerability.

**Exercise 5 — Plus signs:** What is the difference between `note=1+2`, `note=1%2B2`, and `note=1%202`?

**Exercise 6 — Gateway:** A gateway converts `?dryRun` to `?dryRun=` as "query optimization." What design guarantees requests are not misinterpreted without disabling HMAC?

**Exercise 7 — Replay:** A request with a valid canonical query and MAC is replayed with the same timestamp/nonce. Which component must reject it, and why?

**Exercise 8 — Authorization:** Merchant A signs `?includeMeta` to inspect merchant B's data. Why is a valid MAC insufficient and which layer must deny it?

## 15. Conclusion

**Valueless queries** represent a difference in **both representation and semantics**, not simply an empty string. `?flag`, `?flag=`, `?`, and an absent query can have distinct effects. The signing contract must **choose and verify one consistent policy**: reject, intentionally collapse, or preserve the difference. The HMAC signature must bind method/path/query/headers/body per contract while the verifier and business handler **share the exact same typed query**. Secret/key rotation, timestamp/nonce anti-replay, gateway compatibility, and **authorization on the final action/resource** remain independent security layers.

**References:**

- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): query, percent-encoding, unreserved characters.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): target URI and HTTP method semantics.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request target and parsing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): `:path` pseudo-header.
- [RFC 2104 — HMAC](https://www.rfc-editor.org/rfc/rfc2104): keyed-hash message authentication.
- [RFC 4231 — HMAC test vectors](https://www.rfc-editor.org/rfc/rfc4231): independent HMAC-SHA-256 reference results.
- [Java SE 17 — javax.crypto.Mac](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): `getInstance`, `init`, and `doFinal`.
- [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): reference standard for signing HTTP components. The `hmac-flag-v1` contract is **a custom educational example** and does not claim RFC 9421 compliance.
