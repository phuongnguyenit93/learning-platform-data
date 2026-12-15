# HMAC signature encoding errors: Detection, handling, and secure testing

An HMAC signature can be **cryptographically accurate** yet still be rejected by the server because both sides represent it differently as text. For example, a Java client sends **unpadded Base64URL** while the API requires **padded standard Base64**; or a client accidentally Base64-encodes the **hex string of the HMAC** instead of the **32 raw MAC bytes**. In such cases, having the same shared secret, same canonical request, and same HMAC-SHA256 algorithm is not enough for communication to succeed.

Conversely, a signature with **completely valid encoding** can still have a **MAC mismatch**, because the client signed a different HTTP method, URI, signed headers, raw body, timestamp, or nonce than what the server observed. Distinguishing these two errors is an essential skill when building signed machine-to-machine APIs.

The **Encoding errors** lesson belongs to the **Signature encoding** chapter of module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. The module's scope covers designing HTTP request authentication with **HMAC and a shared secret** plus a **canonical request** (method, URI, headers, or body per contract); verifying signatures, preventing replay via timestamps/nonces, managing key rotation, testing proxies/gateways, and separating **authentication** from **authorization**. This lesson focuses on **errors occurring during signature representation/parsing** and handling them on a *fail closed* principle.

## 1. Learning objectives

After this lesson, you can:

1. Point out the differences between **raw MAC bytes**, **Base64 signatures**, **key IDs**, **shared secrets**, **body digests**, and **canonical UTF-8 bytes**.
2. Classify errors involving standard Base64/Base64URL/MIME, padding, pad bits, hex, **double encoding**, wrong charset handling, and character mutations in HTTP headers.
3. Define strict signature-acceptance rules for a protocol version without silently downgrading algorithms or guessing encoding from input.
4. Write Java 17 to validate header structure, decode, **re-encode to verify canonical form**, verify full HMAC-SHA256 using `MessageDigest.isEqual`, and distinguish system failures.
5. Diagnose encoding errors separately from **MAC mismatches** or **replays**, even when requests traverse proxies/gateways.
6. Test encoding errors with byte-level test vectors, protect logs, and preserve the authentication/authorization boundary.

## 2. Pipeline: from request data to signature header

Suppose an application protocol uses HMAC-SHA256:

\[
D=\operatorname{SHA256}(\text{rawBodyBytes})
\]

\[
C=\operatorname{UTF8}(\text{canonicalRequest containing } \operatorname{hex}(D))
\]

\[
T=\operatorname{HMAC}_{\mathrm{SHA256}}(K,C)
\]

\[
S=\operatorname{Base64}_{\mathrm{standard,padded}}(T)
\]

Where:

| Value | Data type | Purpose |
| --- | --- | --- |
| `K` | Shared secret **`byte[]`**, fetched from credential registry | Key used to compute HMAC. **Never sent** in the HTTP request. |
| `rawBodyBytes` | Received HTTP content bytes | Hashed to bind the body, not a parsed JSON object. |
| `D` | **32-byte** SHA-256 digest, usually represented as 64 hex chars | One component in the canonical request; **not a MAC**. |
| `C` | Canonical request UTF-8 bytes | Binds method, URI, signed headers, body digest, audience, timestamp, and nonce. |
| `T` | HMAC-SHA256 **32 raw bytes** | **Actual MAC** for the server to compare. |
| `S` | Base64 ASCII of `T` | MAC representation for transport in HTTP headers. |
| `X-Signature` | `v1=` concatenated with `S` | Versioned header, format defined by the application. |

Server-side intake must proceed **in reverse under strict control**:

```mermaid
flowchart TD
    A["Receive X-Signature from trusted HTTP parser"] --> B{"Single field, valid prefix, length, alphabet, padding?"}
    B -->|No| X["Reject: malformed signature"]
    B -->|Yes| C["Base64 decode → supplied tag byte[]"]
    C --> D{"Exact 32 bytes, re-encode matches original string?"}
    D -->|No| X
    D -->|Yes| E["Lookup ACTIVE keyId + valid audience/policy"]
    E --> F["Server rebuilds canonical UTF-8 bytes"]
    F --> G["Compute HMAC-SHA256 with exact secret"]
    G --> H{"Safely compare full raw tags"}
    H -->|Mismatch| Y["Reject: MAC mismatch"]
    H -->|Match| I["Check timestamp + atomic nonce claim"]
    I --> J["Authenticate client then authorize"]
```

**Encoding must never be used to establish identity.** A valid 44-character Base64 string only shows **it can decode to 32 bytes**; it does not prove the sender possesses the shared secret. Only after comparing the MAC and checking authentication criteria may the server bind a principal to the credential.

## 3. Example V1 signature acceptance contract

This lesson uses an **illustrative contract** named `HMAC-SHA256-V1`, targeting endpoint `POST /v1/orders`. It is not a mandatory standard across all HMAC protocols.

