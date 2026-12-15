# Choosing an HMAC algorithm for HTTP request authentication

## 1. Choosing an algorithm is a protocol decision

In module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`, client and server use a **shared secret** to authenticate HTTP requests via **HMAC (Hash-based Message Authentication Code)**. Both sides agree on how to construct a **canonical request** from method, URI, security-relevant headers, and/or a hash of the raw body. The client computes a signature over the canonicalized data; the server reconstructs the exact signed bytes, recomputes the HMAC, and compares.

For a secure implementation, asking **"which HMAC algorithm should we choose?"** goes beyond passing an algorithm name to `Mac.getInstance(...)`. This decision shapes signature size, key requirements, HTTP wire formatting, interoperability across parties, algorithm-downgrade defenses, key rotation policies, and protocol version support lifecycles.

**Starting recommendation for a new protocol:** use **HMAC-SHA-256** with a **random key of at least 256 bits (32 bytes)**, transmit the **full 32-byte tag** as standard Base64, strictly specify the canonical request, and store permitted algorithms in **server-side** configuration. An organization may select HMAC-SHA-384 or HMAC-SHA-512 due to specific interoperability/compliance requirements; never assume the longest tag is automatically best for every API.

This lesson focuses on the **HMAC** chapter, section **Choosing an HMAC algorithm**. Examples connect directly to the module's goals: signature verification, anti-replay with timestamps/nonces, key rotation, proxies/gateways, and the boundary between **authentication** and **authorization**.

### Learning outcomes

After this lesson, you will be able to:

- Distinguish **HMAC-SHA-256**, **HMAC-SHA-384**, and **HMAC-SHA-512** from legacy options like HMAC-SHA-1/HMAC-MD5 and plain hash functions.
- Make informed decisions on **algorithm, key length, tag length, encoding, and version identification**.
- Prevent clients from arbitrarily requesting weaker algorithms, and design algorithm/key migrations without dangerous fallback mechanisms.
- Write Java code to generate/verify HMAC per server-permitted algorithms; test with test vectors and requests routed through gateways.
- Explain why even a strong HMAC **does not automatically prevent replay, encrypt data, or replace authorization**.

## 2. What HMAC provides and what it does not provide

HMAC combines a **cryptographic hash function** (e.g., SHA-256) with a secret key in a deterministic construction. Conceptually:

```text
tag = HMAC(hashAlgorithm, secretKey, canonicalRequestBytes)
```

The server uses the same key and data to recompute the tag. If the signature matches and the secret has not been compromised, the server has evidence that the request came from a party knowing the secret and that the **signed fields** have not been altered since signing.

Key distinctions:

| Mechanism | Shared secret? | Primary purpose |
| --- | --- | --- |
| `SHA-256(message)` | No | Computes a data digest; **does not authenticate the sender**. Anyone can recompute it. |
| `HMAC-SHA-256(key, message)` | Yes | Authenticates message and integrity of signed data among parties sharing the key. |
| TLS/AEAD encryption | Uses protocol session secrets | Protects transport channel; can provide confidentiality and integrity at the transport layer. |
| Asymmetric signature (e.g., Ed25519) | Private key is not shared | Signer holds private key; verifier holds public key. Different trust model and key management. |
| Business authorization | Independent of the HMAC algorithm itself | Decides whether a principal has permission to invoke an action on a specific tenant/resource. |

**HMAC does not keep the body confidential.** TLS is required for requests in transit. **HMAC also does not know whether a request was sent previously**: a validly signed request can be replayed verbatim without server-checked timestamps and nonces. HMAC proves secret possession, **not permission to access another account/tenant**.

To prevent tampering with critical fields, the contract must sign the right **method, raw URI/query, and security- or business-impacting headers/body**. A strong algorithm cannot rescue a contract that omits a resource ID or amount needing protection.

## 3. Comparing algorithms you may encounter

Protocol names below are used for readability; the Java column shows standard JCA (`javax.crypto.Mac`) names. Sizes reflect the **full tag** of HMAC with the corresponding hash function.

| Option | Common Java name | Full tag | Assessment for new APIs |
| --- | --- | ---: | --- |
| **HMAC-SHA-256** | `HmacSHA256` | 32 bytes (256 bits) | **Recommended default**: widespread, strong enough for most request authentication, well supported. |
| HMAC-SHA-384 | `HmacSHA384` | 48 bytes (384 bits) | Suitable when contracts, ecosystems, or cryptographic policies standardize on SHA-384. |
| HMAC-SHA-512 | `HmacSHA512` | 64 bytes (512 bits) | Can fit environments standardized on SHA-512; longer tag/header, performance varies by platform. |
| HMAC-SHA-1 | `HmacSHA1` | 20 bytes (160 bits) | **Do not choose for new designs**; consider only for legacy compatibility under a deprecation plan. |
| HMAC-MD5 | `HmacMD5` | 16 bytes (128 bits) | **Do not use in new designs**; avoid adding dependencies on obsolete algorithm families. |
| HMAC-SHA3-256 | Provider-dependent, e.g., `HmacSHA3-256` | 32 bytes (256 bits) | Use only when required and **cross-end interoperability is verified**. |

Technical notes:

1. **Do not use MD5/SHA-1 for new protocols.** Practical collisions against MD5/SHA-1 when used as plain hashes **do not mean** outsiders can instantly forge every HMAC-SHA-1/HMAC-MD5 tag. Nonetheless, there is no good reason to introduce legacy choices into new contracts when HMAC-SHA-256 is ubiquitous.
2. **SHA-512 is not automatically faster or more secure than HMAC-SHA-256 in every setting.** Performance depends on CPU, message size, provider, HSM/KMS, and tag transmission overhead. Benchmark in real environments if throughput is critical.
3. **Output length does not immediately equal "security strength."** Security is also bounded by key entropy, forgery attempt counts, whether tags are truncated, and overall protocol design. A 64-byte SHA-512 tag cannot fix a guessable key or leaked secret.
4. **HMAC-SHA-512/256 is a distinct algorithm**, not identical to taking the first 32 bytes of HMAC-SHA-512. Never mix their naming, implementations, or test vectors.
5. **BLAKE2 keyed hashing is not automatically equivalent to HMAC-BLAKE2.** If adopting a different MAC primitive, agree on a distinct protocol with separate interoperability, testing, and security review; never swap algorithms merely because both return 32 bytes.

In Java, only algorithm names supported by the actual runtime provider work. Partners writing Go, Node.js, Python, or Java must align on the **HMAC function and input bytes**, independent of library method names.

### Quick selection rules

- **Starting a new server-to-server API:** HMAC-SHA-256, full tag, 32-byte random key, standardized encoding.
- **Formal requirement for SHA-384/SHA-512:** use when both sides support it and share test vectors; consider overhead rather than silently switching to SHA-256.
- **Must retain legacy SHA-1 clients:** set a sunset deadline, strictly bind the algorithm to the legacy key/version, monitor, and migrate keys; never implement "try every algorithm until one matches."
- **Third party requests SHA3:** verify library versions, providers, naming conventions, and test vectors; never pick a newer algorithm merely because its name sounds modern.

## 4. Design the key before designing the signature header

### 4.1 Entropy matters more than a long-looking string

For HMAC-SHA-256, a **32-byte random key from a cryptographic random number generator** is strong practice. Never use guessable passwords, customer names, short tokens, timestamps, or default configuration strings as shared secrets.

Example key generation on the provisioning side in Java:

```java
import java.security.SecureRandom;
import java.util.Base64;

