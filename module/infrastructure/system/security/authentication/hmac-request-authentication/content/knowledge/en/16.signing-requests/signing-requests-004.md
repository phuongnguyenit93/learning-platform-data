# Encoding the Result

## 1. Where does encoding the result fit in HTTP request signing?

In an HMAC HTTP request authentication system, the client holds a dedicated **shared secret** and follows a signing contract to build a **canonical request** from the HTTP method, URI, selected headers, and body or body digest. The client uses the secret and canonical bytes to compute the HMAC; the server reconstructs the same data and recomputes the tag for verification.

Computing the HMAC and **encoding the result** are **two completely separate steps**:

```text
Client:
  HTTP request
    └── canonicalization per contract
          └── canonical bytes (UTF-8)
                └── HMAC-SHA256(secret, canonical bytes)
                      └── MAC tag: 32 binary bytes
                            └── Base64url no-padding encoding
                                  └── X-Signature: 43 ASCII chars

Server:
  X-Signature (text)
    └── format validation + decode
          └── received tag: 32 bytes
  Actually received HTTP request
    └── reconstruct canonical bytes
          └── HMAC-SHA256(secret from credential store, bytes)
                └── expected tag: 32 bytes
                      └── compare raw tag bytes
```

The **Encoding the Result** lesson belongs to the *Signing Requests* chapter in the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The focus is on **turning the signing operation's output into a published representation**, transporting it over HTTP without corruption, and decoding it accurately at the verifier.

**Encoding does not mean encrypting for secrecy.** Anyone can decode Base64 or Base64url back into the original bytes. Security comes from the **secret unknown to attackers**, the integrity of the **canonical request**, replay checks, and authorization—never from how unreadable the signature string looks.

After this lesson, learners can:

- Distinguish **raw MAC tag**, **text encoding**, **signature header**, **canonical request input**, and shared secret.
- Choose deliberately between **hex**, **standard Base64**, and **Base64url**, understanding length, alphabet, padding, and canonical representation.
- Design an unambiguous wire contract for signatures, avoiding aliases or permissive decoders.
- Implement Java 17 from canonical bytes through raw HMAC bytes, encoding, strict decoding, and tag comparison.
- Test client–proxy/gateway–server flows with Golden vectors, malformed encodings, and signature tampering.
- Place encoding accurately within the authentication pipeline: key ID/rotation, timestamp/nonce anti-replay, verified principal, and separate authorization.

## 2. Raw MAC tag is not a text string

Suppose you run:

```java
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(secret, "HmacSHA256"));
byte[] rawTag = mac.doFinal(canonicalBytes);
```

With `HmacSHA256` and an **untruncated tag**, `rawTag` is an array of **32 binary bytes** that can take any value from `0x00` to `0xFF`. You cannot assume those bytes are valid UTF-8 text.

Wrong example:

```java
// WRONG: Binary MAC bytes are not UTF-8 text.
String signature = new String(rawTag, StandardCharsets.UTF_8);

// WRONG: Never rely on the default charset as a protocol.
String signature = new String(rawTag);
```

A UTF-8 decoder can replace invalid byte sequences with replacement characters. Afterward, `signature.getBytes(UTF_8)` **is not guaranteed to reconstruct the original tag**. Control bytes can also corrupt HTTP headers or be rejected by intermediaries.

The correct approach is to **encode the entire raw tag** using a binary-to-text encoding specified by the contract:

```java
String signature = Base64.getUrlEncoder().withoutPadding()
        .encodeToString(rawTag);
```

**Do not re-sign the `signature` string.** Base64url occurs only after HMAC has produced the tag. Changing the encoding while still decoding back to the same 32 bytes does not change the underlying cryptographic tag; however, the **wire contract can still reject** disallowed representations.

### 2.1. What gets encoded vs what gets hashed?

| Artifact | Result | Purpose |
| --- | --- | --- |
| Canonical request text | UTF-8 bytes | Input to HMAC |
| Exact body bytes | 32-byte SHA-256 digest | Binds body content into the canonical request |
| SHA-256 body digest | 64 **lowercase hex** chars in the example | Represents the body digest inside the canonical request |
| HMAC-SHA256(secret, canonical bytes) | 32 **raw MAC bytes** | Cryptographic authentication proof |
| HMAC raw bytes → Base64url | 43 ASCII chars, no padding | Transports the signing result in `X-Signature` |
| `X-Signature` on server | Decoded into 32 raw bytes | Compared against server-computed HMAC |

**Two 32-byte digests are not interchangeable:** SHA-256 of the body is an **unkeyed hash**. HMAC of the canonical request is a **keyed MAC**, which may include the computed hex body digest string. Never use SHA-256(body) instead of HMAC, and never treat the body digest as a shared secret.

## 3. Three common choices: hex, Base64, and Base64url

The same raw HMAC tag can be represented in several ways. What matters is **picking exactly one representation** per protocol version and never guessing multiple formats at the verifier.

| Property | Lowercase hex | Standard Base64 | Unpadded Base64url |
| --- | --- | --- | --- |
| Alphabet | `0-9a-f` | `A-Z a-z 0-9 + /` | `A-Z a-z 0-9 - _` |
| Length for 32-byte tag | **64** chars | **44** chars including one `=` | **43** chars |
| Replaces `+` and `/`? | Not used | May appear | Replaced with `-` and `_` |
| `=` padding | None | Present per standard encoding | **Forbidden in this contract** |
| Pros | Easy to compare with hex dumps/test logs | Common in legacy systems | Compact; avoids `+`/`/` in URLs |
| Watch out for | Case must match; longer text | `+` can turn into space in form queries; `/` has path meaning | Must handle padding and unused bits explicitly |

### 3.1. Hex encoding

