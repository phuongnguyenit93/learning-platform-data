# HMAC-SHA3

> **Chapter:** Hash algorithm  
> **Lesson:** HMAC-SHA3 — using the SHA-3 hash family inside HMAC to authenticate message integrity.  
> **Application context:** HTTP request authentication using a shared secret and a canonical request containing method, URI, headers, or body per a signing contract. This lesson uses Java 17/JCA and clarifies how HMAC-SHA3 relates to replay protection, key rotation, proxies/gateways, and authorization.

## 1. The Problem HMAC-SHA3 Solves

Suppose a service sends a payment creation command to an API:

```http
POST /v1/payments?mode=commit HTTP/1.1
Host: payments.example.test
Content-Type: application/json
X-Client-Id: billing-service
X-Key-Id: billing-2026-11
X-Timestamp: <unix-seconds>
X-Nonce: <random-value>
X-Signature: <base64url-hmac>

{"paymentId":"pay-0007","amount":150000,"currency":"VND"}
```

An attacker might try to alter `amount`, switch `mode=commit`, or replay the exact request. The server must verify whether the signed data was modified and whether the signer knows the shared secret associated with `billing-service`.

A plain `SHA3-256(body)` digest is **insufficient** for authentication: anyone who modifies the body can recompute the digest. HMAC adds a **secret key** to construct a Message Authentication Code (MAC).

**HMAC-SHA3** is HMAC using a member of the SHA-3 hash family as its underlying hash function. The primary example in this lesson is:

```text
tag = HMAC-SHA3-256(secret_key, message_bytes)
```

For the tag to truly protect an HTTP request, `message_bytes` must be a **canonical byte sequence** interpreted identically by both client and server. HMAC-SHA3 only computes a MAC over the supplied bytes; it **does not automatically select** method, URI, headers, or body, nor handle timestamps/nonces.

After this lesson, learners should be able to do four things:

1. Distinguish SHA3-256, HMAC-SHA3-256, HMAC-SHA256, and KMAC.
2. Understand HMAC-SHA3 variants and why algorithms cannot be changed simply by renaming a header.
3. Use Java JCA `Mac.getInstance("HmacSHA3-256")`, `Mac.init(key)`, and `doFinal` to sign and verify.
4. Identify the full set of checks required **around** HMAC: canonical requests, key lookup/rotation, replay protection, proxies/gateways, and authorization.

## 2. What Is SHA-3 and How Does It Relate to HMAC?

**SHA-3** is a standardized cryptographic hash family with variants `SHA3-224`, `SHA3-256`, `SHA3-384`, and `SHA3-512`. Each accepts an arbitrary byte sequence and outputs a fixed-length digest of 224, 256, 384, or 512 bits.

SHA-3 is built on Keccak's **sponge** construction, unlike the Merkle–Damgård foundation typically discussed with SHA-2. For SHA3-256:

- The digest is **256 bits = 32 bytes**.
- The Keccak state is 1600 bits, with SHA3-256 *rate* equal to **1088 bits = 136 bytes** and *capacity* equal to 512 bits.
- Changing one message byte dramatically changes the digest, yet anyone can compute it because SHA3-256 is **unkeyed**.

HMAC is a keyed construction built on a hash function. Choosing SHA3-256 as the underlying hash gives **HMAC-SHA3-256**. In Java, the standard JCA MAC algorithm name is `HmacSHA3-256`; the hash algorithm name for `MessageDigest` is `SHA3-256`.

| Mechanism | Secret key | Output | Purpose |
| --- | --- | --- | --- |
| `SHA3-256(message)` | No | 32-byte digest | Hashing/identifying data when the digest itself is trusted |
| `HMAC-SHA3-256(key, message)` | Yes | 32-byte MAC | Authenticating message integrity using a shared secret |
| `SHA-256(message)` | No | 32-byte digest | Hash function from the SHA-2 family |
| `HMAC-SHA256(key, message)` | Yes | 32-byte MAC | HMAC using SHA-256 from SHA-2 |
| `KMAC128/KMAC256` | Yes | Configurable-length MAC | SHA-3/cSHAKE-based MAC mechanism under a separate specification |

