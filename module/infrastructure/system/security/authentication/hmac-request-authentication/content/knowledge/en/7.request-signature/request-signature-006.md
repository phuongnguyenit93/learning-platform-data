# Signature Length: Signature Length in HMAC Request Authentication

When designing HMAC HTTP request authentication, many APIs place the authentication code in a header named `X-Signature` or `Authorization`. The word **signature** in this context usually refers to an **HMAC tag** (a symmetric authentication code), not an asymmetric digital signature such as RSA or Ed25519. Tag length affects an attacker's ability to guess a valid value; however, you must distinguish **number of MAC bytes**, **number of characters representing the MAC**, and **number of secret key bytes**.

This lesson belongs to the **Request signature** chapter in the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module. The focus is selecting, encoding, and verifying a consistent **signature length** for a signing contract over a canonical HTTP request containing method, URI, headers, or body. For practical deployment, the lesson also connects signature length to key rotation, replay protection using timestamp/nonce, proxies/gateways, and separating authentication from authorization.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain that HMAC-SHA256 produces a **32-byte tag** and why the same tag can be represented as **64 hex characters**, **44 padded standard Base64 characters**, or **43 unpadded Base64URL characters**.
2. Distinguish the lengths of secrets, digests, HMAC tags, and nonces; never confuse encoded string length with cryptographic strength.
3. Evaluate truncating a tag to a fixed length, understand tag-guessing probabilities, and explain why arbitrary client-declared lengths must not be accepted.
4. Write a Java 17 client/verifier that generates and verifies exact HMAC-SHA256 length, rejects malformed tags, and uses appropriate byte comparison.
5. Build tests for padding characters, prefixes, key rotation, canonical requests, replay, and gateway transformations.

## 2. Which Data's Length Is Signature Length?

For HMAC-SHA256:

~~~text
canonicalBytes = UTF8(canonicalRequest)
tagBytes       = HMAC_SHA256(sharedSecretBytes, canonicalBytes)
                 └── 32 bytes = 256 bits

signatureHeader = Base64(tagBytes)
                  └── 44 ASCII characters if using padded standard Base64
~~~

**`tagBytes` is the cryptographic output.** Base64 and hex are merely byte representations in HTTP headers. Encoding adds no entropy, does not make the MAC stronger, and loses no bits when encoding the entire tag.

| MAC algorithm | Full tag length | Lowercase hex | Standard Base64 with padding | Base64URL without padding |
| --- | ---: | ---: | ---: | ---: |
| HMAC-SHA256 | **32 bytes = 256 bits** | 64 chars | **44 chars** (typically ends with `=`) | **43 chars** |
| HMAC-SHA384 | 48 bytes = 384 bits | 96 chars | 64 chars (no padding needed) | 64 chars |
| HMAC-SHA512 | 64 bytes = 512 bits | 128 chars | 88 chars (typically ends with `==`) | 86 chars |

These lengths assume encoding the full tag without adding prefixes like `sha256=`, quotes, or whitespace. If an API sends `sha256=<base64>`, total header value length is **greater than** the Base64 character count, while the number of MAC bits stays unchanged.

### Base64 length formula

For an input of `n` bytes:

~~~text
Padded standard Base64: length = 4 × ceil(n / 3)

32 bytes -> 4 × ceil(32 / 3) = 44 chars
16 bytes -> 4 × ceil(16 / 3) = 24 chars
 8 bytes -> 4 × ceil(8 / 3)  = 12 chars
~~~

Base64URL uses a different alphabet (`-` and `_` instead of `+` and `/`); the **unpadded** variant can be shorter. In Java, `Base64.getEncoder()` differs from `Base64.getUrlEncoder().withoutPadding()`. Client and verifier must agree on **one** format and padding rule per the signing contract; never auto-accept all variants just for "compatibility."

**Do not confuse:**

- **Secret length:** number of key bytes shared by client and verifier; 32 CSPRNG-generated random bytes is a pragmatic choice for new HMAC-SHA256 deployments. This is **key length**, not signature length.
- **Body digest length:** SHA-256(body bytes) is also 32 bytes; however, this is an **unkeyed hash** that anyone with the body can compute. The body digest is typically placed inside the canonical request to be protected by HMAC.
- **Nonce length:** 16 random bytes (128 bits) can be generated and represented as 32 hex chars to prevent replay when stored by the server. This is **nonce length**, not HMAC tag bit length.
- **Signature length:** number of HMAC tag bytes sent by the client and accepted by the server, fixed by the signing contract.

