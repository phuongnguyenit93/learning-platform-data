# Constant-Time Comparison When Verifying HTTP Request HMAC Signatures

## 1. A Valid HMAC Can Still Be Verified Insecurely

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, an HTTP client creates a signature using a **shared secret** and a **canonical request**. The canonical request may include the method, raw URI/query, signed headers, timestamp, nonce, and SHA-256 of the raw body. The server must reconstruct the same bytes, use the secret matching the key ID to compute the HMAC and verify the signature, then check replay protection before creating a principal for **authorization**.

Many developers choose `HmacSHA256` properly, generate a random nonce, and canonicalize the request accurately, yet at the end of the pipeline check the signature using a comparison that **stops immediately at the first mismatched character or byte**:

```java
// UNSAFE example when used to verify a sensitive MAC:
static boolean insecureEquals(byte[] expected, byte[] received) {
    if (expected.length != received.length) return false;
    for (int i = 0; i < expected.length; i++) {
        if (expected[i] != received[i]) {
            return false; // timing may depend on mismatched byte position
        }
    }
    return true;
}
```

If the application responds sooner when the first byte is wrong and later when more leading bytes match, execution time can become a **timing side channel**. In an environment with enough attempts, resolution, and measurement capability, an attacker can use that difference to gradually guess bytes of the expected tag. This is a form of **timing oracle**: the application leaks a small amount of information about a secret through **response time**, not through response content.

**Constant-time comparison** aims to eliminate branches dependent on **secret MAC content** during the comparison step: instead of stopping at a mismatched byte, use a primitive designed to inspect all bytes of a known-size tag without letting **the position of the differing byte** dictate the work performed.

For Java 17+, the practical choice is:

```java
boolean valid = java.security.MessageDigest.isEqual(
        expectedMacBytes, receivedMacBytes);
```

However, calling `MessageDigest.isEqual` alone is **not enough** to make an entire HTTP endpoint “constant-time.” You must still address tag size, Base64, canonical requests, key lookup, caching, infrastructure errors, replay protection, and especially not conflating **authentication** with **authorization**.

> **Principle:** Compare **raw MAC bytes** using an appropriate primitive, with algorithm and tag size **pinned by the server**; do not compare Base64/hex strings with ordinary string comparison APIs. Do not write a custom “constant-time” function when the cryptographic library already provides an appropriate primitive.

This lesson, **“Constant-Time Comparison”** in the **“Constant-time comparison”** chapter, explains the threat model, the limits of constant-time comparison guarantees, Java 17 implementation, input errors, and security testing for HMAC request authentication.

### Learning Objectives

After this lesson, you can:

1. Explain why `String.equals`, `Arrays.equals`, or an early `return false` loop **should not** be used for sensitive HMAC verification.
2. Distinguish **constant-time tag comparison** from overall server latency, request parsing, and key lookup.
3. Decode a Base64 signature per contract, require a **full-length HMAC tag**, and compare **bytes** using the appropriate Java 17 API.
4. Understand the significance of parameter order in `MessageDigest.isEqual(expected, supplied)` and length/format branches.
5. Design a **fail-closed** verifier that selects secret/algorithm/canonical version from server-side metadata without fallbacks.
6. Test MAC mismatches at the first/middle/last byte; do not use uncontrolled timing benchmarks to “certify” security.
7. Properly integrate HMAC with timestamp/nonce, key rotation, proxies/gateways, authorization, and idempotency.

## 2. Threat Model: What Does an Attacker Know and Observe?

Assume a partner client holds the secret; the attacker does **not** have the secret, but can send HTTP requests to the API and observe:

- HTTP status codes and response bodies;
- response times, potentially including network jitter;
- differences between a request with a signature wrong at the first byte, wrong at a middle byte, or wrong only at the last byte;
- occasionally different headers/traces/debug output across error types;
- the ability to call the API repeatedly under a public or harvested key ID.

HMAC-SHA256 produces a **32-byte** tag. Cryptographically, guessing an **entire** valid tag without the secret is infeasible at standard security margins. Yet if an API compares bytes left-to-right and stops at the first mismatch, **the number of matching prefix bytes** can affect timing. An attacker may attempt to exploit that signal via repeated queries and statistical analysis.

### 2.1 Why “Unpredictable Network Latency” Is Not a Defense Mechanism

On the real Internet, network jitter, caches, GC, schedulers, TLS, and load balancers can obscure tiny differences. That **makes exploitation harder**, but it creates no security guarantee because:

- Attackers can take **many measurements** and reduce noise statistically.
- On internal networks, the same host, or between services, latency can be much more stable.
- A runtime/JIT/CPU change or different deployment can make differences more pronounced.
- Latency does not come only from the loop; response generation, error parsing, caches, and retries can leak other signals.

Never rely on the assumption that “nobody can measure a few nanoseconds over the network” to justify using a secret-dependent comparison. Use standard primitives and limit request attempts as well.

### 2.2 Exact Boundaries of the Problem

Many different things can cause timing differences:

| Source of Timing Difference | Depends on Secret Info? | How to Handle |
| --- | --- | --- |
| Comparing MACs with a loop exiting at the first wrong byte | May depend on **matching MAC prefix** | Use a timing-safe comparison primitive on **two full raw tags**. |
| Malformed Base64 signature, wrong length, missing padding | Based on **input known/controlled by attacker** | Reject early to block corrupt data and DoS; not a secret comparison. |
| Key ID missing from registry | Can leak **key ID existence** if response or timing differs | Normalize public errors, rate-limit lookups, evaluate anti-enumeration. |
| Key is REVOKED/EXPIRED | Potentially sensitive status metadata | Key policy and generic error messages; cache/invalidation. |
| Canonical request contains large body | Hash time depends on **byte count** | Enforce size limits, streaming, quotas; do not force equal timing for all requests. |
| Timestamp outside window | Processing time may vary by check branch | Use only as a preflight reject without leaking key/identity; replay check after MAC. |
| Authorization denies tenant/resource | May have different DB query times | This stage is **after authentication**; assess side channels and BOLA/IDOR separately. |

**There is no requirement that all HTTP requests have identical latency.** The core goal of constant-time comparison is preventing **expected tag content** from causing exploitable variations in comparison time.

### 2.3 Constant-Time Comparison Does Not Replace End-to-End Protection

An HMAC request can pass comparison yet still:

- be **replayed** if the server does not check nonce/timestamp;
- be self-signed by a valid client attempting to access an **unauthorized tenant**;
- have its URI/headers/body modified by a proxy while verifier and router interpret them differently;
- use a revoked key if metadata caches are stale;
- cause duplicate business actions if the client re-signs a retry with a new nonce without idempotency.

Therefore, place the MAC comparison primitive inside a verifier with complete controls rather than treating it as a “silver-bullet security fix.”

