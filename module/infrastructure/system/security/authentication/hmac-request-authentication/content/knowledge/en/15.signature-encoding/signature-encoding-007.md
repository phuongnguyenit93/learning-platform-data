# Binary to text: encoding HMAC signatures into strings for HTTP transport

## Learning objectives

In the **Signature encoding** chapter, the **Binary to text** topic covers the step of **representing binary signature bytes as a character string** for transmission in an HTTP header, JSON, or a protocol requiring text data. With HMAC-SHA256, `Mac.doFinal()` returns **32 bytes**. Hex, Base64, or Base64URL strings are simply **representations** of those 32 bytes; they are **not** different signing algorithms.

This lesson belongs to module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`, aiming to design HTTP request authentication with HMAC and a **shared secret**, protecting a canonical request containing method, URI, headers, or body per signing contract, then verifying signatures, preventing replay via timestamps/nonces, managing key rotation, testing proxies/gateways, and separating **authentication** from **authorization**.

After this lesson, you can:

- Distinguish **raw HMAC bytes**, Base64/hex strings, canonical request UTF-8 bytes, stored encoded secret keys, and SHA-256 body digests.
- Compute the exact length of an HMAC-SHA256 signature in hex, standard Base64, and unpadded Base64URL.
- Use Java 17 `Base64`, `HexFormat`, `Mac`, `SecretKeySpec`, and `MessageDigest.isEqual` to encode, decode, and compare signatures.
- Design a **single, exact** signature format over HTTP; validate syntax, length, canonical encoding, duplicate headers, and malformed inputs.
- Explain why `+`, `/`, `=`, percent-encoding, and charset conversions can break signatures across client, proxy/gateway, or backend.
- Integrate the binary-to-text step into HMAC request verification **with timestamps/nonces, key registry, rotation, and authorization**.

## 1. Which step of HMAC is binary to text?

HMAC is a **byte-level** operation, not a Unicode string producer:

```text
canonicalText = 11 fields joined per signing contract
canonicalBytes = UTF8(canonicalText)

rawMacBytes = HMAC-SHA256(sharedSecretBytes, canonicalBytes)
             # 32 binary bytes, not necessarily valid UTF-8

signatureText = Base64URL_NoPadding(rawMacBytes)
              # 43 ASCII characters per example contract
```

The client places `signatureText` in the `X-Signature` header. The server reads the header, validates format, **decodes** back to the 32-byte MAC, and compares it with the 32-byte MAC independently computed using the secret in the registry.

```mermaid
flowchart LR
    A["Canonical request UTF-8 bytes"] --> C["HMAC-SHA256 with shared secret"]
    B["Secret bytes"] --> C
    C --> D["32-byte MAC"]
    D --> E["Base64URL encode"]
    E --> F["X-Signature: 43 ASCII characters"]
    F --> G["Strict decode"]
    G --> H["Received 32-byte MAC"]
    H --> I["Compare with server-computed MAC"]
```

**Important:** The data sent over the wire in this example is the **signature string**, while the security comparison runs on **MAC bytes**. If you call `new String(rawMacBytes, UTF_8)` and send the header, MAC bytes invalid under UTF-8 can be replaced or altered, leaving the signature no longer an exact representation of the MAC.

### 1.1. Three kinds of bytes easily confused

| Byte type | Created from | Role |
| --- | --- | --- |
| `canonicalBytes` | UTF-8 of method/URI/headers/body hash/timestamp/nonce | **Message** signed by HMAC. |
| `sharedSecretBytes` | System-provisioned raw secret, possibly **decoded from Base64** when loading config | **Key** of HMAC, never sent in the request. |
| `macBytes` | `Mac.doFinal(canonicalBytes)` | **Binary signature** encoded for transport. |

In contracts with a body:

```text
bodyHashBytes = SHA-256(exactHttpBodyBytes)  # unkeyed, 32 bytes
bodyHashText = Base64URL_NoPadding(bodyHashBytes)

canonicalBytes = UTF8(join(LF, ... bodyHashText, ...))
macBytes = HMAC-SHA256(sharedSecretBytes, canonicalBytes)
signatureText = Base64URL_NoPadding(macBytes)
```

Even though `bodyHashBytes` and `macBytes` are both 32 bytes for SHA-256/HMAC-SHA256, their **purposes differ**. Body hash is an unkeyed value; HMAC is a keyed MAC using a shared secret. Encoding them as Base64URL **does not turn** a body hash into proof of authentication.

### 1.2. Encoding differs from encryption and signing

- **Encoding (representation):** Base64, Base64URL, hex represent bytes as characters; **not confidential**, decodable without a key.
- **Hashing:** SHA-256 reduces input to a fixed-length digest; **unkeyed**.
- **Message authentication:** HMAC-SHA256 uses a **secret** to verify integrity and that the signer holds the key (assuming the key remains secret).
- **Encryption:** protects content confidentiality via a separate mechanism, never implied by Base64.
- **Authorization:** decides which APIs/resources/tenants an authenticated client may act upon; a valid HMAC signature does not replace this step.

Never refer to a Base64 string as "security encryption." Anyone receiving `X-Signature` can decode the raw MAC bytes, yet **cannot deduce the underlying secret** when using HMAC with a strong secret under standard cryptographic assumptions.

## 2. How do hex, Base64, and Base64URL differ?

For **HMAC-SHA256**, the MAC length is always **256 bits = 32 bytes** regardless of whether the secret key is 32 or 64 bytes. Common textual forms:

| Format | Characters used | Length for 32 bytes | Key points |
| --- | --- | --- | --- |
| **Lowercase hex** | `0-9`, `a-f` | **64 chars** | Easy to read in debug/test vectors; 2 chars represent 1 byte. |
| Uppercase hex | `0-9`, `A-F` | **64 chars** | Same bytes as lowercase hex, yet **different string**; contract must pick one. |
| **Padded standard Base64** | `A-Z a-z 0-9 + / =` | **44 chars**, ends with `=` | `+`/`/` can cause trouble in URLs/queries or through middleware. |
| Padded Base64URL | `A-Z a-z 0-9 - _ =` | **44 chars**, ends with `=` | URL-safe alphabet, yet includes `=` padding. |
| **Unpadded Base64URL** | `A-Z a-z 0-9 - _` | **43 chars** | Illustrative choice in this lesson, convenient in HTTP headers. |

The padded Base64 length formula is `4 × ceil(n / 3)` characters for `n` bytes. With `n = 32`, the result is `44`; dropping the single `=` padding character in unpadded Base64URL leaves `43`.

**Never deduce that "an HMAC-SHA256 MAC is 43 bytes long."** The MAC remains **32 binary bytes**; 43 is only the character count of its unpadded Base64URL representation. Similarly, 64-character hex is **64 ASCII bytes when sent over HTTP**, not a 64-byte MAC.

### 2.1. The Base64URL alphabet

Base64URL per RFC 4648 replaces two characters compared to standard Base64:

```text
Standard Base64:  + /
Base64URL:        - _
```

Corresponding alphabet positions carry the **same 6 data bits**. `=` is padding (if used), not a MAC byte. When client and server have agreed on unpadded Base64URL, there is **no need** to convert `-` back to `+` before passing to `Base64.getUrlDecoder()`.

### 2.2. Hex and Base64 represent the same MAC

```java
import java.util.Base64;
import java.util.HexFormat;