## 3. Full Tag vs. Truncated Tag

**Full tag:** uses all 32 bytes of HMAC-SHA256. This is the simple default for most new HTTP APIs; it introduces no truncation rules and offers little downside compared to saving a few dozen header bytes.

**Truncated tag:** takes the exact **first `t` bytes** of the full tag for transmission, with `t` predefined in the contract:

~~~text
fullTag = HMAC_SHA256(secret, canonicalBytes)   // 32 bytes
tag16   = first 16 bytes of fullTag             // 16 bytes = 128 bits

client:    X-Signature = Base64(tag16)
verifier:  expected = first 16 bytes of HMAC_SHA256(secret, canonicalBytes)
           accept only if supplied.length == 16 and MAC matches
~~~

This is merely an **example contract with intentional truncation**. It is not because `Mac.doFinal()` natively returns 16 bytes. If a service selects a full 32-byte tag, a 16-byte tag **must be rejected**, even if it matches the first 16 bytes of the server's computed tag.

| Tag policy | Bit count | Padded standard Base64 chars | Assessment |
| --- | ---: | ---: | --- |
| Full HMAC-SHA256 | **256** | **44** | Should be the default for new APIs. |
| Truncated to 16 bytes | 128 | 24 | Acceptable when the protocol is fixed and attempt counts and key lifetime have been evaluated. |
| Truncated to 8 bytes | 64 | 12 | Should not be a default choice for public endpoints or long-lived protection. |
| Truncated to 4 bytes | 32 | 8 | Very weak against repeated guessing; unsuitable for request authentication. |
| Client-chosen byte count | Variable | Variable | **Dangerous:** opens downgrade opportunities and prefix comparison bugs. |

Never automatically "truncate to match the tag length sent by the client":

~~~java
// WRONG: adversary can send the first 1-2 matching bytes of the MAC.
byte[] expected = computeHmac(secret, canonicalBytes);
byte[] prefix = Arrays.copyOf(expected, supplied.length);
return MessageDigest.isEqual(prefix, supplied);
~~~

Some languages provide prefix comparison functions or `startsWith`; using them to verify a MAC is likewise wrong. If tag length drops to one byte, an attacker needs very few guesses. The verifier must **check exact length first** and compare solely against the exact byte count specified by **server policy**.

## 4. Tag Length and Signature Guessing Probability

Suppose an adversary **does not know the secret**, sends an independent random guess each time, and the verifier returns an outcome. For a `t`-bit tag, the probability of guessing right in one attempt is roughly `1 / 2^t` in an ideal model. With `q` attempts where `q` is much smaller than `2^t`:

\[
P(\text{at least one successful guess}) \approx \frac{q}{2^t}
\]

Example with **one million attempts** (for quantification only, not a recommended rate limit):

| Tag length | Approximate probability for \(q=10^6\) | Significance |
| --- | ---: | --- |
| 32 bits | \(2{,}33 \times 10^{-4}\) | Cannot be considered secure for APIs requiring authentication. |
| 64 bits | \(5{,}42 \times 10^{-14}\) | Small in this example, yet less resilient against high attempt volumes, multiple keys, and long lifetimes. |
| 128 bits | \(2{,}94 \times 10^{-33}\) | Very small under the stated assumptions. |
| 256 bits | \(8{,}64 \times 10^{-72}\) | Very small against random guessing; not an assessment of the whole system. |

These calculations **describe only random tag-guessing attacks**, and cannot serve as an overall security guarantee. If the shared secret is weak or leaked, these numbers no longer apply. If the canonical request omits method/URI/tenant, an attacker can alter those fields **without guessing the tag**. If a validly signed request is replayed, the signature remains valid even with a 256-bit tag.

**Cryptographic note:** general collision resistance of SHA-256 is commonly cited around `2^128`, yet that **does not mean** an attacker can forge a full HMAC-SHA256 tag with probability `2^-128` per guess. Collision resistance of an unkeyed hash and unforgeability of a keyed MAC are distinct concepts. HMAC also depends on its construction, key, and threat model, so "effective strength" cannot be inferred from digest length alone.

**Limiting online attempts:** rate limits, quotas, monitoring, and key lifetime limits help reduce tag-guessing opportunities. They do not replace random keys or sufficiently long tags.

## 5. The Signing Contract Must Fix Signature Length

An illustrative contract for a payment API:

