# InvalidKeyException in the JCA Mac API: Causes, Handling, and HMAC Request Verification

In the Java Cryptography Architecture (JCA), `java.security.InvalidKeyException` is a **checked** exception indicating that a cryptographic key **is unsuitable for the cryptographic operation being initialized**. When using `javax.crypto.Mac` to sign or verify HTTP requests with HMAC, this exception is specifically tied to `mac.init(key)`: the algorithm provider checks whether the supplied `Key` can be used with the selected MAC algorithm.

This lesson covers **InvalidKeyException** in the **JCA Mac API** chapter of module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. The application context is HMAC request authentication using a shared secret, canonical requests (HTTP method, URI, headers, or body per a signing contract), timestamp/nonce replay protection, key rotation, testing through proxies/gateways, and distinguishing **authentication** from **authorization**.

Critical misconception to clear up immediately: **“The client's HMAC signature does not match” does NOT mean “JCA throws InvalidKeyException.”** A signature mismatch is usually just two different MAC byte arrays. `InvalidKeyException` occurs when the system **cannot even initialize the algorithm with the given key**, typically signaling a credential, provider, or configuration issue that needs investigation.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Pinpoint `Mac.init(Key)` as the exact step that throws `InvalidKeyException`, distinguishing it from errors in `Mac.getInstance`, `SecretKeySpec`, and `Mac.doFinal`.
2. Analyze root causes involving key format, algorithm, provider, empty/corrupted keys, or key-usage policies without blaming every bad signature on `InvalidKeyException`.
3. Implement an HMAC-SHA256 helper in Java 17 with controlled key-initialization error handling and secure MAC output comparison.
4. Design error mapping so invalid requests, revoked credentials, key configuration errors, and cryptographic infrastructure failures are handled according to their true nature.
5. Write test cases for key rotation, timestamp/nonce, canonical requests, and gateways without exposing shared secrets.

## 2. Where InvalidKeyException Sits in the JCA Mac Lifecycle

Java provides the following related APIs:

| API | Role | Exceptions to Distinguish |
| --- | --- | --- |
| `Mac.getInstance("HmacSHA256")` | Finds a MAC algorithm implementation per JCA provider config. | `NoSuchAlgorithmException` if the algorithm is unavailable. |
| `new SecretKeySpec(secretBytes, "HmacSHA256")` | Creates a `SecretKey` object from raw secret bytes; does **not** yet verify provider acceptance. | `IllegalArgumentException` on invalid constructor arguments, e.g., an empty key array. |
| `mac.init(secretKey)` | Initializes `Mac` with a key; provider checks key usability. | **`InvalidKeyException`** if the key is invalid for that specific `Mac`. |
| `mac.init(secretKey, params)` | Initializes key with algorithm parameters, only when supported by algorithm/provider. | `InvalidKeyException` or `InvalidAlgorithmParameterException`. |
| `mac.update(messageBytes)` | Incrementally feeds bytes to be signed. | May throw `IllegalStateException` if uninitialized. |
| `mac.doFinal()` / `mac.doFinal(messageBytes)` | Completes HMAC and returns `byte[]` MAC output. | May throw `IllegalStateException` if uninitialized; never throws to indicate a mismatched signature. |

`InvalidKeyException` extends `java.security.GeneralSecurityException` via `KeyException`. Because it is a checked exception, Java requires callers to catch it or declare `throws`. In HMAC applications, catching it should preserve context so **operational/credential errors** are clearly separated from **invalid requests**.

### Minimal Path

```java
import java.security.InvalidKeyException;
import java.security.NoSuchAlgorithmException;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public class MacInitExample {
    public static byte[] calculate(byte[] secret, byte[] message)
            throws InvalidKeyException, NoSuchAlgorithmException {

        Mac mac = Mac.getInstance("HmacSHA256");          // May throw NoSuchAlgorithmException
        SecretKeySpec key = new SecretKeySpec(
                secret, "HmacSHA256");                     // May throw IllegalArgumentException
        mac.init(key);                                    // May throw InvalidKeyException
        return mac.doFinal(message);                      // Raw 32-byte MAC output
    }
}
```