byte[] secret = new byte[32]; // 256 bits
new SecureRandom().nextBytes(secret);

// Base64 only transports/stores bytes; it adds no entropy.
String encodedForSecureProvisioning =
        Base64.getEncoder().encodeToString(secret);
```

The Base64 line is an **illustrative key representation example**: never print `encodedForSecureProvisioning` to logs or consoles. Deliver keys to server-to-server clients via a secure secret-provisioning channel; store them in a secret manager/KMS/HSM or equivalent secure store. When computing HMAC, both sides must decode the **exact same key bytes** from storage format.

Never take a human password and convert it directly to UTF-8 bytes as a secret. If the source material is only a passphrase, key management and a dedicated KDF must be separately engineered. Generating random keys dedicated to request authentication is far better.

### 4.2 Isolate keys by scope of use

Use distinct keys per **client/application**, environment, service, or security context as appropriate. Never share one secret across production and staging, across unrelated tenants, or between HMAC requests and another token mechanism.

If one backend serves multiple hosts/audiences, clearly separate which endpoints a key may access. You can restrict `keyId` by audience/service in server metadata or include normalized audience in the canonical request. Otherwise, a request valid at one target risks being replayed against another when secrets and contracts are shared.

### 4.3 Key ID is an identifier, not proof

The client sends `X-HMAC-Key-Id: merchant-42:v3` so the server can locate the right secret and metadata. Only after the HMAC validates, timestamp/nonce pass, and the key is authorized for verification does the server derive the principal `merchant-42`.

Example server-side metadata:

| keyId | Algorithm | Status | Principal | Scope |
| --- | --- | --- | --- | --- |
| `merchant-42:v3` | `HmacSHA256` | Active | `merchant-42` | `payments-api/prod` |
| `merchant-42:v2` | `HmacSHA256` | Verify-only until transition cutoff | `merchant-42` | `payments-api/prod` |
| `merchant-99:v1` | `HmacSHA512` | Active per dedicated contract | `merchant-99` | `payments-api/prod` |

This table illustrates metadata only; **permissions** such as `payments:create` or access to a specific account must come from separate server-side policy. Having a valid key never implies permission to act on every resource.

## 5. Tag length, encoding, and interoperability

### 5.1 Use full tags unless explicit truncation is required

With HMAC-SHA-256, the computed value is **32 bytes**. Using standard RFC 4648 Base64 with `=` padding per specification, the transmitted string is **44 characters**. HMAC-SHA-384 has a 48-byte tag → 64 Base64 chars; HMAC-SHA-512 has a 64-byte tag → 88 Base64 chars.

```text
macBytes = HMAC_SHA256(secretBytes, canonicalRequestUtf8Bytes) // 32 bytes
signatureHeader = Base64_Standard_WithPadding(macBytes)         // 44 chars
```

**Make no mistake:** Base64 is merely encoding, not hashing or encryption. Hex encoding is also valid if agreed upon by both sides, turning 32 bytes into 64 hex chars. Base64URL (`-` and `_`) is a distinct variant from standard Base64 (`+` and `/`); never mix them arbitrarily.

If the contract uses **truncated HMAC**, explicitly specify length `t` (e.g., 16-byte = 128-bit tag) and taking the **first `t` bytes of the full tag**, then check length before comparing. For a `t`-bit pseudorandom tag, the probability of guessing right within `q` independent trials is roughly `q / 2^t` under appropriate security assumptions. Truncated tags reduce signature-guessing resistance; apply rate limiting and evaluate request volume, key lifetimes, and compliance rules. **Do not truncate tags just to save a few dozen bytes in an HTTP header.**

Never simultaneously accept arbitrary 16-, 20-, 32-, or 64-byte tags for the same key, as that opens uncontracted downgrade paths. When choosing full-tag HMAC-SHA-256, the server accepts **exactly 32 bytes**.

### 5.2 Canonical encoding must have a single interpretation

An illustrative convention:

| Component | Contract rule |
| --- | --- |
| `X-HMAC-Signature` | Standard padded Base64 encoding the full HMAC tag. |
| `X-HMAC-Key-Id` | Single value identifying the key in the server table. |
| `X-HMAC-Timestamp` | Unix epoch seconds, standard decimal integer, signed in canonical request. |
| `X-HMAC-Nonce` | High-entropy random string, fresh per request, signed in canonical request. |
| Method | Uppercase such as `POST`, `GET` per agreed rules. |
| URI | Raw path/query at verification point; clearly specify percent-encoding, duplicate queries, and ordering. |
| Signed headers | Fixed list with clear trim/case/duplicate rules. |
| Body | Hash of **raw body bytes**; never re-serialize JSON before hashing. |
| Canonical bytes | UTF-8, `LF` line separator, no trailing blank line unless required by contract. |

Algorithm and tag encoding must be tied to the **contract version**, rather than letting clients guess. In particular, two JSON bodies with identical meaning can differ in bytes due to whitespace or field ordering, yielding different HMACs.

## 6. Lock down algorithm selection to prevent downgrade

### 6.1 Mistake: trusting a client-declared algorithm header

Dangerous pattern:

```text
Client sends X-HMAC-Algorithm: HmacSHA1
Server reads this header, tries HmacSHA1
If no match, server proceeds to try HmacMD5 or HmacSHA256
```

When a system lets a client select a weak algorithm or **falls back across multiple algorithms**, the server ceases to enforce cryptographic policy. Even if a weak algorithm cannot be forged immediately, this opens downgrade surfaces, contract drift, misconfigurations, and uncontrolled maintenance risk.

**Right approach:** `keyId` is strictly a lookup key. The **server** decides which keys are permitted to verify and which algorithm binds to each key.

```mermaid
flowchart TD
    A[Receive signed request] --> B[Validate keyId, format, timestamp]
    B --> C[Look up server-managed key metadata]
    C --> D{Key permitted to verify?}
    D -- No --> X[Reject]
    D -- Yes --> E{Algorithm in allowlist for key/version?}
    E -- No --> X
    E -- Yes --> F[Build canonical request per contract]
    F --> G[Compute HMAC using metadata algorithm]
    G --> H{Tag valid encoding, length, and matches?}
    H -- No --> X
    H -- Yes --> I[Atomically reserve nonce]
    I --> J{Nonce fresh?}
    J -- No --> X
    J -- Yes --> K[Build authenticated principal]
    K --> L[Authorization per action and resource]
