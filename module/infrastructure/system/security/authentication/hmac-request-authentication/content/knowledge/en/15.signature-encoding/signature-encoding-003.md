# Hex signature

**Hex signature** is a way of representing a **byte-form HMAC signature** as a base-16 character string (*hexadecimal*, or **Base16**) for transmission in an HTTP header, recording in test vectors, or comparing across systems. For example, HMAC-SHA256 produces a **32-byte tag**; when fully encoded in hex, that tag has **64 characters**.

Hex **is not a signing algorithm**, does not increase cryptographic strength, and does not replace HMAC verification. It is only a **representation format**. Both sides must agree on the exact encoding, decoding, and validation rules for the signature string; if the client uses uppercase hex or adds a `0x` prefix while the server only permits lowercase hex, a byte-accurate tag will still be rejected under the protocol contract.

This lesson belongs to the **Signature encoding** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. In this module, the HTTP client and verifier use a shared secret to compute HMAC over a **canonical request** containing the method, URI, headers, and/or body per the signing contract. Alongside agreeing on signature encoding, the system must also prevent replay via timestamps/nonces, manage key rotation, test proxies/gateways, and perform authorization separately after authentication.

> **Key takeaway:** `HMAC(secret, canonicalBytes)` returns **a byte sequence**. `HexEncode(tagBytes)` only changes the presentation. When verifying, validate the hex format, **decode back to exact tag bytes**, and compare against the server-computed HMAC. Do not replace cryptographic comparison with arbitrary hex string comparison.

## 1. Learning objectives

After this lesson, you can:

1. Explain hex encoding at the byte, bit, and ASCII character levels; distinguish an HMAC tag from the hex string representing it.
2. Compute the exact hex length for HMAC-SHA256, HMAC-SHA384, and HMAC-SHA512.
3. Explain contract choices: lowercase/uppercase hex, with/without prefix, with/without spaces, fixed length, signature placement, and header syntax.
4. Avoid bugs such as dropping leading `0`s, treating hex as an integer, confusing bytes with UTF-8, using the wrong algorithm, or accepting truncated tags.
5. Write Java 17 to generate and verify **lowercase hex** HMAC-SHA256 using JCA and `HexFormat`.
6. Build a verifier resistant to malformed signatures and integrate it with key ID, canonical request, timestamp/nonce, and key rotation.
7. Test with standard HMAC vectors, invalid-encoding test cases, and client–gateway–server flows.
8. Distinguish a valid signature from authorization to operate on a specific resource.

## 2. Hex is encoding, not hashing or MAC

### 2.1. One byte becomes two hex digits

Each byte has 8 bits, ranging in value from `0` to `255`, or `0x00` to `0xFF`. Hex uses 16 characters:

~~~text
0123456789abcdef
~~~

One hex character represents **4 bits** (*nibble*). Because a byte has 8 bits, each byte is encoded using **two hex characters**.

~~~text
Original bytes (hex notation) : 00   0f   a0   ff
High/low nibbles              : 0 0  0 f  a 0  f f
Lowercase hex string          : 000fa0ff
~~~

Concrete examples:

| Byte | Binary form | Two hex characters |
| --- | --- | --- |
| `0x00` | `00000000` | `00` |
| `0x07` | `00000111` | `07` |
| `0x0f` | `00001111` | `0f` |
| `0x10` | `00010000` | `10` |
| `0xa0` | `10100000` | `a0` |
| `0xff` | `11111111` | `ff` |

Formula:

\[
\text{hexLength} = 2 \times \text{numberOfBytes}
\]

In Java, a `byte` can be viewed as a signed value from -128 to 127. That **does not change the underlying bits**. A standard hex encoder emits the exact two digits for each byte regardless of the `byte` type's sign.

### 2.2. Hex encoding does not use a secret

~~~text
messageBytes = UTF8("Hello")
digestBytes  = SHA-256(messageBytes)
digestHex    = HexEncode(digestBytes)

canonicalBytes = UTF8(canonicalRequest)
tagBytes       = HMAC-SHA256(sharedSecret, canonicalBytes)
signatureHex   = HexEncode(tagBytes)
~~~

`digestHex` of SHA-256 and `signatureHex` of HMAC-SHA256 can both be 64 characters long, but they **do not share the same security meaning**:

- `SHA-256(message)` is an unkeyed digest; anyone who knows the message can compute it.
- `HMAC-SHA256(secret, message)` is a keyed tag; the verifier can use it to check that the message was signed by a holder of the secret.
- `HexEncode(...)` only formats the output; anyone can decode hex back to bytes.

Do not use `SHA256(secret + message)` in place of HMAC, nor treat a long hex string as proof of authentication.

## 3. Hex signature lengths of HMAC algorithms

The **full HMAC tag** length is determined by the underlying hash function, not by the secret length or HTTP body size.

| MAC Algorithm | Tag length in bytes | Full hex | Unpadded Base64URL | Java JCA |
| --- | ---: | ---: | ---: | --- |
| **HMAC-SHA256** | 32 bytes | **64 characters** | 43 characters | `HmacSHA256` |
| **HMAC-SHA384** | 48 bytes | **96 characters** | 64 characters | `HmacSHA384` |
| **HMAC-SHA512** | 64 bytes | **128 characters** | 86 characters | `HmacSHA512` |

A request using `HmacSHA256` and a **full-tag lowercase hex** contract must send **exactly 64 `[0-9a-f]` characters**. A request sending 32 characters is not a "32-byte HMAC-SHA256 signature": that is only **16 bytes after hex decoding**, meaning a truncated tag.

### 3.1. Why is tag size not key length?

A 32-byte shared secret can be used to produce:

~~~text
HMAC-SHA256(secret32Bytes, message) -> 32-byte tag -> 64 hex
HMAC-SHA384(secret32Bytes, message) -> 48-byte tag -> 96 hex
HMAC-SHA512(secret32Bytes, message) -> 64-byte tag -> 128 hex
~~~

HMAC processes the secret through the algorithm's internal construction. You cannot infer the algorithm or secret quality solely from hex string length. Tag length does not substitute for random secret provisioning, secret protection, key ID binding, or server-policy algorithm selection.

### 3.2. Does hex make HMAC "stronger"?

**No.** Hex represents the same set of bits with more ASCII characters. For HMAC-SHA256, the 32-byte binary tag contains the exact same cryptographic information as its 64 hex characters.

