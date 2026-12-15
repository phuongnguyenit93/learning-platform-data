# Base64url

## 1. What problem does Base64url solve in HMAC request authentication?

In the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module, client and server share a **shared secret** to authenticate an HTTP request. Both sides agree on a signing contract (*canonical request*) comprising the HTTP method, URI, selected headers, and body/body hash. The client computes HMAC over that exact byte sequence; the server reconstructs the same byte sequence and computes HMAC to verify.

An HMAC-SHA256 returns **32 bytes of binary data**. These bytes cannot be arbitrarily inserted into an HTTP header or URL as UTF-8 text: they may contain NUL bytes, control characters, or bytes that cannot be represented as a valid string. **Base64url** converts a binary byte array into an **ASCII string safe for URL contexts**, while also being convenient for use in HTTP headers.

```text
canonical HTTP request --UTF-8--> canonicalBytes
                                  |
                            HMAC-SHA256(secret, canonicalBytes)
                                  |
                            32-byte raw MAC tag
                                  |
                      Base64url encode, no padding
                                  |
                   X-Signature: <43 ASCII characters>
```

**Core point:** Base64url is only a **representation of the signature**, not a signing algorithm, not an encryption layer keeping data secret, and does not by itself authenticate the client. A Base64url value can be read/decoded by anyone. Authenticity comes from the **HMAC tag matching** the tag independently computed by the server using a trusted shared secret.

The *Base64url* lesson belongs to the **Signature encoding** chapter. After this lesson, learners can:

- Distinguish standard Base64 from Base64url per RFC 4648, including alphabet, `=` characters, and no-padding.
- Explain why a 32-byte HMAC-SHA256 output is represented by **43 unpadded Base64url characters**.
- Design a strict `X-Signature` contract that accepts only **a single canonical representation** of the tag.
- Write Java 17 to encode/decode, validate format, compare raw HMAC bytes, and handle errors without bypassing authentication.
- Test headers, query strings, proxies/gateways, timestamps/nonces, key rotation, and the **authentication/authorization** boundary.
- Use **independent golden test vectors** to catch bugs that `sign() -> verify()` tests within the same class might miss.

## 2. Which characters differ between Base64url and standard Base64?

Base64 (RFC 4648) converts **3 bytes** into **4 characters** by splitting data into 6-bit groups. Standard Base64 uses a 64-character alphabet; Base64url uses mostly the same alphabet but replaces two characters that can cause issues in URLs.

| Index in alphabet | Standard Base64 | Base64url |
| --- | --- | --- |
| 0–25 | `A–Z` | `A–Z` |
| 26–51 | `a–z` | `a–z` |
| 52–61 | `0–9` | `0–9` |
| 62 | `+` | **`-`** |
| 63 | `/` | **`_`** |
| Padding when byte count is not divisible by 3 | Usually uses `=` | May use `=` per protocol; **this lesson forbids padding** |

Example with three bytes:

```text
Raw bytes (hex): fb ff ff
Base64:          +///
Base64url:       -___
```

The two strings above decode to the **same three bytes**, but use different alphabets. They **must not** be used interchangeably in a signing protocol that chose Base64url.

Some easy-to-verify examples:

| Input bytes | Standard Base64 | Padded Base64url | Unpadded Base64url |
| --- | --- | --- | --- |
| UTF-8 `foo` | `Zm9v` | `Zm9v` | `Zm9v` |
| UTF-8 `fo` | `Zm8=` | `Zm8=` | `Zm8` |
| UTF-8 `f` | `Zg==` | `Zg==` | `Zg` |
| Byte `FF` (hex) | `/w==` | `_w==` | `_w` |
| Bytes `FB FF FF` (hex) | `+///` | `-___` | `-___` |

**Why is a URL-safe alphabet needed?** The `+` character can be interpreted as a space by `application/x-www-form-urlencoded` query processors; `/` serves as the path separator in URLs. The `=` sign may need escaping or cause ambiguity in some data transfer interfaces. Base64url uses `-` and `_` to reduce these collisions.

However, using Base64url **does not mean secrets or tokens may be put in URLs arbitrarily**. URLs/queries can be recorded in access logs, history, analytics, and referrers. For HMAC request authentication, prefer passing the tag in a **dedicated header**, using TLS, and restricting logs.

### 2.1. Base64url is not URL encoding

Three distinct operations to avoid confusing:

- **Base64url encoding:** byte array `FB FF FF` → `-___`.
- **URL percent encoding:** turns an escaped byte/character into `%HH`, such as `+` → `%2B`.
- **Form decoding:** some query parsers interpret a raw `+` as a space.

Do not generate a signature by "standard Base64 first, then URL-encode the string" if the contract requires **unpadded Base64url**. Two strings may decode to the same tag yet have **different representations**, hurting interoperability, causing inconsistent cache/key comparisons, or creating multiple aliases for the same cryptographic proof.

## 3. Why does 32-byte HMAC-SHA256 become 43 characters?

HMAC-SHA256 outputs **256 bits = 32 bytes**.

Base64 represents each character with 6 bits, so the padded length is:

```text
encodedPaddedLength = 4 * ceil(byteCount / 3)

HMAC-SHA256: 4 * ceil(32 / 3)
           = 4 * 11
           = 44 characters
```

Because `32 = 10*3 + 2`, the final group has only 2 bytes, so standard Base64 has **one `=`** at the end. When the contract chooses **unpadded** Base64url, dropping the trailing `=` leaves **43 characters**.

