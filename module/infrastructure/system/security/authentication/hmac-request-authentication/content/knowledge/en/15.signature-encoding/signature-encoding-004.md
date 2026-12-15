# Base64 padding

## 1. Why does Base64 padding matter when transmitting HMAC signatures?

In HTTP request authentication using **HMAC and a shared secret**, the sender builds a **canonical request** from the HTTP method, URI, headers, and/or body according to the signing contract. Next, the sender computes HMAC over the canonical request **bytes**. Java's `javax.crypto.Mac.doFinal(...)` returns a `byte[]` containing the **raw MAC tag**. Those bytes are not always printable text characters, so protocols typically **encode the tag with Base64** before sending it in an HTTP header.

Example:

```http
POST /v1/payments?merchantId=m-42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: client-42
X-Key-Id: key-2026-11
X-Timestamp: 1795856400
X-Nonce: B4WleKXhN9rPAB9I6mNJKw
X-Signature: <base64-hmac-sha256>

{"orderId":"O-42","amount":250000,"currency":"VND"}
```

The value `<base64-hmac-sha256>` is only a **placeholder**. In a real request, it must be replaced by the Base64 of the HMAC result computed from the secret and the **exact canonical request**. The timestamp and nonce in the example must also be freshly generated for each signing operation per contract.

A frequent issue is the **trailing `=` character in Base64**. A client might omit this character, a gateway might run the data through a form decoder, or a verifier might accept both spellings even though the contract mandates only one. Signatures can fail due to **encoding mismatch** even when the HMAC algorithm, secret, and canonical request are completely accurate.

The **Base64 padding** lesson belongs to the **Signature encoding** chapter of module **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`**. The module focuses on designing HTTP request authentication with HMAC, a shared secret, and a canonical request containing method, URI, headers, or body; practicing signature verification, timestamp/nonce anti-replay, key rotation management, proxy/gateway testing, and distinguishing authentication from authorization.

**Learning outcomes:** learners accurately determine padding character counts, distinguish Base64 from Base64URL, write Java 17 sender/verifier code validating signature strings per contract, design test vectors, and handle cases where gateways or clients alter encoding without weakening verification security.

## 2. Base64 is encoding, not a secret encryption algorithm

**Base64** represents a byte sequence as a character string from a **64-character alphabet**. In standard Base64 per RFC 4648 (*base64 alphabet*):

```text
A-Z  a-z  0-9  +  /
```

Each Base64 character represents **6 bits**. The algorithm takes groups of **3 bytes = 24 bits** and produces **4 Base64 characters**:

```text
Byte 1       Byte 2       Byte 3
xxxxxxxx     yyyyyyyy     zzzzzzzz
         24 bits
            |
      split into 4 6-bit chunks
            |
      aaaaaa bbbbbb cccccc dddddd
            |
         4 Base64 chars
```

Base64 only changes the **representation**:

- **Adds no confidentiality:** anyone can decode Base64.
- **Creates no new signature:** for a given MAC byte sequence, its Base64 is completely deterministic given the chosen alphabet and padding policy.
- **Does not improve HMAC security:** authenticity comes from the secret used in HMAC, tag length, algorithm, and canonical request.
- **Does not alter the original MAC bytes:** decoding a valid string yields the exact `byte[]` that was encoded.

Known-string examples:

| ASCII text bytes | Padded standard Base64 | Source byte count |
| --- | --- | ---: |
| `f` | `Zg==` | 1 |
| `fo` | `Zm8=` | 2 |
| `foo` | `Zm9v` | 3 |
| `foob` | `Zm9vYg==` | 4 |
| `fooba` | `Zm9vYmE=` | 5 |
| `foobar` | `Zm9vYmFy` | 6 |

Notice the repeating **3 bytes ↔ 4 characters** cycle. The number of trailing `=` characters is determined by the **input byte length**, independent of the secret or specific random bytes in the MAC.

## 3. What does `=` padding mean?

When the input lacks 3 bytes to form a full 24-bit group, Base64 still emits a **4-character** group by placing **`=`** characters at the end. The `=` sign is a **padding symbol**, **not** a byte of the MAC, and it **does not** represent additional cryptographic data.

There are three cases:

| Remaining bytes in final group | Data-carrying characters | Padding | Example |
| --- | ---: | --- | --- |
| **0 remainder bytes** (length divisible by 3) | 4 | No `=` | `foo → Zm9v` |
| **1 remainder byte** | 2 | `==` | `f → Zg==` |
| **2 remainder bytes** | 3 | `=` | `fo → Zm8=` |

Formula for **n input bytes**:

\[
\text{base64PaddedLength}(n) = 4\left\lceil \frac{n}{3}\right\rceil
\]

Number of padding characters:

\[
\text{paddingCount}(n) = (3 - (n \bmod 3)) \bmod 3
\]

Examples:

```text
n = 1   -> 4 chars, 2 '=' signs
n = 2   -> 4 chars, 1 '=' sign
n = 3   -> 4 chars, 0 '=' signs
n = 16  -> 24 chars, 2 '=' signs
n = 20  -> 28 chars, 1 '=' sign
n = 24  -> 32 chars, 0 '=' signs
n = 32  -> 44 chars, 1 '=' sign
```

**Distinction:** Java's `Base64.getEncoder()` using the Basic table generates a padded representation. `withoutPadding()` intentionally omits the `=` sign. Both strings decode to the **same source bytes**, yet they are **not the same character string** and are not automatically both valid under the **protocol contract**.

### 3.1. Does the `=` character contain signature data?

No. In padded Base64, `=` indicates the final group contains only 1 or 2 data bytes. Removing padding properly does not lose MAC bytes in a **clearly specified unpadded Base64** scheme, yet if both sides agreed on **padded standard Base64**, removing padding is **malformed**.

The server should determine the **accepted encoding and length** from trusted configuration or the **signing contract version**, rather than arbitrarily mutating the incoming header until it decodes.

### 3.2. How must trailing unused bits in the final group be handled?

When 1 byte remains, Base64 uses two data characters: the second character holds **2 real data bits** and **4 zero pad bits**. When 2 bytes remain, the third character holds **4 real data bits** and **2 zero pad bits**.

If a permissive decoder fails to check pad bits, **multiple distinct Base64 strings can decode to the same bytes**. Therefore, for a protocol requiring **canonical Base64**, the verifier should:

1. Check that **string length** and **tag byte count** match the contract.
2. Decode using the exact specified character table.
3. **Re-encode** the decoded bytes using the contract's canonical encoding.
4. Compare the re-encoded string against the received string; if different, reject.
5. Only then compute the expected HMAC and compare **tag bytes**.

Re-encoding rejects unpadded strings, pad-bit variants, and noncanonical spellings **even if a decoder would otherwise decode them**.

## 4. Base64 padding of HMAC-SHA-256: exact case calculation

**Full HMAC-SHA-256** outputs **256 bits = 32 bytes**, therefore:

```text
32 bytes = 10 full 3-byte groups + 2 remainder bytes
         = 10 * 4 + 4 Base64 chars
         = 44 chars
         = 43 data-carrying chars + exactly 1 '=' sign
