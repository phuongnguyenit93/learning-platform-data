# Hash functions in HMAC request authentication

A **hash function** takes data of arbitrary length and returns a fixed-length value, commonly called a **digest**. In HTTP request authentication with HMAC, cryptographic hash functions play two related yet **distinct** roles: creating a fingerprint for the body and serving as the internal building block of the **HMAC** algorithm using a shared secret to authenticate the canonical request.

This lesson belongs to the **HMAC** chapter of the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module. The goal goes beyond calling SHA-256 in Java to understanding precisely **which bytes are being hashed**, why a body digest is not yet a signature, how to sign the method/URI/headers/body by contract, as well as the implications of timestamps, nonces, key rotation, and proxies/gateways on the verification process.

## 1. Basic model of a cryptographic hash function

Let the hash function be denoted H:

~~~text
H: arbitrary-length byte[] -> fixed-length digest

messageBytes = UTF8("abc")
SHA256(messageBytes)
  = ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad
~~~

SHA-256 takes a byte sequence and produces a **256-bit = 32-byte** digest, commonly represented as **64 hexadecimal characters** or **44 Base64 characters** with padding. The hex/Base64 string is merely a **representation** of the same digest; it is not a new algorithm output. SHA-256 processes data in 512-bit (64-byte) blocks, yet the **processing block size** differs from the 256-bit **digest length**.

Key properties:

| Property | Practical meaning |
| --- | --- |
| Deterministic | The exact same input bytes and algorithm always yield the same digest. |
| Fixed-size output | Input may be bytes or gigabytes long; SHA-256 still returns 32 bytes. |
| Fast to compute forward | Large data can be hashed efficiently block by block; there is no need to hold all data in RAM just to compute SHA-256. |
| Preimage resistance | Given a digest, finding a message with that digest must be very hard for a well-designed cryptographic hash. |
| Second-preimage resistance | Given a known message, it is hard to find another message with the same digest. |
| Collision resistance | It is hard to find **any two** distinct messages with the same digest. |
| Avalanche effect | A small input change typically alters many bits of the digest; a new digest cannot be predicted merely by inspecting the old one. |

Because the number of possible messages is infinite while the digest has only 2^256 values, **collisions mathematically must exist**; security lies in finding a collision being sufficiently hard. Under an idealized generic attack model, collision complexity for a 256-bit hash is around 2^128 trials (birthday effect), and preimage search is around 2^256; this is an intuition about security level, not an absolute guarantee across every algorithm or adversary model.

A hash function **does not encrypt**, so there is no "decrypt hash" operation. Nor does it authenticate identity on its own: anyone possessing the body can compute its SHA-256. Therefore, an **unkeyed digest** is consistency-check data, not proof that a request came from a legitimate client.

### Byte and digest examples

~~~text
UTF-8 bytes of "abc":
61 62 63

SHA-256("abc"):
ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad

SHA-256(empty body, 0 bytes):
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
~~~

These two values are **test vectors** that can be recomputed in Java, not secrets. The digest of an empty body is the digest of a **0-byte array**, not an empty string substituting for the digest field in the canonical request.

## 2. Distinguishing hashes, checksums, encryption, and MACs

| Tool | Requires secret key? | Intended use | Authenticates sender? |
| --- | --- | --- | --- |
| CRC32, standard checksums | No | Detect accidental transmission errors | No. An adversary can recompute the checksum after altering data. |
| Unkeyed SHA-256 | No | Produce digests, verify content against an existing trusted value | No. Anyone can compute a new digest. |
| AES-GCM with secret key | Yes | Encrypt and authenticate data in AEAD mode | Provides integrity/authenticity for key holders while keeping plaintext confidential. |
| HMAC-SHA256 with shared secret | Yes | Verify integrity and a party able to use the secret | Yes, within key-management boundaries; **does not** encrypt content. |
| Digital signature like Ed25519 | Private key to sign, public key to verify | Asymmetric signature verification | Yes, under a public-key model, distinct from an HMAC shared secret. |

Do not use MD5 or SHA-1 as a **new hash function** for mechanisms requiring collision resistance; practical collision attacks exist against them. For HMAC in new systems, **HMAC-SHA256** is the common choice and is supported by Java libraries. User passwords require dedicated password-hashing algorithms such as Argon2id, scrypt, or PBKDF2 with appropriate parameters—**do not** use plain SHA-256 because SHA-256 is designed to run fast.