## 3. What Does Constant-Time Mean in the Context of HMAC Tags?

Conceptually, a timing-safe comparison should perform an amount of work **independent of the first differing byte**. Given two tags of the same fixed length, we do not want:

```text
expected:  A1 B2 C3 D4 E5 ... (32 bytes)
supplied1: FF B2 C3 D4 E5 ...  -> returns immediately at byte 0
supplied2: A1 B2 C3 D4 FF ...  -> iterates over many more bytes
supplied3: A1 B2 C3 D4 E5 ...  -> runs to completion
```

An intuitive algorithmic pattern is:

```text
diff = 0
for i from 0 to TAG_LENGTH-1:
    diff |= expected[i] XOR supplied[i]
return diff == 0
```

This illustration shows why you must **not return early on a mismatched byte**. However, you **should not copy this as a production primitive** and claim it is strictly constant-time, because JIT/optimizers/CPUs, length handling, data types, and surrounding branches can alter timing characteristics.

### 3.1 Fixed Work Based on Tag Length, Not Tag Content

Full tag size is a **public protocol parameter**. For a full HMAC-SHA256 tag, the expected MAC is 32 bytes. A fixed-contract verifier can:

1. Reject transport signatures with wrong length/characters.
2. Strictly Base64-decode.
3. Reject tags that are not 32 bytes.
4. Compute expected HMAC-SHA256 using the secret of a key ID permitted to verify.
5. Use a timing-safe comparison primitive for **two 32-byte tags**.

Steps 1–3 branch on **input format sent by the attacker**, not the secret HMAC prefix. What must be avoided is cutting comparison short when the first byte of the two 32-byte arrays differs.

**Note:** If a protocol intentionally allows MAC truncation, such as a 16-byte tag, truncation/byte count must be specified as **a dedicated protocol version** with security-bound analysis, never by accepting “any matching prefix” just because it arrived as shorter Base64.

### 3.2 Do Not Compare Base64 or Hex Strings Directly

Approach to avoid:

```java
String expectedBase64 = Base64.getEncoder()
        .encodeToString(expectedMac);
return expectedBase64.equals(receivedSignature);
```

`String.equals` may exit early or use optimizations without timing-safe guarantees for cryptographic secrets. `Arrays.equals(byte[], byte[])` should likewise not be chosen over a dedicated primitive merely for convenience. HMAC signatures are transported as text, but the cryptographic check should be:

```text
receivedSignatureText  --strict Base64 decode--> receivedMacBytes
canonicalRequestBytes  --HMAC with trusted key--> expectedMacBytes
expectedMacBytes --timing-safe bytes comparison--> receivedMacBytes
```

Comparing text can also create ambiguity between padded Base64, Base64URL, and non-canonical variants. Enforce a **single** representation per the contract.

## 4. Java 17: What Does `MessageDigest.isEqual` Actually Guarantee?

The JDK provides:

```java
boolean isMatch = java.security.MessageDigest.isEqual(
        expectedMac, suppliedMac);
```

In Java 17, this API is used for digest/MAC comparisons. The API documentation describes comparison behavior whose processing time **does not depend on the byte contents** of the two arrays, under the size/input conditions published by the implementation. For fixed-size expected tag arrays, this is the preferred standard choice over hand-rolled loops.

### 4.1 Correct Parameter Order: Expected First, Supplied Second

```java
byte[] expected = hmacSha256(secretKey, canonicalBytes); // 32 bytes
byte[] supplied = decodeAndValidateSignature(signatureHeader); // 32 bytes

boolean ok = MessageDigest.isEqual(expected, supplied);
```

A notable technical detail in the JDK 17 documentation: computation time is described in terms of **the length of the first parameter** (named `digesta` in the API), not the contents of the two arrays. Therefore:

- Put the **expected MAC** determined by the server’s algorithm as the first argument.
- For full HMAC-SHA256 tags, expected is always **32 bytes**.
- Validate that the supplied tag is strictly **32 bytes** per contract before comparing.
- Do not swap arguments arbitrarily if a code path lets the attacker pick the length of the first argument.

This **does not let you claim the entire server request’s latency is constant-time**, because Base64 parsing, key lookup, body hashing, nonce handling, and database calls still take varying amounts of time.

### 4.2 Null Cases and Differing Lengths

Do not design a verifier assuming `null` or wrong-length arrays are secretly compared in “constant time.” Transport validation should enforce:

```text
expectedMac.length == 32
receivedMac.length == 32
expectedMac != null
receivedMac != null
```

If the signature header is missing, malformed, or exceeds limits, reject **before** computing/comparing the MAC per policy. This is a **public structural check** of the protocol. Never accept truncated or overlong signatures by comparing only a 32-byte prefix and ignoring the rest.

### 4.3 “Content-Independent” Does Not Mean Equal CPU Cycles

Even with a timing-safe primitive, measured response times can fluctuate due to:

- JVM warmup/JIT, GC, scheduling, CPU frequency/turbo, and OS background work;
- body length, key-state caches, HMAC providers, and I/O paths;
- branching on format errors or key lookup prior to comparison;
- response construction or quota handling after comparison.

Good practice is to use the JDK-supported API and **test/verify the entire design under the real runtime/protocol**, never assuming that a few microbenchmarks showing no difference constitute a cryptographic proof. Timing tests are tools for detecting anomalies, **not absolute proof that every execution path is constant-time**.

## 5. Locking Down the HMAC Contract Before Comparing

This lesson uses an illustrative protocol named `HMAC-REQUEST/COMPARE-V1`. It is not a universal standard HMAC format for every API; the goal is to show where constant-time comparison fits in a byte-exact contract.

### 5.1 Sample Request

```http
POST /v1/payments?order=o-71 HTTP/1.1
Host: payments.example.test
Content-Type: application/json
X-HMAC-Key-Id: merchant-42:k7
X-HMAC-Timestamp: 1795838400
X-HMAC-Nonce: 4b55f5b2e2fd42fb9dca65b8e6c1d902
X-HMAC-Signature: <full-32-byte-HMAC-SHA256-as-padded-Base64>

{"amountMinor":125000,"currency":"VND"}
```

The timestamp and signature here are **illustrative** and must be replaced with current values and an actually computed HMAC. The body does not include the code block’s trailing newline; client and server must agree on the **exact raw body bytes sent**.

### 5.2 The COMPARE-V1 Contract