```

A signature header under a **padded** standard Base64 contract:

```http
X-Signature: sDRMYdjbOFNcqK/OrwvxK4gdwgDJgz2nJuk3bC4yz/c=
```

The string above is a valid **44-character** HMAC-SHA-256 test vector; how it is generated is shown in section 7. It ends with **exactly one `=`**.

In a different protocol using an **HMAC-SHA-256 tag truncated to 16 bytes** (128 bits), the result is:

```text
16 bytes = 5 full 3-byte groups + 1 remainder byte
         = 24 padded Base64 chars
         = 22 data-carrying chars + exactly 2 '==' signs
```

Example:

```http
X-Signature: sDRMYdjbOFNcqK/OrwvxKw==
```

This 16-byte tag is the **first 16 bytes of the raw 32-byte test HMAC**, not a full Base64 string sliced with `substring`. When a protocol specifies a full **32-byte** tag, the verifier must **reject** the 16-byte form even though its Base64 syntax is valid.

### 4.1. Common size table

| Raw output type | Bytes | Padded Base64 | Padding chars | Unpadded Base64 |
| --- | ---: | ---: | --- | ---: |
| Full HMAC-SHA-256 | 32 | 44 chars | One `=` | 43 chars |
| 128-bit truncated HMAC-SHA-256 | 16 | 24 chars | Two `==` | 22 chars |
| 20-byte tag in another contract | 20 | 28 chars | One `=` | 27 chars |
| 24-byte tag in another contract | 24 | 32 chars | None | 32 chars |
| Full HMAC-SHA-384 | 48 | 64 chars | None | 64 chars |
| Full HMAC-SHA-512 | 64 | 88 chars | Two `==` | 86 chars |

Algorithms/tag lengths in this table **must not be swapped freely**. The server must select the exact algorithm and tag length from the **trusted signing contract**; never accept a short tag merely because it decodes to some arbitrary length.

### 4.2. Key length and signature length are distinct

HMAC uses a shared secret, yet **key length does not determine the number of Base64 padding characters of the tag**. For example, whether a key is 16, 32, or 64 bytes, if using **full** HMAC-SHA-256, the output remains **32 bytes**, so padded Base64 remains **44 characters with one `=`**.

During key rotation, switching from the old secret to the new secret **does not change the count of `=` characters** if algorithm/tag length/encoding stay the same; only the **signature value** changes.

## 5. How do Basic Base64, Base64URL, and MIME Base64 differ?

RFC 4648 describes different character tables for different transport needs. In Java, the corresponding APIs must not be mixed:

| Type | Special alphabet chars | Default padding in Java `Base64` | Common usage |
| --- | --- | --- | --- |
| **Basic Base64** | `+`, `/` | Includes `=` when needed | HTTP header text, JSON fields, or custom protocols |
| **Base64URL** | `-`, `_` | Includes `=` with default `getUrlEncoder()`; can omit with `withoutPadding()` | URL-safe tokens, formats specifying URL alphabet |
| **MIME Base64** | Same basic alphabet, allows line breaks per MIME | Padded; MIME encoder may insert CRLF | MIME/email, **unsuitable** for arbitrarily parsing HTTP signature headers |

Example with the same **32-byte** test HMAC:

```text
Basic Base64, padded:
sDRMYdjbOFNcqK/OrwvxK4gdwgDJgz2nJuk3bC4yz/c=

