# Signature Output

## 1. What Is Signature Output in HMAC HTTP Request Authentication?

In **HMAC request authentication**, the client does not send the shared secret on each HTTP request. Instead, the client constructs a **canonical request** per the signing contract, uses the shared secret to compute an HMAC, and sends the **signature output** — the result of the signature computation — along with metadata that helps the server select the key and verify the request.

This lesson belongs to the **Request signature** chapter of the **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`** module. The entire system focuses on authenticating HTTP requests using HMAC with a shared secret, covering method, URI, headers, or body per contract; while preventing replay with timestamp/nonce, managing key rotation, testing proxies/gateways, and distinguishing authentication from authorization.

**Signature output** here is the MAC value generated from the normalized message; it is typically encoded into an ASCII string for transport in an HTTP header. Example:

```http
POST /v1/payments?merchantId=m-42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: client-42
X-Key-Id: key-2026-11
X-Timestamp: 1795856400
X-Nonce: B4WleKXhN9rPAB9I6mNJKw
X-Signature: <base64-hmac-sha256>

{"orderId":"O-42","amount":250000,"currency":"VND"}
```

The string inside `<...>` is a **placeholder**, not a verifiable signature. The timestamp value is illustrative data; an actual request must use a timestamp generated at signing time.

Each component has a distinct responsibility:

| Component | Role |
| --- | --- |
| `X-Client-Id` | Identifies the client so the server can look up its signing configuration; the header value itself does not prove identity |
| `X-Key-Id` | Indicates the secret version the client used; enables rotation |
| `X-Timestamp` | Signing timestamp; supports limiting the time window during which the request remains valid |
| `X-Nonce` | Fresh value for this signing event; recorded by the server to detect replay |
| `X-Signature` | String representation of the HMAC tag, compared against the result recomputed by the server |
| Method, URI, headers, body | Actual processed data; parts affecting request semantics must be bound per contract |

A valid signature output proves that its creator **knows the secret corresponding** to the identified identity/key, and that the bytes fed into HMAC have not been modified. It **does not encrypt data**, **does not by itself prevent replay**, and **does not by itself grant authorization**.

## 2. Distinguishing Raw HMAC Tag from HTTP Signature String

JCA `javax.crypto.Mac` returns `byte[]`. With `HmacSHA256`, the full output is **32 bytes (256 bits)**. Those bytes are not necessarily printable characters, so HTTP protocols typically use a deterministic encoding:

```text
Canonical request (UTF-8 bytes)
            |
            v
 HMAC-SHA256(sharedSecret, bytes)
            |
            v
      rawTag: byte[32]
            |
       Base64 encode
            |
            v
 X-Signature: ASCII text