byte[] macBytes = /* 32 bytes from Mac.doFinal(...) */;
String hex = HexFormat.of().formatHex(macBytes);
String base64 = Base64.getEncoder().encodeToString(macBytes);
String base64Url = Base64.getUrlEncoder()
        .withoutPadding().encodeToString(macBytes);
```

Three completely different strings all **decode to the same 32 bytes**. Switching the format from hex to Base64URL **does not change the HMAC algorithm**; it is a **representation contract change** that breaks compatibility if the server still expects hex.

### 2.3. Which format should you choose?

For a self-designed HMAC API, **unpadded Base64URL** is a practical choice to avoid issues with `+`, `/`, and `=` across HTTP layers. However:

- There is no universal requirement that **all** HMAC requests use Base64URL. For example, a service may publish **lowercase hex**; when integrating, you must follow **that service's contract**.
- If choosing Base64URL, state explicitly **whether padding is allowed**, along with alphabet validation, length, canonical form, and version.
- If the format changes, publish compatible test vectors/SDKs—never guess format from length or try multiple decoders via uncontrolled fallback.

## 3. An explicit signature transport format

This lesson's illustrative API publishes:

```http
X-Signature: <43-character-base64url-no-padding>
X-Content-SHA256: <43-character-base64url-no-padding>
X-Client-Id: report-worker-prod
X-Key-Id: key-2026-11
X-Timestamp: <unix-epoch-seconds>
X-Nonce: <22-character-base64url-no-padding>
```

**Distinguish three encoded values:**

| Field | Byte source | Byte count | Text form in contract |
| --- | --- | --- | --- |
| `X-Signature` | HMAC-SHA256 of canonical request | **32** | Unpadded Base64URL, **43 characters**. |
| `X-Content-SHA256` | SHA-256 of exact HTTP body | **32** | Unpadded Base64URL, **43 characters**. |
| `X-Nonce` | Random nonce from CSPRNG | **16** | Unpadded Base64URL, **22 characters**. |

**Sharing Base64URL does not mean sharing the same role.** The server verifies `X-Signature` using the key and MAC, verifies the body hash by re-hashing the payload, and uses a nonce store to block already-processed requests.

### 3.1. Rules for `X-Signature`

This example accepts **a single header value** matching the exact form:

```text
^[A-Za-z0-9_-]{43}$
```

At verification:

1. HTTP parser verifies the header appears as **one instance**, not merged/duplicated/conflicting, with no CR/LF or control characters.
2. Read the exact **ASCII value** per protocol. Do not arbitrarily `trim()` unless specified by contract; e.g., HTTP parsers may strip *optional whitespace (OWS)* at both ends per HTTP field rules, yet whitespace **inside** the string is strictly forbidden.
3. Validate the `[A-Za-z0-9_-]` alphabet and **length 43** before decoding.
4. Call `Base64.getUrlDecoder().decode(...)`, requiring **exact 32 bytes**.
5. **Re-encode** using unpadded Base64URL and require the result to **match the received header exactly**. This rejects noncanonical representations.
6. Independently compute expected MAC using the secret from the registry and the canonical request **rebuilt from the actually received HTTP request**.
7. Compare **`byte[]`** via `MessageDigest.isEqual(expected, received)`. Only once all other HMAC/freshness checks pass is the client considered authenticated.

Why is the re-encode step needed? Base64 represents 32 bytes in 43 characters, where some bits of the final character are **pad bits** per RFC 4648 and must be 0 in canonical form. Some decoders accept variants with nonzero pad bits that still decode to the same bytes. **Decode then re-encode** enforces the single canonical text form under the contract, preventing equivalent text variants from causing mismatches in caches, logging, or multi-layer signing.

### 3.2. Do not compare MAC strings as text

Common mistake:

```java
String expected = encodeMac(computeMac(secret, request));
return expected.equals(receivedSignature); // Not the preferred MAC comparison approach.
```

Beyond length/format concerns, `String.equals` is not designed as a MAC byte comparison with appropriate timing characteristics. Instead:

```java
byte[] expectedMac = computeMac(secret, canonicalBytes);
byte[] receivedMac = strictDecodeSignature(receivedSignature);
return MessageDigest.isEqual(expectedMac, receivedMac);
```

Verifying **canonical input**, normalizing format, and comparing MACs are **three distinct steps**. Never pass the Base64 string back into `Mac.doFinal(...)`; doing so computes a MAC over the **signature**, not over the canonical request.

## 4. How does binary-to-text fit inside the canonical request?

The example contract uses **HMAC-SHA256** and an **11-line** canonical request. There is no universal canonical request standard across all HMAC APIs; this is a concrete design for learning.

Illustrative request:

```http
POST /v1/reports?tenant=merchant-42 HTTP/1.1
Host: reports.example.test
Content-Type: application/octet-stream
X-Client-Id: report-worker-prod
X-Key-Id: key-2026-11
X-Timestamp: 1795800000
X-Nonce: BVLOV3evw9S3Zewpz5JgYQ
X-Content-SHA256: <body-digest-base64url>
X-Signature: <hmac-base64url>