```

If interoperability forces having `X-HMAC-Algorithm`, that field must **match server metadata exactly** and be protected by the signing contract; never treat it as an override of policy. A simpler approach omits that header, sending only `keyId` and protocol version while mapping the algorithm server-side.

### 6.2 Binding algorithm and version into the signed message

Domain separation can use a fixed prefix:

```text
HMAC-REQUEST/V1
HMAC-SHA256
POST
/v1/payments?expand=detail
x-hmac-key-id:merchant-42:v3
x-hmac-timestamp:1795838400
x-hmac-nonce:2cbe36cfeb154e97b838d5b2462d96d1
content-type:application/json
body-sha256:<hex-sha256-of-raw-body>
```

Lines with `<...>` are markers **to be replaced with real values**, not literal text when signing. To sign, join lines with `LF`, with no trailing `LF` (in this example), UTF-8 encode, and compute HMAC over the canonical bytes.

The `HMAC-REQUEST/V1` prefix and `HMAC-SHA256` line separate versions and protocol contexts; you **must still verify the algorithm via server metadata**. The prefix never authorizes blind verification with whatever algorithm a client claims. If the body digest fixes SHA-256, document clearly that **body SHA-256** and the **internal HMAC hash** are separate contract choices that can be versioned independently when the protocol is designed for it.

Do not fold URI normalization rules into the HMAC function: that belongs to **canonicalization**; HMAC simply takes an exact byte array. A change in how raw queries, `%2F`, `+`, or duplicate headers are normalized can break tags or cause gateway/backend resource confusion.

## 7. Java 17+ example: signing and verifying with the provisioned algorithm

The example uses **standard Java JCA**, requiring no external libraries. Two sides are separated:

- Client/fixture signs using predetermined HMAC-SHA-256.
- Server verifies HMAC using the **algorithm bound to the key in the server-side registry**, allowing only HMAC-SHA-256 and HMAC-SHA-512 in the demo. **These two options merely illustrate configurability**, not a recommendation to enable SHA-512 broadly when SHA-256 suffices.

### 7.1 Generating the signature on the client or in a test fixture

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacSigner {
    private HmacSigner() {}

    public static String signSha256(
            byte[] secretBytes, String canonicalRequest) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secretBytes, "HmacSHA256"));
            byte[] tag = mac.doFinal(
                    canonicalRequest.getBytes(StandardCharsets.UTF_8));
            // Standard RFC 4648 Base64, with padding.
            return Base64.getEncoder().encodeToString(tag);
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException("HMAC configuration error", e);
        }
    }
}
```

