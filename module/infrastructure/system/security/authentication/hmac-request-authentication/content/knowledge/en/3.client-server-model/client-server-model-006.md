# Request Sender

## 1. Who Is the Request Sender in the Client–Server Model?

In the HMAC HTTP request authentication model, the **request sender** is the component that **constructs and transmits signed requests**. A sender may be a payment partner's backend, an internal service calling another service's API, a scheduled job, or a webhook dispatcher. The sender typically runs in an environment capable of protecting a **shared secret**; never assume that browser-side JavaScript or an end-user-distributed mobile app can safely hold a long-lived shared secret.

For example, an ordering service needs to call:

```http
POST /v1/payments?merchantId=m-42 HTTP/1.1
Host: payments.example.test
Content-Type: application/json

{"orderId":"O-42","amount":250000,"currency":"VND"}
```

If the endpoint only checked whether the request contained the required fields, any outsider could craft an identical request. With HMAC, the sender is provisioned with a dedicated secret and must **properly sign the content** according to the contract agreed upon with the receiver. The server verifies the signature before executing business logic.

In the **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`** module, the goal is to design request authentication with a **shared secret + canonical request** containing the method, URI, headers, and/or body per the signing contract; then operate safely with timestamps/nonces, key rotation, proxies/gateways, and separate authorization. This lesson focuses on the **sender** side: how to prepare, sign, send, and retry requests so the verifier has everything needed to evaluate them.

### 1.1. What Is the Sender Responsible For?

| Responsibility | What the Sender Must Do |
| --- | --- |
| Determine call target | Select the exact endpoint, HTTP method, path, and query per contract |
| Build payload | Serialize data **once** into a concrete byte sequence; control content type and charset |
| Generate signing metadata | Select client ID, key ID, timestamp, and fresh nonce for each signing attempt |
| Canonicalization | Normalize/join components using the exact algorithm published by both parties |
| Generate signature | Compute HMAC using the secret matching the key ID; encode signature per contract |
| Dispatch request | Send the **exact signed bytes and fields**; do not modify after signing |
| Error handling & retries | Know which requests must be re-signed; use idempotency when operations have side effects |
| Secret operations | Retrieve secrets from a secure store, execute rotation, limit sensitive logging |

The sender **does not decide** whether a request is accepted merely because it computed a signature. The receiver is responsible for verifying the secret/key, timestamp, nonce, and access permissions. A request with a valid HMAC can still be rejected by the server due to expiration, replay, revoked keys, or missing resource permissions.

## 2. End-to-End Flow: Sender → Gateway → Verifier

```mermaid
sequenceDiagram
    autonumber
    participant App as Sender application
    participant Key as Secret manager
    participant G as Gateway/Proxy
    participant API as API verifier
    participant N as Replay store
    App->>App: Build method/URI and serialize bodyBytes
    App->>Key: Fetch secret for clientId + keyId
    Key-->>App: Secret in protected memory
    App->>App: Fresh timestamp + nonce
    App->>App: Build canonical request and HMAC
    App->>G: HTTPS request + metadata + signature
    G->>API: Forward per agreed contract
    API->>API: Rebuild canonical request, verify HMAC and time
    API->>N: Atomically record nonce if absent
    N-->>API: Fresh / already used
    API->>API: Authorization and business validation
    API-->>App: Result or error