<exact binary body bytes>
```

Values inside `<...>` are placeholders. Fixed timestamps are illustrative only; real requests must use the current timestamp and a fresh nonce.

Exact canonical request:

```text
HMAC-SHA256
signature-text-v1
reports-api-prod
report-worker-prod
key-2026-11
POST
/v1/reports?tenant=merchant-42
application/octet-stream
<body-digest-base64url>
1795800000
BVLOV3evw9S3Zewpz5JgYQ
```

Contract rules:

- Line 1 algorithm is `HMAC-SHA256` (in Java `Mac.getInstance("HmacSHA256")`).
- Line 2 is `signature-text-v1`, pinning canonicalization rules and signature representation.
- Line 3 audience `reports-api-prod` is configured by the API/server and matched against the credential, never taken from an arbitrary client header.
- Lines 4–5 are client ID and key ID, signed; the server looks up the secret by `(clientId, keyId)`.
- Line 6 exact method `POST`, line 7 exact raw request-target `/v1/reports?tenant={id}`, with `id` matching `[A-Za-z0-9_-]{1,64}`.
- Line 8 exact `Content-Type` `application/octet-stream`; the example contract accepts only absent or `identity` `Content-Encoding`.
- Line 9 **Base64URL(SHA-256(exact body bytes))**, 43 characters, not the binary body converted to text.
- Line 10 epoch-seconds timestamp; line 11 16-byte Base64URL nonce.
- Text lines contain no CR/LF; joined by **LF (`\n`)** in UTF-8, **no trailing LF**.
- `X-Signature` **is omitted from the canonical input**, because it is the HMAC result over those fields.

Final formula:

```text
bodyHashText = Base64URL_NoPadding(SHA256(bodyBytes))
canonicalText = join(LF, 11 signed fields)
canonicalBytes = UTF8(canonicalText)

