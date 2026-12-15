# Algorithm Name in Hash Algorithm for HMAC Request Authentication

## Learning Objectives

In the **Hash algorithm** chapter, the term **Algorithm name** refers to the name used to identify a cryptographic algorithm in configuration, Java source code, and HTTP request signing contracts. Getting the exact name right directly affects interoperability: Java uses `"SHA-256"` to request a hash function, whereas it uses `"HmacSHA256"` to request HMAC over SHA-256. Meanwhile, an HTTP contract might call that same mechanism `HMAC-SHA256` or `hmac-sha256-v1`.

This lesson belongs to the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module builds HTTP request authentication using a shared secret and canonical request containing method, URI, headers, or body per a signing contract; learners practice signature verification, replay protection with timestamp/nonce, key rotation, proxy/gateway testing, and separating authentication from authorization. **Algorithm name** is a small yet critical piece: if client and server do not agree on the algorithm, data format, and exact name used at each layer, signatures become incompatible or the system may accept out-of-policy algorithms.

After this lesson, you will be able to:

- Distinguish a **hash algorithm**, an **HMAC algorithm**, standard **Java JCA/JCE** names, and **HTTP protocol** names/versions.
- Choose `MessageDigest.getInstance("SHA-256")`, `Mac.getInstance("HmacSHA256")`, and `new SecretKeySpec(rawKey, "HmacSHA256")` accurately.
- Define how a wire algorithm label maps to a server-approved algorithm, binding it to client, key ID, and signing contract version.
- Diagnose mismatch failures caused by algorithm, charset, signature encoding, canonical request, or proxy issues instead of blaming every error on a wrong secret.
- Write and test a signing/verification flow with HMAC-SHA256 alongside application-layer timestamp, nonce, key rotation, and authorization checks.

## 1. Why Distinguish the Layers of Algorithm Names?

The text `SHA-256` appears in many places in a system, yet **not every layer uses the same name or the same API**.

| Layer | Example name | Function |
| --- | --- | --- |
| **Hash function** | `SHA-256` | Hashes input bytes into a 32-byte digest with no key. |
| **HMAC construction** | `HMAC-SHA256` | Message authentication code using a **shared secret** and SHA-256. |
| **Java `MessageDigest` algorithm** | `"SHA-256"` | Name passed to `MessageDigest.getInstance(...)` to hash a body. |
| **Java `Mac` algorithm** | `"HmacSHA256"` | Name passed to `Mac.getInstance(...)` to compute a keyed HMAC. |
| **Java `SecretKeySpec` algorithm** | `"HmacSHA256"` | Name describing the secret key type matching the `Mac` used. |
| **Signing contract label (wire/protocol label)** | `hmac-sha256-v1` | API-defined label bound to a specific signing contract; not automatically a JCA name. |
| **Key ID** | `hmac-key-2026-11` | Identifies a **key version** provisioned to a client; not an algorithm name. |

The same HMAC-SHA256 algorithm may be written in different casings/formats across docs and HTTP, yet **the string passed to JCA should use the standard name supported by the API/provider**, e.g., `HmacSHA256`. Never take `HMAC-SHA256` verbatim from a header and assume `Mac.getInstance(...)` accepts it everywhere: some providers define aliases, but aliases are not a guaranteed cross-environment compatibility contract.

### 1.1. Unkeyed Hash and Keyed MAC Are Different Operations

```text
digestBytes = SHA-256(bodyBytes)
macBytes    = HMAC-SHA256(sharedSecretBytes, canonicalRequestBytes)
```

Both produce 32 bytes here, yet **carry different security semantics**:

- `SHA-256(body)` checks body bytes inside the canonical request; anyone seeing the body can recompute the digest.
- `HMAC-SHA256(key, canonicalRequest)` lets the server verify the sender knows the shared secret and that **signed** fields were not altered.
- A body hash **is not a signature**. If an API only checks `SHA-256(body)` against a header without verifying HMAC, an attacker can modify both the body and the hash.
- Never replace HMAC by concatenating `SHA-256(secret || message)` or `SHA-256(message || secret)`. That is not HMAC, may suffer from structural/length-extension flaws depending on design, and lacks standard HMAC guarantees.

Likewise, `SHA256withRSA` is a **digital signature algorithm** name for the `Signature` API, not a `MessageDigest` or `Mac` algorithm. Each primitive class has its own interface and key management.

### 1.2. Where Is the Name Chosen?

Algorithm selection appears in three places:

1. **Integration agreement:** client and server agree on `HMAC-SHA256` with canonical request version `v1`.
2. **Server-side policy:** a registry defines which credential may use which algorithm on which audience/API.
3. **Java code:** once the valid algorithm is known from policy, the application calls `Mac.getInstance("HmacSHA256")` and `SecretKeySpec(rawSecret, "HmacSHA256")`.

Clients **must never upgrade or downgrade algorithms** merely by sending a header. Every HTTP-level algorithm label starts as untrusted input and must be matched against a server-managed allowlist.

## 2. Common Algorithm Names in Java

In JCA/JCE, algorithm name strings are grouped by service/provider. The examples below use standard names in modern JDKs:

| Purpose | `MessageDigest.getInstance(...)` | `Mac.getInstance(...)` | Guidance for HMAC requests |
| --- | --- | --- | --- |
| SHA-256 | `"SHA-256"` | `"HmacSHA256"` | **Recommended default** for new integrations when consistently supported. |
| SHA-384 | `"SHA-384"` | `"HmacSHA384"` | Valid when requirements or contracts mandate it. |
| SHA-512 | `"SHA-512"` | `"HmacSHA512"` | Valid, though MAC is 64 bytes; align formatting and cost. |
| SHA-1 | `"SHA-1"` | `"HmacSHA1"` | Legacy; avoid in new designs. SHA-1 collision weaknesses do not automatically break HMAC-SHA1, yet new dependencies should be avoided. |
| MD5 | `"MD5"` | `"HmacMD5"` | Legacy; do not select for new integrations. |
| SHA3-256 | `"SHA3-256"` | `"HmacSHA3-256"`, **if provider supports it** | Use only after confirming availability and client/server compatibility. |

Names in this table are **Java service names**, not strings forced onto the HTTP wire. HMAC-SHA512 outputs a 64-byte MAC; in unpadded Base64URL that is 86 characters, versus 32 bytes and 43 characters for HMAC-SHA256. Swapping algorithm names without updating validators causes failures.

**Portability note:** algorithm availability depends on JDK, installed providers, and runtime policy (such as compliance modes in specific environments). Never infer availability merely because a name compiles in source code; verify required algorithms at startup or via integration tests.

### 2.1. Three Easily Confused Statements

```java
import java.security.MessageDigest;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

// SHA-256: unkeyed hash, typically used for the body:
MessageDigest digest = MessageDigest.getInstance("SHA-256");

// HMAC-SHA256: MAC requiring a shared secret:
Mac mac = Mac.getInstance("HmacSHA256");

// Supply raw secret key bytes to JCA Mac:
SecretKeySpec keySpec = new SecretKeySpec(rawSecret, "HmacSHA256");
mac.init(keySpec);
```

These APIs take **different kinds of inputs**. `MessageDigest` cannot substitute for `Mac` when proving the sender holds a secret. `SecretKeySpec` performs neither hashing nor signing—it only wraps raw key bytes.

### 2.2. Algorithm Name vs. Provider Name

`Mac.getInstance("HmacSHA256")` asks JCA to locate an implementation among installed providers. The provider may be the JDK default or a specialized provider depending on environment.

```java
import java.security.Provider;
import javax.crypto.Mac;

Mac mac = Mac.getInstance("HmacSHA256");
Provider provider = mac.getProvider();
System.out.println("MAC provider: " + provider.getName());
```

Provider information aids debugging when environments support different names/aliases. Do not include the provider name in the canonical request unless an unusual contract explicitly requires it; a standardized HMAC-SHA256 protocol must produce **byte-identical** MACs across any compliant implementation regardless of Java provider.

Common exceptions:

- `NoSuchAlgorithmException`: algorithm does not exist or is not supplied by current providers.
- `InvalidKeyException`: key passed to `Mac.init(...)` is unsuitable or rejected by the provider.
- Differing signatures with no exception: the two sides may differ in **secret bytes**, body, canonical request, or encoding.

Never automatically fall back to `HmacSHA1` or some default algorithm when `HmacSHA256` is unavailable. For security authentication, **fail closed** and report a configuration/startup error.

## 3. Choosing Algorithm Names for an HTTP HMAC Protocol

A signing contract can determine the algorithm in two main ways:

- **Fixed algorithm for the entire API version:** e.g., every `v1` credential uses HMAC-SHA256, so clients do not select an algorithm per request.
- **Explicit algorithm field in a header:** e.g., `X-Signature-Algorithm: hmac-sha256-v1`. The server must validate syntax, map it against an allowlist, and cross-check credential policy before use.

For organization-managed HMAC request auth keys, **fixing the algorithm or pinning per credential + version is simpler and safer**. Multi-algorithm protocols are needed only during migrations with strict anti-downgrade checks.

### 3.1. Example Mapping from Wire Label to Java Name