Base64URL, no padding:
sDRMYdjbOFNcqK_OrwvxK4gdwgDJgz2nJuk3bC4yz_c
```

The `/` character in Basic Base64 becomes `_` in Base64URL; the trailing `=` is dropped when using **no-padding**. These represent the **same MAC byte sequence** when decoded under the right version, yet **different text strings**. If the server published **padded Basic Base64**, do not automatically try Base64URL when verification fails.

### 5.1. Base64URL does not mean "Basic Base64 without equals signs"

Base64URL differs in **both alphabet and padding options**. For data whose sextets happen not to land on `+` or `/`, the two outputs **may look identical**, but never rely on that coincidence. Test vectors must pick data containing `+` and `/` to prove the two alphabets are distinguished.

```java
import java.util.Base64;

// Using the raw tag of the public test vector (section 7).
byte[] rawTag = Base64.getDecoder().decode(
        "sDRMYdjbOFNcqK/OrwvxK4gdwgDJgz2nJuk3bC4yz/c=");

String basicPadded = Base64.getEncoder().encodeToString(rawTag);
String urlUnpadded = Base64.getUrlEncoder()
        .withoutPadding().encodeToString(rawTag);
```

The snippet above uses known test data to demonstrate both alphabets and padding. In a real application, `rawTag` must come from `Mac.doFinal()` on the agreed canonical request.

### 5.2. Signature in HTTP header or URL query?

A Basic Base64 string can contain `+`, `/`, and `=`. Inside an **HTTP header value**, these characters are normally valid text characters; there is **no need to percent-encode** them as when constructing a URL. Conversely, if a signature is placed in a query string, `+` may be interpreted as a space by form decoders, while `&`, `=`, and query encoding rules require special handling.

**Architectural recommendation:** for HMAC HTTP request authentication, typically place the signature in an **HTTP header** such as `X-Signature`, not in a query string. URLs easily appear in access logs, traces, browser history, or caches; leaked valid signatures can be **replayed** within the timestamp window if nonce protection is missing.

## 6. The signature encoding contract must be precisely defined

Never write docs that merely say `signature = base64(hmac)` and leave two SDKs to guess the details. A signing contract should specify:

1. **Algorithm:** `HmacSHA256`.
2. **Raw tag length:** full **32 bytes**, no arbitrary truncation.
3. **Signature encoding:** RFC 4648 Basic Base64 **with padding**.
4. **Header:** `X-Signature`, **exactly one value**; do not merge multiple identically named headers.
5. **String length:** **44 ASCII characters**; last character is **`=`**; no internal whitespace or line breaks.
6. **Decoding:** use Basic decoder, no automatic fallback to MIME/Base64URL; verify canonical re-encoding.
7. **Comparison:** compare **tag bytes** against expected raw HMAC, not a custom String loop.
8. **Signed input:** canonical request includes version, method, URI, selected headers, timestamp, nonce, and body or body hash per contract.
9. **Key selection:** client ID and key ID bind to an active secret and are included in signed data per policy.
10. **Replay/authorization:** valid HMAC alone is insufficient; timestamp, nonce store, and independent authorization are required.

Example HTTP structure:

```http
POST /v1/payments?merchantId=m-42 HTTP/1.1
Content-Type: application/json
X-Client-Id: client-42
X-Key-Id: key-2026-11
X-Timestamp: 1795856400
X-Nonce: B4WleKXhN9rPAB9I6mNJKw
X-Signature: <44-character-basic-base64-with-one-equals>
```

The value in `<...>` is a placeholder, not a real signature. The server must check that the header **appears exactly once** and has **valid syntax** before computing MAC; an HTTP framework might merge duplicate headers, so the gateway/server should reject ambiguous representations while raw evidence is still available.

**Never trust self-declared `"alg"`, `"tagLength"`, or `"encoding"` values** from an unauthenticated request to pick a weaker verifier. Those attributes must come from the signing contract version and a trusted allowlist.

## 7. HMAC-SHA-256 test vector to check Base64 padding

Use a common standard vector for HMAC-SHA-256, strictly for testing:

```text
Key:
20 bytes, each byte equal to 0x0b

Message (ASCII/UTF-8):
Hi There

Full HMAC-SHA-256 tag (32 bytes, hex):
b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7

Basic Base64 padded (44 chars):
sDRMYdjbOFNcqK/OrwvxK4gdwgDJgz2nJuk3bC4yz/c=

Base64URL unpadded (43 chars):
sDRMYdjbOFNcqK_OrwvxK4gdwgDJgz2nJuk3bC4yz_c
```

If a separate contract chooses truncation to the **first 16 bytes**, the corresponding test vector is:

```text
First 16 bytes of HMAC (hex):
b0344c61d8db38535ca8afceaf0bf12b

Basic Base64 padded (24 chars):
sDRMYdjbOFNcqK/OrwvxKw==
```

These values catch three common errors:

- **Wrong algorithm/key/message:** raw HMAC does not match hex.
- **Wrong encoding or alphabet:** raw HMAC matches, yet Basic Base64 differs from Base64URL.
- **Wrong padding/length:** Base64 value lacks `=` or has characters truncated contrary to contract.

Never deploy the test key (repeated `0x0b`) to production; use high-entropy shared secrets, stored and rotated per policy.

### 7.1. Independent Java vector verification

```java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

byte[] key = new byte[20];
Arrays.fill(key, (byte) 0x0b);

Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(key, "HmacSHA256"));
byte[] rawTag = mac.doFinal("Hi There".getBytes(StandardCharsets.US_ASCII));