| Component | Illustrative Rule |
| --- | --- |
| Algorithm | `HmacSHA256` / canonical label `HMAC-SHA256`, not client-selectable. |
| Key | `X-HMAC-Key-Id` looks up exact record in server registry; record pins secret, version, audience, state, and principal. |
| Method | Actual HTTP method `POST`; method override disallowed. |
| URI | **Raw origin-form request target** preserving `/v1/payments?order=o-71`, no rewrites/normalizations outside contract. |
| Audience | `payments-api/prod` from server metadata; do not implicitly trust `Host` or `X-Forwarded-Host`. |
| Content-Type | Singleton header, exact canonical value `application/json`, matching body parsing semantics. |
| Timestamp | `X-HMAC-Timestamp`, Unix epoch **seconds**, canonical decimal, signed. |
| Nonce | `X-HMAC-Nonce`, 16 random bytes formatted as 32 lowercase hex chars, signed. |
| Body digest | SHA-256 of **raw body bytes after HTTP framing**, before content transforms; 64 lowercase hex chars. Demo forbids `Content-Encoding`. |
| Canonical bytes | UTF-8, **10 lines** joined by LF `0x0A`, no trailing LF. |
| Signature | **Full 32-byte tag**, standard padded Base64, 44 characters, one `X-HMAC-Signature`. |
| Comparison | Decode tag matching format/length, compare with `MessageDigest.isEqual(expected, received)`; do not compare Base64 via `String.equals`. |
| Replay | Timestamp/nonce are signed; server checks time window and atomically reserves nonce after HMAC. |
| Authorization | Principal from verified key metadata; check action, tenant/resource separately. |

### 5.3 Canonical Request of Exactly 10 Lines

```text
HMAC-REQUEST/COMPARE-V1
HMAC-SHA256
POST
/v1/payments?order=o-71
audience:payments-api/prod
content-type:application/json
x-hmac-key-id:merchant-42:k7
x-hmac-timestamp:1795838400
x-hmac-nonce:4b55f5b2e2fd42fb9dca65b8e6c1d902
body-sha256:<lowercase-hex-sha256-of-raw-body>
```

The final line must replace the placeholder with the actual SHA-256 of the JSON body, **without** keeping `<...>` characters in canonical bytes. If the body is empty (and the endpoint permits it), SHA-256 is:

```text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

Signing and verification calculation:

```text
bodyDigestHex  = lowercaseHex(SHA256(rawBodyBytes))
canonicalBytes = UTF8(joinWithLF(10_lines_no_final_LF))
expectedMac    = HMAC_SHA256(secretBytes, canonicalBytes)  // 32 bytes
suppliedMac    = strictBase64Decode(signatureHeader)       // must be 32 bytes
accepted       = timingSafeEqual(expectedMac, suppliedMac)
```

If the client signs sorted query parameters while the server signs the raw target keeping order, the MACs will differ. **Never “try another canonicalization” and accept a matching MAC**, as doing so makes authentication policy ambiguous or allows downgrades to a format omitting sensitive fields.

## 6. Validating Signature Transport Before MAC Comparison

Another source of bugs is skipping format validation of the signature header. Treat signature text as untrusted input, **not** pre-normalized cryptographic data.

### 6.1 Choosing a Single Encoding

Under `COMPARE-V1`:

- Algorithm **HMAC-SHA256 full tag**, accepting strictly **32 MAC bytes**.
- Encoding **standard RFC 4648 Base64**, alphabet of alphanumerics, `+`, `/`, and `=` padding.
- 32-byte padded Base64 yields **44 characters**, ending with `=`.
- **Do not** auto-accept hex, Base64URL, whitespace, unpadded strings, or truncated tags.
- Header `X-HMAC-Signature` must appear **exactly once**, without comma-joining two signatures.

Examples of invalid signature headers:

| Header / Error | Reason |
| --- | --- |
| Missing `X-HMAC-Signature` | No tag to verify. |
| `X-HMAC-Signature: abc` | Shorter than 44 characters. |
| Base64 decodes to 16 bytes | Contract does not allow truncated HMAC. |
| Base64URL containing `-` or `_` | Wrong alphabet for COMPARE-V1. |
| Trailing whitespace or newline | Non-canonical encoding; do not auto-trim if contract disallows it. |
| Two signature headers | Ambiguity/duplicate; must reject at HTTP adapter before picking a value. |
| Base64 string with multiple representations of the same bytes | Must enforce **a single canonical representation** (decode then re-encode must match). |

### 6.2 Why Decode-Then-Reencode Is Useful

Some Base64 decoders accept multiple equivalent representations or varying padding cases. If a protocol requires a unique representation, after decoding you can check:

```java
byte[] decoded = Base64.getDecoder().decode(signatureText);
boolean canonicalBase64 =
        Base64.getEncoder().encodeToString(decoded)
                .equals(signatureText);
```

Here `String.equals` is used to **verify canonicality of the attacker-supplied encoding itself**, **not** to compare against a secret expected MAC. Hence it is **not a MAC check** and does not leak prefixes of `expectedMacBytes`. Afterward, use `MessageDigest.isEqual` to compare **raw MAC bytes**.

Keep these two operations distinct:

```text
String.equals(reEncode(attackerInput), attackerInput)
  -> validation of public input, not checking a secret MAC.

String.equals(base64(expectedSecretMac), attackerInput)
  -> comparing secret MAC values via strings, DO NOT do this.
