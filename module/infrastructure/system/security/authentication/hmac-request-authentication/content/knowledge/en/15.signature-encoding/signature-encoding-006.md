# UTF-8 in HMAC Signature Encoding

> **Chapter:** Signature encoding  
> **Lesson:** UTF-8 — rules for converting text into bytes to sign and verify HTTP requests using HMAC.  
> **Scope:** Shared secret, canonical HTTP request comprising method, URI, signed headers, and body per contract; proxy/gateway testing, timestamp/nonce anti-replay, key rotation, and distinguishing authentication from authorization.

## 1. Where does UTF-8 fit in the signature generation flow?

When a client calls an API using HMAC, the signature is not computed over an "abstract character string." HMAC accepts a **byte sequence**. For HTTP requests, the client must specify precisely how textual components—such as method, URI, timestamp, and canonicalized headers—are converted into bytes.

Suppose the request is:

```http
POST /v1/orders?mode=commit HTTP/1.1
Host: orders.example.test
Content-Type: application/json
X-Client-Id: partner-01
X-Key-Id: key-2026-11
X-Timestamp: 1795800000
X-Nonce: Bph1bgR7mMYnUnkY_UY6NA
X-Signature: <base64url-hmac-sha256>

{"orderId":"ORD-1024","description":"Cà phê","amount":100000}
```

An illustrative signing profile specifies:

```text
bodyBytes       = UTF8(jsonTextActuallySent)
bodyHashHex     = lowercase_hex(SHA256(bodyBytes))
canonicalText   = joinContractFieldsWithLF(
                    version, audience, method, target,
                    contentType, clientId, keyId,
                    timestamp, nonce, bodyHashHex)
canonicalBytes  = UTF8(canonicalText)
tagBytes        = HMAC_SHA256(sharedSecret, canonicalBytes)
signatureHeader = BASE64URL_NO_PADDING(tagBytes)
```

In this pipeline, **UTF-8 appears before hashing and HMAC**:

- Converting JSON text to bytes for transmission and computing the body hash.
- Converting the canonical request string (if the contract defines it as text) into bytes for input to HMAC.

**UTF-8 is not an encoding algorithm for placing a binary HMAC tag into a header.** A tag consists of arbitrary bytes; to transmit it in a text HTTP header, use **hex or Base64/Base64URL per contract**. Calling `new String(tagBytes, UTF_8)` can produce corrupted strings and lose information.

After this lesson, learners must be able to distinguish **text → UTF-8 bytes → HMAC bytes → Base64URL text**, test Unicode variants, and write Java/JCA code free of default-charset dependencies.

## 2. Three representation layers not to confuse

| Layer | Example | Input/output | Purpose |
| --- | --- | --- | --- |
| Application text | `"Cà phê"` | A Unicode string | Human-readable data |
| UTF-8 encoding | UTF-8 bytes of `"Cà phê"` | Unicode text → bytes | Transport and input to hashing/MAC algorithms |
| Body hash | `SHA-256(bodyBytes)` | Bytes → 32-byte digest | Binds raw body into canonical request |
| HMAC | `HMAC-SHA256(key, canonicalBytes)` | Key + bytes → 32-byte tag | Authenticates message integrity |
| Base64URL | e.g., 43 ASCII characters | Tag bytes → ASCII string | Safely transports tag in header per protocol |
| Hex | e.g., 64 `0-9a-f` characters | Tag bytes → ASCII string | Alternate representation; not interchangeable with Base64URL |

> **Remember:** UTF-8 converts **text into bytes**. Base64URL and hex convert **arbitrary bytes into text**. HMAC is a keyed cryptographic computation, not an encoding method.

### 2.1 What is UTF-8?

UTF-8 is a variable-length Unicode encoding using **1 to 4 bytes per valid Unicode scalar value**. ASCII characters from U+0000 to U+007F map to the same single byte values in UTF-8; other characters use multiple bytes.

| Character | Code point | UTF-8 hex | Byte count |
| --- | --- | --- | --- |
| `A` | U+0041 | `41` | 1 |
| Space | U+0020 | `20` | 1 |
| `é` | U+00E9 | `C3 A9` | 2 |
| `Đ` | U+0110 | `C4 90` | 2 |
| `中` | U+4E2D | `E4 B8 AD` | 3 |
| `😀` | U+1F600 | `F0 9F 98 80` | 4 |

For the string `café`, the UTF-8 bytes in hex are:

```text
"café"
63 61 66 C3 A9

"cafe\u0301" (e + combining acute accent U+0301)
63 61 66 65 CC 81
```

Two strings can **look nearly identical** yet have different code points and different bytes. HMAC over two distinct byte arrays will differ, barring negligible cryptographic collision probability.

### 2.2 Java String is not UTF-8 bytes

In Java, `String` represents a sequence of UTF-16 code units at the API level; code points outside the BMP typically use a **surrogate pair**. UTF-8, by contrast, is a byte encoding for valid Unicode scalar values.

Do not write signature logic assuming:

```java
// CONCEPTUALLY WRONG: each Java char is not one UTF-8 byte.
char[] chars = text.toCharArray();
```

A `char` may be half of a surrogate pair, and a single code point can encode to 1–4 UTF-8 bytes. Nor should `String.length()` be used to infer the byte length of a canonical request.

### 2.3 UTF-8 does not fix poorly canonicalized data