Hex represents each byte using two characters from `0` to `f`, so a full HMAC-SHA256 tag is **64 characters**:

```java
String hexTag = HexFormat.of().formatHex(rawTag);
byte[] decoded = HexFormat.of().parseHex(hexTag);
```

Hex works well for **golden vectors** and raw byte inspection, yet you must not casually accept both lowercase and uppercase if the protocol mandates lowercase. Nor should you allow a `0x` prefix or spaces between bytes unless specified by the contract.

### 3.2. Standard Base64

```java
String base64 = Base64.getEncoder().encodeToString(rawTag);
byte[] decoded = Base64.getDecoder().decode(base64);
```

Every three bytes encode into four characters; output may contain `+`, `/`, and `=`. When carried in a URL query, `+` is sometimes interpreted as a space by form decoders. Standard Base64 can work **if** the contract allows it and every hop preserves the exact text, yet it must never be mixed with Base64url.

### 3.3. Unpadded Base64url

```java
String base64url = Base64.getUrlEncoder().withoutPadding()
        .encodeToString(rawTag);
byte[] decoded = Base64.getUrlDecoder().decode(base64url);
```

Per RFC 4648, Base64url replaces `+` with `-` and `/` with `_`. The `=` character may be present or omitted depending on the protocol, **so the protocol must specify it explicitly**. In this lesson, **only unpadded is accepted**.

**Why the example picks Base64url:** full HMAC-SHA256 output is 32 bytes, encoded compactly into 43 ASCII characters—convenient for headers and safer if ever placed in a URL. It does **not** make the tag cryptographically stronger than hex or Base64; all formats decode to the exact same raw bytes.

### 3.4. Never use MIME Base64 encoder for HTTP signatures

Java provides `Base64.getMimeEncoder()`, which inserts line breaks depending on output length. HTTP signatures under this contract require a **single header value free of CR/LF**. Even though an HMAC-SHA256 tag is short, using a MIME encoder for signatures violates the protocol and creates bugs if algorithms or formats change.

## 4. Padding, length, and unique canonical representation

### 4.1. Why do 32 HMAC-SHA256 bytes become 43 Base64url characters?

Padded Base64 length for `n` bytes:

```text
lengthWithPadding = 4 × ceil(n / 3)

n = 32:
  4 × ceil(32 / 3) = 4 × 11 = 44 chars

32 = 10 × 3 + 2:
  Final group has 2 bytes → one '=' padding character

Base64url no-padding:
  44 - 1 = 43 chars
```

**Signature length depends on raw tag length**, not on the number of bytes in the secret. Either a 32-byte or 64-byte HMAC key produces a **32-byte HMAC-SHA256 tag** when using the full output.

Examples of how changing the primitive alters length:

| Tag | Raw bytes | Hex | Unpadded Base64url |
| --- | ---: | ---: | ---: |
| Full HMAC-SHA256 | 32 | 64 | 43 |
| Full HMAC-SHA512 | 64 | 128 | 86 |
| Custom 16-byte protocol tag | 16 | 32 | 22 |

**Never truncate tags arbitrarily.** If a system intentionally adopts a truncated MAC, it must evaluate the security margin, specify a fixed length, and version the protocol; verifiers must never accept arbitrary-length prefixes chosen by the client.

### 4.2. Unpadded Base64url does not mean a permissive decoder

A decoder might allow `=` or ignore differences in trailing unused padding bits. For a 32-byte output, the 43rd Base64url character carries **4 meaningful bits**, while the **lower 2 bits must be 0** under canonical encoding.

To accept **only one canonical spelling** for a tag:

1. Check that the signature has **exactly 43 ASCII characters**.
2. Allow only `[A-Za-z0-9_-]`; **reject `=`**, `+`, `/`, SP/HTAB, or CR/LF.
3. Decode with `Base64.getUrlDecoder()` and require **exactly 32 raw bytes**.
4. Re-encode using `Base64.getUrlEncoder().withoutPadding()`.
5. Require the re-encoded string to **equal the original text exactly**; any difference is a noncanonical alias.
6. Only then compare the raw HMAC tag against the expected tag recomputed from the request.

Note: `String.equals` in step 5 checks **representation validity**, not cryptographic authentication. To compare tags, use `MessageDigest.isEqual(expected, received)` or an appropriate MAC byte comparison primitive; never treat successful decoding as proof of authentication.

### 4.3. Do not mix canonicalization and output encoding

```text
RIGHT:
  inputBytes = UTF8(CanonicalRequest(request))
  tagBytes   = HMAC_SHA256(secret, inputBytes)
  wireTag    = BASE64URL_NOPADDING(tagBytes)

WRONG:
  tagBytes = HMAC_SHA256(secret, Base64url(CanonicalRequest(request)))

WRONG:
  tagBytes = SHA256(secret || bodyBytes)

WRONG:
  wireTag = String(rawMacBytes, UTF-8)
```

The "WRONG" expressions violate **this example contract**. A system could design a different protocol signing encoded data, but both parties must agree precisely on which bytes are signed and use standard primitives; **never change the formula unilaterally on one side**.

## 5. Sample contract HTTP-HMAC-OUTPUT-V1

So every step can be cross-checked, we define **a dedicated learning contract** named `HTTP-HMAC-OUTPUT-V1`. It is not a default HTTP signature standard.

### 5.1. Request fixture

```http
POST /v1/invoices?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-42
X-Key-Id: rot-2026-11
X-Timestamp: 1790000000
X-Nonce: U4a26K_Qm7pT9vL2
X-Signature: <base64url-tag>

{"invoiceId":"inv-017","amount":125000}
```

In this fixture:

- `POST` and `/v1/invoices` are case-sensitive method and path, taken from the actually received request before rewrites.
- `currency=VND` is the byte-exact raw query; if an API needs query sorting or duplicate handling, it must specify that in the same contract.
- `authority:api.example.test` uses the ingress-verified external authority; never trust an unvalidated external `X-Forwarded-Host`.
- `content-type`, `x-client-id`, `x-key-id`, `x-timestamp`, `x-nonce` are signed headers. Required headers must occur exactly once; names are canonical lowercase and values follow strict syntactic rules.
- `x-client-id` and `x-key-id` locate the matching credential secret on the server, **never proving identity** before HMAC verification passes.
- `x-timestamp` and `x-nonce` appear in the signed input yet also require freshness and replay-state checks beyond HMAC.
- The body is the exact UTF-8 bytes **with no trailing newline**, before framework JSON parsing and re-serialization. The contract restricts content coding to identity.
- `X-Signature` is **not** in the signed input, since it is the output of signing.

### 5.2. 11-line canonical input

```text
HTTP-HMAC-OUTPUT-V1
POST
/v1/invoices
currency=VND
authority:api.example.test
content-type:application/json
x-client-id:merchant-42
x-key-id:rot-2026-11
x-timestamp:1790000000
x-nonce:U4a26K_Qm7pT9vL2
b3a548d02bd1a8eb783a57bfae46261276d1c3a4466e95c677fbfdc3f781296c
```

The final line is the **lowercase hex SHA-256 of the fixture body**. There are 11 lines joined by LF byte `0x0A`, **no trailing LF**, UTF-8, totaling **265 bytes**.

The exercise uses fixed values to produce a golden vector. Timestamp `1790000000` may be outside the acceptance window when calling a live API; **cryptographic golden tests** must be separated from **freshness integration tests**.

### 5.3. Output transport contract

```text
Algorithm: HmacSHA256
MAC output: raw 32 bytes, no truncation
Signature encoding: Base64url (RFC 4648 URL-safe alphabet)
Padding: forbidden (no '=')
Signature header: X-Signature
Header occurrences: exactly one
Encoded length: exactly 43 ASCII chars
Format: ^[A-Za-z0-9_-]{43}$
Canonical validation: decode then re-encode, strings must match
Comparison: raw 32-byte received tag vs server-computed tag
```

A production API might choose `Authorization: Custom-HMAC ...` instead of `X-Signature`. Wherever placed, **the header structure needs version/algorithm policy and an independent parser**, never inferring format from a few characters that resemble Base64url.

## 6. Independent golden vector: from body to raw tag and encoded output

The golden vector below uses a **public test key**, not a real credential:

```text
Key hex (32 bytes):
000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f

Body exact UTF-8:
{"invoiceId":"inv-017","amount":125000}

SHA-256(body) lowercase hex:
b3a548d02bd1a8eb783a57bfae46261276d1c3a4466e95c677fbfdc3f781296c

Canonical request:
11 lines per section 5.2; 265 UTF-8 bytes; LF; no trailing LF

HMAC-SHA256 tag bytes, hex (32 bytes):
f5a6252fec9b8a8b88af26910b26932fa83568211fc74c0f3daaf8fc5dda47af

HMAC-SHA256 tag, standard padded Base64:
9aYlL+ybiouIryaRCyaTL6g1aCEfx0wPPar4/F3aR68=

HMAC-SHA256 tag, unpadded Base64url:
9aYlL-ybiouIryaRCyaTL6g1aCEfx0wPPar4_F3aR68
```

The values above were computed independently from the exact input bytes and test key as a reference benchmark. Notice `+` → `-`, `/` → `_`, and the trailing `=` disappears; **the raw tag hex stays unchanged**.

**Four key assertions:**

1. SHA-256 of the exact body fixture matches the published hex.
2. UTF-8 canonical request is **265 bytes**, with no CRLF or trailing LF.
3. HMAC-SHA256 of canonical bytes with the test key matches the **raw tag hex**.
4. Encoding the raw tag as unpadded Base64url matches the **exact 43 characters** above.

Never merely call `sign()` and `verify()` on the same class and conclude the protocol is right. Both functions can share the same bug and still pass. Golden vectors must check **the bytes at the boundaries between canonicalization, MAC, and encoding**.

### 6.1. Pinpointing where a failure occurs

| Golden check failure | Investigate first |
| --- | --- |
| Body SHA-256 differs | JSON whitespace, charset, newline, body transform |
| Canonical input length differs from 265 | Missing/extra line, LF/CRLF, encoding, authority/header |
| Canonical bytes match, raw tag differs | Secret bytes, algorithm name, JCA provider, or input bytes passed to Mac |
| Raw tag matches, Base64url differs | Standard Base64/hex used, padding present, encoder inserting MIME line wraps |
| Text matches, server still rejects | Key ID/state, timestamp/nonce, credential lookup, authorization, or HTTP transport |
| Text differs yet decodes to same raw bytes | Noncanonical alias; enforce strict re-encode equality |

## 7. Java 17: signing and verifying HMAC results per contract