```

| Representation for full HMAC-SHA-256 | Size | Notes |
| --- | --- | --- |
| Raw MAC | 32 bytes | Actual cryptographic output value |
| Lowercase hex | 64 ASCII chars | Each byte is encoded as two hex characters |
| Standard Base64 with padding | 44 ASCII chars | Includes trailing `=` character |
| Base64URL without padding | 43 ASCII chars | Uses a different alphabet; not automatically equivalent to standard Base64 |

Example of **length units**:

```text
raw tag:           32 bytes = 256 bits
hex(raw tag):      64 characters
Base64(raw tag):   44 characters, including one "=" padding character
Base64URL-no-pad:  43 characters
```

**String length is not tag length.** The phrase "signature of length 44" only means 44 Base64 characters under a specific contract; the underlying cryptographic value is 32 bytes.

### 2.1. Can the tag be truncated?

A protocol version may use a **truncated HMAC tag**: for instance, taking the **first 16 bytes of the raw MAC** and Base64-encoding them into a 24-character string ending in `==`. If the contract requires 16 bytes, the server must reject 8-, 15-, 17-, or 32-byte tags.

```text
fullTag = HMAC-SHA256(secret, canonicalBytes)  // 32 bytes
sentTag = first 16 bytes of fullTag            // 16 bytes
header  = Base64(sentTag)                      // 24 chars with "=="
```

**Truncate bytes before encoding.** Do not use `Base64(fullTag).substring(0,16)` or slice 16 hex characters and call it a 16-byte tag. Truncation reduces security length and must be chosen based on risk, never allowing the client to propose a shorter tag upon verification failure.

In this lesson, the primary example uses **full 32-byte HMAC-SHA-256**, encoded as **standard Base64 with padding** to maintain one consistent contract.

## 3. Which Bytes Is Signature Output Computed From?

A signature does not sign a "request object" in an abstract sense. It is computed from an **exact byte sequence**. Both sides must agree on how to represent the message before computing HMAC, commonly called a *canonicalization contract*.

An illustrative contract named `HMAC-SHA256-V1` specifies:

1. First line is the version name `HMAC-SHA256-V1`.
2. Second line is the uppercase HTTP method, e.g., `POST`.
3. Third line is the **public URI path**, using the agreed-upon raw representation.
4. Fourth line is the query string represented per contract rules; this example uses a single fixed query parameter.
5. Subsequent lines contain `Content-Type`, `clientId`, `keyId`, Unix timestamp in **seconds**, and nonce in a deterministic order.
6. Final line is the **lowercase hex of SHA-256 computed over the raw body bytes**.
7. Join lines with a single line feed byte (`\n`), UTF-8, **with no trailing line feed**.

For the illustrative request above, the canonical request looks like:

```text
HMAC-SHA256-V1
POST
/v1/payments
merchantId=m-42
content-type:application/json
client-id:client-42
key-id:key-2026-11
timestamp:1795856400
nonce:B4WleKXhN9rPAB9I6mNJKw
<body-sha256-lowercase-hex>
```

This is **ten lines**. The `<...>` part must be replaced with the actual digest before signing. Another contract might canonicalize headers differently, sort query parameters, or sign raw body bytes directly; there is no single universal default HTTP canonicalization rule across all HMAC designs.

**Especially regarding URIs:** `/v1/payments?a=1&b=2` can have a different signature than `/v1/payments?b=2&a=1`. Likewise, `%2F` can differ from `/`, `+` can differ from `%20`, and duplicate query parameters require explicit rules. If a gateway rewrites the URI before the backend verifies it, client and backend may compute HMAC over two different messages.

### 3.1. Body hash must come from actual body bytes

Two JSON payloads may be parsed into equivalent data yet be two different byte sequences:

```json
{"amount":250000,"currency":"VND"}
```

```json
{ "currency": "VND", "amount": 250000 }
```

When a contract uses `SHA-256(raw body bytes)`, differences in whitespace, field order, and encoding make the body hash and signature output differ. The sender should **serialize exactly once**, retain that `byte[]` to compute the digest, and pass that exact same `byte[]` to the HTTP client. The server computes the digest itself from the bytes it receives at the agreed boundary; never trust a client-supplied hash header without verifying it.

### 3.2. Are timestamp and nonce included in the signature?

**Yes, if the system relies on them for anti-replay.** If timestamp/nonce are added to headers only after computing the MAC and do not appear in the canonical request, an attacker can alter them in a copy without invalidating the HMAC.

When timestamp and nonce are signed:

```text
same method, path, query, body, key
+ timestamp T1 + nonce N1 -> signature S1

same method, path, query, body, key
+ timestamp T2 + nonce N2 -> signature S2
```

`S1` and `S2` normally differ. However, that only helps the server **detect** a reused nonce if the server maintains a trusted nonce store; the signature output string itself does not know whether a request has already been processed.

## 4. Putting Signature Output into an HTTP Request

A common approach is placing the signature in a header, such as `X-Signature`. The header name is illustrative and must be agreed upon by client and server. A custom `Authorization` format may be used if the protocol defines it completely, though a custom HMAC mechanism must not be confused with HTTP Message Signatures or Bearer authentication.

Sender workflow:

```mermaid
flowchart TD
    A[Prepare method, public URI, headers] --> B[Serialize body into fixed bytes]
    B --> C[Generate fresh timestamp and nonce]
    C --> D[Fetch secret by clientId/keyId]
    D --> E[Compute body hash and canonical request]
    E --> F[Generate HMAC rawTag]
    F --> G[Encode tag as Base64]
    G --> H[Attach X-Signature and metadata]
    H --> I[Send exact signed bytes over HTTPS]