String hex = HexFormat.of().formatHex(rawTag);
String b64 = Base64.getEncoder().encodeToString(rawTag);
String b64url = Base64.getUrlEncoder().withoutPadding()
        .encodeToString(rawTag);

// Cross-check against the fixed values in the test vector above.
```

The code above requires Java 17+ (for `HexFormat`), while `Mac`/`Base64` work on older JDKs if `HexFormat` is omitted. **HMAC is computed over message bytes**, not over the Base64 string or hex string of the message unless another protocol explicitly specifies so.

## 8. Java 17: signing and verifying padded Base64 per fixed contract

The signing method returns **padded Basic Base64 of the 32-byte HMAC-SHA-256**. The verify method performs strict format checks and then compares **tag bytes**. In real HTTP flows, the caller must build the **canonical request from actually received data**, look up the currently active secret, and block replay.

```java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacSha256Base64V1 {
    private static final String ALGORITHM = "HmacSHA256";
    private static final int TAG_BYTES = 32;
    private static final int BASE64_CHARS = 44;

    private HmacSha256Base64V1() {}

    public static byte[] rawHmac(byte[] secret, byte[] canonicalBytes)
            throws GeneralSecurityException {
        Objects.requireNonNull(secret, "secret");
        Objects.requireNonNull(canonicalBytes, "canonicalBytes");
        if (secret.length == 0) {
            throw new IllegalArgumentException("Empty shared secret");
        }

        // Local instance: avoid sharing mutable Mac across requests.
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(secret, ALGORITHM));
        return mac.doFinal(canonicalBytes);
    }

    public static String sign(byte[] secret, byte[] canonicalBytes)
            throws GeneralSecurityException {
        byte[] rawTag = rawHmac(secret, canonicalBytes);
        if (rawTag.length != TAG_BYTES) {
            throw new GeneralSecurityException(
                    "Unexpected HMAC-SHA-256 tag length");
        }
        return Base64.getEncoder().encodeToString(rawTag);
    }

    public static boolean verify(byte[] secret,
                                 byte[] canonicalBytes,
                                 String suppliedBase64)
            throws GeneralSecurityException {
        // Padded Base64 length of 32 bytes is 44 characters.
        if (suppliedBase64 == null
                || suppliedBase64.length() != BASE64_CHARS) {
            return false;
        }

        // For Basic Base64 from 32 bytes, there must be exactly 1 '='
        // at the end; re-encoding below also enforces this rule.
        if (suppliedBase64.charAt(BASE64_CHARS - 1) != '=') {
            return false;
        }

        final byte[] suppliedTag;
        try {
            suppliedTag = Base64.getDecoder().decode(suppliedBase64);
        } catch (IllegalArgumentException invalidBase64) {
            return false;
        }

        if (suppliedTag.length != TAG_BYTES) {
            return false;
        }

        // Java decoder may accept certain unpadded representations;
        // do not rely on the decoder alone to enforce canonical format.
        String canonicalBase64 =
                Base64.getEncoder().encodeToString(suppliedTag);
        if (!canonicalBase64.equals(suppliedBase64)) {
            return false;
        }

        byte[] expectedTag = rawHmac(secret, canonicalBytes);
        return MessageDigest.isEqual(expectedTag, suppliedTag);
    }
}
```

**Design checkpoints:**

- `Mac` is **stateful**, so create a local instance per sign/verify call; never keep a shared `Mac` as a field of a Spring singleton.
- The server picks **32-byte tag length** and **padded Basic Base64** from V1 configuration; never let the client submit a chosen byte count.
- `Base64.getDecoder()` is only responsible for converting **text to bytes**; it **does not** prove the signature is valid.
- Comparing `canonicalBase64.equals(suppliedBase64)` checks **canonicality of a public encoding**, not a comparison between two secret MAC values.
- `MessageDigest.isEqual` is preferable to using `String.equals` on MACs or an early-exit loop, though input limits, rate limiting, and secret leak prevention are still necessary.
- `verify` returns `false` for malformed signatures or invalid MACs. If the algorithm/key is unavailable, it throws an exception; the authentication layer must **fail closed**, never skip HMAC.
- Timestamp, nonce, key rotation, canonicalization, and authorization sit **outside** this utility.

### 8.1. Why not only check `Base64.getDecoder().decode(...)`?

A decoder may accept inputs missing trailing padding or representation variants that still yield the MAC bytes. If the contract mandates **44 characters with a trailing `=`**, decoding successfully alone is not enough. We must verify **input length**, **32-byte output**, and **exact re-encoding**.

Example:

```text
Full valid Base64:
sDRMYdjbOFNcqK/OrwvxK4gdwgDJgz2nJuk3bC4yz/c=

Same Base64 without '=':
sDRMYdjbOFNcqK/OrwvxK4gdwgDJgz2nJuk3bC4yz/c
```

Both can correspond to the **same 32 bytes**, yet **only the first string** is valid in padded V1. If a product wishes to support no-padding, define that encoding as an **explicit contract** rather than using permissive acceptance heuristics.

## 9. Common mistakes when handling padding in Java

### 9.1. Dropping padding on client while server requires padded

```java
String invalidForV1 = Base64.getEncoder()
        .withoutPadding().encodeToString(rawTag);