Nor can you infer that `64 hex chars = 64 secret bytes`. Each hex character carries only 4 bits of information, so 64 hex characters represent **256 bits** of data.

Specifically, the security of request authentication relies on secret entropy, canonicalization, endpoint protection, replay protection, key rotation, and authorization; lengthening the representation string does not fix protocol flaws.

## 4. Hex vs. Base64 and Base64URL

Hex and Base64 are both common when placing a byte tag in an HTTP header.

| Criterion | Hex/Base16 | Standard Base64 | Base64URL |
| --- | --- | --- | --- |
| Character set | `0-9a-f` (or `A-F` if chosen by protocol) | Alphanumeric, `+`, `/`, and optional `=` | Alphanumeric, `-`, `_`, optional `=` |
| Chars per 32 bytes | 64 | 44 with padding | 43 without padding |
| Human-inspectable | High, 2 chars per byte | Lower | Lower |
| Compactness | 2 chars/byte | Approx. 4 chars/3 bytes | Approx. 4 chars/3 bytes |
| Header-friendly | Yes | Yes | Yes |
| Encoding pitfalls | Casing, `0x` prefix, spaces | Padding, `+`/`/` | Padding, `-`/`_` |

Because hex is longer than Base64URL, it slightly increases header and log size. However, for HMAC-SHA256, **64 characters** is typically small relative to system header limits. The encoding choice should be decided by the **integration contract**, not chosen ad hoc by the client at send time.

### 4.1. Do not auto-detect encoding from string shape

For example, a verifier should not write:

~~~text
if signature.length == 64:
    treatAsHexOrMaybeBase64(...)
else:
    treatAsBase64(...)
~~~

Use length to **validate a value against the specified encoding**, not to **choose the encoding or cryptographic algorithm**. A `v1` protocol should fix `HmacSHA256 + lowercase hex + 64 characters`; variants requiring compatibility need a separate version and matching test suite.

### 4.2. Do not confuse secret hex with tag hex

A secret may be **distributed in hex** and decoded to bytes before being passed into HMAC:

~~~text
secretHex   = "0123456789abcdef..."  (provisioned secret)
secretBytes = HexDecode(secretHex)
tagBytes    = HMAC-SHA256(secretBytes, canonicalRequestBytes)
signature   = HexEncode(tagBytes)
~~~

Do not call `secretHex.getBytes(UTF_8)` if the secret contract states that the hex string is the **encoding of key bytes**. Those two byte derivations are completely different:

~~~text
HexDecode("3031")           -> bytes [0x30, 0x31]
UTF8("3031")                -> bytes [0x33, 0x30, 0x33, 0x31]
~~~

Likewise, **never** send the secret in an HTTP header alongside the signature. The client sends only the key ID (a non-secret identifier) and the tag; the secret resides solely with the signer and authorized verifiers.

## 5. Wire format of a hex signature

An illustrative HTTP contract places the signature in a header:

~~~http
X-Signature: b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7
~~~

The value above is a **known-answer HMAC-SHA256 test tag** (explained in section 10), not a signature for a real HTTP request.

Defining `HMAC-REQUEST-V1` for this lesson:

1. Signing algorithm: **HMAC-SHA256**.
2. Tag uses the **full 32 bytes**, no truncation.
3. Encoding: **ASCII lowercase hex** `0123456789abcdef`, **exactly 64 characters**.
4. No `0x`, `sha256=`, `:`, spaces, `\t`, newlines, or `=` padding.
5. Only **one** `X-Signature` header; duplicate headers, even with different name casing, must be rejected.
6. If another protocol chooses a `sha256=` prefix, that prefix is a **prescribed part of the syntax** requiring its own parser/version; never add or strip prefixes implicitly.
7. The signature is excluded from the **canonical bytes that produce it**; authentication-affecting metadata such as key ID, timestamp, nonce, and protocol version are signed per contract.
8. The verifier must validate exact syntax and decode to bytes, then compare **all 32 bytes** against the expected HMAC.

This contract **deliberately selects lowercase**. Hex can exist in uppercase and represent the same bytes, but if a server silently accepts both while documentation specifies only one, it creates multiple valid representations for the same tag. A single rule keeps clients, verifiers, and test vectors consistent.

### 5.1. Casing rules

The two strings:

~~~text
abcdef0123456789
ABCDEF0123456789
~~~

encode the same bytes if a decoder accepts both cases. However, under `HMAC-REQUEST-V1` here, only lowercase is a **valid format**.

Do not equate "uppercase hex can be decoded" with "the request is accepted under the contract." For systems needing legacy uppercase compatibility, publish an explicit rule such as **accepting both but canonicalizing to lowercase before storage/comparison**, after evaluating impacts on replay, caching, and signature identity.

### 5.2. Do not accept signatures missing leading zeros

Suppose the tag bytes start with:

~~~text
00 07 0f 80 ff ...
~~~

Hex must start with:

~~~text
00070f80ff...
~~~

If tag bytes are converted to an integer and `toString(16)` is called, leading `0`s may be stripped; the length will no longer be fixed. Never use `BigInteger(byteArray).toString(16)` to encode an HMAC tag:

- It can drop **leading zeros**.
- A high byte with the sign bit set can cause `BigInteger` to be interpreted as negative unless signum is explicitly specified.
- The output may lack **2 characters per byte**.

Use a **byte-to-hex** encoding library such as `HexFormat` to preserve every byte.

### 5.3. Do not separate with colons or whitespace

Display formats such as:

~~~text
b0:34:4c:61:...
b0 34 4c 61 ...
0xb0344c61...
~~~

are helpful in some debugging tools but are **invalid** under a contiguous lowercase hex contract. Never strip `:`, whitespace, or prefixes in an undocumented manner; doing so makes the format verified by both sides ambiguous.

## 6. When is the hex signature created?

The client workflow can be viewed as:

~~~mermaid
flowchart TD
    A[Build method, URI, headers, body] --> B[Select keyId and shared secret]
    B --> C[Fresh timestamp and nonce]
    C --> D[Canonicalize method, path, query, signed headers, body digest]
    D --> E[UTF-8 canonical request bytes]
    E --> F[HMAC-SHA256 secret + canonical bytes]
    F --> G[32-byte raw tag]
    G --> H[Lowercase HexEncode: 64 chars]
    H --> I[Set X-Signature and send over HTTPS]
~~~

The crucial point is to **hex-encode after computing HMAC**:

~~~text
RIGHT:
HMAC(secret, canonicalRequestBytes) -> tagBytes -> HexEncode(tagBytes)

WRONG:
HMAC(secret, HexEncode(canonicalRequestBytes))     # if contract signs raw UTF-8 bytes
HexEncode(secret) + HexEncode(canonicalRequest)    # not HMAC
SHA256(secret || canonicalRequest)                 # not HMAC
~~~

Converting the canonical request into a hex string **before signing** defines a different protocol. It is valid only if both sides explicitly publish that they sign the ASCII bytes of the hex-encoded canonical request; do not invent this extra step because HMAC already accepts raw bytes directly.

## 7. Placing a hex signature into an HTTP canonical request

Assume an orders API receives:

~~~http
POST /v1/orders?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a-k3
X-Timestamp: 1790000000
X-Nonce: 6bfb21974a08417199273b09ca49a3ec
X-Signature: <64-lowercase-hex-characters>

{"orderId":"order-42","amount":125000}
~~~

Here `X-Signature` is a placeholder. Define the canonical request as follows:

~~~text
HMAC-REQUEST-V1
POST
/v1/orders
currency=VND
audience:orders-api
content-type:application/json
x-key-id:partner-a-k3
x-timestamp:1790000000
x-nonce:6bfb21974a08417199273b09ca49a3ec
body-sha256:<64-lowercase-hex-of-raw-body>
~~~

Example rules:

- The canonical string uses **UTF-8**, lines joined by **LF**, **no trailing LF**.
- Method and canonical path/query must follow the **URI contract** shared by both client and verifier.
- Signed headers are canonicalized with lowercase names in fixed order; values are validated.
- `audience:orders-api` binds the signature to the receiving service per server policy.
- `X-Key-Id` looks up the secret and principal in the key registry; it is not a secret and does not grant permissions.
- `X-Timestamp` and `X-Nonce` are signed to support freshness/replay protection.
- Body digest is **SHA-256 of the exact raw body bytes** encoded in hex; this is an **unkeyed digest**, but protected by HMAC because the digest line sits inside the canonical request.
- `X-Signature` is the **output tag**, so it is excluded from the canonical request.

The `body-sha256:...` line also uses hex, yet serves a **different role** from `X-Signature`:

| Value | Formula | Hex output | Secret? |
| --- | --- | --- | --- |
| Body digest | `SHA256(rawBodyBytes)` | 64 characters | No |
| HMAC signature | `HMAC-SHA256(K_mac, canonicalBytes)` | 64 characters | Yes |

Although both are 64 characters, **never use the body digest as a signature** or use the HMAC tag as a body digest.

### 7.1. Changes to query, path, or headers must still be detected

Hex encoding **does not determine what gets signed**. If a contract signs only the body without method/URI, an attacker can alter the method or path while keeping the signature valid. For sensitive APIs, sign every component affecting the action, resource, tenant, and request payload.

Similarly, if an unsigned header such as `X-HTTP-Method-Override` or `X-Tenant-Id` is trusted by the handler, modifying that header can alter business behavior while HMAC still matches. Include semantics-affecting headers in the signed set, forbid them, or derive values from the trusted principal rather than self-asserted headers.

### 7.2. Handling requests without a body

A `GET` with an empty body can still include the line:

~~~text
body-sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
~~~

This is the hex SHA-256 of an **empty byte sequence**. Do not replace this digest with an empty string, `null`, or the digest of JSON `{}` unless the contract explicitly specifies it. The value is a plain digest, not an HMAC signature.

## 8. Java 17: HexFormat and JCA HMAC

Java 17 provides `java.util.HexFormat` to encode/decode byte arrays. JCA provides `javax.crypto.Mac` with `HmacSHA256`.

### 8.1. Simple byte encoding and decoding

~~~java
import java.util.HexFormat;

byte[] bytes = new byte[] {
        (byte) 0x00, (byte) 0x0f, (byte) 0xa0, (byte) 0xff
};

// HexFormat.of() defaults to lowercase hex with no delimiter.
String hex = HexFormat.of().formatHex(bytes);
assert hex.equals("000fa0ff");

byte[] decoded = HexFormat.of().parseHex(hex);
assert java.util.Arrays.equals(bytes, decoded);
~~~

If there is a leading `0x00` byte, the string has two corresponding `00` characters. `HexFormat` never strips leading zeros.

### 8.2. Helper HMAC-SHA256 → lowercase hex

~~~java
import java.security.GeneralSecurityException;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacSha256Hex {
    public static final int TAG_BYTES = 32;
    public static final int TAG_HEX_CHARS = TAG_BYTES * 2;

    private HmacSha256Hex() {}

    public static byte[] computeTag(
            byte[] secret, byte[] canonicalBytes)
            throws GeneralSecurityException {

        // Mac is stateful; do not share one instance across threads.
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonicalBytes);
    }

    public static String signHex(
            byte[] secret, byte[] canonicalBytes)
            throws GeneralSecurityException {

        byte[] tag = computeTag(secret, canonicalBytes);
        return HexFormat.of().formatHex(tag);
    }
}
~~~

`computeTag` takes the **actual secret bytes**, not the hex secret string. In production systems, secret bytes must be fetched from a secret manager/key registry for the provisioned credential—never hardcoded in source code.

### 8.3. Strict decoder for a 64-character signature

Here is a fixed full-tag HMAC-SHA256 lowercase hex example:

~~~java
import java.util.HexFormat;
import java.util.regex.Pattern;

public final class SignatureHexV1 {
    private static final Pattern FORMAT =
            Pattern.compile("[0-9a-f]{64}");

    private SignatureHexV1() {}

    public static byte[] decodeStrict(String input) {
        if (input == null || !FORMAT.matcher(input).matches()) {
            throw new IllegalArgumentException("Invalid signature format");
        }

        byte[] decoded = HexFormat.of().parseHex(input);
        if (decoded.length != HmacSha256Hex.TAG_BYTES) {
            throw new IllegalArgumentException("Invalid signature format");
        }
        return decoded;
    }
}
~~~

The regex `[0-9a-f]{64}` enforces **ASCII lowercase hex** and exact length, thus rejecting:

- `ABCDEF...` (uppercase).
- `0x` or `sha256=` prefixes.
- `:`, spaces, tabs, newlines.
- Strings containing characters outside `0-9a-f` such as `g`, `O`, `l`.
- Odd character counts or lengths of 62/63/65 characters.
- Truncated signatures even if the prefix looks valid.
- Non-ASCII lookalike characters (Unicode characters resembling ASCII letters/digits).