Another mistake is rolling a MAC with SHA256(secret || message) or SHA256(message || secret). Homegrown constructions can suffer from field-boundary ambiguity, length-extension attacks (for certain structures, notably `secret || message` with SHA-256), or lack the security analysis that HMAC has. Use **javax.crypto.Mac with HmacSHA256** rather than concatenating a key with a message and hashing.

## 3. Two hashing layers in the HTTP request signing flow

Suppose a client wants to send:

~~~http
POST /v1/payments?currency=VND&dryRun=true HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"orderId":"ord-123","amount":50000}
~~~

Correct flow per the illustrative signing contract:

~~~mermaid
flowchart TD
    A["Build HTTP method, raw URI, headers, and body bytes"] --> B["SHA-256(body bytes)"]
    B --> C["Encode digest as lowercase hex"]
    C --> D["Build canonical request: method, URI, signed headers, body digest"]
    D --> E["UTF-8(canonical request)"]
    E --> F["HMAC-SHA256 with shared secret"]
    F --> G["Base64 signature and attach header"]
    G --> H["Send the exact hashed/signed body bytes"]
    H --> I["Server rebuilds canonical, compares HMAC, and checks replay"]
~~~

Two distinct calculations:

~~~text
bodyHash  = lowercaseHex(SHA256(bodyBytes))
canonical = Canonicalize(method, requestTarget, signedHeaders, bodyHash)
signature = Base64(HMAC_SHA256(secretBytes, UTF8(canonical)))
~~~

**SHA-256(bodyBytes)** condenses the entire body down to 32 bytes for inclusion in the canonical request without embedding a large JSON payload directly into the signing string. **HMAC-SHA256** authenticates the entire canonical request, including the body hash, using the shared secret. This approach is a common **signing contract design**, not a requirement that every HMAC protocol must specifically use X-Content-SHA256. Another protocol might HMAC the body directly or use a different representation if client and server agree on it.

Suppose an attacker modifies the body and recomputes SHA-256; if the digest **is not inside the data protected by HMAC**, the server might accept the forged body/digest. When the digest is bound into the HMAC, an attacker without the secret cannot forge a valid signature for the new canonical request under HMAC's security assumptions.

Do not treat SHA-256(body) as a standalone authentication method, and do not assume signing only the body is enough. A request also has a **method, path, query, Content-Type, identity/audience, timestamp, and nonce**; if a business-relevant field is omitted from the canonical request, a proxy or attacker could alter it while keeping the body signature intact.

## 4. How does HMAC use a hash function?

HMAC is a **hash-based Message Authentication Code**, designed with two applications of a hash function along with a key transformed by inner and outer constants.

With H = SHA-256 and key K, the standard notation is:

~~~text
K' = NormalizeKey(K, blockSize=64 bytes)

HMAC(K, m) =
    H((K' XOR opad) || H((K' XOR ipad) || m))

ipad = byte 0x36 repeated across the entire 64-byte block
opad = byte 0x5c repeated across the entire 64-byte block
||   = byte concatenation, XOR = byte-wise XOR
~~~

If K is longer than the block size, the key normalization step hashes K first, then zero-pads to the block size; if K is shorter, it is zero-padded immediately. The HMAC-SHA256 output is also **32 bytes**, but it is **not** a plain SHA-256 of the message. HMAC uses a key and a two-layer structure to provide authenticity; it does not share the length-extension risk of naive `SHA256(secret || message)` concatenation.

There is no need to implement these steps yourself in a project. Java provides **HmacSHA256** via `javax.crypto.Mac`; the library handles key processing, ipad/opad, and hashing safely, reducing the risk of protocol errors.

The hash function inside HMAC remains a cryptographic primitive, but **HMAC's security cannot be reduced to "it is hard to find a SHA-256 collision"**. When evaluating a request authentication mechanism, you must also consider secret entropy, canonical format, which service a key applies to, replay protection, verification point, signature comparison, and implementation bugs.

## 5. Sample signing contract using a body digest