```

Rules to remember:

- **Never send the shared secret** in headers, URLs, body, or logs. Headers carry only the signature output and public parameters needed for verification.
- The signature proves the current request, so **do not sign first and then modify method, URI, Content-Type, or body**. Any middleware allowed to transform signed fields must run before the signing point, or a suitable canonicalization contract must exist.
- **Do not include `X-Signature` itself in the canonical string** if the definition creates a circular dependency: needing the signature to sign the signature. Instead, contract version and key/algorithm selection parameters must be bound appropriately.
- Specify that the signature header **appears exactly once**, along with whitespace and encoding rules. Do not allow proxies or web frameworks to merge two signatures into an unpredictable value.
- Prefer sending the signature in a **header**, avoiding query strings unless specifically required, since URLs are often recorded in access logs, browser histories, traces, and caches. A valid signature could be replayed within its validity window if leaked into logs.
- HTTPS remains essential to protect requests in transit. HMAC does not provide payload confidentiality.

## 5. Java 17+: Computing HMAC and Base64 Signature Output

The example below clearly illustrates the boundary between **raw MAC bytes** and **signature output encoding**. The function receives `canonicalRequestBytes` already constructed per the signing contract; it does not guess how to order URIs or headers.

```java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class RequestSignature {
    private static final String ALGORITHM = "HmacSHA256";
    private static final int TAG_BYTES = 32;
    private static final int BASE64_CHARS = 44;

    private RequestSignature() {}

    public static byte[] rawTag(byte[] secret, byte[] canonicalRequestBytes)
            throws GeneralSecurityException {
        Objects.requireNonNull(secret, "secret");
        Objects.requireNonNull(canonicalRequestBytes, "canonicalRequestBytes");
        if (secret.length == 0) {
            throw new IllegalArgumentException("Empty HMAC secret");
        }

        // Mac is stateful: use a local instance per call.
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(secret, ALGORITHM));
        return mac.doFinal(canonicalRequestBytes);
    }

    public static String signBase64(
            byte[] secret, byte[] canonicalRequestBytes)
            throws GeneralSecurityException {
        byte[] tag = rawTag(secret, canonicalRequestBytes);
        return Base64.getEncoder().encodeToString(tag);
    }

    public static boolean verifyBase64(byte[] secret,
                                       byte[] canonicalRequestBytes,
                                       String suppliedSignature)
            throws GeneralSecurityException {
        // Contract: full 32-byte HMAC-SHA-256, standard Base64.
        if (suppliedSignature == null
                || suppliedSignature.length() != BASE64_CHARS) {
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

        // Verify canonical encoding (public syntax).
        if (!Base64.getEncoder().encodeToString(suppliedTag)
                .equals(suppliedSignature)) {
            return false;
        }

        byte[] expectedTag = rawTag(secret, canonicalRequestBytes);
        return MessageDigest.isEqual(expectedTag, suppliedTag);
    }

    public static String sha256Hex(byte[] bodyBytes)
            throws GeneralSecurityException {
        Objects.requireNonNull(bodyBytes, "bodyBytes");
        byte[] digest =
                MessageDigest.getInstance("SHA-256").digest(bodyBytes);
        return HexFormat.of().formatHex(digest);
    }
}
```

The following application example uses actual JSON bytes and joins the canonical request with LF:

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

// secretBytes: key fetched from secret manager, matching client/keyId.
byte[] bodyBytes = (
        "{\"orderId\":\"O-42\",\"amount\":250000,\"currency\":\"VND\"}"
).getBytes(StandardCharsets.UTF_8);

String bodyHash = RequestSignature.sha256Hex(bodyBytes);
String canonical = String.join("\n",
        "HMAC-SHA256-V1",
        "POST",
        "/v1/payments",
        "merchantId=m-42",
        "content-type:application/json",
        "client-id:client-42",
        "key-id:key-2026-11",
        "timestamp:1795856400",
        "nonce:B4WleKXhN9rPAB9I6mNJKw",
        bodyHash);

byte[] canonicalBytes = canonical.getBytes(StandardCharsets.UTF_8);
String xSignature = RequestSignature.signBase64(
        secretBytes, canonicalBytes);
boolean macMatches = RequestSignature.verifyBase64(
        secretBytes, canonicalBytes, xSignature);
```