Suppose the server specifies:

| Field | Value | Role |
| --- | --- | --- |
| Wire header label | `hmac-sha256-v1` | **Exact** value accepted by the server for the `v1` contract. |
| Label in canonical request | `HMAC-SHA256` | First field of signed data, fixed by contract. |
| Canonical request version | `v1` | Second field of signed data, locking field joining/normalization rules. |
| Java MAC algorithm | `HmacSHA256` | Passed to `Mac.getInstance` and `SecretKeySpec`. |
| Java body digest | `SHA-256` | Passed to `MessageDigest.getInstance` to hash the body. |
| Credential key ID | `hmac-key-2026-11` | Identifies a specific client secret; never used as an algorithm name. |
| Audience | `payments-api-prod` | Identifies the exact target API receiving the signed request. |

When a request arrives, the server may inspect the header to see what protocol it **claims** to use. However, the server accepts `hmac-sha256-v1` only if the credential, audience, and endpoint actually allow it. Never call `Mac.getInstance(request.getHeader("X-Signature-Algorithm"))`.

### 3.2. Preventing Algorithm Confusion and Downgrade

**Algorithm confusion** happens when components interpret the same name differently—for example, a client signs HMAC-SHA256 while the server interprets a header string as unkeyed SHA-256, or uses overly broad fallback. **Downgrade** happens when a client or attacker forces the server to accept a weaker algorithm than policy specifies.

Countermeasures:

1. **Exact allowlist** of contract names and algorithms per version; avoid `contains("SHA")`, ambiguous prefixes, or arbitrary header-driven selection.
2. **Pin per credential:** the server tracks which key ID, client ID, and audience may use which contract. Reject `none`, unkeyed hashes, or weak out-of-policy MACs.
3. **Sign the algorithm/version label**, or pin fixed values inside the canonical request and check that the corresponding header matches exactly. During multi-algorithm transitions, ensure the verified label is itself protected by the MAC.
4. **Isolate keys by algorithm/purpose** when running distinct protocols in parallel; never reuse one shared secret arbitrarily across unrelated signing purposes.
5. **Reject clearly in internal logs** while returning restrained external auth errors, rather than silently retrying legacy algorithms.

For example, changing `X-Signature-Algorithm: hmac-sha256-v1` to `none` in a request must cause rejection, never cause the server to skip `Mac.init` or MAC comparison.

## 4. Canonical Request Contract Using HMAC-SHA256

**There is no single universal HTTP HMAC canonical request.** Client and server must document exact signed bytes, field order, charset, URI rules, headers, and body. Below is an **illustrative contract** binding the algorithm name; when integrating a real API, follow that API's published contract.

Sample request:

```http
POST /v1/payments?merchant=merchant-42&dryRun=false HTTP/1.1
Host: payments.example.test
Content-Type: application/json
X-Client-Id: orders-service-prod
X-Key-Id: hmac-key-2026-11
X-Signature-Algorithm: hmac-sha256-v1
X-Timestamp: 1795800000
X-Nonce: BuwLne8MqjqxIunYbVKmsw
X-Content-SHA256: <base64url-sha256-body>
X-Signature: <base64url-hmac>

{"amount":120000,"currency":"VND"}
```

Canonical request consisting of **11 UTF-8 lines**, separated by LF (`\n`), **no trailing LF**:

```text
HMAC-SHA256
v1
payments-api-prod
orders-service-prod
hmac-key-2026-11
POST
/v1/payments?merchant=merchant-42&dryRun=false
application/json
<base64url-sha256-body>
1795800000
BuwLne8MqjqxIunYbVKmsw
```

`<...>` values are explanatory placeholders, not real signatures or hashes. The timestamp above is fixed for illustration; live requests must use current epoch seconds.

**Meaning of each field:**

| Line | Content | Why sign it? |
| --- | --- | --- |
| 1 | `HMAC-SHA256` | Locks the algorithm per contract; algorithm header must match this label. |
| 2 | `v1` | Locks the canonicalization version. |
| 3 | `payments-api-prod` | Binds audience, preventing cross-service signature replay. |
| 4 | `orders-service-prod` | Binds the declared client identity. |
| 5 | `hmac-key-2026-11` | Binds the specific credential. |
| 6 | `POST` | Protects the HTTP method. |
| 7 | Raw path + query | Protects endpoint and parameters in **actual order**. |
| 8 | `application/json` | Protects Content-Type per published normalization rule. |
| 9 | Base64URL(SHA-256(body bytes)) | Protects received body bytes by feeding their digest into the MAC-covered data. |
| 10 | Epoch seconds | Enables server-side freshness window checks. |
| 11 | Random nonce | Detects reused requests when paired with an atomic server nonce store. |