This example defines its own **HMAC-V1** contract, with a fixed scope for a payments API. It is **not a universal standard** guaranteed compatible with AWS, HTTP Message Signatures, or every API provider. Use this contract only when both client and server agree on it.

| Component | Specification in example | Why does it need protection? |
| --- | --- | --- |
| HMAC-V1 | Marker on the first line | Separates versions/domains when the format changes. |
| Method | POST, ASCII uppercase | Prevents changing GET/POST/DELETE while keeping the signature. |
| Request target | Raw path + raw query, preserving order and percent-encoding | Prevents altering the endpoint, account ID, or business-controlling query parameters. |
| Audience | payments-api | Prevents reusing the same signature against another target API if the verifier validates audience. |
| X-Client-Id | partner-42 | Identifies the client permitted to use the key. |
| X-Key-Id | key-2026-11 | Allows the verifier to select the right secret version. |
| X-Timestamp | Unix epoch seconds, decimal integer string | Bounds the acceptance window when checked by the server. |
| X-Nonce | 16 random bytes encoded in lowercase hex | Allows the server to detect replay if nonces are stored atomically. |
| Content-Type | application/json, exact value | Prevents altering how the body is interpreted. |
| X-Content-SHA256 | 64 lowercase hex chars of SHA-256(body bytes) | Binds the body to the HMAC. |

The canonical request in this example consists of the following lines, joined by **LF (0x0A), with no trailing LF**:

~~~text
HMAC-V1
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

The values in angle brackets above only illustrate field placement, not actual signature or hash values. Do not directly sign the **X-Signature** header itself, as that creates a self-referential circular dependency. X-Signature is sent outside the canonical string and holds the **standard Base64** of the 32-byte HMAC-SHA256 output. The secret key is provisioned separately, decoded from Base64 configuration (e.g., secret manager), and **never** transmitted in a header.

Consistency rules to lock down upfront:

1. Client and verifier use the **same UTF-8**, line order, lowercase header names, delimiter, and whitespace rules. No trailing blank line.
2. Request target is the **raw path + raw query as actually sent**. Do not auto-sort query parameters, decode `%2F` to `/`, collapse `//`, normalize Unicode characters, or convert between `+` and `%20`. Ambiguous parser cases must be rejected if the contract does not specify them.
3. Body hash is computed over the **exact body bytes sent/verified**. Two JSON documents with equivalent meaning but different whitespace or field order yield different digests, because hashing operates on bytes rather than "JSON meaning".
4. If the server/gateway decompresses gzip, automatically appends a charset, or rewrites paths before verification, the contract must specify **at which point** and **on which representation** hashing and signing occur. Never silently hash one form and verify another.
5. Reject duplicate critical headers, CR/LF characters, or headers with multiple interpretations. The audience value must be bound by the verifier to the **handling service**, not trusted from externally supplied forwarded headers.

## 6. Java 17 implementation: SHA-256 and HMAC-SHA256

The following Java snippet demonstrates the complete flow of obtaining body bytes, verifying SHA-256 with a test vector, building a canonical request, and using HMAC to generate the signature header. It constructs an `HttpRequest` ready to send, **without actually connecting to the example domain**.

