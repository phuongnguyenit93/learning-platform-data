# HMAC-SHA256: Principles, Computation, and HTTP Request Authentication

## Learning Objectives

After this lesson, you will be able to:

- Explain the difference between **SHA-256 (an unkeyed hash)** and **HMAC-SHA256 (a keyed message authentication code)**.
- Describe the HMAC construction with `ipad`, `opad`, key normalization, and two passes of SHA-256; understand why you must not replace HMAC with `SHA256(secret || message)`.
- Precisely identify inputs/outputs at the **byte** level and tag representations in hex or Base64URL.
- Compute and verify HMAC-SHA256 using Java/JCA `javax.crypto.Mac`; test against public test vectors.
- Apply HMAC-SHA256 to a `canonical request` contract containing method, URI, headers/body, timestamp, and nonce.
- Distinguish **integrity protection**, **replay protection**, **key management/rotation**, and **authorization** in an API system.

**Context:** This lesson belongs to the **Hash algorithm** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module focuses on designing HTTP request authentication using a shared secret and canonical request, followed by signature verification, replay protection, and safe deployment through proxies/gateways. The `SPECIAL_NOTE` for this lesson has no additional content.

## 1. How Does SHA-256 Differ from HMAC-SHA256?

**SHA-256** is a cryptographic hash function in the SHA-2 family. It takes a message of arbitrary length and produces a **256-bit (32-byte)** digest:

```text
digest = SHA256(messageBytes)
```

Because SHA-256 is **unkeyed**, anyone who has the message can recompute the digest. A digest is useful for checking whether bytes have changed, but **it does not by itself authenticate who created the message**. If an attacker can modify both the body and the accompanying digest, comparing the two digests does not prevent malicious modification.

**HMAC-SHA256** combines SHA-256 with a **secret key `K`**:

```text
tag = HMAC-SHA256(secretKeyBytes, messageBytes)
```

The sender and the verifier share access to `K`. Anyone who does not know `K` cannot feasibly forge a valid tag for a new message, provided the key is strong enough, the algorithm is used properly, and the tag is verified accurately.

| Property | SHA-256 | HMAC-SHA256 |
|---|---|---|
| Input | Message | Secret key + message |
| Output | 32-byte digest | 32-byte MAC/tag |
| Who can compute it? | Anyone with the data | Parties authorized to use the key |
| Prevents intentional tampering when an attacker can also replace the digest/tag | **No** | Yes, under the model where the attacker does not know the key |
| Content confidentiality | No | No |
| Built-in replay protection for old requests | No | No |
| Built-in API authorization decisions | No | No |

**Example:** An API receives `POST /v1/orders`. If the client sends only the body and an `X-Body-SHA256` header, an attacker can alter `amount` and re-hash the new body. However, if the API requires `X-Signature = HMAC-SHA256(K, canonicalRequest)`, only a party holding the key can produce a valid signature for the modified request.

HMAC is not an asymmetric digital signature: **both the client and the verifier know the same key**. It authenticates *possession/ability to use the key*, rather than providing non-repudiation proof between two parties that share the same secret.

## 2. Cryptographic Structure of HMAC-SHA256

The standard formula for HMAC with a hash function `H` is:

```text
HMAC(K, M) = H( (K0 XOR opad) || H( (K0 XOR ipad) || M ) )
```

Where:

- `M` is the exact sequence of message **bytes** to authenticate, not an abstract Java object or JSON structure.
- `K` is the bytes of the shared secret.
- `K0` is the key normalized to the hash function's block size.
- `ipad` is the byte `0x36` repeated across the entire block size.
- `opad` is the byte `0x5c` repeated across the entire block size.
- `XOR` is bitwise XOR byte-by-byte; `||` is ordered byte concatenation.
- `H` in this lesson is **SHA-256**.

For SHA-256, the **block size is 64 bytes (512 bits)** and the **digest length is 32 bytes (256 bits)**. These two numbers have different meanings: 64 bytes is SHA-256's internal block processing size, whereas 32 bytes is the length of the HMAC-SHA256 tag.

### 2.1. Key Normalization to Produce `K0`