This is an **example snippet**, not a production request: `secretBytes` is a variable supplied by the secret management layer, while timestamp/nonce are hardcoded so learners can easily compare outputs. In real integration, obtain the current timestamp, generate a fresh nonce for every signing operation, and send the **exact `bodyBytes`** used to compute the body hash.

Choosing a local `Mac` avoids sharing state across threads. `MessageDigest.isEqual` is used to compare **tag bytes**, reducing timing leaks compared to an early-exit loop. Rejecting malformed/wrong-length inputs early based on public metadata is appropriate. If a contract uses a 16-byte truncated tag, define a separate verifier with a fixed 16-byte length and generate output matching that version; never accept arbitrary lengths sent by the client.

## 6. Server-Side Signature Output Verification

The server must not merely "Base64-decode and check if it is 32 bytes" and stop there. Valid length only confirms **syntax**, proving nothing about the secret or the request.

A practical verification flow:

1. **Input limits and checks:** method, request size, number of signature headers, tag encoding, timestamp and nonce format. Reject empty/duplicate headers or overly long values.
2. **Look up candidate client/key:** `clientId` and `keyId` are untrusted inputs at this stage. The key resolver must confirm the key belongs to the client and is within its validity period.
3. **Check time window:** for example, the server rejects timestamps outside ±300 seconds. Validate data type, clock skew, and seconds vs. milliseconds units.
4. **Reconstruct canonical request:** use the **actually received** method, public URI, defined headers, and body bytes. Never accept a claimed body hash without verifying it.
5. **Compute HMAC and compare:** generate the tag with the candidate secret, using the contract version's fixed encoding/length, then perform a safe comparison.
6. **Anti-replay:** **only after the signature is valid**, accept the nonce via an atomic *insert-if-absent* write, scoped to the principal, in a shared store with a TTL spanning the timestamp lifetime.
7. **Authorization and business processing:** verify the principal has permission for the merchant/resource, then apply idempotency and business rules.

```mermaid
flowchart TD
    A[HTTP request + signature] --> B{Headers and timestamp valid?}
    B -- No --> X[Reject]
    B -- Yes --> C[Look up key by clientId/keyId]
    C --> D[Build canonical bytes]
    D --> E[HMAC -> expected rawTag]
    E --> F{Does signature match?}
    F -- No --> X
    F -- Yes --> G{Atomic nonce write succeeded?}
    G -- No / store error --> X
    G -- Yes --> H{Is client authorized?}
    H -- No --> Y[Reject authorization]
    H -- Yes --> I[Idempotency and business logic]
```

**Distinguishing authentication and authorization:** HMAC success only establishes that the request came from a party holding the corresponding secret (assuming the key is protected) and that the **signed** content is intact. It does not automatically grant access to every endpoint or merchant.

### 6.1. Why must a "signature prefix" not be accepted?

An insecure verifier might be written like this:

```java
// WRONG: example for recognizing the bug, do not apply in real systems.
byte[] supplied = Base64.getDecoder().decode(signatureHeader);
byte[] expected = computeFullHmac(secret, canonicalBytes);
return MessageDigest.isEqual(
        java.util.Arrays.copyOf(expected, supplied.length),
        supplied);
```

If `supplied.length == 0`, comparing two empty arrays can return equal. If just 1 byte is accepted, an adversary has roughly a 1/256 chance of guessing correctly per attempt. The server must fix tag length independently of untrusted input and **never truncate the expected tag to the length sent by the client**.

### 6.2. Should two Base64 strings be compared directly?