```

This is a logical flow. A system may verify the HMAC directly at the gateway and pass the **authenticated principal** to the backend over a trusted internal channel, or verify at the backend itself. The sender must never rely on a self-set identity header in place of a signature.

Both approaches share one requirement: **the signer and verifier must see the exact same canonical representation**. If the client signs the public path `/v1/payments` while the backend computes HMAC on the rewritten path `/internal/payments`, the signature will fail even though the request was not attacked.

## 3. Signing Contract: Which Data Must Be Protected?

**HMAC** (*Hash-based Message Authentication Code*) produces an authentication tag for a message using a secret key. With HMAC-SHA-256:

```text
signatureBytes = HMAC-SHA256(sharedSecretBytes, canonicalRequestBytes)
signatureHeader = Base64(signatureBytes)
```

HMAC does not encrypt the payload; the body remains readable to parties with access to the transport or endpoints. Therefore, always use **HTTPS/TLS**, prevent secret leakage, and avoid logging raw sensitive payloads.

Before implementation, the sender must know the **signing contract**: the exact specification for building `canonicalRequestBytes`. There is no single default HTTP canonicalization algorithm across all HMAC systems.

### 3.1. Fields Commonly Bound by Contracts

| Field | Meaning | Risk If Omitted |
| --- | --- | --- |
| Method (`POST`, `GET`...) | HTTP action | A signed payload could be reused with a different method |
| URI path | Invoked endpoint | Signature could be shifted to another resource |
| Query | `merchantId`, resource ID, business parameters | Query can be altered while the signature still matches |
| `Content-Type` | How the body is interpreted | Receiving parser may interpret the body differently than intended |
| Client ID / key ID | Identity and secret version | Weak binding between signature, principal, and key lifecycle |
| Timestamp | Request signing time | Cannot bound replay window |
| Nonce | Unique identifier of a signing attempt | Harder to block duplicate requests within the time window |
| Body hash | Integrity of payload bytes | Attackers can alter payload if body is unsigned |
| Idempotency key, if present | Binds a business intent | Deduplication key could be altered while keeping the old signature |

It is not necessary to sign every header. The contract should select all headers affecting processing; avoid signing headers routinely modified by proxies without a unified representation. In particular, **any field that affects business meaning while remaining unprotected** is a security gap even if the HMAC computation itself is flawless.

### 3.2. A Concrete Illustrative Signing Contract

For consistent examples, the rest of this lesson uses **`HMAC-SHA256-V1`**:

1. HTTPS only. Practice examples use HTTP `POST` with a UTF-8 JSON body.
2. `method` is uppercase; `path` is the **raw public path** starting with `/`; `query` is the **raw query string** excluding `?`. In the examples, the sender transmits the exact constructed path/query and the gateway **does not alter them before the verification point**.
3. `content-type` is exact `application/json`; client ID, key ID, timestamp, and nonce contain no LF/CR or delimiters outside the allowed character set.
4. `timestamp` is Unix epoch **seconds in UTC**; nonce is an unpadded Base64URL string of 16 cryptographically random bytes.
5. `bodyHash = lowercaseHex(SHA-256(bodyBytes))`. `bodyBytes` is the **exact byte sequence transmitted**, not a JSON object re-serialized just for signing.
6. Join **ten lines** with LF (`\n`) in the exact order below, UTF-8 encoded, **with no trailing LF**.
7. Compute HMAC-SHA-256 over the canonical request bytes; encode the output using standard Base64 (with padding).

```text
HMAC-SHA256-V1
POST
/v1/payments
merchantId=m-42
content-type:application/json
x-client-id:client-42
x-key-id:key-2026-11
x-timestamp:1795856400
x-nonce:7HgR1XK-pTtw1vSU55BaIQ
<body-sha256-lowercase-hex>
```

The example uses illustrative timestamp and nonce values, **not an active valid request**. For paths/queries containing spaces, Unicode characters, percent-encoding, repeated query keys, or `+` signs, both parties must define **exact encoding and ordering rules** or preserve the raw request target at the verification point. “Sort query” or “normalize URI” alone is not a sufficient specification for interoperable implementation.

The sender must also sign `idempotency-key` if the server uses that header to govern transaction creation; whenever adding signed fields, release a new contract version and update the verifier as well. Never arbitrarily add headers to `HMAC-SHA256-V1` above, as that will put client and server out of sync.

## 4. The Byte Problem: Preparing the Body Before Signing

In Java, bodies may be produced using Jackson or an equivalent serializer. Consider two JSON payloads:

```json
{"orderId":"O-42","amount":250000,"currency":"VND"}
```

```json
{
  "currency": "VND",
  "amount": 250000,
  "orderId": "O-42"
}
```

They usually have identical meaning to a business parser, yet **differ at the byte level**. Their SHA-256 hashes differ, yielding different HMACs.

The sender should cleanly separate two stages:

```text
Business object
    |
    | serialize exactly once
    v
byte[] bodyBytes
    |                 |
    | SHA-256         | HTTP BodyPublisher uses the exact same bodyBytes
    v                 v
canonical request    actual outbound request
    |
    | HMAC
    v