```

### 6.3 Limiting Header Size to Prevent DoS

An attacker could send megabyte-long signature headers to force server allocation/parsing. Enforce size limits **at HTTP ingress** and right inside the verifier. For full padded Base64 HMAC-SHA256, only accept exactly 44 characters; format errors can be rejected early. Do not spend extra resources trying to “equalize response times” for structurally invalid input.

## 7. Java 17+: Verifier Checking Tags with a Timing-Safe Primitive

Here is a Java class using **standard JCA** for a full-tag HMAC-SHA256 contract. It takes `canonicalBytes` **built by the server itself**, a secret key retrieved via **trusted server metadata**, and `signatureText` from a single HTTP header.

### 7.1 The `HmacTagComparisonV1` Class

```java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Base64;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class HmacTagComparisonV1 {
    private static final int TAG_BYTES = 32;
    private static final int PADDED_BASE64_CHARS = 44;

    private HmacTagComparisonV1() {}

    /**
     * Returns true only when the header is a full HMAC-SHA256 tag, standard
     * padded Base64, and the MAC matches the expected value computed from canonicalBytes.
     *
     * Callers must:
     * - verify the key is permitted to verify under server-side policy;
     * - derive canonicalBytes from the real HTTP request, not client-supplied data;
     * - confirm the signature header appears exactly once;
     * - complete timestamp/nonce + authorization in subsequent steps.
     */
    public static boolean verify(
            SecretKey trustedKey,
            byte[] canonicalBytes,
            String signatureText) {

        Objects.requireNonNull(trustedKey, "trustedKey");
        Objects.requireNonNull(canonicalBytes, "canonicalBytes");

        // Public format of COMPARE-V1, independent of secret MAC.
        if (signatureText == null
                || signatureText.length() != PADDED_BASE64_CHARS) {
            return false;
        }

        final byte[] received;
        try {
            received = Base64.getDecoder().decode(signatureText);
        } catch (IllegalArgumentException malformed) {
            return false;
        }

        if (received.length != TAG_BYTES) {
            Arrays.fill(received, (byte) 0);
            return false;
        }

        // Only validates attacker input encoding, NOT comparing secret MAC.
        if (!Base64.getEncoder().encodeToString(received)
                .equals(signatureText)) {
            Arrays.fill(received, (byte) 0);
            return false;
        }

        final byte[] expected;
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(trustedKey);
            expected = mac.doFinal(canonicalBytes);
        } catch (GeneralSecurityException cryptoError) {
            Arrays.fill(received, (byte) 0);
            // This is an infrastructure provider/key error, not "wrong signature".
            throw new IllegalStateException(
                    "HMAC provider/key unavailable", cryptoError);
        }

        try {
            if (expected.length != TAG_BYTES) {
                // Guard against misconfigured/unexpected provider.
                throw new IllegalStateException(
                        "Unexpected HMAC-SHA256 tag length");
            }

            // expected comes first, fixed size 32 bytes.
            return MessageDigest.isEqual(expected, received);
        } finally {
            // Best-effort cleanup of temporary arrays owned by this method.
            // JCA/JVM may still retain internal copies; zeroization is not guaranteed.
            Arrays.fill(expected, (byte) 0);
            Arrays.fill(received, (byte) 0);
        }
    }
}
```

**Explanation of each choice:**

1. **Tag length is server policy:** `TAG_BYTES=32` and 44 Base64 characters are pinned. Never read a client-sent `X-HMAC-Algorithm` to pick SHA-1, SHA-512, or an arbitrary length.
2. **Reject malformed public input early:** Strings with wrong length/encoding never reach MAC comparison. This step’s cost can depend on attacker-controlled input; that **differs** from leaking a secret expected MAC prefix.
3. **Compute MAC after format is valid:** Garbage requests do not force the verifier to invoke JCA. This mitigates DoS; preventing key enumeration is a separate concern of metadata lookup/error policy.
4. **Compare raw bytes with a dedicated API:** `MessageDigest.isEqual(expected, received)` does not stop by mismatch position like a naive loop. Expected comes first and is 32 bytes.
5. **Do not swallow crypto errors as “wrong tag”:** Provider/key misconfiguration requires metrics/alerts and fail-closed behavior. Externally, still avoid leaking secret/key metadata details.
6. **Best-effort cleanup:** Zero expected/received arrays after use. `SecretKey` is managed by the key provider lifecycle; do not wipe a shared secret from the registry inside `verify`.
7. **This method only checks the MAC:** It does not check the time window, atomic nonce store, key status, tenant, or idempotency. Those steps require other authentication components.

### 7.2 Comparing Two Different Signatures

A common point of confusion:

```java
boolean sameSignatureBytes = MessageDigest.isEqual(
        Base64.getDecoder().decode(sigA),
        Base64.getDecoder().decode(sigB));
```

This **only** checks whether two signatures are identical; it does **not** prove they are valid HMACs for the HTTP request. There must be an expected MAC **computed by the server from the actual canonical request and proper key**. Comparing two client-sent headers provides no authentication value.

### 7.3 Must Use the Same Secret and Same Canonical Bytes

```java
// Pseudocode: KeyPolicy is server metadata, not from the client.
KeyPolicy policy = keyRegistry.findExact(keyId);
if (policy == null || !policy.canVerify()
        || !"COMPARE-V1".equals(policy.canonicalVersion())
        || !"HmacSHA256".equals(policy.algorithm())
        || !"payments-api/prod".equals(policy.audience())) {
    rejectUnauthenticated();
    return;
}

SecretKey trusted = secretProvider.loadKey(policy.secretRef());
byte[] canonical = canonicalizer.buildFromTrustedHttpRequest(
        rawRequest, policy); // real 10-line COMPARE-V1

boolean signatureOK = HmacTagComparisonV1.verify(
        trusted, canonical, rawRequest.oneHeader("X-HMAC-Signature"));
if (!signatureOK) {
    rejectUnauthenticated();
    return;
}
```

`KeyPolicy`, `rawRequest`, `secretProvider`, and `canonicalizer` are illustrative abstractions, not JDK classes. A production verifier must separately handle registry/secret-provider outages and key revocation. Avoid constructing `secretRef` via string concatenation of a client-declared key ID or loading a default secret when lookup fails.

## 8. Testing Against an Independent HMAC-SHA256 Known Vector

To separate JCA/MAC computation bugs from canonical request bugs, use a simple known vector from RFC 4231 (test case 1):

```text
Key:         20 bytes 0x0b          (TEST-ONLY secret)
Data:        ASCII("Hi There")
Algorithm:   HMAC-SHA256
Expected tag (hex, 32 bytes):
b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7
```

This is a test vector **for the HMAC algorithm**, **not** a complete COMPARE-V1 request. In this example the key is 20 bytes solely because the RFC fixture uses that size; production keys should be randomly generated with policy-compliant entropy, typically 32 bytes for HMAC-SHA256.

### 8.1 Java Test for First, Middle, and Last Byte

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

byte[] testSecret = new byte[20];
Arrays.fill(testSecret, (byte) 0x0b);

Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(testSecret, "HmacSHA256"));

byte[] actual = mac.doFinal(
        "Hi There".getBytes(StandardCharsets.US_ASCII));

byte[] expected = HexFormat.of().parseHex(
        "b0344c61d8db38535ca8afceaf0bf12"
      + "b881dc200c9833da726e9376c2e32cff7");

if (actual.length != 32
        || !MessageDigest.isEqual(expected, actual)) {
    throw new AssertionError("HMAC-SHA256 test vector mismatch");
}

byte[] differentFirst = actual.clone();
differentFirst[0] ^= 0x01;

byte[] differentMiddle = actual.clone();
differentMiddle[15] ^= 0x01;

byte[] differentLast = actual.clone();
differentLast[31] ^= 0x01;

if (MessageDigest.isEqual(expected, differentFirst)
        || MessageDigest.isEqual(expected, differentMiddle)
        || MessageDigest.isEqual(expected, differentLast)) {
    throw new AssertionError("Modified tag was accepted");
}

byte[] truncated = Arrays.copyOf(actual, 16);
if (MessageDigest.isEqual(expected, truncated)) {
    throw new AssertionError("Truncated tag was accepted");
}

String padded = Base64.getEncoder().encodeToString(actual);
if (padded.length() != 44 || !padded.endsWith("=")) {
    throw new AssertionError("Unexpected Base64 for full tag");
}

Arrays.fill(testSecret, (byte) 0);
Arrays.fill(actual, (byte) 0);
Arrays.fill(expected, (byte) 0);
Arrays.fill(differentFirst, (byte) 0);
Arrays.fill(differentMiddle, (byte) 0);
Arrays.fill(differentLast, (byte) 0);
Arrays.fill(truncated, (byte) 0);
```