The example below is **self-contained** for running a lab on Java 17. Canonical request construction, signature encoding, and raw tag comparison live in one class so the data flow is easy to inspect. A production HTTP layer must supply fields from the **actual request received at the authentication boundary**, validating duplicate headers, raw URI/query, proxy authority, and size limits before constructing `SignedParts`.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class EncodedHmacResultV1 {
    private static final String ALGORITHM = "HmacSHA256";
    private static final String VERSION = "HTTP-HMAC-OUTPUT-V1";
    private static final int MAC_BYTES = 32;
    private static final Pattern WIRE_TAG =
        Pattern.compile("[A-Za-z0-9_-]{43}");

    public record SignedParts(
        String method,
        String rawPath,
        String rawQuery,
        String authority,
        String contentType,
        String clientId,
        String keyId,
        String timestamp,
        String nonce,
        byte[] exactBodyBytes
    ) {}

    private EncodedHmacResultV1() {}

    // Lab pins one route/authority to focus on output encoding.
    // Production adapters must enforce full HTTP validation.
    private static void validateParts(SignedParts p) {
        if (p == null || p.exactBodyBytes() == null
                || p.exactBodyBytes().length > 1_048_576) {
            throw new IllegalArgumentException("Invalid request/body");
        }
        if (!"POST".equals(p.method())
                || !"/v1/invoices".equals(p.rawPath())
                || !"currency=VND".equals(p.rawQuery())
                || !"api.example.test".equals(p.authority())
                || !"application/json".equals(p.contentType())) {
            throw new IllegalArgumentException("Unsupported request target");
        }
        if (p.clientId() == null
                || !p.clientId().matches("[A-Za-z0-9._-]{1,64}")
                || p.keyId() == null
                || !p.keyId().matches("[A-Za-z0-9._-]{1,64}")
                || p.nonce() == null
                || !p.nonce().matches("[A-Za-z0-9_-]{16,64}")
                || p.timestamp() == null
                || !p.timestamp().matches("[1-9][0-9]{0,18}")) {
            throw new IllegalArgumentException("Invalid signed header fields");
        }
        try {
            Long.parseLong(p.timestamp());
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException("Timestamp out of range", ex);
        }
    }

    public static byte[] canonicalBytes(SignedParts p)
            throws GeneralSecurityException {
        validateParts(p);
        String bodySha = HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256")
                .digest(p.exactBodyBytes()));

        String canonical = String.join("\n",
            VERSION,
            p.method(),
            p.rawPath(),
            p.rawQuery(),
            "authority:" + p.authority(),
            "content-type:" + p.contentType(),
            "x-client-id:" + p.clientId(),
            "x-key-id:" + p.keyId(),
            "x-timestamp:" + p.timestamp(),
            "x-nonce:" + p.nonce(),
            bodySha
        );
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    public static byte[] rawMac(byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        if (secret == null || secret.length < 32 || canonical == null) {
            throw new IllegalArgumentException("Invalid configured secret");
        }
        // Mac is stateful; never share a single static instance across threads.
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(secret, ALGORITHM));
        return mac.doFinal(canonical);
    }

    public static String encodeResult(byte[] rawTag) {
        if (rawTag == null || rawTag.length != MAC_BYTES) {
            throw new IllegalArgumentException("Expected 32-byte MAC");
        }
        return Base64.getUrlEncoder().withoutPadding()
            .encodeToString(rawTag);
    }

    public static byte[] strictDecodeResult(String encodedTag) {
        if (encodedTag == null
                || !WIRE_TAG.matcher(encodedTag).matches()) {
            throw new IllegalArgumentException(
                "Signature must be 43 Base64url chars without padding");
        }
        final byte[] decoded;
        try {
            decoded = Base64.getUrlDecoder().decode(encodedTag);
        } catch (IllegalArgumentException malformed) {
            throw new IllegalArgumentException(
                "Malformed Base64url signature", malformed);
        }
        if (decoded.length != MAC_BYTES
                || !encodeResult(decoded).equals(encodedTag)) {
            throw new IllegalArgumentException(
                "Noncanonical signature representation");
        }
        return decoded;
    }

    public static String sign(SignedParts p, byte[] secret)
            throws GeneralSecurityException {
        byte[] canonical = canonicalBytes(p);
        byte[] tag = rawMac(secret, canonical);
        return encodeResult(tag);
    }

    public static boolean verify(
            SignedParts p, byte[] secret, String suppliedSignature)
            throws GeneralSecurityException {
        final byte[] supplied;
        try {
            supplied = strictDecodeResult(suppliedSignature);
        } catch (IllegalArgumentException malformedSignature) {
            return false;
        }

        byte[] expected = rawMac(secret, canonicalBytes(p));
        return MessageDigest.isEqual(expected, supplied);
    }

    private static void rejectFormat(String encoded) {
        try {
            strictDecodeResult(encoded);
            throw new AssertionError("Expected format rejection");
        } catch (IllegalArgumentException expected) {
            // OK: signature does not match protocol format.
        }
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        byte[] testKey = new byte[32];
        for (int i = 0; i < testKey.length; i++) {
            testKey[i] = (byte) i; // public test key 00..1f
        }

        byte[] body = (
            "{\"invoiceId\":\"inv-017\",\"amount\":125000}"
        ).getBytes(StandardCharsets.UTF_8);

        SignedParts fixture = new SignedParts(
            "POST", "/v1/invoices", "currency=VND",
            "api.example.test", "application/json",
            "merchant-42", "rot-2026-11",
            "1790000000", "U4a26K_Qm7pT9vL2", body
        );

        byte[] canonical = canonicalBytes(fixture);
        if (canonical.length != 265) {
            throw new AssertionError("Canonical bytes changed");
        }

        String expectedRawHex =
            "f5a6252fec9b8a8b88af26910b26932f"
          + "a83568211fc74c0f3daaf8fc5dda47af";
        byte[] tag = rawMac(testKey, canonical);
        if (!Arrays.equals(
                tag, HexFormat.of().parseHex(expectedRawHex))) {
            throw new AssertionError("Golden raw HMAC differs");
        }

        String expectedBase64url =
            "9aYlL-ybiouIryaRCyaTL6g1aCEfx0wPPar4_F3aR68";
        if (!expectedBase64url.equals(encodeResult(tag))) {
            throw new AssertionError("Golden encoded tag differs");
        }
        if (!verify(fixture, testKey, expectedBase64url)) {
            throw new AssertionError("Golden signature must verify");
        }

        // Reject standard Base64, padding, whitespace, or aliases.
        rejectFormat(expectedBase64url + "=");
        rejectFormat(
            "9aYlL+ybiouIryaRCyaTL6g1aCEfx0wPPar4/F3aR68");
        rejectFormat(" " + expectedBase64url);
        rejectFormat(expectedBase64url + "\n");
        // Final char '8' has two unused low bits = 0;
        // changing to '9' creates a noncanonical alias under loose decoders.
        rejectFormat(expectedBase64url.substring(0, 42) + "9");

        // New body, old signature: tag is no longer valid.
        byte[] alteredBody = Arrays.copyOf(body, body.length);
        alteredBody[0] ^= 1;
        SignedParts changed = new SignedParts(
            fixture.method(), fixture.rawPath(), fixture.rawQuery(),
            fixture.authority(), fixture.contentType(),
            fixture.clientId(), fixture.keyId(),
            fixture.timestamp(), fixture.nonce(), alteredBody
        );
        if (verify(changed, testKey, expectedBase64url)) {
            throw new AssertionError("Tampered body must fail");
        }
        System.out.println("HMAC output encoding checks OK");
    }
}
```

### 7.1. Which parts of the example are production-ready and which are not?

The code above implements the learning contract's primitives and format accurately, yet it is **not a full HTTP authentication system**:

- `validateParts` fixes one method/route/query/authority to prevent ambiguity; production needs a trusted HTTP parser, per-endpoint policies, canonical headers, and published query/body rules.
- `SignedParts` accepts pre-extracted data and does not prove that the HTTP adapter caught **duplicate signed headers**, duplicate `X-Signature`, obs-fold, CRLF injection, or Host spoofing. Verify all of those before constructing the object.
- `verify` assumes the server looked up the right secret for `(clientId, keyId)`. Never accept a secret from the client, and never grant a principal merely because `clientId` matches a syntax pattern.
- HMAC-SHA256 shares no state across requests; the example creates a fresh `Mac` instance each time.
- `NoSuchAlgorithmException` from `Mac.getInstance` or `InvalidKeyException` from `mac.init` are system/credential failures. Never catch them and skip verification, and never fall back to HMAC-SHA1.
- `verify` returns only the MAC check result; **timestamp/nonce freshness, revocation, authorization, and idempotency** must also be enforced by the service.
- The test key in `main` is a public test fixture, not a shared secret to use in production.

### 7.2. Place encoding and decoding on the proper sides

The client should send only the **text tag** in the signature header; never pass `expectedMac`, the secret, or a canonical string from the client for the server to trust. The server will:

1. Read **a single** signature from the request after validation.
2. **Strictly decode** the text into a raw tag.
3. Look up the credential and reconstruct the canonical request from the actually received request.
4. Recompute raw HMAC bytes using the server-side secret.
5. Compare raw tags in an appropriate time-constant manner.
6. Enforce freshness/replay before creating the verified principal.

Implementations may reorder certain steps for cost optimization or information hiding, yet **no path may skip the raw MAC comparison**.

## 8. HTTP transport: headers and queries have different caveats

### 8.1. Signature in a header

```http
POST /v1/invoices?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-42
X-Key-Id: rot-2026-11
X-Timestamp: 1790000000
X-Nonce: U4a26K_Qm7pT9vL2
X-Signature: 9aYlL-ybiouIryaRCyaTL6g1aCEfx0wPPar4_F3aR68