| Item | V1 rule |
| --- | --- |
| MAC algorithm | `HmacSHA256`; never take an arbitrary algorithm from client input. |
| MAC length | **Full 32 bytes**, truncated tags rejected. |
| Signature encoding | **RFC 4648 standard Base64**, characters `A–Z a–z 0–9 + /`. |
| Padding | **Mandatory**; 32-byte signature ends with **one** `=` sign. |
| Header value | Exactly `v1=<44 Base64 chars>`, totaling **47 ASCII characters**. |
| Header name | `X-Signature`; field name is case-insensitive, yet **value is case-sensitive**. |
| Field occurrence | **Exactly one** `X-Signature` under case-insensitive header name matching. |
| Version | `v1=` is the exact prefix; credential/endpoint must be configured for V1. |
| Body digest | SHA-256 over raw body bytes (no JSON re-serialization), lowercase hex in canonical request. |
| Canonical bytes | UTF-8, lines separated by LF, no trailing LF; version and audience are also signed. |
| Freshness | Signed UTC timestamp; signed CSPRNG nonce used once. |
| Secret | New credentials provisioned via CSPRNG, e.g., 32 bytes; key ID selects one ACTIVE secret. |

The formula for padded Base64 character count for `n` bytes is:

\[
L=4\left\lceil\frac{n}{3}\right\rceil
\]

For `n=32`, `L=44`. 32 bytes divide into 10 3-byte groups and 1 2-byte group; the final group requires **one `=` character**.

Do not confuse **Base64 of a 32-byte MAC** (44 chars) with **hex of a 32-byte MAC** (64 chars), or **Base64 of 64 hex chars** (88 chars). Strings that happen to share a length by coincidence **do not guarantee** they hold a valid MAC.

### Example request and canonical bytes

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a-202611
X-Timestamp: 2026-11-28T02:00:00Z
X-Nonce: Zq8DxKtUokcwPGNj3d_yvQ
X-Signature: v1=<BASE64_FULL_HMAC>

{"sku":"BK-42","quantity":2}
```

```text
HMAC-SHA256-V1
orders-api-prod
POST
/v1/orders
content-type:application/json
x-key-id:partner-a-202611
x-timestamp:2026-11-28T02:00:00Z
x-nonce:Zq8DxKtUokcwPGNj3d_yvQ
sha256:<LOWERCASE_SHA256_HEX_OF_RAW_BODY>
```

`<...>` strings are **placeholders**, not actual MACs/digests. Field names are lowercased per contract, yet **never lowercase** signature values, nonces, or key IDs. The server reads the method, raw URI, signed headers, and body bytes **actually received**, never trusting a client-asserted canonical string.

## 4. Map of common encoding errors

| Error | Example or symptom | Root cause | V1 handling |
| --- | --- | --- | --- |
| **Using Base64URL instead of standard Base64** | `-`/`_` instead of `+`/`/`; often unpadded. | Client calls `Base64.getUrlEncoder()`. | Reject unless exact 44 padded standard Base64 chars. |
| **Missing padding** | 43 chars instead of 44 for 32-byte tag. | Client calls `withoutPadding()` or strips `=`. | Reject, even if a permissive decoder could decode it. |
| **Extra/misplaced padding** | `==` at end of 32-byte tag; `=` mid-string. | Concatenation bug or size confusion. | Reject; never auto-repair the string. |
| **Noncanonical pad bits** | Two 44-char strings decode to same 32 bytes in some decoders. | Unused bits in final group are nonzero. | Decode then **re-encode and require string match**. |
| **MIME wrapping** | CRLF, tab, or space inside Base64. | Using MIME encoder/decoder. | Never use MIME decoder; reject. |
| **Double encoding** | 60 chars from Base64(UTF-8 of Base64(tag)). | Client encodes the Base64 string a second time. | Encode **once** from raw tag. |
| **Base64 of hex text** | 88 chars from Base64(64 ASCII hex chars). | Converted tag to hex before Base64. | Base64-encode **32 raw tag bytes** directly. |
| **Hex instead of Base64** | 64 chars `0–9a–f`. | SDK uses `HexFormat` instead of specified encoder. | Reject under V1; never guess encoding. |
| **Base64 of SHA-256(body)** | Also 44 chars long. | Confused unkeyed digest with HMAC. | Encoding passes, yet **MAC mismatch**. |
| **Base64 of key** | Can look like a 44-char tag. | Client sends/encodes shared secret instead of MAC. | Never send secret; MAC mismatch; treat as key-leak incident if it happens. |
| **Decoding MAC into a `String`** | Replacement char (`U+FFFD`) or charset error. | Treated 32 random bytes as UTF-8 text. | Never use `String` as an intermediate for raw tags. |
| **Changing casing of signature value** | `A` turned into `a` in Base64 string. | Lowercased entire header instead of just name. | Reject if MAC differs; never lowercase value. |
| **URL/form decoding in the wrong place** | `+` becomes a space. | Signature passed through query/form parser. | Place in header; never apply form decoding to headers. |
| **Arbitrary trim/sanitize** | Stripping spaces, CRLF, quotes before decoding. | Middleware "fixes" invalid input. | Block malformed input at HTTP ingress; verifier never guesses/repairs. |
| **Wrong prefix or version** | `V1=...`, `v2=...`, or omitted `v1=`. | Out-of-sync SDK/version. | Reject outside registered policy, no fallback. |

Some Base64URL strings happen **not to contain `-` or `_`**, so they look like standard Base64. Never infer the encoder source from a few characters: **the goal is verifying the wire value conforms to V1**, including padding, alphabet, and canonical representation. If two encoders happen to emit the **exact same string** for a tag, there is no wire difference to detect.

## 5. Three errors that look alike yet have different causes

Suppose the API returns an authentication error. Three categories must be diagnosed in order:

### 5.1. Malformed signature encoding

**Symptoms:** Missing prefix, wrong Base64 alphabet, wrong size, extra whitespace, missing padding, duplicate header. **No MAC computation is needed** to know the string violates the protocol.

```text
X-Signature: v1=...        # 43 data chars, no trailing "="
X-Signature: V1=...=       # wrong-case prefix
X-Signature: v1=...=       # hidden LF or non-alphabet character
```

Here `...` is illustrative, not complete Base64. In real systems, return a generic authentication failure externally and record a **non-sensitive** internal cause code such as `SIG_FORMAT_INVALID`.

### 5.2. Valid encoding, yet MAC mismatch

**Symptoms:** Canonical signature, decodes to 32 bytes, re-encode matches; yet `MessageDigest.isEqual(supplied, expected)` returns `false`.

Root causes typically sit **upstream** of Base64:

- Client and server use **different shared secrets** or different key IDs during key rotation.
- Differing **canonical method**: `POST` vs. `PUT`; differing raw URI/query due to proxy rewrites or percent-encoding.
- Signed headers differ in ordering or lowercase name formatting; header values trimmed or altered outside contract.
- Body bytes differ due to added newlines, JSON parse/re-serialization, decompression, charset, or BOM.
- Timestamp/nonce/audience in canonical string differ; LF vs. CRLF or trailing LF.
- Client computed **HMAC(SHA256(body))** instead of HMAC(canonical request containing SHA256(body)), or confused digest types.

**Never resolve this by trying both decoded/raw URIs, multiple secrets, or multiple algorithms until the MAC matches.** Reproduce a **non-sensitive test vector** on both sides, comparing canonical bytes and raw tags in a test environment.

### 5.3. Valid HMAC yet freshness, credential, or permission fails

**Symptoms:** MAC comparison succeeds, yet timestamp is expired, nonce was already used, key is revoked, audience differs, or client lacks permission for the action.

This **is not an encoding error**, and Base64-decoding again cannot fix it. The system must fail closed, distinguish the failing layer accurately, and prevent unauthorized side effects.

## 6. Padding bits: why does decode–reencode matter?

Base64 represents each data character using 6 bits. For **32 bytes**, the final group contains **2 bytes = 16 bits**, requiring 3 Base64 characters (18 bits); the **two unused low bits** must be 0 for a canonical representation. The remaining `=` character is padding.

Conceptual illustration:

```text
...<last char of 3-data-char group>=
                                  ^
                         2 padding bits must equal 0