```

This string is **43 characters** for a 32-byte raw tag. It can decode to the same bytes, yet is **invalid** when V1 requires 44 characters and one `=`. Fix: use `Base64.getEncoder()` without calling `withoutPadding()`.

### 9.2. Using `Base64.getUrlEncoder()` instead of `getEncoder()`

```java
String wrongAlphabetForV1 = Base64.getUrlEncoder()
        .encodeToString(rawTag);
```

When the raw tag produces `+` or `/` in the Basic alphabet, the URL encoder produces `-` or `_`. This **does not match Basic Base64**. Use the exact encoder required by the contract, even if some random test vectors happen not to contain those special characters.

### 9.3. Using `getMimeDecoder()` for signature headers

`Base64.getMimeDecoder()` is designed for MIME-style data, ignoring certain non-alphabet characters like line breaks according to its rules. For strict HTTP signature headers, **never use the MIME decoder** because its handling may be far too permissive for the contract.

### 9.4. Arbitrarily adding, trimming, or "fixing" `=`

Wrong examples:

```java
// WRONG: can distort or mask protocol bugs.
signature = signature.replace("=", "");
signature = signature + "=";
signature = signature.substring(0, 32);
```

Never use `replace`, `trim`, or `substring` to "patch" a signature before verification. If a header violates the contract, **reject and fix the bug at the sender/proxy**. A separate case is an HTTP header having surrounding spaces from OWS serialization; clearly define how the framework strips OWS at the HTTP boundary and never strip internal characters contrary to the contract.

### 9.5. Slicing a Base64 string to create a short HMAC tag

```java
// WRONG: slicing Base64 characters is not truncating raw HMAC bytes.
String shortSignature = Base64.getEncoder()
        .encodeToString(fullHmac)
        .substring(0, 24);
```

Even if a prefix might coincidentally map to some bytes, this **is not a reliable way to define truncation**. For a 16-byte tag, take the **first 16 bytes of the raw HMAC** and then **re-encode from the truncated byte tag**. Example:

```java
import java.util.Arrays;
import java.util.Base64;

// Using raw HMAC-SHA-256 of the public test vector.
byte[] fullHmac = Base64.getDecoder().decode(
        "sDRMYdjbOFNcqK/OrwvxK4gdwgDJgz2nJuk3bC4yz/c=");

byte[] truncated = Arrays.copyOf(fullHmac, 16);
String base64Tag128 =
        Base64.getEncoder().encodeToString(truncated);
```

The snippet takes the tag from the known test vector to demonstrate **truncating bytes first, then encoding**. In real applications, use the raw tag from the current request's HMAC as implemented in section 10.

## 10. Truncated tags: truncate bytes first, encode second

If a signing protocol intentionally uses an **HMAC-SHA-256 truncated 128-bit tag**, it must specify:

```text
fullTag = HMAC-SHA-256(secret, canonicalBytes)    // 32 bytes
tag128  = first 16 bytes of fullTag               // 16 bytes
header  = Base64.Basic.Padded(tag128)             // 24 chars, trailing "=="
```

Java:

```java
import java.util.Arrays;
import java.util.Base64;

byte[] fullTag =
        HmacSha256Base64V1.rawHmac(secret, canonicalBytes);

byte[] tag128 = Arrays.copyOf(fullTag, 16);
String signature128 =
        Base64.getEncoder().encodeToString(tag128);
```

**Why bind tag length to version?** If a verifier picks the number of bytes to compare based on `suppliedTag`'s length from an attacker, it might accept a 1-byte or even 0-byte tag depending on how the code is written. That can lead to signature forgery. The server must enforce a **fixed tag length**, such as 32 bytes for V1 or 16 bytes for another approved version.

Example of a **severely broken verification pattern**:

```java
// DO NOT USE. Can accept extremely short prefixes.
byte[] received = Base64.getDecoder().decode(header);
byte[] expected = HmacSha256Base64V1.rawHmac(secret, canonicalBytes);
return MessageDigest.isEqual(
        Arrays.copyOf(expected, received.length), received);
```

If `received.length` is 0, the expression compares two empty arrays and returns `true`. With 1 byte, an attacker has roughly a **1/256 chance per independent attempt** in a prefix-checking model. Even with timing-safe comparison, **failing to validate tag length remains a security vulnerability**.

## 11. Complete example: padding is only the representation layer after request signing

In HTTP request authentication, the signature string is only the **final output** of a pipeline. To understand where padding errors belong, separate the steps clearly:

```mermaid
flowchart TD
    A[Method + public URI + signed headers] --> B[Canonical request UTF-8 bytes]
    C[Actual sent body bytes] --> D[SHA-256 body if contract requires]
    D --> B
    E[Secret by clientId/keyId] --> F[HMAC-SHA-256]
    B --> F
    F --> G[Raw 32-byte tag]
    G --> H[Padded Basic Base64 44 chars]
    H --> I[X-Signature header]
```

On the server side:

```mermaid
flowchart TD
    A[HTTP request + X-Signature] --> B[Check header count, syntax, length]
    B --> C[Basic Base64 decode and canonical re-encode]
    C --> D{Exact 32-byte tag?}
    D -- No --> X[Reject]
    D -- Yes --> E[Build canonical request from actually received data]
    E --> F[Lookup secret for client/keyId]
    F --> G[Compute HMAC over canonical bytes]
    G --> H{Raw tags match?}
    H -- No --> X
    H -- Yes --> I[Anti-replay timestamp/nonce]
    I --> J[Authorize and execute business logic]