**Mandatory rules of this sample contract:**

- Method is ASCII uppercase; raw target starts with `/` and includes path + query exactly as seen at the verification boundary. Keep `%2F` distinct from `/`, `%20` distinct from `+`, and preserve query order and duplicate keys.
- `Content-Type` trims only leading/trailing ASCII spaces/tabs; if absent, use an empty string. Reject duplicate or syntactically ambiguous signed headers. Never silently merge headers per framework defaults unless the contract specifies so.
- Body bytes are hashed with SHA-256 **before JSON parsing/re-serialization**, decompression, or re-encoding. This contract allows `Content-Encoding` only when absent or `identity`.
- Header `X-Content-SHA256` must match the server's computed body hash, and that digest is included in the canonical string. `X-Signature` is excluded from signed data.
- Timestamp is UTC Unix epoch **seconds**; nonce is randomly generated with at least 128 bits and bounded syntax/length. Forbid CR/LF inside canonical fields and bound total request size.
- `X-Signature-Algorithm` must equal exact `hmac-sha256-v1`, and key policy must allow it. This string is **not** passed directly to Java `Mac.getInstance(...)`. Algorithm and version are locked by the **first two lines** of the canonical request.
- Audience is a fixed trusted value from server/target-API config; never trust an arbitrary client-supplied audience header.

If one side uses Java `HmacSHA256` and the other uses an HMAC-SHA256 library in another language, their MACs **must still match** when raw secrets and canonical request bytes match. Conversely, even if both use JCA `HmacSHA256`, differing line endings, queries, or JSON bodies yield different signatures.

### 4.1. Why Have Both a Body Hash and HMAC?

`SHA-256(bodyBytes)` condenses a potentially large body into a fixed 32-byte digest. HMAC then signs the string containing that digest and the other HTTP fields. This keeps canonical formatting stable while detecting any payload changes.

Trust rests on **HMAC over the canonical request**, not on SHA-256 alone. An attacker can modify the body and recompute the body hash, but **cannot produce a valid MAC** without the shared secret, assuming HMAC is sound and the key is uncompromised.

## 5. Java 17+ Example: Algorithm Names from Body Hash to Signature

The program below can be placed in `AlgorithmNameDemo.java` and run on JDK 17+. It demonstrates the exact name strings required:

- `"SHA-256"` → `MessageDigest` for body hashing.
- `"HmacSHA256"` → `Mac` and `SecretKeySpec` for signing.
- `"HMAC-SHA256"`, `"v1"` → canonical request per contract.
- `"hmac-sha256-v1"` → accepted wire protocol label.