Do not use `trim()` or `toLowerCase()` to repair input if the contract **permits only one form**. How the HTTP parser itself handles optional whitespace (OWS) at the wire boundary must be explicitly defined, and actual container/gateway behavior must be tested.

### 8.4. Verify tag by byte comparison

~~~java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;

public final class HmacSha256HexVerifier {
    private HmacSha256HexVerifier() {}

    public static boolean verify(
            byte[] secret,
            byte[] canonicalBytes,
            String presentedHex) throws GeneralSecurityException {

        final byte[] supplied;
        try {
            supplied = SignatureHexV1.decodeStrict(presentedHex);
        } catch (IllegalArgumentException malformed) {
            return false;
        }

        byte[] expected = HmacSha256Hex.computeTag(
                secret, canonicalBytes);

        return MessageDigest.isEqual(expected, supplied);
    }
}
~~~

**Why compare bytes instead of strings?** A hex string is a textual representation of tag bytes; comparing with `String.equals` may exhibit timing characteristics dependent on the differing position. After format validation and decoding, `MessageDigest.isEqual` is the appropriate Java API for byte comparison of cryptographic outputs.

Checking format length before running HMAC is acceptable because the contract tag length is public information. The verifier still needs protection against abuse/DoS, while avoiding revealing key/secret status via overly detailed response differences.

### 8.5. Integrating the canonical HTTP request

The snippet below uses the LF-delimited contract described in section 7:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.HexFormat;

public final class CanonicalHttpV1 {
    private CanonicalHttpV1() {}

    public static byte[] toBytes(
            String method,
            String canonicalPath,
            String canonicalQuery,
            String contentType,
            String keyId,
            long timestampSeconds,
            String nonce,
            byte[] rawBody) throws GeneralSecurityException {

        String bodySha256 = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(rawBody));

        // method/path/query/header parameters are already validated
        // per contract and contain no CR/LF.
        String canonicalText = String.join("\n",
                "HMAC-REQUEST-V1",
                method,
                canonicalPath,
                canonicalQuery,
                "audience:orders-api",
                "content-type:" + contentType,
                "x-key-id:" + keyId,
                "x-timestamp:" + timestampSeconds,
                "x-nonce:" + nonce,
                "body-sha256:" + bodySha256);

        return canonicalText.getBytes(StandardCharsets.UTF_8);
    }
}
~~~

The client can sign:

~~~java
byte[] canonical = CanonicalHttpV1.toBytes(
        "POST",
        "/v1/orders",
        "currency=VND",
        "application/json",
        "partner-a-k3",
        1790000000L,
        "6bfb21974a08417199273b09ca49a3ec",
        rawBody);

String signatureHeader =
        HmacSha256Hex.signHex(secretBytes, canonical);
// Send X-Signature: signatureHeader over HTTPS.
~~~

The server can use the same function to build canonical bytes from the **received request** and check:

~~~java
boolean macValid = HmacSha256HexVerifier.verify(
        secretFromKeyRegistry,
        canonicalFromReceivedRequest,
        presentedSignatureHeader);
~~~

**Important limitations:** The example does not parse HTTP wire bytes, resolve secrets, prevent replay, or enforce authorization. `method`, `canonicalPath`, `canonicalQuery`, `contentType`, `keyId`, and `nonce` must be validated independently. Never allow CR/LF, duplicate headers, ambiguous query/path strings, or unnormalized values to break the line-delimited format. Execute business logic **only after** HMAC, freshness, the replay gate, and authorization all succeed.

## 9. A hex string is untrusted input

### 9.1. Validate format before decoding

For an HMAC-SHA256 hex tag, the verifier should require:

~~~text
signature != null
signature.length() == 64
every character is one of: 0123456789abcdef
decoded bytes length == 32
~~~

These steps prevent a "flexible" decoder from inadvertently accepting multiple representations or wrong-length tags. Never strip whitespace, accept empty tags, compare prefixes, or ignore delimiters not present in the contract.

### 9.2. Do not try multiple algorithms to find a matching signature

Avoid doing:

~~~text
if length == 64:
    try HmacSHA256
else if length == 96:
    try HmacSHA384
else:
    try every secret and algorithm
~~~

The algorithm and format must be selected **from the server-controlled protocol version and key record**. Hex length is used to **verify that the request matches the chosen algorithm**, not to let the client dictate the algorithm.

If multiple algorithms must be supported during a migration window, explicitly configure `keyId → algorithm, version, secretRef, status, audience`. The verifier computes the expected tag solely with the allowed algorithm of the selected record.

### 9.3. Do not allow partial tag checks

~~~text
BAD: expectedHex.startsWith(presentedHex)
BAD: compare only first 8 hex characters
BAD: suppliedTag.substring(0, expectedLength)
~~~

This turns a full-length MAC into an unexpectedly short tag. Specialized protocols may define a **truncated HMAC** with an explicit length and dedicated security analysis, but that must be a **new contract**. For the illustrative API, use **all 32 bytes** and reject any truncated tag.

### 9.4. Do not use a hex signature as a unique request ID

An HMAC signature is the authentication result over signed bytes. If two requests share the same canonical bytes, timestamp, and nonce, they will have the same tag. However:

- An attacker can replay the exact request with the same signature.
- Multiple requests may use different keys/versions.
- Each credential has its own namespace and rotation schedule.
- Relying solely on the tag as an idempotency key is insufficient when business semantics must distinguish transactions.

Therefore, replay protection needs signed timestamps/nonces and a replay store; business idempotency needs an event/operation ID and corresponding store.

## 10. Testing the algorithm with RFC 4231 reference vectors

Before testing HTTP canonicalization, confirm that the HMAC primitive works properly on fixed byte sequences. **RFC 4231** provides test vectors for HMAC-SHA224/256/384/512.

**HMAC-SHA256 test case 1:**

~~~text
Key:          20 bytes, each byte = 0x0b
Data:         ASCII "Hi There"
Expected tag: 32 bytes
Expected hex (64 characters):
b0344c61d8db38535ca8afceaf0bf12b
881dc200c9833da726e9376c2e32cff7
~~~

The two `Expected hex` lines must be **joined directly without newlines or spaces**. The repeated `0x0b` key pattern is a **test input**, not a recommendation for production key provisioning.

### 10.1. Java known-answer test

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

