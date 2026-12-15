# Tag length

## 1. What is an HMAC tag and why does its length matter?

When a client calls an API using **HMAC request authentication**, the client and server share a **shared secret**. The client constructs a **canonical request** from agreed components, such as HTTP method, URI, critical headers, body hash, timestamp, and nonce. The client then computes the HMAC and attaches the result to the request.

A **tag** (also called an *authentication tag* or MAC value) is the output byte sequence of the HMAC algorithm used to verify that the sender knows the shared secret and that the signed data has not changed. With HMAC-SHA-256:

```text
canonicalRequestBytes
        |
        | HMAC-SHA-256(sharedSecret, canonicalRequestBytes)
        v
fullTag = 32 bytes (256 bits)
        |
        +-- Send all 32 bytes: full-length tag
        |
        +-- Take first 16 bytes: 128-bit truncated tag
```

HMAC produces a tag of fixed size matching its underlying hash function, yet a **signing contract** may specify transmitting only a leading portion of the tag (*truncation*). Shortening the tag saves transmitted bytes or storage field size while reducing the number of bits an attacker would need to guess to forge a tag.

This lesson belongs to the **HMAC** chapter in module **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`**. The goal is to understand the exact difference between **HMAC output length**, **transmitted tag length**, and **Base64/hex string length**, and their impact on HTTP request authentication. In real system designs, you must also keep canonical requests consistent, prevent replay with timestamps/nonces, manage key rotation, and enforce authorization independently.

## 2. Distinguishing bits, bytes, encoded characters, and key length

A common mistake is saying "a 32-long tag" without clarifying whether that means **32 bytes** or **32 characters**.

- **Bits** are the cryptographic length unit: 1 byte = 8 bits.
- **Tag bytes** are the actual MAC byte sequence. For full HMAC-SHA-256: 32 bytes = 256 bits.
- **Hexadecimal (hex) strings** use 2 characters per byte. A 32-byte tag becomes 64 hex characters.
- **Standard Base64** encodes 3 bytes into 4 characters, optionally with `=` padding. A 32-byte tag becomes 44 Base64 characters.
- **Shared-secret bytes** are the length of the secret key, a **different parameter** from tag length. A 32-byte key does not force sending a 32-byte tag, and sending a 16-byte tag does not shrink the secret into a 16-byte key.

Format examples:

```text
16-byte hex tag:
  00112233445566778899aabbccddeeff
  32 hex chars = 16 bytes = 128 bits

32-byte hex tag:
  00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff
  64 hex chars = 32 bytes = 256 bits