UTF-8 only converts an existing Unicode string into bytes. It **does not** sort URI query parameters, normalize JSON, lowercase header names, strip CRLF, normalize Unicode, enforce UTC timestamps, or verify key IDs. Those responsibilities belong to the **canonicalization contract** and separate validation.

## 3. UTF-8 rules for a safe signing contract

To prevent a Java client, Go service, and reverse proxy from producing differing bytes, the signing profile must state clearly:

1. **Charset:** every canonical string signed as text must be UTF-8 encoded; never rely on the machine's default charset.
2. **Canonical format:** field order, delimiters, and escaping must be fixed; e.g., a single LF byte `0x0A` between lines, **no trailing LF**.
3. **BOM:** never prepend a UTF-8 BOM `EF BB BF` to canonical bytes; for the lesson's JSON body, **also reject BOM** per example profile.
4. **Unicode input:** accept only valid Unicode; reject lone surrogates in Java and invalid UTF-8 byte sequences on decode.
5. **Normalization:** never apply NFC/NFD/uppercase/lowercase transformations to Unicode text before signing. If the application requires normalization, the rule must be documented in the profile and applied uniformly across both verification and business logic.
6. **HTTP method/URI/headers:** canonicalize per HTTP/URI grammar before UTF-8 encoding; never take an ambiguously decoded URI string and sign it.
7. **Body:** specify signing either raw bytes or canonical JSON bytes—never mix the two.
8. **Tag encoding:** specify exact unpadded Base64URL or hex, alphabet, length, and version; never accept multiple forms by guessing.
9. **Resource limits:** cap byte lengths of body, target, headers, and canonical message before computing MAC.
10. **Trust point:** the server must rebuild canonical bytes from the actually received request at an agreed trust boundary; never trust a client-supplied `X-Canonical-Bytes`.

These rules are an **illustrative contract**, not a universal HTTP signature format.

### 3.1 LF differs from CRLF, even when both render as line breaks

Example:

```text
"POST\n/v1/orders"    -> bytes 50 4F 53 54 0A 2F ...
"POST\r\n/v1/orders"  -> bytes 50 4F 53 54 0D 0A 2F ...
```

The first uses LF (one byte `0A`), while the second uses CRLF (two bytes `0D 0A`). They produce different HMACs. Never use `System.lineSeparator()` for canonical requests because operating systems use different line endings.

In Java:

```java
String canonical = String.join("\n", fields);
// Do not append System.lineSeparator() at the end.
byte[] bytes = canonical.getBytes(StandardCharsets.UTF_8);
```

If signing bytes assembled from already-normalized components, you can also build the byte buffer directly with delimiter `0A`, provided the specification defines it precisely.

### 3.2 Avoid UTF-8 BOM

The UTF-8 BOM consists of three bytes:

```text
EF BB BF
```

If one party signs a canonical string containing a BOM and the other does not, the MAC will mismatch the actual data. UTF-8 does not require a BOM at the start of a canonical request. This lesson's `hmac-utf8-v1` contract mandates **no BOM**.

For JSON, some parsers silently accept or strip a BOM; adopt a strict policy. If raw body bytes contain a BOM, even if a parser strips it before business logic, the raw body digest will differ. Never silently strip a BOM after computing a signature or before hashing unless specified.

## 4. Unicode normalization: NFC and NFD

Two ways to represent accented characters:

```text
NFC: "café"       -> "caf\u00E9"
NFD: "cafe\u0301"  -> "cafe" + COMBINING ACUTE ACCENT
```

They may display identically, yet their code point sequences and UTF-8 bytes differ:

| Form | UTF-8 hex | Length |
| --- | --- | --- |
| `caf\u00E9` | `63 61 66 C3 A9` | 5 bytes |
| `cafe\u0301` | `63 61 66 65 CC 81` | 6 bytes |

If a signing profile signs raw bytes or encodes unnormalized text, HMAC outputs differ—this **is not a bug**.

### 4.1 When should Unicode be normalized?

Normalize only when the API contract requires **canonically equivalent Unicode representations to be treated as the same content**, and the entire business processing pipeline applies the exact same rule. For instance, you might choose NFC before storing display names, while avoiding using that choice to automatically alter IDs, passwords, preservation-critical data, or semantically distinct paths.

If NFC is chosen:

- Specify **at which stage normalization occurs**: before JSON serialization, after JSON parsing, before URI percent-encoding, or elsewhere.
- Ensure the backend uses the exact normalized/verified value.
- Version the signing profile because changing normalization alters the signed bytes.
- Test code points outside the BMP, combining marks, string escapes, and normalization across polyglot clients.

Without an explicit requirement, preserving original bytes/code points and **not normalizing** during HMAC is easier to audit.

### 4.2 Do not confuse normalization with case conversion

```text
"USER" != "user"
"İ" and "i" are not necessarily the same identifier
```

Calling `toLowerCase()` or `toUpperCase()` on identifier fields can yield different outputs depending on locale and Unicode case mapping. HTTP header *names* follow dedicated ASCII case-insensitivity rules; header *values*, URI paths, and JSON strings have no general rule allowing case folding.

This lesson's contract constrains identifying fields such as `clientId`, `keyId`, `timestamp`, and `nonce` to **ASCII with explicit grammars**. These fields do not require Unicode case conversion.

## 5. Invalid UTF-8 and the danger of replacement characters

Not every byte sequence is valid UTF-8, and not every Java `String` contains valid UTF-16 code units. Some transcoding APIs **default to replacing malformed data with a replacement character** instead of rejecting it.

Example byte input:

```text
C3 28
```

