# SecretKeySpec in the JCA Mac API

## Learning Objectives

In the **JCA Mac API** chapter, `SecretKeySpec` is the class commonly used when a Java application needs to turn a **byte sequence of a shared secret** into a key object to pass to `javax.crypto.Mac`. This is a vital step in module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`: designing HTTP request authentication with HMAC using a shared secret and a canonical request containing method, URI, headers, or body per a signing contract. After key creation, the client must still sign the right data; the server must pick the right key, verify the signature, prevent replay with timestamp/nonce, handle key rotation, and enforce authorization.

This lesson focuses on the **role, API, and proper usage of `SecretKeySpec` with HMAC-SHA256**. Through this lesson, you will:

- Explain what `SecretKeySpec` is and what it does **not** handle in the request authentication flow.
- Construct `SecretKeySpec` from raw key bytes, understand the meaning of the `"HmacSHA256"` algorithm string, its two constructors, and the `getAlgorithm()`, `getFormat()`, and `getEncoded()` methods.
- Use `SecretKeySpec` with `Mac.getInstance("HmacSHA256")`, `Mac.init(...)`, and `Mac.doFinal(...)` to compute and verify MACs.
- Avoid confusing key bytes, Base64URL strings, `clientId`, `keyId`, and signatures.
- Integrate key usage into replay protection, secret/key rotation management, proxy/gateway testing, and separating authentication from authorization.

## 1. Where Does `SecretKeySpec` Sit in JCA/JCE?

The Java Cryptography Architecture (JCA), along with the cryptographic APIs in the JDK, provides two distinct roles:

- **`javax.crypto.Mac`:** the object that executes the MAC algorithm, such as `HmacSHA256`. It accepts an initialized key and the message/canonical request bytes.
- **`javax.crypto.spec.SecretKeySpec`:** an object representing a **symmetric secret key built from existing bytes**. It implements the `javax.crypto.SecretKey` interface so `Mac.init(Key)` can accept the key.

Basic implementation flow:

```text
[Shared secret from trusted provisioning flow]
                   |
                   v
         raw key bytes (byte[])
                   |
                   v
     new SecretKeySpec(keyBytes, "HmacSHA256")
                   |
                   v
     Mac.getInstance("HmacSHA256")
           mac.init(secretKey)
                   |
                   v
     mac.doFinal(UTF8(canonicalRequest))
                   |
                   v
          HMAC bytes (32 bytes)
                   |
                   v
       Base64URL for signature transmission
```

`SecretKeySpec` **does not generate random keys**, store keys securely, invoke HMAC, or authenticate HTTP requests. It only wraps key material under an algorithm name to pass into cryptographic APIs.

### 1.1. Distinguishing Five Important Components

| Component | Example | Responsibility |
| --- | --- | --- |
| `clientId` | `orders-service-prod` | Public identifier for the server to look up the client registry; self-declared in the request and untrusted until verified. |
| `keyId` | `hmac-2026-11` | Selects the right credential version for the client; supports rotation. Not a secret. |
| **Shared secret bytes** | 32 random bytes | Secret provisioned and protected on both sides; never sent directly in the request. |
| **`SecretKeySpec`** | `new SecretKeySpec(raw, "HmacSHA256")` | In-memory `SecretKey` object used to initialize the HMAC computation. |
| **HMAC signature** | Base64URL-encoded MAC | Output computed over the canonical request, sent in `X-Signature` for server verification. |

Common point of confusion: the server may **read `X-Key-Id` to look up the secret**, but can only authenticate the client identity **after** the HMAC validates and all mandatory checks pass. An `X-Client-Id` header alone does not prove the sender possesses the key.

## 2. The `SecretKeySpec` API

The class lives in package:

```java
import javax.crypto.spec.SecretKeySpec;
```

Two commonly used constructors:

```java
SecretKeySpec(byte[] key, String algorithm)