`canonicalRequest` must be assembled using published **protocol rules** before calling `signSha256`. Never convert a JSON object to an arbitrary string and sign it; never substitute parsed/re-serialized JSON for `rawBody` if the contract hashes raw bytes.

### 7.2 Server-side verification: algorithm is an attribute of the key

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Instant;
import java.util.Base64;
import java.util.Optional;
import java.util.Set;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

record VerificationKey(
        String keyId,
        String algorithm, // "HmacSHA256" or "HmacSHA512"
        SecretKey secret) {}

interface VerificationKeyStore {
    // Returns only keys still permitted to verify at time now.
    // All metadata comes from the server, never from HTTP headers.
    Optional<VerificationKey> findActive(String keyId, Instant now);
}

final class HmacSignatureVerifier {
    private static final Set<String> ALLOWED =
            Set.of("HmacSHA256", "HmacSHA512");

    private final VerificationKeyStore keys;

    HmacSignatureVerifier(VerificationKeyStore keys) {
        this.keys = keys;
    }

    boolean verify(
            String keyId,
            String signatureBase64,
            byte[] canonicalRequestBytes,
            Instant now) {

        if (keyId == null || keyId.length() > 128
                || !keyId.matches("[A-Za-z0-9._:-]{1,128}")
                || signatureBase64 == null
                || signatureBase64.length() > 128
                || canonicalRequestBytes == null) {
            return false;
        }

        Optional<VerificationKey> found = keys.findActive(keyId, now);
        if (found.isEmpty()) return false;

        VerificationKey key = found.get();
        String algorithm = key.algorithm(); // server-side metadata
        if (!ALLOWED.contains(algorithm)) return false;
        if (!keyId.equals(key.keyId())) return false;

        byte[] supplied;
        try {
            supplied = Base64.getDecoder().decode(signatureBase64);
        } catch (IllegalArgumentException ex) {
            return false;
        }

        // Require standard padded Base64 and a single canonical representation.
        if (!Base64.getEncoder().encodeToString(supplied)
                .equals(signatureBase64)) {
            return false;
        }

        final byte[] expected;
        try {
            Mac mac = Mac.getInstance(algorithm);
            mac.init(key.secret());
            expected = mac.doFinal(canonicalRequestBytes);
        } catch (GeneralSecurityException ex) {
            // Configuration/provider error: fail-closed, alert operations internally.
            throw new IllegalStateException("MAC provider/key error", ex);
        }

        // Demo uses FULL TAG: 32 bytes for SHA-256, 64 for SHA-512.
        if (supplied.length != expected.length) return false;

        // Byte-level MAC comparison, reducing timing leakage.
        return MessageDigest.isEqual(expected, supplied);
    }