This is an invalid UTF-8 sequence: byte `C3` requires a matching continuation byte, but the next byte is `28`.

If parser A decodes errors into replacement character `U+FFFD` while parser B rejects or interprets them differently, the two sides may use different data for HMAC or authorization.

### 5.1 In Java, when strict control is needed, use REPORT

`String.getBytes(StandardCharsets.UTF_8)` is a convenient encoding method for a **String already known to be valid**; however, for a `String` containing an unpaired surrogate, convenient encoding APIs can **substitute malformed characters**. For security-critical protocol fields, use `CharsetEncoder` with `CodingErrorAction.REPORT` to reject them.

```java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

public final class StrictUtf8 {
    private StrictUtf8() {}

    public static byte[] encode(String value)
            throws CharacterCodingException {
        ByteBuffer buffer = StandardCharsets.UTF_8.newEncoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .encode(CharBuffer.wrap(value));
        byte[] result = new byte[buffer.remaining()];
        buffer.get(result);
        return result;
    }

    public static String decode(byte[] bytes)
            throws CharacterCodingException {
        return StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(bytes))
                .toString();
    }
}
```

The code above uses JDK 17. If `encode` receives `null`, the application must reject it in the validation layer beforehand; the example illustrates strict encoding/decoding control rather than a complete HTTP parser.

### 5.2 Why is replacement before signing so dangerous?

Suppose distinct byte inputs A and B are both turned into `U+FFFD` by a parser at some position. If the server signs text **after replacement**, A and B can yield identical canonical bytes even though the backend/infrastructure perceives different raw bytes.

Principles:

- For raw body signing, hash the **determined raw body bytes**, not a decoded copy containing replacements.
- If the contract requires UTF-8 JSON, validate strict UTF-8 and use a strict JSON parser before business logic.
- If the contract canonicalizes from text, reject any malformed input instead of silently repairing it.
- Never use `new String(bytes, UTF_8)` as a validator, because convenience decoding APIs may substitute invalid data.

## 6. UTF-8 in HTTP method, URI, and headers

An HMAC API commonly combines ASCII metadata, percent-encoded URIs, and Unicode JSON. Never apply an indiscriminate "UTF-8 encode everything" rule.

### 6.1 Method is an HTTP token, not free-form Unicode text

Methods such as `GET`, `POST`, `PUT`, `PATCH`, or `DELETE` belong to HTTP token grammar. In the illustrative signing profile, the method is read from the real request, checked against an allowlist, and kept in exact case:

```text
POST    -> bytes 50 4F 53 54
post    -> rejected by contract
```

Do not call `toUpperCase()` to turn an invalid method into a valid one. The primary risk is that the **signed method differs from the method executed by the backend**, not how UTF-8 encodes the four ASCII characters `POST`.

### 6.2 URI percent-encoding is a different step from UTF-8 encoding

For a path containing Unicode:

```text
Display name: /v1/items/café
UTF-8 of é: C3 A9
Percent-encoded URI: /v1/items/caf%C3%A9
```

The characters `%C3%A9` in an HTTP request-target are **ASCII bytes** of percent-escape notation; they are **not** two raw bytes `C3 A9` placed directly in the target.

If the contract signs the *raw request-target*, the client signs:

```text
/v1/items/caf%C3%A9
```

without decoding and signing `/v1/items/café`. A proxy might change `%c3%a9` to `%C3%A9`, decode the path, or normalize the route; under a raw-target profile, those mutations can break the MAC. To canonicalize URIs, define an explicit algorithm covering percent-encoding, path/query, duplicates, and trust boundaries.

Specifically, in a query string, `+` must not by default be treated as a space. `java.net.URLDecoder` follows *form-urlencoded* conventions; never use it as a canonical URI parser unless the profile explicitly specifies that behavior.

### 6.3 Header values are not implicitly UTF-8 Unicode

HTTP field names are case-insensitive ASCII tokens. Field values are interpreted according to **each header's specific grammar**—not every field is free-form UTF-8 Unicode text. Some protocols allow only ASCII tokens, some use quoted-string/structured fields, and some require encoded parameter syntax.

This lesson's signing profile selects:

```text
content-type:application/json
x-client-id:partner-01
x-key-id:key-2026-11
x-timestamp:1795800000
x-nonce:Bph1bgR7mMYnUnkY_UY6NA
```

All of these are valid ASCII text; UTF-8 encoding preserves ASCII bytes unchanged. If you need to sign a header containing arbitrary Unicode text, specify an **explicit wire representation convention**—such as encoding to ASCII under a controlled format—and test across clients/proxies/gateways. Never place raw non-ASCII into HTTP headers assuming every HTTP stack forwards UTF-8 intact.

Reject duplicate signed headers, CRLF/obs-fold, malformed syntax, or whitespace changes outside the contract; calling `getBytes(UTF_8)` **does not solve** these bugs.

### 6.4 JSON body bytes and Content-Type

For JSON requests, the lesson's profile specifies:

- Exact `Content-Type: application/json` and body as UTF-8 JSON.
- Reject non-identity `Content-Encoding` unless covered by an explicit specification.
- Hash raw body bytes per contract after HTTP transfer framing; never parse and re-serialize before hashing.
- When the backend parses JSON, reject malformed UTF-8, duplicate object keys, and schema-invalid JSON.
- Never pass two different body copies to the verifier and the handler.

Some clients construct the body using `new String(bytes, otherCharset)` or pass JSON text to an HTTP library using a default charset; both sides end up with different bytes even though developers see the same text.