**Scope of results:** Assertions only verify “valid tag accepted, modified tags rejected”; they do **not** prove timing safety by measuring time. Timing safety must come from choosing the right primitive, designing the verification path, and evaluating the runtime when needed—not from a boolean-returning unit test.

### 8.2 Full-Request Correctness Tests Must Go Further

To validate end-to-end HMAC HTTP requests, use another fixture containing:

- HTTP method, raw origin-form target, signed header values, raw body bytes;
- SHA-256 hex body digest and **exact 10-line** canonical request;
- provisioned **test-only** key ID and secret, algorithm/canonical version/audience;
- expected raw HMAC-SHA256 bytes and exact Base64 string;
- timestamp/nonce with a fixed clock and active key metadata.

Do not run the exact same canonicalizer on both client and server and call it interoperability testing: **both sides might share the same contract bug**. Cross-check against an independent golden vector from another language or library.

## 9. Incorrect or Insufficiently Guaranteed Comparison Methods

| Approach | Assessment | Why |
| --- | --- | --- |
| `expectedString.equals(receivedString)` | **Do not use for secret MACs** | No timing-safe contract for string comparison. |
| `Arrays.equals(expected, received)` | **Do not choose over crypto primitive** | May short-circuit/optimize on mismatch; does not promise the desired property. |
| Loop `if (a[i] != b[i]) return false` | **Do not use** | Work depends on the first differing byte position. |
| Hex char-by-char comparison | **Do not use** | Still leaks prefix timing and invites case/encoding bugs. |
| `MessageDigest.isEqual(expected, received)` | **Recommended on Java 17+** | Primitive meant for digest/MAC, with fixed expected length. |
| `String.equals(reEncode(received), received)` | **Acceptable for input encoding validation** | Both values derive from public input; **not** a secret MAC comparison. |
| Compare first 16 bytes of HMAC-SHA256 because client sent a short tag | **Do not use with COMPARE-V1** | Truncation must be an intentional protocol with explicit length enforcement. |
| `return true` on key-store failure to “preserve availability” | **Strictly forbidden** | Bypasses authentication; unrelated to constant-time. |
| Adding `Thread.sleep(random)` to every request | **Not a valid solution** | Does not fix secret-dependent branches; harms latency/DoS resilience and operations. |
| Trying multiple secrets/canonical variants | **Do not use** | Creates downgrade paths, timing variance by matching key position, and policy bugs. |

### 9.1 Why Not Write Your Own XOR Loop and Label It Constant-Time?

The byte-wise XOR/OR pattern is an intuitive teaching tool and appears in some reviewed implementations. Yet in standard Java applications:

- Compiler/JIT may transform code; you get no guarantee just because source code looks “branchless.”
- `null`/length/array-bounds checks also contribute to runtime behavior.
- Providers, hardware, and JDK versions have distinct characteristics.
- A developer later adding an early-exit check “to optimize” introduces a subtle regression.
- Hand-rolling primitives increases review burden instead of relying on a maintained standard API.

Use `MessageDigest.isEqual` suited to your JDK. If very high side-channel assurance is required, perform threat modeling, provider review, runtime environment analysis, and specialized testing; never claim a Java web endpoint has strictly constant wall-clock time.

### 9.2 Never Compare `HMAC(secret, request)` Against an Unkeyed Hash

`SHA256(rawBodyBytes)` in the canonical request is an **unkeyed digest**, used to represent a large body on a single signed line. It **does not replace** a MAC:

```text
bodyDigest = SHA256(rawBodyBytes)                    // 32 bytes, unkeyed
canonical  = build(method, URI, headers, bodyDigest)
expected   = HMAC_SHA256(sharedSecretBytes, canonical) // 32 bytes, keyed
```

Never compare `bodyDigest` against the client signature and claim the request is authenticated. You must compute the **HMAC over the canonical input** with the proper secret.

## 10. Placing Constant-Time Comparison in a Secure Verification Flow

MAC comparison sits near the middle of the pipeline, neither first nor last.

```mermaid
flowchart TD
    A[Ingress receives HTTP request] --> B[Check size, syntax, duplicate headers, framing]
    B --> C[Parse keyId + look up trusted metadata]
    C --> D{Key permitted to VERIFY for audience/version/algorithm?}
    D -- No --> X[Reject authentication]
    D -- Yes --> E[Load secret/secure MAC handle]
    E --> F[Independently build canonical bytes from real HTTP]
    F --> G[Strict-decode full Base64 signature]
    G --> H[Compute expected 32-byte HMAC-SHA256]
    H --> I[MessageDigest.isEqual expected vs received]
    I --> J{Valid HMAC?}
    J -- No --> X
    J -- Yes --> K[Clock + timestamp + key validity]
    K --> L[Atomically reserve nonce in shared store]
    L --> M{Fresh nonce? Store healthy?}
    M -- No --> X
    M -- Yes --> N[Create authenticated principal]
    N --> O[Authorization action + resource + tenant]
    O --> P{Authorized?}
    P -- No --> Y[Deny permission]
    P -- Yes --> Q[Business + idempotency]
```

### 10.1 HTTP Inputs Can Be Altered by Proxies/Gateways

A client may sign:

```text
POST
/v1/payments?order=a%2Fb
content-type:application/json
```

But a gateway turns `%2F` into `/`, reorders query parameters, merges duplicate headers, adds Content-Type parameters, or reserializes JSON. When the backend rebuilds the canonical string, the expected HMAC differs. **Do not resolve this by comparing MACs “more loosely” or trying multiple canonical variants.**

How to handle it:

- Verify at the ingress point that possesses the exact contract-compliant **raw target/body**, prior to rewrites; or
- Preserve raw signed data over a trusted internal channel to the verification point;
- Test across real HTTP/1.1, HTTP/2 (`:path`, `:authority`), gzip, chunked bodies, and signed headers.

`Content-Length`/`Transfer-Encoding` describe HTTP framing and can change across proxies; body digests must be computed over the **agreed application bytes**, while ingress must still reject framing ambiguity and request smuggling. If `Content-Encoding` is used, define whether the digest is taken before or after decompression and bind that semantics to the signing version; COMPARE-V1 forbids it for simplicity.

### 10.2 Key ID Alone Does Not Authenticate a Request

The server looks up `X-HMAC-Key-Id` to find metadata, but the key ID is merely a **client-declared selector**. An attacker can send an existing key ID without knowing the secret. `MessageDigest.isEqual` returns false for a wrong MAC; only when the tag matches, the key is allowed to verify, and timestamp/nonce checks pass is a principal created.