```

**Diagnostic scenario:** if the client sends exact 44 Base64 characters and the server decodes 32 bytes, yet HMAC fails to match, **do not alter padding**. Inspect canonical method, raw path/query, signed headers, body hash, timestamp/nonce, secret, and key ID. Conversely, if tests prove both sides produce the exact same raw HMAC yet the header strings differ, focus on **Base64 alphabet, padding, whitespace, and middleware**.

### 11.1. Base64 representation is not part of HMAC input

A normal contract signs **canonical bytes**, then Base64-encodes the **raw tag output**:

```text
correctSignature =
    Base64(HMAC(secret, canonicalBytes))
```

Do not confuse with:

```text
wrongSignature =
    HMAC(secret, UTF8(Base64(canonicalBytes)))
```

The second formula is a **different** signing algorithm and makes sense only if the protocol specifically defines it that way. Base64 encoding at the **output stage** plays no automatic role inside canonical request bytes.

## 12. When a signature traverses proxies/gateways

HTTP/1.1, HTTP/2, reverse proxies, and API gateways may route or transform headers. Signature-related risks:

| Symptom | Common cause | Impact and handling |
| --- | --- | --- |
| Trailing `=` dropped | SDK or middleware uses no-padding | **Invalid V1 format**; fix encoder or define a different version |
| `+` turns into space | Basic Base64 passed through form/query decoding | Transmit signature in header or properly encode URI components |
| `/` becomes `_` | Sender used Base64URL instead of Basic | Fix alphabet; reject incompatible input |
| Signature has newlines | MIME Base64 or broken proxy folding | Reject because signature header must contain no line breaks |
| Header gets OWS added | Middleware serializes/parses header values differently | Define boundary normalization; test end-to-end |
| Two `X-Signature` merged | HTTP stack handles duplicates differently from backend | Reject duplicates at a layer still seeing original headers |
| Signature truncated by header limits | Header size limit too small or bug | Ensure proper configured limits; never truncate tags |
| Path/query rewritten | Canonical request differs before/after gateway | Verify at gateway before rewrite or preserve public target |
| Body altered or compressed/decompressed | Signed body hash changes | Align body byte boundaries and content coding |
| Client/Key ID altered in transit | Proxy alters signed metadata | HMAC must fail; inspect trust boundaries |

A header containing a trailing `=` is valid under standard HTTP value syntax; gateways **do not need to** and **must not** strip it. If a signature traverses a system with custom protocol handling, test that path rather than assuming every parser preserves data.

**Important point:** valid Base64 padding **does not** fix canonicalization errors. If a gateway alters the path or body, HMAC fails even when the signature header is canonical Base64.

## 13. Timestamp, nonce, key rotation, and authorization

### 13.1. Base64 padding does not prevent replay

An identically copied request has the **same raw HMAC** and naturally the **same Base64 signature**, including the `=` sign. An attacker does not need to change padding to replay.

Separate controls are required:

1. Timestamp is included in the canonical request and signed with critical fields.
2. Server verifies timestamp within a **short window** per policy, validating data type and unit.
3. Fresh nonce is generated with a strong random source on the sender and signed.
4. **After HMAC succeeds**, the server records the nonce per principal via an **atomic insert-if-absent** into a shared replay store; reused nonces are rejected.
5. Legitimate retries may generate a new timestamp/nonce/signature. For payments, a stable business **idempotency key** for the same intent is needed to avoid duplicate transaction execution.

A nonce may also be encoded as unpadded Base64URL for header transport, yet **that is the nonce's own encoding contract**. Using no-padding for nonces does not authorize using no-padding for signatures.

### 13.2. Key rotation and Base64 padding

When rotating from `key-old` to `key-new`:

- Raw HMAC bytes change because the secret/key ID changes.
- While still using **full 32-byte** HMAC-SHA-256, padded Basic Base64 stays **44 characters with exactly one `=`**.
- The server must bind `clientId` and `keyId` to an active secret; simply seeing a key ID header does not authenticate the client.
- A revoked secret must be rejected per key policy, **even if the signature has valid Base64 and HMAC matches the revoked secret**.
- Never try all secrets or fall back to weaker algorithms/tag lengths just to find a matching signature without explicit policy.

### 13.3. Authentication differs from authorization

Suppose a request has a canonical Base64 signature, valid raw HMAC, valid timestamp, and fresh nonce. That confirms the sender **holds the matching secret** and the **signed** components were not altered. It **does not** prove the client is authorized to create payments for another merchant or access all scopes.

The system must still check permissions based on the verified principal, the actual target resource/tenant routed to, and business policies. **Base64 padding is not authorization metadata.**

## 14. Testing encoding, padding, and length

A test suite must separate **encoding validation** from **HMAC verification**. If tests only call `sign` then `verify` with the same implementation, both functions could share the exact same Base64 bug and still "pass."

| Test case | Input/action | Expected under V1 |
| --- | --- | --- |
| Known full HMAC vector | Key 0x0b ×20, message `Hi There` | Exact Base64 `sDR.../c=` |
| Full 32-byte tag | Standard raw HMAC-SHA-256 | 44 chars, **one trailing `=`** |
| Truncated 16-byte tag | First 16 raw bytes | 24 chars, **two `==`**; **32-byte V1 must reject** |
| Unpadded Base64 body | Delete trailing `=` | V1 rejects even if decode can yield 32 bytes |
| Extra `=` sign | Append an extra `=` | Reject |
| Mid-string padding | Insert `=` elsewhere | Reject |
| Wrong alphabet | Base64URL containing `_` or `-` | Basic V1 rejects |
| Wrong tag bytes | Decodes to exact 31 or 33 bytes | Reject |
| Zero-length tag | Empty Base64 string | Reject |
| CR/LF in header | MIME wrapping or header folding | Reject |
| Internal whitespace | Insert SP inside signature | Reject |
| Casing changed | Flip letter case in Base64 | HMAC fails; Base64 is case-sensitive |
| Flip one raw tag bit | Flip bit then re-encode | HMAC fails |
| Nonzero pad bits | Alternate text encoding same tag | Rejected via **re-encode equality** |
| Basic vs. URL encoder | Swap `/` ↔ `_` in vector | Basic V1 rejects |
| Duplicate headers | Two `X-Signature` or merged values | Reject before comparison |
| Valid MAC, altered method | Keep signature, change `POST` to `GET` | HMAC fails if method is signed |
| Valid MAC, altered body | Modify JSON after signing | Body hash/HMAC fails |
| Valid signature, old nonce | Replay identical request | Replay store rejects |
| Revoked secret key | Tag computed with old key | Key resolver rejects per rotation policy |
| Missing permission | HMAC completely valid | Authorization rejects |
| Gateway drops padding | Route through proxy/SDK with encoder bug | E2E catches invalid V1 format |

### 14.1. JUnit 5: test vector and missing-padding cases

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Base64;
import org.junit.jupiter.api.Test;

class HmacSha256Base64V1Test {
    private static final byte[] VECTOR_KEY = new byte[20];
    private static final byte[] MESSAGE =
            "Hi There".getBytes(StandardCharsets.US_ASCII);
    private static final String EXPECTED =
            "sDRMYdjbOFNcqK/OrwvxK4gdwgDJgz2nJuk3bC4yz/c=";

    static {
        Arrays.fill(VECTOR_KEY, (byte) 0x0b);
    }

    @Test
    void fullTagUsesExactlyOnePaddingCharacter() throws Exception {
        String actual = HmacSha256Base64V1.sign(
                VECTOR_KEY, MESSAGE);

        assertEquals(EXPECTED, actual);
        assertEquals(44, actual.length());
        assertTrue(actual.endsWith("="));
        assertFalse(actual.endsWith("=="));
        assertEquals(32, Base64.getDecoder().decode(actual).length);
        assertTrue(HmacSha256Base64V1.verify(
                VECTOR_KEY, MESSAGE, actual));
    }

    @Test
    void truncatedTagHasTwoEqualsButIsNotValidV1()
            throws Exception {
        byte[] full = HmacSha256Base64V1.rawHmac(
                VECTOR_KEY, MESSAGE);
        byte[] shortTag = Arrays.copyOf(full, 16);
        String shortB64 =
                Base64.getEncoder().encodeToString(shortTag);

        assertEquals("sDRMYdjbOFNcqK/OrwvxKw==", shortB64);
        assertEquals(24, shortB64.length());
        assertFalse(HmacSha256Base64V1.verify(
                VECTOR_KEY, MESSAGE, shortB64));
    }

    @Test
    void rejectsUnpaddedAndUrlSafeVariants() throws Exception {
        String missingPadding = EXPECTED.substring(
                0, EXPECTED.length() - 1);
        assertFalse(HmacSha256Base64V1.verify(
                VECTOR_KEY, MESSAGE, missingPadding));

        byte[] tag = Base64.getDecoder().decode(EXPECTED);
        String urlNoPadding =
                Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(tag);
        assertFalse(HmacSha256Base64V1.verify(
                VECTOR_KEY, MESSAGE, urlNoPadding));
    }

    @Test
    void rejectsMalformedOrTamperedSignatures() throws Exception {
        String[] bad = {
                "", "=", EXPECTED + "=",
                EXPECTED.replace("/", "_"),
                EXPECTED.substring(0, 10) + " " +
                        EXPECTED.substring(11),
                EXPECTED.substring(0, 10) + "\n" +
                        EXPECTED.substring(11)
        };
        for (String candidate : bad) {
            assertFalse(HmacSha256Base64V1.verify(
                    VECTOR_KEY, MESSAGE, candidate));
        }

        byte[] changed = Base64.getDecoder().decode(EXPECTED);
        changed[0] ^= (byte) 0x01;
        String changedB64 =
                Base64.getEncoder().encodeToString(changed);
        assertFalse(HmacSha256Base64V1.verify(
                VECTOR_KEY, MESSAGE, changedB64));
    }
}
```