signatureBytes = HMAC_SHA256(secretBytes, canonicalBytes)
X-Signature = Base64URL_NoPadding(signatureBytes)
```

If the actual body is a Base64 string embedded in JSON, hash the **exact transmitted JSON bytes**—never decode inner JSON fields and hash them separately unless the API contract explicitly requires that.

### 4.1. Raw path/query and proxies

The server must construct the canonical string from the **actual received method, raw target, Content-Type, body bytes, and metadata** at the defined boundary. If a gateway rewrites `/public/v1/reports` to `/v1/reports` or reorders query parameters, canonical bytes diverge even while the signature remains valid Base64URL. **Valid format does not prove a valid signature.**

Conversely, even if a gateway preserves the raw target, converting `X-Signature` from unpadded Base64URL to padded Base64 causes the request **to violate the contract**. Do not automatically mutate headers to "make verification pass"; align the SDK, proxy, and verifier instead.

## 5. Java 17: signing, encoding, strict decoding, and verifying signatures

The program below can be saved as `SignatureEncodingDemo.java` and executed with **JDK 17+**. The example uses a binary body array, a secret randomly generated with `SecureRandom`, and a canonical request matching the `signature-text-v1` contract.

It clearly illustrates:

- `MessageDigest.getInstance("SHA-256")` used for the **body hash**.
- `Mac.getInstance("HmacSHA256")` and `SecretKeySpec` generating the **32-byte raw MAC**.
- `Base64.getUrlEncoder().withoutPadding()` converting the raw MAC into **43 ASCII characters**.
- `Base64.getUrlDecoder()` parsing the signature string, then **checking canonical form** before comparing bytes.
- `HexFormat` and standard Base64 used solely to demonstrate **alternate representations**; they are **rejected by this verifier** as `X-Signature` under the contract.

### 5.1. Complete program

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Objects;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SignatureEncodingDemo {
    private static final String AUDIENCE = "reports-api-prod";
    private static final String CONTRACT = "signature-text-v1";
    private static final String MAC_ALGORITHM = "HmacSHA256";

    private static final Base64.Encoder B64_URL =
            Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder B64_URL_DECODER =
            Base64.getUrlDecoder();

    private static final Pattern TARGET = Pattern.compile(
            "/v1/reports\\?tenant=[A-Za-z0-9_-]{1,64}");
    private static final Pattern ID =
            Pattern.compile("[A-Za-z0-9_-]{1,64}");
    private static final Pattern TIMESTAMP =
            Pattern.compile("[1-9][0-9]{0,18}");
    private static final Pattern NONCE =
            Pattern.compile("[A-Za-z0-9_-]{22}");
    private static final Pattern SIGNATURE_TEXT =
            Pattern.compile("[A-Za-z0-9_-]{43}");

    private SignatureEncodingDemo() {}

    record RequestData(
            String method, String rawTarget, String contentType,
            byte[] body, String clientId, String keyId,
            String timestamp, String nonce) {
        RequestData {
            body = Objects.requireNonNull(body, "body").clone();
        }

        @Override public byte[] body() {
            return body.clone();
        }
    }

    record SignedHeaders(String bodyHash, String signature) {}

    private static boolean validId(String value) {
        return value != null && ID.matcher(value).matches();
    }

    private static byte[] strictDecodeBase64Url(
            String encoded, int byteLength, int textLength) {
        if (encoded == null || encoded.length() != textLength ||
                !encoded.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException("Invalid Base64URL characters");
        }

        byte[] decoded = B64_URL_DECODER.decode(encoded);
        if (decoded.length != byteLength ||
                !B64_URL.encodeToString(decoded).equals(encoded)) {
            throw new IllegalArgumentException("Non-canonical Base64URL");
        }
        return decoded;
    }

    private static void validateRequest(RequestData r) {
        if (!"POST".equals(r.method())
                || !"application/octet-stream".equals(r.contentType())) {
            throw new IllegalArgumentException("Invalid method/content type");
        }
        if (r.rawTarget() == null
                || !TARGET.matcher(r.rawTarget()).matches()) {
            throw new IllegalArgumentException("Invalid raw target");
        }
        if (!validId(r.clientId()) || !validId(r.keyId())) {
            throw new IllegalArgumentException("Invalid client/key identifier");
        }
        if (r.body().length > 1024 * 1024) {
            throw new IllegalArgumentException("Body too large for demo");
        }
        if (r.timestamp() == null ||
                !TIMESTAMP.matcher(r.timestamp()).matches()) {
            throw new IllegalArgumentException("Invalid timestamp format");
        }
        strictDecodeBase64Url(r.nonce(), 16, 22);
    }

    private static String computeBodyHash(byte[] body)
            throws GeneralSecurityException {
        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(body);
        return B64_URL.encodeToString(digest);
    }

    private static String canonical(RequestData r, String bodyHash) {
        validateRequest(r);
        if (bodyHash == null ||
                bodyHash.length() != 43 ||
                !bodyHash.matches("[A-Za-z0-9_-]{43}")) {
            throw new IllegalArgumentException("Invalid body digest format");
        }

        return String.join("\n",
                "HMAC-SHA256", CONTRACT, AUDIENCE,
                r.clientId(), r.keyId(), r.method(), r.rawTarget(),
                r.contentType(), bodyHash, r.timestamp(), r.nonce());
        // 11 UTF-8 lines, LF, no trailing LF.
    }

    private static byte[] computeHmac(byte[] rawSecret,
                                      String canonicalText)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance(MAC_ALGORITHM);
        mac.init(new SecretKeySpec(rawSecret, MAC_ALGORITHM));
        return mac.doFinal(canonicalText.getBytes(StandardCharsets.UTF_8));
    }

    static SignedHeaders sign(RequestData r, byte[] rawSecret)
            throws GeneralSecurityException {
        String bodyHash = computeBodyHash(r.body());
        String canonicalText = canonical(r, bodyHash);
        byte[] macBytes = computeHmac(rawSecret, canonicalText);
        return new SignedHeaders(
                bodyHash, B64_URL.encodeToString(macBytes));
    }

    static boolean verify(RequestData received, SignedHeaders headers,
                          byte[] registeredSecret)
            throws GeneralSecurityException {
        if (headers == null || headers.bodyHash() == null ||
                headers.signature() == null) {
            return false;
        }
        try {
            // Do not trust the body hash sent by the client:
            String actualBodyHash = computeBodyHash(received.body());
            if (!actualBodyHash.equals(headers.bodyHash())) {
                return false;
            }

            // 43 ASCII chars -> 32-byte MAC; reject padding/aliases.
            String value = headers.signature();
            if (!SIGNATURE_TEXT.matcher(value).matches()) {
                return false;
            }
            byte[] supplied = strictDecodeBase64Url(value, 32, 43);

            String canonicalText = canonical(received, actualBodyHash);
            byte[] expected = computeHmac(registeredSecret, canonicalText);
            return MessageDigest.isEqual(expected, supplied);
        } catch (IllegalArgumentException exception) {
            // Reject format/contract failures.
            return false;
        }
    }

    static RequestData withTarget(RequestData r, String newTarget) {
        return new RequestData(r.method(), newTarget, r.contentType(),
                r.body(), r.clientId(), r.keyId(), r.timestamp(), r.nonce());
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        SecureRandom random = new SecureRandom();

        byte[] secret = new byte[32];
        random.nextBytes(secret); // Used only to simulate both sides.
        byte[] nonceBytes = new byte[16];
        random.nextBytes(nonceBytes);

        byte[] body = {
                0x00, (byte) 0x80, (byte) 0xFF, 0x0D, 0x0A, 0x01
        };
        RequestData request = new RequestData(
                "POST", "/v1/reports?tenant=merchant-42",
                "application/octet-stream", body,
                "report-worker-prod", "key-2026-11",
                Long.toString(Instant.now().getEpochSecond()),
                B64_URL.encodeToString(nonceBytes));

        SignedHeaders headers = sign(request, secret);
        System.out.println("Raw MAC encoding chars: "
                + headers.signature().length());  // 43
        System.out.println("Valid Base64URL: "
                + verify(request, headers, secret)); // true

        byte[] macBytes = strictDecodeBase64Url(
                headers.signature(), 32, 43);
        String hex = HexFormat.of().formatHex(macBytes);
        String standardBase64 = Base64.getEncoder()
                .encodeToString(macBytes);
        System.out.println("Hex chars: " + hex.length()); // 64
        System.out.println("Base64 chars: "
                + standardBase64.length()); // 44

        SignedHeaders hexInstead = new SignedHeaders(
                headers.bodyHash(), hex);
        System.out.println("Hex accepted as Base64URL: "
                + verify(request, hexInstead, secret)); // false

        SignedHeaders paddedInstead = new SignedHeaders(
                headers.bodyHash(),
                Base64.getUrlEncoder().encodeToString(macBytes));
        System.out.println("Padded Base64URL accepted: "
                + verify(request, paddedInstead, secret)); // false

        RequestData changedTarget = withTarget(request,
                "/v1/reports?tenant=merchant-99");
        System.out.println("Changed tenant accepted: "
                + verify(changedTarget, headers, secret)); // false

        byte[] modifiedBody = request.body();
        modifiedBody[2] ^= 0x01;
        RequestData changedBody = new RequestData(
                request.method(), request.rawTarget(),
                request.contentType(), modifiedBody,
                request.clientId(), request.keyId(),
                request.timestamp(), request.nonce());
        System.out.println("Modified body accepted: "
                + verify(changedBody, headers, secret)); // false

        Arrays.fill(secret, (byte) 0);
        Arrays.fill(body, (byte) 0);
        Arrays.fill(modifiedBody, (byte) 0);
        Arrays.fill(macBytes, (byte) 0);
    }
}
```

Expected output:

```text
Raw MAC encoding chars: 43
Valid Base64URL: true
Hex chars: 64
Base64 chars: 44
Hex accepted as Base64URL: false
Padded Base64URL accepted: false
Changed tenant accepted: false
Modified body accepted: false
```