A real client must read keys via a secret manager or the environment variables **HMAC_SHARED_SECRET_B64** (Base64 of a random secret at least 32 bytes long) and **HMAC_KEY_ID** (the key version provisioned by the server). Never place real secrets in source code, Git, logs, or HTTP headers.

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacHashExample {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final String CONTENT_TYPE = "application/json";

    public static void main(String[] args) throws Exception {
        // Public test vector: SHA-256 of the exact 3 ASCII bytes "abc".
        String expected = "ba7816bf8f01cfea414140de5dae"
            + "2223b00361a396177a9cb410ff61f20015ad";
        String actual = sha256Hex("abc".getBytes(StandardCharsets.UTF_8));
        if (!expected.equals(actual)) {
            throw new AssertionError("SHA-256 test vector mismatch");
        }

        // Serialize body once; use the exact same bytes to hash and send.
        byte[] body = "{\"orderId\":\"ord-123\",\"amount\":50000}"
            .getBytes(StandardCharsets.UTF_8);
        String bodyHash = sha256Hex(body);

        String clientId = "partner-42";
        String keyId = requiredEnv("HMAC_KEY_ID");
        byte[] secret = Base64.getDecoder().decode(
            requiredEnv("HMAC_SHARED_SECRET_B64")
        );
        if (secret.length < 32) {
            throw new IllegalArgumentException("Test secret needs >= 32 bytes");
        }

        String timestamp = Long.toString(Instant.now().getEpochSecond());
        byte[] nonceBytes = new byte[16];
        RANDOM.nextBytes(nonceBytes);
        String nonce = HexFormat.of().formatHex(nonceBytes);

        String target = "/v1/payments?currency=VND&dryRun=true";
        String canonical = String.join("\n",
            "HMAC-V1",
            "POST",
            target,
            "audience:payments-api",
            "x-client-id:" + clientId,
            "x-key-id:" + keyId,
            "x-timestamp:" + timestamp,
            "x-nonce:" + nonce,
            "content-type:" + CONTENT_TYPE,
            "x-content-sha256:" + bodyHash
        );
        String signature = hmacBase64(secret, canonical);

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://api.example.test" + target))
            .header("Content-Type", CONTENT_TYPE)
            .header("X-Client-Id", clientId)
            .header("X-Key-Id", keyId)
            .header("X-Timestamp", timestamp)
            .header("X-Nonce", nonce)
            .header("X-Content-SHA256", bodyHash)
            .header("X-Signature", signature)
            .POST(HttpRequest.BodyPublishers.ofByteArray(body))
            .build();

        // example.test is an example API; do not send a real request.
        System.out.println("Signed request: " + request.method());
    }

    private static String sha256Hex(byte[] input)
            throws GeneralSecurityException {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        byte[] digest = md.digest(input);
        return HexFormat.of().formatHex(digest); // lowercase hex
    }

    private static String hmacBase64(byte[] key, String canonical)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        byte[] tag = mac.doFinal(
            canonical.getBytes(StandardCharsets.UTF_8)
        );
        return Base64.getEncoder().encodeToString(tag);
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing environment variable: " + key);
        }
        return value;
    }
}
~~~

**Explanation of key lines:**

- **MessageDigest.getInstance("SHA-256")** creates a SHA-256 hash object; `digest(body)` takes **`byte[]`**, avoiding implicit String conversion using a default charset. You can call `update(...)` multiple times for large bodies and then `digest()` at the end, provided all chunks are in the exact order and match the bytes actually sent.
- **HexFormat.of().formatHex(...)** turns the 32-byte digest into 64 lowercase hex characters per the contract. If the server expects Base64, both ends must switch; never mix representations.
- **Mac.getInstance("HmacSHA256")** is the secret-keyed authentication API; distinct from `MessageDigest.getInstance("SHA-256")`. The 32-byte HMAC output is Base64-encoded for header transport.
- **String.join("\n", ...)** defines line boundaries and field order. For arbitrary header values from a request, you must **validate** and reject CR/LF, duplicate headers, and disallowed fields; the demo code uses fixed or format-controlled values.
- **BodyPublishers.ofByteArray(body)** preserves the exact byte array that the client hashed. If middleware or a gateway transforms the body after signing, the server needs a matching rule; otherwise the signature will fail.
- **Key ID** is a key identifier, not the key itself; the server must use the client ID/key ID pair to select the right secret, verify the audience, and check key lifecycle status.

In systems handling concurrent requests, do not share a stateful **MessageDigest** or **Mac** instance across multiple threads without synchronization; create a separate instance per computation or use proper state management. The example above creates a fresh instance on each call.

### 6.1. How does the server verify the result?

From the request received at the appropriate trust boundary, the server:

1. Validates the format of method/request target/headers; blocks duplicate or ambiguous headers, caps body size, and determines the byte representation to hash.
2. Retrieves the secret using the provisioned client ID + key ID, verifies the key is active, and checks that **audience:payments-api** matches this service.
3. Recomputes `SHA-256(body bytes)` and compares it with `X-Content-SHA256`; rebuilds the canonical request from **actually received values** under the same contract.
4. Computes HMAC-SHA256 and compares the **signature bytes** after Base64 decoding using a relatively constant-time comparison such as **MessageDigest.isEqual(expected, supplied)**, rather than a conventional string comparison on the HMAC.
5. Only when the HMAC is valid does it mark the nonce as used via an atomic operation, check that the timestamp falls within the allowed window, and enforce authorization before any business action. The timestamp check may be ordered ahead of HMAC to reject invalid input early, but **never** record an unauthenticated nonce.