    static byte[] canonicalBytes(String canonical) {
        return canonical.getBytes(StandardCharsets.UTF_8);
    }
}
```

The server example above **only performs signature verification**. A complete HTTP adapter and authenticator must also perform these steps:

1. Enforce body/header size limits; reject duplicate/ambiguous header values; build the **canonical request** per contract from method, raw path/query, signed headers, and raw body hash. Any version/algorithm name appearing in the canonical string must also match key metadata.
2. Parse and verify timestamp falls inside the allowed window using a **trusted server clock**, e.g., ±300 seconds. Both timestamp and nonce must genuinely appear in the signed message.
3. After `verify(...)` returns `true`, **reserve the nonce** via an atomic operation in a store shared across replicas, e.g., Redis `SET ... NX EX ...`; reject duplicate nonces and **fail-closed** if the store errors.
4. Only after the steps above succeed, bind the **authenticated principal** from server metadata; then check scope, tenant/resource, ownership, and business rules. Never assume a client is authorized merely because `keyId` contains a tenant name.
5. Never write shared secrets, full signatures, or sensitive bodies to logs. Unsupported algorithms or misconfigured providers are configuration errors that must block processing and raise alerts.

An application may permit only `HmacSHA256`, narrowing `ALLOWED` to a single element. Never accept an `algorithm` input from the client and pass it straight into `Mac.getInstance(algorithm)`.

### 7.3 Why compare bytes rather than arbitrary strings?

Wrong patterns:

```java
// WRONG: invites multiple equivalent encodings, or improper comparison.
return expectedBase64.equals(clientBase64);