SecretKeySpec(byte[] key, int offset, int len, String algorithm)
```

For HMAC-SHA256, the algorithm passed to the constructor is the standard Java algorithm name `"HmacSHA256"`, matching `Mac.getInstance("HmacSHA256")`.

| API | Meaning | Notes |
| --- | --- | --- |
| `new SecretKeySpec(bytes, "HmacSHA256")` | Uses the entire byte array as the key. | `bytes` must be the **raw secret**, not un-decoded Base64/hex characters. |
| `new SecretKeySpec(buffer, offset, len, "HmacSHA256")` | Takes a byte slice from a source array as the key. | `offset` and `len` must be valid; useful when a buffer holds data outside the key region. |
| `getAlgorithm()` | Returns the declared algorithm name. | E.g., `"HmacSHA256"`. Not a validation of key quality or entropy. |
| `getFormat()` | Returns the key format. | For `SecretKeySpec`, returns `"RAW"`. |
| `getEncoded()` | Returns the key bytes in RAW format. | **Sensitive**; never log or transmit over HTTP. |

`SecretKeySpec` copies the source bytes at construction time. If the source array is later modified, the bytes wrapped inside `SecretKeySpec` remain unchanged. `getEncoded()` also returns an independent byte array; however, every such copy holds the secret and must be protected.

```java
import javax.crypto.spec.SecretKeySpec;
import java.util.Arrays;

byte[] raw = new byte[32]; // In practice: read provisioned key from secret store.
Arrays.fill(raw, (byte) 0x2A); // Dummy bytes for API example only; DO NOT generate real keys like this.
SecretKeySpec spec = new SecretKeySpec(raw, "HmacSHA256");

Arrays.fill(raw, (byte) 0);
System.out.println(spec.getAlgorithm()); // HmacSHA256
System.out.println(spec.getFormat());    // RAW

byte[] copied = spec.getEncoded();        // Still contains wrapped key bytes.
System.out.println(copied.length);       // 32
Arrays.fill(copied, (byte) 0);
```

**Never use a key filled with `0x2A` in real environments**: this snippet only demonstrates constructor copying behavior. Security note: even if you zero out `raw` or `copied` with `Arrays.fill`, you **cannot guarantee** all copies in heap/JVM/provider memory are wiped; `SecretKeySpec` retains its own copy. Minimize lifetime, process access, heap dumps, and the number of secret copies.

### 2.1. This Class Does Not Validate Key Quality

`SecretKeySpec` does not verify whether the byte array has strong entropy, was issued to the right client, is still valid, or is usable on the current server. The constructor accepts the supplied algorithm name and copies the bytes, while actual compatibility checks against the provider/algorithm typically happen during `Mac.init(...)`. For null/empty keys or invalid offset/length, construction itself may be rejected.

Therefore, before using a key, the application needs its own controls: key format/length, provisioning source, credential status, permitted client/audience, key rotation, and usage policy.

### 2.2. How Does `SecretKeySpec` Differ from `KeyGenerator`?

`KeyGenerator` creates keys for an algorithm, whereas `SecretKeySpec` **wraps existing key bytes**:

```java
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import java.security.SecureRandom;

KeyGenerator generator = KeyGenerator.getInstance("HmacSHA256");
generator.init(256, new SecureRandom());
SecretKey generatedKey = generator.generateKey();

// When wrapping separately provisioned shared secret bytes:
// SecretKey sharedKey = new SecretKeySpec(existingRawBytes, "HmacSHA256");
```

This shows key generation when supported by a JCA provider. A provider-managed `SecretKey` may forbid exporting raw key bytes via `getEncoded()` (returning `null`); that is normal for keys governed by non-exportable policies. Never force every key into `SecretKeySpec` if an HSM/KMS/provider supplies a key handle or HMAC capability without exposing raw bytes.

In HMAC integrations with a **shared secret on both sides**, you need a secure provisioning workflow so both client and server can access the corresponding credential. `SecretKeySpec` is only an in-memory representation of bytes a Java application already obtained, not a key exchange protocol.

## 3. Generating and Provisioning Raw Key Bytes Properly

For HMAC-SHA256, a practical choice is **32 bytes generated by a CSPRNG** (256 random bits). Never use `Random`, client names, timestamps, guessable passwords, or arbitrarily concatenated UUIDs as a strong secret.

```java
import java.security.SecureRandom;
import java.util.Base64;

byte[] rawKey = new byte[32];
new SecureRandom().nextBytes(rawKey);

// Encode solely for transmission over a SECURE PROVISIONING FLOW:
String encodedForProvisioning =
        Base64.getUrlEncoder().withoutPadding().encodeToString(rawKey);

// Receiver decodes BACK into the exact raw key bytes:
byte[] restoredKey =
        Base64.getUrlDecoder().decode(encodedForProvisioning);
SecretKeySpec secretKey =
        new SecretKeySpec(restoredKey, "HmacSHA256");