```text
HMAC-SHA256:            32 raw bytes
Padded Base64url:       44 characters, ending with "="
Unpadded Base64url:     43 characters, no "="
```

This is the **tag length of full HMAC-SHA256**, not a universal length across all algorithms. For example:

| Primitive/output | Output bytes | Unpadded Base64url |
| --- | ---: | ---: |
| HMAC-SHA256, full tag | 32 | 43 characters |
| HMAC-SHA512, full tag | 64 | 86 characters |
| HMAC-SHA256 truncated to 16 bytes per separate protocol | 16 | 22 characters |

**In this lesson's contract, tags are not truncated.** Accepting shorter tags, dropping a few bytes, or "comparing prefixes" changes the security level and must be designed/evaluated separately.

### 3.1. Padding bits and canonical form

Base64 uses 6-bit groups. For a 32-byte input, the 43rd Base64url character contains only 4 data bits; the **remaining two low bits are padding bits and must be 0** in canonical representation.

Some decoders only care about the data bits and may decode multiple distinct strings to the **same 32-byte array** if unused bits are unchecked. Therefore, a decoder returning 32 bytes **does not by itself prove** the original string had a **unique spelling**.

The protocol should check:

1. Alphabet contains only `A–Z`, `a–z`, `0–9`, `-`, `_`.
2. Length is **exactly 43 characters**, with no `=`, SP, TAB, or newlines.
3. Base64url decodes to **exactly 32 bytes**.
4. **Re-encode** the decoded bytes using unpadded Base64url and require the result to **match the input string exactly**.

Step 4 verifies canonical representation (including trailing unused bits in the final group). Do not assume all decoder libraries check these bits the same way.

**Note:** Text comparison `encoded.equals(input)` in step 4 is only for **validating canonical spelling**; proving authenticity still requires comparing the **raw HMAC bytes** against the recomputed result in a timing-safe manner.

## 4. Correct order of operations: sign bytes, then encode

### 4.1. Client flow

```mermaid
flowchart TD
    A["HTTP method, URI, signed headers, body"] --> B["Build canonical request per version"]
    B --> C["Encode canonical text to UTF-8 bytes"]
    C --> D["HMAC-SHA256(sharedSecret, canonicalBytes)"]
    D --> E["32-byte tag"]
    E --> F["Unpadded Base64url"]
    F --> G["X-Signature header: 43 ASCII chars"]
```

This order matters: **HMAC takes canonical request bytes**, not the string `Base64url(canonical request)` unless the protocol contract **explicitly specifies** that. Here, Base64url is **used only to transport the output tag**.

### 4.2. Server flow

```mermaid
flowchart TD
    A["Receive HTTPS request"] --> B["Validate HTTP header occurrence/format"]
    B --> C["Lookup credential by clientId + keyId"]
    C --> D{"Key ACTIVE, valid owner/algorithm?"}
    D -- "No" --> X["Reject authn"]
    D -- "Yes" --> E["Rebuild canonicalBytes from actually received request"]
    E --> F["Compute HMAC-SHA256 with credential secret"]
    B --> G["Read Base64url X-Signature"]
    G --> H{"Exactly 43 chars,\ncanonical, decodes to 32 bytes?"}
    H -- "No" --> X
    H -- "Yes" --> I["Safely compare raw HMAC bytes"]
    F --> I
    I --> J{"HMAC matches?"}
    J -- "No" --> X
    J -- "Yes" --> K["Check timestamp + atomic nonce claim"]
    K --> L{"Fresh request?"}
    L -- "No" --> X
    L -- "Yes" --> M["Verified principal from credential"]
    M --> N["Authorization by action/resource"]
```

At no step is the client permitted to supply a **self-declared canonical request** and ask the server to trust it. The server must construct the input from the actual request received at the agreed verification point. If a proxy rewrites path/query/headers before this step without a trusted contract, HMAC may fail or protect the wrong semantics.

### 4.3. Common mistakes

```java
// WRONG: treating HMAC byte tag directly as a UTF-8 string.
String signature = new String(rawMacBytes, StandardCharsets.UTF_8);

// WRONG: using standard Base64 instead of Base64url required by contract.
String signature = Base64.getEncoder()
        .encodeToString(rawMacBytes);

// WRONG: HMAC over encoded hex/tag string instead of canonical request.
// Mac mac = ...;
// byte[] tag = mac.doFinal(base64Text.getBytes(UTF_8));

// RIGHT: encode ONLY AFTER computing HMAC on canonicalBytes.
String signature = Base64.getUrlEncoder().withoutPadding()
        .encodeToString(rawMacBytes);
```

The second mistake **does not change the HMAC bytes**, but changes the **wire transport**: the output may contain `+`, `/`, and `=`, violating the unpadded Base64url contract.

## 5. Sample signing contract: HTTP-HMAC-B64URL-V1

So testing does not rely on guesswork, this lesson defines **an illustrative contract**, not a mandatory standard across JCA or every API. The contract has two parts:

- **Canonical request input:** specifies which bytes enter HMAC.
- **Signature encoding:** specifies how to turn the 32-byte HMAC tag into the `X-Signature` header value.

### 5.1. Signed request

```http
POST /v1/payments?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-42
X-Key-Id: key-2026-11
X-Timestamp: 1790000000
X-Nonce: A1b2C3d4E5f6G7h8
X-Signature: <43-character-base64url-no-padding>

{"paymentId":"p-101","amount":250000}
```

Contract rules:

1. Exact-case method `POST`, raw path `/v1/payments`, and raw query `currency=VND` captured at the verification point before rewriting.
2. Authority `api.example.test` validated by ingress per host/tenant policy; do not trust self-asserted `X-Forwarded-Host`.
3. Required signed headers: `content-type`, `x-client-id`, `x-key-id`, `x-timestamp`, `x-nonce`. Lowercase names in fixed order; reject duplicate/missing headers and CR/LF in header values.
4. `Content-Type` in the example is strictly `application/json`. Any other field meaningful to business logic must be signed or protected by an equivalent trust boundary.
5. Body hash is lowercase hex SHA-256 of the **exact UTF-8 body bytes as sent by the client**, after removing transfer framing and before JSON parser re-serialization.
6. Join lines with LF (`\n`), **no trailing LF**, and encode the whole string as UTF-8.
7. The HMAC-SHA256 secret is looked up from the credential store by `clientId + keyId`, never sent by the client. The algorithm is tied to the credential/server policy; do not let a client header pick the crypto primitive.
8. The signature header **is excluded from the canonical request** because it is the HMAC output; its header value must be **unpadded** Base64url, exactly 43 characters, representing all 32 bytes.

### 5.2. 11-line canonical request

```text
HTTP-HMAC-B64URL-V1
POST
/v1/payments
currency=VND
authority:api.example.test
content-type:application/json
x-client-id:merchant-42
x-key-id:key-2026-11
x-timestamp:1790000000
x-nonce:A1b2C3d4E5f6G7h8
a52d7498729a2c266afcb91b926ed2188e2c646b66613d69d7c87b9677ad34e8
```

The last line is the **precomputed** SHA-256 of the body byte sequence:

```json
{"paymentId":"p-101","amount":250000}
```

There are no line breaks in the JSON body fixture. The canonical input above has **11 lines**, **265 UTF-8 bytes**, and no trailing LF.

This is a test contract with fixed method/path for clarity, not a protocol every endpoint must use. Real APIs must specify percent encoding, duplicate queries, authority/Host, signed headers, and body content coding so client–gateway–server agree on the exact same bytes.

## 6. Golden test vector: knowing the exact expected output

**Fixed, public test key**, for practice only:

```text
Key hex (32 bytes):
000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f

Canonical input:
11 UTF-8 lines in section 5.2; LF, no trailing LF, 265 bytes

SHA-256(body) hex:
a52d7498729a2c266afcb91b926ed2188e2c646b66613d69d7c87b9677ad34e8

HMAC-SHA256 raw tag hex (32 bytes):
63aa6a1d9b21d14a0e322849f1cc32f83006949cc5bf6354f0ad0091c0e4ba98

Padded standard Base64:
Y6pqHZsh0UoOMihJ8cwy+DAGlJzFv2NU8K0AkcDkupg=

UNPADDED Base64url (43 characters):
Y6pqHZsh0UoOMihJ8cwy-DAGlJzFv2NU8K0AkcDkupg
```

This golden vector was computed independently using HMAC-SHA256 on the byte input above. The `+` in standard Base64 becomes `-` in Base64url, and the trailing `=` is dropped. Both strings decode to the **same tag bytes**, but the contract only accepts the **unpadded Base64url string**.

Do not confuse a golden test with end-to-end authentication: timestamp `1790000000` is a fixed fixture value and is not guaranteed to be within the valid window when run. The golden vector verifies **canonicalization, HMAC, and encoding**; authentication integration tests must generate fresh timestamps/nonces, rebuild the canonical request, and re-sign.

### 6.1. Why is an independent expected tag needed?

If a team implements both `encode()` and `decode()` using standard Base64 by mistake, `decode(encode(raw))` will still pass. Likewise, `sign()` and `verify()` might both omit a critical header and round-trip tests would remain green.

A quality vector should record the **test secret**, exact canonical bytes, raw tag bytes, and expected Base64url. Then:

- Assert HMAC over canonical bytes equals the expected raw tag.
- Assert encoding the expected raw tag equals the expected Base64url.
- Assert strictly decoding the expected Base64url equals the expected raw tag.
- Assert padded/standard Base64 and noncanonical aliases are **rejected by the protocol**.
- Assert mutating a single byte of signed data cannot reuse the old tag.

## 7. Java 17: strict Base64url encode/decode

The JDK provides direct support via:

- `Base64.getUrlEncoder().withoutPadding()`: generates unpadded Base64url strings.
- `Base64.getUrlDecoder()`: decodes the URL-safe alphabet. The decoder **does not replace full protocol validation**.
- `Mac.getInstance("HmacSHA256")`: computes raw tag bytes.
- `MessageDigest.isEqual(expected, supplied)`: compares tag bytes suitably for MAC verification.

The example below is a standalone helper runnable on Java 17 using the test vector from section 6.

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

public final class HmacBase64UrlV1 {
    private static final String HMAC = "HmacSHA256";
    private static final int TAG_BYTES = 32;
    private static final Pattern ENCODED_TAG =
        Pattern.compile("[A-Za-z0-9_-]{43}");

    private HmacBase64UrlV1() {}

    public static String encodeTag(byte[] rawTag) {
        if (rawTag == null || rawTag.length != TAG_BYTES) {
            throw new IllegalArgumentException("Expected 32-byte HMAC tag");
        }
        return Base64.getUrlEncoder().withoutPadding()
            .encodeToString(rawTag);
    }