X-Signature
```

**Common mistake:** hashing the body from `objectMapper.writeValueAsString(payload)`, while the HTTP client or an interceptor serializes it a second time with different settings. Instead, serialize to a single `byte[]` before signing and pass that exact `byte[]` to the HTTP client. If compression or middleware modifies the body, specify clearly **which layer's bytes** are signed and which bytes reach the verifier.

Beyond the body, prepare path/query beforehand as well. For example, `/v1/payments?a=1&b=2` and `/v1/payments?b=2&a=1` may mean the same to an API, yet differ in raw query; under the illustrative contract, they produce different signatures. The sender must never invoke a query-normalizing/sorting function after signing.

## 5. Timestamp and Nonce Must Be Generated per Signing Attempt

Suppose `X-Timestamp` is the current time in UTC seconds, and `X-Nonce` is a newly generated unpredictable string. Both fields **must be included in the canonical request**; if sent outside the signature, an observer could alter timestamp or nonce without invalidating the signature.

```text
T1, N1, bodyBytes → canonicalRequest1 → signature1
T2, N2, bodyBytes → canonicalRequest2 → signature2
```

Here `signature1` and `signature2` will generally differ even when body, method, and URI are identical.

### 5.1. What Can and Cannot the Sender Do?

- **Can do:** read time from a synchronized system clock; generate nonces using a CSPRNG; avoid reusing nonces; transmit all required metadata; set reasonable timeouts.
- **Cannot unilaterally do:** know which nonces the server has already consumed; decide whether a timestamp is valid according to the server's clock; guarantee single execution simply by generating a nonce.
- **Server must do:** enforce the timestamp window, verify the HMAC before accepting the nonce, store the nonce per principal atomically in a shared store, and maintain a long enough TTL.

Suppose the server allows **±300 seconds** skew. Timestamps block stale requests, yet the same request can still be replayed repeatedly **within the valid 300 seconds** if the server does not store nonces. Thus, nonces and timestamps must be used together.

### 5.2. A Nonce Is Not an Idempotency Key

A nonce represents **one signing attempt**. An idempotency key represents **one business intent**, such as creating a payment for order O-42.

When retrying after a timeout:

```text
Initial send:  nonce=N1, timestamp=T1, idempotencyKey=pay-O-42
New retry:     nonce=N2, timestamp=T2, idempotencyKey=pay-O-42
```

The sender re-signs the request with `N2` and `T2`; the server checks the fresh nonce, while the business layer uses the idempotency key to return the prior result or prevent creating another payment. **HMAC + nonce does not replace idempotency**: two validly signed requests with different nonces but the same business operation can still trigger duplicate side effects if the backend lacks deduplication.

## 6. Java 17+ Sender Implementation Example

The following example focuses on sender-side logic under the `HMAC-SHA256-V1` contract above. It uses the JDK's `HttpClient`, `Mac`, `MessageDigest`, and `SecureRandom`. The signature is computed from the **exact body bytes** passed into `BodyPublishers.ofByteArray`.

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Duration;
import java.time.Instant;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacRequestSender {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final String CONTENT_TYPE = "application/json";
    private static final String SIGNING_VERSION = "HMAC-SHA256-V1";

    private HmacRequestSender() {}

    public static HttpRequest signedPost(
            URI publicUri,
            String clientId,
            String keyId,
            byte[] secret,
            byte[] bodyBytes,
            Instant signingTime) throws GeneralSecurityException {

        // Illustrates HTTPS + POST only; do not auto-follow redirects.
        if (!"https".equalsIgnoreCase(publicUri.getScheme())) {
            throw new IllegalArgumentException("HTTPS is required");
        }
        if (!isSafeId(clientId) || !isSafeId(keyId)) {
            throw new IllegalArgumentException("Invalid clientId/keyId");
        }
        if (secret == null || secret.length < 32) {
            throw new IllegalArgumentException("Expected a strong HMAC key");
        }
        if (bodyBytes == null || signingTime == null) {
            throw new IllegalArgumentException("Missing payload or time");
        }

        String rawPath = publicUri.getRawPath();
        String rawQuery = publicUri.getRawQuery();
        if (rawPath == null || !rawPath.startsWith("/")) {
            throw new IllegalArgumentException("Invalid path");
        }
        if (rawQuery == null) {
            rawQuery = "";
        }

        String timestamp = Long.toString(signingTime.getEpochSecond());
        String nonce = newNonce();
        String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(bodyBytes));

        String canonical = String.join("\n",
                SIGNING_VERSION,
                "POST",
                rawPath,
                rawQuery,
                "content-type:" + CONTENT_TYPE,
                "x-client-id:" + clientId,
                "x-key-id:" + keyId,
                "x-timestamp:" + timestamp,
                "x-nonce:" + nonce,
                bodyHash);

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        byte[] signature = mac.doFinal(
                canonical.getBytes(StandardCharsets.UTF_8));
        String signatureBase64 = Base64.getEncoder().encodeToString(signature);

        return HttpRequest.newBuilder(publicUri)
                .timeout(Duration.ofSeconds(15))
                .header("Content-Type", CONTENT_TYPE)
                .header("X-Client-Id", clientId)
                .header("X-Key-Id", keyId)
                .header("X-Timestamp", timestamp)
                .header("X-Nonce", nonce)
                .header("X-Signature", signatureBase64)
                .POST(HttpRequest.BodyPublishers.ofByteArray(bodyBytes))
                .build();
    }

    private static boolean isSafeId(String id) {
        return id != null && id.matches("[A-Za-z0-9._-]{1,80}");
    }

    private static String newNonce() {
        byte[] bytes = new byte[16]; // 128-bit random nonce
        RANDOM.nextBytes(bytes);
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(bytes);
    }
}
```