```

Never print `rawKey` or `encodedForProvisioning` to the console or logs. **Base64URL is not encryption**: anyone who reads the string can recover the raw key. Use a secret manager/KMS, least-privilege access, secure provisioning, and proper auditing.

### 3.1. Very Common Mistake: Using UTF-8 of Base64 as the Key

Suppose a 32-byte secret is provisioned as an unpadded Base64URL string (typically 43 characters long). These two approaches are **not equivalent**:

```java
String keyText = secretStore.read("orders/hmac-2026-11");

// RIGHT: decode the representation back to the original 32 bytes.
byte[] correct = Base64.getUrlDecoder().decode(keyText);
SecretKeySpec validKey = new SecretKeySpec(correct, "HmacSHA256");

// WRONG if keyText is provisioned Base64URL data:
byte[] wrong = keyText.getBytes(java.nio.charset.StandardCharsets.UTF_8);
SecretKeySpec wrongKey = new SecretKeySpec(wrong, "HmacSHA256");
```

`correct` holds the original key bytes; `wrong` holds the ASCII/UTF-8 bytes of the key's **textual representation**. Both can construct a `SecretKeySpec`, yet they will produce completely different HMAC signatures. Do not try to patch around this by blindly calling `trim()` or switching encodings: define one explicit credential format (Base64URL, standard Base64, or hex), validate its syntax, and decode properly.

### 3.2. Who Should Hold the Shared Secret?

The client-side secret resides where the application can compute MACs, typically a backend or service operated by the organization. The server-side secret resides in a secure vault/secret manager or cryptographic provider with restricted access.

- Each **client**, environment, and API/audience scope should have its own separate secret according to the permission model.
- Never commit secrets to repositories, source code, public test fixtures, Docker images, or pipeline logs.
- Never embed long-lived secrets in frontend JavaScript or mobile apps where device users can extract them; place signing on a trusted backend or use a different appropriate authentication model.
- Never send the raw secret in `X-Signature` or `X-Key-Id` headers. The signature header carries only the **computed MAC**, and key ID carries only the **key version identifier**.
- When compromise is suspected, **revoke and replace with a new secret**, because anyone holding the secret can forge valid new signatures.

## 4. Combining `SecretKeySpec` with `Mac` to Sign Requests

HMAC signs **message bytes** and does not understand HTTP natively. Client and server must define a shared *canonical request contract*: method, raw target (URI/path+query), signed headers, body hash, timestamp/nonce, client ID, key ID, and audience if required.

An illustrative `v1` contract has **11 lines**, joined by LF (`\n`) with **no trailing LF**:

```text
HMAC-SHA256
v1
billing-api-prod
orders-service-prod
hmac-2026-11
POST
/v1/payments?merchant=merchant-42
application/json
<base64url-sha256-of-exact-body-bytes>
1795800000
Q9E_qfRQbZ-6VZ_UZ2zYgg
```

Field order is: **contract algorithm label, version, audience, client ID, key ID, method, raw path+query, Content-Type, body hash, timestamp seconds, nonce**.

Example conventions:

1. Uppercase method; raw path+query preserves percent-encoding, parameter order, and slashes at the signing/verification point. Never sort query params or use a decoded-then-re-encoded URI.
2. `Content-Type` strips leading/trailing ASCII space/tab and leaves the remainder untouched; empty string if missing. Signing-relevant headers must pass syntax checks and reject ambiguous duplicates.
3. Body hash is **SHA-256 of the exact body bytes sent/received**, encoded as unpadded Base64URL. Never parse and re-serialize JSON. The example accepts only empty/`identity` `Content-Encoding` to avoid byte alterations from decompression.
4. Timestamp is Unix epoch **seconds**, nonce is a random value of at least 128 bits, and both are included in the signed data. `X-Signature` and the raw secret are **excluded** from the canonical request.
5. Canonical fields forbid CR/LF characters and must enforce length limits. `audience` is the trusted target API name (e.g., server configuration), never an authorization grant taken from a self-declared client value.
6. The Java algorithm name is `"HmacSHA256"`; the string `HMAC-SHA256` inside the canonical string is only a label of the **illustrative contract**, not a JCA class or provider name.

If an `X-Content-SHA256` header is sent separately, the server must verify it against the hash computed over the received body bytes **and** use that verified value in the canonical request. If a proxy modifies the body, URI, or `Content-Type` after the client signs, the server's canonical bytes will differ even though the shared secret has not changed.

## 5. Java 17+ Example: Signing and Verifying MAC with `SecretKeySpec`

The code below **runs standalone** on JDK 17+. It simulates client and server provisioned with the **same raw secret** over a secure channel, then using two separate `SecretKeySpec` objects to sign and verify. It has no Spring or HTTP SDK dependencies, so it demonstrates only the cryptographic layer; production integrations must add a registry, HTTP parser, replay store, and authorization.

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

public final class SecretKeySpecHmacDemo {
    private static final Base64.Encoder B64 =
            Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder B64_DECODER =
            Base64.getUrlDecoder();

    private SecretKeySpecHmacDemo() {}

    static String bodyHash(byte[] body) throws GeneralSecurityException {
        byte[] digest = MessageDigest.getInstance("SHA-256").digest(body);
        return B64.encodeToString(digest);
    }

    static String canonical(
            String audience, String clientId, String keyId,
            String method, String rawTarget, String contentType,
            byte[] body, String timestamp, String nonce)
            throws GeneralSecurityException {
        String normalizedContentType =
                contentType == null ? "" : trimOws(contentType);
        String[] fields = {
                "HMAC-SHA256", "v1", audience, clientId, keyId,
                method, rawTarget, normalizedContentType,
                bodyHash(body), timestamp, nonce
        };
        for (String field : fields) {
            if (field == null || field.indexOf('\r') >= 0
                    || field.indexOf('\n') >= 0) {
                throw new IllegalArgumentException("Invalid canonical field");
            }
        }
        if (!method.matches("[A-Z]+") || !rawTarget.startsWith("/")) {
            throw new IllegalArgumentException("Invalid request target/method");
        }
        return String.join("\n", fields);
    }

    static String trimOws(String input) {
        int start = 0;
        int end = input.length();
        while (start < end && (input.charAt(start) == ' '
                || input.charAt(start) == '\t')) {
            start++;
        }
        while (end > start && (input.charAt(end - 1) == ' '
                || input.charAt(end - 1) == '\t')) {
            end--;
        }
        return input.substring(start, end);
    }

    static byte[] hmac(
            byte[] rawSecret, String canonicalRequest)
            throws GeneralSecurityException {
        // SecretKeySpec only WRAPS raw bytes for JCA Mac.
        SecretKeySpec key = new SecretKeySpec(rawSecret, "HmacSHA256");
        // Mac executes the HMAC-SHA256 algorithm.
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(key);
        return mac.doFinal(
                canonicalRequest.getBytes(StandardCharsets.UTF_8));
    }

    static String sign(
            byte[] rawSecret, String canonicalRequest)
            throws GeneralSecurityException {
        return B64.encodeToString(hmac(rawSecret, canonicalRequest));
    }

    static boolean verify(
            byte[] rawSecret, String canonicalRequest, String signature)
            throws GeneralSecurityException {
        // 32-byte HMAC-SHA256 MAC -> 43 unpadded Base64URL characters.
        if (signature == null ||
                !signature.matches("[A-Za-z0-9_-]{43}")) {
            return false;
        }
        byte[] supplied;
        try {
            supplied = B64_DECODER.decode(signature);
        } catch (IllegalArgumentException ex) {
            return false;
        }
        if (supplied.length != 32 ||
                !B64.encodeToString(supplied).equals(signature)) {
            return false;  // Reject non-canonical representations.
        }
        byte[] expected = hmac(rawSecret, canonicalRequest);
        // Compare MAC bytes to minimize timing differences.
        return MessageDigest.isEqual(expected, supplied);
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        SecureRandom random = new SecureRandom();

        // SIMULATED provisioning: real secrets must come from a secret manager.
        byte[] provisionedSecret = new byte[32];
        random.nextBytes(provisionedSecret);
        String encoded = B64.encodeToString(provisionedSecret);
        byte[] clientSecret = B64_DECODER.decode(encoded);
        byte[] serverSecret = B64_DECODER.decode(encoded);

        byte[] body = "{\"amount\":120000,\"currency\":\"VND\"}"
                .getBytes(StandardCharsets.UTF_8);
        byte[] nonceBytes = new byte[16]; // 128 bits
        random.nextBytes(nonceBytes);

        String canonicalRequest = canonical(
                "billing-api-prod",
                "orders-service-prod",
                "hmac-2026-11",
                "POST",
                "/v1/payments?merchant=merchant-42",
                "application/json",
                body,
                Long.toString(Instant.now().getEpochSecond()),
                B64.encodeToString(nonceBytes)
        );

        String signature = sign(clientSecret, canonicalRequest);
        System.out.println("Valid request: " +
                verify(serverSecret, canonicalRequest, signature));

        String changedRequest = canonicalRequest.replace(
                "merchant=merchant-42", "merchant=merchant-99");
        System.out.println("Modified request accepted: " +
                verify(serverSecret, changedRequest, signature));

        // Best-effort cleanup of application arrays; does not guarantee wiping JVM copies.
        Arrays.fill(provisionedSecret, (byte) 0);
        Arrays.fill(clientSecret, (byte) 0);
        Arrays.fill(serverSecret, (byte) 0);
    }
}
```