{"invoiceId":"inv-017","amount":125000}
```

The field name `X-Signature` is **case-insensitive** per HTTP rules: `X-Signature` and `x-signature` name the same field. However, the Base64url **value** is **case-sensitive**: uppercase and lowercase letters represent distinct indices in the alphabet.

Gateway/HTTP adapter checks:

- Accept **exactly one occurrence** of the signature field; reject duplicates even with differing casing.
- Accept only **43-character** Base64url text with no padding, `+`, `/`, whitespace, or newlines.
- Never use `String.trim()` or a MIME decoder to "clean up" an out-of-contract signature; if the HTTP parser already strips standard syntactic OWS, define the boundary representation explicitly.
- Never let clients send `X-Verified-Client` or forwarded identity headers to bypass authn.
- Never include `X-Signature` itself in the signed input, as that creates a circular dependency.

### 8.2. If the signature is carried in a query string

Some systems use signed URLs: e.g., `?expires=...&sig=...`. Base64url works better in URLs than standard Base64, yet it **does not automatically solve** query canonicalization.

A dedicated signed-URL contract must specify:

- How the `sig` parameter is excluded from parameters entering the MAC **by testable rules**.
- Rejection of duplicate `sig` parameters or query parameters affecting resources/permissions.
- Identical handling of `%HH`, `+`, parameter order, absent vs empty values, and Unicode across client, gateway, and verifier.
- Timestamp/expiry and nonce or appropriate constraints limiting link reuse.
- Mitigations for URLs leaking into logs, browser history, analytics, and referrers. **Never pass a shared secret in a URL.**

This lesson places `X-Signature` in a header. Never move the tag from header to query without explicitly versioning and publishing the corresponding contract.

## 9. Gateway/proxy: when encoded signatures and signed bytes are altered

```mermaid
flowchart LR
    C["Client: canonical bytes + HMAC + encode"] -->|"HTTPS + X-Signature"| G["Gateway / ingress"]
    G --> V["Strict decode text -> raw tag"]
    G --> R["Canonicalize actually received request"]
    V --> Q{"Compare with server HMAC"}
    R --> Q
    Q --> A["Verified principal + replay protection"]
    A --> S["Service authorization"]