// WRONG: loop returning immediately on first mismatching byte leaks timing info.
for (int i = 0; i < expected.length; i++) {
    if (expected[i] != supplied[i]) return false;
}
```

Decode Base64 per contract, validate expected length, and compare byte arrays using `MessageDigest.isEqual` or an equivalent cryptographic comparison primitive in your chosen library. This is **one part** of mitigating timing leaks; key-lookup latency, distinguishable error messages, and attempt rate limits must still be controlled. Safe comparison does not fix leaked secrets or ambiguous canonicalization.

## 8. Replay protection and gateways: a strong algorithm is only one layer

### 8.1 Timestamp and nonce are mandatory contract fields for replay defense

An attacker observing **a single signed request** can resend it verbatim without computing a new HMAC. Picking HMAC-SHA-512 over SHA-256 **cannot stop replay**. The server needs:

- Signed timestamp, typically epoch **seconds**, with a defined acceptance window.
- Unique random nonce, also signed.
- **Atomic put-if-absent** for the principal/key + nonce pair in a shared store. Never perform separate `GET` then `SET`.
- Nonce TTL covering **the entire period the request could remain valid**. For a symmetric ±`W` window, the window span can be `2W`; add headroom for clock skew and latency per policy.
- A **separate** idempotency key for side-effecting operations like creating payments, since two valid requests with distinct nonces can still represent the same business intent.

If the nonce store fails or the server clock drifts out of healthy bounds, the system must enforce a **fail-closed** policy rather than bypassing replay checks to "keep the API up."

### 8.2 Proxies/gateways can alter data before HMAC computation

Common mutations: rewriting `/v1/%2F` to `/v1//`, reordering queries, decoding `+`, changing `Host`, folding duplicate headers, adding/stripping whitespace, decompressing gzip bodies, or parsing and re-serializing JSON.

There are two primary architectural choices:

1. **Verify at the gateway before defined transformations:** the gateway passes the verified principal to the backend over a trusted channel and strips client-supplied identity headers. The backend still performs resource-level **authorization**.
2. **Verify at the backend:** the gateway must forward signed components verbatim or pass protected original request metadata per contract. The backend never trusts "original URI" or "verified client" headers sent from the internet.

When debugging signature failures, inspect **canonical bytes on each side** (without logging secrets or sensitive bodies), HMAC algorithm, key/version, tag encoding, and gateway behavior. Never assume increasing tag length or switching to SHA-512 will resolve URI/body canonicalization bugs.

## 9. Planned algorithm migration and key rotation

Migration usually arises from evolving organizational standards, client/SDK changes, or deprecating legacy algorithms. Controlled **algorithm agility** means being able to upgrade versions while knowing precisely which key uses which algorithm—not accepting whatever a client picks.

Example migrating from legacy HMAC-SHA-1 to HMAC-SHA-256:

1. **Publish a new contract**, specifying `HMAC-REQUEST/V2`, `HMAC-SHA256`, encoding, raw target, headers, body digest, timestamp/nonce, and test vectors. Never silently alter behavior of the same version.
2. **Create new keys** per client (e.g., `merchant-42:v4`) with strong random secrets; server metadata binds `v4` to HMAC-SHA-256. Never reuse the old secret whenever avoidable.
3. **Provision secrets securely** and update clients to sign under the new version. Permit a bounded parallel window with **two distinct key IDs** per approved policy.
4. **Server verifies strictly one algorithm per key ID**; never "if SHA-256 fails, try SHA-1." Configure old keys strictly for verification within the required scope/cutoff; revoked keys must be rejected.
5. **Monitor usage by key/version:** HMAC failures, traffic from unmigrated clients, latency, and gateway canonicalization errors. Never log secrets or full MACs.
6. **Close the migration window**, disable old keys, and remove the old algorithm from the allowlist once dependencies drop to zero. Test blocking legacy clients and verify **policy-controlled** rollback mechanisms without enabling blind fallback.