The program simulates client and server sharing a secret for learning purposes. A production HTTP adapter must still read raw request bytes directly, validate single-valued headers and bounds, fetch secrets from a registry, verify timestamp/nonce, and enforce authorization.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Arrays;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class AlgorithmNameDemo {
    private static final String DIGEST_ALGORITHM = "SHA-256";
    private static final String JCA_MAC_ALGORITHM = "HmacSHA256";
    private static final String CANONICAL_ALGORITHM = "HMAC-SHA256";
    private static final String WIRE_ALGORITHM = "hmac-sha256-v1";
    private static final String AUDIENCE = "payments-api-prod";

    private static final Base64.Encoder B64 =
            Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder B64_DECODER =
            Base64.getUrlDecoder();

    private AlgorithmNameDemo() {}

    record RequestToSign(
            String method, String rawTarget, String contentType,
            byte[] body, String clientId, String keyId,
            String timestamp, String nonce) {}

    record SignedHeaders(
            String algorithm, String contentSha256, String signature) {}

    private static String sha256Base64Url(byte[] body)
            throws GeneralSecurityException {
        byte[] digest = MessageDigest.getInstance(DIGEST_ALGORITHM)
                .digest(body);
        return B64.encodeToString(digest);
    }

    private static String trimOws(String value) {
        if (value == null) return "";
        int first = 0;
        int last = value.length();
        while (first < last
                && (value.charAt(first) == ' ' || value.charAt(first) == '\t')) {
            first++;
        }
        while (last > first
                && (value.charAt(last - 1) == ' ' || value.charAt(last - 1) == '\t')) {
            last--;
        }
        return value.substring(first, last);
    }

    private static String canonical(RequestToSign r, String bodyHash) {
        String[] fields = {
                CANONICAL_ALGORITHM, "v1", AUDIENCE,
                r.clientId(), r.keyId(),
                r.method(), r.rawTarget(), trimOws(r.contentType()),
                bodyHash, r.timestamp(), r.nonce()
        };

        for (String field : fields) {
            if (field == null || field.indexOf('\r') >= 0
                    || field.indexOf('\n') >= 0) {
                throw new IllegalArgumentException("Invalid canonical field");
            }
        }
        if (!r.method().matches("[A-Z]+") || !r.rawTarget().startsWith("/")) {
            throw new IllegalArgumentException("Invalid method/raw target");
        }
        return String.join("\n", fields); // Exactly 11 lines, no trailing LF.
    }

    private static byte[] hmac(byte[] rawKey, String canonical)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance(JCA_MAC_ALGORITHM);
        SecretKeySpec key = new SecretKeySpec(rawKey, JCA_MAC_ALGORITHM);
        mac.init(key);
        return mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8));
    }

    static SignedHeaders sign(RequestToSign request, byte[] rawKey)
            throws GeneralSecurityException {
        String bodyHash = sha256Base64Url(request.body());
        String canonical = canonical(request, bodyHash);
        String signature = B64.encodeToString(hmac(rawKey, canonical));
        return new SignedHeaders(WIRE_ALGORITHM, bodyHash, signature);
    }

    static boolean verify(
            RequestToSign received, SignedHeaders headers, byte[] rawKey)
            throws GeneralSecurityException {
        if (headers == null || !WIRE_ALGORITHM.equals(headers.algorithm())) {
            return false; // Disallow client algorithm choice/fallback.
        }
        if (headers.contentSha256() == null
                || headers.signature() == null) {
            return false;
        }
        try {
            String bodyHash = sha256Base64Url(received.body());
            if (!bodyHash.equals(headers.contentSha256())) {
                return false;
            }
            // HMAC-SHA256 = 32 bytes = 43 unpadded Base64URL chars.
            if (!headers.signature().matches("[A-Za-z0-9_-]{43}")) {
                return false;
            }
            byte[] supplied = B64_DECODER.decode(headers.signature());
            if (supplied.length != 32 ||
                    !B64.encodeToString(supplied).equals(headers.signature())) {
                return false;
            }

            String canonical = canonical(received, bodyHash);
            byte[] expected = hmac(rawKey, canonical);
            return MessageDigest.isEqual(expected, supplied);
        } catch (IllegalArgumentException ex) {
            return false;
        }
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        byte[] secret = new byte[32];
        new SecureRandom().nextBytes(secret);
        // Simulate two copies provisioned via secure channel.
        byte[] clientKey = Arrays.copyOf(secret, secret.length);
        byte[] serverKey = Arrays.copyOf(secret, secret.length);

        byte[] nonce = new byte[16];
        new SecureRandom().nextBytes(nonce);
        byte[] body = "{\"amount\":120000,\"currency\":\"VND\"}"
                .getBytes(StandardCharsets.UTF_8);

        RequestToSign request = new RequestToSign(
                "POST",
                "/v1/payments?merchant=merchant-42&dryRun=false",
                "application/json",
                body, "orders-service-prod", "hmac-key-2026-11",
                Long.toString(Instant.now().getEpochSecond()),
                B64.encodeToString(nonce));

        SignedHeaders signed = sign(request, clientKey);
        System.out.println("Valid: " + verify(request, signed, serverKey));

        RequestToSign modifiedRequest = new RequestToSign(
                request.method(),
                "/v1/payments?merchant=merchant-99&dryRun=false",
                request.contentType(), request.body(), request.clientId(),
                request.keyId(), request.timestamp(), request.nonce());
        System.out.println("Modified URI accepted: " +
                verify(modifiedRequest, signed, serverKey));

        SignedHeaders downgraded = new SignedHeaders(
                "none", signed.contentSha256(), signed.signature());
        System.out.println("Downgrade accepted: " +
                verify(request, downgraded, serverKey));

        Arrays.fill(secret, (byte) 0);
        Arrays.fill(clientKey, (byte) 0);
        Arrays.fill(serverKey, (byte) 0);
    }
}
```

Expected output:

```text
Valid: true
Modified URI accepted: false
Downgrade accepted: false
```

**Explanation:** `sign(...)` hashes the body with SHA-256, builds the canonical string, and computes HMAC via a `Mac` initialized with the raw secret key. `verify(...)` rejects out-of-policy algorithm names, recomputes the body hash from received body bytes, rebuilds the canonical string, and compares **MAC bytes** with `MessageDigest.isEqual`. This simulates signing/verifying over the same data structure; real systems extract fields from actual HTTP requests and look up secrets by `(clientId, keyId)`.

The secret arrays are zeroed at the end of the demo; Java/JVM/providers may still retain copies in memory. Never rely on `Arrays.fill` as a guarantee of full key erasure, and never put real secrets in logs, source code, or public test fixtures.

### 5.1. Key Invariant of the Program

Given **the same secret bytes and the same canonical request bytes**, HMAC-SHA256 must produce identical bytes across all compliant algorithm implementations. Under the same contract, changing any signed URI, body, header, timestamp, or nonce byte must produce a different MAC with overwhelming probability.

Changing `JCA_MAC_ALGORITHM` from `HmacSHA256` to `HmacSHA512` is **not merely renaming**: the MAC grows from 32 to 64 bytes, validator formats/encodings must change, clients must update together, and the wire contract needs a new version/policy. Never change a single constant on one side and expect integration to keep working.

## 6. Test Vectors: Separating Algorithm Name Errors from HTTP Errors

When HMAC verification fails, validate the **core algorithm** first, then inspect HTTP canonicalization. Fixed test vectors cleanly separate the two layers.

### 6.1. Plain SHA-256

For the ASCII bytes of `"abc"`:

```text
SHA-256("abc") =
ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad
```

Verify using `MessageDigest.getInstance("SHA-256")` and hex formatting. The output is an **unkeyed digest**, not an HMAC signature.

### 6.2. HMAC-SHA256 per RFC 4231

RFC 4231 Test Case 1 uses a 20-byte `0x0b` key and ASCII message `Hi There`. Expected HMAC-SHA256:

```text
b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7
```

Java 17:

```java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