byte[] key = new byte[20];
Arrays.fill(key, (byte) 0x0b);

byte[] message = "Hi There"
        .getBytes(StandardCharsets.US_ASCII);

String expected =
        "b0344c61d8db38535ca8afceaf0bf12b"
      + "881dc200c9833da726e9376c2e32cff7";

String actual = HmacSha256Hex.signHex(key, message);

if (!expected.equals(actual)) {
    throw new AssertionError("HMAC-SHA256 hex KAT failed");
}
~~~

If this test PASSES while the HTTP signature fails, inspect the **actual shared secret**, canonical request bytes, field order, LF delimiters, URI/query, signed headers, body digest, timestamp, and gateway; do not assume the bug lies in hex encoding.

### 10.2. HMAC-SHA384 follows the same hex rules

If a contract selects `HmacSHA384`:

~~~text
Expected tag length: 48 bytes
Full hex length:     96 characters
Allowed lowercase:  [0-9a-f]{96}
~~~

RFC 4231 HMAC-SHA384 test case 1 vector:

~~~text
afd03944d84895626b0825f4ab46907f
15f9dadbe4101ec682aa034c7cebc59c
faea9ea9076ede7f4af152e8b2fa9cb6
~~~

This is 96 characters when joining the three lines. Replacing `HmacSHA256` with `HmacSHA384` requires updating **algorithm, tag length, regex, test vectors, and key/policy metadata** together. Do not simply change the algorithm name while still expecting 64 hex characters.

### 10.3. Leading-zero test

Test the encoder/decoder independently:

~~~java
import java.util.HexFormat;
import java.util.Arrays;

byte[] bytes = { 0x00, 0x00, 0x01, (byte) 0xff };
String hex = HexFormat.of().formatHex(bytes);

assert hex.equals("000001ff");
assert Arrays.equals(
        bytes, HexFormat.of().parseHex(hex));
~~~

If an implementation outputs `1ff`, it has **lost byte data** by treating the bytes as an integer rather than properly encoding a byte array.

## 11. Which data items are hex-encoded in an HTTP protocol?

In an HMAC protocol, **multiple values may use hex yet have different meanings**:

| Value | Example representation | Who creates it? | Secret? |
| --- | --- | --- | --- |
| `X-Signature` | Hex of HMAC tag | Signed by client; recomputed by verifier | Not the shared secret, though replayable |
| Body digest | Hex of `SHA-256(rawBody)` | Computed by client/server from body | No |
| Nonce | Hex of 16 random bytes | Client | Not secret, but must be unpredictable and unique |
| Key ID | Name or identifier string (may contain hex) | Credential provisioning system | Typically no |
| Shared secret stored in hex | Hex of key bytes | Secret provisioning/manager | **Yes**, must be protected |
| Request ID | May be a hex UUID/random ID | Client/gateway | Not inherently proof of authentication |

### 11.1. Nonce hex is not signature hex

For example:

~~~http
X-Nonce: 6bfb21974a08417199273b09ca49a3ec
X-Signature: <64-lowercase-hex-hmac-tag>
~~~

`X-Nonce` has 32 hex characters because it represents a **16-byte nonce**; `X-Signature` has 64 hex characters because it represents a **32-byte HMAC-SHA256 tag**. Although both use the same character set, the two fields have different purposes and validation criteria.

The nonce must be signed by HMAC and the server must prevent reuse via a replay store. Hex encoding confers neither randomness nor uniqueness; the **nonce generator and enforcement flow** determine nonce quality.

### 11.2. Never log secret hex

Hex makes binary bytes readable, which also makes **secrets easy to copy**. Every secret—whether in hex, Base64, or a byte array—is confidential. Never log or send secrets in responses/errors. `X-Signature` is not a long-term secret, yet an **unexpired signed request can be replayed**, so full requests containing tags/timestamps/nonces and sensitive bodies should likewise not be logged in unprotected environments.

## 12. HTTP header parsing and proxies/gateways

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway / Reverse proxy
    participant V as HMAC verifier
    participant P as Replay store / Authorization

    C->>G: HTTPS + hex X-Signature + keyId/time/nonce
    Note over G: May alter HTTP version, header casing, whitespace, or URI
    G->>V: Forwarded request
    V->>V: Parse single header and validate lowercase hex
    V->>V: Build canonical bytes and expected HMAC
    V->>V: Decode hex to 32 bytes, compare
    V->>P: Fresh timestamp/nonce, then principal/permission
    P-->>C: Accept or reject
~~~

### 12.1. Header names and header values differ

In HTTP, **header field names are case-insensitive**. Forms like:

~~~http
X-Signature: abcdef...
x-signature: abcdef...
~~~

have the same header name. However, the **hex value** must follow the format prescribed by the protocol. If the contract mandates lowercase hex, a proxy **must not arbitrarily convert the signature value to uppercase** and expect the verifier to accept it.

If a request simultaneously contains:

~~~http
X-Signature: aaaa...
x-signature: bbbb...
~~~

duplicate headers must be rejected rather than taking the "first value" in the verifier while middleware takes the "last value." The HTTP adapter needs to detect duplicate values/case variants at the trust boundary.

### 12.2. Whitespace, line folding, and combined values

A proxy or HTTP library may trim optional whitespace around a header value. Thus the contract should specify how the **value received by the verifier from the HTTP parser** is validated. For example, accept only **64 hex characters without spaces** in the parsed value; if the parser modifies OWS, that must be tested consistently.

Invalid values:

~~~http
X-Signature: b034...cff7,
X-Signature: b034...cff7 extra
X-Signature: b034...cff7,deadbeef
~~~

Commas are outside the hex regex and are rejected. Headers containing CR/LF injection or obsolete line folding must also be rejected by the parser/gateway; the verifier must not join multiple lines into an uncontracted tag.

### 12.3. When a gateway rewrites URI or body

A hex signature may be **forwarded intact**, yet the canonical request at the backend will still differ from what the client signed if the proxy:

- Alters path prefixes or trailing slashes.
- Decodes percent-escapes, sorts queries differently, or drops duplicate parameters.
- Modifies `Content-Type` or signed headers.
- Parses and re-serializes the JSON body.
- Decompresses or alters content representation.
- Uses a different authority/host when the contract signs the external hostname.

Therefore, "the `X-Signature` header still has 64 hex characters" **does not prove the signature must be valid**. HMAC must be verified over accurate canonical bytes at a defined trust boundary.