Decode into tag bytes, verify fixed length/encoding, and then compare bytes. `String.equals` can stop immediately on the first mismatched character and is not designed for constant-time comparison of secret MAC values. `MessageDigest.isEqual` is a more appropriate utility for this case.

## 7. Signature Output, Key Rotation, and Protocol Versions

A client may hold multiple secrets during key rotation:

```text
client-42
  key-2026-01  (old, temporarily accepted)
  key-2026-11  (new, active)
```

The `X-Key-Id` header tells the server which candidate secret to pick. This header is **not a secret** and does not need to be hidden; however, it must be bound together with client identity and contract version so that a key ID cannot be swapped outside signed data while keeping HMAC valid.

During rotation, identical canonical bytes with a different secret yield a different signature output. If the client sends the new key ID while still computing with the old secret, the verifier computes HMAC with the mismatched key and rejects the request.

**Signature length/encoding** should be tied to the signing contract version:

| Property | V1 Example | V2 Example (hypothetical) |
| --- | --- | --- |
| Algorithm | HMAC-SHA-256 | HMAC-SHA-256 |
| Tag size | 32 bytes | Deliberately truncated 16 bytes |
| Encoding | Standard Base64 with padding | Standard Base64 with padding |
| String length | 44 chars | 24 chars |
| Server acceptance | Only clients/keys permitted for V1 | Only clients/keys permitted for V2 |

Do not infer the version solely by "how long is this signature" and pick the weakest possible check. The server must maintain an allowlist of valid versions and a trusted version-checking policy. Once an old version is retired, never fall back to it if verification under the new version fails.

## 8. Retry, Replay, and Signature Output

A request with a valid signature output can be **replayed intact**. An adversary does not need to guess the tag, because the old tag is already valid. Thus, **a 256-bit tag does not replace timestamp/nonce checks**.

Suppose a customer creates a payment, the server processes it, yet the response is lost:

| Attempt | Timestamp/nonce | Signature | Idempotency key | Meaning |
| --- | --- | --- | --- | --- |
| First send | `T1/N1` | `S1` | `payment-O-42` | First request may already have been processed |
| Resend verbatim | `T1/N1` | `S1` | `payment-O-42` | Server must block **replay** if nonce was already used |
| Re-signed retry | `T2/N2` | `S2` | `payment-O-42` | Anti-replay accepts fresh nonce; idempotency prevents creating duplicate transactions |

The sender should generate a fresh timestamp and nonce and compute a new signature output on an intentional retry. The **idempotency key** must be preserved for the same business intent and protected under the signing contract; if this header affects how the server processes the transaction, external callers must not be able to alter it freely.

The server must store nonces atomically in a store sufficiently consistent across API instances. TTL must extend until the corresponding timestamp is no longer acceptable, including requests received early within clock skew. When the replay store errors out, sensitive operations should not bypass anti-replay checks.

## 9. Signature Output Passing Through Proxies/Gateways

A gateway usually forwards the signature header intact, yet may transform **signed data** such as path, query, headers, or body:

```text
Client signs:
  POST /api/v1/payments?merchantId=m-42
  X-Signature: Base64(HMAC(secret, canonicalPublicRequest))

Gateway forwards:
  POST /internal/payments?merchantId=m-42
  X-Signature: [keeps exact value above]

Backend builds canonical over /internal/payments
  -> expected tag differs -> verification fails
```

This usually cannot be fixed by "changing signature length" or "truncating Base64," because the error occurs **before the HMAC step**. The system needs one of two clear deployment patterns:

- **Verify at the gateway before rewrite**, then forward the authenticated principal to the backend over a protected channel, avoiding trusting self-asserted identity headers from the Internet.
- **Verify at the backend** with a canonical request reconstructed from trusted **public-original** components and raw body per contract; the gateway must preserve all necessary information.

Test scenarios where the gateway normalizes percent-encoding, reorders or drops duplicate query parameters, modifies `Content-Type`, compresses/decompresses the body, changes `Host`, or merges headers with the same name. Such changes can cause the expected signature to differ even when the client sends a syntactically valid Base64 string.