Before applying `ipad/opad`, HMAC normalizes the key:

1. If key `K` is **longer than 64 bytes**, replace the key with `SHA256(K)`, which is 32 bytes.
2. If after the step above the key is **shorter than 64 bytes**, append `0x00` bytes at the end until it reaches 64 bytes.
3. If the key is **exactly 64 bytes**, keep those 64 bytes as is.

The normalized key `K0` is always **64 bytes** long. This is a rule of the HMAC computation, **not** an instruction to generate a 64-byte secret. A **32-byte** secret generated randomly with a CSPRNG is a solid practical choice for HMAC-SHA256, and the algorithm pads it internally.

### 2.2. What Role Do the Two Hash Passes Play?

```mermaid
flowchart TD
    K["Secret K"] --> P["Normalize to K0: 64 bytes"]
    P --> I["K0 XOR ipad (0x36)"]
    P --> O["K0 XOR opad (0x5c)"]
    M["Message M: bytes"] --> CI["Concatenate (K0 XOR ipad) || M"]
    I --> CI
    CI --> HI["Inner SHA-256: 32 bytes"]
    HI --> CO["Concatenate (K0 XOR opad) || inner"]
    O --> CO
    CO --> HO["Outer SHA-256: 32 bytes"]
    HO --> T["HMAC-SHA256 tag"]
```

In the **inner** pass, SHA-256 computes the digest of `(K0 XOR ipad) || M`. In the **outer** pass, SHA-256 hashes `(K0 XOR opad) || innerDigest` to produce the final tag. These two layers are part of HMAC's cryptographically analyzed design.

Do not invent a custom MAC with a simple formula like `SHA256(K || M)`. Ad-hoc constructions can suffer from flaws such as **length extension** attacks on Merkle–Damgård hash functions when using a secret-prefix MAC. HMAC is designed to avoid this class of misuse; Java already provides a standard implementation, so applications should call `Mac.getInstance("HmacSHA256")` rather than implementing `ipad` and `opad` themselves.

## 3. Inputs and Outputs: Must Agree Byte-for-Byte

Two systems are interoperable only when they use **the exact same key bytes** and **the exact same message bytes**.

### 3.1. The Key Is Not Its String Representation

For example, suppose a secret is provisioned in Base64URL format. The client decodes Base64URL into raw bytes and signs; if the server instead uses the Base64URL characters directly as the key bytes, the two sides will produce different HMACs.

```text
secretInBase64Url --decode--> rawKeyBytes --> Mac.init(rawKeyBytes)
```

Provisioning should explicitly specify whether the secret is in **raw bytes**, hex, Base64, or Base64URL; whether padding is used; who decodes it; and when. Never send the secret in an HTTP request. `clientId` and `keyId` are only identifiers for looking up the key version, not replacements for the secret.

### 3.2. The Message Is Bytes, Not Data "Meaning"

The following two JSON payloads represent the same business data but have **different bytes**:

```json
{"orderId":"A1","amount":1000}
```

```json
{ "amount": 1000, "orderId": "A1" }
```

If you sign `rawBodyBytes` or sign a digest computed from `rawBodyBytes`, the two JSON payloads produce different HMACs. Similarly, UTF-8 encoding, LF/CRLF line endings, whitespace, query parameter order, `%2F` encoding, and letter casing can all affect the signature.

**Consequence:** the client must finalize the exact bytes to be sent before signing; the verifier must reconstruct the message from the actually received request **using the exact same canonicalization contract**.

### 3.3. Three Common Tag Representations

The HMAC-SHA256 output is always **32 binary bytes** before encoding:

| Representation | Length for full HMAC-SHA256 | Example usage |
|---|---|---|
| Raw MAC | 32 bytes | Direct byte comparison in Java |
| Lowercase hex | 64 ASCII characters | Test vectors, debugging tools |
| Base64URL without padding | 43 ASCII characters | HTTP header `X-Signature` |

Hex and Base64URL are only **tag representations** and do not alter HMAC security. Define a single encoding and validate inputs strictly. Some protocols define truncated tags by explicit design, but **never truncate arbitrarily**: shorter tags increase guessing probability and must be evaluated and rate-limited.