    // Throws IllegalArgumentException for signatures violating wire format.
    public static byte[] decodeCanonicalTag(String encoded) {
        if (encoded == null
                || !ENCODED_TAG.matcher(encoded).matches()) {
            throw new IllegalArgumentException(
                "Signature must be 43 Base64url characters");
        }

        final byte[] tag;
        try {
            tag = Base64.getUrlDecoder().decode(encoded);
        } catch (IllegalArgumentException malformed) {
            throw new IllegalArgumentException(
                "Malformed Base64url signature", malformed);
        }
        if (tag.length != TAG_BYTES) {
            throw new IllegalArgumentException("HMAC tag length mismatch");
        }

        // Reject noncanonical aliases, including trailing unused bits.
        if (!encodeTag(tag).equals(encoded)) {
            throw new IllegalArgumentException(
                "Noncanonical Base64url signature");
        }
        return tag;
    }

    public static byte[] hmacSha256(byte[] sharedSecret,
                                    byte[] canonicalBytes)
            throws GeneralSecurityException {
        if (sharedSecret == null || sharedSecret.length < 32
                || canonicalBytes == null) {
            throw new IllegalArgumentException(
                "Invalid configured secret/canonical bytes");
        }
        Mac mac = Mac.getInstance(HMAC);
        mac.init(new SecretKeySpec(sharedSecret, HMAC));
        return mac.doFinal(canonicalBytes);
    }

    public static String sign(byte[] sharedSecret,
                              byte[] canonicalBytes)
            throws GeneralSecurityException {
        return encodeTag(hmacSha256(sharedSecret, canonicalBytes));
    }

    public static boolean verify(byte[] sharedSecret,
                                 byte[] canonicalBytes,
                                 String suppliedSignature)
            throws GeneralSecurityException {
        final byte[] received;
        try {
            received = decodeCanonicalTag(suppliedSignature);
        } catch (IllegalArgumentException invalidSignatureFormat) {
            return false;
        }

        // Compare MAC BYTES, not encoded text.
        byte[] expected = hmacSha256(sharedSecret, canonicalBytes);
        return MessageDigest.isEqual(expected, received);
    }

    // Fixture with JSON body and 11-line canonical request.
    private static byte[] canonicalFixture()
            throws GeneralSecurityException {
        byte[] body = (
            "{\"paymentId\":\"p-101\",\"amount\":250000}"
        ).getBytes(StandardCharsets.UTF_8);
        String digest = HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(body)
        );

        String canonical = String.join("\n",
            "HTTP-HMAC-B64URL-V1",
            "POST",
            "/v1/payments",
            "currency=VND",
            "authority:api.example.test",
            "content-type:application/json",
            "x-client-id:merchant-42",
            "x-key-id:key-2026-11",
            "x-timestamp:1790000000",
            "x-nonce:A1b2C3d4E5f6G7h8",
            digest
        );
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static void mustReject(String input) {
        try {
            decodeCanonicalTag(input);
            throw new AssertionError("Expected rejected signature");
        } catch (IllegalArgumentException expected) {
            // Expected: input does not conform to V1 wire protocol.
        }
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        byte[] key = new byte[32];
        for (int i = 0; i < key.length; i++) {
            key[i] = (byte) i; // 00..1f; TEST KEY, do not use in production.
        }

        byte[] canonical = canonicalFixture();
        if (canonical.length != 265) {
            throw new AssertionError("Canonical input bytes changed");
        }

        String expectedHex =
            "63aa6a1d9b21d14a0e322849f1cc32f8"
          + "3006949cc5bf6354f0ad0091c0e4ba98";
        byte[] raw = hmacSha256(key, canonical);
        if (!Arrays.equals(raw, HexFormat.of().parseHex(expectedHex))) {
            throw new AssertionError("Raw HMAC mismatch");
        }

        String expectedUrl =
            "Y6pqHZsh0UoOMihJ8cwy-DAGlJzFv2NU8K0AkcDkupg";
        if (!encodeTag(raw).equals(expectedUrl)) {
            throw new AssertionError("Base64url mismatch");
        }
        if (!verify(key, canonical, expectedUrl)) {
            throw new AssertionError("Golden signature must verify");
        }

        // Reject padding or standard Base64 alphabet.
        mustReject(expectedUrl + "=");
        mustReject(
            "Y6pqHZsh0UoOMihJ8cwy+DAGlJzFv2NU8K0AkcDkupg");
        mustReject(" " + expectedUrl);
        mustReject(expectedUrl + "\n");

        // Tag ends with 'g'. Replacing with 'h' creates an alias with
        // different low-order pad bits, which is noncanonical.
        mustReject(expectedUrl.substring(0, 42) + "h");

        // Mutate signed data, keep old tag => HMAC mismatch.
        byte[] tampered = Arrays.copyOf(canonical, canonical.length);
        tampered[0] ^= 1;
        if (verify(key, tampered, expectedUrl)) {
            throw new AssertionError("Tampered request must fail");
        }

        System.out.println("HMAC/Base64url test vectors OK");
    }
}
```

### 7.1. Why does the validator have multiple layers?

1. **Regex/alphabet and length:** reject signatures containing `=`, `+`, `/`, SP/HTAB, newlines, and Unicode early. Accept only **43 ASCII characters** per the contract.
2. **Decode:** convert the string to bytes via `getUrlDecoder()`; catch `IllegalArgumentException` for syntactically invalid input.
3. **Raw length:** require a **32-byte** tag; never arbitrarily accept 16 bytes, 64 bytes, or a truncated tag.
4. **Canonical re-encode:** ensure only one Base64url spelling is accepted for the same raw tag, including trailing bits in the final group.
5. **HMAC and comparison:** compute the tag independently from the canonical request and trusted shared secret; `MessageDigest.isEqual` compares **32 raw bytes**. Do not use `String.equals` on the signature string as a substitute for cryptographic verification.

`MessageDigest.isEqual` is used to limit timing leaks during tag comparison, but **it does not make the entire API automatically constant-time**. Length/format validation, credential lookup, and API errors can still exhibit timing differences. Applications need rate limiting, appropriate internal error classification, and responses that avoid leaking key or credential information.

### 7.2. Limitations of the Java example

- `canonicalFixture()` uses a **fixed test request** to verify HMAC and Base64url; production must construct canonical bytes from the actual received HTTP request, validating method, raw URI/query, signed headers, duplicates, body representation, authority, and protocol version.
- `hmacSha256()` rejects secrets shorter than 32 bytes **per the example policy**. Real secrets must be generated with a CSPRNG, provisioned per client/environment, and stored securely. **Never** accept a secret from a signature header.
- `verify()` only checks the HMAC. It does not check credential state, timestamp, nonce, key rotation, or business permissions; those steps must be added in the authentication pipeline.
- If `Mac.getInstance` lacks a provider or `mac.init` rejects a key, the exception is a **system/credential error**. Do not catch it and let the request through, nor fall back to a weaker algorithm.
- The `X-Signature` header in the HTTP adapter must have **a single occurrence**. A function accepting a `String` here cannot detect two headers that were already merged upstream by a proxy/framework.
- Do not confuse `HexFormat` in the fixture (used to represent the body digest) with Base64url for the **raw HMAC tag**. The two formats serve two different purposes.

## 8. Wire contract: header, Authorization, and query

### 8.1. Example using X-Signature

```http
POST /v1/payments?currency=VND HTTP/1.1
Host: api.example.test
X-Client-Id: merchant-42
X-Key-Id: key-2026-11
X-Timestamp: 1790000000
X-Nonce: A1b2C3d4E5f6G7h8
Content-Type: application/json
X-Signature: Y6pqHZsh0UoOMihJ8cwy-DAGlJzFv2NU8K0AkcDkupg