```

Some decoders **ignore the value of unused bits**, meaning different text strings can decode to the exact same tag. When a protocol permits multiple representations, logging, caching, and signature checks across SDKs may behave inconsistently. Thus V1 mandates **re-encoding** all bytes and comparing against the received string:

```java
byte[] supplied = Base64.getDecoder().decode(encoded);
String canonical = Base64.getEncoder().encodeToString(supplied);
if (!canonical.equals(encoded)) {
    throw new IllegalArgumentException("Noncanonical Base64");
}
```

This is a **format** check, not a MAC check. Full 32-byte tag length and 44-character Base64 checks must still accompany it. A decoder may directly reject nonzero pad bits in a given Java version; the encode–compare step still makes the V1 rule **explicit and testable**.

## 7. Other byte-to-text mistakes Base64 cannot fix

### 7.1. `new String(rawMac, UTF_8)` is wrong

Raw MAC bytes are arbitrary binary data and may not be valid UTF-8. Converting to a Java `String` and back to `byte[]` can insert replacement characters and **lose data**:

```java
// DO NOT use for sending HMAC signatures:
String wrong = new String(rawMac, java.nio.charset.StandardCharsets.UTF_8);
byte[] corrupted = wrong.getBytes(java.nio.charset.StandardCharsets.UTF_8);

