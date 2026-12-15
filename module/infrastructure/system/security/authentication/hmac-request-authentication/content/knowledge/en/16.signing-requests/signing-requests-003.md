# Computing HMAC

**Computing HMAC** is the core step of **signing HTTP requests with a shared secret**: the client constructs a **canonical request** byte sequence according to a shared contract, uses the secret key and HMAC algorithm to produce a **message authentication code (MAC tag)**, and encodes the tag into a signature sent with the HTTP request. The server reconstructs the **same byte sequence**, retrieves the matching secret, and independently recomputes the HMAC to verify it.

If client and server disagree by even a single byte in the canonical request—a line ending, path, query escaping, header value, or JSON body—the two tags will differ even though both sides use `HmacSHA256` and the exact same secret. Therefore, HMAC computation must be considered **alongside** key selection, message canonicalization, and the request lifecycle.

This lesson belongs to the **Signing Requests** chapter in the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module focuses on designing HTTP request authentication with HMAC using a shared secret and a canonical request that can include method, URI, headers, or body per the signing contract; learners practice signature verification, replay protection with timestamps/nonces, key rotation management, proxy/gateway testing, and distinguishing authentication from authorization.

> **Principle:** HMAC takes **secret bytes** and **message bytes**, not abstract concepts like "a JSON object" or "the URL as seen by the user." Every step from HTTP request to canonical bytes must be defined and reproducibly tested.

## 1. Learning objectives

After this lesson, you will be able to:

1. Describe how HMAC differs from plain SHA-256, encryption, asymmetric digital signatures, and checksums.
2. Explain the HMAC formula, the role of the key, the underlying hash, and the tag length.
3. Design the pipeline **request → canonical bytes → HMAC bytes → encoded signature**.
4. Use Java 17 `Mac.getInstance("HmacSHA256")` and `SecretKeySpec` to compute a full tag.
5. Verify the HMAC primitive against RFC 4231 test vectors before integrating with HTTP.
6. Implement a client signer and server verifier following a fixed canonical request contract.
7. Pinpoint signature mismatches caused by path/query/header/body/encoding/proxy issues without confusing them with HMAC bugs.
8. Apply timestamp/nonce, key rotation, audience binding, and authorization after verification.

## 2. Four concepts that must stay separate

| Concept | Example | Role |
| --- | --- | --- |
| **Shared secret** | 32 bytes securely provisioned to client and verifier | Secret key known only to authorized parties |
| **Canonical request** | UTF-8 bytes of method, path, query, signed headers, body digest... | Specific data protected by HMAC |
| **HMAC tag** | 32-byte output of HMAC-SHA256 | Message authentication code under the shared key |
| **Signature encoding** | Base64URL or hex of tag bytes | Carries the tag inside a text HTTP header |

General overview:

~~~text
K_mac  : secret byte[]
M      : canonical request byte[]
T      : HMAC-SHA256(K_mac, M)              // 32 bytes
S      : Base64URL_NoPadding(T)             // 43 characters
Header : X-Signature: S
~~~

Corresponding verification path:

~~~text
keyId -> server-side key record -> K_mac
received request -> canonical request byte[] M'
expectedTag = HMAC-SHA256(K_mac, M')
suppliedTag = Base64URL_Decode(X-Signature)

validMac = constant-time comparison(expectedTag, suppliedTag)
~~~

**Key point:** The server **does not** decrypt the tag back into the request, nor does it use the tag to decrypt the payload. HMAC checks **integrity and origin authentication under a shared secret**, not encryption, and provides no payload confidentiality.

### 2.1. HMAC, hashes, encryption, and digital signatures

| Mechanism | Secret key? | Primary goal | Difference from HMAC request signing |
| --- | --- | --- | --- |
| SHA-256 | No | Digest to detect byte changes given a trusted reference | An attacker can compute a new hash for modified data |
| **HMAC-SHA256** | Shared secret | Message authentication and integrity | Both parties holding the secret can compute the tag |
| AES-GCM | Symmetric key | Confidentiality + authenticated encryption | Encrypts the payload; distinct from HMAC over a canonical HTTP request |
| RSA/ECDSA/EdDSA | Private/public key | Asymmetric digital signature | Verifier checks with a public key without holding the signing private key |
| CRC32 | No | Detects accidental transmission errors | Not secure against an active attacker altering data |

In API HMAC contexts, calling the tag a "signature" is common, yet cryptographically an HMAC tag **does not provide non-repudiation** in the way asymmetric signatures can: both client and server know the shared secret and can generate the tag.

## 3. How HMAC works cryptographically

HMAC is standardized in RFC 2104 and NIST FIPS 198-1. Given a hash function `H` with block size `B` and digest length `L`:

\[
\operatorname{HMAC}(K,m) =
H\big((K'\oplus opad)\,\|\,H((K'\oplus ipad)\,\|\,m)\big)
\]

Where:

- `K` is the shared secret.
- `m` is the **message byte sequence** to sign.
- `K'` is the key processed to exactly `B` bytes: keys longer than `B` are hashed first and then zero-padded; shorter keys are zero-padded.
- `ipad` is the byte `0x36` repeated to fill one block.
- `opad` is the byte `0x5c` repeated to fill one block.
- `⊕` is bitwise XOR; `||` is byte concatenation.
- The digest produced by the outer hash is the **full HMAC tag**.

You do not need to implement this formula yourself in application code. Java JCA provides `Mac` for HMAC. Knowing the formula explains why **HMAC is not simply `SHA256(key || message)`** and why changing canonical bytes alters the tag.

### 3.1. Block and tag sizes

| Algorithm | Java JCA name | Underlying hash block size | Full tag | Hex tag | Base64URL unpadded |
| --- | --- | --- | --- | --- | --- |
| HMAC-SHA256 | `HmacSHA256` | 64 bytes | 32 bytes | 64 chars | 43 chars |
| HMAC-SHA384 | `HmacSHA384` | 128 bytes | 48 bytes | 96 chars | 64 chars |
| HMAC-SHA512 | `HmacSHA512` | 128 bytes | 64 bytes | 128 chars | 86 chars |

HMAC tag size depends on the algorithm, **not on HTTP body size**. Both a 0-byte body request and a 5 MB body request produce a **32-byte tag** under full HMAC-SHA256.

**Never choose the algorithm from a client-declared tag length.** The server must determine the algorithm from the contract version and permitted key record, then validate that the tag matches the expected length and encoding.

### 3.2. HMAC tag size is not secret entropy

You cannot infer from a "32-byte output" that the secret holds 256 bits of entropy. A very weak secret like `password123` still produces a 32-byte HMAC-SHA256 tag, yet is vulnerable to brute-force or dictionary attacks if an attacker observes a message and tag.

Best practices:

- Generate secrets with a **CSPRNG**, e.g., 32 random bytes for HMAC-SHA256.
- Never derive secrets directly from user passwords, phone numbers, sequential UUIDs, or predictable strings.
- If deriving subkeys from a master key, use an appropriate KDF with explicit context; never improvise by string concatenation.
- Protect secrets in a secret manager with access controls, auditing, and a rotation/revocation plan.
- Transmit only the **key ID and tag**, never the secret itself, in HTTP requests.