**Explanation:** `verify` does not just check whether the header looks like Base64URL; it **decodes exact 32 bytes**, re-encodes to check canonical form, and compares against the server-computed MAC. When changing the URI, body, or altering signature representation against the contract, the request is rejected. The `secret` key is held only in memory for the demo; in a real system, the server looks up the secret from a registry by `(clientId, keyId)` after validating permission to use the audience/contract.

**Intentional limitations:** This is not an HTTP server. It does not handle duplicate headers, `Content-Encoding` on the wire, whether the timestamp is within window, whether the nonce was already used, key status, or authorization. Calling `Arrays.fill` to zero arrays does not guarantee erasing every copy created by the JVM/provider. Never embed production secrets in source/test fixtures or logs.

### 5.2. Why must you decode before comparing?

This is the most important takeaway of Binary to text:

```text
Received header text: [A-Za-z0-9_-]{43}
       |
       v
Base64URL decode (strict, canonical)
       |
       v
Received MAC bytes (32)
       |
       v
MessageDigest.isEqual(expectedMacBytes, receivedMacBytes)
```

If you call `getBytes(StandardCharsets.UTF_8)` on the header string, you obtain **43 ASCII bytes of encoded text**, not the **32-byte MAC**. They cannot be compared directly with `Mac.doFinal()`.

Conversely, if you take a raw 32-byte MAC and call `new String(macBytes, UTF_8)`, you are attempting to interpret arbitrary data as text; it does not guarantee round-tripping and may contain characters unsuitable for HTTP headers.

### 5.3. Separating format validation from authentication decisions

A request with an exact 43-character `X-Signature` whose MAC is wrong is an **authentication failure**. A request with a malformed, padded, or noncanonical Base64URL signature is an **input contract error**. The system can classify causes in internal logs, while external responses should reveal minimal detail to avoid helping attackers probe secrets/credentials.

Never default to "if Base64URL decode fails, try hex, standard Base64, or strip strange characters." If multiple formats must be supported during a migration period, pin formats **by contract/credential version**, explicitly document acceptance and testing, and never decide by randomly trying decoders until the MAC matches.

## 6. Encoded secret bytes differ from encoded signatures

A system often stores secrets as Base64/hex in a **secret manager** or environment variables for storage convenience. This is **completely different** from sending a signature in a header.

For example, suppose a **random 32-byte** secret is provisioned in Base64URL:

```java
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

// Value below illustrates a provisioned config source, not a real key.
String configuredSecretBase64Url = obtainSecretFromProtectedConfiguration();
byte[] rawSecret = Base64.getUrlDecoder().decode(configuredSecretBase64Url);

Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(rawSecret, "HmacSHA256"));
byte[] macBytes = mac.doFinal(canonicalBytes);

String signature = Base64.getUrlEncoder()
        .withoutPadding().encodeToString(macBytes);
```

Points to remember:

1. `rawSecret` is the **key bytes**. The Base64URL string in the secret manager is merely its **storage form**.
2. **Never** use `configuredSecretBase64Url.getBytes(UTF_8)` as the HMAC key; that uses the character bytes of the Base64 string instead of the original secret.
3. Verify the configured key has sufficient size/entropy per policy; a long encoded secret string does not mean the raw secret is genuinely random.
4. New secrets in **key rotation** must be generated independently; changing `keyId` or re-encoding the old secret does not create a new key.
5. In the request, send only `clientId`/`keyId` so the server knows **which secret to select**; never send the secret, even in Base64.

### 6.1. Do not turn Base64URL into a key identifier

`keyId` is a registry-managed identifier, not a hash of the secret and not the secret's content. Some systems use structured IDs like `key-2026-11`; that is non-secret metadata. **Never put raw keys or Base64 keys into queries/headers** and call them key IDs.

## 7. Choosing the right place for signature text

### 7.1. In an HTTP header

For the illustrative contract, `X-Signature` is placed in a dedicated **header**:

```http
X-Signature: aValid43CharacterValueMustBeComputedBySigner
```

The string above is only an **illustrative placeholder**, not a verifiable value. In real traffic, encode the raw MAC per contract and supply it accurately.

Header advantages: no need to exclude a signature field from query canonicalization, clean separation between identity metadata and raw path/query, and lower risk of being recorded in URL access logs. Still, headers **can appear in logs/proxy telemetry** if the system logs all request headers; mask/minimize logging of authentication data.

Acceptance rules: a single header instance, no comma-joining two signatures, no internal whitespace, length limit, and no CR/LF injection. HTTP field names are generally case-insensitive, yet the **Base64URL value** is a case-sensitive string.

### 7.2. In a query string

Example:

```text
/v1/reports?tenant=merchant-42&sig=<signature>
```

Placing signatures in queries introduces extra issues:

- When canonicalizing the query, a rule is needed to remove the **exact `sig` parameter** from signed data, otherwise the signature would have to sign itself.
- Must handle **duplicate `sig`**, parameter ordering, empty values, percent-decoding, and `+` in standard Base64.
- Signatures in URLs can appear in logs, analytics, browser history, caches, or telemetry. Do not use this approach for sensitive APIs without strong justification and proper design.
- Queries are no place for **shared secrets**; signatures are not secrets, yet remain bearer artifacts replayable if nonce/timestamp controls are weak.

**Base64URL reduces reserved characters** when used in URLs, yet does not solve **signing exact raw queries** or anti-replay. This lesson's contract selects signatures in headers; if a real API differs, follow that API's specification.

### 7.3. In a JSON field

Some systems carry signatures inside a JSON envelope:

```json
{
  "algorithm": "HMAC-SHA256",
  "payloadBase64Url": "<encoded-raw-bytes>",
  "signatureBase64Url": "<encoded-mac>"
}
```

You must distinguish **which payload bytes are signed**: the raw bytes decoded from `payloadBase64Url`, or the serialized JSON bytes? If the client signs raw payload while the server signs serialized JSON, the signature fails. Never let JSON key ordering/whitespace/charset or signature encoding alter signed content outside the contract.

Specifically, if an HTTP request carries that JSON envelope, the **actually received HTTP body** is the JSON bytes, not the hidden inner payload; signing the decoded payload requires a separate contract. Do not confuse "binary-to-text of the signature" with "JSON body canonicalization."