```

Size table when using **HMAC-SHA-256**:

| Tag transmission | Bytes | Bits | Hex chars | Standard Base64 chars |
| --- | ---: | ---: | ---: | ---: |
| Full tag | 32 | 256 | 64 | 44, ending with `=` |
| Truncated to 24 bytes | 24 | 192 | 48 | 32, no padding needed |
| Truncated to 16 bytes | 16 | 128 | 32 | 24, ending with `==` |
| Truncated to 8 bytes | 8 | 64 | 16 | 12, ending with `=` |

**Unpadded Base64URL** has different lengths: a 32-byte tag becomes 43 characters, and a 16-byte tag becomes 22 characters. Never infer security bits from encoded character count without knowing the encoding. Base64 `=` padding characters are padding, **not bytes of the HMAC**.

## 3. Which algorithm determines tag size?

Each HMAC algorithm yields an output length matching its hash function:

| Algorithm | Full tag | Example hex length |
| --- | --- | ---: |
| HMAC-SHA-256 | 32 bytes / 256 bits | 64 chars |
| HMAC-SHA-384 | 48 bytes / 384 bits | 96 chars |
| HMAC-SHA-512 | 64 bytes / 512 bits | 128 chars |

The name `HmacSHA256` in Java selects the algorithm that computes the **full MAC**, yet does not dictate whether the protocol sends all 32 bytes or truncates to 16 bytes. If an application chooses to transmit 16 bytes, **both sides must record that exact rule in the contract**.

You cannot automatically conclude "SHA-512 is always more secure than SHA-256" from tag length alone. Practical security also depends on secret entropy, implementation, chosen algorithm, structure of the signed message, attempt limits, and the threat model.

### 3.1. Full-length tag

With HMAC-SHA-256, the full tag is 32 bytes:

```text
HMAC-SHA256(secret, message) → 32 bytes
SendTag = fullTag[0..31]    → 32 bytes
```

This is the simple default when the protocol has no strict size constraints: fewer parameters, straightforward test vectors, and fewer byte-vs.-character confusions.

### 3.2. Truncated tag

A contract may specify taking the **first 16 bytes** of the HMAC-SHA-256 output:

```text
fullTag = HMAC-SHA256(secret, canonicalRequestBytes)  // 32 bytes
sendTag = first 16 bytes of fullTag                    // 16 bytes
header = Base64(sendTag)                               // 24 characters
```

**Correct order:** compute the full HMAC → truncate the **tag bytes** to a fixed byte count → encode as Base64 or hex. Never slice 16 characters of a Base64 string or 16 hex characters and call it a "16-byte tag": 16 hex characters represent only 8 bytes, and slicing Base64 can corrupt the encoding.

If a protocol chooses another slice (e.g., the first 20 bytes), that is a **different contract** and must be explicitly published. Never allow the sender to choose tag length dynamically per request.

## 4. How does tag length affect forgery resistance?

Assume an adversary **does not know the secret**, HMAC is used properly, and a `t`-bit tag behaves nearly randomly to the adversary. If they try guessing a new tag for a message without a previously issued valid signature, the success probability of **one independent guess** is approximately:

```text
P(one forgery guess succeeds) ≈ 1 / 2^t
P(success within q guesses)  ≲ q / 2^t
```

The `≲` symbol indicates an **approximate bound under an idealized model** when `q` is much smaller than `2^t`. This is not an absolute guarantee for every HMAC deployment: weak secrets, leaked secrets, incomplete canonical request designs, verification bugs, or replaying validly signed requests can compromise the system without guessing tags.

| Tag | Approximate success probability per guess | Practical assessment |
| --- | --- | --- |
| 64 bits | `2^-64` ≈ 5.4 × 10⁻²⁰ | Smaller margin under high attempt volumes; unsuitable as a default for sensitive APIs |
| 96 bits | `2^-96` ≈ 1.3 × 10⁻²⁹ | Much larger than 64 bits, yet requires explicit policy |
| 128 bits | `2^-128` ≈ 2.9 × 10⁻³⁹ | Strong protection for many application auth designs while underlying assumptions hold |
| 256 bits | `2^-256` ≈ 8.6 × 10⁻⁷⁸ | Full HMAC-SHA-256 tag, avoiding bit loss from truncation |

Illustrative example: if an attacker is allowed up to **one billion (`10^9`) forged tag attempts**, the approximate bound for a 64-bit tag is roughly `5.4 × 10^-11`, compared to roughly `2.9 × 10^-30` for a 128-bit tag. These numbers illustrate **direct MAC guessing** only; they do not represent overall system compromise probability.

### 4.1. Distinguishing tag forgery from collision finding

Any two messages can collide in tag value; for a random `t`-bit output, **finding a colliding pair** typically follows a birthday bound around `2^(t/2)` trials. However, an adversary attacking HTTP request authentication aims to produce an **arbitrary request accepted by the server** without knowing the secret. Do not directly apply the birthday formula to claim a 128-bit HMAC tag provides only 64-bit security against ordinary online forgery.

No matter how long the tag is, a copy of a request that already has a **valid HMAC** can still be replayed. Replay protection is the job of signed timestamps, signed nonces, and server-side anti-replay storage; **never use a longer tag as a substitute for nonces**.

## 5. Which tag length should you choose for HTTP request authentication?

A straightforward policy for HMAC-SHA-256:

1. **Prefer the full 32 bytes** unless specific transport constraints apply. It is easy to understand and minimizes negotiable parameters.
2. **16 bytes / 128 bits** is a truncation option with a strong margin for many problems when saving tag size genuinely matters and the threat model permits.
3. Do not pick an overly short tag merely to shave a few bytes. Specifically avoid **8 bytes / 64 bits** as a default for sensitive transactional APIs or systems allowing many signature attempts.
4. Publish **one mandatory length per contract version**, along with algorithm and encoding. Never arbitrarily accept any tag from 8 to 32 bytes.
5. Combine with rate limiting, anomaly detection, secret protection, timestamps/nonces, idempotency, and access control; tag length is only one layer of defense.

**Example version policy:**

```text
Signing contract: HMAC-SHA256-V1
MAC algorithm:    HMAC-SHA-256
MAC output:       32 bytes
Sent tag:         first 16 bytes of MAC output
Header encoding:  standard Base64 with padding
Expected length:  exactly 16 decoded bytes (24 Base64 characters)
```

Another version might choose the full 32-byte tag. In that case, deploy it as an **explicit protocol version** rather than letting the server "guess" from the client's signature length.

## 6. Defining tag length in the canonical request contract

HMAC authenticates the **exact signed data**. For example, a payment request:

```http
POST /v1/payments?merchantId=m-42 HTTP/1.1
Host: payments.example.test
Content-Type: application/json
X-Client-Id: client-42
X-Key-Id: key-2026-11
X-Timestamp: 1795856400
X-Nonce: x9vgWv4UOMjVz2UZAxNZhw
X-Signature: <base64-of-16-byte-tag>