### 12.4. Two verification architectures

**Verifier at gateway:** The gateway checks HMAC on the external request before rewriting. After authentication, the gateway passes the principal/trusted context over a protected internal connection; the backend must never trust a self-asserted `X-Authenticated-User` header from the Internet. Mapping from the signed request to the final handler must be controlled.

**Verifier at backend:** The gateway must preserve signed components or apply a contract mapping understood by both client and backend. Never trust client-supplied `X-Original-URI` or `X-Forwarded-*` headers as the source for reconstructing the original request.

In both architectures, enforce header and body size limits, validate HTTP framing, and prevent parser differentials/request smuggling. Encoding the tag as hex does not alter those responsibilities.

## 13. Key rotation and encoding migration

### 13.1. Key ID selects algorithm and secret

An illustrative key record:

~~~yaml
keyId: partner-a-k3
principalId: partner-a-service
audience: orders-api
macAlgorithm: HmacSHA256
signatureEncoding: lowercase-hex
signatureLengthBytes: 32
secretRef: secrets/orders/partner-a/k3
status: ACTIVE
~~~

This is **server-side registry data**, not headers for the client to self-assert. The verifier must look up the exact `keyId` and check algorithm/encoding/version/audience/status before using the secret.

Never let a client send:

~~~http
X-Signature-Algorithm: none
X-Signature-Encoding: permissive
~~~

and have the server obey it. Algorithm/encoding are chosen by **contract and server-managed policy**, not arbitrary caller requests.

### 13.2. Key rotation does not require changing encoding

During rotation, there may exist:

~~~text
partner-a-k2 -> secret v2, RETIRING, HmacSHA256, lowercase hex
partner-a-k3 -> secret v3, ACTIVE,   HmacSHA256, lowercase hex
~~~

Both use one encoding, yet each `keyId` selects a **different secret**. When switching key IDs, the client must compute a **new tag** with the corresponding secret. Never swap the secret under the same key ID and make the server blindly try both secrets.

### 13.3. Migrating from hex to Base64URL

If a group of clients needs Base64URL, you can publish:

~~~text
HMAC-REQUEST-V1 -> HmacSHA256, lowercase hex, 64-char tag
HMAC-REQUEST-V2 -> HmacSHA256, unpadded Base64URL, 43-char tag
~~~

Both versions need server/key-record version selection rules, separate test vectors, and a deprecation schedule for V1 if needed. In both cases, the raw HMAC tag remains **32 bytes**, unless the algorithm changes.

If the protocol version is a header like `X-Signature-Version`, it must be bound into the canonical bytes or into a context/key record that an attacker cannot alter to cause confusion. Do not fall back to "try hex, if it fails try Base64" unless the version explicitly specifies that.

### 13.4. Migrating HMAC-SHA256 to HMAC-SHA384

This is a **MAC algorithm** change, not just an encoding change:

~~~text
HmacSHA256 -> 32 bytes -> 64 lowercase hex
HmacSHA384 -> 48 bytes -> 96 lowercase hex
~~~

The verifier must select the algorithm from the key record/contract. A request sending 64 hex characters under a full-tag HmacSHA384 policy must be rejected for wrong tag length rather than falling back to HmacSHA256.

## 14. Timestamp/nonce: valid hex does not prove a fresh request

A signed request containing:

~~~http
X-Key-Id: partner-a-k3
X-Timestamp: 1790000000
X-Nonce: 6bfb21974a08417199273b09ca49a3ec
X-Signature: <valid-64-character-lowercase-hex-tag>
~~~

can be **captured and replayed verbatim** by an attacker. The hex string remains valid, and HMAC still matches the same canonical bytes. Therefore the verifier must check:

1. Signed timestamp is within the acceptance window.
2. Key record is active, matches audience/algorithm, and is not revoked.
3. HMAC matches the **full byte tag** for the corresponding secret.
4. Signed nonce is recorded in a **shared replay store** using an atomic put-if-absent operation, **after MAC succeeds**.
5. Reused nonces are rejected; nonce TTL must cover the entire period the request could remain acceptable.
6. State-mutating requests need independent **idempotency**, since a legitimate client may retry with a new timestamp/nonce/signature for the same order.

**Do not use the hex signature itself as the sole replay-prevention mechanism.** A request could have alternate representations if a protocol allows uppercase/lowercase, or across key/version rotation. Use signed identifiers such as a nonce scoped to credential/audience namespaces and an explicit request-age policy.

## 15. Authentication and authorization remain independent

Suppose a client is provisioned `partner-a-k3` to operate on tenant A. The client uses its real secret to sign:

~~~http
DELETE /v1/tenants/tenant-B/orders/42 HTTP/1.1
X-Key-Id: partner-a-k3
X-Timestamp: 1790000000
X-Nonce: 6bfb21974a08417199273b09ca49a3ec
X-Signature: <correct-lowercase-hex-hmac-tag>
~~~

The hex value may be an exact 64 characters and HMAC may be completely valid. Yet that **does not prove client A is permitted to delete tenant B's order**.

- **Signature format validation**: Is the string in valid hex format?
- **HMAC authentication**: Does the tag match the secret for the canonical bytes?
- **Freshness/replay**: Are timestamp, nonce, and key lifecycle still valid?
- **Authorization**: Does the principal from the key record have permission for `DELETE` on tenant B's order?

Before the handler executes, all four layers must pass appropriately. Never treat client-supplied `X-Tenant-Id` or `X-Role` headers as access permissions, even if those headers are HMAC-signed. HMAC protects the caller's **claim/request**, it does not authorize the contents of that request.

## 16. Hex signature test matrix

The test suite should separate **encoder/decoder unit tests**, **HMAC known-answer tests**, **signature verifier tests**, and **HTTP end-to-end tests**.