```

Common integration failures:

| Scenario | Root cause | Test / mitigation |
| --- | --- | --- |
| Gateway lowercases `X-Signature` header name | HTTP field names are case-insensitive | Still read header properly |
| Gateway lowercases the **tag value** | Corrupts representation and raw bytes | Signature must fail; never lowercase values |
| A client uses Base64 with `+`, `/`, `=` | Wrong wire format | Strict validator rejects; fix client |
| Proxy merges two `X-Signature` headers | Loses occurrences or creates comma-joined value | Reject duplicates before coalescing |
| Header line-wrapped (MIME wrapping/obs-fold) | Contains CRLF, parser disagreement | Block at ingress; do not strip to pass |
| Client query uses `+` instead of `-` | Form parser may turn it into a space | Accept only exact Base64url for signed URLs |
| Middleware runs `URLDecoder.decode` on signature header | Header value treated as query form | Do not form-decode signature headers |
| Gateway rewrites path/query | Server canonical bytes differ from client | Verify before rewrite or forward trusted original representation |
| Gateway replaces `Host` with internal host | Authority in input mismatches | Verify at ingress or preserve external authority |
| JSON is parsed and re-serialized | Body digest differs despite identical logical object | Hash exact bytes at the proper boundary |
| Request carries self-declared verified principal header | Identity spoofing | Gateway strips/overwrites; backend trusts only authenticated internal hops |
| System logs full signatures | Replay exposure if freshness layer fails | Redact/restrict logs and enforce replay checks |

**Note:** Base64url merely ensures characters that travel cleanly over HTTP; if a signed request is rewritten by a proxy, **perfect encoding cannot prevent a signature mismatch**. When the gateway serves as the authentication boundary, the verified principal passed to services must travel over an **authenticated channel** (such as mTLS or a verified internal assertion), never a plain header a caller can forge.

HTTP/2 and HTTP/3 change how field names and request framing are encoded on the wire, yet the signer must operate on **semantic components defined by the contract**, never signing raw HTTP/1.1 request lines or framing bytes.

## 10. Classifying errors properly: encoding vs authentication

| Symptom | Likely cause | Safe behavior |
| --- | --- | --- |
| Text tag is 42 or 44 chars | Wrong length for unpadded Base64url | Reject format before authn |
| Tag contains `=`, `+`, or `/` | Standard/padded Base64 instead of V1 Base64url | Reject format; no fallback |
| Decoder returns 32 bytes yet re-encode differs | Nonzero unused bits or noncanonical alias | Reject wire representation |
| Valid 43-char tag yet HMAC mismatches | Different secret, canonical bytes, or tampered tag | Reject authentication |
| MAC matches yet timestamp expired | Request no longer fresh | Reject freshness |
| MAC matches yet nonce already used | Replay of signed request | Reject replay |
| MAC matches yet key ID is `REVOKED` | Credential no longer valid | Reject authentication |
| MAC matches and key active yet client lacks permission | Authorization denies resource/action | Typically return `403 Forbidden` |
| JCA provider lacks `HmacSHA256` | Infrastructure cannot verify HMAC | Fail-closed; alert/readiness |
| Nonce store cannot claim | Cannot guarantee replay protection | Fail-closed for sensitive endpoints |

You may return `400` very early for malformed HTTP syntax, typically `401` when credentials fail authentication, and `403` when an authenticated principal lacks permission. For verifier infrastructure failures, return an appropriate service error rather than **faking `401` for every client** or, worse, **letting the request through**.

For debugging, separate internal logs into categories such as `INVALID_SIGNATURE_ENCODING`, `INVALID_HMAC`, `KEY_REVOKED`, `REPLAY_DETECTED`, and `AUTHZ_DENIED`. Never place raw secrets, full canonical requests containing personal data, or production signatures into broad-access logs.

## 11. Anti-replay, key rotation, and authorization: encoding does not replace these layers

### 11.1. Timestamp and nonce must be signed

Timestamp and nonce are part of the V1 signature input. The server accepts a request only when:

- Unix seconds timestamp lies within the allowed time window, e.g., ±300 seconds around server clock.
- Nonce has sufficient random entropy and has not been **claimed** previously within the same client/credential scope.
- Nonce claiming is **atomic** on a store shared across all replicas, with TTL covering the entire period the request could be accepted plus clock skew.
- **Claim the nonce only after HMAC passes.** If claimed before, an attacker without the secret could burn legitimate clients' nonces with forged requests.
- When the nonce store is down, sensitive endpoints must **fail-closed**.

**A valid Base64url tag can still be replayed**: an attacker copies the entire request, timestamp, and tag; the MAC math still holds. Replay protection comes from freshness and nonce checks, not from encoding the tag into 43 characters.

### 11.2. Key ID and rotation

The server looks up the shared secret by `(clientId,keyId)` from a trusted credential store, verifying owner, environment, algorithm policy, and `ACTIVE/REVOKED` status. Routine rotation may have an overlap window accepting the old key per approved policy; on **secret compromise**, the key must be revoked rapidly across every verifier.

**Rotation does not change the encoded length** while using full-tag HMAC-SHA256: whether the key is 32 or 64 bytes, the tag remains 32 bytes and unpadded Base64url remains 43 characters. Changing algorithm or tag size requires a new contract version, verifier updates, and compatibility tests—never accepting arbitrary lengths at runtime.

Anyone who obtains the secret can generate **new requests with fresh timestamps/nonces and completely valid Base64url tags**. Remediation requires revoking the secret, auditing transactions, and issuing a new key—not changing the encoder.

### 11.3. Authentication is not authorization

Only after HMAC, key state, timestamp, and nonce all pass can the verifier attach the verified principal from the credential record. That principal still **does not automatically have access** to every resource.

For example, `merchant-42` signs a payment request targeting `merchant-73`'s account. The HMAC and encoding can be completely valid, yet the service must check owner, scope, action, and limits, denying access (`403` or resource-hiding policy) when unauthorized.

**Idempotency** for invoice creation, payments, or transfers is a complementary control: retrying with a valid fresh request must not trigger duplicate transactions. The idempotency key / transaction ID must be bound to the signed data or an equivalent control; it replaces neither nonce nor HMAC.

## 12. Test matrix for encoding the result

The test groups below distinguish **encoding format**, **raw HMAC/tag**, and **HTTP integration/security**. In golden tests, use test-only fixed secrets; in real systems, shared secrets must be generated via CSPRNG and protected in a secret manager.

### 12.1. Pure encoding

| Test | Input or mutation | Expected |
| --- | --- | --- |
| E01 | Encode UTF-8 `foo` as unpadded Base64url | `Zm9v` |
| E02 | Encode UTF-8 `fo` | `Zm8`, no `=` |
| E03 | Encode UTF-8 `f` | `Zg`, no `==` |
| E04 | Encode hex bytes `FB FF FF` | `-___`, not `+///` |
| E05 | Encode hex byte `FF` | `_w`, not `/w==` |
| E06 | Encode 32-byte tag | Exactly **43 characters** |
| E07 | Hex of 32-byte tag | 64 lowercase characters |
| E08 | Standard Base64 of 32-byte tag | 44 characters with one `=` |
| E09 | Signature contains `+` or `/` | Reject V1 wire format |
| E10 | Signature contains `=` padding | Reject |
| E11 | Signature contains SP/HTAB/CR/LF | Reject; do not auto-trim |
| E12 | Signature contains Unicode/homoglyphs | Reject |
| E13 | Signature length 42 or 44 chars | Reject |
| E14 | Decoder returns wrong raw byte length | Reject |
| E15 | Alter unused low pad bits so loose decoder yields same bytes | Reject via re-encode equality |
| E16 | `decodeCanonicalTag(encode(raw32))` with random raw32 | Always recovers exact 32 bytes |