{"orderId":"O-42","amount":250000,"currency":"VND"}
```

The illustrative signing contract uses the following lines, joined by LF (no trailing LF), then UTF-8 encoded:

```text
HMAC-SHA256-V1
POST
/v1/payments
merchantId=m-42
content-type:application/json
x-client-id:client-42
x-key-id:key-2026-11
x-timestamp:1795856400
x-nonce:x9vgWv4UOMjVz2UZAxNZhw
<lowercase-hex-sha256-of-raw-body-bytes>
```

Strings in `<...>` are placeholders; the timestamp is a static example. The signature value must not be inserted into the canonical request itself, as that creates a *circular dependency*. The server must **compute the body hash itself from the received bytes**; it cannot trust a body-hash header merely because an external sender supplied it.

In this contract, client and server must also define how to extract **public path/query**, percent-encoding rules, duplicate query handling, and header handling. If a gateway alters the path, query, or body between signing and verification, HMAC fails even when the tag is properly 16 bytes long. Investigating a bad signature must check both **canonical bytes** and **tag policy**.

### 6.1. Where should tag length configuration live?

Ideally, tag length is fixed **in server configuration by protocol version**, clearly linked to the client or `keyId` and active policy. Never let an arbitrary client-supplied header like `X-Mac-Length: 8` downgrade validation without blocking it by policy.

If multiple versions are supported during migration, the server must allowlist active versions per client; the version and parameters influencing key/algorithm selection should be **bound into the signed message** or into immutable server verification context. Never try lengths sequentially looking for one that "seems to match."

## 7. Java implementation: generating a fixed 16-byte tag

The following example uses Java 17+ and `javax.crypto.Mac` to compute HMAC-SHA-256. The code **handles only MAC/tag operations**, so the caller is responsible for building the proper canonical request, protecting the secret, checking timestamp/nonce, selecting `keyId`, and enforcing authorization.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Base64;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacTag128 {
    private static final int TAG_BYTES = 16; // 128-bit tag
    private static final int B64_CHARS = 24; // 16 bytes -> 24 chars, with "=="

    private HmacTag128() {}

    private static byte[] fullMac(byte[] secret, byte[] canonicalBytes)
            throws GeneralSecurityException {
        Objects.requireNonNull(secret, "secret");
        Objects.requireNonNull(canonicalBytes, "canonicalBytes");

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonicalBytes); // exactly 32 bytes
    }

    public static String sign(byte[] secret, String canonicalRequest)
            throws GeneralSecurityException {
        byte[] canonicalBytes =
                canonicalRequest.getBytes(StandardCharsets.UTF_8);
        byte[] fullTag = fullMac(secret, canonicalBytes);
        byte[] sentTag = Arrays.copyOf(fullTag, TAG_BYTES);
        return Base64.getEncoder().encodeToString(sentTag);
    }

    public static boolean verify(byte[] secret,
                                 String canonicalRequest,
                                 String suppliedSignature)
            throws GeneralSecurityException {
        // Reject other tag sizes before comparing any MAC bytes.
        if (suppliedSignature == null
                || suppliedSignature.length() != B64_CHARS) {
            return false;
        }

        final byte[] suppliedTag;
        try {
            suppliedTag = Base64.getDecoder().decode(suppliedSignature);
        } catch (IllegalArgumentException invalidBase64) {
            return false;
        }

        if (suppliedTag.length != TAG_BYTES) {
            return false;
        }

        // Reject alternative text representations of the same bytes.
        // This checks public encoding syntax, not a secret MAC value.
        if (!Base64.getEncoder().encodeToString(suppliedTag)
                .equals(suppliedSignature)) {
            return false;
        }

        byte[] canonicalBytes =
                canonicalRequest.getBytes(StandardCharsets.UTF_8);
        byte[] fullTag = fullMac(secret, canonicalBytes);
        byte[] expectedTag = Arrays.copyOf(fullTag, TAG_BYTES);

        // Compare MAC bytes without exposing where the values differ.
        return MessageDigest.isEqual(expectedTag, suppliedTag);
    }
}
```