## 4. Known-Answer HMAC-SHA256 Test Vectors

Before integrating HTTP requests, verify your implementation against **RFC 4231**. The two vectors below use ASCII inputs and lowercase hex MAC outputs.

| Case | Key bytes | Message bytes | HMAC-SHA256 (hex) |
|---|---|---|---|
| Test case 1 | 20 bytes of `0x0b` | `Hi There` | `b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7` |
| Test case 2 | ASCII `Jefe` | `what do ya want for nothing?` | `5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843` |

These are **public test keys**; never use them as production secrets.

### Self-Contained Java Example

The example below uses only the Java/JCA standard library. It computes HMAC, checks the result against two RFC 4231 vectors, demonstrates encoding/verification, and requires no external libraries.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacSha256Demo {
    private static final String ALGORITHM = "HmacSHA256";
    private static final Base64.Encoder BASE64URL =
            Base64.getUrlEncoder().withoutPadding();

    private HmacSha256Demo() {}

    public static byte[] hmac(byte[] secret, byte[] message)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(secret, ALGORITHM));
        return mac.doFinal(message);
    }

    public static String signBase64Url(byte[] secret, byte[] message)
            throws GeneralSecurityException {
        return BASE64URL.encodeToString(hmac(secret, message));
    }

    public static boolean verifyBase64Url(
            byte[] secret, byte[] message, String supplied)
            throws GeneralSecurityException {

        // 32-byte HMAC-SHA256 => 43 unpadded Base64URL characters.
        if (supplied == null ||
                !supplied.matches("[A-Za-z0-9_-]{43}")) {
            return false;
        }

        byte[] actual;
        try {
            actual = Base64.getUrlDecoder().decode(supplied);
        } catch (IllegalArgumentException invalidEncoding) {
            return false;
        }
        if (actual.length != 32) {
            return false;
        }

        // Reject non-canonical encodings of the same byte sequence.
        if (!BASE64URL.encodeToString(actual).equals(supplied)) {
            return false;
        }

        byte[] expected = hmac(secret, message);
        return MessageDigest.isEqual(expected, actual);
    }

    private static String hex(byte[] bytes) {
        StringBuilder result = new StringBuilder(bytes.length * 2);
        for (byte value : bytes) {
            result.append(String.format("%02x", value & 0xff));
        }
        return result.toString();
    }

    private static void assertVector(
            String label, byte[] key, byte[] data, String expectedHex)
            throws GeneralSecurityException {

        String actualHex = hex(hmac(key, data));
        if (!expectedHex.equals(actualHex)) {
            throw new AssertionError(label + " mismatch: " + actualHex);
        }
        System.out.println(label + ": PASS");
    }

    public static void main(String[] args)
            throws GeneralSecurityException {

        byte[] testKey1 = new byte[20];
        Arrays.fill(testKey1, (byte) 0x0b);
        byte[] testMessage1 = "Hi There"
                .getBytes(StandardCharsets.US_ASCII);

        assertVector(
            "RFC 4231 test 1",
            testKey1,
            testMessage1,
            "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7");

        byte[] testKey2 = "Jefe".getBytes(StandardCharsets.US_ASCII);
        byte[] testMessage2 = "what do ya want for nothing?"
                .getBytes(StandardCharsets.US_ASCII);

        assertVector(
            "RFC 4231 test 2",
            testKey2,
            testMessage2,
            "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843");

        String signature = signBase64Url(testKey2, testMessage2);
        if (!verifyBase64Url(testKey2, testMessage2, signature)) {
            throw new AssertionError("HMAC verification failed");
        }

        byte[] changedMessage =
                "what do ya want for nothing!".getBytes(StandardCharsets.US_ASCII);
        if (verifyBase64Url(testKey2, changedMessage, signature)) {
            throw new AssertionError("Modified message was accepted");
        }
        System.out.println("Signature and tamper checks: PASS");
    }
}
```

**Scope of the example:** this class only computes and verifies the MAC for an already prepared `byte[] message`. A real HTTP verifier must also resolve the right key per client, bound inputs, validate timestamp/nonce, handle proxies/gateways, enforce authorization, and protect the secret. Never use `testKey1` or `testKey2` outside unit tests.

### Why Compare Bytes Instead of Signature Strings?

Once you validate the format and decode an **exact 32-byte** signature, compare `expected` with `actual` using `MessageDigest.isEqual` to avoid leaking byte-by-byte information via standard early-exit comparisons. Tag comparison is only **one part** of side-channel defense; differences in key lookup, processing time, and error messages still need attention at the HTTP layer.

## 5. Choosing and Managing Keys for HMAC-SHA256

The HMAC key is the central secret of a symmetric authentication model. Real-world security depends on **entropy** and key management, not just the name SHA-256.

### Key Generation

A practical choice is **32 random bytes from a CSPRNG**:

```java
import java.security.SecureRandom;

