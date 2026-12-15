# Request Signatures in HMAC Request Authentication

In **HMAC request authentication**, client and server share a secret key (*shared secret*). The client generates a signature from specified HTTP request components; the server independently recomputes the signature and compares them. This approach is commonly used when a backend service calls a partner API, for authenticated webhooks, or in internal systems needing proof that the sender holds the provisioned key.

This lesson belongs to the **HMAC Request Auth Overview** chapter, focusing on three questions: **what to sign, how to generate the signature, and how the server verifies it**. For a signature to be genuinely meaningful, both sides must also agree on how the request is represented (*canonical request*), handle timestamps/nonces for *anti-replay*, manage keys during rotation, and define proxy/gateway boundaries. A valid signature authenticates the request under the provisioned key; **resource access permissions must still be checked separately**.

## 1. What Is a Request Signature?

HMAC (*Hash-based Message Authentication Code*) combines a cryptographic hash function with a secret key. With HMAC-SHA256:

```text
signature = HMAC-SHA256(secret, UTF8(canonicalRequest))
```

- `secret` is a secret byte sequence provisioned specifically to the client, never sent in the request.
- `canonicalRequest` is a **deterministic and unambiguous** text representation of the request parts to protect.
- The signature is typically Base64URL-encoded (without padding) or hex-encoded for transport in an HTTP header. Encoding is only a transport format, not a security encryption step.

For example, if the signature covers method, path, query string, and body hash, changing `POST` to `GET`, altering the JSON amount, or modifying a query parameter all alter the HMAC input. When the server uses the right key and canonicalization rules, the signature no longer matches.

HMAC provides **integrity** for signed fields and **proof that the sender knows the shared key**. It does not encrypt the body on its own, does not prove uniquely which individual sent the request (since both sides know the key), and does not prevent replay on its own. Hence HTTPS, timestamps/nonces, and authorization checks remain necessary.

## 2. Designing a Consistent Signing Contract

No single universal canonical request standard applies to all HMAC APIs. Each system must publish a **versioned signing contract**, specifying the algorithm, field order, extraction rules for each field, character encoding, signature format, and verification rules. The example below is an illustrative contract concrete enough for client/server implementation; when integrating a real API, strictly follow that API's contract.

### 2.1. Signed Headers and Data

| Component | Example | Role in the illustrative contract |
| --- | --- | --- |
| HTTP method | `POST` | ASCII uppercase, signed to prevent method substitution. |
| Raw request-target | `/v1/payments?dryRun=false&tag=a&tag=b` | Path and query in **exact order and percent-encoding** agreed by both sides; excludes scheme, host, and fragment. |
| `Content-Type` | `application/json` | Signed after trimming spaces/tabs on both ends; empty string if header is absent. |
| `X-Content-SHA256` | Base64URL of body SHA-256 | Hash of actual body bytes, including an empty body. |
| `X-Client-Id` | `partner-01` | Client identifier to look up key/policy metadata. |
| `X-Key-Id` | `key-2026-11` | Key version identifier, supporting key rotation. |
| `X-Timestamp` | `1795800000` | Unix epoch in **seconds**, in UTC; prevents stale or premature requests. |
| `X-Nonce` | Random Base64URL string | Single-use value preventing request replay within the time window. |
| `X-Signature` | Base64URL of HMAC-SHA256 | Signature for server verification; this value itself is **not** placed in the canonical request. |

Under this contract, `X-Content-SHA256`, `X-Client-Id`, `X-Key-Id`, `X-Timestamp`, and `X-Nonce` are all inside the signed input, so an attacker cannot alter them while keeping a valid signature. `Content-Type` is also signed to prevent interpreting the body under a different format. Headers outside the list, such as `User-Agent`, are not HMAC-protected; never rely on them as evidence of identity or access rights.

### 2.2. Canonical Request Format Version `v1`

Join **exactly 10 lines** in the following order, separated by `\n` (LF, a single `0A` byte in UTF-8), **with no trailing LF**:

```text
HMAC-SHA256
v1
<UPPERCASE_METHOD>
<RAW_PATH_AND_QUERY>
<CONTENT_TYPE_TRIMMED>
<BASE64URL_SHA256_OF_BODY>
<CLIENT_ID>
<KEY_ID>
<TIMESTAMP_SECONDS>
<NONCE>
```

Accompanying conventions:

1. Body bytes are the payload signed/verified by the application **after stripping HTTP transfer framing**, but **before any content transformation** (such as JSON parse-and-reserialize, gzip decompression, or encoding conversion). In this example, accept only absent or `identity` `Content-Encoding` so both sides see identical bytes easily.
2. Raw request-target starts with `/`, preserving `%2F` vs. `/`, `%20` vs. `+`, parameter order, and duplicate query parameter names. Do not auto-sort, decode/re-encode, or strip trailing `/`.
3. `Content-Type` trims only ASCII spaces and tabs at **both ends**; everything else, including `charset` parameters, remains intact. Headers of the same name must not appear multiple times if they could be interpreted differently.
4. `X-Content-SHA256` uses SHA-256 of **all body bytes**, encoded as RFC 4648 Base64URL without trailing `=`. A GET body with no content is an empty byte sequence, not the literal string `null`.
5. Reject literal CR or LF inside canonical field values; enforce syntax and length limits on client ID, key ID, timestamp, nonce, and target at the HTTP ingestion layer. If signing other headers is permitted, explicitly define value joining and duplicate handling.

**Note on Host:** This example omits `Host` from the canonical request. Consequently, keys must be bound to the proper API/audience on the server. When the same key can be used across multiple hostnames or services, extend the contract version to sign a stable `audience` or normalized public host. Never rely on an internal Host mutated by a proxy.

## 3. From HTTP Request to Signature

Suppose the client intends to send:

```http
POST /v1/payments?dryRun=false&tag=a&tag=b HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-01
X-Key-Id: key-2026-11
X-Timestamp: 1795800000
X-Nonce: 3J90J8f6dhg2X1N-EQGxJw
X-Content-SHA256: <base64url-sha256-of-body>
X-Signature: <base64url-hmac-sha256>

{"amount":120000,"currency":"VND"}
```

The values inside `<...>` are placeholders to be computed programmatically from real bytes; they are **not** valid signatures to send literally. Client workflow:

1. Create the UTF-8 byte body **once**; do not re-serialize JSON a second time after signing.
2. Compute `bodyHash = Base64URL_noPadding(SHA256(bodyBytes))` and populate `X-Content-SHA256`.
3. Generate the current timestamp and a sufficiently random nonce (at least 128 bits); attach provisioned client ID and key ID.
4. Construct the canonical request using method, raw target, Content-Type, body hash, and identity/time fields in the **exact** order from section 2.2.
5. Compute `HMAC-SHA256(secret, UTF8(canonicalRequest))`, Base64URL-encode without padding, and place it in `X-Signature`.
6. Transmit the **exact signed body bytes and raw target** over HTTPS; prevent the HTTP client, middleware, or gateway from altering signed fields without redesigning the contract.

The corresponding canonical string looks like:

```text
HMAC-SHA256
v1
POST
/v1/payments?dryRun=false&tag=a&tag=b
application/json
<base64url-sha256-of-body>
partner-01
key-2026-11
1795800000
3J90J8f6dhg2X1N-EQGxJw
```

For an empty body, SHA-256 in unpadded Base64URL is `47DEQpj8HBSa-_TImW-5JCeuQeRkm5NMpJWZG3hSuFU`. This constant can be used to test bodyless GET handling. JSON bodies with identical key–value semantics yet different key order, whitespace, or number formatting **still yield different hashes**, because HMAC protects raw bytes rather than an abstract JSON object.

## 4. Implementing Signature Generation and Verification in Java