If a key is revoked after a request starts or while streaming a large body, the server must **recheck key status/revision** at acceptance time. **Do not use the client-claimed timestamp to “roll back” key state to before revocation.**

### 10.3 Timestamp and Nonce Protect Against Replay

Even with a constant-time-compared HMAC tag, an old request **that once carried a valid tag** can still be replayed within the time window. Timestamp and nonce must be inside **signed canonical bytes**; the server:

1. Checks epoch seconds against a trusted clock, e.g., a policy of up to 300 seconds in the past and 30 seconds in the future.
2. Only after HMAC passes does it atomically reserve the nonce, preventing unauthenticated requests from polluting the nonce store.
3. Uses a **shared nonce store across replicas** with an appropriate scope (`key ID` or `principal + audience` per replay/key-rotation policy).
4. Sets a TTL long enough to cover the entire acceptance window of the timestamp. With a policy of 300s past and 30s future, lifetime from earliest acceptance to expiration can be **330 seconds**; add margin for clock skew/latency.
5. **Fails closed** if the clock is untrusted or the nonce store fails; never skip anti-replay just because the MAC is valid.

Example atomic operation:

```redis
SET hmac:nonce:merchant-42:k7:4b55f5b2e2fd42fb9dca65b8e6c1d902 1 NX EX 360
```

`360` seconds is **illustrative** with a small margin, not a universal TTL for every system. If a ±300-second timestamp window is used, lifetime can reach 600 seconds, so the TTL must be chosen larger accordingly.

### 10.4 Authorization Is an Independent Step

Client `merchant-42`, knowing a valid secret, can **self-sign** `POST /v1/tenants/t-99/payments`. The MAC may be valid and the timestamp/nonce fresh, yet key `merchant-42` is only permitted to create payments for `tenant=t-42`. After authentication, the server must verify permissions **on the exact resource that the controller/DB actually acts upon**; never rely solely on a client-declared tenant header, and never treat a valid signature as a universal grant.

An endpoint may return `401` for authentication failures and `403` or `404` for authorization per policy. Avoid letting **unauthenticated** attackers learn tenant existence or permission details from distinct errors.

### 10.5 Idempotency Differs from Nonce

Nonces block replaying **the exact same signed attempt**; they do not block a client from creating two new requests with different nonces but the same payment intent. Idempotency requires business keys/records bound to principal, operation, payload, and outcome; if an `Idempotency-Key` header affects business behavior, it must be **explicitly signed or server-bound**. Never let an unsigned header alter execution after HMAC passes.

## 11. Timing Outside Comparison: Distinct Errors, Caching, and Infrastructure

### 11.1 Key Lookup Can Become an Enumeration Oracle

An endpoint returning `404 key not found` immediately when a key ID does not exist, versus running HMAC and returning `401 invalid signature` when the key exists, lets attackers guess valid key IDs via **response or timing**, even when `MessageDigest.isEqual` works properly.

Practical mitigations:

- Return a **generic authentication error** for nonexistent keys, revoked keys, wrong audience, and bad MACs when enumeration must be prevented;
- Measure and rate-limit requests by source, endpoint, and controlled-cardinality dimensions;
- Use registry lookups with evaluated latency/caching and never leak secrets/refs;
- Evaluate **dummy MAC work** for nonexistent keys if the threat model requires masking lookup timing, accounting for DoS cost and **never** treating the dummy key as a credential;
- Keep real infrastructure errors (**vault/KMS outages**) separate in monitoring and fail closed, potentially returning `503` per operational policy without disclosing key status.

There is no requirement that “every error path take the exact same number of microseconds.” The goal is minimizing **inferable sensitive information** without weakening authentication; uniform status/responses may still need additional timing controls depending on the system.

### 11.2 Key Caching and Rotation

A key can transition through states:

```text
ACTIVE -> VERIFY_ONLY (time-bounded) -> REVOKED / EXPIRED
```

When rotating from `merchant-42:k6` to `merchant-42:k7`, the server looks up the **exact received key ID**; do not loop over old and new keys looking for a matching tag. Key metadata fixes **one algorithm, one canonical version, one audience, one secret**. If an old key is revoked, a timestamp “prior to revocation” creates no exception.

Caching secrets/metadata lowers latency, but requires TTLs, invalidation, and a revocation propagation SLO. If a replica still accepts a revoked key due to a stale cache, constant-time comparison **cannot fix** that failure.

### 11.3 Large Bodies and Unauthenticated Requests

With HMAC over SHA-256 of the **entire body**, the server cannot compute the expected tag until all body bytes arrive. For large uploads:

- Cap byte size, upload duration, and concurrent requests;
- Hash incrementally and spool in isolation if the controller needs to re-read the body;
- Perform no side effects before MAC/timestamp/nonce/authorization succeed;
- Protect spools against TOCTOU between hashing and downstream reading;
- Recheck timestamp/key status at verification time if uploads take a long time.

Body hashing time depends on **body size**; it is neither necessary nor feasible to be “constant-time” across all upload sizes. What matters is not letting **secret MAC comparison** leak a prefix.

### 11.4 Things Not to Do Just to “Hide Timing”

- Do not add random `Thread.sleep` as a replacement for cryptographic primitives.
- Do not bypass size checks to process a massive body “for uniform timing.”
- Do not try every secret/canonical version for uniform responses; doing so can bypass key policy.
- Do not return `true` when the vault/nonce store is down.
- Do not invent a “CT function” from `String.equals` or an XOR loop while ignoring JIT/runtime effects.
- Do not log expected HMAC/tags or secrets to debug timing.

## 12. Testing Constant-Time Comparison Without Fooling Yourself

There are **three distinct types of testing**:

1. **Functional correctness:** valid tag → pass; tag wrong at any position → fail; bad encoding/length → reject.
2. **Protocol/security integration:** parser, key metadata, replay store, gateway, and authorization operate accurately without fallbacks or unintended side effects.
3. **Timing/side-channel evaluation:** inspect behavior on the actual JDK/runtime/hardware/threat model when assurance demands are high; neither treat variance across a few runs as conclusive proof of a flaw, nor treat no observed difference as absolute proof of safety.

### 12.1 Functional Unit Tests

A minimal test suite should cover:

- Matching expected/supplied tags;
- Tags differing at the exact first byte;
- Tags differing at a middle position;
- Tags differing at the exact last byte;
- 16-byte truncated, 31-byte, and 33-byte tags;
- Malformed Base64 headers, missing/excess padding, wrong Base64URL alphabet;
- Null/empty signatures;
- Expected tags computed with a different key;
- Canonical bytes differing by one byte;
- HMAC provider exceptions.