## 10. Common Pitfalls with Signature Output

| Symptom | Typical cause | Diagnosis / fix |
| --- | --- | --- |
| Client reports 44-char signature, server expects 64 | Client sends Base64, server expects hex | Align encoding per contract |
| Server expects 32-byte tag, receives 16 bytes | Mismatched truncation | Fix tag length per version |
| Base64 loses trailing `=` | Middleware strips padding or uses Base64URL | Explicitly choose padded standard Base64 or Base64URL |
| Signature contains `-` or `_` | Client used Base64URL | Enforce exact encoding, do not try multiple decoders |
| Signature contains spaces or newlines | Malformed header or line folding | Reject invalid input; fix SDK/proxy |
| Same JSON, different signature | Raw body bytes do not match | Check serialization/charset/body hash |
| Raw URI looks identical yet HMAC fails | Percent-encoding, query order, or path rewrite | Compare canonical bytes across both sides using safe test vectors |
| Valid signature yet server reports expired | Timestamp too old/future or wrong unit | Sync clocks, check seconds vs. milliseconds |
| Valid signature yet server reports replay | Reused nonce or HTTP client auto-retried verbatim request | Generate fresh nonce/signature per policy |
| Valid signature yet HTTP 403 | Principal lacks permission for merchant/scope | Check authorization independently |
| Fails only during key rotation | `keyId` mismatches secret or key is revoked | Reconcile key version and validity period |
| Signatures intermittently fail under heavy load | Shared stateful `Mac` across threads | Use a local `Mac` per computation |
| Logs expose full request + signature | Sensitive headers/body logged | Redact signature, secret, body; restrict log access |

When diagnosing, you can log **error code, request ID, authenticated client ID, contract version, and non-sensitive fingerprints** per security policy. Do not log shared secrets, full sensitive canonical requests, or full signatures in production, as they could aid attackers in replaying requests.

## 11. Testing Signature Output with Independent Test Vectors

A minimal **test vector** should include: algorithm, test secret, request field list, canonical bytes, body SHA-256, raw MAC in hex, and expected signature output in the exact encoding. Never use production secrets in fixtures.

### 11.1. Standard HMAC-SHA-256 vector to verify MAC/encoding layer

Example using a **20-byte test key of `0x0b`** and ASCII message `Hi There`:

```text
Key:     0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b
Message: Hi There

Expected HMAC-SHA-256 (hex, 32 bytes):
b0344c61d8db38535ca8afceaf0bf12b
881dc200c9833da726e9376c2e32cff7
```

The expected value is the **full 32-byte MAC**, split across two lines for readability. Java check:

```java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;

byte[] testKey = new byte[20];
Arrays.fill(testKey, (byte) 0x0b);

byte[] canonicalTest = "Hi There".getBytes(StandardCharsets.US_ASCII);
String expectedHex =
        "b0344c61d8db38535ca8afceaf0bf12b"
      + "881dc200c9833da726e9376c2e32cff7";

String actualBase64 =
        RequestSignature.signBase64(testKey, canonicalTest);
byte[] actualTag = Base64.getDecoder().decode(actualBase64);

if (!HexFormat.of().formatHex(actualTag).equals(expectedHex)) {
    throw new AssertionError("HMAC or output encoding is incorrect");
}
```

This test verifies HMAC computation and Base64 encoding in isolation. It **does not verify** that the HTTP client and server construct the same canonical request; that requires test vectors with real method, URI, headers, and raw body.

### 11.2. Client-to-server test matrix