The example uses **JUnit 5**, which requires declaring the dependency in the project to run. This is STEP 4 material and has not been executed through a build or dedicated QA suite. In production, never use test keys, test nonces, or vector signature headers as real credentials.

### 14.2. Independent tests without relying on signer and verifier sharing the same bug

In addition to Java tests, maintain an independent golden fixture:

```text
algorithm = HmacSHA256
secretHex = 0b repeated 20 times
messageUtf8 = "Hi There"
rawTagHex = b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7
base64BasicPadded = sDRMYdjbOFNcqK/OrwvxK4gdwgDJgz2nJuk3bC4yz/c=
base64UrlUnpadded = sDRMYdjbOFNcqK_OrwvxK4gdwgDJgz2nJuk3bC4yz_c
```

A Java, Go, Python, or other SDK client must produce the **exact `rawTagHex`** before comparing Base64 strings. If the hex matches yet the signature fails, the bug almost certainly lies in **encoding/format or transport**. If the hex is wrong, go back to **secret, canonical bytes, and algorithm**.

## 15. When should unpadded Base64 be used?

There are protocols that **intentionally** use **unpadded** Base64URL, such as many URL-safe token formats. That does not mean unpadded Base64 is cryptographically wrong; it simply **does not conform** to this lesson's padded V1 contract.