~~~text
HMAC-V1
alg:hmac-sha256
POST
/v1/payments?currency=VND&dryRun=true
audience:payments-api
x-client-id:partner-42
x-key-id:key-2026-11
x-timestamp:<epoch-seconds>
x-nonce:<32-lowercase-hex-characters>
content-type:application/json
x-content-sha256:<64-lowercase-hex-characters>
~~~

Lines are joined with **LF (byte 0A)**, **with no trailing LF**, then UTF-8 encoded. `X-Content-SHA256` is the lowercase hex of SHA-256 over the exact **body bytes sent**, and that hash field is protected by HMAC. Method, raw path/raw query, audience, client/key ID, timestamp, nonce, and Content-Type are all security-relevant and must match on both sides.

The contract decides:

1. **Algorithm:** `HmacSHA256`, no fallback to `HmacSHA1`/MD5 or an arbitrary request-declared algorithm.
2. **Tag byte count:** 32 (full tag). If using another contract version with truncation, publish **first 16 bytes** explicitly and reject variable lengths.
3. **Wire encoding:** e.g. **standard Base64 with padding**, so 32 bytes must be encoded as 44 canonical Base64 characters.
4. **Header carrying the tag:** e.g. `X-Signature` with **exactly one value**; reject missing, duplicate, ambiguous, or malformed headers. Decode Base64 to bytes before comparing.
5. **Key selection:** look up keys strictly by provisioned (client ID, key ID) and server policy; the key must bind algorithm, tag bytes, audience, and validity window.
6. **Canonical input:** verifier **constructs it independently** from the request actually received at a trusted boundary in the defined order/encoding; never trust a client-sent canonical string.

Do not let clients send `X-Signature-Length: 8` and have the verifier swap a full-tag policy for 8 bytes. If a contract supports multiple versions, each version and key record must have a **fixed tag length checked prior to processing**, plus a deprecation process for old versions.

### Does signature length appear in the canonical request?

If **the entire contract has a fixed version** (`HMAC-V1` is always `HmacSHA256`, full 32 bytes, standard Base64), tag length is already bound indirectly by the version and verifier policy. No mutable `signature-length` field is needed.

If a protocol genuinely permits multiple tag lengths, selection must be **non-downgradeable**: tie the tag policy to the server-configured key ID/algorithm and version, and if a negotiation field exists, that field must also lie inside the authenticated data. Never use an unauthenticated client-declared value to freely lower length before verification.

## 6. Java 17: Signing, Encoding, and Enforcing Exact Length

The snippet below focuses on MAC computation/verification using the **RFC 4231 test case 1** test vector: a 20-byte key of `0x0b` and ASCII message `Hi There`. This is a **public test key**, not for use as a real secret.