**Simple rule:** generate the UTF-8 JSON `byte[]` **once**, hash that `byte[]`, and send that exact `byte[]`; the server hashes the received body `byte[]` and passes that same verified payload onward.

## 7. Example canonical request: ASCII fields and Unicode body

The illustrative contract `hmac-utf8-v1` uses HMAC-SHA256 with a shared secret, raw UTF-8 JSON body, and a line-delimited canonical string:

```text
hmac-utf8-v1
orders-api-prod
POST
/v1/orders?mode=commit
application/json
partner-01
key-2026-11
<unix-timestamp>
<base64url-nonce>
<sha256-hex-of-raw-body-bytes>
```

Rules:

1. Line 1 is the server-allowed version/profile.
2. Audience binds the signature to a specific API/environment.
3. Method and raw target come from the actual HTTP request; URI/query and business headers affecting processing must be covered by signing or bound reliably.
4. Content-Type, client ID, key ID, timestamp, and nonce are validated values; fields in the example use ASCII only.
5. SHA-256 digest of raw body bytes is represented in **64 lowercase hex characters**.
6. Joined with a single LF byte between lines; **no trailing LF, no BOM**.
7. Encode canonical text in strict UTF-8, and pass those bytes to HMAC-SHA256.
8. The 32-byte tag is encoded as **unpadded Base64URL**, 43 ASCII characters long, for transmission in the `X-Signature` header.

```mermaid
flowchart TD
    A["Raw JSON UTF-8 bytes"] --> B["SHA-256 body digest"]
    B --> C["Lowercase hex 64 chars"]
    D["Method, raw target, headers, version, audience, timestamp, nonce"] --> E["Validate and build canonical text"]
    C --> E
    E --> F["Strict UTF-8 encode, LF, no BOM"]
    F --> G["HMAC-SHA256 with shared secret"]
    G --> H["32-byte binary tag"]
    H --> I["Unpadded Base64URL, 43 chars"]
    I --> J["HTTP signature header"]
```

**Note:** Because canonical fields in the profile above are ASCII, the UTF-8 bytes of the canonical string are ASCII bytes; Unicode inside the JSON body affects the signature **via the body hash**. If another profile places Unicode text directly inside canonical fields, it must use strict encoding and explicit normalization rules.

## 8. Java 17 hands-on: UTF-8, HMAC, and Base64URL

The code below runs on JDK 17 with no external libraries. It demonstrates:

- UTF-8 of composed `café` differs from `cafe` followed by a combining acute accent.
- JSON bodies with the same visual meaning yet different Unicode bytes produce different body hashes and HMACs.
- The signature is Base64URL of the **binary tag**, not UTF-8 of the tag.
- Method, target, Content-Type, client ID, key ID, timestamp, and nonce all appear in the canonical request.
- Replaying the identical request still passes HMAC verification because the demo **does not yet include a nonce store**.

In the program, requests are modeled with a Java record. The code **does not perform HTTP parsing itself**, nor does it replace a production JSON parser/schema validator.