byte[] testKey = new byte[20]; // Test vector only, not a production key.
Arrays.fill(testKey, (byte) 0x0b);
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(testKey, "HmacSHA256"));
byte[] result = mac.doFinal("Hi There".getBytes(StandardCharsets.US_ASCII));

String actual = HexFormat.of().formatHex(result);
String expected =
        "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7";
System.out.println(actual.equals(expected)); // true
```

This is a standalone **JCA/HMAC** check. It does not test URI, body hash, timestamp, nonce, or key registry. If the HMAC test vector passes yet HTTP signatures fail, check raw secret, canonical bytes, and wire formatting before changing providers or algorithms.

### 6.3. MAC Encoding Is Another Part of the Contract

The same 32-byte MAC can be encoded as:

- **Hex**: 64 hex characters, common in documentation/test vectors.
- **Standard Base64**: 44 characters, typically ending with one `=` padding character.
- **Unpadded Base64URL**: 43 characters using `A-Z`, `a-z`, `0-9`, `-`, `_`.

All three text strings can represent **the exact same MAC bytes**, yet the server must enforce the single format published in the contract. Never compare hex and Base64URL strings as if equivalent. When checking a MAC, decode the specified format and compare **bytes**.

## 7. Algorithm Selection and Key Rotation Policy

Pinning the algorithm per credential lets the server distinguish **key rotation** from **algorithm migration**:

| Scenario | Client ID | Key ID | Algorithm name | Action |
| --- | --- | --- | --- | --- |
| Active | `orders-service-prod` | `k-2026-09` | `hmac-sha256-v1` | Verify with matching secret while key is valid. |
| Normal rotation | `orders-service-prod` | `k-2026-11` | `hmac-sha256-v1` | Provision independent new secret; keep same algorithm. |
| Controlled algorithm migration | `orders-service-prod` | `k-next` | `hmac-sha512-v2`, **if designed** | Define new canonical layout, MAC operation, test vectors, and policy. |
| Old key revoked | `orders-service-prod` | `k-2026-09` | `hmac-sha256-v1` | **Reject**, even if HMAC with old secret still matches. |

`hmac-sha512-v2` in the table is merely a **hypothetical contract label**. It does **not become valid** or accepted by the server unless the system fully implements and publishes a v2 contract.

When migrating algorithms:

1. Create a **new contract version** specifying wire algorithm label, JCA name, canonical fields, body digest, signature format, timestamp/nonce, and test vectors.
2. Issue new credentials, ideally with independent new secrets; bind each key to client, audience, and allowed algorithm/version.
3. Run both contracts concurrently for a **bounded transition window**, requiring each request to select an allowed key/version. Never guess algorithms by trying multiple MACs until one matches.
4. Track usage ratios per key/algorithm, migrate clients to the new version, then revoke old keys/contracts.
5. Never fall back when a client's requested algorithm label violates policy, even during an active migration.

**Secret rotation** generally keeps the same algorithm name; **algorithm migration** changes the signing contract. They are distinct operations that can be coordinated, yet must be managed separately to avoid outages and downgrades.

## 8. Algorithm Name Inside the Full HTTP Verification Flow

JCA functions check only **the cryptographic part**. The server must run a full pipeline before accepting any request.

```mermaid
flowchart TD
    A["HTTP request arrives"] --> B["Check size, syntax, and duplicate headers"]
    B --> C["Read clientId/keyId and protocol algorithm label"]
    C --> D["Check algorithm allowlist + registry + audience"]
    D -->|Invalid or missing key| X["401: reject authentication"]
    D -->|Valid| E["Check timestamp within window"]
    E -->|Invalid| X
    E -->|Valid| F["Build body hash + canonical request from received bytes"]
    F --> G["JCA Mac with exact secret and pinned algorithm"]
    G --> H{"MAC matches?"}
    H -->|No| X
    H -->|Yes| I["Atomically claim nonce in shared store"]
    I -->|Duplicate or store unavailable| X
    I -->|Success| J["Create authenticated client principal from registry"]
    J --> K{"Authorized for resource/tenant?"}
    K -->|No| Y["403: deny authorization"]
    K -->|Yes| Z["Execute business logic"]