The example implements two **distinct** policies: full 32-byte and truncated 16-byte. A verifier configured for full tag rejects 16 bytes, even when the prefix matches. This illustrates both Base64 encoding and policy-locked length enforcement.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacSignatureLengthExample {
    private static final String ALGORITHM = "HmacSHA256";
    private static final int FULL_TAG_BYTES = 32;
    private static final int SHORT_TAG_BYTES = 16;

    static byte[] hmacSha256(byte[] secret, byte[] message)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(secret, ALGORITHM));
        return mac.doFinal(message);
    }

    // Server policy sets tagBytes to 32 or 16 per contract.
    static String sign(byte[] secret, byte[] canonicalBytes, int tagBytes)
            throws GeneralSecurityException {
        if (tagBytes != FULL_TAG_BYTES && tagBytes != SHORT_TAG_BYTES) {
            throw new IllegalArgumentException("Invalid tag policy");
        }
        byte[] full = hmacSha256(secret, canonicalBytes);
        byte[] toSend = Arrays.copyOf(full, tagBytes);
        return Base64.getEncoder().encodeToString(toSend);
    }

    // Use expectedTagBytes from server config only, NEVER from the request.
    static boolean verify(byte[] secret, byte[] canonicalBytes,
            String encodedSignature, int expectedTagBytes)
            throws GeneralSecurityException {
        if (expectedTagBytes != FULL_TAG_BYTES &&
            expectedTagBytes != SHORT_TAG_BYTES) {
            return false;
        }
        if (encodedSignature == null) {
            return false;
        }

        final byte[] supplied;
        try {
            supplied = Base64.getDecoder().decode(encodedSignature);
        } catch (IllegalArgumentException invalidBase64) {
            return false;
        }
        if (supplied.length != expectedTagBytes) {
            return false; // Disallow forgery via overly short prefix.
        }

        // If contract mandates canonical padded standard Base64, verify
        // representation by re-encoding. This checks public text syntax,
        // not secret MAC values.
        String canonicalBase64 = Base64.getEncoder().encodeToString(supplied);
        if (!canonicalBase64.equals(encodedSignature)) {
            return false;
        }

        byte[] expectedFull = hmacSha256(secret, canonicalBytes);
        byte[] expected = Arrays.copyOf(expectedFull, expectedTagBytes);
        return MessageDigest.isEqual(expected, supplied);
    }

    public static void main(String[] args) throws Exception {
        byte[] testKey = new byte[20];
        Arrays.fill(testKey, (byte) 0x0b);
        byte[] message = "Hi There".getBytes(StandardCharsets.US_ASCII);

        byte[] full = hmacSha256(testKey, message);
        String expectedHex = "b0344c61d8db38535ca8afceaf0bf12b"
            + "881dc200c9833da726e9376c2e32cff7";
        if (!expectedHex.equals(HexFormat.of().formatHex(full))) {
            throw new AssertionError("RFC 4231 test vector mismatch");
        }

        String fullSignature = sign(testKey, message, FULL_TAG_BYTES);
        String shortSignature = sign(testKey, message, SHORT_TAG_BYTES);

        if (fullSignature.length() != 44 ||
            shortSignature.length() != 24) {
            throw new AssertionError("Incorrect Base64 length");
        }
        if (!verify(testKey, message, fullSignature, FULL_TAG_BYTES)) {
            throw new AssertionError("Full tag must be valid");
        }
        if (!verify(testKey, message, shortSignature, SHORT_TAG_BYTES)) {
            throw new AssertionError("16-byte tag valid under its own policy");
        }
        if (verify(testKey, message, shortSignature, FULL_TAG_BYTES)) {
            throw new AssertionError("Full-tag verifier must reject prefix");
        }
        String changed = "Hi There!";
        if (verify(testKey, changed.getBytes(StandardCharsets.US_ASCII),
                fullSignature, FULL_TAG_BYTES)) {
            throw new AssertionError("Must not accept modified message");
        }
        if (verify(testKey, message, "not@base64!", FULL_TAG_BYTES)) {
            throw new AssertionError("Must not accept invalid Base64");
        }

        System.out.println("PASS: RFC 4231, encoding, tag length, tampering");
    }
}
~~~

**Explanation of key checks:**

- `Mac.getInstance("HmacSHA256")` and `SecretKeySpec` compute keyed HMAC; `doFinal` returns **32 bytes**.
- `Arrays.copyOf(full, 16)` performs truncation **strictly by policy**; if a service deploys full tags, remove the short-tag option from production code.
- `Base64.getDecoder().decode` converts the signature back to bytes to check actual byte count. Checking `encodedSignature.length() == 44` **alone** is insufficient, because a 44-character string can have invalid characters or non-canonical representation.
- The **re-encode** check demonstrates enforcing canonical padded standard Base64. If a contract selects Base64URL, swap encoder, decoder, and length rule together.
- `MessageDigest.isEqual` compares MAC bytes in relatively constant time; checking length before comparing is appropriate because tag length is **not a secret**, but public policy.
- The 20 `0x0b` bytes of the RFC test vector **do not** represent production secret entropy requirements; new systems should use sufficiently random secrets managed in a key store, e.g. 32 bytes from a CSPRNG.

This code focuses on tag-length verification; a real HTTP verifier must also parse requests, build canonical inputs, check timestamp/nonce, validate key scope, enforce anti-replay, and authorize. Never take `expectedTagBytes` directly from a caller-supplied header.

## 7. In Real HTTP Requests: What Is Signed and Where?

Different values can be altered while a request travels through proxies/gateways:

~~~mermaid
flowchart LR
    A["Client prepares raw URI, signed headers, body bytes"] --> B["SHA-256(body bytes)"]
    B --> C["Canonical request bytes"]
    C --> D["HMAC-SHA256 with secret"]
    D --> E["32-byte tag -> Base64 -> X-Signature"]
    E --> F["Proxy / gateway"]
    F --> G["Verifier: build canonical and verify full tag"]
    G --> H["Timestamp + nonce, then authorization"]
~~~

The signing contract in Section 5 must be implemented accurately in **both client and verifier**. Common mistakes even with a 32-byte signature and secure secret:

| Symptom | Reason | Mitigation |
| --- | --- | --- |
| 44-char Base64 signature fails verification | Same length does not guarantee same contents; key/canonical bytes differ | Compare digest/body bytes, method, raw URI, headers, and key ID per contract. |
| Server expects hex while client sends Base64 | Two encodings of the same bytes confused | Lock wire encoding; reject malformed input instead of guessing. |
| Proxy reorders query or decodes `%2F` | Request target differs when building canonical input | Verify at the proper trust boundary, before rewrites, or protect original metadata. |
| Gateway adds or alters Content-Type/Content-Encoding | Signed header or body representation changed | Sign the final value per contract; disallow arbitrary transforms after signing. |
| Body re-serialized after signing | Body SHA-256 bytes changed | Serialize once; hash and send those exact bytes. |
| Client declares `signature-length=8` | Verifier lacks policy and may accept overly short prefix | Take tag length from server key/contract policy; ignore header. |
| Request has two `X-Signature` headers | Proxy/backend pick different values | Reject duplicate/ambiguous headers before verification. |
| Valid signature yet request is replayed | HMAC does not prevent replay by itself | Signed timestamp and nonce; shared atomic nonce store. |

If an attacker controls a proxy and sees plaintext, they can **read** the request and replay copies with valid signatures, even without the secret. HMAC neither encrypts content nor authenticates responses; **HTTPS to an appropriate trust point** remains necessary. Do not trust `X-Verified`, `X-Authenticated-User`, or `X-Original-URI` asserted by untrusted proxies. A gateway can forward a "verified" identity to the backend only over an authenticated internal channel with no bypass path.

## 8. Replay Protection, Key Rotation, and Authorization

### 8.1. A long tag does not replace anti-replay

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Proxy holding a copy
    participant V as Verifier
    participant N as Nonce store
    C->>P: Request + timestamp + nonce + 32-byte tag
    P->>V: Forward valid request
    V->>N: Atomic nonce claim
    N-->>V: Not yet seen
    V-->>P: Accept after verifying MAC
    P->>V: Replay exact request, tag still valid
    V->>N: Re-claim same nonce
    N-->>V: Already exists
    V-->>P: Reject replay
~~~

The server must validate timestamp within a policy window (e.g., ±300 seconds, **not a mandatory HMAC constant**), accept nonces only from requests with valid signatures, and **atomically claim the nonce** in a store shared across replicas. A random 128-bit CSPRNG nonce keeps accidental collisions negligible, yet does not replace server-side nonce recording.

For side-effecting transactions, a **re-signed** retry with a fresh timestamp/nonce can be a completely valid request that would still execute the business operation twice if the first response was lost. An **idempotency key** bound by the signature and handled cleanly in transaction logic is required.

### 8.2. Key rotation and tag policy

Attach policy to each **(client ID, key ID)** pair:

~~~text
clientId       = partner-42
keyId          = key-2026-11
algorithm      = HmacSHA256
signatureBytes = 32
encoding       = base64-standard-padded
audience       = payments-api
keyStatus      = ACTIVE
~~~

During rotation, provision a new secret and key ID over a secure channel; the verifier can permit both old and new keys during a defined transition window, then revoke the old key. Key ID and algorithm must be bound to service scope and validity lifetime. Never use a mismatched key ID to fall back across multiple algorithms or tag lengths. If a system is migrating from 16-byte truncated tags to full 32-byte tags, use **explicit version/key policies** and block clients from downgrading to 16 bytes outside the permitted window.

**Key length differs from tag length:** a 32-byte secret and a 32-byte tag can share the same byte size in HMAC-SHA256, yet play completely different roles. The secret must be protected; the tag is allowed to travel publicly on the wire. A fixed tag length does not prove the key has sufficient entropy, is kept safe, or has not expired.

### 8.3. Authentication does not automatically grant authorization

A valid signature only confirms that the request matches the shared secret and signed bytes. It **does not automatically allow** the client to read another client's invoices, alter tenants, or call admin endpoints. After HMAC verification, the backend must still enforce permissions by client identity, scope, action, tenant, and target resource. Even a 512-bit tag cannot replace this check.

## 9. Practicing Signature Length Testing

Use a test secret, construct deterministic canonical HTTP requests, and write a verifier that reconstructs canonical inputs at the trust boundary. Use fresh timestamp/nonce values for each independent test request; for replay tests specifically resend the exact old nonce. The table below describes expected outcomes.