**Same output size does not mean same result.** Both HMAC-SHA3-256 and HMAC-SHA256 produce 32-byte tags, yet their tags differ for the same key and message; both sides must agree on the exact algorithm.

KMAC is a MAC algorithm designed on extended SHA-3 primitives; **KMAC256 is not synonymous with HMAC-SHA3-256**. Never use the two names interchangeably, and never treat `SHAKE256` as an automatic MAC.

## 3. How Is HMAC-SHA3 Computed?

### 3.1 The HMAC Formula

Abstract HMAC formula:

```text
HMAC(K, m) =
    H((K' XOR opad) || H((K' XOR ipad) || m))
```

Where:

- `H`: chosen hash function, e.g., `SHA3-256`.
- `K`: secret key; `K'` is the key processed by HMAC rules to match the block length of `H`.
- `ipad`: byte `0x36` repeated across the block; `opad`: byte `0x5c` repeated across the block.
- `XOR`: bitwise byte-by-byte XOR; `||`: byte concatenation; `m`: message as bytes.

The signer computes the tag with the shared secret. The receiver recomputes the tag using **the exact same key, algorithm, and bytes**, then compares them. If any of the three differs, the expected MAC will almost certainly not match.

```mermaid
flowchart TD
    K["Secret key K"] --> N["Process key into K'"]
    N --> I["K' XOR ipad"]
    N --> O["K' XOR opad"]
    M["Message bytes"] --> J["Concatenate inner pad + message"]
    I --> J
    J --> H1["SHA3-256 pass 1"]
    H1 --> T["Concatenate outer pad + inner digest"]
    O --> T
    T --> H2["SHA3-256 pass 2"]
    H2 --> A["HMAC-SHA3-256 tag: 32 bytes"]
```

### 3.2 HMAC-SHA3-256 Block Size Differs from HMAC-SHA256

A common misconception: **the block size in HMAC-SHA3-256 is not SHA-256's 64 bytes**. For HMAC with SHA-3, the HMAC block size corresponds to the *rate* of the SHA-3 variant.

| Variant | Full digest / tag | Block size used in HMAC |
| --- | --- | --- |
| HMAC-SHA3-224 | 28 bytes | 144 bytes |
| **HMAC-SHA3-256** | **32 bytes** | **136 bytes** |
| HMAC-SHA3-384 | 48 bytes | 104 bytes |
| HMAC-SHA3-512 | 64 bytes | 72 bytes |
| HMAC-SHA256 (SHA-2) | 32 bytes | 64 bytes |

In HMAC, if a key is longer than the hash block size, it is hashed first before padding; if shorter, it is zero-padded to the block size to form `K'`. Developers **should not implement padding manually**; the JCA provider's HMAC implementation handles it.

HMAC-SHA3-256 is not `SHA3-256(key || message)` or `SHA3-256(message || key)`. Custom concatenated-hash formulas are not equivalent to HMAC and must not be used in authentication protocols.

### 3.3 Properties and Limitations

HMAC-SHA3-256 provides:

- **Integrity** for the exact bytes fed into HMAC.
- **Shared-secret authentication**: a valid tag indicates the creator possessed the key; in models where multiple parties share one secret, it cannot distinguish which holder created the tag.
- Detection of tampering in signed data while the secret and algorithm remain secure.

HMAC-SHA3-256 **does not inherently provide** confidentiality, replay protection, authorization, or non-repudiation like asymmetric digital signatures. The verifier holding the secret can also compute the MAC. TLS is still required to protect traffic in transit, and signed timestamps and nonces are needed as an extra replay-prevention layer.

## 4. When to Use HMAC-SHA3-256?

HMAC-SHA3-256 is a sound technical choice when both parties standardize on the SHA-3 family, runtime/providers support it, and SHA-3 interoperability is required. Do not switch from HMAC-SHA256 to HMAC-SHA3-256 solely on a vague belief that "SHA-3 is always stronger": both are widely vetted cryptographic choices when implemented and key-managed properly.

Key decision factors:

| Criterion | Question to answer |
| --- | --- |
| Protocol contract | Have client, server, gateway, and SDKs agreed on `HmacSHA3-256`? |
| Java provider | Does the actual runtime environment implement `HmacSHA3-256`? |
| Interoperability | Can all languages/clients reproduce identical tags on test vectors? |
| Key management | Are secrets generated with a CSPRNG, stored securely, isolated per client/env, and rotated? |
| Performance | Are latency/throughput acceptable on the actual target hardware/Java/provider? |
| HTTP deployment | Have canonicalization, anti-replay, gateway, and authorization been tested? |

### Checking Support in Java

Java 17 typically provides the standard JCA name `HmacSHA3-256` with supporting providers; however, **do not assume** every Java distribution, stripped JRE, FIPS provider, or HSM enables it.

```java
import javax.crypto.Mac;
import java.security.NoSuchAlgorithmException;

public final class ProviderCheck {
    public static void main(String[] args) {
        try {
            Mac mac = Mac.getInstance("HmacSHA3-256");
            System.out.println("Algorithm: " + mac.getAlgorithm());
            System.out.println("Provider: " + mac.getProvider().getName());
            System.out.println("Tag length: " + mac.getMacLength() + " bytes");
        } catch (NoSuchAlgorithmException ex) {
            System.out.println("HmacSHA3-256 is not available");
        }
    }
}
```

When a provider lacks support, `Mac.getInstance("HmacSHA3-256")` throws `NoSuchAlgorithmException`. Applications should treat this as a configuration/deployment error and **never silently downgrade** to another algorithm outside the signing contract.

## 5. Designing a Canonical Request with HMAC-SHA3-256

HMAC takes raw bytes, whereas an HTTP request has multiple structured fields that proxies can mutate. Decide *what to sign* and *how to encode it* before computing the MAC.

For example, contract `hmac-sha3-v1` for a payment creation endpoint specifies:

1. Fixed **Version**: `hmac-sha3-v1`.
2. Fixed server-side **Audience**: `payments-api-prod`. Never trust a client-supplied audience without validation.
3. Uppercase **Method**, e.g., `POST`.
4. **Raw request-target** combining path and query in the agreed representation at the verification point, e.g., `/v1/payments?mode=commit`; do not auto-sort query parameters or decode and re-encode paths.
5. Pinned **Content-Type**: `application/json`. Supporting multiple values requires explicit canonicalization rules.
6. **Client ID** and **Key ID** belonging to an authorized secret mapping, always included in the signed input.
7. **Timestamp** in Unix seconds and a sufficiently random **nonce**, both signed.
8. **Body digest** as SHA3-256 of the **raw body bytes** per contract. This is an illustrative design choice; another body hash may be specified explicitly by both sides and does not have to match the HMAC hash function.

Fields are joined by exactly one LF (`0x0A`) byte between lines, UTF-8 encoded, with **no trailing LF**.

```text
hmac-sha3-v1
payments-api-prod
POST
/v1/payments?mode=commit
application/json
billing-service
billing-2026-11
<unix-seconds>
<random-nonce>
<sha3-256-hex-of-raw-body>
```

Tag:

```text
canonicalBytes = UTF8(canonicalRequest)
tagBytes = HMAC-SHA3-256(sharedSecret, canonicalBytes)
signatureHeader = BASE64URL_NO_PADDING(tagBytes)
```

**This contract is illustrative, not a universal HTTP signature standard.** If the API relies on Host, tenant headers, content encoding, resource names, or other inputs for processing decisions, include them in the signed scope or pin them reliably at the gateway. Never include the signature header itself in the signed data.

### 5.1 Risks of Under-Signing Data

Suppose the server signs only the body and omits the query string. An attacker can change `?mode=validate` to `?mode=commit` while the body MAC remains valid. Similarly, modifying an unsigned `X-Tenant-Id` header can cause the backend to act on a different tenant.

HMAC-SHA3 cannot fix an **incomplete signing contract**. Audit every input the backend relies upon: method, route, path variables, query, headers, body, client context, and audience.

### 5.2 Raw Body and JSON

The two JSON strings:

```json
{"paymentId":"pay-0007","amount":150000}
```

and:

```json
{ "amount": 150000, "paymentId": "pay-0007" }
```