### 12.2. HMAC, golden vectors, and tampering

| Test | Mutation | Expected |
| --- | --- | --- |
| H01 | Hash exact body fixture | Matches `b3a548d0...781296c` |
| H02 | V1 canonical input | 11 lines, 265 UTF-8 bytes |
| H03 | Key bytes `00..1f`, HmacSHA256, canonical bytes | Raw tag matches `f5a6252f...dda47af` |
| H04 | Encode golden tag | `9aYlL-ybiouIryaRCyaTL6g1aCEfx0wPPar4_F3aR68` |
| H05 | Decode golden signature | Raw 32-byte tag matches expected hex |
| H06 | Use standard Base64 for golden raw tag | Rejected by protocol even though raw bytes match |
| H07 | Alter one byte of signed method/path/query, keep tag | Route rejects or HMAC mismatches |
| H08 | Alter `X-Client-Id`/`X-Key-Id`, keep tag | Credential rejected or HMAC mismatches |
| H09 | Alter timestamp or nonce, keep tag | HMAC mismatches |
| H10 | Alter one byte of JSON body, keep tag | Body digest/HMAC differs |
| H11 | Different secret with identical canonical request | Verification fails |
| H12 | Use `String(rawBytes, UTF_8)` instead of encoder | Fails to recover exact raw tag; test rejects |
| H13 | `X-Signature` header appears twice | HTTP adapter rejects |
| H14 | `NoSuchAlgorithmException` or `InvalidKeyException` | Fail-closed, no bypass/downgrade |

### 12.3. Gateway, replay, rotation, and authorization

| Test | Scenario | Expected |
| --- | --- | --- |
| I01 | HTTP/1.1 mixed-case `X-Signature` name | Read header accurately, preserve tag value |
| I02 | HTTP/2 lowercases header name | Signature text case untouched |
| I03 | Gateway merges two signature fields | Reject duplicates before coalescing |
| I04 | Proxy adds `=` padding or changes `-` to `+` | Reject strict wire format |
| I05 | Proxy rewrites path/query after client signs | HMAC mismatches or verify at proper boundary |
| I06 | Proxy alters Host/authority | Check trusted authority; reject spoofed forwarded host |
| I07 | Middleware re-serializes JSON | Body digest/HMAC mismatches; pick proper verify point |
| I08 | Expired timestamp with valid HMAC | Rejected by freshness |
| I09 | Verbatim request replay | Nonce already used; rejected |
| I10 | Concurrent replay of same nonce across two replicas | At most one atomic nonce claim succeeds |
| I11 | Nonce store stops responding | Sensitive endpoint fails closed |
| I12 | `REVOKED` key even with valid tag under old secret | Rejected at every verifier |
| I13 | Rotation to new secret still using HMAC-SHA256 | Tag stays 32 bytes/43 chars; matching key ID used |
| I14 | Caller sends `X-Verified-Client: admin` | No privileges granted; gateway strips spoofed header |
| I15 | Valid HMAC yet principal lacks resource permission | Authn passes, authz denies (`403`) |
| I16 | Direct backend access bypassing gateway | Test catches/prevents bypass |
| I17 | Signatures and secrets appear in access logs | Redaction/telemetry policy detects and blocks leaks |
| I18 | Client floods malformed signatures | Rate limit + metrics trigger; no business execution |

### 12.4. Additional property-based tests

For any 32-byte `rawTag`, the following invariants must hold:

```text
strictDecode(encodeResult(rawTag)) == rawTag
encodeResult(strictDecode(validText)) == validText

If malformedText fails length/alphabet/canonical checks:
  strictDecode(malformedText) -> reject

If originalSignedBytes != tamperedSignedBytes:
  signature from original must not be accepted for tampered
  (ignoring negligible MAC collision probability)
```