| Test case | Input or action | Expected result |
| --- | --- | --- |
| Full HMAC-SHA256 length | 32-byte MAC | 64 hex chars; 44 padded standard Base64; 43 unpadded Base64URL. |
| Truncated 16-byte length | First 16 bytes of HMAC-SHA256 tag | 16 bytes; 32 hex; 24 standard Base64; valid only if policy permits. |
| RFC 4231 case 1 | 20-byte key `0x0b`, message "Hi There" | Full tag equals hex `b0344c61…2e32cff7`. |
| Full-tag policy | Send exact 32-byte tag | Evaluated by HMAC; outcome also depends on key/canonical input. |
| Prefix attack | Send first 1, 8, or 16 bytes of HMAC to a 32-byte verifier | **Rejected** for wrong length, even if prefix matches. |
| Non-canonical Base64 | Omit `=`, use Base64URL, or add non-alphabet chars | Rejected if contract mandates padded standard Base64. |
| Hex instead of Base64 | Send 64 hex chars in `X-Signature` | Rejected per chosen encoding. |
| Missing/duplicate signature header | Omit `X-Signature` or send two values | Rejected as non-compliant/ambiguous. |
| Alter method/path/query/body | Keep old tag after modifying signed data | Rejected by HMAC. |
| Swap key ID/algorithm | Send tag of key A while declaring key B or HMAC-SHA1 | Rejected due to key/algorithm policy mismatch. |
| Replay within timestamp window | Resend exact request, 32-byte tag still valid | Rejected by claimed nonce. |
| Proxy rewrite/HTTP/2 | Change raw path/query or switch protocol causing target re-interpretation | Verify and route share identical semantics per contract; reject ambiguous forms. |
| Authorization | Client signs validly yet accesses another tenant | Authentication PASS, authorization DENY. |

### Scenario exercises

**Exercise 1 — How long is it?** An API uses HMAC-SHA256, yet the docs say "44-byte signature." Is that the MAC length? Explain the 32-byte raw tag, 44 Base64 characters, and the 43-character unpadded Base64URL case.

**Exercise 2 — Valid prefix?** A verifier computes a full 32-byte HMAC-SHA256, then slices `expected` to the byte length sent by the client for comparison. Why can an attacker exploit this? Fix the design to accept **only** 32 bytes or **only** 16 bytes per server-determined protocol version.

**Exercise 3 — Saving bandwidth.** A team wants to save 20 header characters by truncating from 32 bytes to 16 bytes. What contract conditions, key management practices, attempt limits, and risk assessments are required? Why should 4 bytes never be chosen?

**Exercise 4 — Valid signature, wrong transaction.** The client signs the body without signing query `currency=VND`; a proxy changes it to `currency=USD`. Does tag length solve this vulnerability? Add the signed field and gateway verification point.

**Exercise 5 — Replay and rotation.** The server supports an old key with 16-byte tags and a new key with 32-byte tags. Design the mapping (client ID, key ID) → algorithm, tag bytes, audience, and validity window to prevent downgrade. What additional controls does replaying a 32-byte-tagged request require?

## 10. Implementation Checklist

- [ ] Signing contract explicitly defines **algorithm**, **tag byte count**, **Base64/hex and padding**, version, and canonical field order.
- [ ] For new APIs, consider **full 32-byte HMAC-SHA256** as default; never mistake Base64 character count for cryptographic length.
- [ ] Shorter tags are used only when **server policy explicitly fixes them** and risk is evaluated; never use client-declared length.
- [ ] Verifier Base64-decodes, checks **exact byte count**, validates contract encoding, and compares MAC bytes with an appropriate function.
- [ ] Secrets are generated with sufficient entropy and stored in a secret manager; key ID selects exact algorithm/tag policy/audience; rotation and revocation exist.
- [ ] Canonical request protects method, raw URI/query, business headers, and body hash/bytes with unified delimiter and charset rules.
- [ ] Place the verifier at a trusted boundary; test proxy rewrites, duplicate headers, HTTP/1.1↔HTTP/2, and body encodings.
- [ ] Timestamp and nonce are signed, checked by the server, and atomically recorded in a nonce store; idempotency protects side effects.
- [ ] HTTPS, rate limits, monitoring, and authorization are implemented separately; a long HMAC tag does not replace these controls.

**Key takeaway:** **Signature length** in HMAC is the bit/byte count of **the tag permitted by the server**, distinct from Base64/hex string length. Full HMAC-SHA256 is **32 bytes**, commonly encoded as **44 standard Base64 characters**. Tag truncation must be a fixed decision of the signing contract; a verifier must never compare a prefix sized by the caller. Signature length is only one piece of request security: strong keys, exact canonical requests, anti-replay, key management, and authorization are still essential.