represent equivalent business data yet have **different bytes**, yielding different SHA3-256 digests and MACs. Under a raw-byte contract, the server must not parse and re-serialize JSON before hashing. Business logic must also consume the exact verified payload bytes to avoid verifying one representation and acting on another.

### 5.3 Proxies/Gateways and Canonicalization Divergence

A reverse proxy might rewrite `/public/payments` to `/v1/payments`, decompress bodies, or translate HTTP/2 to HTTP/1.1. That can cause sender and receiver to compute MACs over different bytes even without an attack.

Solution: define exact trust boundaries and the request representation expected by the verifier; test through the live gateway. Enforce consistency on percent-encoding (`%2F` vs. `/`), duplicate query keys, parameter order, duplicate headers, header casing, whitespace, and body encoding. Reject ambiguous inputs unsupported by the contract.

Never blindly trust `X-Original-URI`, `X-Forwarded-*`, or `X-Authenticated-Client` from external clients. Rely only on headers stripped/reconstructed by a trusted proxy over a controlled internal channel.

## 6. Java 17 Hands-On: Signing and Verifying HMAC-SHA3-256

The code below uses only JDK 17/JCA. It picks a sample request, generates a random shared secret **for demonstration**, builds the canonical request, and exercises three cases: original request, tampered body, and exact replay.

**Scope note:** this example demonstrates MAC computation and signed-content verification only. It omits an HTTP framework, key store, request size bounds, timestamp verification, nonce store, and authorization—all of which are required in real systems.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Base64;
import java.util.HexFormat;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacSha3HttpDemo {
    private static final String MAC_ALGORITHM = "HmacSHA3-256";
    private static final String BODY_HASH_ALGORITHM = "SHA3-256";
    private static final String AUDIENCE = "payments-api-prod";

    private HmacSha3HttpDemo() {}

    private static String canonical(
            String method,
            String rawTarget,
            String contentType,
            String clientId,
            String keyId,
            String timestamp,
            String nonce,
            byte[] body) throws GeneralSecurityException {

        // Demo: reject newlines in fields to prevent canonical structure ambiguity.
        for (String field : new String[] {
                method, rawTarget, contentType,
                clientId, keyId, timestamp, nonce }) {
            if (field == null || field.contains("\r")
                    || field.contains("\n")) {
                throw new IllegalArgumentException("Invalid signed field");
            }
        }
        if (body == null) {
            throw new IllegalArgumentException("Body is null");
        }

        String bodyHex = HexFormat.of().formatHex(
                MessageDigest.getInstance(BODY_HASH_ALGORITHM)
                        .digest(body));

        return String.join("\n",
                "hmac-sha3-v1",
                AUDIENCE,
                method,
                rawTarget,
                contentType,
                clientId,
                keyId,
                timestamp,
                nonce,
                bodyHex);
    }

    private static byte[] hmac(byte[] secret, String canonical)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance(MAC_ALGORITHM);
        mac.init(new SecretKeySpec(secret, MAC_ALGORITHM));
        return mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8));
    }

    private static String sign(byte[] secret, String canonical)
            throws GeneralSecurityException {
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(hmac(secret, canonical));
    }

    private static boolean verify(
            byte[] secret, String canonical, String signature)
            throws GeneralSecurityException {
        if (signature == null) return false;

        byte[] received;
        try {
            received = Base64.getUrlDecoder().decode(signature);
        } catch (IllegalArgumentException malformed) {
            return false;
        }

        // Accept full tag only: HMAC-SHA3-256 = 32 bytes.
        if (received.length != 32) return false;

        // Enforce single unpadded Base64URL form.
        String normalized = Base64.getUrlEncoder()
                .withoutPadding().encodeToString(received);
        if (!normalized.equals(signature)) return false;

        byte[] expected = hmac(secret, canonical);
        return MessageDigest.isEqual(expected, received);
    }

    public static void main(String[] args)
            throws GeneralSecurityException {

        byte[] secret = new byte[32];
        SecureRandom random = new SecureRandom();
        random.nextBytes(secret);

        byte[] nonceBytes = new byte[16];
        random.nextBytes(nonceBytes);
        String nonce = Base64.getUrlEncoder()
                .withoutPadding().encodeToString(nonceBytes);
        String timestamp =
                Long.toString(Instant.now().getEpochSecond());

        byte[] body = (
                "{\"paymentId\":\"pay-0007\","
                + "\"amount\":150000,\"currency\":\"VND\"}"
        ).getBytes(StandardCharsets.UTF_8);

        String canonical = canonical(
                "POST", "/v1/payments?mode=commit",
                "application/json",
                "billing-service", "billing-2026-11",
                timestamp, nonce, body);
        String signature = sign(secret, canonical);

        System.out.println("Tag length (Base64URL): "
                + signature.length());
        System.out.println("Original valid: "
                + verify(secret, canonical, signature));

        byte[] tamperedBody = (
                "{\"paymentId\":\"pay-0007\","
                + "\"amount\":950000,\"currency\":\"VND\"}"
        ).getBytes(StandardCharsets.UTF_8);
        String changed = canonical(
                "POST", "/v1/payments?mode=commit",
                "application/json",
                "billing-service", "billing-2026-11",
                timestamp, nonce, tamperedBody);

        System.out.println("Modified body valid: "
                + verify(secret, changed, signature));

        // MAC check only: does not provide anti-replay.
        System.out.println("Exact replay: "
                + verify(secret, canonical, signature));
    }
}
```

Save as `HmacSha3HttpDemo.java` and run on a JDK 17 with a supporting provider:

```bash
javac HmacSha3HttpDemo.java
java HmacSha3HttpDemo
```

Expected output:

```text
Tag length (Base64URL): 43
Original valid: true
Modified body valid: false
Exact replay: true
```

Explanation:

- HMAC-SHA3-256 produces a full **32-byte** tag; unpadded Base64URL produces **43 characters**. Base64URL encoding does not strengthen the MAC; it merely makes it safe for HTTP headers.
- Changing `amount` changes the body SHA3-256 digest, altering canonical bytes and expected MAC. The old tag no longer verifies.
- Resending the **exact request** keeps canonical bytes unchanged; HMAC still returns `true`. This directly illustrates why timestamp and nonce-store checks are mandatory.
- The code creates a fresh `Mac` per call and compares tags with `MessageDigest.isEqual` to limit timing leakage; never share a mutable `Mac` instance across threads.

### 6.1 Why Not Use MessageDigest Instead of Mac?

Common mistake:

```java
// NOT equivalent to HMAC-SHA3-256:
byte[] digest = java.security.MessageDigest
        .getInstance("SHA3-256")
        .digest(canonicalBytes);