**General expectation:** Only a canonical full tag matching the expected MAC passes. Never infer timing properties from boolean results.

### 12.2 Be Cautious with Timing Microbenchmarks

An experiment comparing “first byte wrong vs. last byte wrong” can catch obvious regressions, yet is easily skewed by JIT, branch prediction, thread scheduling, GC, CPU frequency, object allocation, or network noise.

For rigorous evaluation:

- Define the **threat model**: is the attacker measuring over the Internet, internally, co-hosted, or able to collect large samples?
- Compare **equal-length tags**, varying **only content**, without changing query/body/key lookup.
- Warm up and control JDK version/JIT/CPU, reporting statistical results with large samples and confidence bounds;
- Do not cherry-pick outliers or conclude “safe” from a single p-value;
- Evaluate the entire verifier path rather than only the primitive when required by the threat model;
- Use dedicated side-channel evaluation methods/tools and cryptographic review when high assurance is needed.

A well-documented constant-time primitive **cannot fully replace a system review**, yet it is the right starting point over a custom comparator.

### 12.3 Golden Vectors Protect Canonical Bytes Before Comparison

A failed HMAC verification is not necessarily `MessageDigest.isEqual`’s fault. Client and server may have computed **two different expected MACs** because:

- An HTTP/2 gateway altered `:path` or percent-encoding;
- Signed header casing/OWS/duplicates differed;
- Query sorting, `+`, and `%20` differed;
- A JSON serializer changed body whitespace/newlines;
- Timestamps used milliseconds instead of seconds;
- A Base64 secret was not decoded, or the wrong key version was selected.

Golden vectors must include the **raw request**, canonical request text/bytes, digest, test-only secret, expected HMAC bytes, and Base64. Compare byte-by-byte at each step to separate **canonicalization** bugs from **tag comparison** bugs.

## 13. Detailed Test Matrix

| Case | Scenario | Expected |
| --- | --- | --- |
| C01 | Expected and received share valid 32-byte HMAC-SHA256. | `MessageDigest.isEqual` returns true. |
| C02 | Modify first byte of received tag, keeping length 32. | Returns false; no prefix-based early exit. |
| C03 | Modify byte 15, keeping length 32. | Returns false. |
| C04 | Modify last byte, keeping length 32. | Returns false. |
| C05 | Receive 31-, 33-, or 16-byte tag. | Reject under full-tag contract before comparison. |
| C06 | Base64 signature missing padding or wrong alphabet. | Reject as non-compliant with COMPARE-V1 representation. |
| C07 | Two distinct Base64 strings decoding to identical bytes. | Only canonical padded representation accepted. |
| C08 | Signature is hex text instead of Base64. | Reject transport format. |
| C09 | Signature header missing or empty. | Reject without passing null to compare. |
| C10 | Two `X-HMAC-Signature` headers differing in case. | Ingress rejects duplicates; no first/last-wins. |
| C11 | Client and server share method/URI/headers/body and key. | Expected MAC bytes match golden vector; verification passes. |
| C12 | Flip one byte in raw body after signing. | Body SHA-256 differs; HMAC false. |
| C13 | Change `%2F` to `/` in raw URI. | Canonical bytes differ; reject/mismatch per contract. |
| C14 | Reorder raw query after signing. | HMAC mismatch under COMPARE-V1 raw-target contract. |
| C15 | Change `Content-Type` from JSON to form after signing. | Reject or MAC mismatch; body parser rejects other formats. |
| C16 | Signed timestamp modified. | MAC mismatch; never use altered value to stretch window. |
| C17 | Signed nonce modified. | MAC mismatch; cannot bypass replay check. |
| C18 | Key ID changed while keeping old key’s signature. | Policy/key selection or MAC rejects. |
| C19 | Server asked for `HmacSHA1` via client header. | No downgrade; policy permits only `HmacSHA256`. |
| C20 | Key REVOKED/EXPIRED while MAC matches old secret. | Authentication fails under current state. |
| C21 | Key in VERIFY_ONLY during migration window. | Can verify matching key/version per policy; no fallback. |
| C22 | Key lookup nonexistent; API returns overly distinct error. | Test anti-key-enumeration and error normalization. |
| C23 | Secret store or KMS errors out. | Fail closed; do not substitute default secret. |
| C24 | Canonical bytes off by one LF or using CRLF. | Different HMAC; golden vector pinpoints encoding bug. |
| C25 | Client sends Base64 of SHA256(body) instead of Base64 of HMAC. | MAC false; digest does not replace HMAC. |
| C26 | Same signed request replayed within timestamp window. | Atomic nonce store blocks replay. |
| C27 | Nonce reserved concurrently on two replicas. | At most one reservation succeeds. |
| C28 | Nonce store unavailable, MAC valid. | Fail closed; do not execute business logic. |
| C29 | Clock untrusted, MAC valid. | Fail closed or halt authentication per policy. |
| C30 | Valid HMAC, but principal lacks target tenant/resource permission. | Authentication passes, authorization denies. |
| C31 | Two fresh attempts with distinct nonces for same payment intent. | Business idempotency prevents duplicate side effects. |
| C32 | HTTP/2-to-HTTP/1.1 gateway rewrites `:path`/headers/body. | Verify against exact contracted raw source or reject mismatch. |
| C33 | Java and Go/Node share an independent HMAC test vector. | Raw 32-byte MAC and canonical bytes match byte-for-byte. |
| C34 | Java `String.equals` used to compare secret Base64 MACs. | Static review flags anti-pattern and replaces with byte compare. |
| C35 | Hand-rolled byte loop with `return false` on mismatch. | Security review/tests block prefix-dependent comparators. |
| C36 | Random sleep added to mask timing while keeping old comparator. | Not accepted as a fix; must switch to proper primitive. |
| C37 | Large/slowloris body sent with invalid signature. | Quotas/timeouts, bounded hashing/spooling, zero side effects. |
| C38 | Stale key metadata cache after revocation. | Must not verify beyond revocation freshness SLO. |
| C39 | Client attempts to supply custom canonical text with matching tag. | Server rebuilds from real HTTP; does not authenticate a different request. |
| C40 | Crude timing test with a few first/last-byte-wrong requests. | Do not conclude constant-time from small samples; evaluate via threat model. |

### 13.1 Integration Scenarios Should Also Verify Side Effects

A payment API must not merely return `401` on a wrong tag. Integration tests must confirm:

- No new payment, no emitted events, and no leaked account data when HMAC fails.
- No side effects on duplicate nonces, revoked keys, or unauthorized principals.
- The API prevents proxies/HTTP frameworks from parsing a different signed target than the resource the controller executes.
- Authentication errors never disclose secrets, expected MACs, or key ID details to callers.
- Valid requests execute under the proper principal; idempotency prevents duplicate business intents on retries.