| Test case | Test input | Expected result |
| --- | --- | --- |
| Valid signature | Matching secret, canonical bytes, standard Base64 32-byte tag | Server verifies successfully |
| Single bit flipped in tag | Flip one bit in raw tag and re-encode | Rejected |
| Wrong secret | Client signs with key A, server selects key B | Rejected |
| Wrong tag size | Base64 of 8-, 16-, or 31-byte tag | Rejected under 32-byte contract |
| Wrong encoding | Unpadded Base64URL instead of standard Base64 | Rejected per contract |
| Duplicate signature header | Send two `X-Signature` values | Rejected or handled per strict published rule |
| Body altered by one byte | Change JSON/UTF-8 byte after signing | Body hash/MAC fails |
| Signed method/URI/header altered | Keep old tag while altering signed field | HMAC fails |
| Query reorder/encoding | Reorder query or change `%2F` to `/` | Handled consistently per raw/canonical contract |
| Out-of-window timestamp | Valid signature of an old request | Rejected |
| Nonce replay | Re-send previously accepted request verbatim | Blocked by replay store |
| Valid retry | Fresh nonce/timestamp/signature with old idempotency key | Does not create duplicate transaction |
| Key rotation | Use active key, old key in grace period, and revoked key | Only valid keys accepted |
| Proxy rewrite | Pass through gateway changing path/headers/body | Verifier receives proper canonical target or rejects explainably |
| Signed yet unauthorized | Valid client calls merchant outside its permissions | Authorization layer denies |

Do not test only `sign` followed by `verify` using **the same implementation**: both functions might share a canonicalization bug that lets tests pass. Compare against independent vectors, test across multiple language implementations, and run end-to-end through a real gateway.

## 12. Hands-On Exercise: Designing Signature Output for a Payment API

An API receives payment creation requests from partners over HTTPS. The contract states:

- Full 32-byte HMAC-SHA-256.
- Canonical request includes version, method, public URI, `Content-Type`, client ID, key ID, Unix timestamp, nonce, and SHA-256 of the raw body.
- Signature is sent in `X-Signature` as standard Base64 with padding.
- Timestamp is valid within ±300 seconds; nonce may only be used once.
- The system supports two active keys during rotation and routes through an API gateway.

**Questions:**

1. `Mac.doFinal(...)` returns 32 bytes. How many Base64 characters must `X-Signature` have? Does it need to contain the secret?
2. If the client slices the **first 32 characters** of the HMAC hex string while the server still expects a 32-byte MAC, what happens?
3. If the signature is already generated and then the HTTP client re-serializes the JSON with different spacing, will the server accept it?
4. If an attacker changes `X-Timestamp` on an old request to a fresh time without being able to recompute HMAC, why must the signature fail?
5. A request is authenticated and then replayed verbatim within 30 seconds. Does signature output itself detect replay? What state does the server need?
6. If the gateway rewrites the path, how should the verification point or canonical information be adjusted?
7. During rotation, when `X-Key-Id` states the new key while the sender computes with the old secret, how must the server handle it?
8. When both HMAC and anti-replay pass, yet the partner lacks permission to create a payment for the specified merchant, what must the system do?

**Answer hints:** (1) 44 standard Base64 characters ending with one `=`; never transmit the secret. (2) 32 hex chars represent only 16 bytes; must reject for wrong length. (3) No, if body bytes changed. (4) Timestamp is bound into the canonical request. (5) No; requires an atomic nonce store with proper TTL. (6) Verify before rewrite or preserve public URI via a trusted mechanism. (7) Reject the mismatched signature; fix the key ID/secret pair. (8) Deny at the authorization layer.

## 13. Key Things to Remember

**Signature output is a transportable representation of the MAC tag, not a standalone security algorithm.** A proper design must clearly define:

1. **Signed data:** the bytes of the canonical request, including critical HTTP fields and timestamp/nonce.
2. **Cryptographic value:** HMAC using the exact secret/`keyId`, with algorithm and tag length fixed in the contract.
3. **Wire format:** Base64, Base64URL, or hex must be specified precisely; verify exact byte count after decoding.
4. **Verifier responsibilities:** reconstruct canonical bytes, compute HMAC, compare tags, prevent replay, and then authorize.
5. **Cross-system operation:** key rotation, gateways, and HTTP clients must not alter signed method, URI, headers, or body.

By mastering these layers, learners can explain why two signatures differ, distinguish encoding errors from HMAC/canonicalization errors, design compatible sender–server integrations, and test request signatures in environments with proxies/gateways.