Example call from a backend application:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Instant;

// secretBytes comes from a secret manager by clientId/keyId, never hardcoded.
byte[] bodyBytes = (
        "{\"orderId\":\"O-42\",\"amount\":250000,\"currency\":\"VND\"}"
).getBytes(StandardCharsets.UTF_8);

HttpRequest request = HmacRequestSender.signedPost(
        URI.create("https://payments.example.test/v1/payments?merchantId=m-42"),
        "client-42",
        "key-2026-11",
        secretBytes,
        bodyBytes,
        Instant.now());

HttpClient client = HttpClient.newHttpClient();
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
```

`secretBytes` is a variable supplied by the secret management layer, so the call snippet is an **integration example** requiring a real key source in the application; never put keys in documentation or Git. Although `signedPost` checks a minimum key length, real environments also require key access permissions, preventing misuse of another client's key, and lifecycle management.

The code intentionally **does not** implement general query/percent-encoding canonicalization or server-side verification logic. It reads `URI.getRawPath()` and `getRawQuery()`, so the contract dictates that both sides sign the **exact raw path/query transmitted** and infrastructure does not alter them before verification. For systems with gateway rewrites, either complete the canonicalization contract or move HMAC verification before the rewrite step.

The HTTP client must transmit the exact signed method, body, and headers. If a library or interceptor changes `Content-Type`, body, query, method, follows redirects to another endpoint, or automatically retries a request with the old nonce, redesign signing placement: **sign as close to actual transmission as possible**, after all transformations affecting signed data.

## 7. Request Lifecycle: Prepare → Sign → Send → Handle Result

```mermaid
flowchart TD
    A[Receive business trigger] --> B[Choose method and URI]
    B --> C[Serialize body into fixed bytes]
    C --> D[Fetch clientId, keyId, and matching secret]
    D --> E[Generate fresh timestamp and nonce]
    E --> F[Build canonical request]
    F --> G[Compute HMAC and attach headers]
    G --> H[Send request over HTTPS]
    H --> I{Outcome}
    I -- Success --> J[Complete or store result]
    I -- Auth failure --> K[Check clock, key, and signing contract]
    I -- Timeout / transient error --> L{Safe retry policy?}
    L -- Yes --> M[Keep idempotency key, re-sign with fresh nonce]
    M --> H
    L -- No --> N[Return error to caller task]