The example below uses standard Java (JDK 17+) without framework or SDK dependencies. `RequestData` holds **original body bytes** and raw target captured at the exact request ingestion boundary. The HTTP integration layer is responsible for reading headers, validating syntax, enforcing size limits, and retrieving the matching shared secret before calling these methods.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Base64;
import java.util.Locale;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacRequestSigner {
    private static final Base64.Encoder B64 =
            Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder B64_DECODER = Base64.getUrlDecoder();

    private HmacRequestSigner() {}

    public record RequestData(
            String method,
            String rawTarget,
            String contentType,
            byte[] body,
            String clientId,
            String keyId,
            String timestamp,
            String nonce) {}

    public record SignedHeaders(String contentSha256, String signature) {}

    public static SignedHeaders sign(RequestData r, byte[] secret) {
        String bodyHash = encode(sha256(r.body()));
        String canonical = canonicalRequest(r, bodyHash);
        String signature = encode(hmacSha256(secret, canonical));
        return new SignedHeaders(bodyHash, signature);
    }

    public static boolean verifySignature(
            RequestData r,
            String receivedBodyHash,
            String receivedSignature,
            byte[] secret) {
        if (receivedBodyHash == null || receivedSignature == null) {
            return false;
        }
        try {
            // Match transmitted body hash against actually received body bytes.
            // Comparing canonical encoded strings also rejects padding and other variants.
            String actualBodyHash = encode(sha256(r.body()));
            if (!actualBodyHash.equals(receivedBodyHash)) {
                return false;
            }

            String canonical = canonicalRequest(r, receivedBodyHash);
            byte[] expected = hmacSha256(secret, canonical);
            byte[] actual = B64_DECODER.decode(receivedSignature);
            // Do not compare MACs with String.equals or Arrays.equals.
            return MessageDigest.isEqual(expected, actual);
        } catch (IllegalArgumentException ex) {
            return false; // Malformed canonical fields or signature.
        }
    }

    private static String canonicalRequest(RequestData r, String bodyHash) {
        if (r.method() == null || !r.method().matches("[A-Z]+")) {
            throw new IllegalArgumentException("Invalid HTTP method");
        }
        if (r.rawTarget() == null || !r.rawTarget().startsWith("/")) {
            throw new IllegalArgumentException("Invalid raw request-target");
        }
        String ct = r.contentType() == null ? "" : trimOws(r.contentType());
        String[] fields = {
                "HMAC-SHA256", "v1", r.method(), r.rawTarget(), ct,
                bodyHash, r.clientId(), r.keyId(), r.timestamp(), r.nonce()
        };
        for (String field : fields) {
            if (field == null || field.indexOf('\r') >= 0 || field.indexOf('\n') >= 0) {
                throw new IllegalArgumentException("Invalid canonical field");
            }
        }
        return String.join("\n", fields); // No trailing newline.
    }

    private static String trimOws(String s) {
        int begin = 0, end = s.length();
        while (begin < end && (s.charAt(begin) == ' ' || s.charAt(begin) == '\t')) {
            begin++;
        }
        while (end > begin && (s.charAt(end - 1) == ' ' || s.charAt(end - 1) == '\t')) {
            end--;
        }
        return s.substring(begin, end);
    }

    private static byte[] sha256(byte[] input) {
        try {
            return MessageDigest.getInstance("SHA-256").digest(input);
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(ex);
        }
    }

    private static byte[] hmacSha256(byte[] secret, String canonical) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret, "HmacSHA256"));
            return mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8));
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException(ex);
        }
    }

    private static String encode(byte[] bytes) {
        return B64.encodeToString(bytes);
    }
}
```

Example client preparing signing inputs:

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Base64;

// secret is key bytes securely loaded from configuration/secret manager.
byte[] body = "{\"amount\":120000,\"currency\":\"VND\"}"
        .getBytes(StandardCharsets.UTF_8);
byte[] randomBytes = new byte[16]; // 128-bit nonce
new SecureRandom().nextBytes(randomBytes);
String nonce = Base64.getUrlEncoder().withoutPadding()
        .encodeToString(randomBytes);

HmacRequestSigner.RequestData data = new HmacRequestSigner.RequestData(
        "POST", "/v1/payments?dryRun=false&tag=a&tag=b",
        "application/json", body, "partner-01", "key-2026-11",
        Long.toString(Instant.now().getEpochSecond()), nonce);

HmacRequestSigner.SignedHeaders signed =
        HmacRequestSigner.sign(data, secret);
// Send signed.contentSha256() in X-Content-SHA256;
// send signed.signature() in X-Signature, along with metadata in data.
// The HTTP client must send the exact signed body and rawTarget.
```

`MessageDigest.isEqual` compares **MAC bytes** in a way that resists timing leaks from character-by-character comparisons. Signature inputs should be length-bounded and syntax-checked prior to decoding; for example, an unpadded Base64URL-encoded HMAC-SHA256 is **43 characters** long. In production applications, validate `method`, path/query, headers, nonce, and body size before constructing `RequestData`; the snippet only illustrates signing and MAC verification.

## 5. In What Order Should the Server Verify a Request?

For an incoming request, the server should have a clear pipeline:

1. **Ingestion and bounds:** require HTTPS, bound body/header bytes, reject duplicate headers or ambiguous syntax, and determine the trusted raw target at the verification point. Never use a JSON-parsed body to compute the hash.
2. **Read identity and time:** validate client ID/key ID, valid Unix seconds syntax on timestamp, valid nonce syntax and sufficient length; reject timestamps outside the threshold, e.g., skewed more than **300 seconds** from the server clock. Use NTP-synchronized clocks; never treat a client-declared timestamp as trusted before verifying the signature.
3. **Locate valid key:** look up by `(clientId, keyId, environment)` and bind the key to API/audience, active status, and algorithm. Never accept an arbitrary sender-created key ID; never let the client request a weak algorithm or `none`.
4. **Verify body and MAC:** compute SHA-256 on actually received body bytes, match `X-Content-SHA256`, construct the canonical request, and compute HMAC; compare signatures byte-wise. Invalid signature → reject without recording the nonce.
5. **Atomic anti-replay:** after a valid MAC, record `(clientId, keyId, nonce)` in a store supporting **atomic put-if-absent**; accept only when the write succeeds for the first time. Nodes must share the nonce store/domain. If the store is unavailable, reject per fail-safe policy instead of silently skipping the check.
6. **Authorization:** map the authenticated client to scopes/permissions and check the actual action/resource/tenant. If lacking permissions, return `403 Forbidden` even when the signature is valid.