// RIGHT:
String encoded = Base64.getEncoder().encodeToString(rawMac);
byte[] restored = Base64.getDecoder().decode(encoded);
```

This snippet illustrates **data types**, without declaring `rawMac`; in integrated code, `rawMac` must be the `byte[]` from `Mac.doFinal`. Base64 enables exact byte recovery; treating raw MAC as text does not.

### 7.2. Encoding a stored **secret** differs from encoding a **signature**

Suppose Secret Manager stores a shared secret as a Base64 string for configuration convenience. The server must **decode that string into key bytes exactly once** before passing it to `SecretKeySpec`:

```java
// secretBase64 comes from trusted secure configuration,
// never from a client-sent value selecting a key.
byte[] keyBytes = Base64.getDecoder().decode(secretBase64);
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(keyBytes, "HmacSHA256"));
```

Never use:

```java
// WRONG: turns the 44 ASCII chars of the Base64-encoded key into 44 wrong key bytes.
byte[] wrongKey = secretBase64.getBytes(StandardCharsets.UTF_8);
```

Two parties both selecting `HmacSHA256` while using **different key bytes** will certainly never compute the same HMAC. With HSMs or providers supporting non-exportable keys, use a dedicated `SecretKey` instead of decoding/copying secrets into memory; provider policies must be tested separately.

### 7.3. The canonical request also has its own encoding

Even if the signature is properly Base64-encoded, if the client joins with `\r\n` while the server joins with `\n` in the canonical string, the raw MAC still differs. Similarly, never call `String.getBytes()` without a charset when the contract requires UTF-8.

This is an **encoding bug in the signed data**, distinct from a Base64 bug in the tag. When diagnosing, check both layers in order:

1. **Canonical UTF-8 bytes** fed into `Mac.doFinal`.
2. **Base64 ASCII wire value** produced from raw MAC output.

Separating layers pinpoints discrepancies quickly without weakening the production verifier.

## 8. Java 17: strict parser and HMAC-SHA256 verification

The Java 17 example below is a **self-contained runnable program** focused on encoding errors. It:

- Accepts only `X-Signature` values of **exact 47 characters** matching `v1=` + 44 padded standard Base64.
- Verifies the decoded raw tag is **exact 32 bytes**, then re-encodes to ensure canonical form.
- Uses `Mac.getInstance("HmacSHA256")`, `SecretKeySpec`, and `MessageDigest.isEqual`.
- Computes HMAC over the **canonical UTF-8 request**, including SHA-256(raw body bytes).
- Includes the RFC 4231 HMAC-SHA256 test vector and tests padding, hex, double encoding, pad bits, and modified bodies.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SignatureEncodingErrorsV1 {
    private static final String ALGO = "HmacSHA256";
    private static final String VERSION = "HMAC-SHA256-V1";
    private static final String PREFIX = "v1=";
    private static final int TAG_LEN = 32;
    private static final int B64_LEN = 44;

    private SignatureEncodingErrorsV1() {}

    public record SignedRequest(
            String method, String rawTarget, String keyId,
            String timestamp, String nonce, byte[] rawBody) {
        public SignedRequest {
            if (rawBody != null) {
                rawBody = rawBody.clone();
            }
        }
        @Override
        public byte[] rawBody() {
            return rawBody == null ? null : rawBody.clone();
        }
    }

    private static void validate(SignedRequest r) {
        if (r == null || !"POST".equals(r.method())
                || !"/v1/orders".equals(r.rawTarget())
                || r.keyId() == null
                || !r.keyId().matches("[A-Za-z0-9_-]{1,80}")
                || r.timestamp() == null
                || !r.timestamp().matches(
                        "[0-9]{4}-[0-9]{2}-[0-9]{2}T"
                        + "[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
                || r.nonce() == null
                || !r.nonce().matches("[A-Za-z0-9_-]{22}")
                || r.rawBody() == null
                || r.rawBody().length > 64 * 1024) {
            throw new IllegalArgumentException("Invalid signed request fields");
        }
        // Example limitation: regex only checks timestamp/nonce syntax;
        // verifier layer must parse time, check clock, and query nonce store.
    }

    public static byte[] canonicalBytes(SignedRequest r)
            throws GeneralSecurityException {
        validate(r);
        String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(r.rawBody()));
        String canonical = String.join("\n",
                VERSION, "orders-api-prod", r.method(), r.rawTarget(),
                "content-type:application/json",
                "x-key-id:" + r.keyId(),
                "x-timestamp:" + r.timestamp(),
                "x-nonce:" + r.nonce(),
                "sha256:" + bodyHash);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] mac(byte[] secret, byte[] data)
            throws GeneralSecurityException {
        // Example provisioning policy: production secret >= 32 bytes.
        if (secret == null || secret.length < 32) {
            throw new IllegalStateException("Invalid credential key policy");
        }
        Mac hmac = Mac.getInstance(ALGO);
        hmac.init(new SecretKeySpec(secret, ALGO));
        byte[] tag = hmac.doFinal(data);
        if (tag.length != TAG_LEN) {
            throw new IllegalStateException("Unexpected provider MAC length");
        }
        return tag;
    }

    public static String encodeSignature(byte[] rawTag) {
        if (rawTag == null || rawTag.length != TAG_LEN) {
            throw new IllegalArgumentException("Expected full HMAC tag");
        }
        return PREFIX + Base64.getEncoder().encodeToString(rawTag);
    }

    /**
     * Out-of-contract data returns null. Parser errors must not auto-"repair".
     * HTTP adapter must reject duplicate X-Signature before calling this method.
     */
    public static byte[] decodeSignature(String value) {
        if (value == null
                || !value.startsWith(PREFIX)
                || value.length() != PREFIX.length() + B64_LEN) {
            return null;
        }
        String body = value.substring(PREFIX.length());

        // 32 bytes => 43 data chars + exact single '=' sign.
        if (!body.matches("[A-Za-z0-9+/]{43}=")) {
            return null;
        }

        final byte[] supplied;
        try {
            supplied = Base64.getDecoder().decode(body);
        } catch (IllegalArgumentException malformed) {
            return null;
        }

        if (supplied.length != TAG_LEN) {
            return null;
        }
        // Also catches noncanonical padding bits if decoder is permissive.
        String canonical = Base64.getEncoder().encodeToString(supplied);
        return canonical.equals(body) ? supplied : null;
    }

    public static String sign(byte[] activeSecret, SignedRequest r)
            throws GeneralSecurityException {
        return encodeSignature(mac(activeSecret, canonicalBytes(r)));
    }

    public static boolean verify(
            byte[] activeSecret, SignedRequest received, String sigValue)
            throws GeneralSecurityException {
        byte[] supplied = decodeSignature(sigValue);
        if (supplied == null) {
            return false;
        }
        byte[] expected = mac(activeSecret, canonicalBytes(received));
        return MessageDigest.isEqual(expected, supplied);
    }

    public static void main(String[] args) throws Exception {
        // RFC 4231 test case 1: verify HMAC-SHA256 itself.
        byte[] rfcKey = new byte[20];
        Arrays.fill(rfcKey, (byte) 0x0b);
        Mac testMac = Mac.getInstance(ALGO);
        testMac.init(new SecretKeySpec(rfcKey, ALGO));
        byte[] rfcTag = testMac.doFinal(
                "Hi There".getBytes(StandardCharsets.US_ASCII));
        String expectedRfc =
                "b0344c61d8db38535ca8afceaf0bf12b"
                + "881dc200c9833da726e9376c2e32cff7";
        if (!expectedRfc.equals(HexFormat.of().formatHex(rfcTag))) {
            throw new AssertionError("RFC 4231 HMAC failed");
        }
        String encodedRfc = encodeSignature(rfcTag);
        if (encodedRfc.length() != 47
                || !Arrays.equals(rfcTag, decodeSignature(encodedRfc))) {
            throw new AssertionError("HMAC -> Base64 roundtrip failed");
        }

        byte[] secret = new byte[32]; // Fixed secret strictly FOR TESTING.
        Arrays.fill(secret, (byte) 0x5a);
        SignedRequest original = new SignedRequest(
                "POST", "/v1/orders", "partner-a-202611",
                "2026-11-28T02:00:00Z", "Zq8DxKtUokcwPGNj3d_yvQ",
                "{\"sku\":\"BK-42\",\"quantity\":2}"
                    .getBytes(StandardCharsets.UTF_8));

        String valid = sign(secret, original);
        if (!verify(secret, original, valid)) {
            throw new AssertionError("Valid signature rejected");
        }

        // Omitting padding: Java decoder may accept, yet V1 rejects.
        if (decodeSignature(valid.substring(0, valid.length() - 1)) != null) {
            throw new AssertionError("Unpadded signature accepted");
        }
        if (decodeSignature(valid + " ") != null) {
            throw new AssertionError("Trailing whitespace accepted");
        }

        // Hex of MAC is not standard Base64 of raw MAC.
        byte[] rawTag = mac(secret, canonicalBytes(original));
        String hexInstead = PREFIX + HexFormat.of().formatHex(rawTag);
        if (decodeSignature(hexInstead) != null) {
            throw new AssertionError("Hex signature accepted");
        }

        // Base64(ASCII of Base64(tag)) is double encoding.
        String once = Base64.getEncoder().encodeToString(rawTag);
        String twice = Base64.getEncoder().encodeToString(
                once.getBytes(StandardCharsets.US_ASCII));
        if (decodeSignature(PREFIX + twice) != null) {
            throw new AssertionError("Double-encoded signature accepted");
        }

        // Alter the 2 low padding bits on the 43rd Base64 character.
        // Original char has index divisible by 4 because raw tag is 32 bytes.
        String alphabet =
                "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
        int index = alphabet.indexOf(once.charAt(42));
        if (index < 0 || index % 4 != 0) {
            throw new AssertionError("Unexpected canonical padding bits");
        }
        String badPadBits = PREFIX + once.substring(0, 42)
                + alphabet.charAt(index + 1) + "=";
        if (decodeSignature(badPadBits) != null) {
            throw new AssertionError("Noncanonical pad bits accepted");
        }

        // Encoding remains valid yet signature fails because raw body changed.
        SignedRequest changed = new SignedRequest(
                "POST", "/v1/orders", original.keyId(),
                original.timestamp(), original.nonce(),
                "{\"sku\":\"BK-42\",\"quantity\":3}"
                    .getBytes(StandardCharsets.UTF_8));
        if (verify(secret, changed, valid)) {
            throw new AssertionError("Modified request accepted");
        }
        System.out.println("Signature encoding checks passed.");
    }
}
```