byte[] secret = new byte[32];
new SecureRandom().nextBytes(secret); // Run only during key provisioning.
```

These bytes must be stored and distributed to authorized components. Do not generate a new secret per request; if the client and verifier use different secrets, signatures will not match. Do not use service names, weak user passwords, predictable UUIDs, or timestamps as keys. If a secret originates from a password, the problem requires a dedicated, evaluated key derivation process; for service-to-service communication, system-provisioned random keys are best.

### Key Isolation and Rotation

| Aspect | Recommended design | Common mistake |
|---|---|---|
| Scope | Dedicated key per client/tenant, environment, and purpose | One shared key across all partners |
| Storage | Secret manager/KMS, least-privilege access, auditing | Hard-coding, committing to Git, printing secrets in logs |
| Lookup | Verifier selects exact `(clientId, keyId, environment)` | Trying all keys or accepting another tenant's key |
| Rotation | Provision new key, migrate client, verifier temporarily accepts old/new with expiry | Sudden swap breaking all requests |
| Revocation | Disable key, invalidate cache, and investigate access | Verifier cache continues accepting revoked key |
| Transport | Appropriate TLS/mTLS channel and secure provisioning flow | Passing raw secret in requests or URLs |

`clientId` and `keyId` sent by the client are used to **look up a candidate key**, but remain **untrusted** until the signature is verified. `keyId` should be included in the signed canonical request. Key rotation is not a function of `Mac`; it belongs to the key management system and operational procedures.

**When a secret is compromised:** an attacker can compute valid new HMACs for new requests with fresh timestamps and nonces. Time windows or nonce stores **cannot prevent forgery once the key is stolen**. You must revoke, rotate the key, and inspect logs/metrics according to security policy.

## 6. Using HMAC-SHA256 to Sign a Canonical HTTP Request

`javax.crypto.Mac` only knows **`byte[]` key** and **`byte[]` message**; it has no awareness of HTTP methods, paths, or headers. To apply HMAC to request authentication, the client and server must define a **versioned signing contract** covering all bytes to be protected.

### 6.1. Example `hmac-v1` Contract

Suppose the application specifies:

1. Line 1: uppercase method, e.g., `POST`.
2. Line 2: path and query in a consistent representation, e.g., `/v1/orders?currency=VND`; do not implicitly sort query parameters.
3. Subsequent lines in order: `host`, `content-type`, `x-client-id`, `x-key-id`, `x-timestamp`, `x-nonce` with lowercase header names and values normalized per spec.
4. Last line: `body-sha256:` followed by **unpadded Base64URL of SHA-256 over the raw body bytes**.
5. Use LF (`\n`) between lines, no trailing LF, and UTF-8 to encode the canonical string into bytes.
6. Compute `HMAC-SHA256(secret, canonicalBytes)` and encode the tag with unpadded Base64URL in the `X-Signature` header.
7. Every required header must appear exactly once, be well-formed, and contain no injected CR/LF. The algorithm, signed field list, and canonicalization rules must be fixed per version so the client cannot arbitrarily downgrade to a weak algorithm.

The contract above is **illustrative**, not a universal HMAC standard automatically compatible with external APIs. In production, you must also specify rules for percent-encoding, duplicate query parameters, slashes, multi-value headers, content encoding, empty bodies, and the source of `host` behind a reverse proxy.

### 6.2. Request and Byte String to Sign

```http
POST /v1/orders?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-17
X-Key-Id: k2
X-Timestamp: <unix-seconds-hien-tai>
X-Nonce: <nonce-moi-kho-doan>
X-Signature: <base64url-hmac-tag>