| Group | Test case | Expected |
| --- | --- | --- |
| Encoding | Byte `00` | Hex `00`, leading zero preserved |
| Encoding | Byte `0f` | Hex `0f`, full 2 characters |
| Encoding | Byte `a0` or `ff` | Hex `a0` or `ff` |
| Encoding | `00 0f a0 ff` | Hex `000fa0ff` |
| Encoding | Decode then re-encode | Matches original lowercase hex exactly |
| KAT | RFC 4231 HMAC-SHA256 case 1 | Exact 64-character hex |
| KAT | RFC 4231 HMAC-SHA384 case 1 | Exact 96-character hex |
| Length | HMAC-SHA256 32-byte tag | 64 characters |
| Length | HMAC-SHA384 48-byte tag | 96 characters |
| Length | HMAC-SHA512 64-byte tag | 128 characters |
| Invalid input | `null` signature | Reject |
| Invalid input | Empty string | Reject |
| Invalid input | 63-character string | Reject |
| Invalid input | 65-character string | Reject |
| Invalid input | Tag truncated to 32 characters | Reject |
| Invalid input | Contains `g` or `O` | Reject |
| Invalid input | Uppercase `ABCDEF` | Reject under lowercase-only V1 |
| Invalid input | Mixed case | Reject under V1 |
| Invalid input | Has `0x` or `sha256=` prefix | Reject under V1 |
| Invalid input | Has `:` or space between bytes | Reject |
| Invalid input | Has leading/trailing whitespace | Reject per parsed-header contract |
| Invalid input | Has non-ASCII lookalike | Reject |
| Invalid input | Duplicate `X-Signature` header | Reject ambiguous request |
| Correct MAC | Secret bytes, canonical bytes, tag all valid | Tag matches; proceed to freshness |
| Wrong secret | Tag computed with another secret | Reject |
| Wrong algorithm | HmacSHA256 tag under HmacSHA384 contract | Reject per key record/policy |
| Wrong body | Modify raw body, keep signature | HMAC fails |
| Wrong method | `POST` to `DELETE`, keep signature | HMAC fails |
| Wrong path/query | Modify signed URI, keep signature | HMAC fails |
| Wrong header | Modify signed key ID/timestamp/nonce | HMAC fails or invalid credential |
| HTTP proxy | Gateway changes casing of header name `X-Signature` | Header matched identically; value keeps exact hex |
| HTTP proxy | Gateway uppercases hex value | Reject under strict lowercase V1 |
| HTTP proxy | Gateway rewrites path/body | Canonical bytes must follow contract; reject if mismatched |
| Replay | Resend exact signed request | Subsequent attempt rejected at nonce store |
| Concurrent replay | Two nodes receive same nonce | At most one request passes replay gate |
| Revocation | Tag valid with revoked secret | Reject |
| Rotation | Valid K2/K3 overlap | Each key ID uses its own secret |
| Authorization | Valid MAC for another tenant | Authentication may pass; authorization denies |
| Cross-service | Bring orders tag to billing | Reject because key audience/contract mismatches |

### 16.1. Fuzz format before business logic tests

A useful set of format inputs:

~~~text
64 complete lowercase hex digits
63 lowercase hex digits
65 lowercase hex digits
64 uppercase hex digits
64 mixed-case characters
prefix 0x + 64 hex
sha256= + 64 hex
64 hex with one 'g' character
64 hex + newline
64 hex + '=' sign
64 hex with tab or space
two X-Signature headers
missing X-Signature header
~~~

With strict V1, **only the first item** may pass the format check; it must still pass HMAC verification and subsequent checks. Never treat "exactly 64 hex characters" as sufficient for authentication.

### 16.2. Negative tests at the canonical bytes level

With the same secret and same canonical request, `signHex` must produce the exact same hex string. Yet if one signed byte changes, the expected HMAC must change as cryptographically expected. Tests should mutate each component independently: method, canonical path, query, Content-Type, key ID, timestamp, nonce, and body hash.

Conversely, if a header like `User-Agent` is excluded from signing by contract, changing it will not alter the HMAC. That is a **protection-scope decision**, not a hex bug. Ensure unsigned headers cannot influence semantics or are protected by another trust control.

### 16.3. End-to-end tests must distinguish MAC failure from replay rejection

When resending a request solely to observe whether an encoding change breaks HMAC, the request may already have been marked by the nonce store. If a test receives `401`/`409` on the second attempt, determine **whether it was due to format, HMAC, timestamp, or replay**. Test hex decoding and HMAC in independent unit tests, then run integration tests with fresh nonces where appropriate.

## 17. Practical scenario: Java client sending webhooks with hex signature

A payment system invokes a webhook on a partner API. The signing contract specifies:

~~~text
Protocol version: HMAC-REQUEST-V1
MAC:              HmacSHA256
Signature format: lowercase hex, 64 characters
Header:           X-Signature
Signed fields:    method, path, query, audience,
                  content-type, key-id, timestamp, nonce, body-sha256
Transport:        HTTPS
~~~

### 17.1. Processing flow

1. Client builds the JSON body, keeping the **exact raw bytes** to be sent.
2. Client selects `keyId` and the corresponding active shared secret.
3. Generates a fresh timestamp and nonce; attaches them to headers.
4. Canonicalizes method, path, query, signed headers, and body digest per V1.
5. Computes HMAC-SHA256 to a 32-byte tag.
6. Encodes via `HexFormat.of().formatHex(tag)` to produce 64 lowercase characters.
7. Sends `X-Signature` and body over HTTPS.
8. Gateway preserves signed semantics or verifies before rewriting.
9. Server validates signature format, looks up the exact secret/key record, rebuilds canonical bytes, decodes tag, and compares.
10. Server checks freshness/nonce, creates principal, and authorizes before updating payment state.

### 17.2. Analysis of four common bugs

**Bug A — signature has 63 characters.**  
A client used `BigInteger.toString(16)`, dropping leading `0`s. Fix with a byte→hex encoder; do not relax the verifier to accept short tags.

**Bug B — client sends uppercase, server only accepts lowercase.**  
Decoded bytes may be identical, yet the wire format violates the contract. Fix the client to lowercase or introduce a protocol version with explicit acceptance rules. Never silently allow both without testing.

**Bug C — signature is exactly 64 characters long yet still fails.**  
Compare secret, method/path/query, header canonicalization, LF/UTF-8, raw body SHA-256, and proxy rewrites. Correct length does not guarantee a valid HMAC.

**Bug D — HMAC is valid yet the request is rejected.**  
The timestamp may be expired, nonce replayed, key ID revoked, audience wrong, or principal unauthorized. Distinguish **signature authentication** from **freshness, replay, and authorization**.

## 18. Self-practice exercises

### Exercise 1 — Encode bytes accurately

Use `HexFormat` to encode the byte array:

~~~java
byte[] input = { 0x00, 0x01, 0x0f, 0x10, (byte) 0x80, (byte) 0xff };
~~~

Compute the expected hex manually, decode it back, and confirm the byte array is preserved. Then try encoding via `BigInteger` to observe the risk of losing leading zeros or signedness issues.