This short snippet illustrates where errors originate, without validation for `secret`, `message`, client registration, or HTTP handling. If `secret` is an empty array, `SecretKeySpec` **may throw `IllegalArgumentException` before ever reaching `mac.init`**. Therefore, you cannot assume “every empty secret automatically produces `InvalidKeyException`.”

## 3. When Can Mac.init(Key) Throw InvalidKeyException?

`mac.init(key)` delegates to the provider implementing HMAC. The provider is entitled to reject any `Key` it does not recognize, support, or permit for the selected algorithm.

| Cause Category | Example | Proper Reasoning |
| --- | --- | --- |
| Wrong key type / algorithm mismatch | Passing a key object intended for another algorithm; passing a `Key` the provider rejects for `HmacSHA256`. | May throw `InvalidKeyException` at `init`; exact behavior depends on provider. |
| Wrong format or inaccessible key material | Passing a non-exportable HSM/keystore key to a provider that only handles raw bytes, or a key deemed malformed by the provider. | Pick the provider matching the `SecretKey` type; never call `getEncoded()` assuming all keys expose raw bytes. |
| Key rejected by provider/policy | Provider enforces specific length limits, key usage flags, or key classes. | Check provider/hardware rules, credential status, and key compatibility. |
| Missing secret in configuration data | Credential store returns `null`, secret failed to load, or Base64 decodes to an empty array. | **Validate and classify before `init`**; depending on the boundary, throw a validation exception or proactively raise `InvalidKeyException`. |
| Key revoked in business state | Registry marks the key `REVOKED` or expired. | Must be rejected **before** calling `Mac.init`; this is a policy decision, not something to leave to provider exceptions. |