Usage:

```java
// secretBytes: high-entropy secret key retrieved from a secret manager;
// canonical: request representation constructed per signing contract.
String transmitted = HmacTag128.sign(secretBytes, canonical);
boolean valid = HmacTag128.verify(secretBytes, canonical, transmitted);
```

The sample invocation uses variables supplied by the application. **Never put production secrets in examples, source code, or logs.** In real applications, use high-entropy random secrets and manage key lifecycles by `clientId`/`keyId`.

Key observations:

- `Mac.doFinal()` always generates 32 bytes for `HmacSHA256`. Truncating to 16 bytes is a **protocol decision**, performed after computing the MAC.
- `verify` enforces exact **24 standard Base64 characters** and **16 decoded bytes**, preventing inputs from altering verification length.
- `MessageDigest.isEqual` is used for byte-level MAC comparison. Early rejection on **public** lengths and encodings is appropriate; do not use `String.equals` to directly compare secret MAC strings.
- `String.getBytes(UTF_8)` is compatible only if both sides genuinely have the same canonical string. When the canonical request is defined at the byte level, pass `byte[]` directly to the signing function to avoid erroneous re-encoding.
- When using full 32-byte tags, **update** `TAG_BYTES`, expected Base64 character count (44), and protocol version **in lockstep**; never let a single verifier automatically accept arbitrary lengths simultaneously.

### 7.1. Security flaw: trusting a sender-determined length

Never write a verifier like this:

```java
// WRONG: comparison length is controlled by untrusted input.
byte[] received = Base64.getDecoder().decode(headerSignature);
byte[] fullExpected = computeFullHmac(secret, canonicalBytes);
byte[] expected = Arrays.copyOf(fullExpected, received.length);
return MessageDigest.isEqual(expected, received);
```

This is **faulty illustrative code**, not a standalone function. If an attacker sends an empty array, both compared arrays have length 0 and the check can return `true`. Even if empty input is blocked separately, a 1-byte tag drops forgery difficulty to roughly 1/256 per guess.

**Right approach:** the server determines `TAG_BYTES` from trusted configuration; reject any other length prior to comparison. Slice **exactly the fixed byte count** from the full MAC.

### 7.2. Formatting flaw: slicing the Base64 string

```java
// WRONG: slicing a Base64 string is not equivalent to slicing 16 MAC bytes.
String fullBase64 = Base64.getEncoder().encodeToString(fullMacBytes);
String badTag = fullBase64.substring(0, 16);
```

The server decoder may decode a different byte sequence or reject invalid formatting; more importantly, the number of verified bytes is not the **16 bytes** intended by the contract. Always truncate `byte[]` before encoding.

## 8. Test vectors and tag-length test suite