```

Here `MessageDigest` computes a public unkeyed hash. For HMAC, you must call `Mac.getInstance("HmacSHA3-256")` and `init` with a valid secret key; `MessageDigest.getInstance("SHA3-256")` belongs only at the body-digest step per contract.

### 6.2 Cross-Implementation Verification

To ensure interoperability across Java, Python, Go, or gateway SDKs, maintain a **fixed test vector suite** containing:

- Secret byte sequence (explicit hex/Base64 representation).
- Exact canonical request bytes (UTF-8 hex and LF rules).
- Full algorithm name `HMAC-SHA3-256`.
- Resulting tag in hex and unpadded Base64URL.

Generate vectors with one implementation and **independently cross-check** with another; never rely only on "Java signs and Java verifies." When mismatches arise, compare canonical length/bytes, body digest, and secret encoding first, then algorithm.

## 7. Integrating HMAC-SHA3 into a Secure HTTP Auth Pipeline

```mermaid
flowchart TD
    R["HTTP request"] --> S{"Format / size / headers valid?"}
    S -->|No| X["Reject"]
    S -->|Yes| K["Look up active secret by client, key ID, audience"]
    K --> C["Build versioned canonical bytes"]
    C --> H["HMAC-SHA3-256 and compare MAC"]
    H --> V{"Tag matches?"}
    V -->|No| X
    V -->|Yes| T{"Timestamp valid?"}
    T -->|No| X
    T -->|Yes| N["Atomically claim nonce in replay store"]
    N --> Q{"Claim succeeded?"}
    Q -->|"Duplicate / store error"| X
    Q -->|Yes| A["Check authorization"]
    A --> B["Execute business logic and idempotency"]