{"paymentId":"p-101","amount":250000}
```

This is a **request fixture** matching the signing data and test key in section 6. In a real system, the fixed timestamp will be expired, so do not treat this as a production request that succeeds at any time.

**What to test at ingress:**

- Exactly one `X-Signature` header; reject duplicates of the same name, even with different casing.
- Header contains no newlines, CR, extra spaces, `=` characters, or characters outside the unpadded Base64url alphabet per contract.
- Do not automatically `trim()` characters outside protocol rules to "rescue" invalid input. If the HTTP parser already handled OWS framing at the edge, the verifier checks the exact **header value defined by the contract**; avoid having two differing processors.
- Do not read signatures from self-declared `X-Original-Signature` or `X-Forwarded-*` headers.
- Do not add `X-Signature` to the canonical signed headers list: signing the signature creates a circular dependency.

### 8.2. When placing Base64url in a query parameter

Some services use signed URLs where the signature is in the query. Base64url reduces the need to percent-encode `+`, `/`, and `=`, but requires explicit rules:

1. The signature parameter is **excluded from the signed portion** according to a deterministic rule, similar to excluding the `X-Signature` header.
2. **Duplicate signature parameters** (`sig=a&sig=b`) must be rejected before a parser selects the first or last value.
3. Build the canonical query per contract, without parsing `+` into space on one side while leaving it unchanged on the other.
4. Do not alter the signature by URL-decoding it **an extra time**; the signature must be verified against the exact published Base64url representation.
5. Limit TTL, enforce nonce/idempotency, and manage the risk of URLs appearing in browser history, logs, proxies, and referrers; never put a shared secret in a URL.

This lesson prefers **header transport**; if building signed URLs, create a separate contract version specifying how the signature field is separated from the signed query.

### 8.3. Do not confuse with JWT/JWS

JWT/JWS also use Base64url in some components, but that **does not mean** a 43-character Base64url string in `X-Signature` is a JWT. Compact JWT representations typically have dot-separated parts and different signing rules.

Do not take a JWT signature, OAuth token, or `Authorization: Bearer ...` value and pass it to the HMAC request verifier just because they can contain Base64url characters. **Similar format does not mean the same authentication mechanism.**

## 9. Gateways/proxies and common encoding pitfalls

```mermaid
flowchart LR
    C["Client: raw HMAC -> Base64url"] -->|"HTTPS + X-Signature"| G["Ingress HTTP parser"]
    G --> F["Validate header count/format"]
    F --> V["Strict decode -> raw tag -> HMAC compare"]
    V --> P["Verified principal"]
    P -->|"Authenticated internal hop"| S["Backend authorization"]
    G -. "Bad rewrite / coalescing" .-> E["Header ambiguity, altered signature"]