## 4. The HMAC contract must be byte-exact

HMAC has no awareness of HTTP semantics. Both sides must publish a **signing contract** specifying precisely:

1. Which HMAC algorithm is used.
2. What encoding the secret uses when provisioned (`raw bytes`, hex, or Base64).
3. Which data enters the canonical request and in what order.
4. Whether path and query are encoded or canonicalized URI forms, and how duplicates/empties are handled.
5. Which headers must be signed; how names, values, whitespace, and repeated headers are handled.
6. Which bytes the body digest is computed over, before/after compression or parsing.
7. Whether the canonical string uses UTF-8, LF or CRLF, and whether a trailing LF is present.
8. Which header carries the signature, its encoding, and its padding rules.
9. How key ID, algorithm, version, and audience are bound into the signature.
10. Timestamp/nonce rules and replay/expiry/clock-skew policy.
11. Whether gateways, reverse proxies, and routers treat routes/authority identically to what was signed.

If a contract merely says "sign URL + body," two clients using different libraries may compute different tags even with the same secret.

### 4.1. Byte pipeline in request signing

~~~mermaid
flowchart TD
    A[HTTP method + URI + headers + raw body] --> B[Validate request components]
    B --> C[Canonical path / query / signed headers]
    B --> D[SHA-256 of raw body bytes]
    C --> E[Canonical text per V1 contract]
    D --> E
    E --> F[UTF-8 canonical bytes]
    G[Key ID] --> H[Trusted secret lookup]
    H --> I[HMAC-SHA256]
    F --> I
    I --> J[32-byte tag bytes]
    J --> K[Base64URL without padding]
    K --> L[X-Signature header]
~~~

The client runs this pipeline **before sending the request**. The server reconstructs it from the HTTP request **actually received at the verification boundary**, never trusting a canonical text self-declared by the client in an unprotected header.

### 4.2. Separating the canonical request from the signature value

Since `X-Signature` is the tag generated from the canonical request, **`X-Signature` itself is normally excluded** from its own input (avoiding circular dependency). Conversely, `X-Key-Id`, `X-Timestamp`, `X-Nonce`, and version metadata that govern verification must be bound.

Do not confuse "the signature is not signed" with "signature metadata need not be signed." Altering the nonce or timestamp must invalidate the old tag; otherwise replay protection can be bypassed.

## 5. Sample contract HMAC-HTTP-V1: pinning algorithm and fields

For complete hands-on practice, this lesson uses an **illustrative** contract:

| Item | V1 rule |
| --- | --- |
| Algorithm | **HMAC-SHA256**, full 32-byte tag |
| Signature header | `X-Signature` |
| Signature encoding | Base64URL **without padding**, exactly 43 characters |
| Key ID header | `X-Key-Id`, pointing to a server-side secret/key record |
| Freshness headers | `X-Timestamp`: Unix seconds; `X-Nonce`: 16 CSPRNG bytes encoded as lowercase hex |
| Audience | `orders-api`, fixed and verified against the key registry |
| Method | Uppercase `GET`, `POST`, `PUT`, or `DELETE`, per endpoint policy |
| Canonical path | Dedicated path contract starting with `/`, no URI ambiguity |
| Canonical query | Dedicated query contract: deterministic parsing/sorting/encoding |
| Signed headers | `Content-Type` and metadata headers `X-Key-Id`, `X-Timestamp`, `X-Nonce` |
| Body digest | SHA-256 of **raw body bytes**; 64 lowercase hex characters |
| Canonical text | UTF-8; lines separated by **LF**; **no trailing LF** |
| Replay mechanism | Server checks timestamp and claims nonce in an atomic shared store |
| Key control | Server defines algorithm, status, audience, principal, and secretRef per key ID |

HMAC-SHA256 is used in the example so the bytes and Java APIs are concrete; another contract could pick HMAC-SHA384, but **neither side may switch unilaterally**.

### 5.1. Sample request

~~~http
POST /v1/orders?currency=VND&sku=A12 HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a-k3
X-Timestamp: 1790000000
X-Nonce: 6bfb21974a08417199273b09ca49a3ec
X-Signature: <43-character-base64url-tag>

{"sku":"A12","quantity":2}
~~~

This is an **illustrative request**, not a live request: the fixed timestamp is only for example purposes. To produce an actually sendable tag, replace the placeholder with an HMAC computed from the credential's real secret and the exact body bytes actually sent.

### 5.2. Canonical request from the example

Assuming path/query and signed headers have been validated/canonicalized per contract and retain the values above:

~~~text
HMAC-HTTP-V1
POST
/v1/orders
currency=VND&sku=A12
audience:orders-api
content-type:application/json
x-key-id:partner-a-k3
x-timestamp:1790000000
x-nonce:6bfb21974a08417199273b09ca49a3ec
body-sha256:<64-lowercase-hex-of-raw-body>
~~~

Replace the placeholder line with the real SHA-256 of the raw UTF-8 body:

~~~text
{"sku":"A12","quantity":2}
~~~

The canonical string has **10 lines**, joined by one LF byte `0x0A` between each pair of lines and **no trailing LF**. The sample body has no newline after `}`; if the client sends an extra `\n` in the HTTP body, the digest must include that newline byte.

### 5.3. Why keep components separated by lines?

Fixed line ordering and field labels prevent concatenation ambiguity:

~~~text
ab + c  -> abc
a  + bc -> abc
~~~

If strings are concatenated without delimiters or length prefixes, two different sets of components can produce identical bytes. In V1, every field has an **explicit position and delimiter**, and input values must **not contain CR/LF**. For complex inputs that permit newlines, encode them or use length-prefixing/structured canonical representations under a different protocol.

### 5.4. Do not sort queries or headers without a contract

One system might choose sorted queries where `a=1&b=2` and `b=2&a=1` share a canonical query **if queries form an unordered map without duplicate keys**. Another system treats order as significant. HMAC does not adjudicate this automatically; you must define rules and test them.

Similarly, HTTP header names are case-insensitive, yet header values can differ due to whitespace or proxies. The signed header set must be fixed or enforced by mandatory policy; never allow callers to omit body digest, method, or path from the signature by editing `signedHeaders`.

## 6. Computing HMAC by hand conceptually

Suppose we have canonical bytes `M` and secret bytes `K`. For `HmacSHA256`:

1. If `K` is longer than the SHA-256 block size (64 bytes), hash `K` down to 32 bytes.
2. Zero-pad `K` to 64 bytes to obtain `K'`.
3. XOR `K'` with 64 bytes of `0x36` to form the inner key block.
4. Compute `inner = SHA256((K' XOR ipad) || M)`.
5. XOR `K'` with 64 bytes of `0x5c` to form the outer key block.
6. Compute `tag = SHA256((K' XOR opad) || inner)`.
7. Return the **32-byte** tag, then encode it as 64 hex chars or 43 unpadded Base64URL chars.