```

Note on the retry branch: `M` is a **complete reconstruction of a signed request**, including timestamp, nonce, and signature; in application code, re-run the canonicalization/signing steps rather than merely replacing the nonce header in an old request. Depending on the retry contract, you may also need to verify payload or check task state before resending.

### 7.1. Interpreting Responses Properly

| Response / Issue | What the Sender Should Check |
| --- | --- |
| HTTP 2xx success | Record result; do not automatically send duplicates |
| Bad signature / missing authentication | Verify secret for key, canonicalization, body bytes, and contract version; do not loop endlessly |
| Timestamp out of window | Synchronize time and verify seconds vs. ms format; re-sign only after fixing the root cause |
| Nonce already used | Check request reuse and HTTP client automatic retry behavior |
| HTTP 403 when authenticated | Check client permissions for scope/merchant; never alter signatures to “bypass” authorization |
| Timeout / connection lost | Business state unknown: use idempotency or a status-lookup API |
| HTTP 429 or 503 | Respect `Retry-After`/backoff per contract; generate fresh nonce/signature for the retry |

Exact status codes depend on the API; never assume every `401` is a bad timestamp or every `409` is a replay. The sender must read server-published application error codes and cap retry counts.

## 8. How Does the Sender Handle Key Rotation?

A client may be issued multiple key versions over time. **Key ID** identifies the secret version; it is not secret and may appear in requests. The server uses client ID + key ID to look up candidate keys, then verifies HMAC and validity policies.

```text
Phase 1: Sender signs with key-A; server accepts key-A.
Phase 2: key-B provisioned; server temporarily accepts A and B.
Phase 3: Sender switches to signing with key-B.
Phase 4: key-A revoked once transition window ends.
```

**Sending principles:**

1. Fetch `keyId` and secret as a **synchronized pair** from the key management system; avoid races where the header carries `key-B` while HMAC is computed with `key-A`'s secret.
2. During transition, select the designated signing key; test verification in a controlled environment.
3. Never automatically loop through secrets per request on authentication errors: doing so can trigger unintended business requests and mask rotation bugs.
4. When a key is compromised, revoke, reissue, and audit logs/events; timestamps/nonces do not stop an adversary **who knows the secret** from creating new requests.

Never leak secrets in logs, exceptions, metric tags, traces, URLs, headers, or dashboards. HMAC signatures, nonces, and sensitive bodies should also be redacted when logging, because a verbatim copy of a request can be replayed while still valid.

## 9. Gateways/Proxies and Signer Placement

A request traversing intermediate components can be modified without the application noticing:

```text
Sender signs:
  POST /api/v1/payments?merchantId=m-42

Gateway forwards:
  POST /internal/payments?merchantId=m-42

Backend receives:
  POST /internal/payments?merchantId=m-42