A **test vector** helps catch algorithm, truncation, encoding, or byte-ordering bugs. Common HMAC-SHA-256 test example (using a dummy key strictly for learning):

```text
Key (hex):  0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b
Data (UTF-8): "Hi There"

HMAC-SHA256 full (hex):
b0344c61d8db38535ca8afceaf0bf12b
881dc200c9833da726e9376c2e32cff7

First 16 bytes (hex):
b0344c61d8db38535ca8afceaf0bf12b
```

This is a **technical test vector**, not a key strong enough for production use. Concatenate the two full-hex lines into a single 64-character string; the truncated value takes only the **first 16 bytes**, i.e., the first 32 hex characters. The Java `HmacTag128` code can use this data to compare outputs after Base64-decoding back to bytes.

| Test case | Scenario | Expected result |
| --- | --- | --- |
| Valid HMAC, 16-byte tag | Same secret, canonical bytes, standard padded Base64 | Verification succeeds |
| HMAC off by 1 bit | Flip one bit in decoded signature | Rejected |
| Empty signature | Missing header or empty string | Rejected |
| 8- or 15-byte tag | Send Base64 of a shorter tag | Rejected for wrong length |
| 17- or 32-byte tag | Send Base64 of a longer tag | Rejected if contract specifies 16 bytes |
| Invalid Base64 syntax | Contains characters outside specified encoding | Rejected |
| Unpadded Base64URL | Send 22 chars when contract requires standard Base64 | Rejected |
| MAC computed on different body | Change one payload byte after signing | Rejected |
| Method/URI/header altered | Keep old tag while altering data covered by contract | Rejected |
| Timestamp outside window | HMAC still valid yet request too old | Rejected per time policy |
| Reused nonce | Replay valid signed request verbatim | Replay blocked |
| Different version/key | Use key/version no longer accepted | Rejected |
| Through gateway | Gateway rewrites URI or alters signed body bytes | Detects canonical request mismatch or verifies at agreed boundary |
| Authenticated client lacking permission | Valid tag/nonce, merchant does not belong to client | Authorization layer rejects |

Run both **positive and negative tests** across sender and verifier, plus integration tests through the real proxy/gateway environment. Do not merely let your signing function verify its own output: both sides could share the same canonicalization bug and still appear "valid." Independent testing with standard vectors exposes discrepancies faster.

## 9. Tag length and replay protection are separate problems

Suppose a client signs a payment request with a full **256-bit** tag. If an attacker captures that **exact valid request**, they do not need to guess any of the 256 bits: they can simply replay the already-generated signature.

A secure design requires:

1. Include timestamp, nonce, method, public URI, and business-affecting fields in the **canonical request** per signing contract.
2. Server validates the timestamp within the allowed window.
3. Server verifies the **exact tag length** and HMAC value.
4. **Only after the HMAC validates**, server atomically records the nonce (*insert-if-absent*) in a shared store, retaining it until the request can no longer be accepted by timestamp.
5. Server checks **authorization** by client, scope, and merchant/resource.
6. System maintains a business **idempotency key** when commands have side effects and require safe retries.

This sequence clarifies roles: **tag length** resists forgery guessing, **timestamp/nonce** blocks replay, **authorization** blocks unauthorized actions, and **idempotency** prevents duplicate business effects from valid fresh requests.

## 10. Tag length during key rotation and protocol upgrades

**Key rotation** changes the secret used to compute the MAC, without necessarily changing tag length. When a sender transitions from `key-A` to `key-B` and both keys use the same `HMAC-SHA256-V1`, the tag remains 16 bytes if that is what the contract version mandates.

When upgrading from **16 bytes to 32 bytes**:

- Publish a new contract version with explicitly specified algorithm, canonicalization, encoding, and tag length, e.g., `HMAC-SHA256-V2`.
- Allow specific clients to use only currently active versions; never downgrade tag length upon signature failure or at the suggestion of an untrusted header.
- Sender selects the right **key ID and contract version** and generates the matching tag size; verifier determines permitted versions from configuration and bound metadata.
- During migration, track error rates caused by wrong versions/keys without logging secrets or full signatures.
- Upon retiring the old version, the server **genuinely rejects** tags in the old format; never keep an indefinite fallback.