Expected output:

```text
Valid request: true
Modified request accepted: false
```

**Explanation of the key path:** `provisionedSecret` holds the original generated bytes simulating provisioning; `clientSecret` and `serverSecret` hold the same value after decoding. In a real system, both sides receive the secret via a separate secret management channel and never exchange it over the HTTP API being authenticated. `SecretKeySpec` is constructed **inside `hmac(...)`** from the required byte array; `Mac.init(key)` loads the key into the cryptographic engine, and `doFinal(...)` computes the MAC of the canonical request's UTF-8 bytes.

**Intentional limitations of the demo:** `verify(...)` only checks the MAC of the supplied canonical string; a real HTTP server **must never trust a canonical string sent verbatim by the client**. The server must build that string itself from the actual received method, raw target, headers, and body bytes; and verify body hash, timestamp, nonce, client/key, and audience before attaching an authenticated principal. The demo does not implement a nonce store or authorization.

### 5.1. Using `Mac.update(...)` When Processing a Message Incrementally

JCA `Mac` also supports feeding data in chunks:

```java
SecretKeySpec key = new SecretKeySpec(rawSecret, "HmacSHA256");
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(key);
mac.update(part1);
mac.update(part2);
byte[] signatureBytes = mac.doFinal();
```

The output matches `mac.doFinal(concat(part1, part2))` only if all bytes and chunk order match identically. For a canonical request contract, the simplest approach remains explicitly constructing the canonical byte array and calling `doFinal(...)` once. When streaming, preserve every delimiter and byte order specified by the contract.