## 8. Common signature encoding bugs across HTTP and proxies/gateways

In many incidents, HMAC is **algorithmically correct**, yet the signature text arriving at the server differs from what the client produced.

| Situation | Example | Consequence / mitigation |
| --- | --- | --- |
| Standard Base64 in URL | `+` is interpreted by form parser as space. | Avoid standard Base64 in queries unless properly encoded; lesson contract puts Base64URL in header. |
| Padding mismatch | Client uses `...=`, server requires unpadded. | Both strings represent the same MAC yet **one violates the contract**; reject and fix SDK. |
| Mixed alphabets | Client sends `+`/`/` in a string expecting Base64URL. | Reject because outside contract alphabet. |
| Hex upper/lowercase | `A1B2` and `a1b2` decode to the same bytes. | When using hex, pin uppercase/lowercase; this example **rejects hex**. |
| Spaces/newlines | Middleware line-wraps Base64, adds CR/LF or internal spaces. | Reject. Never silently strip internal whitespace. |
| Wrong charset | Calling `new String(macBytes, UTF_8)`. | Raw MAC is not text; encode Base64URL directly from bytes. |
| Comparing wrong bytes | Comparing `signature.getBytes(UTF_8)` with `Mac.doFinal()`. | 43 ASCII bytes differ from 32 MAC bytes; must decode. |
| Double encoding | Percent-encoding Base64URL twice. | Request text contains uncontracted `%`, or is decoded differently across layers. |
| JSON escaping | Serializing and parsing a field with different charsets/escapes. | Preserve ASCII string; use clear parser and schema. |
| Duplicate headers | Two `X-Signature` headers or comma-joined values. | Reject at edge; never pick first/last randomly. |
| Gateway rewrites URI | Signed `/public/reports`, backend sees `/internal/reports`. | Signature text may remain intact yet **expected MAC differs** as canonical request changed. |
| Gateway alters body | Compressing/decompressing or re-serializing JSON. | Body hash differs; do not patch by swapping decoders. |
| Case/Unicode folding on signature | Lowercasing/normalizing MAC string. | Base64URL is **case-sensitive** ASCII; never alter case. |
| Overly permissive regex | Allowing extra `=` or `-` outside contract positions. | Pin exact alphabet, byte length, and re-encode. |
| Multi-format decoder fallback | Trying Base64, hex, URL-decode until MAC matches. | Creates ambiguous surface and hampers debugging; pin format per credential/contract. |

### 8.1. Example of `+` turned into space

```text
Standard Base64 (hypothetical): A+B/C==
Form-decoded model:             A B/C==
Base64URL representation:       A-B_C
```

The strings above only illustrate **alphabet substitution and reserved character handling**, not full-length HMAC-SHA256 signatures. Base64URL **does not require percent-encoding** its alphabet characters when used as an ordinary query parameter value, yet signatures in queries still require handling parameter order, duplicate policies, excluding the signature from canonical input, and log-exposure risks.

### 8.2. HTTP headers can change without changing MAC bytes

A proxy may change the casing of a **header name**, e.g., `X-Signature` → `x-signature`, without altering the value. That normally causes no issue because HTTP field names are **case-insensitive**. However, if a proxy modifies the **signature value**, adds padding, normalizes casing, or coalesces headers, that is a format change that should be caught.

Do not confuse the two layers:

- **Header name:** matched by HTTP parsers per field-name rules.
- **Base64URL header value:** **case-sensitive** ASCII string that must match the published schema.

If a framework strips leading/trailing OWS from field values per HTTP semantics, document that as an intake step prior to Base64URL validation. Never use `String.trim()` to "fix" arbitrary inputs containing invalid control characters.

## 9. Verifying canonical encoding and test vectors

### 9.1. Using an HMAC test vector independent of HTTP

First, verify basic HMAC-SHA256 using **RFC 4231, test case 1**:

```text
Key:     20 bytes, each byte = 0x0b
Message: ASCII "Hi There"

Expected HMAC-SHA256 (lowercase hex):
b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7
```

Java 17:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

byte[] testKey = new byte[20];
Arrays.fill(testKey, (byte) 0x0b);

Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(testKey, "HmacSHA256"));
byte[] macBytes = mac.doFinal(
        "Hi There".getBytes(StandardCharsets.US_ASCII));

String actualHex = HexFormat.of().formatHex(macBytes);
String expectedHex =
        "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7";

System.out.println(actualHex.equals(expectedHex)); // true
String text = Base64.getUrlEncoder()
        .withoutPadding().encodeToString(macBytes);