When designing a new version using unpadded Base64URL, state it explicitly:

| Property | Padded Basic Base64 V1 | Unpadded Base64URL V2 (example) |
| --- | --- | --- |
| HMAC | Full HMAC-SHA-256, 32 bytes | Full HMAC-SHA-256, 32 bytes |
| Alphabet | `A-Z a-z 0-9 + /` | `A-Z a-z 0-9 - _` |
| Trailing `=` | **Mandatory 1** | **None** |
| Character count | **44** | **43** |
| Java encoder | `Base64.getEncoder()` | `Base64.getUrlEncoder().withoutPadding()` |
| Java decoder | `Base64.getDecoder()` + canonical check | `Base64.getUrlDecoder()` + canonical check |
| Selection policy | Per **trusted contract** | Only endpoints/clients/versions configured for V2 |

The V2 verifier must likewise check **exact 43 characters**, decode to **32 bytes**, and **re-encode with URL encoder withoutPadding** and compare against the input string. Do not infer version solely from signature length and automatically switch to the most permissive format.

If gradual migration is needed during key rotation, manage the **signing contract and version support window** separately from the secret lifecycle. Rotating keys and changing encoding are **two different kinds of changes**; do not accidentally mix them in the same fallback.

## 16. Practice exercise

A Java API receives HMAC-SHA-256 signatures in the `X-Signature` header; the contract mandates a full **32-byte** tag, **padded** Basic Base64, and signed timestamp/nonce. The API runs behind a gateway with partners using Java, Go, and JavaScript.

Answer the following:

1. How many padded Base64 characters does a 32-byte tag produce? How many `=` signs?
2. How many padded Base64 characters does a 16-byte tag produce? Does padding indicate security strength?
3. A client sends 43 unpadded Base64 characters while the server requires V1. Should the server append `=` and accept it?
4. Why is `Base64.getDecoder().decode(...)` succeeding insufficient to conclude the signature conforms to the contract?
5. Which encoders/decoders does Java provide for Basic, URL, and MIME? Why is the MIME decoder unsuitable for verifying strict signature headers?
6. If a client sends Base64URL with `_` instead of `/`, can the decoded raw tag match the Basic tag? Should V1 accept it?
7. Why must `Base64(fullTag).substring(...)` not be used to create a truncated HMAC?
8. If a verifier truncates the expected tag to `suppliedTag.length`, what case can an attacker exploit?
9. When key rotation occurs while full-tag HMAC-SHA-256 and padded Basic Base64 remain unchanged, do signature length and `=` count change?
10. If a gateway moves the signature from a header into a query string, what issue can the `+` character encounter?
11. If the signature header has valid padding yet HMAC mismatches, which layer will you inspect next?
12. If the raw HMAC is valid yet the nonce was used previously, should the request be accepted?
13. If a client has a valid signature yet lacks permission to operate on the specified merchant, which step must reject?
14. When releasing V2 unpadded Base64URL, how do you prevent the server from automatically falling back to an older, disallowed version?
15. Add a test ensuring a Base64 string with noncanonical pad bits is rejected, even if some decoder still returns valid bytes.

**Suggested answers:** (1) 44 characters, one `=`; (2) 24 characters, two `==`, padding only reflects source byte length; (3) no under strict V1, fix the sender or use a new versioned contract; (4) decoders may accept noncanonical representations, must check byte length and re-encoding; (5) `getEncoder/getDecoder`, `getUrlEncoder/getUrlDecoder`, `getMimeEncoder/getMimeDecoder`; (6) it can decode to the same raw bytes, but uses the wrong alphabet so V1 rejects; (7) truncate raw bytes before encoding; (8) 0- or 1-byte tags; (9) no; (10) form decoders may turn `+` into a space; (11) canonical request, secret/keyId, method/URI/headers/body, proxy; (12) no, replay store blocks it; (13) authorization; (14) version allowlist and validity window; (15) decode then re-encode and compare text exactly.

## 17. Summary

**The `=` character of Base64 is not part of the raw HMAC signature and neither strengthens nor weakens the algorithm.** It merely expresses byte grouping for Base64 transport. For **full 32-byte HMAC-SHA-256**, **padded** Basic Base64 is always **44 characters, with exactly one trailing `=`**. For a **16-byte truncated tag**, padded Base64 is **24 characters, with exact trailing `==`**.

In HTTP request authentication, you must align **algorithm, raw tag length, alphabet, padding policy, and canonical representation** per contract version. The verifier should restrict headers, decode with the exact alphabet, validate **fixed tag length**, **re-encode canonically**, and compare **raw HMAC bytes**. Valid padding does not substitute for an accurate canonical request, timestamp/nonce anti-replay, key rotation, proxy/gateway consistency, and authorization. By testing end-to-end from **raw tag → Base64 → HTTP transport → verifier**, learners can distinguish encoding errors from cryptographic errors and resolve them without lowering system security.