**Do not use** a matching body hash as the sole condition for authentication: the sender can compute the body hash themselves, whereas HMAC binds it to the shared secret. Nor should the server take client identity from `X-Authenticated-User` or `X-Verified` injected by an untrusted proxy.

## 7. "Same content" does not always mean "same bytes"

Hash functions operate on **byte sequences** and do not understand JSON, XML, or query-string syntax. Formatting changes can alter the digest:

~~~json
{"amount":50000,"currency":"VND"}
~~~

~~~json
{
  "currency": "VND",
  "amount": 50000
}
~~~

Two documents can represent the same business fields yet have different UTF-8 bytes due to whitespace and field ordering. Likewise, Vietnamese strings can use different Unicode code point sequences that look identical; if encoding is inconsistent, the bytes and SHA-256 will differ. Never normalize Unicode on only one side unless the contract specifies the exact same normalization on both sides.

| Discrepancy at client/proxy/gateway | Consequence | Mitigation |
| --- | --- | --- |
| Signs compact JSON but sends pretty-printed JSON | Server's body SHA-256 differs from client's | Serialize once into `byte[]`; use that exact `byte[]` for hashing and sending. |
| Client uses UTF-8, server reads String then encodes with another charset | Digest mismatch | Define the charset; prefer hashing raw body bytes before parsing. |
| One side hashes gzipped body, the other hashes decompressed body | Digest fails even though parsed content matches | Explicitly specify encoded/decoded representation and decompression point. |
| Proxy alters `Content-Type` or charset after signing | May cause backend to interpret differently | Sign headers affecting how the body is interpreted. |
| Gateway modifies raw URI (`%2F` to `/`, reorders query) | Canonical request and signature fail, or routing diverges | Verify before rewriting at a trusted component, or pass original metadata over an authenticated channel. |
| Hash computed before proxy appends/strips trailing body byte | Digest mismatch | Compute over the exact stream sent/verified; inspect filters/interceptors. |
| Empty request body | SHA-256 digest is still a 32-byte value | Hash an empty byte array; do not omit the field just because the body is empty. |

An **untrusted proxy** cannot forge a valid HMAC for a modified body without the secret, but it can modify fields **outside the canonical request**, replay a signed request, or alter routing via parser differentials. Therefore, protecting a request requires **hash + canonical contract + trust boundary**, not merely checking SHA-256.

## 8. How do timestamps, nonces, key rotation, and authorization relate to hashes?

**Timestamp and nonce** are typically formatted as text and placed into the canonical request **before computing HMAC**, binding those values to the signature. A valid HMAC can still be replayed verbatim; the server must check the timestamp window (e.g., ±300 seconds per system policy) while recording used nonces per client/key in storage shared across all replicas. Nonces must be freshly generated with sufficient randomness, e.g., 128 bits from `SecureRandom`; writing the nonce should have **atomic** insert-if-absent semantics and a TTL covering the entire acceptance window of the request.

For retries of financial transactions, each signing attempt may generate a new timestamp/nonce, yet an **idempotency key** still must be protected in the signing contract and enforced at the business layer to prevent double execution when the first response is lost. A valid HMAC does not guarantee "processed only once."

**Key rotation:** The client picks an active key ID and uses the matching secret; the server accepts key IDs strictly according to validity period, transition window, and revocation policy. Include the key ID in the canonical request to prevent tampering with key selection in transit. Shared secrets must be stored securely; never use a body digest as a secret or share one key across multiple services with different permission scopes without proper audience binding and policies.

**Authentication vs. authorization:** A valid HMAC signature proves the caller can use the provisioned secret and that the signed request is intact per the contract. It **does not prove** the caller is permitted to read another user's orders, write/delete resources, or switch tenants. After authentication, the backend must check permissions based on client identity, resource, action, scope, and business rules.

## 9. Common security mistakes when using hash functions