Pseudocode for the final steps:

```text
if timestamp outside [now - 300s, now + 300s]: reject 401
secret = keyStore.findActiveSecret(clientId, keyId, audience)
if secret missing: reject 401
if !verifySignature(request, bodyHashHeader, signatureHeader, secret): reject 401
if !nonceStore.setIfAbsent(clientId, keyId, nonce, ttl = 600s): reject 401
if !permissions.allow(clientId, resource, action, tenant): reject 403
processRequest()
```

Because send times are allowed `±300` seconds skew, a timestamp can remain acceptable for a window spanning up to **600 seconds**. The nonce TTL from first acceptance should cover the entire remaining replayable period; under this policy, use at least 600 seconds (plus a safety margin if needed). Redis can use `SET nonce-key value NX EX 600` to write once; separate `GET` then `SET` operations create a race condition allowing two concurrent requests with the same nonce to pass.

If you need to allow retries after a lost response, design a separate **idempotency key** and cached-outcome replay mechanism; do not simply drop the nonce check. Nonces prevent replaying the same signed request, whereas idempotency manages business side effects when clients retry operations.

## 6. Common Issues in Proxies, Gateways, and Frameworks

| Situation | Impact on signature | Handling |
| --- | --- | --- |
| Gateway rewrites `/public/pay` to `/internal/pay` | Raw target signed by client differs from raw target verified by application. | Verify at gateway **before rewrite**, or have a trusted gateway forward and protect the original target field; never trust client-supplied original target headers from the Internet. |
| Proxy sorts query, converts `%2F` to `/`, or normalizes `/` | Canonical request changes even if business intent is identical. | Test raw target bytes/strings in transit; standardize one canonicalization version and avoid rewriting signed fields. |
| Middleware parses and re-serializes JSON, altering whitespace/key order | Body SHA-256 no longer matches. | Compute hash on raw bytes before any parser/transform, and send identical bytes when signing on client. |
| Reverse proxy decompresses `Content-Encoding: gzip` | Body seen by server differs from body signed by client. | Allow only `identity` in the sample contract or clearly define signing/verification boundaries for compressed payloads. |
| Framework normalizes `Content-Type` or merges duplicate headers | Both sides sign different strings; risks inconsistent interpretation. | Normalize strictly per contract; reject duplicate/ambiguous headers at ingress. |
| Server reads decoded URI or only route template `/users/{id}` | Signature fails to protect parameterized paths properly. | Use the specified raw request-target, signing actual path/query parameters of the request. |
| Load balancer routes across multiple instances | Nonces get reused on other nodes if stored locally per node. | Use a shared nonce store with atomic writes; synchronize node clocks. |

The key point is that **the client signs what the server actually verifies**. Before going to production, test end-to-end along the real path: SDK/HTTP client → CDN/WAF → load balancer → gateway → application. Test raw paths with percent-encoding, duplicate query keys, empty bodies, JSON with Unicode, and proxied rewrites. The contract must state explicitly where verification happens if permitted mutations occur.

## 7. Secret Keys and Key Rotation

- **Provisioning:** generate secrets with a cryptographic random number generator; for HMAC-SHA256, using **256-bit (32-byte)** random keys is a practical choice. Each client/integration should have its own key; store in a secret manager/KMS or secure config store, never hard-code or commit to repositories.
- **Key identifiers:** `X-Key-Id` merely selects a **server-managed key record** for `X-Client-Id`; a key ID is neither a secret nor an authorization claim. Always validate key status, expiration, and audience.
- **Rotation:** create a new key ID, configure the server to verify with both old and new keys during a bounded transition period, update the client to the new key, then revoke the old key. Clients should sign only with the active chosen key; the server looks up the exact key ID rather than blindly trying numerous keys.
- **Revocation:** upon suspected secret exposure, disable the key on the server and issue another. Nonce and timestamp windows cannot substitute for key revocation, since anyone holding the secret can generate new valid signatures.
- **Operational observability:** log client ID, key ID, verification outcome, coded failure reason, and correlation ID. Never log secrets, verbatim HMAC values, sensitive body data, or full nonces unnecessarily. Rate-limit failed verification attempts.