```java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Base64;
import java.util.HexFormat;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class Utf8SignatureDemo {
    private static final String VERSION = "hmac-utf8-v1";
    private static final String AUDIENCE = "orders-api-prod";
    private static final String MAC_ALGORITHM = "HmacSHA256";
    private static final int MAX_BODY = 1_048_576;

    private Utf8SignatureDemo() {}

    // Store a defensive copy so the caller cannot mutate body after signing.
    public record Request(
            String method,
            String rawTarget,
            String contentType,
            String clientId,
            String keyId,
            String timestamp,
            String nonce,
            byte[] body) {

        public Request {
            body = body == null ? null : body.clone();
        }

        @Override
        public byte[] body() {
            return body == null ? null : body.clone();
        }
    }

    static byte[] encodeUtf8Strict(String value)
            throws CharacterCodingException {
        if (value == null) {
            throw new IllegalArgumentException("Missing text");
        }
        ByteBuffer buffer = StandardCharsets.UTF_8.newEncoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .encode(CharBuffer.wrap(value));
        byte[] bytes = new byte[buffer.remaining()];
        buffer.get(bytes);
        return bytes;
    }

    static String decodeUtf8Strict(byte[] bytes)
            throws CharacterCodingException {
        if (bytes == null) {
            throw new IllegalArgumentException("Missing bytes");
        }
        return StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(bytes)).toString();
    }

    private static boolean validNonce(String nonce) {
        if (nonce == null
                || !nonce.matches("[A-Za-z0-9_-]{22}")) {
            return false;
        }
        try {
            byte[] value = Base64.getUrlDecoder().decode(nonce);
            return value.length == 16
                    && Base64.getUrlEncoder().withoutPadding()
                            .encodeToString(value).equals(nonce);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
    }

    private static boolean validRequest(Request r)
            throws CharacterCodingException {
        if (r == null || r.body() == null
                || r.body().length == 0
                || r.body().length > MAX_BODY) {
            return false;
        }
        if (!"POST".equals(r.method())
                || !"/v1/orders?mode=commit".equals(r.rawTarget())
                || !"application/json".equals(r.contentType())
                || r.clientId() == null
                || !r.clientId().matches("[A-Za-z0-9._-]{1,64}")
                || r.keyId() == null
                || !r.keyId().matches("[A-Za-z0-9._-]{1,64}")
                || r.timestamp() == null
                || !r.timestamp().matches("[0-9]{10}")
                || !validNonce(r.nonce())) {
            return false;
        }
        byte[] body = r.body();
        if (body.length >= 3
                && (body[0] & 0xff) == 0xef
                && (body[1] & 0xff) == 0xbb
                && (body[2] & 0xff) == 0xbf) {
            return false; // This profile forbids UTF-8 BOM.
        }
        decodeUtf8Strict(body); // Check encoding only, does not parse JSON.
        return true;
    }

    private static byte[] canonicalBytes(Request r)
            throws GeneralSecurityException, CharacterCodingException {
        if (!validRequest(r)) {
            throw new IllegalArgumentException("Invalid request");
        }
        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(r.body());
        String bodyHash = HexFormat.of().formatHex(digest);

        String canonical = String.join("\n",
                VERSION,
                AUDIENCE,
                r.method(),
                r.rawTarget(),
                r.contentType(),
                r.clientId(),
                r.keyId(),
                r.timestamp(),
                r.nonce(),
                bodyHash);

        // Strictly UTF-8 + LF, no BOM, no trailing newline.
        return encodeUtf8Strict(canonical);
    }

    private static byte[] hmac(byte[] secret, byte[] message)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance(MAC_ALGORITHM);
        mac.init(new SecretKeySpec(secret, MAC_ALGORITHM));
        return mac.doFinal(message);
    }

    private static String signForDemo(byte[] secret, Request r)
            throws GeneralSecurityException, CharacterCodingException {
        byte[] tag = hmac(secret, canonicalBytes(r));
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(tag);
    }

    private static boolean verify(
            byte[] secret, Request actual, String signature)
            throws GeneralSecurityException, CharacterCodingException {
        if (secret == null || secret.length < 32
                || signature == null
                || !signature.matches("[A-Za-z0-9_-]{43}")) {
            return false;
        }
        final byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder().decode(signature);
        } catch (IllegalArgumentException invalidTag) {
            return false;
        }
        if (supplied.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(supplied).equals(signature)) {
            return false;
        }

        // Must rebuild from actual request, never use client-supplied canonical.
        byte[] expected = hmac(secret, canonicalBytes(actual));
        return MessageDigest.isEqual(expected, supplied);
    }

    private static String newNonce(SecureRandom random) {
        byte[] bytes = new byte[16];
        random.nextBytes(bytes);
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(bytes);
    }

    public static void main(String[] args)
            throws GeneralSecurityException, CharacterCodingException {
        String composed = "café";
        String decomposed = "cafe\u0301";

        System.out.println("Composed UTF-8: "
                + HexFormat.of().formatHex(encodeUtf8Strict(composed)));
        System.out.println("Decomposed UTF-8: "
                + HexFormat.of().formatHex(encodeUtf8Strict(decomposed)));

        byte[] secret = new byte[32];
        SecureRandom rng = new SecureRandom();
        rng.nextBytes(secret);
        String now = Long.toString(Instant.now().getEpochSecond());
        String nonce = newNonce(rng);

        byte[] bodyA = encodeUtf8Strict(
                "{\"name\":\"" + composed + "\",\"amount\":100000}");
        byte[] bodyB = encodeUtf8Strict(
                "{\"name\":\"" + decomposed + "\",\"amount\":100000}");

        Request original = new Request(
                "POST", "/v1/orders?mode=commit", "application/json",
                "partner-01", "key-2026-11", now, nonce, bodyA);
        Request differentUnicode = new Request(
                original.method(), original.rawTarget(),
                original.contentType(), original.clientId(),
                original.keyId(), original.timestamp(),
                original.nonce(), bodyB);
        Request changedPath = new Request(
                original.method(), "/v1/orders?mode=preview",
                original.contentType(), original.clientId(),
                original.keyId(), original.timestamp(),
                original.nonce(), original.body());

        String signature = signForDemo(secret, original);

        System.out.println("Signature length: " + signature.length());
        System.out.println("Original valid: "
                + verify(secret, original, signature));
        System.out.println("Different Unicode valid: "
                + verify(secret, differentUnicode, signature));

        // Per demo contract, method/target cannot be altered.
        try {
            System.out.println("Changed target valid: "
                    + verify(secret, changedPath, signature));
        } catch (IllegalArgumentException invalidRequest) {
            System.out.println("Changed target valid: false");
        }
        System.out.println("Exact replay MAC valid: "
                + verify(secret, original, signature));

        try {
            encodeUtf8Strict(new String(new char[] {(char) 0xD800}));
            System.out.println("Invalid surrogate rejected: false");
        } catch (CharacterCodingException expected) {
            System.out.println("Invalid surrogate rejected: true");
        }

        try {
            decodeUtf8Strict(new byte[] {(byte) 0xC3, (byte) 0x28});
            System.out.println("Invalid UTF-8 rejected: false");
        } catch (CharacterCodingException expected) {
            System.out.println("Invalid UTF-8 rejected: true");
        }
    }
}
```

Save as `Utf8SignatureDemo.java` and run on JDK 17:

```bash
javac -encoding UTF-8 Utf8SignatureDemo.java
java Utf8SignatureDemo
```

Expected output:

```text
Composed UTF-8: 636166c3a9
Decomposed UTF-8: 63616665cc81
Signature length: 43
Original valid: true
Different Unicode valid: false
Changed target valid: false
Exact replay MAC valid: true
Invalid surrogate rejected: true
Invalid UTF-8 rejected: true
```

### 8.1 Explaining results and limitations