Different providers and environments (standard JDK, FIPS, PKCS#11, HSM, etc.) can produce **different exception details and messages**. Never drive control flow by parsing provider error strings like `"Invalid key length"` or `"Bad key"`. Rely on exception types, credential records, and controlled operational telemetry.

### Scenarios That Are NOT InvalidKeyException

- **Client-supplied MAC output is wrong:** `expectedMac` and `suppliedMac` differ; verification returns `false`. Never re-initialize `Mac` using the “client's signature” as the key.
- **Wrong raw URI, query order, body bytes, or newline:** both sides build different canonical request bytes → different HMAC output → signature mismatch. `Mac.init` itself succeeds completely.
- **Nonexistent key ID:** the credential registry cannot find `keyId`. Reject authentication at the registry layer rather than passing an empty array into `SecretKeySpec`.
- **Malformed Base64 signature header:** Base64 decoding throws `IllegalArgumentException`, not `InvalidKeyException`.
- **Missing JCA algorithm:** `Mac.getInstance` throws `NoSuchAlgorithmException`.
- **Missing nonce, expired timestamp, or reused nonce:** the request fails freshness/replay policy even when both the key and MAC are valid.
- **Authenticated but lacking permission:** an authorization decision, normally distinct from authentication failures.

A common mistake is catching `GeneralSecurityException` and returning HTTP 401 for **every** cause. That turns a server cryptographic configuration failure into an apparent client signing error, complicating monitoring and incident response.

## 4. Data Structures and HTTP Flow for HMAC Verification

Suppose an orders API provisions client application A:

| Field | Example | Meaning |
| --- | --- | --- |
| `clientId` | `partner-a-orders` | Logical identity, trusted only after verification. |
| `keyId` | `partner-a-hmac-202611` | Public identifier pointing to a single key version. |
| `secretRef` | `secret-manager://prod/hmac/partner-a/202611` | Reference to the shared secret, never sent over HTTP. |
| `algorithm` | `HmacSHA256` | Server-configured algorithm; clients cannot choose arbitrarily. |
| `audience` | `orders-api-prod` | Service/environment scope of the credential. |
| `status` | `ACTIVE` | Status determining whether the key can be used for verification. |

```mermaid
sequenceDiagram
    participant C as Client
    participant G as HMAC Gateway
    participant R as Credential Registry
    participant N as Nonce Store
    participant B as Business API
    C->>C: Build canonical request, HMAC(secret)
    C->>G: HTTPS + keyId + timestamp + nonce + signature
    G->>R: Lookup exact keyId + audience + status
    R-->>G: SecretKey or secret bytes + clientId
    G->>G: Mac.getInstance then Mac.init(key)
    alt Valid key/provider
        G->>G: Compute expected MAC, compare safely
        G->>N: Atomically claim (keyId, nonce) after verification
        N-->>G: Fresh or already exists
        G->>B: Principal clientId if all checks pass
        B->>B: Authorization and business rules
    else InvalidKeyException
        G->>G: Fail closed, record security config event
        G-->>C: Generic service error, leak no secret/provider info
    end
```

**Order of decisions:** Read untrusted `X-Key-Id` → locate credential record → enforce key/audience policy → construct canonical bytes from actual request → call `Mac.init(key)` and `doFinal` → compare tag → check freshness and claim nonce → bind `clientId` → evaluate authorization.

If a credential record does not exist or is revoked, the server rejects **before** computing HMAC. If the record is marked `ACTIVE` yet the secret in the vault is corrupted, `InvalidKeyException` at `init` is a real possibility and must be treated as a credential/infrastructure incident rather than defaulting to “client sent a bad MAC.”

## 5. Java 17: Computing HMAC-SHA256 with Explicit InvalidKeyException Handling

The Java code below implements a **core** class for computing and verifying MAC outputs. It has no HTTP framework dependencies and uses the **RFC 4231 test vector** for self-verification. In production, the caller must retrieve the secret from a registry after verifying `keyId` and construct canonical bytes from the actual request.

```java
import java.nio.charset.StandardCharsets;
import java.security.InvalidKeyException;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacInvalidKeyExample {
    private static final String ALGORITHM = "HmacSHA256";
    private static final String SIGNATURE_PREFIX = "v1=";
    private static final int FULL_MAC_BYTES = 32;

    private HmacInvalidKeyExample() {}

    /**
     * Computes raw MAC bytes for a canonicalized message.
     * Caller must validate keyId, status, and audience beforehand.
     */
    public static byte[] calculate(byte[] secretBytes, byte[] canonicalBytes)
            throws InvalidKeyException {
        if (secretBytes == null || secretBytes.length == 0) {
            // Boundary validation raised explicitly as checked exception.
            throw new InvalidKeyException("HMAC key material is missing");
        }
        if (canonicalBytes == null) {
            throw new IllegalArgumentException("Canonical message is missing");
        }

        final Mac mac;
        try {
            mac = Mac.getInstance(ALGORITHM);
        } catch (NoSuchAlgorithmException ex) {
            // Unavailable HmacSHA256 is a JVM/provider configuration error.
            throw new IllegalStateException(
                    "Configured HMAC algorithm is unavailable", ex);
        }

        SecretKeySpec key = new SecretKeySpec(secretBytes, ALGORITHM);
        mac.init(key); // Point where the provider can throw InvalidKeyException.
        return mac.doFinal(canonicalBytes); // 32 bytes for HmacSHA256.
    }

    /** V1 contract header format: standard padded Base64. */
    public static String toSignatureHeader(byte[] rawMac) {
        if (rawMac == null || rawMac.length != FULL_MAC_BYTES) {
            throw new IllegalArgumentException("Invalid MAC output length");
        }
        return SIGNATURE_PREFIX
                + Base64.getEncoder().encodeToString(rawMac);
    }

    /**
     * Mismatch / malformed header returns false.
     * Key/provider errors propagate InvalidKeyException to the service layer.
     */
    public static boolean verify(
            byte[] activeSecret,
            byte[] serverCanonicalBytes,
            String signatureHeader) throws InvalidKeyException {

        if (serverCanonicalBytes == null
                || signatureHeader == null
                || !signatureHeader.startsWith(SIGNATURE_PREFIX)) {
            return false;
        }

        String encoded = signatureHeader.substring(
                SIGNATURE_PREFIX.length());
        final byte[] supplied;
        try {
            supplied = Base64.getDecoder().decode(encoded);
        } catch (IllegalArgumentException ex) {
            return false;
        }

        // V1 contract requires full 32-byte tag and canonical Base64.
        if (supplied.length != FULL_MAC_BYTES
                || !Base64.getEncoder().encodeToString(supplied)
                         .equals(encoded)) {
            return false;
        }

        byte[] expected = calculate(activeSecret, serverCanonicalBytes);
        return MessageDigest.isEqual(expected, supplied);
    }

    /** Contains no real credentials; uses RFC 4231 test case 1. */
    public static void main(String[] args) throws Exception {
        byte[] testKey = new byte[20];
        Arrays.fill(testKey, (byte) 0x0b);
        byte[] testMessage = "Hi There"
                .getBytes(StandardCharsets.US_ASCII);

        String expectedHex =
                "b0344c61d8db38535ca8afceaf0bf12b"
              + "881dc200c9833da726e9376c2e32cff7";
        byte[] output = calculate(testKey, testMessage);
        if (!expectedHex.equals(HexFormat.of().formatHex(output))) {
            throw new AssertionError("RFC 4231 test vector mismatch");
        }

        String header = toSignatureHeader(output);
        if (!verify(testKey, testMessage, header)) {
            throw new AssertionError("Valid HMAC was rejected");
        }
        byte[] changedMessage = "Hi there"
                .getBytes(StandardCharsets.US_ASCII);
        if (verify(testKey, changedMessage, header)) {
            throw new AssertionError("Modified message was accepted");
        }

        // Test proactive validation. Do not rely on provider message text.
        try {
            calculate(new byte[0], testMessage);
            throw new AssertionError("Empty key was accepted");
        } catch (InvalidKeyException expected) {
            // In HTTP flow: report credential/configuration error safely.
        }
        System.out.println("RFC 4231 and invalid-key checks passed.");
    }
}
```

**Clarifying exception boundaries in the example:** the `secretBytes.length == 0` branch proactively throws `InvalidKeyException` due to **application validation rules**, whereas `mac.init(key)` may throw it **from the provider**. These are two distinct sources despite sharing the same exception type. If input validation were omitted and an empty array were passed to `SecretKeySpec`, it would typically throw `IllegalArgumentException` at the constructor instead.

The RFC 4231 test vector intentionally uses a 20-byte `0x0b` key. That key is public test data and must never be used to sign production requests. Production systems should provision a separate secret per client/environment from a cryptographic randomness source, such as **32 random bytes**; practical minimum lengths can be enforced by policy prior to `Mac` initialization. Do not assume every HMAC key shorter than 32 bytes is automatically rejected by JCA: provider acceptance criteria and application security policy are two separate things.

### Why Does the Example Not Catch InvalidKeyException and Return false?

`verify` returns `false` when **the signature mismatches or the signature header violates protocol formatting**. If the provider fails to initialize with the server-selected key, the failure must **surface** so the service layer records a system or credential error. Catching and returning `false` destroys observability:

```java
// Avoid: all internal key errors get disguised as "client signed badly".
try {
    return HmacInvalidKeyExample.verify(secret, canonical, signature);
} catch (InvalidKeyException ex) {
    return false;
}
```

In production, the HTTP layer can apply a policy returning an appropriate generic error without leaking details to the client, while still **separating internal error codes**, emitting alerts, and ensuring no request proceeds when the HMAC has not been verified.

## 6. Reading Keys Properly: Raw Bytes, Base64, and HSMs

A shared secret in JCA is a byte sequence. The value is often delivered to systems as a Base64 string or a reference inside a secret manager. Never confuse the **string representation** with the **original cryptographic bytes**.

### When the Secret Is Stored as Base64

Suppose provisioning generates a 32-byte random secret and renders it as Base64 for the client application. When loading it back:

```java
import java.util.Base64;
import javax.crypto.spec.SecretKeySpec;

// encodedSecret comes from a trusted secret manager, never a client header.
byte[] keyBytes = Base64.getDecoder().decode(encodedSecret);
if (keyBytes.length != 32) {
    throw new IllegalStateException("Credential does not satisfy key policy");
}
SecretKeySpec key = new SecretKeySpec(keyBytes, "HmacSHA256");
```

Never use `encodedSecret.getBytes(UTF_8)` as the key if the credential is defined as **Base64 of the raw secret**. Both produce two different byte arrays and thus two different HMAC outputs; sometimes both are accepted by `Mac.init`, so the bug surfaces as a **signature mismatch** rather than `InvalidKeyException`.

When validating data loaded from a secret manager:

- Verify that the `keyId` record belongs to the right client, audience, and environment; is `ACTIVE`; and is neither expired nor revoked.
- Decode using the **exact published provisioning format** (standard Base64, Base64URL, or raw bytes) without guessing via trial-and-error.
- Ensure the secret is non-empty and satisfies entropy/length policy; standardize secret-loading errors at the configuration layer before JCA.
- Use a secret manager/KMS with access controls; keep credentials out of source code, Git, URLs, error reports, traces, and logs.
- Never substitute a dummy secret to keep processing when key data is missing or broken; when the key store is unavailable, **fail closed**.

### HSM / Non-Extractable Keys

Some environments store keys inside a hardware security module or keystore and return a `SecretKey` whose `getEncoded() == null` because key material cannot be exported. **This does not automatically mean the key is invalid.** The proper usage may be selecting a provider that recognizes and operates directly on that key object; another provider may throw `InvalidKeyException`.

Never force `getEncoded()` into bytes or copy secrets out of an HSM as a “quick fix.” Identify the provider used for `Mac`, the key classes it supports, key permissions, status, and any FIPS/PKCS#11 rules. With `Mac.getInstance(algorithm)`, provider selection can depend on the key at `init` time; configurations pinning a specific provider/hardware must be tested accordingly.

## 7. Exception Handling at the HTTP Layer: Do Not Conflate 401 and System Errors

The request authentication layer must distinguish **root causes** while keeping client-visible behavior safe:

| Scenario | Which Layer? | Appropriate Response |
| --- | --- | --- |
| Missing `X-Key-Id`, malformed signature format, MAC mismatch | Request/client protocol | Reject authentication, usually HTTP `401`; generic response exposing no key info. |
| Nonexistent `keyId`, revoked/expired credential, wrong audience | Registry/authentication policy | Reject authentication, usually `401`; do not try other keys. |
| Timestamp outside window or nonce already used | Freshness/replay policy | Reject request; use appropriate auth error code and protect monitoring details. |
| `Mac.getInstance` does not support configured algorithm | App/provider configuration | System error; fail closed, alert ops, typically generic `5xx`. |
| `Mac.init` throws `InvalidKeyException` for an `ACTIVE` credential | Server credential/secret/provider | Fail closed; log secure internal event and treat as server/credential error, not automatically client fault. |
| `SecretKeySpec` throws `IllegalArgumentException` due to empty secret | Secret validation/configuration | Fix provisioning/key loading; never synthesize an empty fallback key. |
| Shared nonce store down | Anti-replay infrastructure | Fail closed on endpoints requiring replay protection; avoid partial auth. |
| Valid HMAC but client lacks permission to modify order | Authorization | Usually HTTP `403`, not `InvalidKeyException`. |

For instance, middleware might translate internal failures into distinct service-layer exceptions:

```java
try {
    boolean valid = HmacInvalidKeyExample.verify(
            credential.secretBytes(), canonicalBytes, signatureHeader);
    if (!valid) {
        throw new AuthenticationRejectedException("Invalid request signature");
    }
} catch (InvalidKeyException ex) {
    // Key/provider failure for an ACTIVE credential.
    // Record metric + sanitized keyId/requestId; never log the secret.
    throw new HmacInfrastructureException(
            "Unable to initialize HMAC verification", ex);
}
```

`AuthenticationRejectedException` and `HmacInfrastructureException` here are **illustrative application type names**, not built-in JDK classes. The HTTP controller/filter handles the two groups differently: invalid requests may receive `401`; a verifier unable to initialize due to configuration or key-store issues is an infrastructure failure requiring an appropriate `5xx` with monitoring and zero sensitive detail leakage.

**Note:** Never return `InvalidKeyException.getMessage()` or provider/secret strings externally. Some messages can disclose key metadata, configuration, or infrastructure details; store only redacted, access-controlled logs.

## 8. Key Rotation: Why Does Changing keyId Enable Accurate Diagnostics?

A credential pair consists of `keyId` (public identifier) and a shared secret (confidential material). During key rotation, provision a **new `keyId` paired with a new secret**, while `clientId` may remain unchanged:

| keyId | clientId | Status | Verification Outcome |
| --- | --- | --- | --- |
| `partner-a-hmac-202611` | `partner-a-orders` | ACTIVE during overlap | Uses **old secret** to compute MAC; does not try new secret. |
| `partner-a-hmac-202702` | `partner-a-orders` | New ACTIVE | Uses **new secret** for all requests declaring this key ID. |
| `partner-a-hmac-202608` | `partner-a-orders` | REVOKED | Rejected before `Mac.init`. |

When a client switches to the new key ID yet accidentally still signs with the old secret, **`Mac.init` can still succeed** with the new secret fetched by the server; the actual failure is a **MAC mismatch**, not necessarily `InvalidKeyException`. Conversely, if the registry returns an `ACTIVE` key whose newly loaded secret is malformed, `Mac.init` may reject it and raise `InvalidKeyException`.

If issues arise during overlap, check individually:

1. Actual received `keyId` header; `keyId → secret → clientId` mapping and validity window.
2. Whether the client's secret matches the `keyId` version, was decoded per the right format, and has no stray whitespace.
3. Whether gateway and node registries/caches have picked up activation/retirement/revocation state.
4. Whether the provider supports the new key/version; if `InvalidKeyException` occurs, check secret policy and permissions.
5. Whether canonical bytes, signature version, and timestamp/nonce align.

Never “fix” mismatches by trying all of a client's secrets until one matches. That breaks version boundaries, complicates revocation, and increases the risk of accepting non-compliant credentials. If a secret is compromised, **revoke it**, issue a new secret, and audit related requests; changing `keyId` alone while keeping the old secret solves nothing.

## 9. InvalidKeyException in Canonical Requests and Proxy/Gateway Scenarios

In HTTP, HMAC typically signs a canonical request containing method, raw URI/query, selected headers, timestamp, nonce, and SHA-256 of the raw body bytes. An illustrative `HMAC-SHA256-V1` contract using UTF-8, LF delimiters, and no trailing LF:

```text
HMAC-SHA256-V1
orders-api-prod
POST
/v1/orders?currency=VND
content-type:application/json
x-key-id:partner-a-hmac-202611
x-timestamp:2026-11-28T02:00:00Z
x-nonce:KA4W2z1f1AW4YEbYHzpL7w
sha256:<LOWERCASE_HEX_SHA256_OF_RAW_BODY>
```

This is an **illustrative contract**, not a universal API standard. `<...>` values must be replaced with the actual digest of the raw body. The server builds canonical bytes itself from the received HTTP request; never trust a pre-built canonical string sent by the client.

If a reverse proxy rewrites `/public/v1/orders` to `/v1/orders`, decodes `%2F`, reorders query parameters, normalizes headers, or parses/re-serializes a JSON body, client and verifier may observe **different bytes**. In that case:

- `Mac.getInstance("HmacSHA256")` still finds the algorithm;
- `Mac.init(validKey)` still succeeds;
- `mac.doFinal(serverCanonicalBytes)` still computes a tag normally;
- yet the tag differs from the client's tag → **signature mismatch**, not `InvalidKeyException`.

Debugging must therefore begin by **pinpointing where the failure occurs**, rather than just reading “HMAC validation failed.” Verifying at the gateway before rewrites is often simpler; if the backend verifies post-rewrite, use a trusted mechanism to preserve the original raw fields, never trusting unverified `X-Original-URI` or `X-Forwarded-*` headers from external clients. The gateway must strip client-supplied principal headers before forwarding verified identity to the backend over a protected internal channel.

## 10. Timestamp, Nonce, and Business Permissions Are Not Decided by JCA Mac

`Mac.init` only checks key usability for the MAC algorithm. It does **not** check timestamps, nonces, registry key expiration, client principal, HTTP method, audience, or order permissions.

A complete authentication flow should:

1. Validate request structure, body/header sizes, method, and signing version.
2. Look up `keyId` and credential policy, rejecting inactive keys or wrong audiences.
3. Build the canonical request from **actual received method, URI, headers, and body** per a fixed contract, including signed timestamp and nonce.
4. Initialize HMAC with a valid secret, and compare tag bytes with `MessageDigest.isEqual` after size/format validation.
5. Accept only timestamps within the configured window and **atomically claim the nonce** in a shared store before business processing.
6. Attach the `clientId` principal and enforce authorization by scope, tenant, and resource; only then execute business logic.

For example, with a ±5-minute time window: a timestamp 5 minutes in the future can be accepted early and remain valid for roughly 10 minutes total. Hence, the nonce must persist until `timestamp + window` expires plus a safety margin; a nonce TTL of just 5 minutes from first receipt may be insufficient. If the nonce store fails, endpoints requiring replay protection should **fail closed**.

Valid request retries need a fresh timestamp and nonce, while business-level **idempotency** is still required to avoid creating duplicate orders. Finally, **authentication** only proves the request was signed with the client's secret; **authorization** determines whether the client has permission to cancel/modify/create an order. `InvalidKeyException` expresses no authorization decision whatsoever.

## 11. Diagnostic Table and Test Matrix

| Test Scenario | Expected at JCA Mac | Expected at Application |
| --- | --- | --- |
| RFC 4231 test key, message `Hi There`, HmacSHA256 | `init` succeeds; hex MAC matches vector. | Verified via Java 17 example. |
| Empty byte array secret | `SecretKeySpec` may throw `IllegalArgumentException` if unchecked; example code proactively throws `InvalidKeyException`. | Log provisioning/key-load error; reject request. |
| Incompatible key object/provider | `mac.init` may throw `InvalidKeyException`. | Config/infrastructure error; fail closed and alert. |
| Nonexistent `keyId` | Never reaches `Mac.init`. | Reject authentication with generic response. |
| `REVOKED` or expired credential | Should not reach `Mac.init`. | Reject per registry policy. |
| Client signs with secret A while declaring key ID for secret B | `Mac.init(secret B)` can still succeed. | MAC mismatch; reject signature. |
| Malformed Base64 signature header | `Mac.init` uninvolved in header decoding. | Reject bad header; do not raise `InvalidKeyException` as a key error. |
| Flip one byte in signed body/raw URI/header | `Mac.init` succeeds if key is valid. | MAC mismatch; check canonicalization. |
| Proxy rewrites URI before backend verifies | `Mac.init` behaves normally. | End-to-end test catches differing canonical bytes. |
| Two requests with same `keyId + nonce` hit two gateways | `Mac.init` succeeds on both if key is good. | Atomic nonce store lets only one request proceed. |
| Timestamp too old or too far in future | JCA does not check time. | Reject per freshness policy. |
| New key not yet propagated to some nodes | Nodes missing key from registry stop before `Mac.init`; nodes with corrupt secret may fail. | Distinguish registry/cache lag from provider/key error. |
| Valid signature but client lacks `orders:cancel` permission | MAC succeeds; unrelated to `InvalidKeyException`. | Authorization rejects, typically `403`. |

### Incident Investigation Checklist

- Which step failed: key lookup, secret decoding, `SecretKeySpec` creation, `Mac.getInstance`, `Mac.init`, MAC calculation/comparison, or nonce/authorization?
- If `InvalidKeyException` occurred, identify `Key` type, algorithm, provider, credential status, and key policy; avoid branching on provider error string text.
- If only MAC mismatch occurred, compare **non-sensitive test vectors** covering raw method/URI/query, selected headers, body digest, canonical UTF-8 bytes, algorithm version, and Base64 signature.
- Check whether any proxy/gateway rewrote paths, modified headers, or decoded queries/bodies; test end-to-end across infrastructure rather than only unit-testing one layer.
- Inspect rotation state, key caches, audience, clock skew, nonce store, and how the authenticated principal propagates to the backend.
- Log `requestId`, internal error code, appropriate `keyId`, post-auth client ID, and non-sensitive provider/algorithm metadata; **never** log raw secrets, canonical requests containing sensitive data, or full production MACs.

## 12. Self-Check Questions

### Question 1. Signature Failure with a Valid Key

Client and server hold the same key, yet the server computes HMAC on a URI rewritten by a gateway. Should you catch `InvalidKeyException` and return “invalid key”?

**Answer:** No. `Mac.init` will succeed with the valid key; differing canonical bytes make the MAC output differ, so verification returns `false`. Audit the canonical URI contract and verification placement relative to the rewrite point.

### Question 2. Misinterpreted Base64 Secret

The real secret is 32 bytes encoded in Base64. A client uses `base64String.getBytes(UTF_8)` as its key, while the server properly Base64-decodes it. Can both initialize `Mac` successfully?

**Answer:** Yes. Both byte arrays may be accepted by the provider, yet they are **different bytes**, so their MAC outputs differ. This is a credential-parsing bug and does not necessarily trigger `InvalidKeyException`.

### Question 3. Non-Exportable HSM Key

`secretKey.getEncoded()` returns `null`. Can you conclude the key is broken and replace it with an empty byte array?

**Answer:** No. For non-extractable keys, `getEncoded() == null` is often intentional. Use a provider that supports the HSM key object. Never substitute an empty key or a dummy secret to bypass errors.

### Question 4. Corrupted Secret from Registry

The server finds an `ACTIVE` `keyId`, yet `Mac.init` throws `InvalidKeyException`. Should you always return `401 Invalid signature`?

**Answer:** Do not blame the client by default. This can indicate a server-side credential-loading, provider, or configuration error. The server must fail closed, raise alerts, and return an appropriate generic infrastructure error without exposing secrets or internal details to the caller.

### Question 5. Valid HMAC with Insufficient Permissions

`Mac.init` succeeds, tags match, the nonce is fresh, yet the client lacks permission to cancel orders. Should the request be executed?

**Answer:** No. A valid MAC only authenticates the request to a credential; authorization is a separate step and should reject, e.g., with `403`.

## 13. Key Takeaways

**`InvalidKeyException` in the JCA Mac API signals that a key cannot be used for a specific MAC initialization step, specifically `Mac.init(Key)`.** By contrast, a **signature mismatch** is the result of comparing two different MAC outputs after the algorithm initialized successfully. The two cases must be classified, observed, and handled differently.

To authenticate HTTP requests securely with HMAC: validate credentials before `Mac.init`; use shared secrets in exact raw byte form with the right provider; build a consistent canonical request from actual received data; compare MAC bytes safely; prevent replay via timestamp/nonce; manage versioned key rotation; test across proxies/gateways; and enforce authorization **after** successful authentication. Never mask system errors as “bad signature,” and never let key errors bypass HMAC verification.