HMAC is a **symmetric-key** mechanism: both client and server hold the secret. It suits machine-to-machine integrations with established trust, yet does not produce *non-repudiation* evidence like certain asymmetric signing schemes. When multiple independent parties must verify signatures without knowing the signing key, consider public/private key digital signatures instead of shared secrets.

## 8. Distinguishing Layers of Protection

| Question | Mechanism responsible |
| --- | --- |
| Were signed fields of the request altered? | HMAC over the canonical request. |
| Does the sender possess the provisioned shared secret? | HMAC verification with the registered key; secret must be protected. |
| Is the request being replayed within the validity window? | Signed timestamp combined with atomically recorded nonce. |
| Could data be eavesdropped in transit? | HTTPS/TLS; HMAC **does not** encrypt data. |
| Does the client have permission to modify `order-123` of this tenant? | Authorization in the application/API after authentication. |
| Will a retried payment operation execute twice? | Idempotency and business constraints; nonces only support anti-replay. |

When a signature verifies, the server knows only that **the request came from a party holding the matching key** and the signed components were unmodified assuming the key is safe. If the key belongs to client A yet the body asks to read client B's resources, a valid signature does not authorize that action. Tenant, resource ownership, roles/scopes, and business conditions must still be enforced server-side.

## 9. Systematic Testing

Assuming client and server share a key and the baseline request is valid, test the following variations. Every test should traverse the same HTTP adapter and gateway used in production.

| Scenario | Expected result | What it proves |
| --- | --- | --- |
| Method, raw target, body, signed headers, and key match; unused nonce | Authentication succeeds | Both sides share identical canonical request and key. |
| Change one byte in `amount` after signing | `401` | Body hash/signature detects payload tampering. |
| Change query order `tag=a&tag=b` to `tag=b&tag=a` | `401` | Query order is part of raw target per contract. |
| Alter `Content-Type` after signing | `401` | This header value is covered by the MAC. |
| Semantically equivalent JSON body with different whitespace | `401` | Signs body bytes rather than parsed data representation. |
| Timestamp skewed past 300 seconds | `401` | Time window is enforced. |
| Replay exact request/signature/nonce within window | `401` from second attempt onward | Nonces are stored atomically and shared across nodes. |
| Change key ID to another key without re-signing | `401` | Key ID is in canonical request and key lookup scopes to client. |
| Use old key after revocation | `401` | Key rotation/revocation rules take effect. |
| Valid signature but client lacks resource permission | `403` | Authentication and authorization are cleanly separated. |
| Gateway rewrites path before app verification | Rejected or verified at designated point | Contract stays consistent through proxy. |

Add tests for empty/malformed Base64URL signatures, duplicate headers, non-numeric timestamps, short nonces, oversized payloads, nonce store timeout/unavailability, and two parallel requests racing with the same nonce. For multi-language implementations, maintain **shared test vectors**: dummy test secret bytes, raw request, canonical string, body hash, and expected signature; run the exact vectors across Java, Go, Node.js, or other SDKs. This catches differences in UTF-8, newlines, encoding, and URI handling before integration.

## 10. Hands-On Exercise

Implement a small client/server pair for `POST /v1/payments` based on contract `v1`:

1. Client reads the secret from secure configuration, creates the JSON byte body, timestamp, and random nonce; then signs method, raw target, Content-Type, body hash, and metadata.
2. Server preserves body bytes prior to parsing, verifies the HMAC signature using the key found by `(clientId, keyId)`; mutate one body character to confirm rejection.
3. Use a nonce store supporting atomic operations; dispatch two concurrent requests with the same nonce and verify at most one passes anti-replay.
4. Place the application behind a gateway that rewrites a prefix; observe why signatures break and align the verification point per contract. Test paths with `%2F` and duplicate query parameter names.
5. Add two key IDs to simulate rotation, disable the old key, then add scope/resource checks to observe `401` vs. `403`.

**Check your understanding:** If the server signs only the body without signing method/path, to what other operations could the request be diverted? If timestamps are used without nonces, how many times can an adversary replay a request during the validity window? If a gateway rewrites the path after the client signs, which component should verify? If the signature is valid yet the client lacks permissions for the specified tenant, how must the server decide?

A reliable HMAC request auth design begins with a **crystal-clear canonical request contract**, followed by calling the HMAC function. Signatures are only as strong as consistent handling of signed fields, transmitted/received bytes, keys, replay store, and authorization from client through gateway to application.