```

### 7.1 Replay Protection: Timestamp and Nonce

A request with a valid HMAC can still be replayed. Therefore:

- Timestamp must be inside the signed data; the server accepts only bounded drift, e.g., ±300 seconds relative to server time.
- Nonce must come from a CSPRNG (e.g., 128 bits), be included in signed data, and be **claimed once** in a replay store shared across all instances.
- Claims must be **atomic**, such as Redis `SET key value NX EX ttlSeconds`. Never split into `GET` then `SET`.
- Nonce TTL must cover **the entire window during which the request could remain valid**. With a ±300-second acceptance window, nearly 600 seconds can elapse between an early claim and final expiry; add clock-skew margin, e.g., 660 seconds after verifying assumptions.
- When the store errors, times out, or returns an indeterminate outcome, the system must **fail closed**: reject before executing business logic.

Nonces do not guarantee business **exactly-once** execution: a client may send an equivalent retry with a fresh nonce and signature. Payment systems also need a transaction ID or idempotency key bound to the request with durable business-result storage.

### 7.2 Secret Management and Key Rotation

Shared secrets for HMAC-SHA3-256 must be CSPRNG-generated (e.g., 32 random bytes), distributed via a secure channel, and stored in a secret manager/KMS/HSM. Never hardcode keys in source code, ship them to public clients, or write secrets to logs. `SecretKeySpec` only wraps bytes; it adds no entropy to a weak secret.

Typical mapping:

```text
(clientId, keyId, audience, algorithmVersion)
    -> active SecretKey