`Mac` holds **internal state and should not be shared across threads**. Create a dedicated instance per sign/verify operation or use provider-safe instance management. Never let concurrent requests call `init`/`update`/`doFinal` on the same `Mac`.

## 6. Validating the Right Key Before Establishing an Authenticated Principal

In an API with multiple clients and multiple key versions, headers often include:

```http
X-Client-Id: orders-service-prod
X-Key-Id: hmac-2026-11
X-Timestamp: <unix-epoch-seconds>
X-Nonce: <random-base64url>
X-Content-SHA256: <body-hash-base64url>
X-Signature: <hmac-sha256-base64url>
```

`X-Client-Id` and `X-Key-Id` are **unauthenticated lookup hints**. The server can fetch the credential for that pair, but must verify that the credential belongs to the right client, is still valid, matches the expected audience, and is permitted to use `HmacSHA256` per **server policy**. Never let the client pick a weaker algorithm or `none`.

Server-side flow:

```mermaid
flowchart TD
    A["Receive HTTP request"] --> B["Validate syntax/size, raw target, headers, and body bytes"]
    B --> C["Timestamp within acceptance window?"]
    C -- No --> X["401: reject authentication"]
    C -- Yes --> D["Lookup (clientId, keyId) in registry"]
    D --> E["Client/key ACTIVE, valid audience, not expired?"]
    E -- No --> X
    E -- Yes --> F["Read secret from trusted store, build SecretKeySpec"]
    F --> G["Mac.init(key), compute MAC from canonical request"]
    G --> H["MAC and body hash match?"]
    H -- No --> X
    H -- Yes --> I["Atomically claim nonce in shared store"]
    I -- Duplicate/unavailable --> X
    I -- Success --> J["Establish authenticated client principal"]
    J --> K["Check scope, tenant, resource, action"]
    K -- Insufficient permissions --> Y["403: reject authorization"]
    K -- Permitted --> Z["Execute business logic"]
```

`Mac` and `SecretKeySpec` appear only in the MAC recomputation step. Timestamp/nonce checks and permissions are the application's responsibility and do not come built into `SecretKeySpec`.

### 6.1. HTTP Request Verification Pseudocode