### Exercise 2 — Format validation

Write JUnit tests for `SignatureHexV1.decodeStrict` to reject signatures of length 63/65, uppercase, mixed case, `0x`, whitespace, `g`, empty string, and `null`. Confirm **64 lowercase hex characters** decode to exact 32 bytes.

### Exercise 3 — Known-answer HMAC

Use the RFC 4231 vector with 20-byte `0x0b` key and ASCII data `Hi There`. Verify the HMAC-SHA256 hex output is 64 characters and matches expected. Then switch to `HmacSHA384` and verify length 96 against its corresponding reference vector.

### Exercise 4 — HTTP canonical request

Given `POST /v1/orders?currency=VND`, a fixed JSON body, `X-Key-Id`, timestamp, and nonce, compute the raw body's hex SHA-256, build LF-delimited canonical bytes, and compute the hex HMAC. Mutate one byte of path or body and verify the old tag no longer matches.

### Exercise 5 — Gateway and signature normalization

Run client → gateway → verifier with lowercase `X-Signature`. Deliberately configure middleware to uppercase the **value** or inject whitespace. Observe the verifier rejecting per contract and identify why. Also test duplicate `X-Signature` headers, including different casing of the **header name**.

### Exercise 6 — Key rotation and replay

Provision a new `keyId` for the client and use its corresponding secret to create a new signature. Verify a request signed with the old secret fails when only swapping to the new key ID. Resend a signed request with an old nonce and distinguish valid HMAC from rejection at the replay gate.

## 19. Hex signature implementation checklist

- [ ] Clearly specify HMAC algorithm, protocol version, full/truncated tag policy, and encoding in integration docs.
- [ ] HMAC tag is computed over **canonical request bytes**, not another arbitrary string.
- [ ] Full HMAC-SHA256 tag = 32 bytes = **64 hex**, SHA384 = 48 bytes = **96 hex**, SHA512 = 64 bytes = **128 hex**.
- [ ] Hex encoding preserves **two characters per byte**, including leading `00` bytes.
- [ ] Use a standard encoder like Java 17 `HexFormat`; do not encode tags via `BigInteger.toString(16)`.
- [ ] Wire format specifies lowercase/uppercase, prefix, delimiters, whitespace, and exact header name.
- [ ] Verifier validates **exact length**, character set, one-value-only header, then decodes hex into bytes.
- [ ] HMAC is compared over **full bytes** with `MessageDigest.isEqual`, never comparing prefixes or truncating tags.
- [ ] Algorithm/encoding is determined by **server contract and key record**; no blind fallback by length.
- [ ] Key ID and authentication-affecting metadata are signed and verified against a trusted registry.
- [ ] Body digest hex and signature hex are distinguished; never confuse SHA-256 body hash with MAC.
- [ ] Method, URI, signed headers, raw body, UTF-8, and LF canonicalization are strictly defined.
- [ ] Timestamp/nonce are signed; atomic replay store has TTL covering the acceptance window.
- [ ] Key rotation uses new IDs, secure secrets, revocation states, and clear overlap schedules.
- [ ] Gateway does not alter signature values or signed fields outside contract; handles duplicate headers, CR/LF, and framing per protocol.
- [ ] HTTPS/TLS protects transport; logs never leak secrets or sensitive full signed requests.
- [ ] Authentication does not replace authorization: check principal/action/resource/tenant separately.
- [ ] Have RFC 4231 known-answer tests, format fuzz tests, negative HMAC tests, and gateway integration tests.

## 20. Self-check questions

1. **Is a hex signature a separate signing algorithm?** No. Hex only represents the byte tag already produced by HMAC.
2. **How many hex characters does full HMAC-SHA256 require?** 64 characters because the tag is 32 bytes.
3. **How many hex characters does full HMAC-SHA384 require?** 96 characters because the tag is 48 bytes.
4. **Why must leading `00` in a tag be preserved?** It represents a real byte. Dropping `00` changes the byte sequence and tag length.
5. **Why should `BigInteger.toString(16)` not be used to encode HMAC?** Because it can drop leading zeros and suffer integer sign differences.
6. **Can uppercase hex decode to the same bytes as lowercase?** Yes, but a lowercase-only contract may reject uppercase to enforce a single wire representation.
7. **Is `X-Signature` included in the canonical request that generates it?** Typically no, because it is the output tag to be compared.
8. **Do body SHA-256 hex and HMAC-SHA256 signature hex serve the same purpose?** No. Body digest is unkeyed; an HMAC tag uses a secret to authenticate canonical bytes.
9. **Is an exact 64-character lowercase hex string enough for a request to be accepted?** No. HMAC, key status, timestamp/nonce, and authorization must also be checked.
10. **Can signature length be used to automatically pick HmacSHA256 vs. HmacSHA384?** No; the algorithm must be selected from the server contract/key record.
11. **If a gateway preserves the hex header but changes the signed URI, will HMAC still match?** Not necessarily; canonical bytes change so the tag can mismatch.
12. **Can a request with a valid hex signature and valid HMAC be replayed?** Yes. An atomic nonce store and signed timestamp are required.
13. **Does a valid hex signature grant access to another tenant?** No. Authorization always depends on the principal and server-side resource policy.

## 21. References

- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication.** Defines the HMAC mechanism with a shared secret and underlying hash.
- **RFC 4231 — Identifiers and Test Vectors for HMAC-SHA-224, HMAC-SHA-256, HMAC-SHA-384, and HMAC-SHA-512.** Provides known-answer tests for common HMACs.
- **RFC 4648 — The Base16, Base32, and Base64 Data Encodings.** Describes Base16 (hex), Base32, and Base64 encodings.
- **NIST FIPS 198-1 — The Keyed-Hash Message Authentication Code (HMAC).** Reference specification for the HMAC algorithm.
- **Java SE 17 — `java.util.HexFormat`, `javax.crypto.Mac`, `java.security.MessageDigest`.** APIs for hex encode/decode, HMAC computation, and digest comparison.

**Conclusion:** **A hex signature is the transport form of an HMAC tag, not a standalone authentication mechanism.** Secure integration requires specifying the exact algorithm and tag size, a single hex wire format, strict validation, byte decoding, and full HMAC comparison. Beyond that, you must still guarantee consistent canonical HTTP requests, secure shared secrets/key rotation, timestamp/nonce anti-replay, non-mutating proxies/gateways, and authorization independent of the signature.