### How to read the example properly

- `decodeSignature` **never sanitizes input**: no `trim()`, no stripping padding, no trying Base64URL or MIME.
- `[A-Za-z0-9+/]{43}=` is only the character-shape check; decoding, checking 32 bytes, and re-encoding complete the canonical representation rule.
- `MessageDigest.isEqual` compares **raw MAC bytes**, not Base64 strings. This reduces leakage risks from early returns based on differing MAC bytes.
- `main` uses RFC 4231 to verify the MAC primitive independently, avoiding confusing algorithm bugs with encoding bugs. The **20-byte** RFC 4231 key serves only the public vector; the API's new credential policy still mandates ≥32 bytes.
- `SignedRequest` takes a snapshot of body bytes so the client cannot mutate the array after signing. When integrating large HTTP streams, cap reads and preserve the exact verified bytes.
- The code illustrates V1 rules; it **does not perform** duplicate header checks, registry lookups, timestamp windows, nonce store checks, or authorization.

**Never interpret `decodeSignature(...) != null` as successful authentication.** That is only a **format pass**. Expected HMAC and policy checks must succeed before trusting the client.

## 9. Why should String equality not be used to verify MACs?

Once a canonical Base64 representation is enforced, two Base64 strings for the same bytes match. However, using:

```java
// Do not use as the primary MAC verification mechanism:
boolean ok = expectedBase64.equals(receivedBase64);
```

ties comparison logic directly to the **text format** and may halt at the first mismatching character position. A better practice is:

```java
byte[] supplied = decodeSignature(signatureValue); // validates wire format
byte[] expected = computeExpectedHmac();            // byte[] from Mac.doFinal
boolean ok = supplied != null
        && MessageDigest.isEqual(expected, supplied);
```

This snippet is an **integration fragment**; `computeExpectedHmac` and `signatureValue` are supplied by the application. Java's `MessageDigest.isEqual` compares digest/MAC byte arrays in a manner designed to reduce dependence on the first mismatching byte; nevertheless, the full request-processing pipeline can still vary in timing due to parsing, lookups, I/O, and branching. Never claim **the entire system is strictly constant-time** merely because one comparison API is used.

For **malformed** signatures, checking length/alphabet and rejecting early is reasonable because header format is public information. Avoid response granularity that helps attackers probe key IDs, secret status, or canonical request content.

## 10. Encoding errors across HTTP headers, proxies, and gateways

**Header names** are case-insensitive; **Base64 values** are case-sensitive. Example:

```http
X-Signature: v1=...
x-signature: v1=...
```

If **both** appear, that is a duplicate of the **same field**, not two distinct signatures. The verifier must reject duplicates per policy rather than picking first/last or comma-joining.

| Infrastructure behavior | What can fail? | Required control |
| --- | --- | --- |
| HTTP/1.1 → HTTP/2/3 lowercases `X-Signature` **name**. | No error if value stays intact. | Canonicalize header names case-insensitively; HTTP/2/3 field names must be lowercase on the wire. |
| Proxy lowercases **entire Base64 value**. | Tag value changes or is rejected. | Never alter signature value; test through proxy. |
| Gateway trims OWS or merges duplicate headers. | Cannot observe exact input; verifier/backend policies may diverge. | Block duplicates and malformed headers at ingress; understand parser behavior. |
| Header contains CR, LF, or obs-fold. | Header injection/request smuggling or divergent parsing. | HTTP parser rejects malformed framing; never use MIME decoder to strip CRLF. |
| Moving signature into query parameter. | `+` may be form-decoded to space; signature leaks into URL/logs. | Prefer headers; signing via URL requires a separate Base64URL protocol and log management. |
| Gateway rewrites method/URI/query. | MAC mismatch even though Base64 is unchanged. | Sign/verify the exact canonical target at the trusted boundary. |
| Middleware parses JSON and re-serializes. | Body digest changes, MAC mismatch. | Hash raw content bytes and pass exact verified bytes forward. |
| Proxy adds/edits signed headers. | MAC mismatch or altered semantics. | Define signed-header policy, verification point, and filter order. |
| HTTP parser returns only one signature when client sent two. | Misses ambiguity/duplicates. | Catch duplicates before framework maps or coalesces headers. |

**Important note on OWS:** HTTP syntax has rules for optional whitespace; a servlet/container may already have processed OWS before the application receives the value. To strictly reject raw wire whitespace, inspect at a layer that observes raw wire data. Never claim Java code "checked the raw header" when it only received a string already normalized by an HTTP parser.

**Never trust self-declared "original signature" headers from clients.** Headers like `X-Original-URI` or `X-Authenticated-Client` are trustworthy only when the gateway strips Internet-supplied copies and generates metadata over a protected internal channel. Never verify against a self-declared original URI just to make a signature match.

## 11. Replay, key rotation, and version negotiation

### 11.1. Timestamp/nonce are not signature encoding

The same system may choose **signature = padded standard Base64** while **nonce = unpadded Base64URL**. These are two **different header values** with distinct purposes and encoding contracts.

- `X-Timestamp` is a signed UTC string checked within a window (e.g., ±300 seconds).
- `X-Nonce` is a CSPRNG-generated random value (e.g., 16 bytes = 128 bits, **22-character unpadded Base64URL**), signed verbatim and used once.
- `X-Signature` is full HMAC-SHA256 **32 bytes → 44-character padded standard Base64**.

Some SDKs accidentally apply `withoutPadding()` to **both nonce and signature** by reusing the same helper. In this V1, **nonce should be unpadded; signature must be padded**. Maintain two clearly named encoders or separate wrappers, each with dedicated tests.

A valid HMAC does not by itself prevent replay. The server must claim `(keyId, nonce)` **atomically** in a shared store after verifying the signature/timestamp and before executing side effects. If timestamps are accepted within a ±5-minute window, a request timestamped 5 minutes ahead can remain valid up to ~10 minutes from earliest receipt; the nonce TTL must outlast the expiration point. If the nonce store errors and the endpoint requires anti-replay, **fail closed**.

### 11.2. Key rotation is not decoding fallback

| Key ID | Secret | Status | Signature encoding |
| --- | --- | --- | --- |
| `partner-a-202611` | Secret A | ACTIVE during overlap. | `v1=` + Base64 HMAC-SHA256. |
| `partner-a-202702` | Independent Secret B | New ACTIVE. | Still V1 if protocol unchanged. |
| `partner-a-202608` | Old secret | REVOKED. | Rejected, even if old tag decodes cleanly. |

The server selects **one secret** by `keyId` and verifies ACTIVE/audience/expiry. On MAC mismatch, **never try other secrets** simply because key rotation exists. If the secret manager stores keys as Base64, decode the registry secret **exactly once**; do not confuse key encoding with signature encoding.