If the system already uses HMAC-SHA-256 properly and only needs **routine key rotation**, there is no need to change the algorithm. Key rotation swaps secrets/`keyId` and lifecycle states; changing algorithms alters cryptography/contracts (and potentially tag size). Track those two changes separately.

### Pre-release decision table

| Question | Verifiable decision |
| --- | --- |
| Which primitive to choose? | HMAC-SHA-256 (default) or another approved algorithm supported by both sides. |
| Where do keys come from? | CSPRNG, strong entropy, stored/transmitted via secure stores and channels. |
| Who decides the algorithm? | **Server-side** key metadata and allowlist, not self-declared headers. |
| How long is the tag? | Full tag by default; if truncated, fix exact byte length and assess risk. |
| How is the tag transmitted? | Single encoding, e.g., standard padded Base64; strict format validation. |
| Which bytes are signed? | Canonical request with version, method, raw URI, required headers, and body hash per contract. |
| How is replay prevented? | Signed timestamp + signed nonce, atomic reservation, and sufficient TTL in a shared store. |
| How do key expiration/rotation work? | Versioned `keyId`, verification state, revocation cutoff, telemetry, migration window. |
| Where does authorization happen? | After authentication completes; server checks permissions by action, tenant, and resource. |
| Does the proxy preserve data accurately? | Tested live across the gateway, HTTP versions, query/percent-encoding, and raw bodies. |

## 10. Testing algorithms with test vectors and attack scenarios

### 10.1 Independent test vector for HMAC-SHA-256

A well-known test vector from **RFC 4231 (test case 1)**, using ASCII message bytes, **unrelated to HTTP canonicalization**:

```text
key (hex): 0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b
data (ASCII): Hi There
HMAC-SHA256 expected (hex):
b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7
```

You can run the following Java test snippet (Java 17+):

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Arrays;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

byte[] key = new byte[20];
Arrays.fill(key, (byte) 0x0b);

Mac hmac = Mac.getInstance("HmacSHA256");
hmac.init(new SecretKeySpec(key, "HmacSHA256"));
byte[] actual = hmac.doFinal("Hi There".getBytes(StandardCharsets.US_ASCII));

byte[] expected = java.util.HexFormat.of().parseHex(
        "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7");