```

| Transformation | Risk | How to test or prevent |
| --- | --- | --- |
| Gateway changes casing of `X-Signature` name | HTTP field names are case-insensitive | Look up field even when lowercase; signature value is **case-sensitive** |
| Gateway adds leading/trailing SP to value | May violate contract, parser handles OWS | Define parsing boundary; do not arbitrarily trim in verifier |
| Gateway coalesces two `X-Signature` headers | Loses duplicate info or creates comma-separated string | Reject duplicates before coalescing |
| Converts Base64url to standard Base64 | `-` becomes `+`, `_` becomes `/`, may add `=` | Never change encoding after signing; strict contract rejects |
| Header split/wrapped across multiple lines | CR/LF/obs-fold, parser disagreement | Reject or block at HTTP stack |
| API client sends `+` in query instead of `-` | Form decoder may turn plus into SP | Use Base64url and test through query parser |
| Proxy percent-encodes `-` or `_` | Signature text representation may change | Lock down raw vs. decoded query reading; do not decode arbitrarily |
| Middleware runs `URLDecoder.decode` on signature header | Treats header data with unsuitable query syntax | Header values must follow wire contract, not form-decoding |
| HTTP/1.1 → HTTP/2/3 | Lowercase header names, different framing | Sign semantic components; test that header value is preserved without duplicates |
| Gateway rewrites URI/body after verification | Business logic may process a different request than signed | Verify before transform or pass trusted representation |
| Backend reachable bypassing gateway | May skip HMAC step | Enforce network/mTLS controls or add equivalent verifier |
| Signature recorded in access logs | Could be copied for replay if nonce layer fails | Redact signatures, protect logs, and enforce nonce checks |

**Observation:** A Base64url signature in a header does not change merely because HTTP/2 requires lowercase field names. The header name and **signature value** are two distinct parts; the Base64url value is **case-sensitive** and must not be lowercased.

If the verifier runs at the gateway and forwards the principal to the backend, the gateway must strip any externally supplied `X-Verified-Client` headers before setting authenticated metadata. The backend must only trust the principal when the connection/source is authenticated (e.g., mTLS or verified internal assertion), never merely because a header looks valid.

## 10. Error routing: format, HMAC, freshness, and authorization

Do not lump every error into a single "Base64 decode failed", because that hides the root cause and misleads operations.

| Error group | Example | Nature | Safe behavior |
| --- | --- | --- | --- |
| **Malformed signature** | `X-Signature` missing, duplicated, length 42/44, contains `+`, `/`, `=`, whitespace | Input violates encoding protocol | Reject authentication; do not invoke business logic |
| **Noncanonical Base64url** | Last char has altered pad bits yet decodes to same bytes | Multiple spellings for the same raw tag | Reject before HMAC comparison |
| **Invalid HMAC** | Canonical encoding matches, but tag mismatches | Wrong data, secret, or signature | Reject authentication |
| **Credential revoked** | Key ID revoked even if raw HMAC matches | Credential not permitted | Reject authentication at all verifiers |
| **Replay/stale request** | Tag valid but timestamp old/nonce already used | Fails freshness proof | Reject authentication |
| **Authorization denied** | Authn succeeded but principal lacks scope | Insufficient permission on action/resource | Usually `403 Forbidden` |
| **Cryptographic backend unavailable** | `NoSuchAlgorithmException` or key store error | Infrastructure cannot verify safely | **Fail-closed**; return appropriate service error, never allow through |

For HTTP status codes, missing/invalid credentials or unauthenticated requests are typically handled as **401 Unauthorized** per API contract; some systems may return **400** for very early syntax errors. More important than the exact status code is that **no business execution path bypasses verification**. Infrastructure failures like missing provider algorithms or broken nonce stores should be surfaced clearly internally; do not pretend they are mass invalid client signatures.

**Never log** raw shared secrets, sensitive full request bodies, or full production signatures for "debugging." You may log error codes, request IDs, policy-validated key IDs, signature length, bounded hashes/fingerprints, and timestamps; restrict access to logs.

## 11. Timestamp, nonce, and key rotation are not inside Base64url

A syntactically valid Base64url tag can still be a copy of an old request. That is a **replay** risk, not an encoding bug.

Safe workflow:

1. Use `(clientId, keyId)` to look up the exact credential; verify `HmacSHA256` algorithm, environment, owner, and `ACTIVE` status.
2. Construct the canonical request from method, raw URI/query, signed headers, and body hash at the authentication boundary.
3. Strictly decode `X-Signature` into the 32-byte tag, recompute HMAC, and compare raw bytes.
4. Check that the signed timestamp falls within the window, e.g., ±300 seconds per trusted server clock.
5. Claim the **signed nonce** atomically in a shared per-client store with a TTL covering the validity window; reject all subsequent claims.
6. Create the verified principal from the authenticated credential, then run authorization for scope, action, and resource; apply business idempotency for sensitive operations.

**Do not claim the nonce before HMAC**: an attacker without the secret could send forged requests to consume legitimate clients' nonces. If the nonce store is unavailable, sensitive endpoints must fail-closed.

**Key rotation:** `X-Key-Id` is included in signed data so the server selects the secret by record. Planned rotation may have an approved overlap window; suspected compromised keys must be `REVOKED` immediately across all verifiers. Rotating keys **does not change the Base64url format** while full HMAC-SHA256 remains in use: the raw tag stays 32 bytes and text stays 43 characters.

**Compromised secret:** anyone holding the secret can generate **a new tag, new timestamp, and new nonce** with completely valid Base64url encoding. Base64url, timestamps, and nonces cannot fix a shared-secret compromise; the key must be revoked and blast radius investigated.

**Authorization:** a client with a valid secret can sign a request creating a payment for an account it does not own. HMAC authentication may pass; the service must still return **403** (or a resource-hiding response per policy) if permissions are insufficient. A well-formed signature string does not mean the caller has business authorization.

## 12. Base64url and request authentication test matrix

For effective learning, separate tests for **pure encoding**, **sign/verify**, **HTTP integration**, and **security/replay**. Use fixed test keys for golden vectors; never copy production secrets into tests.

### 12.1. Encoding and canonical representation

| Test | Input / operation | Expected |
| --- | --- | --- |
| E01 | Encode UTF-8 `foo` | `Zm9v` |
| E02 | Encode UTF-8 `fo` unpadded | `Zm8` |
| E03 | Encode UTF-8 `f` unpadded | `Zg` |
| E04 | Encode `FB FF FF` | `-___`; not `+///` |
| E05 | Encode byte `FF` | `_w`; not `/w==` |
| E06 | Encode 32-byte raw tag | **43 characters**, unpadded Base64url regex |
| E07 | Input contains `+` | Reject, standard Base64 alphabet |
| E08 | Input contains `/` | Reject, standard Base64 alphabet |
| E09 | Input ends with `=` | Reject, padding not in V1 |
| E10 | Input contains SP/HTAB | Reject, do not auto-trim to pass |
| E11 | Input contains CR/LF | Reject, do not treat MIME line wrap as valid |
| E12 | Input contains Unicode homoglyph or non-ASCII char | Reject |
| E13 | Input is 42 or 44 characters | Reject before decoding |
| E14 | Input is 43 chars but does not decode to 32 bytes | Reject |
| E15 | Last character alters nonzero pad bits, still decodes to same raw bytes in permissive decoder | **Reject** because re-encode does not match |
| E16 | Call encode on 16- or 64-byte array | Reject per V1 tag-size policy |