```

The server loads only keys permitted for the client at verification time. During rotation, both current and previous keys may be accepted within an overlap window; every key has an explicit ID, status, and validity window. Never trial-verify an unbounded list of keys until one matches.

Migrating from `HmacSHA256` to `HmacSHA3-256` is a **signing protocol change**, not merely swapping provider strings: it requires a trusted version/algorithm ID, policy controlling which keys permit which version, test vectors, and a rollout plan. Never trust an arbitrary client `X-Algorithm` header to choose the algorithm; if an algorithm selector field exists, tie it to key policy and contract version while blocking downgrades.

### 7.3 Authentication vs. Authorization

HMAC-SHA3-256 proves the MAC was computed by a party holding the shared secret; it does not prove the client is authorized for every endpoint, tenant, or resource.

For example, `billing-service` holds a valid key and sends a request reading another tenant's data: the signature passes, yet authorization must deny it. When multiple systems share a key, a MAC also cannot prove which individual system authored the request.

## 8. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Custom `SHA3-256(secret + message)` | Not standard HMAC; weak security and interoperability guarantees | Use `Mac.getInstance("HmacSHA3-256")` |
| Using `MessageDigest.getInstance("SHA3-256")` to authenticate requests | Unkeyed; anyone modifying the request can recompute the digest | Use HMAC with a shared secret |
| Confusing HMAC-SHA256 and HMAC-SHA3-256 | MACs diverge between client and server | Pin algorithm and contract version |
| Confusing HMAC-SHA3-256 with KMAC256 | Different algorithms; tags are not interchangeable | Use only the specified algorithm |
| Hardcoded or low-entropy secrets | Request forgery if key is leaked or guessed | CSPRNG generation; secret management and rotation |
| Signing only the body | Method, query, and headers can be tampered with | Sign all inputs affecting request behavior |
| Parsing and re-serializing JSON before hashing body | Bytes differ from what client signed | Hash raw body bytes per contract |
| Letting clients choose weak algorithms | Downgrade or algorithm confusion | Server-side key/version policy |
| Uncontrolled string comparison on tags | May leak timing and format details | Decode, check length, compare bytes via `MessageDigest.isEqual` |
| Bypassing replay checks when store fails | Stale requests can be reprocessed | Fail closed with alerts and runbook |
| Skipping TLS because "HMAC is present" | Content/metadata exposed, transport unprotected | Always enforce standard TLS |
| Treating valid HMAC as full authorization | Privilege escalation across resources/tenants | Enforce authorization by resource/action |
| Ignoring gateway transformations | Client and server build different canonical strings | Test live path and trust boundaries |

## 9. Testing HMAC-SHA3-256 with HTTP and Gateways

Minimum test suite:

| Test case | Action | Expected outcome |
| --- | --- | --- |
| Baseline | Fresh request, valid key, valid timestamp, fresh nonce | HMAC passes; proceed to replay/permission checks |
| Wrong secret | Same bytes, different key | MAC fails |
| Wrong algorithm | Signer uses HMAC-SHA256, verifier uses HMAC-SHA3-256 | MAC fails |
| Changed method | `POST` to `PUT`, keep tag | MAC fails |
| Changed URI/query | `mode=commit` to `mode=preview` | MAC fails |
| Changed signed header | Alter client ID, key ID, or content type | MAC fails or key lookup rejects |
| Changed body | Flip one byte in JSON | MAC fails |
| JSON differing only in whitespace | Re-serialize same object into different bytes | MAC over raw bytes fails |
| Replay | Resend identical request intact | MAC may match; nonce store must reject |
| Concurrent requests | Same nonce sent simultaneously to two instances | At most one claim succeeds |
| Replay store outage | Timeout/unable to write nonce | Reject without running business logic |
| Rotation | Sign with expired legacy key | Rejected by key policy |
| Proxy rewrite | Path, encoding, content encoding, or HTTP/2→1.1 conversion | Verify on contracted bytes or reject |
| Wrong key ID | Key does not belong to client | Rejected; never try another client's key |
| Insufficient permissions | Valid HMAC/nonce, client lacks permission | Rejected at authorization layer |
| Business retry | Fresh nonce, same idempotency key | Does not cause duplicate business effects |

**Debugging note:** never log raw shared secrets, full tags, transaction bodies, or customer PII. You may log request IDs, key IDs, client IDs, algorithm/version, internal error codes, gateway zone, and **safely handled diagnostic digests** to compare canonicalization across hops—ensure diagnostic logs do not become an information leak.

### Extended Practice Exercises

1. **Algorithm comparison:** With the same 32-byte secret and UTF-8 string `POST\n/v1/payments`, compute HMAC-SHA256 and HMAC-SHA3-256. Confirm both tags are 32 bytes yet differ in value.
2. **Cross-language verification:** Sign in Java and verify with an independent implementation over the same bytes; try appending one trailing LF byte and explain why the tag changes.
3. **Hash vs. MAC:** Compute `SHA3-256(body)`, then `HMAC-SHA3-256(key, canonical)`. Explain why an attacker can recompute the body digest but cannot forge a new MAC without the key.
4. **Gateway test:** Route a request through a proxy rewriting `/public/payments` to `/v1/payments`; pick the verifier placement and complete the raw target contract so client and server match.
5. **Replay:** Resend an identical request with old timestamp and nonce. Confirm HMAC still passes; add an atomic replay store and observe rejection before business logic.

## 10. Self-Check Questions

1. How does HMAC-SHA3-256 differ from SHA3-256, and why does that matter for HTTP authentication?
2. Since both HMAC-SHA3-256 and HMAC-SHA256 output 256-bit tags, can they be used interchangeably in the same protocol?
3. What is HMAC-SHA3-256's block size in bytes, and why isn't it SHA-256's 64 bytes?
4. Why is `KMAC256` not another name for `HMAC-SHA3-256`?
5. If a JCA provider does not support `HmacSHA3-256`, should the application silently fall back to `HmacSHA256`?
6. Why do two JSON payloads representing the same object with different whitespace produce different HMACs when signing raw bodies?
7. What vulnerability arises from signing only the body without method or URI?
8. Does a valid HMAC prevent replay by itself? What should happen if the nonce store times out?
9. When rotating secrets or migrating HMAC algorithms, why are versions, key IDs, and anti-downgrade rules necessary?
10. Can a client presenting a valid HMAC still be rejected for lacking resource permissions?

**Key takeaway:** HMAC-SHA3 is **HMAC instantiated with a SHA-3 hash**, typically `HMAC-SHA3-256` for a 32-byte MAC. It authenticates **the exact signed bytes** under a shared secret. Applying it safely to HTTP requires consistent canonical request contracts across proxies, key and version management, timestamp/nonce replay protection, safe error handling, TLS, and independent authorization checks.