## 14. Operations, Telemetry, and Leak Monitoring

A verifier should record **controlled metrics**, without logging secrets:

| Signal | Purpose | Notes |
| --- | --- | --- |
| `hmac_invalid_signature_total` | Detect signing bugs / potential signature probing | Avoid unbounded labels by raw signature/keyId. |
| `hmac_signature_format_rejected` | Distinguish bad Base64/length from MAC mismatch internally | Never expose expected MAC details in responses. |
| `hmac_key_lookup_failed` | Detect missing or expired key IDs | Assess key-enumeration leaks if responses differ. |
| `hmac_secret_backend_unavailable` | Monitor Vault/KMS outages | Fail closed; never fall back to default secrets. |
| `hmac_canonical_mismatch` | Track URI/header/body discrepancies across gateways | Avoid logging raw sensitive canonical bytes. |
| `hmac_nonce_replay` | Track replay attempts | Use proper namespaces/TTLs and rate limits. |
| `hmac_timestamp_out_of_window` | Monitor client clock skew or replays | Never loosen windows without policy. |
| `hmac_authorization_denied` | Monitor unauthorized resource access | Separate authentication from authorization. |
| `hmac_verify_latency` | Observe overall latency and regressions | End-to-end latency is not proof of constant-time. |

**Never log** shared secrets, expected MAC bytes, full received signatures, or raw canonical requests containing PII/tokens. If integration debugging is needed, use **test-only fixtures** and redacted logging in controlled environments. In production, you may log correlation IDs, algorithm/version, error categories, body length, and filtered key status categories.

When an unusual spike in signature errors occurs:

1. Check SDK/client changes, canonical versions, key rotations, and metadata caches;
2. Compare raw HTTP method/target/headers/body **at the verification point** against published golden vectors;
3. Check Base64 padding/full tag length and HMAC parameters;
4. Inspect gateway/HTTP2 rewrites, compression, and timestamp/nonce failures;
5. Inspect rate-limiting, key lookup enumeration, and anomalous request sources;
6. Never apply a “temporary fix” by skipping HMAC comparison, comparing prefixes, or falling back across multiple secrets.

## 15. Case Study: HMAC Security Broken at the Final Comparison

**Scenario:** A Java API uses HMAC-SHA256 to authenticate `POST /v1/payments`. Clients properly sign method, raw target, `Content-Type`, key ID, timestamp, nonce, and raw body digest. The server computes the expected MAC but uses:

```java
static boolean checkMac(byte[] expected, byte[] supplied) {
    for (int i = 0; i < supplied.length; i++) {
        if (expected[i] != supplied[i]) {
            return false;
        }
    }
    return true;
}
```

Meanwhile, the server permits a **leading 16-byte** signature instead of the full 32-byte tag, and returns distinct responses for `unknown_key`, `revoked_key`, and `bad_signature`. The team plans to add `Thread.sleep(10)` to error branches to “hide all timing.” Later they enable a new gateway that converts `%2F` into slashes, causing widespread signature mismatches. When validly signed, a client can also create payments for another tenant if the backend lacks authorization checks.

**Analysis:**

1. **Prefix comparison bug:** The loop depends on `supplied.length`, fails to enforce 32 bytes, and returns early on mismatch. If `supplied.length == 0`, the loop runs zero times and returns `true`—a severe authentication bypass **even without exploiting timing**. Inputs over 32 bytes can trigger an index exception. Strict full-tag length validation is required.
2. **Timing bug:** Runtime depends on mismatched byte position; never use this comparator for MACs. Replace with `MessageDigest.isEqual(expectedMac32, receivedMac32)` after strict decoding/length validation.
3. **Out-of-contract truncation bug:** Do not let attackers choose 0–32-byte tags. Accept only full 32-byte HMAC-SHA256 tags in COMPARE-V1; any truncated version requires careful standalone design.
4. **Key enumeration:** Distinct error codes can leak key existence/status. Use normalized public authentication errors and rate limits, keeping specific categories in protected telemetry.
5. **Sleep does not fix the issue:** Fixed/random delays do not turn a prefix-dependent loop into a timing-safe primitive and increase occupied resources.
6. **Gateway rewrite:** `%2F` and `/` are distinct raw targets. Do not try multiple canonical variants; preserve raw targets or verify at ingress while keeping routing/resource semantics consistent.
7. **Anti-replay:** After a valid MAC, check the signed timestamp/nonce, atomically reserve the nonce, and fail closed on store errors.
8. **Authorization:** A client with a valid secret can still sign a fresh request targeting `tenant=t-99`. The server must verify the principal’s permissions on the exact backend resource used, never treating a valid tag as system-wide privilege.
9. **Remediation tests:** Valid tag / first/middle/last byte mismatch; tag lengths 0/16/31/32/33; canonical Base64; duplicate signatures; unknown/revoked keys; gateway rewrites; nonce replay; cross-tenant authorization; and zero side effects on rejection.

### Self-Check Questions

1. What class of information leak does constant-time comparison mitigate during HMAC verification?
2. Why is `String.equals(base64(expected), received)` not a good choice for MAC checks?
3. Why is `String.equals(reencode(received), received)` still acceptable for checking **public encoding**?
4. How many bytes are in a full HMAC-SHA256 tag? How many characters in padded Base64?
5. Why must tag length be verified before calling `MessageDigest.isEqual`?
6. In Java 17, why is passing `expected` as the first argument helpful?
7. Why does a boolean-returning unit test not prove a comparison function is timing-safe?
8. What information can a nonexistent key ID vs. an invalid signature reveal if the server returns distinct errors?
9. Why does “adding random sleep” not fix an early-return comparator?
10. When a gateway rewrites raw URI/query parameters, can timing-safe MAC comparison make the signature match again?
11. Once a secret is revoked, should timestamps prior to revocation still be allowed to verify?
12. Why must timestamp/nonce be signed, and why is a shared nonce store necessary?
13. What is the difference between an anti-replay nonce and business idempotency?
14. Does a valid HMAC mean the principal is authorized to operate on the requested tenant/resource?
15. What test would you write to catch a comparison loop that only checks `supplied.length` and returns true for an empty array?
16. What must be checked when a Java verifier sits behind an HTTP/2 gateway versus HTTP/1.1?

**Takeaway:** **Constant-time comparison** is the final step of **byte-level MAC verification**: strictly decode the signature per contract, enforce a fixed tag length, recompute expected HMAC on the server with the proper secret/canonical bytes, then call `MessageDigest.isEqual(expected, received)`. This prevents prefix-based timing leaks on the tag, yet **does not** turn an entire HTTP request into constant-time execution. A secure HMAC system must also pin key/algorithm/version, prevent replay with timestamp/nonce, manage key rotation, test proxies/gateways, and perform **independent authorization** after authentication.