### 12.2. Golden vectors, tampering, and JCA

| Test | Input / operation | Expected |
| --- | --- | --- |
| C01 | Exact canonical bytes in section 5.2 | **265 UTF-8 bytes** |
| C02 | Body fixture `{"paymentId":"p-101","amount":250000}` | SHA-256 equals `a52d7498...7ad34e8` |
| C03 | HMAC key bytes `00..1f` and input fixture | Raw tag hex equals `63aa6a1d...c0e4ba98` |
| C04 | Base64url of golden raw tag | `Y6pqHZsh0UoOMihJ8cwy-DAGlJzFv2NU8K0AkcDkupg` |
| C05 | Decode golden tag | Raw bytes match expected 32 bytes |
| C06 | Mutate one byte of signed method/path/query, keep signature | Verify fails |
| C07 | Mutate signed `Content-Type`, `X-Client-Id`, or `X-Key-Id` | Reject policy/credential or HMAC fails |
| C08 | Mutate one byte of body, keep signature | Body digest/HMAC differs |
| C09 | Different secret with same canonical bytes | Verify fails |
| C10 | Invalid Base64url with working HMAC implementation | Authentication fails, no principal granted |
| C11 | Provider does not support `HmacSHA256` | Fail-closed, no fallback |
| C12 | Valid HMAC but missing key ID or key ID does not belong to client | Reject authn |
| C13 | Duplicate signature header sent twice | Reject before picking a single value |

### 12.3. Gateway/proxy, replay, and authorization

| Test | Scenario | Expected |
| --- | --- | --- |
| I01 | HTTP/1.1 `X-Signature` name casing changed | Still finds the field; **value casing unchanged** |
| I02 | HTTP/2 sends lowercase header name | Signature value preserved |
| I03 | Gateway injects `+`, `/`, or `=` as standard Base64 | Strict validator rejects |
| I04 | Proxy merges two `X-Signature` headers | Reject duplicates at ingress |
| I05 | Query parser turns `+` into space if standard Base64 used | Test proves Base64url avoids this bug |
| I06 | Proxy percent-encodes/decodes signature | Must match contract or reject, no multi-format guessing |
| I07 | Gateway rewrites path/query/body after verify | Block meaningful mutations or pass trusted representation |
| I08 | Caller self-sets `X-Verified-Client: admin` | Do not grant admin principal |
| I09 | Signed timestamp expired even though tag is valid | Reject freshness |
| I10 | Exact request replayed within window | HMAC valid but nonce rejected |
| I11 | Two replicas claim same nonce simultaneously | At most one claim succeeds |
| I12 | Nonce store loses connection | Sensitive endpoint fails closed |
| I13 | Key is `REVOKED` even though tag matches old secret | Reject across all verifiers |
| I14 | Key rotation creates new key ID with same HmacSHA256 | Tag format **remains 43 chars**, key-state checked |
| I15 | Valid HMAC but principal lacks payment permission | Authentication passes, authorization rejects `403` |
| I16 | Backend has access path bypassing gateway | Test detects/closes authentication boundary bypass |
| I17 | Access log contains full secret or signature | Test/redaction policy catches leakage |
| I18 | Too many invalid signatures from one client/IP | Rate limit and metrics trigger; no key leakage |

### 12.4. Valuable property-based tests to add

- For any **32-byte** array, `decodeCanonicalTag(encodeTag(bytes))` must return the exact same bytes.
- For any input accepted by `decodeCanonicalTag`, `encodeTag(decoded)` must **match the input exactly**.
- For any input of length other than 43 or containing characters outside the alphabet, the validator must reject without executing business logic.
- For any canonical request differing from the fixture in one signed byte, the old golden signature must fail **barring an astronomically negligible cryptographic collision**. Do not write an assertion claiming mutating any input byte mathematically guarantees a distinct raw tag in all cases.
- For any header ordering considered equivalent by contract, canonical bytes and signature must be identical; for any signed change, the old signature must be rejected.
- For any signed timestamp/nonce modified without re-signing, the old HMAC must fail verification; for a valid tag with a repeated nonce, the replay layer must reject it.

## 13. Practical scenarios and resolutions

### Scenario A — Java client mistakenly uses standard Base64

Client computes HMAC-SHA256 correctly but uses `Base64.getEncoder()`; the header contains `+` and `=`. Server uses `Base64.getUrlDecoder()` and reports an invalid signature.