```text
validateUniqueSignedHeadersAndRequestSize(request)
t = parseTimestampSeconds(request.X-Timestamp)
if abs(nowSeconds - t) > 300: reject 401

client = registry.findClient(request.X-Client-Id)
credential = registry.findCredential(client.id, request.X-Key-Id)
if client/key disabled or expired: reject 401
if expectedAudience not permitted for credential/client: reject 401

rawSecret = secretStore.resolve(credential.secretRef)
bodyHash = Base64URL(SHA256(exactReceivedBodyBytes))
if bodyHash != request.X-Content-SHA256: reject 401
canonical = buildCanonicalFromReceivedRequest(
    expectedAudience, client.id, credential.keyId,
    method, rawTarget, contentType, bodyHash, t, nonce
)
expectedMac = JCA_Mac_HmacSHA256(new SecretKeySpec(rawSecret, "HmacSHA256"),
                                 UTF8(canonical))
if !constantTimeEqual(expectedMac, decode(request.X-Signature)): reject 401

if !nonceStore.claimOnce(audience, client.id, credential.keyId,
                         nonce, ttlSeconds=610): reject 401
principal = buildPrincipalFromServerRegistry(client)
if !authorize(principal, action, resource, tenant): reject 403
processRequest()
```

The **±300 seconds** timestamp window is only an illustrative policy; production systems must account for clock skew, latency, and security requirements. If timestamps up to 300 seconds in the future and 300 seconds in the past are accepted, nonces must be retained long enough to cover the entire replayable duration—for example, a **610-second TTL from claim time** for a 600-second total span. The nonce store must use an **atomic put-if-absent operation** shared across instances. Never use separate `GET` then `SET` calls.

**Anti-replay nonces do not replace idempotency.** A payment operation re-sent with a fresh nonce still carries a valid HMAC signature; the system needs idempotency keys and business constraints to prevent duplicate execution.

### 6.2. Signature Comparison and Authentication Errors

HMAC-SHA256 produces 32 bytes. Upon receiving `X-Signature`, validate Base64URL syntax and canonical length, decode to bytes, and compare with the expected MAC using `MessageDigest.isEqual(expectedBytes, suppliedBytes)`. Avoid `String.equals` or byte-by-byte comparisons that short-circuit at the first mismatched byte. Errors such as nonexistent client, revoked key, or invalid MAC typically return uniform external responses (e.g., `401`) to avoid leaking registry details. Internal logging should record safe reason codes, correlation ID, and client ID/key ID where appropriate, while strictly never logging secrets.

## 7. How Does Key Rotation Connect to `SecretKeySpec`?

`SecretKeySpec` has no `rotate()`, `ACTIVE` state, or TTL features. Each time the application signs or verifies with a new credential, it fetches the **raw key bytes corresponding to the new key ID**, creates a `SecretKeySpec` (or uses a provider-managed key), and calls `Mac.init(...)`.

Example:

| Client ID | Key ID | Secret Location | Status |
| --- | --- | --- | --- |
| `orders-service-prod` | `hmac-2026-09` | `secrets/orders/2026-09` | `RETIRING` |
| `orders-service-prod` | `hmac-2026-11` | `secrets/orders/2026-11` | `ACTIVE` |
| `reporting-service-prod` | `hmac-2026-11` | `secrets/reporting/2026-11` | `ACTIVE` |

Identical key IDs across different clients **do not imply the same secret** if the registry scopes key IDs per client. Always look up by `(clientId, keyId)` and check client ownership.

Practical rotation workflow:

1. Generate a **completely independent new secret** using a CSPRNG, assign a new key ID, configure audience/validity, and provision it securely to the client.
2. Have the server accept both the old and new keys **during a bounded transition period**; verify each request with the secret matching the signed key ID.
3. Have the client switch to signing new requests with the new key; monitor traffic still using the old key.
4. After the transition window, mark the old key `REVOKED`, revoke read access to its secret, and invalidate key caches so revocation takes effect.
5. When key compromise is suspected, prioritize emergency revocation per incident response policy; never leave a compromised key active just to avoid migration errors.

Rotation normally **does not alter `clientId` or permissions** of the integration. `keyId` only identifies the active credential; the authenticated principal is constructed from the registry after verification. Once an old key is revoked, computing HMAC with the old secret might still yield a mathematically valid MAC, yet **authentication policy must reject that key**.

## 8. Proxy/Gateway and Canonical Bytes: Why Does a Valid Key Still Get Rejected?

HMAC signs data at the **byte** level, not the abstract “meaning” of JSON or a URI. In-flight transformations cause client and server to compute different canonical requests:

| Scenario | Why Might the MAC Fail? | How to Fix |
| --- | --- | --- |
| Gateway rewrites `/public/pay` to `/internal/pay` | Raw target no longer matches what client signed. | Verify before rewrite, or pass original values over a trusted, protected channel per contract. |
| Proxy reorders query `?a=1&b=2` to `?b=2&a=1` | The two raw target strings have different bytes. | Never sort query params if the contract signs the raw target. |
| Framework decodes `%2F` to `/` or normalizes `%20` to `+` | Signer and verifier see two different representations. | Define the boundary where raw path/query is captured; test with special-encoding vectors. |
| Middleware parses/re-serializes JSON, changing whitespace or key order | Hash of body bytes changes. | Hash the raw body bytes before parsing or transforming. |
| Gateway decompresses gzip or modifies `Content-Type` | Signed body bytes or header changed. | Specify exact signed bytes and content-encoding; e.g., accept only `identity`. |
| Gateway verifies then forwards `X-Client-Id` as principal | External clients can spoof the header if the edge fails to strip it. | Strip internal headers from internet traffic; forward authenticated principal across trust boundaries over a trusted channel. |

`SecretKeySpec` has nothing to do with URI/header normalization. When debugging signature failures, never swap secrets arbitrarily: inspect the canonical string **at the designed boundary**, body hash, MAC format, key ID, and proxy transformations. If logging canonical requests for debugging, redact sensitive data and limit retention.

## 9. Common Mistakes When Using `SecretKeySpec`

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Passing `"SHA-256"` to `SecretKeySpec` while calling `Mac.getInstance("HmacSHA256")` | Key algorithm name mismatches MAC provider; may be rejected at `init`. | Use `"HmacSHA256"` consistently across JCA. |
| Using UTF-8 bytes of a Base64 string as the raw key | Different signatures even when secret strings “look” identical. | Decode Base64URL/hex to raw key bytes. |
| Weak secret, hard-coded in source | Client impersonation or key leaks via repos/logs. | Generate 32 CSPRNG bytes; fetch from secret manager and rotate. |
| Assuming `SecretKeySpec` validates key length/expiry | Weak, expired, or wrong-client keys still get wrapped. | Enforce validation and policy in the registry; never rely on constructor. |
| Calling `getEncoded()` and logging/serializing it | Exposes raw secret. | Avoid exporting keys unless strictly needed; protect every copy. |
| Sharing one `Mac` across threads | `init/update/doFinal` state overlaps, producing wrong results. | Use a dedicated instance or safe coordination mechanism. |
| Reading a pre-built canonical string from a client HTTP header | Client could omit signing the real method, URI, or body. | Server constructs canonical string itself from the actual received request. |
| Omitting `clientId`, `keyId`, or `audience` from signature | Increases risk of key/identity confusion and cross-service replay. | Include these fields in the contract and check against registry. |
| Valid signature accepted without storing nonces | Old requests can be replayed within timestamp window. | Signed timestamp + atomic nonce store. |
| Treating a valid signature as granting all permissions | Client accesses unauthorized scopes, tenants, or resources. | Enforce independent authorization after authentication. |
| Trying to wrap non-exportable HSM keys with `SecretKeySpec` | Breaks key protection or fails because RAW bytes cannot be extracted. | Use provider API / `SecretKey` handle or a suitable MAC service. |

### 9.1. Distinguishing Authentication and Authorization by Example

Suppose `POST /v1/payments` arrives with a valid MAC created using a `SecretKeySpec` containing `orders-service-prod`'s secret and a fresh nonce:

- **Authentication:** after verifying the secret, MAC, timestamp, nonce, audience, and key status, the server authenticates **client** `orders-service-prod`.
- **Authorization:** the server must still check whether the client holds the `payments:create` scope, is permitted for tenant `merchant-42`, and has rights to the target business resource.
- If the signature is invalid or the key is revoked → **401 Unauthorized** per sample policy. If the signature is valid but the client lacks permission for that tenant → **403 Forbidden**. Having a `userId` field inside the body does not prove that end user logged in.

## 10. Properly Testing `SecretKeySpec` and HMAC

### 10.1. Unit Testing Against a Known Test Vector

You can use **RFC 4231 test case 1** to test HMAC-SHA256 independently of HTTP. The vector inputs are 20 bytes of `0x0b` and the ASCII content `"Hi There"`. Expected MAC in hex:

```text
b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7
```

Java 17+ example:

```java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

byte[] testKey = new byte[20]; // ONLY for RFC 4231 test vector.
Arrays.fill(testKey, (byte) 0x0b);
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(testKey, "HmacSHA256"));
String actualHex = HexFormat.of().formatHex(
        mac.doFinal("Hi There".getBytes(StandardCharsets.US_ASCII)));
String expectedHex =
        "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7";
System.out.println(actualHex.equals(expectedHex)); // true
```