{"orderId":"A1","amount":1000}
```

Items in `<...>` are **placeholders**; in real traffic they must be replaced with valid metadata. The corresponding canonical string is:

```text
POST
/v1/orders?currency=VND
host:api.example.test
content-type:application/json
x-client-id:partner-17
x-key-id:k2
x-timestamp:<unix-seconds-hien-tai>
x-nonce:<nonce-moi-kho-doan>
body-sha256:<base64url-sha256-cua-exact-body-bytes>
```

The body bytes in this example are the UTF-8 bytes of `{"orderId":"A1","amount":1000}` **with no trailing newline**. Adding a single space to the JSON changes the body SHA-256, changes the `body-sha256` line, and changes the final HMAC tag.

Java example for hashing the body using **unkeyed** SHA-256 as part of the signing contract:

```java
import java.security.MessageDigest;
import java.security.GeneralSecurityException;
import java.util.Base64;

public static String bodySha256(byte[] rawBody)
        throws GeneralSecurityException {
    byte[] digest = MessageDigest
            .getInstance("SHA-256")
            .digest(rawBody);
    return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(digest);
}
```

**Important explanation:** SHA-256 of the body is only a **digest included in the canonical request**; protection against body tampering comes from **HMAC signing the body hash line** along with the remaining fields. A standalone body-hash header without HMAC does not authenticate the client.

### 6.3. Why Not Sign Only the Body and Omit Method/URI?

If you compute only `HMAC(K, body)`, the same body can be re-used with a different HTTP method or URI and **the tag remains valid**. The signing contract should cover fields that affect the action or security context, including method, request-target, client/key identifiers, and critical business headers. If the backend derives the tenant from an unsigned header or query parameter, it must cross-check them against a trusted context and authorization policy.

## 7. Server-Side Signature Verification Flow

On the server, recomputing HMAC-SHA256 must be **one step** of the authentication pipeline, not the entire pipeline.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant V as HMAC verifier
    participant K as Key store
    participant N as Shared nonce store
    participant A as Backend
    C->>C: Build canonical bytes + HMAC-SHA256(K, M)
    C->>G: HTTPS request + clientId/keyId/timestamp/nonce/tag
    G->>V: Request per signing contract
    V->>V: Bound input, validate format + timestamp
    V->>K: Look up exact key/client/env and status
    K-->>V: Valid key
    V->>V: Build canonical bytes, recompute HMAC
    alt Invalid signature or key
        V-->>C: Reject authentication
    else Valid signature
        V->>N: Atomic insert-if-absent(clientId, nonce)
        alt Nonce already used or store error
            N-->>V: Conflict / unavailable
            V-->>C: Reject replay or fail closed
        else Fresh nonce
            N-->>V: Inserted
            V->>A: Authenticated principal + request
            A->>A: Authorization + idempotency
            A-->>C: Business response
        end
    end
```

A practical verification sequence:

1. The gateway terminates/protects TLS, enforces header/body size limits and rate limits, and preserves/defines the raw HTTP inputs used for signing.
2. The verifier validates the formats of `clientId`, `keyId`, `timestamp`, `nonce`, and `signature`, rejecting duplicate or ambiguous headers. The timestamp must fall within a configured window, such as ±300 seconds.
3. Using `(clientId, keyId, environment)`, the verifier looks up **the exact key** permitted for verification; never try keys belonging to other clients.
4. Reconstruct the canonical bytes from **the actually received request**, recompute HMAC-SHA256 with the matching key, and compare tag bytes safely.
5. **Only after the signature passes**, record `(clientId, nonce)` in a shared store using an **atomic insert-if-absent** operation with a TTL covering the entire valid timestamp acceptance window.
6. If the nonce is fresh, derive the internal principal from the key owner; the backend enforces authorization by tenant, resource, and action before executing business logic.