For HMAC request signing, combine this with permutation tests on signed headers under transformations the contract defines as equivalent. Never treat "HMACs of any two distinct inputs must differ" as an absolute mathematical certainty; MACs have finite length so collisions theoretically exist, though random forgery probability is negligibly small for full HMAC-SHA256.

## 13. Common scenarios and solutions

### A. Client uses standard Base64

The client computes the right raw HMAC yet calls `Base64.getEncoder()`. The server requires unpadded Base64url and rejects it.

**Analysis:** the bug is in **output encoding**, not necessarily the HMAC primitive or canonical request. Fix the client to use `Base64.getUrlEncoder().withoutPadding()` and test with golden vectors. Never "also try standard Base64" at the verifier once the protocol pins one format.

### B. Decodes to 32 bytes yet verifier still rejects

The signature is 43 characters using the Base64url alphabet. The decoder yields 32 bytes, yet re-encoding produces a different string.

**Analysis:** this is a **noncanonical representation** (for example, nonzero unused pad bits in the final character) and must be rejected under V1. Having the right raw length is **not enough** to prove valid wire representation.

### C. Does key rotation make signatures longer?

A team plans to switch from a 32-byte secret to a 64-byte secret and expects signatures to grow to 86 characters.

**Analysis:** **key** length does not determine **tag** length. With `HmacSHA256` and full tag, output stays **32 bytes → 43 Base64url chars**. Only changing the algorithm or tag length in a new contract alters the format.

### D. Gateway preserves Base64url cleanly yet HMAC fails

The client signs `/public/v1/invoices`; the gateway rewrites it to `/v1/invoices` before the backend verifier runs. The tag still has exactly 43 characters.

**Analysis:** the encoder is not broken. The **canonical request bytes differ** because the path changed. Verify at ingress before rewrites or pass the original request representation over a trusted channel; never decode/re-encode the tag repeatedly trying to make it match.

### E. Valid tag yet nonce already used

A request is signed properly and succeeds. Another actor copies the exact request, including the Base64url `X-Signature`, and re-sends it within the timestamp window.

**Analysis:** HMAC still passes because every signed byte is identical. The server must reject it at the **atomic nonce claim** step (plus business idempotency), rather than relying on encoding to detect replays.

### F. Treating raw tag decoding as a principal

An endpoint merely checks that `X-Signature` decodes to 32 bytes and then attaches `VerifiedPrincipal(merchant-42)`.

**Analysis:** this is an **authentication bypass**. Any caller can encode 32 arbitrary bytes. You must recompute the HMAC with the secret from the credential store, compare raw bytes, and check freshness and key status before assigning a principal.

### G. Valid HMAC yet caller lacks permission

`merchant-42` uses a valid secret to sign an invoice-creation request for `merchant-73`'s account. Seeing the signature pass, the backend skips permission checks.

**Analysis:** Base64url + HMAC only proves the credential signed those exact bytes, **granting no permission to access resources**. The service must verify principal, scope, owner/account, and business rules, denying authorization when unauthorized.

## 14. Checklist for implementing result encoding

- [ ] Distinguish **canonical input bytes**, raw MAC bytes, body digest, and wire signature text.
- [ ] Pick one format (**hex/Base64/Base64url**) per protocol version, specifying alphabet, case, padding, length, and header/query transport.
- [ ] For this lesson's full HMAC-SHA256, require **32 raw bytes** and **43 unpadded Base64url chars**; never accept truncated tags or try multiple encodings.
- [ ] Encode the output tag **after HMAC**; never use `new String(rawTag, UTF_8)` and never run HMAC over the already-encoded output string.
- [ ] Decode strictly: ASCII regex, length, raw byte length, and canonical re-encoding; reject aliases, whitespace, and padding.
- [ ] Compare raw HMAC bytes using `MessageDigest.isEqual` or an appropriate primitive; never treat "decoding succeeded" as authentication.
- [ ] Maintain **independent golden test vectors** with exact canonical bytes, SHA-256 body digest, raw HMAC hex, and expected Base64url.
- [ ] `X-Signature` appears once; it is excluded from canonical signed headers; prevent duplicates, coalescing, and CRLF.
- [ ] Signing contract binds method, URI/query, selected headers, timestamp/nonce, and body digest using byte-exact rules.
- [ ] Use high-entropy secrets provisioned per client/environment, stored in a secret manager, looked up by client ID + key ID with key state/rotation/revocation.
- [ ] Ensure ingress/gateway and backend agree on the request; never trust client-declared `X-Forwarded-*` or verified principals.
- [ ] Signed timestamp/nonce must be validated; claim nonces **atomically after valid HMAC**, failing closed when unable to verify.
- [ ] Enforce separate authorization on verified principal, scope, action, and resource; use idempotency for critical transactions.
- [ ] Test gateways, HTTP/2/3, off-alphabet Base64, key rotation, replay, provider/nonce-store failures, and monitoring/redaction.
- [ ] Use TLS and never log full signatures, secrets, or sensitive canonical requests; encoding provides no confidentiality.

**Conclusion:** *Encoding the result* is the step of **converting raw HMAC tag bytes into text for HTTP transport**, not computing the signature itself. Under this contract, the client computes HMAC-SHA256 over **canonical request bytes**, obtains **32 bytes**, and encodes them into **43 unpadded Base64url characters**; the server strictly decodes, recomputes HMAC, and **compares raw bytes**. Even when the format is completely valid, the request may proceed only after credential state, timestamp/nonce, key status, and **permissions for the action/resource** have all been verified.