if (!MessageDigest.isEqual(expected, actual)) {
    throw new AssertionError("RFC 4231 test vector mismatch");
}
```

The repeated `0x0b` key is strictly a **test vector**, not a production key-provisioning practice. This vector verifies the HMAC computation independently; to test end-to-end HTTP authentication, add **canonical request test vectors** agreed upon by both client and server.

### 10.2 Protocol test matrix

| Case | Action | Expected |
| --- | --- | --- |
| H01 — Golden vector | 20-byte `0x0b` key, data `Hi There`. | HMAC-SHA-256 produces the exact RFC 4231 hex string. |
| H02 — Valid full tag | Active SHA-256 key, valid canonical string, exact 44-char Base64. | Signature verification succeeds. |
| H03 — Wrong signature | Flip one byte of tag after signing. | Verification fails. |
| H04 — Wrong key | Same request signed with a different secret. | Verification fails. |
| H05 — Unexpected truncation | Send first 16 bytes of HMAC-SHA-256 tag when contract requires 32 bytes. | Rejected for wrong length; never auto-allow truncated tags. |
| H06 — Different encoding | Send hex or Base64URL with `-`/`_` or stripped padding when contract requires standard padded Base64. | Non-conforming encodings rejected; if strings happen to be identical to standard Base64, there is no difference to detect. |
| H07 — Client picks algorithm | Send `X-HMAC-Algorithm: HmacSHA1` for a key with metadata `HmacSHA256`. | No downgrade; reject if header violates contract or ignore as untrusted data per policy. |
| H08 — Key/version mismatch | Change `keyId` to a SHA-512 key while keeping SHA-256 tag. | Verification fails; no algorithm fallback. |
| H09 — Rotation | Exercise old/new keys per cutoffs and statuses. | Only keys permitted to verify with matching algorithm succeed; revoked keys fail. |
| H10 — Alter method or URI | Sign `POST /v1/payments` then change to `DELETE` or different query/path. | Invalid signature when those components are signed per contract. |
| H11 — Alter body | Change amount or merely JSON whitespace after signing. | Invalid signature when signing raw-body digest. |
| H12 — Replay | Send the same signed request twice inside timestamp window. | First may succeed; second blocked by atomic nonce store. |
| H13 — Clock/nonce store failure | Clock drifts outside health threshold or nonce store goes down. | Never skip replay checks; fail-closed. |
| H14 — Gateway mutation | Test `%2F` paths, duplicate query keys, UTF-8/gzip bodies through gateway. | Verification point builds matching canonical bytes; mismatches rejected with diagnostics. |
| H15 — Missing permission | Client has valid HMAC yet calls a merchant/tenant outside its grant. | Authentication may pass; authorization blocks (e.g., `403`). |
| H16 — Cross-language | Same secret bytes/canonical bytes across Java, Go/Node/Python. | Identical HMAC bytes and tag encoding, independent of serializer/framework. |

Integration tests should use **deterministic timestamps and nonces in test vectors**, with one shared canonical definition including `LF` or chosen rules. When benchmarking throughput, measure latency/CPU at the verification point and nonce-store overhead too; avoid benchmarking only `Mac.doFinal` and assuming the whole API scales identically.

## 11. Case study and self-check questions

**Scenario:** An API currently supports `merchant-A:v1` with `HmacSHA1`. The engineering team wants to add `merchant-A:v2` with `HmacSHA256`, yet the new code reads `X-HMAC-Algorithm` from the request and tries SHA-256 then SHA-1 sequentially "for easy compatibility." Clients also self-send `X-Tenant-Id` in a header.

**Task:** Identify at least four flaws and fix the design.

**Suggested solution:**

1. Never select the algorithm from a client-supplied header: map **`keyId → algorithm + secret + status + principal`** on the server.
2. Never try multiple algorithms on the same key/request: enforce **strictly one algorithm per key metadata**; keep `v1` only within a bounded migration window, and give `v2` a fresh random secret.
3. Bind algorithm/protocol version into the canonical contract, specify exact tag length/encoding, and test across clients.
4. Timestamp and nonce must be signed; use an atomic nonce store with sufficient TTL to block replays.
5. Client-sent `X-Tenant-Id`, even when signed, does not equal permission: map the principal and enforce **tenant/resource authorization**.
6. Test gateway path/rewrites, monitor old-key usage, and completely revoke it after migration.

**Self-check:**

1. Why cannot `SHA-256(request)` replace `HMAC-SHA-256(secret, request)`?
2. For a full HMAC-SHA-256 tag, how many tag bytes and how many standard padded Base64 characters must be received?
3. Why does a 64-byte SHA-512 output not prove an API has "512-bit security" when the secret has only 256 bits of entropy?
4. If a client sends `X-HMAC-Algorithm: HmacSHA1` while key metadata specifies `HmacSHA256`, how should the server decide?
5. Can you reuse the same secret to sign two different services without binding audience? What risk arises?
6. When key `v3` uses SHA-256, why should you not fall back to SHA-1 if signature verification fails?
7. If a proxy rewrite alters the raw query, does switching from SHA-256 to SHA-512 resolve the mismatch?
8. If the signature is valid yet the nonce was already used or the principal lacks permission to access the resource, which controls handle each case?

**Remember:** For new HTTP request authentication, **HMAC-SHA-256 + 256-bit random secret + full 32-byte tag** is a solid starting point for most systems. Lock down **algorithm per key/version on the server**, canonicalize **canonical request bytes** properly, verify **timestamps/nonces**, protect across **proxies/gateways**, and enforce **independent authorization** after authentication. These decisions matter far more than simply picking the hash function with the largest output size.