**Timestamp alone is not enough against replay:** an attacker can replay the exact request with a valid HMAC within the time window. A centralized nonce store blocks reuse; multiple replicas relying only on per-instance in-memory caches could each accept a duplicate request.

**Nonce does not replace idempotency:** if a client times out and signs a new request with a fresh nonce, the backend may still receive a duplicate business operation. Payments and order creation require an idempotency key protected by the signing contract and handled idempotently at the business layer.

## 8. Impact of Proxies/Gateways on HMAC-SHA256

HMAC protects the **signed bytes**. When a reverse proxy or API gateway alters those bytes, client and verifier computations will diverge:

- The proxy rewrites `Host` from the public domain to an internal hostname.
- The gateway strips a `/api` prefix, decodes `%2F`, or alters query encoding or parameter order.
- An HTTP parser merges duplicate headers, or the gateway picks the first value while the backend picks the last.
- The proxy compresses/decompresses the body, changes charset, or an application library re-serializes JSON.
- A client sends forged `Forwarded` or `X-Forwarded-*` headers while the verifier trusts them to reconstruct host/path.

You must lock down the **verification point** (before rewriting, or after rewriting using protected original inputs) and a clear **canonical contract**. Never blindly take `X-Original-URI` or `X-Forwarded-Host` from a public request as trusted request-target/host; only values set or overwritten by an authorized proxy may be trusted.

After HMAC verification succeeds, the gateway must pass the **authenticated principal** to the backend over a protected channel and strip/overwrite client-supplied identity headers. The backend must still perform **authorization**: a valid signature with tenant A's key does not grant access to tenant B's resources.

## 9. Algorithm Selection Analysis and Limitations

### 9.1. Why Is SHA-256 Typically Chosen for HMAC?

HMAC-SHA256 is broadly supported in Java/JCA, produces a 256-bit digest, works well with random keys, and fits most modern authentication protocols. For new designs, it is usually easier to interoperate across platforms than legacy algorithms. However, "using SHA-256" guarantees nothing if the secret is weak or the signed data fails to cover the action executed.

| Option | Notes |
|---|---|
| `HmacSHA256` | Good practical default for most APIs |
| `HmacSHA512` | 64-byte digest/tag, different SHA-512 block-size key handling; needs explicit contract |
| `HmacSHA1` | Legacy algorithm; avoid for new designs when HMAC-SHA256 is available |
| `HmacMD5` | Unsuitable for new modern security systems |
| `SHA256(K || M)` | Not HMAC; do not roll a custom secret-prefix MAC |
| `SHA256(M)` | Public digest; does not authenticate the sender |

Never let a request choose `"algorithm=none"` or an arbitrary algorithm. Fix the algorithm/version in server configuration and bind key identifiers into the signed contract.

### 9.2. Long Keys, Long Tags, and Security Level

- **Output length:** HMAC-SHA256 returns a 32-byte tag when un-truncated.
- **Key strength:** keys need sufficient entropy to be unguessable; 32 CSPRNG bytes is a suitable provisioning choice.
- **Keys longer than 64 bytes:** HMAC-SHA256 hashes long keys before padding, so "infinitely longer does not mean infinitely stronger."
- **Tag truncation:** do this only if a specific protocol mandates it and online forgery/guessing limits have been evaluated; keeping the full 32 bytes is simpler and less error-prone.
- **Key reuse:** sharing one key across multiple protocols or purposes increases blast radius and cross-context confusion risks. Isolate keys per client/environment/purpose or enforce domain separation when needed.

HMAC-SHA256 is **not** suitable for storing user passwords (which require a dedicated password hashing/KDF function with salt and cost factor), nor does it replace TLS or asymmetric signatures when public third-party verification is needed.

## 10. Common Pitfalls and How to Detect Them