If a secret is leaked, an attacker can compute valid MACs of any tag length the protocol permits. **Increasing from 16 to 32 bytes does not fix a leaked secret**: you must revoke the key, issue a new one, and audit access permissions.

## 11. Differences between tag length, URL/headers, and gateways

Tags are usually placed in a header like `X-Signature`, and sometimes in webhook callback query strings or body fields. Shortening 32 bytes to 16 bytes saves only **16 raw tag bytes**, shrinking standard Base64 from 44 to 24 characters.

That difference can occasionally matter for tightly size-constrained protocols or billions of requests, yet for typical HTTP APIs, the savings of a couple dozen characters is usually outweighed by implementation bug risk or having to maintain multiple versions in parallel.

Checks needed around proxies/gateways:

- Does the proxy preserve the **signature value** untouched? Are headers duplicated, folded, or truncated in transit?
- Does any processor auto-convert standard Base64 to Base64URL, strip padding, or alter `+`/`/` characters?
- Does the client sign a public path while the verifier rebuilds an internal path, breaking the canonical request?
- Does the body get re-encoded, decompressed, or re-serialized before the verification point?
- Does the server let the client dynamically alter tag length, algorithm, or version via an unbound header?

**Having the right length is not enough for a valid signature.** When troubleshooting failures, separate tag-format errors, wrong secret/keyId errors, canonical-request errors, and timestamp/nonce errors.

## 12. Practice exercises

Design a Java client → API gateway → payment backend integration. The contract mandates HMAC-SHA-256, tag passed in `X-Signature` as standard Base64, fixed length **16 bytes**.

**Exercise A — Length analysis:** Determine the tag's bit count, hex character count, and Base64 character count; if a client sends 64 hex characters, does it match the 16-byte tag contract?

**Exercise B — Safe verification:** The verifier Base64-decodes to `byte[]`. Should it slice `expectedMac[0..supplied.length-1]` for comparison? What happens if the sender passes an empty or 1-byte tag?

**Exercise C — Replay:** A request with a valid 256-bit tag is captured from internal logs and re-sent before the timestamp expires. Does a 256-bit tag stop it? What state must the server add?

**Exercise D — Upgrade:** Client A has migrated to V2 32-byte tags, while Client B is still on V1 16-byte tags. What mechanism should the server use to choose the accepted version? Should it try a shorter tag automatically if V2 verification fails?

**Exercise E — HTTP gateway:** Client signs `POST /api/payments`; gateway rewrites to `POST /internal/payments`. If signature verification fails, which layers should you inspect before concluding a 16-byte tag is too short?

### Suggested answers

- **A:** 16 bytes = 128 bits, 32 hex chars, and 24 standard padded Base64 chars. A 64-char hex string represents 32 bytes, violating the contract.
- **B:** No. The server must fix 16 bytes rather than letting an adversary pick the length. Checking for empty/1-byte inputs is mandatory.
- **C:** No. Replay reuses a valid tag without guessing. You need signed timestamps and nonces, stored atomically with an appropriate TTL.
- **D:** Use trusted server configuration and allowed protocol versions per client/key; never silently fall back when verification fails.
- **E:** Compare canonical URI before/after gateway, signed headers, body bytes, key ID, algorithm version, and signature encoding. Tag length is only one of many possibilities.

## 13. Principles to remember

**Tag length is part of the authentication protocol, not an external parameter freely adjusted at will.** With HMAC-SHA-256, the full tag is 32 bytes; if truncating to 16 bytes, take the **first 16 bytes of the raw MAC** before encoding. Sender and verifier must agree on the exact algorithm, byte count, and encoding, and the server must reject any invalid length.

Using a strong tag does not replace shared-secret management, consistent canonical requests, anti-replay timestamps/nonces, key rotation, gateway testing, or authorization checks. A sound design maintains all of those layers: **valid signature, sufficient tag length, fresh request, authorized client, and non-duplicated business execution**.