| Mistake | Why is it dangerous or incorrect? | How to fix it |
| --- | --- | --- |
| Sending only `SHA-256(body)` as a "signature" | An adversary can alter the body and recompute the digest | Use HMAC with a shared secret over a canonical request containing the body digest. |
| Hand-rolling `SHA256(secret || message)` as a MAC | Prone to design flaws and length-extension risks | Use `javax.crypto.Mac` with `HmacSHA256`. |
| Signing only the body, omitting method/URI/query | Proxy changes route or business params undetected by HMAC | Sign all components affecting processing decisions. |
| Letting the client send a "canonical string" and trusting it verbatim | The server might sign/verify data different from the request being executed | The verifier **reconstructs** the canonical string from the parsed request per contract at a trusted boundary. |
| Using a hash as a secret or treating body digest as confidential | Hashes are publicly computable and guessable inputs can be probed | Secrets must be separately provisioned random keys; avoid logging digests of guessable sensitive data. |
| Putting secrets in HTTP requests or hardcoding in source | Proxies or source-code readers can extract the key and forge signatures | Use a secret manager, protected environment variables; rotate if suspected compromised. |
| Comparing signatures with `String.equals` | Can leak timing signals in some contexts | Base64-decode and use a relatively constant-time MAC byte comparison. |
| Skipping timestamps or nonces because "HMAC is already secure" | Valid requests can be replayed | Use signed timestamp/nonce and an atomic nonce store. |
| Choosing HMAC-MD5/SHA-1 for new protocols | Fails modern cryptographic policies and creates technical debt | Use HMAC-SHA256 or an algorithm permitted by current policy. |
| Ignoring proxy/gateway rewrites | Client and server hash or canonicalize different representations | Test across the real HTTP stack, encodings, and transformation points. |

## 10. Hands-on practice and testing

Implement a test client service and verifier using a shared secret reserved strictly for the learning environment. Vary the body bytes, method, query, signed headers, and key ID one at a time. Log **error codes** and **trace IDs**, never shared secrets or sensitive payloads. Expected cases:

| Test case | Expected result |
| --- | --- |
| SHA-256 of UTF-8 byte sequence `"abc"` | Matches the test vector `ba7816bf…f20015ad` in Section 1. |
| SHA-256 of an empty byte array | Equals `e3b0c442…b7852b855` in Section 1, not an empty value. |
| Hashing the same `byte[]` repeatedly | Always produces the exact same digest. |
| Changing one byte in the body | Digest changes; the server rejects the request if the old signature is kept. |
| JSON with altered field order/whitespace but same meaning | Digest changes because bytes differ; do not silently ignore the difference. |
| Client changes signed method or query | Signature fails when verifier rebuilds canonical request from received request. |
| Keeping body intact while changing an unsigned header that affects business logic | Identifies a design gap; add that field to the contract. |
| Changing key ID while keeping the old secret | Server using the new key per ID rejects the mismatched signature. |
| Same secret, different canonical request | Different HMAC-SHA256; do not confuse with plain SHA-256 of the body. |
| Replaying twice with the same nonce inside the timestamp window | Second attempt is rejected after the valid HMAC step; also test against two replicas concurrently. |
| Valid signature but lacking permission to modify the resource | Authentication succeeds, authorization rejects. |
| Request routed through a proxy that alters body encoding or raw URI | Verification follows the contract; invalidly transformed data must be rejected. |

### Self-assessment questions

1. Why can a body's SHA-256 value never authenticate a client by itself, even if sent in a header named "Signature"?
2. How does HMAC-SHA256 differ from `SHA-256(secret || message)`? Why should you use the built-in `Mac` API?
3. Do two JSON documents with identical logical structure but different whitespace share the same SHA-256? What is required so client and server sign the same bytes?
4. If a proxy modifies the path without altering the body, does signing only the body hash detect it?
5. Why are a nonce store and idempotency needed if the timestamp and signature are already valid?
6. During key rotation, how must the server validate the key ID and secret, and can a valid HMAC replace permission checks?

**Remember:** SHA-256 is an **unkeyed cryptographic hash function** over bytes; it binds a body to a fixed digest but **does not prove identity on its own**. HMAC-SHA256 uses a shared secret to authenticate the **canonical request**; securing an HTTP system requires agreeing on byte representations, the scope of signed fields, verification points across proxies/gateways, replay protection, and authorization.