| Symptom | Possible cause | How to verify |
|---|---|---|
| Client and server both use HMAC-SHA256 but tags differ | Different key bytes, UTF-8, newlines, or canonical ordering | Compare byte-level test vectors and canonical bytes in a safe test environment |
| "Identical" JSON bodies still fail signature | Different raw bytes (whitespace, field order, charset) | Finalize body bytes before signing; hash raw bytes per contract |
| Changing path/query still passes verification | Method/URI omitted from HMAC | Audit signed fields and test mutating each field |
| One client can use another tenant's key | Key lookup not scoped by client and environment | Test cross-tenant keys; restrict `clientId/keyId` mapping |
| Old request still creates a second order | Missing nonce store or per-replica local cache | Test sequential and concurrent replay |
| Revoked key is still accepted | Key cache does not propagate revocation status | Test rotation and cache invalidation |
| Valid HMAC yet attacker accesses another tenant's resource | Backend lacks authorization | Test valid signature against mismatched resource owner |
| Signature fails after adding a gateway | Host/path/query/body rewritten | Run integration tests through the actual proxy chain |
| Verifier accepts multiple encodings | Lenient Base64URL decoder or missing canonical check | Enforce exact length, alphabet, and re-encode comparison |
| Sudden spike in invalid signatures | Clock skew, key change, proxy change, attack, or client bug | Analyze metrics by keyId/route without logging raw secrets |

### Minimum Test Plan

1. **Cryptography:** run both RFC 4231 vectors; verify same key/message yields same tag; flipping one byte or changing the key produces a different tag.
2. **Canonical contract:** fix byte-exact method/URI/header/body fixtures and verify both the Java client and verifier generate identical canonical bytes.
3. **Tampering attacks:** alter method, path, query, tenant header, timestamp, nonce, and a single body byte after signing; any covered field change must produce an HMAC mismatch.
4. **Replay:** resend an identical request after success; send two requests with the same nonce concurrently to two replicas; at most one may proceed.
5. **Rotation:** sign with old/new keys when permitted, verify old key is rejected once revoked, and attempt using key A for client B.
6. **Gateway:** send percent-encoding, duplicate query parameters, public/internal `Host`, duplicate headers, and transformed bodies through real ingress.
7. **Authorization:** client A's key produces a valid HMAC, but targeting tenant B must still be blocked by authorization.

## 11. Exercise: Building HMAC-SHA256 Request Signing in Java

A client `inventory-client` needs to call `POST /v1/reservations?tenant=alpha`. The API runs behind a reverse proxy and two verifier replicas. The system provisions `clientId=inventory-client`, key `k1`, with a planned rotation to `k2`.

**Implementation requirements:**

1. Use `SecureRandom` to provision a 32-byte secret per key version; propose storage, distribution, and revocation mechanisms.
2. Define a canonical request covering method, request-target, host, client ID, key ID, timestamp, nonce, and SHA-256 digest of the **raw body**. Specify UTF-8, LF, handling of duplicate headers, duplicate query parameters, and tag encoding.
3. Write a Java function computing HMAC-SHA256 with `Mac.getInstance("HmacSHA256")` and encoding with unpadded Base64URL.
4. Write a verifier that looks up the exact `clientId/keyId`, validates format and timestamp, constructs canonical bytes, and compares tags using `MessageDigest.isEqual`.
5. Use a shared nonce store with atomic insert-if-absent; prove two requests with the same nonce hitting two replicas cannot both pass.
6. Run test cases for single-byte body tampering, proxy request-target changes, revoked keys, retries with new signatures, and cross-tenant authorization denial.
7. Document remaining limitations of HMAC-SHA256: which components handle confidentiality, replay, rotation, idempotency, and authorization.

**Acceptance criteria:** RFC 4231 vectors pass; identical canonical bytes and key always yield the same 32-byte tag; relevant modifications are rejected; verifier rejects cross-tenant keys and reused nonces; backend enforces authorization after authentication.

---

## Key Takeaways

**HMAC-SHA256** is a keyed MAC built from SHA-256 using two hash passes with `ipad/opad`. Within the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, what matters is not only calling `Mac` properly, but verifying HMAC over **exact canonical request bytes**, protecting the **shared secret**, blocking replay with **timestamp/nonce**, managing **key rotation**, preserving consistency across **proxies/gateways**, and enforcing separate **authorization** in the backend.