- Composed `café` and decomposed `cafe\u0301` look almost alike yet have different bytes, so body digest and HMAC differ.
- Unpadded Base64URL signature of HMAC-SHA256 has 43 characters; this is **ASCII text**, not decoded UTF-8 of the tag.
- Changing target outside the contract is rejected before computing HMAC in the demo. In APIs allowing multiple targets, the new target generates new canonical bytes and the old tag fails to match.
- Resending the exact request still passes the MAC comparison; without a replay store, the demo intentionally prints `true` for the replay case.
- Strict encoder rejects lone surrogates; strict decoder rejects invalid UTF-8 bytes.
- Body is checked for valid UTF-8 encoding yet **not JSON-parsed**; production needs a strict JSON parser rejecting duplicate object keys, enforcing size/schema limits, and ensuring the handler uses the exact verified data.
- `verify` accepts the shared secret directly **only for learning**. Production must look up the secret by client ID, key ID, audience, and policy-allowed version. The HTTP adapter must handle duplicate headers, method overrides, proxy rewrites, Content-Type/Content-Encoding, and raw body at the proper trust boundary.

### 8.2 A mistake to avoid: converting HMAC tag to a UTF-8 String

```java
byte[] binaryTag = mac.doFinal(canonicalBytes);

// WRONG: binary tag is not UTF-8 text.
String unsafeText = new String(binaryTag, StandardCharsets.UTF_8);

// RIGHT per example contract:
String safeText = Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(binaryTag);
```

HMAC byte sequences can contain any value from `00` to `FF`; many sequences are not valid UTF-8. Decoders substituting malformed sequences can prevent recovering the original tag. Base64URL/hex is solely a transport encoding and **does not increase HMAC cryptographic strength**.

## 9. Encoding tags in HTTP headers: UTF-8, Base64URL, or hex?

The question "can a signature be encoded with UTF-8?" must be split into two questions:

1. **Is the HMAC input text?** If so, canonical text must be converted to bytes using the specified encoding, e.g., UTF-8.
2. **What is the HMAC output?** Binary bytes; to send them in a text HTTP header, a byte-encoding format such as Base64URL or hex must be used.

| Transport tag form | 32-byte HMAC-SHA256 tag | Notes |
| --- | --- | --- |
| Lowercase hex | 64 chars `0-9a-f` | Easy to debug, longer |
| Standard Base64 | 44 chars with `=` padding (32-byte size) | May contain `+`, `/`; needs explicit transport rules |
| Unpadded Base64URL | **43 chars** `A-Z a-z 0-9 _ -` | Fits the example profile |
| `new String(tagBytes, UTF_8)` | No stable text length | **Unsuitable**, risks decode errors/lost bytes |

Never **swap** hex with Base64URL merely because both represent a binary tag. The contract must define exact encoding, length, alphabet, padding, and version.

### 9.1 Verifying tags safely

Workflow:

1. Ensure the signature header appears exactly once, never duplicated or merged.
2. Validate unpadded Base64URL format of exact 43 characters when using full HMAC-SHA256 tags.
3. Decode and verify exact 32 bytes, re-encode to block noncanonical representations.
4. Compute HMAC with the authorized secret over **server-rebuilt canonical UTF-8 bytes**.
5. Compare bytes with `MessageDigest.isEqual`, avoiding early-exit loops or unchecked string comparisons.
6. Next, check the signed timestamp, claim the nonce, and enforce authorization. Never allow business logic through if any mandatory check fails.

Truncated tags are permitted only when the protocol **explicitly specifies the length and risk assessment**; the illustrative profile uses a full tag and rejects shorter ones.

## 10. UTF-8, proxies/gateways, and real-world consistency

A request may traverse a client SDK, CDN, API gateway, reverse proxy, servlet filter, and finally a controller. Each hop can alter part of the representation:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant V as HMAC verifier
    participant B as Backend
    C->>C: Serialize JSON to UTF-8 bytes
    C->>C: Hash raw body bytes, build canonical UTF-8
    C->>C: HMAC and Base64URL tag
    C->>G: Signed HTTP request
    G->>G: May rewrite URI, headers, or decompress
    G->>V: Request at defined trust boundary
    V->>V: Validate and rebuild canonical UTF-8 bytes
    V->>V: Decode tag, HMAC, compare bytes
    alt MAC mismatch or ambiguous request
        V-->>C: Reject
    else Valid HMAC
        V->>V: Check signed timestamp/nonce
        V->>B: Forward exact verified payload
        B->>B: Authorize and execute business logic
    end