~~~text
HMAC-SHA256(K, M)
  = SHA256( (K' XOR 0x5c...5c)
            ||
            SHA256( (K' XOR 0x36...36) || M ) )
~~~

These steps explain how HMAC works, but production code should use JCA `Mac` or a vetted cryptographic library rather than hand-rolling bitwise XOR/padding.

### 6.1. Why is a plain hash insufficient?

Suppose a server checks:

~~~text
X-Signature = SHA256(canonicalRequest)
~~~

Anyone who alters the request can recompute a fresh SHA-256. HMAC uses a secret so an attacker without the credential **cannot forge a valid tag** for a modified message under standard cryptographic assumptions.

Nor should you roll your own:

~~~text
SHA256(secret || canonicalRequest)
SHA256(canonicalRequest || secret)
~~~

in place of HMAC: that is not an equivalently standardized or evaluated design for this role.

## 7. Java 17: primitive for computing HMAC-SHA256

In Java, the standard API is `javax.crypto.Mac`:

~~~java
import java.security.GeneralSecurityException;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacSha256 {
    public static final int TAG_BYTES = 32;

    private HmacSha256() {}

    public static byte[] compute(
            byte[] secretBytes, byte[] messageBytes)
            throws GeneralSecurityException {

        if (secretBytes == null || secretBytes.length == 0
                || messageBytes == null) {
            throw new IllegalArgumentException("Invalid MAC input");
        }

        // One Mac instance per computation: Mac is stateful.
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secretBytes, "HmacSHA256"));
        byte[] tag = mac.doFinal(messageBytes);

        if (tag.length != TAG_BYTES) {
            throw new GeneralSecurityException("Unexpected HMAC length");
        }
        return tag;
    }
}
~~~

Key points:

- `Mac.getInstance("HmacSHA256")` only selects the **MAC algorithm**, not the signature encoding.
- `secretBytes` are the **actual key bytes**, not automatically `secretString.getBytes(UTF_8)` when the secret was provisioned as hex or Base64.
- `messageBytes` are the canonicalized request bytes, not a raw JSON object.
- `doFinal()` returns the tag's `byte[]`; it does **not** return a hex string or Base64 string.
- Never share a stateful `Mac` instance being updated across requests or threads; create an instance per computation or enforce an explicit thread-confinement strategy.
- Never hardcode secrets in source code, logs, or URLs; load them from trusted secret management.
- You may call `Mac.update(...)` followed by `doFinal()` to feed multiple chunks into one MAC, provided the canonical bytes still match the contract exactly.

### 7.1. Secrets encoded as hex or Base64

If secret provisioning gives:

~~~text
secretAsHex = "00112233445566778899aabbccddeeff..."
~~~

then server and client must **hex-decode into bytes**:

~~~java
byte[] secretBytes =
        java.util.HexFormat.of().parseHex(secretAsHex);
~~~

If the secret is provisioned as Base64:

~~~java
byte[] secretBytes =
        java.util.Base64.getDecoder().decode(secretAsBase64);
~~~

Never use the UTF-8 bytes of the representation string directly if the contract specifies that it **encodes a binary key**:

~~~text
HexDecode("3031") -> [0x30, 0x31]
UTF8("3031")      -> [0x33, 0x30, 0x33, 0x31]
~~~

Two different byte arrays produce two different HMAC tags. Standardize on a single provisioned secret format, and test decoders on both client and server.

## 8. Java 17: encoding the tag into an HTTP signature

Contract V1 requires Base64URL without padding:

~~~java
import java.util.Base64;
import java.util.HexFormat;

byte[] tagBytes = HmacSha256.compute(secretBytes, canonicalBytes);

// Official HMAC-HTTP-V1 format:
String signature =
        Base64.getUrlEncoder().withoutPadding()
                .encodeToString(tagBytes);

if (signature.length() != 43) {
    throw new IllegalStateException("Unexpected signature length");
}

// Optional for test/debug, not V1 wire format:
String tagHex = HexFormat.of().formatHex(tagBytes);
assert tagHex.length() == 64;
~~~

`Base64URL` uses `-` and `_` instead of `+` and `/`, and in V1 has **no `=` padding**. It works cleanly in headers and URL-safe fields, though that never permits putting the secret in a query string.

Hex and Base64URL are merely encodings of the **same tag bytes**. If a client sends 64 hex chars when the server expects 43 Base64URL chars, the server must reject it rather than trying multiple encodings to find a match.

### 8.1. Signatures are not secrets, yet live signed requests must not be exposed

`X-Signature` is not a long-term key; the verifier reads it for comparison. However, an attacker capturing a **complete still-valid signed request** (method/URI/body/timestamp/nonce/signature) can attempt a replay. Always use HTTPS/TLS and restrict logging of signatures or sensitive raw requests.

## 9. HMAC golden tests with RFC 4231

Before connecting HMAC to HTTP, test your MAC primitive with **known-answer tests (KATs)**. RFC 4231 provides test vectors for HMAC-SHA256, HMAC-SHA384, and HMAC-SHA512.

### 9.1. RFC 4231 test case 1: HMAC-SHA256

~~~text
Key:       20 bytes, every byte equal to 0x0b
Data:      ASCII "Hi There"
Expected:  32-byte HMAC-SHA256 tag

Hex:
b0344c61d8db38535ca8afceaf0bf12b
881dc200c9833da726e9376c2e32cff7
~~~

The hex above is wrapped **for display only**; the actual tag is 64 contiguous characters when the two lines are concatenated.

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.HexFormat;

byte[] secret = new byte[20];
Arrays.fill(secret, (byte) 0x0b);

byte[] message = "Hi There".getBytes(StandardCharsets.US_ASCII);
byte[] actual = HmacSha256.compute(secret, message);

String expectedHex =
        "b0344c61d8db38535ca8afceaf0bf12b"
      + "881dc200c9833da726e9376c2e32cff7";

String actualHex = HexFormat.of().formatHex(actual);
if (!expectedHex.equals(actualHex)) {
    throw new AssertionError("RFC 4231 HMAC-SHA256 test failed");
}
~~~

If this KAT **PASSES**, JCA/HMAC/byte encoding in the test works as expected. If an HTTP signature still mismatches, the issue lies in canonicalization, secret provisioning, algorithm selection, Base64URL encoding, proxy behavior, or metadata—do not randomly tweak `Mac` usage.

### 9.2. Extending to HMAC-SHA384

With the same 20-byte `0x0b` key and data `Hi There`, the HMAC-SHA384 test case 1 vector is:

~~~text
afd03944d84895626b0825f4ab46907f
15f9dadbe4101ec682aa034c7cebc59c
faea9ea9076ede7f4af152e8b2fa9cb6
~~~

The tag is **48 bytes**, or **96 hex characters**. In Java, change the algorithm to `HmacSHA384` in both `Mac.getInstance(...)` and `SecretKeySpec`, and update the **contract's tag length/encoding**, not just a single line in the client.

## 10. Java 17: building canonical request bytes before signing

The snippet below implements the V1 contract from section 5. It accepts **already canonicalized components** and performs final assembly along with the body SHA-256.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.regex.Pattern;

public final class HmacHttpV1Canonical {
    private static final Pattern METHOD =
            Pattern.compile("GET|POST|PUT|DELETE");
    private static final Pattern KEY_ID =
            Pattern.compile("[A-Za-z0-9._-]{1,80}");
    private static final Pattern NONCE =
            Pattern.compile("[0-9a-f]{32}");

    private HmacHttpV1Canonical() {}

    public static byte[] bytes(
            String method,
            String canonicalPath,
            String canonicalQuery,
            String contentType,
            String keyId,
            long timestampSeconds,
            String nonce,
            byte[] rawBody) throws GeneralSecurityException {

        if (method == null || !METHOD.matcher(method).matches()
                || canonicalPath == null
                || !canonicalPath.startsWith("/")
                || canonicalQuery == null
                || !"application/json".equals(contentType)
                || keyId == null || !KEY_ID.matcher(keyId).matches()
                || timestampSeconds < 0
                || nonce == null || !NONCE.matcher(nonce).matches()
                || rawBody == null) {
            throw new IllegalArgumentException("Invalid signing fields");
        }

        // Path/query must already be validated by a dedicated URI contract.
        // At minimum, block CR/LF so they cannot break line boundaries.
        if (hasLineBreak(canonicalPath) || hasLineBreak(canonicalQuery)) {
            throw new IllegalArgumentException("Invalid canonical URI");
        }

        byte[] bodyHash = MessageDigest.getInstance("SHA-256")
                .digest(rawBody);
        String bodySha256Hex = HexFormat.of().formatHex(bodyHash);

        String canonicalText = String.join("\n",
                "HMAC-HTTP-V1",
                method,
                canonicalPath,
                canonicalQuery,
                "audience:orders-api",
                "content-type:" + contentType,
                "x-key-id:" + keyId,
                "x-timestamp:" + timestampSeconds,
                "x-nonce:" + nonce,
                "body-sha256:" + bodySha256Hex);

        return canonicalText.getBytes(StandardCharsets.UTF_8);
    }

    private static boolean hasLineBreak(String s) {
        return s.indexOf('\r') >= 0 || s.indexOf('\n') >= 0;
    }
}
~~~

**Understanding the helper's exact scope:**

- `canonicalPath` and `canonicalQuery` must be the **output of a protocol validator/canonicalizer**, not raw unchecked input; checking CR/LF here is **not enough** to block encoded slashes, duplicate queries, or parser differentials.
- `Content-Type` is fixed to `application/json` in the example. Another contract may allow additional MIME types, which must be normalized and signed consistently.
- Key ID enters the signing string yet remains a **client-claimed value** until the server looks up the key record and the HMAC matches.
- `timestampSeconds` must be Unix seconds; signed bytes come from Java's decimal representation. If a contract requires preserving the raw lexical timestamp form, define explicit parsing/serialization rules.
- The body hash step must use **the exact `rawBody` bytes sent by the HTTP client and received by the HTTP verifier** at the defined boundary.
- This method only builds canonical bytes. It does not look up secrets, compare tags, prevent replays, or enforce authorization.

### 10.1. Use raw body instead of serializing an object twice

These two JSON strings represent identical data yet differ in bytes:

~~~json
{"sku":"A12","quantity":2}
~~~

~~~json
{"quantity":2,"sku":"A12"}
~~~

If the client signs `SHA256(rawBody)` but sends a body after another serializer alters field order or whitespace, the verifier hashes the **received body bytes** and gets a different digest.

The safe pattern is:

~~~text
bodyBytes = serializeExactlyOnce(payload)
digest = SHA256(bodyBytes)
signature = HMAC(secret, canonicalRequestWithDigest)
sendHttpBody(bodyBytes)  // send the exact same bodyBytes array
~~~

On the server, body caching/streaming must ensure the verifier and handler read the **exact same content verified by HMAC**, preventing middleware from mutating the body after verification without the handler knowing.

### 10.2. LF and line endings

~~~text
LF   = 0x0A
CRLF = 0x0D 0x0A
~~~

If the client joins canonical lines with `CRLF` while the verifier uses `LF`, HMAC fails. Never use `System.lineSeparator()` to build canonical text because Windows and Linux differ. The example contract requires **fixed `"\n"`** and no trailing LF.

### 10.3. Absent query differs from empty query with ?

In a canonical request, the query line can be an empty string. Even so, the protocol must decide whether `/v1/orders` and `/v1/orders?` are considered equivalent. A strict contract may reject a present-but-empty query to avoid two distinct wire representations collapsing to the same canonical bytes.

Because the Java example only receives `canonicalQuery` produced by another layer, **do not use it to guess** raw URI state.

## 11. Java 17: complete application-level client signing flow

A client signer typically performs:

~~~mermaid
sequenceDiagram
    participant A as Application client
    participant K as Credential store
    participant S as Signer
    participant G as API Gateway
    A->>K: Select active keyId, secret
    K-->>A: keyId + secret bytes
    A->>A: Build body bytes, method, and URI
    A->>A: Timestamp + random nonce
    A->>S: Canonical components + raw body
    S->>S: SHA-256 body; canonical bytes
    S->>S: HMAC-SHA256 tag bytes
    S->>S: Encode Base64URL no-padding
    S-->>A: Signature value
    A->>G: HTTP request + signed metadata + X-Signature
~~~

### 11.1. Example calling the signer

~~~java
import java.util.Base64;

byte[] rawBody = "{\"sku\":\"A12\",\"quantity\":2}"
        .getBytes(java.nio.charset.StandardCharsets.UTF_8);

byte[] canonical = HmacHttpV1Canonical.bytes(
        "POST",
        "/v1/orders",
        "currency=VND&sku=A12",
        "application/json",
        "partner-a-k3",
        1790000000L,
        "6bfb21974a08417199273b09ca49a3ec",
        rawBody);

byte[] tag = HmacSha256.compute(secretBytes, canonical);
String signature = Base64.getUrlEncoder().withoutPadding()
        .encodeToString(tag);

// Header X-Signature must carry signature.
// HTTP client must send the EXACT rawBody along with signed path/query/headers.
~~~

The snippet uses a **fixed timestamp and nonce purely for illustration / golden tests**. Production requests must read the timestamp from the current clock and generate a fresh nonce for every request.

### 11.2. Generating a nonce with SecureRandom

~~~java
import java.security.SecureRandom;
import java.util.HexFormat;

SecureRandom secureRandom = new SecureRandom();

byte[] nonceBytes = new byte[16];  // 128 bits
secureRandom.nextBytes(nonceBytes);

String nonce = HexFormat.of().formatHex(nonceBytes);
// Exactly 32 lowercase hex characters for the example contract.
~~~

Never use `Math.random()`, timestamp alone, predictable local counters, or guessable values as nonces under this contract. A nonce need not remain a long-term secret, but must be sufficiently random and non-repeating within the key scope and acceptance window.

### 11.3. Metadata must match the signed bytes

A signer must never do:

~~~text
1. HMAC over timestamp/nonce A
2. HTTP interceptor generates timestamp/nonce B
3. Send request with signature A but headers B
~~~

HMAC will mismatch. All signed components must be **finalized before signing**, and no HTTP client, interceptor, or proxy may mutate them afterward without an explicit re-signing step.

## 12. Server verification: recompute rather than decrypt HMAC

The server does not "decrypt HMAC." The proper flow:

1. Parser/gateway validates framing, sizes, header counts, and ambiguous values.
2. Parse metadata with strict formatting: `X-Key-Id`, `X-Timestamp`, `X-Nonce`, `X-Signature`.
3. Look up the key record by **exact key ID** in the registry.
4. Validate key record: status, algorithm, audience, credential lifetime, principal mapping.
5. Validate timestamp syntax and acceptance window (can precede MAC to reduce cost).
6. Canonicalize the request **received at the verifier boundary**.
7. Use the key record's secret to compute the **expected HMAC**.
8. Decode the signature and compare full **expected vs supplied tag bytes**.
9. Only after MAC succeeds, block nonce replay via a shared atomic store.
10. Establish the authenticated principal, run authorization, and only then execute business logic.

~~~mermaid
flowchart TD
    R[HTTP request] --> F[Parse metadata and validate framing]
    F --> K[Lookup keyId and check policy]
    K --> C[Canonicalize received request]
    C --> M[Compute expected HMAC]
    M --> D[Decode and compare signature]
    D --> V{Valid HMAC?}
    V -- No --> E[Reject authentication]
    V -- Yes --> T[Timestamp, nonce/replay gate]
    T --> A{Fresh and unseen nonce?}
    A -- No --> E
    A -- Yes --> P[Principal from key record]
    P --> Z[Authorization by action/resource]
    Z --> B{Authorized?}
    B -- No --> X[Deny access]
    B -- Yes --> H[Business handler]
~~~

### 12.1. Java: strict decode and tag comparison

~~~java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.regex.Pattern;

public final class HmacHttpV1VerifyTag {
    private static final Pattern BASE64URL_NO_PADDING =
            Pattern.compile("[A-Za-z0-9_-]{43}");

    private HmacHttpV1VerifyTag() {}

    public static boolean verifyMac(
            byte[] secretBytes,
            byte[] canonicalBytes,
            String signatureHeader)
            throws GeneralSecurityException {

        if (signatureHeader == null
                || !BASE64URL_NO_PADDING.matcher(signatureHeader)
                        .matches()) {
            return false;
        }

        final byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder().decode(signatureHeader);
        } catch (IllegalArgumentException malformed) {
            return false;
        }

        // Full HMAC-SHA256 tag: exact 32 bytes, single canonical representation.
        if (supplied.length != HmacSha256.TAG_BYTES
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(supplied)
                        .equals(signatureHeader)) {
            return false;
        }

        byte[] expected = HmacSha256.compute(
                secretBytes, canonicalBytes);

        return MessageDigest.isEqual(expected, supplied);
    }
}
~~~

Points to note:

- `BASE64URL_NO_PADDING` permits only 43 ASCII characters from letters/digits/`-`/`_`, with no `=` padding.
- Decoding the tag **does not mean the tag is valid**; you must compute the expected MAC and compare.
- Compare all **32 bytes**. Never accept 8/16-byte prefixes or truncated signatures when the contract mandates full length.
- `MessageDigest.isEqual` is used to compare bytes in a cryptographic context rather than comparing hex/Base64 strings.
- Never let exceptions leak secrets, key ID existence, or policy to an attacker. The API can return a uniform authentication error while logging controlled internal reasons.
- This class **contains no key lookup, freshness, replay, or authorization checks**; never treat `verifyMac == true` as sufficient for business execution.

### 12.2. Timestamp validation

Suppose the client sends Unix seconds and the server allows:

~~~text
maxAgeSeconds:     300
maxFutureSkew:      30
timestamp:         signed, integer Unix seconds
~~~

The policy window can be checked against `now` (Unix seconds):

~~~text
timestamp <= now + maxFutureSkew
timestamp >= now - maxAgeSeconds
~~~

In practice, use **overflow-safe subtraction/comparison** and define boundary behavior clearly. If an `expires` value is supported, sign it, cap max lifetime, and validate it alongside key lifetime.

A Java 17 helper for a controlled non-negative Unix seconds domain could be:

~~~java
public static boolean isFresh(
        long created, long now, long maxAge, long futureSkew) {

    if (created < 0 || now < 0 || maxAge < 0 || futureSkew < 0) {
        return false;
    }

    if (created <= now) {
        return now - created <= maxAge;
    }

    return created - now <= futureSkew;
}
~~~

In production, the timestamp parser must reject malformed strings (`00123`, leading `+`, overly long numbers, milliseconds sent by mistake), and bind the lexical timestamp representation into the canonical contract.

### 12.3. Nonce store and verification ordering

HMAC itself **does not stop replay**: a verbatim re-sent request yields the exact same expected HMAC. After verifying the MAC:

~~~text
replayKey = "hmac:" + audience + ":" + keyId + ":" + nonce
atomicPutIfAbsent(replayKey, expiryTime)
  -> inserted: first seen, proceed
  -> exists:   replay, reject
~~~

Requirements:

- Nonce is signed by HMAC so an attacker cannot swap the nonce while reusing an old tag.
- The store is shared across verifier instances and uses a **single atomic operation** to check and record.
- TTL/expiry covers **the entire period during which the request could still be accepted**; never evict nonces early.
- Never record nonces from requests with unverified MACs, preventing attackers from polluting the store.
- For sensitive operations, when the replay store is unavailable, **fail closed** per designed policy.
- Business idempotency is still required for clients issuing a **new request** with a fresh nonce for the same event or order.

## 13. Distinguishing HMAC computation bugs from canonicalization bugs

The HMAC primitive is deterministic. Given identical `K` and identical `M`, the expected tag must match. In practice, most mismatches originate in the **input bytes**.

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| RFC 4231 KAT fails | Wrong algorithm, secret bytes, or JCA call | Use fixed test bytes and verify vector |
| KAT PASSES yet HTTP signature fails | Different canonical request bytes | Compare UTF-8 hex of canonical bytes in tests |
| Only Windows clients fail | Using CRLF / `System.lineSeparator` | Standardize on LF per contract |
| Only URLs with `%2F` fail | Different path percent-decoding | Compare raw/canonical paths across gateway |
| Only reordered queries fail | Different sorting/duplicate/query rules | Golden tests for canonical query |
| Only pretty/compact JSON fails | Hashing body after different serialization | Hash exact bytes sent; do not parse/re-serialize |
| Only fails behind a proxy | Rewritten path/headers/body or TLS termination | End-to-end trace of canonical bytes at each boundary |
| Client computes right tag bytes yet server rejects | Base64URL/hex encoding or duplicate headers | Test strict decoder and header parser |
| Second request rejected despite valid tag | Nonce already used | Check replay state (do not alter HMAC) |
| All requests fail after key rotation | Client key ID/secret out of sync | Check registry, key status, and clocks |
| Valid HMAC yet returns 403 | Principal lacks permissions | Check authorization policy and resource |

### 13.1. Debug canonical bytes, not just displayed strings

Two strings can **look nearly identical** yet differ in bytes:

- LF `0A` vs CRLF `0D 0A`.
- ASCII space `0x20` vs UTF-8 non-breaking space.
- Unicode NFC vs decomposed forms.
- `%2F` vs `/` in paths.
- JSON with vs without a trailing newline.
- Header values with leading/trailing whitespace.

In test environments, compare a **hex dump of the canonical UTF-8 bytes** alongside byte length. In production, avoid logging full canonical data containing PII/bodies; log internal checksums, correlation IDs, and error codes under proper access controls.

### 13.2. Never "try every variation until HMAC matches"

A verifier must never try:

~~~text
HMAC(rawPath)
HMAC(decodedPath)
HMAC(pathWithoutTrailingSlash)
HMAC(sortedQuery)
HMAC(originalQuery)
HMAC(secretOld), HMAC(secretNew), ...
~~~

and accept the first match. Doing so blurs the **verification scope**, widens accepted representations, weakens policy checks, and introduces discrepancies with the router.

Specify **one canonicalization version**, one key record per key ID, one allowed algorithm, and one defined signature encoding. During migrations, define explicit version/key policies and run compatibility tests.

## 14. HTTP proxy/gateway and HMAC bytes

~~~mermaid
sequenceDiagram
    participant C as HTTP Client
    participant G as Gateway / WAF
    participant V as HMAC Verifier
    participant A as Application

    C->>G: HTTP request with signature
    Note over G: May rewrite path, query, headers, body
    G->>V: Forward per contract
    V->>V: Canonical request from received data
    V->>V: Compute HMAC and compare tag
    V->>V: Freshness + nonce
    V->>A: Trusted principal + valid request
    A->>A: Authorization then business logic
~~~

### 14.1. Sign before or after proxy rewrites?

**Verifying at the gateway** inspects external bytes before rewrites, then passes a trusted principal and controlled route to the backend. The backend must prevent direct bypass and trust authentication context only over a protected internal channel.

**Verifying at the backend** requires a contract for the request shape **after permitted gateway transformations**, or the gateway must preserve signed components unchanged. If the client signs external path `/public/v1/orders` while the backend verifies `/v1/orders`, HMAC will mismatch unless client and server explicitly define the mapping and trust boundary.

Never trust `X-Original-URI` or `X-Forwarded-Host` headers sent by external Internet clients. Proxies must strip client-supplied headers, set controlled metadata, and protect internal channels if the verifier relies on that metadata.

### 14.2. Hop-by-hop headers and body bytes

Proxies may modify `Connection`, `Content-Length`, or transport framing when translating HTTP/1.1 ↔ HTTP/2. That is not necessarily a signature error if the contract **does not sign those headers** and body content bytes remain unchanged.

However, HTTP framing must be strictly validated by the parser/gateway to prevent request smuggling, and verifier and business handler must consume the **exact same meaningful body bytes**. If `Content-Encoding` allows compression/decompression, the contract must specify whether the body digest is computed **before or after** that transformation.

### 14.3. Authority/audience and cross-service replay

If HMAC does not sign the hostname and instead uses `audience:orders-api`, the server must check that the key record is authorized for `orders-api` and that the gateway/router is genuinely serving that service. A signed orders request must never be accepted at billing merely because both share a secret, path, and method.

Isolating secrets per service/audience and following least privilege is preferable whenever possible.

## 15. Key rotation, algorithm policy, and computing HMAC

A server-side key registry record might look like:

~~~yaml
keyId: partner-a-k3
principalId: partner-a-service
audience: orders-api
macAlgorithm: HmacSHA256
signatureEncoding: base64url-no-padding
secretRef: secrets/orders/partner-a/k3
status: ACTIVE
notBefore: "2026-09-01T00:00:00Z"
acceptUntil: "2027-01-01T00:00:00Z"
~~~

This is an example **server-side registry**, not data for the client to choose algorithms or assert a principal.

Rotation workflow:

1. Generate a new secret via CSPRNG and a new `keyId`.
2. Distribute the secret over a protected channel; deploy the new key record to verifiers.
3. Client switches to the new `keyId` and **computes HMAC with the new secret** on each request.
4. Server may permit both old and new keys during a bounded overlap period per key status/lifetime.
5. Monitor traffic by key ID; then revoke the old ID and refresh caches across nodes.
6. If secret compromise is suspected, trigger emergency revocation and incident response immediately rather than waiting for the normal overlap to expire.

### 15.1. Why not try both old and new secrets?

Keeping the same `keyId` and trying multiple secrets until a tag matches obscures which credential/rotation signed the request, muddies auditing, risks inconsistent caches, and makes revocation hard to guarantee.

The clean approach is **each key ID maps unambiguously to a single key record, version, and secret**, with key ID included in canonical bytes or reliably bound by the contract.

### 15.2. Algorithm is policy, not client choice

Never let a self-declared header such as:

~~~http
X-Mac-Algorithm: none
~~~

cause the server to skip verification. Even with a valid algorithm name, the server must verify it matches the contract, version, and allowed key record. Variants like HMAC-SHA384 or Base64URL/hex are deliberate design choices requiring explicit protocol/key policy and corresponding test vectors.

## 16. HMAC authentication does not replace authorization

Suppose client A holds a valid secret and computes a valid HMAC for:

~~~http
DELETE /v1/tenants/tenant-B/orders/42 HTTP/1.1
X-Key-Id: partner-a-k3
X-Timestamp: 1790000000
X-Nonce: 6bfb21974a08417199273b09ca49a3ec
X-Signature: <valid-tag-for-this-request>
~~~

In terms of HMAC:

- The message matches the contract.
- The secret matches credential A.
- The tag verifies cleanly.
- Timestamp and nonce may be fresh.

Yet **tenant A's principal does not automatically have permission to delete tenant B's order**. The server must separate:

| Step | Question |
| --- | --- |
| Format and canonicalization | Does the request follow the signing contract structure? |
| HMAC verification | Could whoever holds the secret for this key record have produced this tag? |
| Freshness/replay | Is the request within the time window and not previously used? |
| Authentication context | Who is the trusted principal for this key record? |
| Authorization | Is this principal allowed to perform this action on this specific resource/tenant? |
| Business validation | Are the data and transaction valid and idempotent? |

A client holding secret A can intentionally sign an unauthorized request; **a valid HMAC does not grant permissions**. Self-declared headers like `X-Tenant-Id` or `X-Role`, even when signed, are not an authorization authority overriding server policy.

## 17. Common mistakes when computing HMAC

### 17.1. Computing HMAC over a JSON object instead of raw bytes

A JSON object has no single byte serialization. Signing one representation and sending another breaks the body digest and HMAC. Always use the exact same raw body bytes or an explicitly specified canonical JSON standard.

### 17.2. Confusing the secret string with secret bytes

Secrets provisioned as hex or Base64 must be **properly decoded** before passing to `SecretKeySpec`. Converting hex characters directly to UTF-8 produces a different key.

### 17.3. Using a plain hash instead of HMAC

`SHA256(secret + message)` is not HMAC. Always use a standard HMAC primitive such as JCA `Mac`.

### 17.4. Omitting method or URI from signing

If only the body is signed, an attacker can change method, path, or query—altering the action or target resource—without invalidating the tag. Signed components must protect endpoint semantics.

### 17.5. Using platform-dependent newlines

`System.lineSeparator()` and trailing LFs differ across clients and servers. Contract V1 requires fixed LF, UTF-8, and no trailing LF.

### 17.6. Signing unstable headers or omitting significant headers

Signing all hop-by-hop headers lets proxies break HMAC; omitting `Content-Type`, method overrides, or idempotency keys allows business-affecting inputs to change without invalidating the MAC. Choose the signed set based on semantics and trust boundaries.

### 17.7. Accepting signatures with wrong length or encoding

For HMAC-SHA256 Base64URL without padding, require **43 characters** representing the full **32 bytes**; reject arbitrary padding, truncated tags, and off-format characters. Never compare only a prefix.

### 17.8. Using `equals` on encoded tag strings

Decode the signature to bytes and use `MessageDigest.isEqual` to compare full-length expected and supplied tags, rather than comparing strings that may admit non-canonical representations.

### 17.9. Computing valid HMAC and ignoring replay

Requests still within the window can be replayed verbatim. Timestamp and nonce must be signed, and the server must enforce the window plus an atomic shared nonce store written only after MAC passes.

### 17.10. Treating a valid HMAC as sufficient permission

A credential can sign any request its holder can construct canonical bytes for. Execution privileges remain governed by server-side principal, action, resource, and tenant checks.

## 18. Test matrix for computing HMAC

### 18.1. Primitive tests

| Test | Input | Expected |
| --- | --- | --- |
| RFC 4231 SHA256 case 1 | Key `0x0b` × 20, data `Hi There` | Hex tag matches vector |
| RFC 4231 SHA384 case 1 | Same key/data, SHA384 algorithm | 96-char hex tag matches vector |
| Empty message | Empty byte array as message | HMAC returns full-length tag matching golden vector |
| Same key/same message | Compute twice | Identical tag bytes |
| Change 1 message byte | Same key, altered data | Old tag no longer matches new message |
| Change 1 secret byte | Same message, altered key | Old tag no longer matches new secret |
| Secret hex decoding | `HexDecode` vs `UTF8(hexString)` | Two distinct keys produce different tags |
| Tag encoding | 32-byte HMAC-SHA256 | 43-char Base64URL or 64-char hex per contract |

### 18.2. Canonical request tests

| Case | Action | Expected |
| --- | --- | --- |
| Exact canonical bytes | Client/server follow same V1 | HMAC matches |
| Change method | `POST` → `DELETE`, keep tag | Rejected |
| Change path | `/orders/42` → `/orders/43` | Rejected |
| Trailing slash | `/orders` → `/orders/` | Rejected or canonicalized per controlled contract |
| Encoded slash | `%2F` vs literal slash | Reject ambiguous input or enforce uniform policy |
| Query reorder | `a=1&b=2` vs `b=2&a=1` | Per sort/preserve contract, never guess |
| Query duplicate | `role=user&role=admin` | Reject or handle per explicitly signed multivalue policy |
| Header case | `Content-Type` vs `content-type` | Consistent lowercase canonical name; duplicates rejected |
| Signed header tamper | `Content-Type` MIME altered | HMAC fails or contract rejects |
| Unsigned telemetry header | Change `User-Agent` | Tag may stay valid; never use for security decisions |
| Raw body altered | Modify one JSON byte | HMAC fails |
| JSON re-serialized | Change field order/whitespace | Raw body digest changes; old HMAC fails |
| Trailing body newline | Append LF to body | Body digest/HMAC changes |
| Canonical newline | LF vs CRLF or trailing LF | Bytes differ; HMAC fails |
| Character encoding | UTF-8 vs other encoding | HMAC differs or rejected |
| Algorithm downgrade | Client declares `none` | Rejected per server policy |
| Signature hex vs Base64URL | Encoding deviates from V1 | Rejected |
| Truncated tag | 16-byte tag instead of 32 | Rejected |
| Duplicate signature header | Two `X-Signature` headers | Ambiguous headers rejected |

### 18.3. HTTP/gateway/security tests

| Case | Action | Expected |
| --- | --- | --- |
| Header rewrite | Gateway alters signed header | MAC fails unless contract specifies mapping |
| Path rewrite | Gateway strips prefix | Verify at right boundary or reject |
| HTTP/1.1 ↔ HTTP/2 | Proxy changes framing | Signed semantic fields/body bytes still match |
| Content-Encoding | Gateway compresses/decompresses | Contract defines hashed bytes; no mismatch |
| Expired timestamp | Valid tag, time outside window | Freshness rejected |
| Future timestamp | Exceeds clock skew | Rejected |
| Verbatim replay | Re-send with same nonce | Replay rejected |
| Concurrent replay | Simultaneous send to two nodes | Atomic store lets at most one through |
| Replay store unavailable | Simulate timeout | Fail-closed policy, never silently bypass |
| Key revoked | Valid tag under old secret | Rejected by key status |
| Rotation overlap | K2 and K3 both active | Each key ID verifies with its matching secret |
| Wrong audience | Send orders request to billing | Rejected |
| Authorization failure | A calls resource B, valid MAC | Access denied |
| Business retry | Fresh nonce, same event/order | Idempotency prevents duplicate effect |

### 18.4. Cross-client/server golden tests

A fixture bundle includes:

~~~text
protocolVersion
keyId
secretBytes as test-only hex (never used in production)
method
rawPath + canonicalPath
rawQuery + canonicalQuery
signedHeaderNamesAndValues
rawBodyBytes (or byte fixture file)
bodySha256Hex
canonicalText
canonicalBytesHex
expectedTagBytesHex
expectedSignatureBase64Url
~~~

For each fixture, client signer and verifier must yield the **exact same canonical bytes and tag bytes**. When debugging failures, inspect top-down: secret bytes → canonical fields → canonical bytes → HMAC bytes → signature encoding. Never "fix" HMAC by randomly trying multiple normalization rules.

## 19. Real-world scenario: order-creation webhook through a gateway

A partner integrates with an order API using HMAC-SHA256. Customers report "invalid signature" errors only when sending multi-field JSON payloads through the API gateway.

**Symptoms:**

- RFC 4231 KATs pass on both client and server.
- Requests with empty bodies verify successfully.
- JSON requests experience whitespace changes in the body by the time they reach the backend.
- The gateway is configured to parse JSON and re-serialize it before forwarding.

**Analysis:** the HMAC primitive is working; the **raw body bytes differ** between client hashing and backend hashing. Because the client signed the digest of body A while the verifier received body B, the canonical request changed and the HMAC no longer matches.

**Resolution:**

1. Establish an explicit HMAC verification point, preferably before body transformations not covered by the contract.
2. Transmit the exact body bytes used to compute the digest.
3. Gateways must not mutate signed bodies if the backend verifies raw bytes, or a clearly designed signing trust boundary must be used instead.
4. Test JSON with varied field ordering, whitespace, Unicode, and trailing newlines.
5. Never disable body digest verification to "make the error go away," as that drops vital payload integrity protection.

Another scenario: if HMAC passes yet the webhook executes twice, check the **nonce/replay store and idempotency**, rather than switching from HmacSHA256 to HmacSHA512.

## 20. Practice exercises

### Exercise 1 — RFC 4231 vector

Write Java code using `Mac.getInstance("HmacSHA256")` to compute HMAC from the 20-byte `0x0b` key and ASCII message `Hi There`. Encode the tag as hex to verify against the expected test vector, then encode as Base64URL and confirm the string is 43 characters long.

### Exercise 2 — Computing HMAC from the sample request

Using `POST /v1/orders?currency=VND&sku=A12` from section 5:

1. Pick a **fixed 32-byte test secret** stored in test code (never use in production).
2. Confirm exact UTF-8 body bytes and the SHA-256 body digest.
3. Build the 10-line canonical text per contract using LF with no trailing LF.
4. Compute the 32-byte HMAC-SHA256 tag.
5. Encode as 43-character unpadded Base64URL.
6. Change `sku=A12` to `sku=A13` and prove the old tag fails verification.

### Exercise 3 — Simulating input-byte bugs

Create three canonical texts that look visually identical yet differ by:

- `LF` vs `CRLF`.
- With vs without trailing newline.
- JSON body with an extra space or newline.

Compute HMAC for each variant and compare. Conclude that the **canonicalization contract is part of the cryptographic protocol**, not mere formatting.

### Exercise 4 — Client–server signing round-trip

Write an HTTP client sending signed method/URI/headers/body. Write a verifier backed by a mock key registry and `HmacHttpV1VerifyTag.verifyMac`. Test positive and negative cases by mutating body, path, headers, or signature; avoid static nonces outside tests.

### Exercise 5 — Anti-replay

Design an in-memory fake replay store with a synchronized insert-if-absent operation for unit tests, then describe how to replace it with Redis `SET key value NX EX` or an equivalent atomic store across multiple instances. Ensure keys include audience/key ID/nonce and a sufficiently long TTL.

### Exercise 6 — Key rotation and authorization

Provision secrets k2 and k3 for the same principal during a rotation window; switch the client to k3. Verify that swapping `X-Key-Id` from k2 to k3 while retaining the old tag is rejected. Then sign a valid request targeting another tenant and prove authorization still denies it.

## 21. HMAC computation implementation checklist

- [ ] HMAC algorithm, key policy, protocol version, tag length, and signature encoding are **fixed/controlled by the server**.
- [ ] Shared secrets are CSPRNG-generated, stored/distributed via secret management, and isolated by principal/audience where appropriate.
- [ ] Secrets are decoded in their provisioned format (raw bytes/hex/Base64); never confuse display strings with key bytes.
- [ ] Canonical request is byte-defined: UTF-8, LF, exact field order, no trailing LF if specified by contract.
- [ ] Method, canonical path/query, signed headers, and raw body digest cover all security-significant fields.
- [ ] Never use `SHA256(secret + message)` or another ad-hoc hash as a DIY MAC.
- [ ] Java uses `Mac.getInstance("HmacSHA256")` and `SecretKeySpec` with the right algorithm; never share stateful `Mac` instances across threads.
- [ ] SHA-256 body digest is computed from the exact raw bytes sent/received; never re-serialize JSON after signing.
- [ ] `X-Signature` is the output tag, excluded from canonical text itself; key ID, timestamp, and nonce are signed.
- [ ] Full 32-byte HMAC-SHA256 signature is encoded as 43-character unpadded Base64URL per V1.
- [ ] Verifier parses a single header, validates format/length, decodes, and compares full tags with `MessageDigest.isEqual`.
- [ ] Key registry selects the right secret/algorithm/audience and enforces status/rotation/revocation.
- [ ] Timestamp window and nonce are signed; nonce store is shared and atomic with TTL covering the acceptance window.
- [ ] Never treat a valid signature as proof against replay; business idempotency is protected separately.
- [ ] Gateway, proxy, router, and verifier agree on URI/headers/body; never trust Internet-supplied `X-Forwarded-*`.
- [ ] HTTPS/TLS protects requests; logs never expose secrets or sensitive full signed requests.
- [ ] Authorization evaluates principal/action/resource/tenant from trusted server sources.
- [ ] RFC 4231 known-answer tests, golden canonical bytes, negative/tampering tests, and E2E proxy tests are in place.

## 22. Self-check questions

1. **Does HMAC take a `String` or `byte[]`?** The algorithm operates on **bytes** of the secret and message; strings must be encoded per contract.
2. **How long is a full HMAC-SHA256 tag?** 32 bytes, corresponding to 64 hex chars or 43 unpadded Base64URL chars.
3. **Why not use SHA-256(body) as a signature?** Because a digest is unkeyed; anyone with the body can recompute it.
4. **What does `Mac.doFinal(...)` return?** The raw MAC tag byte array, not yet encoded as hex or Base64.
5. **Does HMAC encrypt or keep a JSON body confidential?** No. HTTPS/TLS is needed for transport confidentiality, or separate encryption if required.
6. **Why might HMAC differ on two sides sharing the same secret?** Usually canonical bytes differ in URI, headers, body, UTF-8, or newlines.
7. **Why must `System.lineSeparator()` never be used?** Because the canonical contract requires fixed line-ending bytes across all operating systems.
8. **Do two JSON bodies with different field orders but identical data yield the same MAC?** Not necessarily; under raw-byte signing, different bytes yield different digests.
9. **Can the secret be sent in `X-Key-Id`?** No. Key ID is merely an identifier to look up the secret in the registry.
10. **Why sign the timestamp and nonce?** So an attacker cannot alter replay-protection metadata while reusing an old tag.
11. **Does a valid HMAC prevent verbatim request replay?** No. A timestamp window and atomic replay store are required.
12. **Can the server choose the algorithm from the signature length?** No; select it from protocol version and key record, then validate tag length.
13. **Should the verifier try multiple URI normalizations until HMAC matches?** No. Enforce one deterministic canonicalization contract.
14. **If you swap the key ID during rotation while keeping the old signature, is it valid?** No. You must use the new secret and re-sign the full canonical request.
15. **Does a valid HMAC allow principal A to delete tenant B's data?** No. Authorization must verify permissions per action, resource, and tenant.
16. **Why test KATs separately from HTTP integration tests?** KATs verify the HMAC primitive; integration tests verify canonicalization, key registry, proxies, freshness, and authorization.

## 23. References

- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication.** Foundation of the HMAC algorithm.
- **RFC 4231 — Identifiers and Test Vectors for HMAC-SHA-224/256/384/512.** Known-answer tests for the algorithm.
- **NIST FIPS 198-1 — The Keyed-Hash Message Authentication Code (HMAC).** HMAC specification.
- **NIST FIPS 180-4 — Secure Hash Standard (SHS).** Basis for SHA-256, SHA-384, and SHA-512.
- **RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax.** Basis for path/query and percent-encoding.
- **Java SE 17 — `javax.crypto.Mac`, `javax.crypto.spec.SecretKeySpec`, `java.security.MessageDigest`, `java.util.Base64`, `java.util.HexFormat`.** Java APIs for computing MACs, comparing bytes, and encoding tags.

**Conclusion:** **Computing HMAC in HTTP request signing is a keyed operation over an exact byte-specified canonical sequence.** Request authentication via HMAC is only meaningful when client and verifier agree on secret bytes, algorithm, method/URI/headers/body, UTF-8, delimiters, and signature encoding. Even when the tag matches, the system must still check timestamp/nonce for replay, key lifecycle/audience, gateway routing, and authorization before executing business logic.