```

Before MAC verification succeeds, `clientId`, `keyId`, and algorithm label are merely **self-asserted lookup inputs**, not an authenticated principal. Only after MAC and nonce checks succeed does the server create a principal with scope/tenant from the trusted registry.

### 8.1. Timestamp and Nonce Are Application Responsibilities

Suppose the contract permits timestamps within **±300 seconds** of server time. Beyond checking time bounds, the server must ensure:

- Nonces have sufficient randomness (e.g., at least 128 bits), validated syntax, and bounded length.
- Both timestamp and nonce **appear inside the HMAC-signed data**, rather than relying on unsigned metadata easily tampered with.
- The nonce store supports **atomic put-if-absent**, shared across all nodes, scoped to keys such as `(audience, clientId, keyId, nonce)`.
- Nonce TTL covers the full window a request may stay valid; for ±300 seconds, roughly **610 seconds from claim time** provides a safety margin.
- If the nonce store is unavailable, do not skip the check and allow sensitive requests through by default.

HMAC does not prevent replay on its own. An old request with a valid MAC and valid algorithm name can still be replayed without a nonce store.

### 8.2. Authentication vs. Authorization

A valid signature authenticates the request against a registered credential. For example, `orders-service-prod` produces a valid HMAC-SHA256 signature yet requests creating a payment for tenant `merchant-99` while the registry authorizes only `merchant-42`: **authentication passes, authorization must deny with 403**. If the key is revoked or MAC fails, reject at authentication (e.g., 401) before evaluating permissions.

An algorithm name conveys no roles or permissions. `X-Signature-Algorithm: hmac-sha256-v1` says nothing about whether a client holds `payments:create` or which tenant's data it may access.

## 9. Proxy/Gateway Bugs Commonly Mistaken for Algorithm Errors

Traversing a CDN, load balancer, reverse proxy, or API gateway can alter signed fields without touching `HmacSHA256`.

| Issue | Scenario | What to check |
| --- | --- | --- |
| URI rewrite | Client signs `/public/payments`; backend verifies `/internal/payments`. | Where raw target is read and where verification runs (before/after rewrite). |
| Query normalization | Proxy reorders `a=1&b=2` to `b=2&a=1`. | Whether the contract signs raw query preserving order. |
| Percent-encoding decode | `%2F` turns into `/`, `%20` into `+`. | Original path/query bytes and how the framework exposes the URI. |
| JSON/body mutation | Middleware re-serializes JSON or decompresses payload. | Whether body hash runs on **pre-transform bytes**. |
| Header normalization | Gateway adds charset to Content-Type or merges duplicate headers. | Whether signed headers match identically in value/syntax on both sides. |
| Charset mismatch | One side signs UTF-8; the other uses host default charset. | Explicitly use `StandardCharsets.UTF_8` and fixed bytes. |
| Wrong credential selected | Gateway routes to another environment; keyId exists under another audience. | Registry, audience, and per-environment algorithm/key binding. |
| Spoofed principal header | External client injects `X-Authenticated-Client`. | Gateway must strip internal headers and pass principal over a trusted channel after verify. |

Never change algorithms or secrets just because of a MAC mismatch. Inspect layers in order: raw key **bytes**, body digest, canonical request **bytes**, JCA algorithm, signature encoding, and transit mutations. Redact secrets or sensitive data in debug logs.

## 10. Test Matrix for Algorithm Names and HMAC Requests

| Test case | Expected result | What it proves |
| --- | --- | --- |
| `MessageDigest("SHA-256")` on `"abc"` | Matches known SHA-256 digest. | Correct hash function name and encoding. |
| `Mac("HmacSHA256")` on RFC 4231 case 1 | Matches HMAC-SHA256 test vector. | Correct provider/SecretKeySpec/Mac algorithm. |
| Pass `"SHA-256"` instead of `"HmacSHA256"` to `Mac` | Rejected as invalid/unavailable MAC algorithm. | Separation of digest and MAC algorithms. |
| Both sides use identical raw key and canonical bytes | Identical MACs. | Consistent contract across languages/providers. |
| Change algorithm header to `none` | Rejected; never skips MAC. | Allowlist and anti-downgrade. |
| Change wire algorithm without changing key policy | Rejected. | Algorithm pinned by key/version. |
| Modify `clientId` or `keyId` after signing | Rejected. | Both fields covered in canonical data and registry. |
| Flip one byte in method, URI, Content-Type, or body | Rejected. | Integrity of signed fields. |
| Submit Base64URL signature with padding/wrong length | Rejected if contract mandates 43 unpadded chars. | Signature format validation. |
| Use old key after revocation | Rejected even though MAC matches mathematically. | Key rotation/revocation. |
| Replay identical timestamp/nonce to two nodes | At most one request claims nonce. | Atomic nonce store. |
| Valid signature targeting unassigned tenant | Returns 403. | Separation of authentication and authorization. |
| Gateway rewrites path before verification | Test detects mismatch or verifies at right boundary. | End-to-end consistency. |
| Java provider lacks configured algorithm | Fails closed with config error; no weak fallback. | Deployment algorithm policy. |

When maintaining multiple SDKs (Java, Go, Node.js), publish a **cross-language test vector suite** containing a dummy secret, method, raw path/query, Content-Type, **body bytes**, timestamp, nonce, canonical request, digest, raw MAC bytes, and encoded signature. This exposes algorithm-name or formatting mismatches immediately.

## 11. Practice Exercise

Build a mock `POST /v1/payments` API using `HMAC-SHA256`:

1. Define contract `v1` with HTTP label `hmac-sha256-v1`, body digest `SHA-256`, JCA MAC `HmacSHA256`, 11-line canonical request, and unpadded Base64URL signatures.
2. Generate a random 32-byte secret with `SecureRandom` and provision it to both sides via a lab secret store. Distinguish client ID, key ID, and secret bytes.
3. Write a Java signer using `MessageDigest` for body bytes and `Mac` + `SecretKeySpec` for the MAC; create test vectors with UTF-8 bytes, percent-encoded raw URIs, and duplicate query keys.
4. Write a server verifier that builds the canonical string from received HTTP requests, looks up `(clientId, keyId)` and audience, and rejects algorithms not on the allowlist or mismatched with key policy.
5. Add signed timestamp/nonce and an atomic nonce store. Send two concurrent requests with the same nonce to confirm at most one succeeds.
6. Add a second key ID, rotate with a new secret, and revoke the old key. When migrating from `hmac-sha256-v1` to a hypothetical `v2` contract, list every component that must change before deployment.
7. Test a gateway rewriting URIs or middleware re-serializing bodies, verifying where canonical strings are captured. End with a validly signed request lacking tenant permission to confirm the server denies at authorization.

**Self-assessment:** Why are `SHA-256` and `HmacSHA256` not interchangeable in JCA? Is a header-declared algorithm enough for the server to trust and run it? Does changing MAC representation from hex to Base64URL change the algorithm? Why is `keyId` not an algorithm name? If both sides use `HmacSHA256` yet signatures differ, which bytes should you inspect? Why does a valid signature not imply the request is authorized to execute?

## 12. Technical References

- **Java Security Standard Algorithm Names**: standard names used across `MessageDigest`, `Mac`, `Signature`, and other JCA services.
- **Java SE API — `java.security.MessageDigest`**: unkeyed digest API.
- **Java SE API — `javax.crypto.Mac` and `javax.crypto.spec.SecretKeySpec`**: creating/initializing MACs, representing keys, and computing outputs.
- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication**: how HMAC combines keys and hash functions.
- **RFC 4231 — Test Vectors for HMAC-SHA**: HMAC-SHA256/HMAC-SHA512 vectors for verifying implementations.
- **RFC 4648 — Base Encodings**: hex/Base64/Base64URL as encoding formats, not cryptographic algorithms.

**Algorithm names** must be understood per layer: **`SHA-256` is the hash function, `HmacSHA256` is the Java name for the keyed MAC, and `hmac-sha256-v1` is the API's signing contract label**. A secure HMAC request authentication system fixes this mapping, signs exact canonical bytes, enforces proper credentials, prevents replay, and performs separate authorization after authentication.