```

### 10.1 Common discrepancies

| Discrepancy | Cause | Mitigation |
| --- | --- | --- |
| Different default charsets | Client uses platform-default encoding; server uses UTF-8 | Specify UTF-8 explicitly on both sides |
| Composed vs. decomposed Unicode | Strings look alike, bytes differ | Choose an explicit normalization policy or preserve verbatim |
| CRLF/LF newlines | Windows/client uses different line separator | Mandate LF `0A`, no trailing newline |
| BOM | A serializer prepends `EF BB BF` | Forbid or handle explicitly per profile; e.g., forbid |
| Differing percent-encoded URIs | Proxy decodes/normalizes path/query | Sign raw target or canonicalize URI with agreed algorithm/version |
| Header value encoding | Non-ASCII field value gets converted/stripped | Restrict to ASCII or define explicit encoding profile; test gateway |
| JSON body reformatted | Proxy/SDK parses then re-serializes | Hash actual sent/received bytes; never re-serialize after signing |
| Content-Encoding | Gateway gzips/decompresses | Pin bytes before/after decompression in contract and check policy |
| HTTP/2 → HTTP/1.1 | Pseudo-headers/request-line differ | Build canonical from semantic fields at trust boundary; do not assume identical wire bytes |
| Library decodes malformed bytes | Substitutes U+FFFD | Reject malformed UTF-8, never silently repair |
| Header duplication | Client/gateway/backend pick different values | Reject duplicate signed headers at an observable boundary |
| Self-asserted canonical/text | Server verifies one copy, processes another | Rebuild from real HTTP request |
| Base64 vs. Base64URL | Different alphabet and padding | Validate exact encoding; never try multiple formats arbitrarily |

### 10.2 HTTP Content-Encoding and compression

With `Content-Encoding: gzip`, a client might sign compressed bytes or uncompressed bytes—**these are two different contracts**.

Profile `hmac-utf8-v1` in this lesson accepts only uncompressed raw JSON UTF-8 (or identity per policy). This eliminates ambiguity where "the sender signs compressed bytes while the receiver hashes decompressed bytes." If production needs gzip, version the profile, cap decompression resources, bind Content-Encoding, and verify the backend processes the exact verified payload.

Do not assume gzip, transfer chunking, or HTTP/2 DATA framing alters "UTF-8 encoding"; they are separate processing layers. HMAC must sign the **exact bytes at the chosen boundary**.

## 11. Timestamp, nonce, rotation, and authorization remain independent

Valid UTF-8 does not automatically make a request secure. A request signed with exact bytes can still be a replay or an unauthorized action.

### 11.1 Anti-replay

Timestamp and nonce must reside inside the HMAC-protected canonical bytes. The server validates the timestamp within an allowed window, e.g., ±300 seconds, then claims the nonce via an **atomic insert-if-absent** operation in a shared replay store.

For a request with a timestamp 300 seconds in the future received very early, that request may remain valid for nearly 600 seconds from the first claim. Nonce storage TTL must cover the entire validity period plus an appropriate margin. Use Redis `SET key value NX EX ttl` if consistency requirements are met, or a durable store with a unique constraint for high-risk operations.

If the store errors, times out, fails over, or returns an indeterminate outcome, **fail closed** and skip business execution. Avoid claiming the nonce before checking HMAC so forged requests cannot exhaust state storage.

### 11.2 Key rotation and profile versions

Keys are looked up by policy tuple, for example:

```text
(clientId, keyId, audience, signingProfile)
    -> active shared secret