### 11.3. Protocol versioning and anti-downgrade

Suppose a future V2 uses HMAC-SHA512 or Base64URL. The new contract must specify:

1. `v2=` prefix and **version signed inside the canonical request**.
2. Exact algorithm/tag length/encoding/padding.
3. Which credentials, clients, and endpoints are **permitted** to use V2.
4. Overlap schedule and V1 retirement date.
5. Cross-language test vectors and gateway testing.

Never pick an algorithm from the received character count and try decoders/secrets sequentially. "Try until one matches" allows weak protocols or out-of-policy versions to be accepted. Version pins **registered policy**, rather than granting clients unbounded algorithm choice.

## 12. Error classification, responses, and safe observability

| Case | Handling | Typical HTTP status |
| --- | --- | --- |
| Missing signature, wrong prefix, malformed or noncanonical Base64. | Reject authentication, issue no principal. | `401` or contract-defined request error code. |
| Full 32 bytes yet MAC mismatch. | Reject; no fallback to other algorithms, keys, or URI normalizations. | `401 Unauthorized`. |
| Unknown/revoked key ID, wrong audience/version. | Reject authentication; external response reveals no registry state. | Generic `401`. |
| `Mac.getInstance` missing configured algorithm, `Mac.init` rejects ACTIVE secret. | **Fail closed**, alert on provider/credential error; never blame client encoding. | `5xx` for infrastructure failures. |
| Reused nonce or out-of-window timestamp. | Reject freshness/replay; trigger no side effects. | Contract-appropriate authentication error code. |
| Nonce store failure. | **Fail closed**, never skip replay checks. | Typically `5xx`/service temporarily unavailable. |
| Valid HMAC and freshness yet client lacks permission. | Reject at authorization. | `403 Forbidden`. |
| Valid HMAC and permissions yet invalid business payload. | Return validation/business error; do not call it an encoding error. | `400`, `409`, or `422` depending on API. |

**Why not return detailed errors to the Internet?** Messages like "key ID X exists but HMAC signature is wrong at byte 9" leak unnecessary detail. Separate **internal** cause codes (e.g., `SIG_FORMAT_INVALID`, `MAC_MISMATCH`, `KEY_REVOKED`, `NONCE_REPLAY`, `PROVIDER_ERROR`), restrict access to metrics, and return generic external messages.

**Never log** shared secrets, full raw production signatures, canonical requests containing sensitive data, personal bodies, or encoded keys from the secret manager. For debugging, use **non-sensitive test vectors**, request IDs, signature lengths, versions, error codes, and hashes of test data. Even digests of real bodies can be sensitive or aid request correlation, so apply an explicit logging policy.

## 13. Encoding and HMAC request test matrix

| Test case | Expected result |
| --- | --- |
| RFC 4231 HMAC-SHA256 test case 1 (20-byte `0x0b` key, text `Hi There`). | Raw MAC hex `b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7`. |
| Full 32-byte HMAC-SHA256 → standard Base64. | **44 chars, one trailing `=`**; with `v1=`, total **47 chars**. |
| Decode then re-encode a canonical tag. | Exact string match, exact raw bytes match. |
| Drop trailing `=`. | Reject even if Java/SDK can decode unpadded. |
| Use unpadded Base64URL for signature. | Reject due to wrong V1 wire format. |
| Use 64-char hex or Base64(64 ASCII hex chars). | Reject due to wrong size/representation. |
| Base64(Base64(tag)). | Reject due to double encoding. |
| Alter nonzero pad bits while decoder still yields same bytes. | Reject via decode–reencode canonical check. |
| Insert CR/LF, space, tab, or non-alphabet char. | Reject; never use MIME decoder to strip. |
| Change `v1=` to `V1=` or `v2=`. | Reject outside policy; no fallback. |
| Two headers `X-Signature` and `x-signature`. | Reject duplicates regardless of name casing. |
| Lowercase `X-Signature` **name**, keep value intact. | Same field; does not alter HMAC. |
| Lowercase **Base64 value**. | Tag may change; reject if MAC differs. |
| Valid 44-char Base64 containing SHA-256(body) instead of HMAC. | Encoding passes, **MAC mismatch**. |
| Client uses ASCII bytes of `secretBase64` as HMAC key. | HMAC mismatch due to wrong key bytes; fix key decoding in provisioning. |
| Raw JSON body adds LF, changes whitespace/encoding, or key order. | MAC mismatch if keeping old tag. |
| Proxy rewrites URI or signed header changes. | MAC mismatch, even with valid Base64. |
| Expired timestamp or replayed same nonce. | Reject after MAC (or per policy order), never misclassify as encoding error. |
| Revoked key or wrong audience/version. | Reject before creating principal. |
| Valid MAC yet missing `orders:create` scope. | Authentication may pass; authorization denies. |

**Cross-language test vectors should have two layers of data:** (a) secret bytes and UTF-8 canonical request → raw HMAC hex; (b) raw HMAC bytes → wire Base64 `v1=...`. Failure in layer (a) indicates a key/canonicalization/MAC bug; passing layer (a) while failing layer (b) isolates a signature encoding bug. Never lump both layers into one assertion and guess the cause.

## 14. Hands-on exercises

### Exercise 1 — Same secret yet different signature

A Java client computes `Mac.doFinal()` accurately to 32 bytes, then calls `HexFormat.of().formatHex(...)` and puts the result in `X-Signature: v1=...`. The server expects standard Base64. What error is this, and how do you fix it?