```

If the sender signs the public path while the backend verifies with the internal path, HMACs diverge. The same happens if the gateway strips trailing `/`, decodes `%2F` to `/`, sorts queries, decompresses bodies, or alters headers included in the canonical request.

The system must choose one mechanism with a clear contract:

- **Verify at the gateway before rewrite:** the gateway builds the canonical request on the public path; after verification, the backend trusts only the principal passed by the gateway over a protected internal channel.
- **Verify at the backend:** the gateway must preserve signed fields/bytes or pass original public data via metadata **unforgeable by internet clients**; the backend verifies the exact representation the client signed.

From the sender's perspective, maintain **end-to-end test vectors** showing the pre-gateway request, the request at the verifier, and both sides' canonical requests. A request that signs cleanly on the client machine alone does not prove end-to-end path compatibility.

## 10. Common Sender Mistakes

| Mistake | Symptom | Fix |
| --- | --- | --- |
| Re-serializing body after signing | HMAC fails even though JSON “looks the same” | Hash the exact `byte[]` sent over HTTP |
| Using `getPath()` on sender, `getRawPath()` on verifier | Percent-encoding mismatch | Specify raw vs. decoded rules and align both sides |
| Using milliseconds instead of seconds | Timestamp treated as far in the future | Publish explicit Unix time format |
| Static nonce or reusing request objects | Rejected as replay | Generate a fresh nonce per signing attempt |
| Resending verbatim request after timeout | Subsequent attempt blocked by replay store | Build a new request and signature; keep idempotency key |
| Headers with whitespace, casing, or charset differences | HMAC mismatch due to canonicalization drift | Normalize headers per contract and test |
| Key ID and secret version mismatch | Signature fails after rotation | Read key ID/secret pairs atomically |
| Signing `Host` while proxy rewrites host | Signature fails through gateway | Only sign when a trusted public host convention exists |
| Logging full requests and secrets | Signing material leakage | Redact secrets, signatures, bodies, and restrict log access |
| Assuming HMAC grants access rights | Valid request rejected with 403 | Check scope/merchant in the authorization layer |

## 11. Request Sender–Focused Test Suite

At minimum, maintain **independent test vectors** containing inputs, raw method/path/query, signed headers, body bytes, body hash, canonical string, and expected signature using a **test secret**. Test vectors verify that a Java sender interoperates with verifiers in other languages without relying on the sender's own implementation.

| Test | Action | Expectation |
| --- | --- | --- |
| Deterministic signing | Fix dummy secret, timestamp, nonce, method, URI, body | Canonical request and Base64 HMAC match test vector |
| Single body byte change | Alter one character in payload | Hash and signature change |
| Reordered query | Sign `a=1&b=2` then `b=2&a=1` under raw-query contract | Signatures differ per illustrative contract |
| Path percent-encoding | Test `%2F`, `/`, encoded Unicode | Sender/verifier agree on the same representation |
| Changing timestamp and nonce | Sign same body/URI twice with different nonces | Signatures differ; each request carries fresh metadata |
| Equivalent JSON with different bytes | Change whitespace or key order | HMAC differs when signing raw bytes |
| Wrong key ID | Sign with secret A but header key ID B | Verifier rejects |
| Sender retry after timeout | Generate fresh nonce and signature, keep idempotency key | Replay defense allows re-signed request; business logic deduplicates |
| Gateway rewrite | Send through realistic gateway setup | Verifier uses the agreed canonical target |
| Key rotation | Sign across dual-active window and post-revocation | Only active keys are accepted by the server |
| Skewed sender clock | Simulate overly old/future time | Server rejects per window |
| Header containing newline | Client ID/key ID contains CR or LF | Sender rejects before building request |
| Proxy/SDK alters body | Add interceptor changing `Content-Type`, encoding, or body bytes post-sign | Test catches signature failure and pinpoints signing boundary |

**Test only against test endpoints using secrets provisioned for that environment.** Never put production secrets in test fixtures or logs. Never test solely by having the signer verify its own signatures; both could share the same canonicalization bug and still pass “green.”

## 12. Exercise: Designing a Correct Sender

An engineering team must integrate with a payment service using HMAC-SHA-256. The server requires signing method, raw URI, `Content-Type`, client/key ID, timestamp, nonce, and SHA-256 of body bytes. Requests pass through a gateway to a payment backend supporting idempotency keys.

Answer the following:

1. When should the sender serialize JSON into `byte[]`, and why must it not sign one JSON representation and send another?
2. `POST /v1/payments?merchantId=m-42` is rewritten by the gateway to `POST /internal/payments?merchantId=m-42`. Where should verification sit, or what data must be preserved so both sides compute the same HMAC?
3. After a timeout, should the sender resend the **exact** signed request? Which field must remain unchanged to avoid creating two payments?
4. When the sender clock is 8 minutes ahead of the server and the acceptance window is ±5 minutes, what symptom appears? What is the fix?
5. During rotation, if the sender sets `X-Key-Id: key-B` but uses `key-A`'s secret, what happens?
6. If an HMAC request verifies successfully but the client lacks permission to create payments for `merchantId=m-42`, which component must reject it?

**Answer guide:** (1) Serialize once to `byte[]`, hash and transmit those exact bytes; (2) verify before rewrite or preserve the public original target via a trusted mechanism; (3) re-sign with fresh timestamp/nonce while preserving the business idempotency key; (4) server rejects out-of-window timestamps, requiring clock sync and consistent time units; (5) server-side HMAC mismatches the declared key ID; (6) the authorization layer, after authentication.

## 13. Key Takeaways

The request sender is responsible for transmitting **a concrete request bound by an HMAC signature**, not merely producing a Base64 string. Signature reliability depends on:

- Both parties sharing the same canonical request contract for method, URI, headers, body, and metadata.
- The sender hashing the exact bytes transmitted, generating fresh timestamps and nonces per signing attempt, protecting secrets, and selecting the right key version.
- Designing retries with idempotency; ensuring proxies/gateways do not alter signed data at the verification point.
- The verifier validating signature, timestamp, nonce, and replay protection; the system **independently authorizing** before executing business logic.

Understanding these responsibilities enables learners to build HMAC-signing clients that interoperate across services, diagnose why requests get rejected, and test the entire **sender → gateway → server** path.