byte[] recovered = Base64.getUrlDecoder().decode(text);
System.out.println(text.length()); // 43
System.out.println(MessageDigest.isEqual(macBytes, recovered)); // true
```

The test vector proves the HMAC algorithm and Base64URL round-trip work. **It does not test** HTTP canonical requests, query encoding, timestamps, nonces, key registries, or authorization.

When troubleshooting errors, check in order: **HMAC test vector** → raw secret bytes → canonical bytes → body hash → signature encoding/decoding → gateway transport → freshness/nonce → authorization.

### 9.2. Canonical form and pad bits

When encoding 32 bytes as Base64URL:

- The first 30 bytes form complete 3-byte groups.
- The last 2 bytes produce 3 Base64URL characters plus one `=` padding character if using a padded format.
- In the final (**43rd**) Base64URL character, the **lowest 2 bits are pad bits** and must be 0 in canonical representation.

Consequently, multiple trailing characters can exist that an overly permissive decoder still resolves to the exact same 32 bytes if it ignores invalid pad bits. **The contract requires a single string representation per MAC byte array.** `strictDecodeBase64Url` in the example checks this by decoding, re-encoding, and comparing **exact strings**.

This checks **canonical representation**, not a way to boost HMAC strength. Maintaining a single representation keeps caching, logging, signature transport, and validation layers consistent.

### 9.3. Do not automatically accept every Base64 variant

Java's decoding API offers multiple options:

```java
Base64.getDecoder();     // Standard Base64: + /
Base64.getUrlDecoder();  // Base64URL: - _
Base64.getMimeDecoder(); // MIME Base64, with different line-break/format rules
```

For an unpadded Base64URL `X-Signature` header, use the **URL decoder** with strict validation. `getMimeDecoder()` is unsuitable because the contract forbids line breaks or non-alphabet characters; a lenient parser can silently drop invalid data.

`Base64.getUrlDecoder()` may accept varying padding options per its API; **the API permitting decode does not mean your protocol permits all those representations**. The validator must enforce exact 43 characters without `=` and re-encode.

### 9.4. Do not infer format solely from length

HMAC-SHA256 hex is 64 characters long; unpadded Base64URL is 43. Length gives a preliminary check yet **does not guarantee a valid value**. A random 43-character string in the valid alphabet decodes to 32 bytes yet **is not a valid MAC**; only HMAC with the registered secret settles that.

Text strings of the right length can also contain invalid pad bits. Thus the standard pipeline is **schema → decode → canonical re-encode → compute MAC → constant-time byte comparison**, never "right length means accept."

## 10. Complete HTTP HMAC verification: encoding is only one step

An HMAC request authentication server must never accept a request solely because `X-Signature` is a valid Base64URL string.

```mermaid
flowchart TD
    A["HTTP request and X-Signature text"] --> B["Validate method/target/header/body size, reject duplicates"]
    B --> C["Lookup (clientId, keyId), verify key/audience/contract"]
    C --> D["Check timestamp within window"]
    D --> E["Independently compute body SHA-256, canonical request bytes"]
    E --> F["Strictly decode signature text into 32 MAC bytes"]
    F --> G["Compute expected HMAC and compare bytes"]
    G --> H{"Valid signature?"}
    H -- No --> X["Reject authentication"]
    H -- Yes --> I["Atomic nonce claim"]
    I --> J{"Fresh nonce?"}
    J -- No --> X
    J -- Yes --> K["Authenticated client principal from registry"]
    K --> L{"Authorized for action/tenant/resource?"}
    L -- No --> Y["403: authorization denied"]
    L -- Yes --> Z["Execute business logic"]