**Analysis:** The raw signature bytes may be completely right; **the encoding violates the contract**. Fix the client to `Base64.getUrlEncoder().withoutPadding()`, keeping the HMAC secret and canonical bytes unchanged. Do not relax the server to "try both encodings" until one matches.

### Scenario B — Decode succeeds, but representation is noncanonical

A 43-character signature uses the Base64url alphabet and the decoder returns exact 32 bytes. However, the last character was altered in its unused bits, so re-encoding does not reproduce the original string.

**Analysis:** **Reject.** Permissive decoders can map multiple character strings to the same tag; V1's strict wire contract requires **re-encode equality**. In the golden vector, changing the trailing `g` to `h` tests this rejection; if the decoder rejects immediately during parsing, that is also a safe outcome.

### Scenario C — Well-formed signature fails HMAC verification through gateway

Client sends a valid 43-character Base64url signature; backend decodes 32 bytes, but the tag differs from its own calculation. The gateway rewrote `/public/v1/payments` to `/v1/payments` before the backend built the canonical request.

**Analysis:** This is a **canonicalization boundary mismatch**, not a Base64url bug. Verification must run over the agreed method/path/query/headers/body—typically at ingress before rewriting, or by passing a trusted representation. Do not fix it by decoding/re-encoding the signature.

### Scenario D — Valid HMAC and valid Base64url, still rejected

Client uses the right secret and signs a request with an old timestamp and an already-used nonce. Server verifies the tag accurately but returns 401.

**Analysis:** Correct policy enforcement. Base64url is format, HMAC is byte authentication, and **timestamp and nonce** ensure freshness. You must generate a new timestamp/nonce and **re-sign the entire canonical request**, not reuse the old tag.

### Scenario E — Does key rotation change the signature character count?

A team rotates the HMAC-SHA256 secret and key ID; someone proposes switching from 43 to 64 characters because the new key is longer.

**Analysis:** Incorrect. Base64url length depends on the **output tag byte count**, not key length. Full HMAC-SHA256 tag remains 32 bytes → 43 unpadded characters. Format and policy only need adjustment if switching cryptographic primitives or using a truncated tag under another protocol version.

### Scenario F — Verifier trusts a decoded signature as sufficient authentication

Server receives a 43-character `X-Signature`, decodes 32 bytes, and attaches `VerifiedPrincipal(merchant-42)` without recomputing HMAC.

**Analysis:** This is an **authentication bypass**. Anyone can generate 32 random bytes and Base64url-encode them. The server may only issue a principal after **looking up a trusted credential, recomputing HMAC over the canonical request, comparing raw bytes**, and validating freshness and key state.

### Scenario G — Valid HMAC but over-privileged action

Client `merchant-42` has a valid secret and signs a payment operation for account `merchant-73`. Base64url/HMAC and timestamp/nonce are all valid.

**Analysis:** Authentication succeeds, yet **authorization must still verify permissions on the account and transaction**. Never accept solely because the client signed an account ID, and never treat Base64url characters or a client ID header as proof of authorization.

## 14. Production Base64url implementation checklist

- [ ] Contract clearly defines **RFC 4648 Base64url alphabet**, padding policy, and raw tag byte length; never mix standard Base64 with Base64url.
- [ ] For full-tag HMAC-SHA256: require **32 raw bytes**, **43 unpadded Base64url characters**.
- [ ] Validate alphabet, length, decode, raw tag length, and **canonical re-encoding**; reject aliases and malformed input.
- [ ] Compute HMAC **over canonical request bytes**, and Base64url-encode only the **output tag**.
- [ ] Compare raw HMAC bytes using an appropriate comparison method; never replace cryptographic verification with `encodedString.equals`.
- [ ] Only one signature header allowed; detect duplicates before proxies/frameworks merge them, and reject CR/LF, extra SP/HTAB, or MIME line wrapping outside contract.
- [ ] Maintain **independent golden test vectors** for exact canonical bytes, raw hex tag, and Base64url, not just sign/verify round-trips within one implementation.
- [ ] Normalize method, URI/query, selected headers, and body digest consistently under **one contract version** across client/gateway/backend.
- [ ] Exclude `X-Signature` from signed data; if using signed URLs, define explicit rules excluding the signature parameter from the canonical query.
- [ ] Look up shared secrets by client ID + key ID in a trusted credential store, checking algorithm, environment, rotation, and revocation; never log secrets.
- [ ] Sign timestamps/nonces; claim nonces atomically with an appropriate TTL only after valid HMAC; fail-closed when unable to verify safely.
- [ ] Pass the verified principal across an authenticated internal boundary; never trust client-supplied identity headers.
- [ ] Enforce separate authorization per principal, action, and resource; business idempotency is not replaced by encoding or HMAC.
- [ ] Test HTTP/1.1–HTTP/2/3, proxies/gateways, duplicate signatures, strict formats, key rotation, replay races, and infrastructure failures.
- [ ] Never treat Base64url as secret encryption, and never put signatures/secrets in URLs or unrestricted logs; use TLS and telemetry protection policies.

**Conclusion:** In HMAC request authentication, **Base64url is the step that transports a raw MAC tag as ASCII text**, not a cryptographic primitive. A correct system must **sign the exact canonical request bytes, compute HMAC-SHA256 to 32 bytes, encode into 43 unpadded Base64url characters**, and on the receiving side verify the **exact representation and compare raw tag bytes** against its own computation. Only when combined with timestamps/nonces, key rotation, gateway trust boundaries, and independent authorization does the signature help protect actual request execution.