The 20-byte key here is solely to reproduce the **standard test vector**, not a production key-generation guideline. For new HMAC-SHA256 credentials in M2M integrations, choose 32 randomly generated bytes as shown earlier.

### 10.2. End-to-End Test Matrix

| Case | Expected Result |
| --- | --- |
| Same raw secret, canonical request, and JCA algorithm on both sides | MAC matches; request accepted if all other checks pass. |
| Using Base64URL text as UTF-8 instead of decoding | MAC fails. |
| Flipping one byte in key, method, raw URI, signed header, or body | MAC fails. |
| Keeping valid MAC while changing `X-Client-Id`/`X-Key-Id` | Rejected; metadata is signed and key lookup matches client. |
| Using valid credential with wrong audience/environment | Rejected per contract audience and registry. |
| Verifying with a `REVOKED` key | Rejected before establishing authenticated principal. |
| Replaying signed request with same nonce inside window | Second attempt blocked by atomic nonce store. |
| Two concurrent requests on two nodes using the same nonce | At most one request passes nonce claim. |
| Timestamp too old or too far in the future | Rejected. |
| Proxy alters raw path, query, body, or `Content-Type` | Test detects mismatch or verifies at the defined boundary. |
| Valid signature for unauthorized tenant/scope | Rejected at authorization, e.g., 403. |
| `X-Signature` contains malformed Base64URL | Rejected before MAC comparison; application does not crash. |

Maintain **canonical request test vectors** for all client SDKs containing a dummy test secret, method, raw target, headers, exact body bytes, timestamp, nonce, canonical string, body hash, and expected MAC. This separates key-selection bugs from byte-level canonicalization bugs and surfaces gateway issues early.

## 11. Practice Exercise

Build a minimal Java client and server for `POST /v1/payments` using HMAC-SHA256:

1. Generate a **32-byte random** shared secret and provision it via secure secret configuration to both client and server. Read raw bytes and construct `SecretKeySpec(bytes, "HmacSHA256")`.
2. Use `Mac.getInstance`, `init`, and `doFinal` to compute the MAC for a canonical request containing method, raw target, `Content-Type`, SHA-256 of body, audience, client ID, key ID, timestamp, and nonce. Send the signature as Base64URL.
3. On the server, look up `(clientId, keyId)` from the registry, retrieve the matching credential's raw secret, rebuild the canonical request from actual received HTTP bytes, and compare MACs.
4. Add a replay store with atomic insert-if-absent and timestamp validation. Test replaying the same nonce and sending concurrently to two instances.
5. Provision a second key ID with a **new secret**; allow both keys briefly, then revoke the old key. Verify the client principal stays unchanged and the revoked credential is rejected.
6. Put a gateway rewriting a URI prefix in front, test signing/verifying before vs. after rewrite, and adjust the architecture so both sides compute the same canonical request.
7. Send a validly signed request targeting an unauthorized tenant, and verify that authentication succeeds while authorization returns 403.

**Self-assessment questions:** Does `SecretKeySpec` check whether a key is expired? When should you use `KeyGenerator` instead of `SecretKeySpec`? Why is `new SecretKeySpec(base64Text.getBytes(UTF_8), ...)` usually wrong? Why must two concurrent Java requests not share a mutable `Mac`? If the HMAC is valid but the nonce was already used, may the server create the principal and run business logic? If the key is right yet a gateway changes the raw path, does the root cause lie in the key or in the canonical request contract?

## 12. Further Reading

- **Java SE API, `javax.crypto.spec.SecretKeySpec`:** constructors, `RAW` format, and how secret key bytes are represented.
- **Java SE API, `javax.crypto.Mac`:** `getInstance`, `init`, `update`, `doFinal`, standard algorithm names, and provider behavior.
- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication:** principles of HMAC and using secrets with hash functions.
- **RFC 4231 — Identifiers and Test Vectors for HMAC-SHA-224, HMAC-SHA-256, HMAC-SHA-384, and HMAC-SHA-512:** reference test vectors for HMAC-SHA-256.
- **RFC 4648 — Base Encodings:** Base64URL representation. Always distinguish encoding from confidential encryption.

`SecretKeySpec` is the step that **turns a shared secret into a key usable by JCA `Mac`**. It fulfills its role properly when raw bytes are securely generated and protected, the canonical request contract is unambiguous, the server selects the right credential, and the full authentication pipeline enforces replay protection, key rotation, gateway alignment, and resource authorization.