```

Key requirements to note:

1. **Credential:** client ID and key ID from the request are **self-asserted** before HMAC; the registry confirms the key belongs to the client, is unexpired, and matches audience/contract.
2. **Timestamp:** signed, checked e.g. within **±300 seconds** against a synchronized server clock. Checking early can reduce cost, yet the timestamp is untrusted until HMAC passes.
3. **Nonce:** signed with the canonical request, CSPRNG-generated at least 128 bits; after HMAC passes, claimed for `(audience, clientId, keyId, nonce)` via an **atomic** insert-if-absent in a shared store. With a ±300-second window, a nonce TTL of e.g. **610 seconds** from claim provides a safety margin.
4. **Fail closed:** when the nonce store is unavailable, the key is invalid, the algorithm is unsupported, or the signature decoder rejects, never fall through to skipping authentication. Externally return a generic authentication failure; record details in secure internal logs.
5. **Key rotation:** the client can switch to a new `keyId` and secret while preserving the Base64URL format; the server accepts old/new keys during a bounded overlap before revoking the old key. Revoked keys must be rejected even if the mathematical MAC matches.
6. **Authorization:** only after HMAC/replay succeed, verify scope, tenant, and the actual resource/action executed by the backend. A valid MAC does not mean the client may create reports for another tenant.

**Do not confuse encoding with anti-replay.** If an attacker resends the **exact signature header and entire request** within the time window, the Base64URL string remains valid and the raw MAC still matches. Signed timestamps and the atomic nonce store catch reused requests.

**Do not confuse replay with idempotency.** A legitimate client creating a second request with a fresh nonce and fresh signature but identical business payload passes replay checks. When an operation has non-repeatable side effects, add a **request-bound idempotency key** and appropriate result/transaction storage.

### 10.1. When to return 400, 401, or 403?

- **400 Bad Request** can fit header, body, or request-target syntax violating the API contract (per policy; not all servers must match identically).
- **401 Unauthorized** is widely used for unauthenticated requests, missing/invalid signatures, revoked credentials, or failed timestamps/nonces. Standard HTTP 401 ties to an authentication scheme challenge; when implementing custom HMAC, the API should publish appropriate error/challenge formats or follow its designed policy.
- **403 Forbidden** when the client is authenticated yet **lacks permission** for the action, tenant, or resource.

Never return detailed responses like "key ID exists but secret is wrong at byte N" or log secrets, full MACs, and sensitive payloads.

## 11. Binary-to-text signature test matrix

The test suite should verify **text form**, **decoded MAC bytes**, **request HMAC**, and the final **action**.

| Test case | Test input | Expected result under `signature-text-v1` |
| --- | --- | --- |
| Valid MAC | 32-byte MAC → unpadded Base64URL (43 chars) | Decodes to 32 bytes, re-encode matches, MAC matches. |
| Lowercase hex | 64 hex chars of the same MAC | Reject because header format is not hex. |
| Uppercase hex | 64 uppercase hex chars | Reject, no auto-guessing format. |
| Standard Base64 with `=` | 44 chars, padded | Reject because contract requires no padding. |
| Base64URL with `=` | 44 chars | Reject even if decode can yield the same MAC. |
| `+` or `/` present | Standard Base64 alphabet used | Reject; only `-` and `_` permitted. |
| Signature with internal space | Space/newline inserted inside string | Reject; never silently strip whitespace. |
| 43 chars with wrong pad bits | Permissive implementation decodes to same bytes | Reject via canonical re-encode check. |
| Schema-valid 43 chars, wrong MAC | Flip one data-carrying character | Reject via byte HMAC comparison. |
| Duplicate header | Two `X-Signature` headers | Reject before selecting/comparing a single value. |
| Wrong `Content-SHA256` | Body hash header differs from received body | Reject; must recompute body hash. |
| Converting body bytes to text | UTF-8 decode/re-encode binary bytes | Old HMAC invalid if bytes changed. |
| Change method/URI after signing | `POST` → `PUT` or different tenant | Expected HMAC changes; old signature rejected. |
| Gateway rewrite | Raw URI/body altered before verification | Reject/mismatch or verify at the properly chosen trust boundary. |
| Nonce replay | Replay identical signed request | Byte MAC may match, yet nonce store rejects. |
| Revoked key | MAC matches old revoked secret | Reject before issuing principal. |
| Valid MAC, out-of-scope tenant | Client signs request for another tenant | Authentication may pass; authorization returns 403. |
| `X-Signature` value lowercased | Uppercase letters in **value** converted to lowercase | MAC/string changes; never treat as equivalent. |
| Header name lowercased | `X-Signature` → `x-signature`, value intact | HTTP parser still matches the same field per header-name rules. |
| Multiple SDKs | Java/Go/Node with same test secret + canonical bytes | Raw MAC bytes and Base64URL text must match identically. |

### 11.1. Test vectors to publish for client SDKs

A solid cross-language vector set should include:

- **Dummy test-only** secret in hex or Base64URL **and raw byte length**; client ID, key ID, audience, and contract.
- Method, raw path/query, `Content-Type`, **exact body bytes**, and body SHA-256 (raw hex + Base64URL).
- Timestamp and nonce with source bytes + Base64URL text of the nonce.
- **Canonical request bytes** (UTF-8, LF without trailing LF), raw HMAC-SHA256 bytes/hex, and unpadded Base64URL signature.
- Negative vectors: hex/padded/noncanonical signature, tampered signature, different body, different path, nonce replay, revoked key, unauthorized tenant.

Publishing only an example `X-Signature` without the raw canonical bytes makes cross-SDK debugging very difficult. A single HMAC input can diverge due to charset, LF delimiters, query order, proxy normalization, and body hash formatting.

## 12. Hands-on exercise

Build a Java client signer and a mock verifier for endpoint `POST /v1/reports?tenant={id}`:

1. **Generate key/nonce:** `SecureRandom` creates a 32-byte secret and 16-byte nonce; register client ID, key ID, and audience in a test registry. Never send the raw secret over HTTP.
2. **Define contract:** `signature-text-v1` with an 11-line UTF-8/LF canonical request, Base64URL SHA-256 body hash, and **unpadded Base64URL** HMAC-SHA256 signature in `X-Signature`.
3. **Build signer:** `Mac.getInstance("HmacSHA256")` + `SecretKeySpec`; take 32 bytes from `doFinal()`; also print hex and standard Base64 to observe differences while **sending only Base64URL**.
4. **Write strict decoder:** reject non-alphabet characters, strings with `=`, lengths other than 43, decoded length other than 32 bytes, and noncanonical pad bits. Compare bytes with `MessageDigest.isEqual`.
5. **Test invalid formats:** send hex, standard Base64, padded Base64URL, signatures with whitespace, and mutated 43-character strings. No fallback.
6. **Test valid format with wrong MAC:** alter raw URI, body, `Content-Type`, or client/key ID while keeping the signature. Prove valid schema does not equal valid MAC.
7. **Test key provisioning mistake:** load a Base64URL secret from config; compare outcomes when **properly decoding to bytes** vs. using UTF-8 bytes of the Base64 text as the key.
8. **Test gateway/proxy:** route requests through middleware that adds whitespace, normalizes header values, or rewrites path/body. Inspect signature values and canonical bytes at signer/verifier using test data.
9. **Add replay protection:** sign current timestamp and fresh nonce, enforce ±300 seconds; use a shared atomic nonce store and send two concurrent requests with the same nonce.
10. **Add rotation:** issue a new key ID and independent secret, allow bounded overlap, then revoke the old key. Signature format stays unchanged while algorithm/contract stays constant.
11. **Add authorization:** client is authorized only for `reports:create` on `merchant-42`; validly sign a request for an unauthorized tenant and verify authentication passes while authorization rejects.
12. **Run RFC 4231 test vector:** compare raw HMAC bytes before testing the encoder; then prove the encode/decode round-trip returns the exact same 32 bytes.

**Self-assessment questions:**

- Why does `Mac.doFinal()` return `byte[]` rather than a Base64 string?
- Why is HMAC-SHA256 32 bytes yet represented as 43 unpadded Base64URL characters or 64 hex characters?
- When `Base64.getUrlDecoder()` returns 32 bytes, can the server skip canonical format checks?
- Does `new String(macBytes, UTF_8)` followed by `getBytes(UTF_8)` guarantee the round-trip preserves the raw MAC?
- If a signature is in the query string, what issues do `+` and the `sig` parameter raise?
- Why are `X-Content-SHA256` and `X-Signature` both 43 characters long yet serve different purposes?
- Do key rotation and signature format migration necessarily occur at the same time?
- Why can a request with valid Base64URL and valid MAC still be rejected by the nonce store or authorization?

## 13. References

- **RFC 4648 — The Base16, Base32, and Base64 Data Encodings:** Base64/Base64URL alphabets, padding, and canonical pad bits.
- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication:** HMAC structure with a shared secret.
- **RFC 4231 — Identifiers and Test Vectors for HMAC-SHA Algorithms:** test vectors for HMAC-SHA256 and related HMAC algorithms.
- **RFC 9110 — HTTP Semantics:** HTTP field names/values, request content, methods, and HTTP semantics.
- **RFC 9421 — HTTP Message Signatures:** example of a **different standard specification** for signing HTTP messages; must not be automatically conflated with the custom `X-Signature` contract in this lesson.
- **Java SE API — `java.util.Base64`, `java.util.HexFormat`, `javax.crypto.Mac`, `javax.crypto.spec.SecretKeySpec`, `java.security.MessageDigest`:** encoding/decoding, computing HMAC, and comparing MACs.

**Conclusion:** *Binary to text* is the step of converting **raw MAC bytes** into a textual form transportable over HTTP, not a new signing step and not a substitute for cryptographic security. A robust HMAC request authentication system must publish **one deterministic signature format**, strictly decode it, compare MAC bytes against the actually received canonical request, and then verify timestamps/nonces, key status, and resource permissions. Only when all these layers align does a text-encoded signature constitute meaningful proof of authentication.