**Suggested answer:** **Wire encoding** error. Hex produces 64 characters, not Base64 of the 32-byte raw tag. Client must call `Base64.getEncoder().encodeToString(rawTag)`, keeping the full tag and exact prefix.

### Exercise 2 — Can missing padding be auto-appended?

The server receives 43 Base64 characters, appends `=`, and decodes 32 bytes. V1 mandates padded Base64. Should it allow the request?

**Suggested answer:** No. The protocol selected a single canonical form. Appending padding makes multiple representations valid and diverges across SDKs. Reject and require the client to send the exact versioned format.

### Exercise 3 — Base64URL and nonces

An SDK provides helper `base64UrlWithoutPadding(bytes)`. A developer uses it for both a 16-byte nonce and a full 32-byte HMAC-SHA256. How does this lesson's V1 handle that?

**Suggested answer:** Using unpadded Base64URL for the nonce is valid per contract; the signature requires **padded standard Base64**. Maintain two separate encoding functions and test 22-char nonces alongside 44-char signatures.

### Exercise 4 — Valid encoding yet body changed

Client signs JSON without a trailing LF; proxy appends LF to the body. The signature header still matches `v1=` + 44 chars. Why does the verifier fail?

**Suggested answer:** SHA-256(raw body bytes) changed, producing a different canonical request and **MAC mismatch**. This is not a Base64 bug. Preserve body bytes or define a trusted transformation contract and verify prior to transformation.

### Exercise 5 — Double encoding of the secret

Secret Manager returns Base64 of a 32-byte secret. The client passes `secretBase64.getBytes(UTF_8)` into `SecretKeySpec`, while the server decodes the secret into 32 bytes. Why do the MACs differ?

**Suggested answer:** The client used the **ASCII bytes of the encoded secret string** (typically 44 bytes) instead of the **actual 32 bytes**. This is a key-encoding error. Decode the secret once in the provisioning layer; never expose secrets in requests/logs.

### Exercise 6 — Is a valid Base64 header enough to authenticate?

A client sends padded standard Base64 that decodes to exact 32 bytes without knowing the shared secret. May a principal be created after `decodeSignature` succeeds?

**Suggested answer:** No. That is only a **format pass**. The server must look up the credential, compute the expected HMAC over canonical bytes, compare tags, verify timestamp/nonce and policies before accepting identity; afterward, resource authorization is still required.

### Exercise 7 — Key rotation and fallbacks

A client is migrating from secret A to B. A V1 signature with B fails because the client built a different raw URI than the server. A developer proposes trying A, trying B, and trying HmacSHA1 to raise the success rate. Is that appropriate?

**Suggested answer:** No. Pick **exact single secret** matching the registered key ID and version; never try weak algorithms or alternate URIs. Debug canonical bytes with test vectors, fix the exact mismatch, and preserve authentication policy.

## 15. Implementation checklist and conclusion

Before deploying HMAC authentication with Base64 signatures to production:

- [ ] Contract clearly specifies **signature version**, algorithm, tag length, Base64 variant, alphabet, and padding.
- [ ] V1 signatures are computed along the exact pipeline **canonical UTF-8 bytes → 32-byte raw HMAC → 44-char padded standard Base64**, without hex/double encoding.
- [ ] Single `X-Signature` header under case-insensitive name matching, never merged across multiple occurrences by parsers/gateways.
- [ ] Parser enforces size limits, validates prefix, length, alphabet, `=` count, and **canonical re-encoding**.
- [ ] MAC is compared with `MessageDigest.isEqual` over **raw bytes**, never relying on `String.equals` as the primary cryptographic check.
- [ ] Encoded shared secrets are **decoded exactly once**, never using ASCII bytes of configuration strings as keys.
- [ ] Never accept Base64URL/MIME/hex implicitly and never patch missing padding/whitespace to let requests "slip through."
- [ ] Method, raw URI, signed headers, body digest, timestamp/nonce, and audience remain consistent signed data across client/server.
- [ ] HTTP/1.1, HTTP/2/3, proxies/gateways, and JSON/charset middleware do not alter meaningful bytes after signing.
- [ ] Separate test vectors exist for **key/canonical bytes/MAC** and **signature encoding**, plus malformed/noncanonical input tests.
- [ ] Credential registry checks ACTIVE/version/audience, key rotation by exact key ID, and revokes leaked secrets.
- [ ] Freshness and anti-replay nonce store are shared, atomically claimed, and fail closed on error; retries must re-sign with fresh nonces.
- [ ] External responses reveal neither secrets nor key state; internal logs record only policy-compliant metadata.
- [ ] Authentication and authorization stay separate; a valid MAC does not grant permission to modify arbitrary resources or fields.

**Conclusion:** HMAC signature encoding errors arise when both parties disagree on **how raw MAC bytes are represented on the wire**. In the illustrative V1, full HMAC-SHA256 outputs **32 bytes**, becoming **44 characters** in padded standard Base64 and **47 characters** with `v1=`. Always **reject ambiguous encodings**, decode and re-encode to verify canonical form, and compare tag bytes against the expected HMAC. Above all, **valid Base64 is not a valid signature**: after encoding validation, you still must authenticate the canonical request, an active secret, timestamp/nonce, and independent authorization.