```

Keys must be generated from a CSPRNG and stored securely, never hardcoded in production. Key rotation may provide an explicit overlap window, yet revoked or expired keys must not be allowed to sign new requests. Never try every key until a MAC matches.

Changing UTF-8 handling (e.g., adding NFC normalization, changing URI canonicalization, adding charset in Content-Type) is a **signing protocol change**, requiring a new version, golden vectors, and anti-downgrade policy. Never use a fallback like "try UTF-8, if that fails try Latin-1" because that breaks canonical byte determinism.

### 11.3 Authentication differs from authorization and idempotency

A valid HMAC tells you the request corresponds to a server-recognized shared secret within a context. It **does not prove** the client is allowed to modify orders of every tenant. The backend must still check resource/action/tenant against the authenticated identity.

A client may retry a transaction with a fresh nonce and fresh signature; a transaction ID or idempotency key bound to signed data and a business-result store are needed to prevent duplicate side effects.

## 12. UTF-8 testing matrix for signatures

| Test case | Input or mutation | Expected result |
| --- | --- | --- |
| Basic ASCII | Canonical containing `POST` and `/v1/orders` | UTF-8 bytes match ASCII |
| Vietnamese Unicode | Body containing `"Cà phê"` | Consistent raw body bytes/digest |
| Composed/NFD | `café` vs. `cafe\u0301` | Different bytes and MAC under raw signing |
| Non-BMP | Body containing `😀` | 4-byte UTF-8 for the code point |
| Invalid byte sequence | `C3 28` | Strict decoder rejects |
| Lone surrogate | Java String with unpaired U+D800 | Strict encoder rejects |
| UTF-8 BOM | Body starting with `EF BB BF` | Rejected per example profile |
| Different charset | JSON encoded in Latin-1 while declared UTF-8 | Rejected or hash/MAC mismatch |
| LF vs. CRLF | Insert `0D` before each `0A` | Canonical bytes differ, MAC mismatch |
| Trailing LF | Append trailing newline to canonical | MAC differs |
| Default charset | Omit `StandardCharsets.UTF_8` | Test catches environment divergence |
| URI percent casing | `%c3%a9` vs. `%C3%A9` | Different raw bytes; policy decides |
| URI decode | `/caf%C3%A9` vs. `/café` text | No automatic conversion in raw-target profile |
| Header Unicode | Put arbitrary non-ASCII into signed header | Block if contract allows ASCII only |
| JSON property order | Same object, differently serialized bytes | Raw signing yields different MAC |
| JSON duplicate keys | Two `amount` keys in body | Strict parser/schema rejects |
| Content-Encoding | Gateway automatically decompresses body | Do not verify over non-contract bytes |
| Changed body amount | Mutate one body byte then keep tag | Invalid MAC |
| Signed timestamp | Change timestamp then keep tag | Invalid MAC |
| Signed nonce | Change nonce then keep tag | Invalid MAC |
| Exact replay | Keep entire request/tag | HMAC may match; nonce store rejects |
| Replay store timeout | Store fails to confirm claim | Fail closed |
| Key rotation | Use revoked key | Reject even if UTF-8 bytes are valid |
| Authorization | Valid client accesses another tenant | Authorization denies |

### 12.1 Golden test vectors

Vectors should record **hex of bytes**, not just display text:

```text
profile: hmac-utf8-v1
mac: HmacSHA256
test_secret_hex: <32-byte-test-secret>
text_composed: "café"
utf8_composed_hex: 636166c3a9
text_decomposed: "cafe\u0301"
utf8_decomposed_hex: 63616665cc81
method: POST
raw_target: /v1/orders?mode=commit
content_type: application/json
raw_body_utf8_hex: <exact-json-bytes>
body_sha256_hex: <64-lowercase-hex>
canonical_utf8_hex: <exact-join-with-LF>
hmac_tag_hex: <64-hex>
signature_base64url: <43-character-value>
```

The `<...>` slots are illustrative placeholders, **not a computed test vector**. When creating an actual suite, fill in fixed values, cross-check between Java and an independent implementation, and include negative vectors for malformed UTF-8, surrogates, normalization, newlines, and invalid Base64URL.

### 12.2 Debugging when MAC mismatches

1. Confirm signing version, HMAC algorithm, client/key ID, secret, and audience.
2. Compare **byte length and hex** of canonical input using **non-sensitive test data**.
3. Check LF/CRLF newlines, trailing LF, BOM, and field order.
4. Check raw URI percent-encoding, query ordering, actual method, and signed headers.
5. Check raw JSON bytes, Content-Encoding, Content-Type, and whether any re-serialization/normalization occurred.
6. Check composed/decomposed Unicode, strict UTF-8 validation, and default encodings.
7. Only after canonical bytes match, inspect Base64URL/hex HMAC tag encoding, padding, and byte comparison.
8. If MAC passes yet the request is rejected, inspect signed timestamp/nonce and independent authorization.

Never log secrets, expected HMACs, sensitive full raw JSON bodies, or customer PII. Use correlation IDs, profile, key ID, body byte length, and structured error codes; record diagnostic digests only after assessing leakage risks.

## 13. Hands-on exercises

**Exercise 1 — Byte-level:** Convert `"Đơn hàng"`, `"café"`, `"cafe\u0301"`, and `"😀"` to UTF-8 hex. Count bytes and explain why `String.length()` does not equal the byte count.

**Exercise 2 — LF:** Build canonical text using `String.join("\n", ...)` then switch to `System.lineSeparator()` or append a trailing newline. Compare hex and HMAC across both cases.

**Exercise 3 — Strict encoding:** Try encoding a Java String containing a lone surrogate with `getBytes(StandardCharsets.UTF_8)` vs. `CharsetEncoder.REPORT`. Why should security signatures choose fail-fast?

**Exercise 4 — Raw JSON:** Sign a JSON body containing NFC `café` and NFD `café`. If both variants should be treated identically, where must the signing profile, JSON parser, and business semantics change?

**Exercise 5 — URI:** Client signs `/v1/items/caf%C3%A9` while the gateway forwards `/v1/items/café` or `/v1/items/caf%c3%a9` to the backend. Choose the trust boundary, define the signed raw target, and write test vectors.

**Exercise 6 — Tag bytes:** From a 32-byte HMAC-SHA256 tag, produce hex, padded standard Base64, and unpadded Base64URL. Why can three different strings decode to the exact same tag bytes, and why should a verifier **accept only one format**?

**Exercise 7 — Replay:** Resend a request with identical UTF-8 bytes and original tag. Prove HMAC still matches yet the shared replay store rejects the used nonce; test store timeout as well.

**Exercise 8 — Key migration:** Design a new v2 profile using NFC normalization on a signed text field. Specify test vectors, policy/key ID, and how to reject downgrades.

## 14. Self-check questions

1. Is UTF-8 applied **before** or **after** the HMAC calculation in a canonical request?
2. Why can a 32-byte HMAC tag not be turned directly into a UTF-8 `String` for header transmission?
3. How many unpadded Base64URL and lowercase hex characters represent a 32-byte HMAC-SHA256 tag?
4. Why can `café` and `cafe\u0301` look nearly identical yet produce different MACs?
5. Why is `String.length()` not the UTF-8 byte length of a signed message?
6. What is the difference between UTF-8 encoding, Unicode normalization, and URI percent-encoding?
7. Why is a raw URI target containing `%C3%A9` not the same as directly signing the character `é` under a raw-bytes contract?
8. When using `CharsetDecoder` on JSON requests, why reject malformed UTF-8 instead of replacing with U+FFFD?
9. What happens when the client uses CRLF while the server uses LF to build canonical text?
10. Why should `URLDecoder` or default charsets not be used without an explicit signing contract?
11. How can a proxy decompressing gzip or reformatting JSON affect HMAC?
12. Do valid UTF-8 and valid HMAC by themselves prevent replay or permit the client to perform any operation?

**Key takeaway:** UTF-8 is the **contract for turning canonical text into bytes**, not a signature algorithm or an encoding for turning a binary tag into a header. In HTTP HMAC, explicitly lock down charset, newlines, BOM, Unicode normalization, raw URI/body, and trust boundaries; the server rebuilds the **exact bytes** from the request being processed, compares MACs with an active key, and then enforces anti-replay, authorization, and business idempotency.
