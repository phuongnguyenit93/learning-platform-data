# Client Signing HTTP Requests with HMAC

In **HMAC request authentication**, client and server both hold a **shared secret**. The client uses the secret to generate an authentication code for a deterministic representation of the HTTP request (canonical request). The server independently recomputes that code and compares it, thereby verifying that the request originates from a party capable of using the secret and that the signed components were not modified after signing.

This lesson belongs to **HMAC Request Auth Overview**, focusing on the **client signing the request**: preparing inputs, constructing the canonical request, computing HMAC, attaching signature headers, and sending the exact signed bytes. This workflow also lays the foundation for the server to verify signatures, prevent replay with timestamps/nonces, rotate keys, and test across proxies or gateways.

After this lesson, learners can:

- Distinguish body hash, canonical request, and HMAC signature; know which components both sides must agree upon.
- Write a Java client that signs an HTTP request using HMAC-SHA256 with a secret configured outside source code.
- Handle timestamps, nonces, key IDs, and request retries per anti-replay requirements.
- Identify common errors when URI, headers, or body change between signing time and transmission time.
- Distinguish request authentication from action authorization checks.

## 1. What Does the Client Actually Sign?

An HTTP request has multiple components: method, URI, headers, and body. HMAC does not inherently know which of these must be protected. **Client and server must agree on a signing contract**: which fields are signed, how they are converted to bytes, the algorithm, and how the signature is transmitted.

For example, suppose the client wants to send:

~~~http
POST /v1/payments?currency=VND&dryRun=true HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"orderId":"ord-123","amount":50000}
~~~

We will use an **illustrative** signing contract, not treating it as a universal standard across all HMAC systems. In a real API, you must implement the exact contract published by the provider; changing field order or normalization by even a single byte can cause signature mismatch.

| Component | Value in example | Signing rule |
| --- | --- | --- |
| HTTP method | POST | ASCII uppercase. |
| Request target | /v1/payments?currency=VND&dryRun=true | Concatenate raw path and raw query exactly as transmitted, excluding scheme, host, and fragment. |
| X-Client-Id | partner-42 | Client identifier; not a secret. |
| X-Key-Id | k-2026-11 | Secret version the server should use for verification. |
| X-Timestamp | Unix time in seconds | Decimal digit string; client clock must be sufficiently accurate. |
| X-Nonce | 16 random bytes hex-encoded | Fresh value per signed transmission, helping detect replayed requests. |
| Content-Type | application/json | In this example, must have this exact value without auto-appending charset. |
| X-Content-SHA256 | SHA-256 of body bytes, lowercase hex-encoded | Binds the entire body into the signature. |
| X-Signature | Base64 of HMAC-SHA256 | Sent with request; **do not** include the signature field itself in the signed input. |

The contract must also define the **exact order** of canonical lines, delimiter, and encoding. Here:

~~~text
POST
/v1/payments?currency=VND&dryRun=true
x-client-id:partner-42
x-key-id:k-2026-11
x-timestamp:<unix-seconds>
x-nonce:<32-hex-characters>
content-type:application/json
x-content-sha256:<64-hex-characters>
~~~

Exact representation rules:

1. Each line in the exact order above, joined by LF (byte 0A), **with no trailing LF**.
2. Header names in the canonical form are lowercase as shown. Header values use the exact value sent by the client; e.g., restrict values to have no extra whitespace, CR, or LF. Do not insert a space after the colon.
3. All canonical data is UTF-8 encoded before computing HMAC.
4. Raw path starts with a forward slash; if the URI has no path, use a single forward slash. Raw query preserves original order, delimiters, percent-encoding, and duplicate parameter names; an empty query with a question mark still retains the question mark. Do not auto-sort parameters or decode and re-encode.
5. Body hash is lowercase hex of SHA-256 computed over **the actual bytes sent over HTTP**. For an empty body, still compute SHA-256 of an empty byte array, rather than using an empty string in place of the hash.
6. The signature is standard Base64 encoded (with padding per Base64 rules), not Base64URL; the secret is read as raw bytes from Base64 configuration, not by using the Base64 characters directly as the key.

If the system requires signing hostname, audience, tenant, idempotency key, or other headers, **they must be added to the contract on both client and server**. In this sample, the server must bind each client/key to its permitted services and endpoint scope; never arbitrarily share a secret across multiple services with differing privileges.

## 2. Client Signature Generation Sequence

~~~mermaid
flowchart TD
    A["Build method, URI, and body bytes"] --> B["Load client ID, key ID, shared secret"]
    B --> C["Get timestamp and generate random nonce"]
    C --> D["Compute SHA-256(body bytes)"]
    D --> E["Construct canonical request per contract"]
    E --> F["Compute HMAC-SHA256(secret, UTF-8 canonical)"]
    F --> G["Encode signature as Base64"]
    G --> H["Attach headers and send exact signed body bytes"]
~~~

Mathematically:

~~~text
bodyHash  = lowerHex(SHA256(bodyBytes))
canonical = method + "\n" + requestTarget + "\n" + ... + "x-content-sha256:" + bodyHash
signature = Base64(HMAC_SHA256(secretBytes, UTF8(canonical)))
~~~

**SHA-256(body)** is merely a public content-check value; anyone can compute it. What proves ownership of the secret is **HMAC over the entire canonical request**, which includes the body hash. If you only send the body hash without including it in the HMAC-protected input, an attacker can modify both the body and the hash.

Create or serialize the body **once** into a byte array, then pass that exact same byte array to both hashing and sending steps. If you sign compact JSON but the HTTP client sends reformatted JSON, or an interceptor compresses/alters the body after signing, the signature can fail.

## 3. Complete Client Example in Java 17+

The example below uses Java HttpClient and built-in JDK APIs. This is a client-to-server example: server and client have agreed upon the contract in section 1. Environment variable **HMAC_SHARED_SECRET_B64** holds Base64 of a random secret of at least 32 bytes; **HMAC_KEY_ID** holds the key ID provisioned by the server. Never put real secrets in source code, commits, logs, or request headers.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacRequestClient {
    private static final String CONTENT_TYPE = "application/json";
    private static final SecureRandom RANDOM = new SecureRandom();

    public static void main(String[] args) throws Exception {
        URI uri = URI.create(
            "https://api.example.test/v1/payments?currency=VND&dryRun=true"
        );
        byte[] body = "{\"orderId\":\"ord-123\",\"amount\":50000}"
            .getBytes(StandardCharsets.UTF_8);

        String clientId = "partner-42";
        String keyId = requiredEnv("HMAC_KEY_ID");
        byte[] secret = Base64.getDecoder().decode(
            requiredEnv("HMAC_SHARED_SECRET_B64")
        );
        if (secret.length < 32) {
            throw new IllegalArgumentException("Secret must be at least 32 bytes");
        }

        String timestamp = Long.toString(Instant.now().getEpochSecond());
        String nonce = newNonce();
        String bodyHash = sha256Hex(body);

        String canonical = String.join("\n",
            "POST",
            rawTarget(uri),
            "x-client-id:" + clientId,
            "x-key-id:" + keyId,
            "x-timestamp:" + timestamp,
            "x-nonce:" + nonce,
            "content-type:" + CONTENT_TYPE,
            "x-content-sha256:" + bodyHash
        );
        String signature = hmacBase64(secret, canonical);

        HttpRequest request = HttpRequest.newBuilder(uri)
            .header("Content-Type", CONTENT_TYPE)
            .header("X-Client-Id", clientId)
            .header("X-Key-Id", keyId)
            .header("X-Timestamp", timestamp)
            .header("X-Nonce", nonce)
            .header("X-Content-SHA256", bodyHash)
            .header("X-Signature", signature)
            .POST(HttpRequest.BodyPublishers.ofByteArray(body))
            .build();

        HttpClient httpClient = HttpClient.newHttpClient();
        HttpResponse<String> response = httpClient.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );
        System.out.println("HTTP status: " + response.statusCode());
    }

    // Raw path and raw query must match the request target received by the server.
    private static String rawTarget(URI uri) {
        if (uri.getRawFragment() != null) {
            throw new IllegalArgumentException("URI must not contain a fragment");
        }
        String path = uri.getRawPath();
        if (path == null || path.isEmpty()) {
            path = "/";
        }
        String query = uri.getRawQuery();
        return path + (query == null ? "" : "?" + query);
    }

    private static String sha256Hex(byte[] bytes)
            throws GeneralSecurityException {
        byte[] digest = MessageDigest.getInstance("SHA-256").digest(bytes);
        return HexFormat.of().formatHex(digest);
    }

    private static String hmacBase64(byte[] secret, String canonical)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        byte[] signature = mac.doFinal(
            canonical.getBytes(StandardCharsets.UTF_8)
        );
        return Base64.getEncoder().encodeToString(signature);
    }

    // 128 random bits; encoded as 32 lowercase hex characters.
    private static String newNonce() {
        byte[] nonce = new byte[16];
        RANDOM.nextBytes(nonce);
        return HexFormat.of().formatHex(nonce);
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing environment variable: " + name);
        }
        return value;
    }
}
~~~

**Integration checkpoint:** Java `URI` exposes raw path and raw query, yet many HTTP stacks, signing libraries, proxies, or gateways may normalize URLs in another step. Verify in tests that the request target used for signing truly matches the request target the server reconstructs during verification. Java HttpClient may use HTTP/2; in HTTP/2, the gateway receives method and path via pseudo-headers rather than an HTTP/1.1 request line, yet the canonical semantics must remain consistent.

To switch to GET or PUT, do not only change the method on `HttpRequest`: update the method in the canonical string and use the corresponding body bytes. For a GET without a body, the hash is computed from an empty byte array. If middleware automatically adds or modifies a header **already in the signed list**, run signing after that header has its final value or prevent middleware from mutating it.

### Example Signed Request

The values in curly braces below are illustrative placeholders, not precomputed signatures:

~~~http
POST /v1/payments?currency=VND&dryRun=true HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-42
X-Key-Id: k-2026-11
X-Timestamp: {epoch-seconds}
X-Nonce: {32-lowercase-hex-chars}
X-Content-SHA256: {64-lowercase-hex-chars}
X-Signature: {base64-hmac-signature}

{"orderId":"ord-123","amount":50000}
~~~

**The client does not send the shared secret.** `X-Key-Id` helps the server select the secret, `X-Timestamp` and `X-Nonce` participate in the anti-replay policy, and `X-Signature` carries the MAC output. Sending signatures in headers is only meaningful when the server verifies every field under the same contract.

## 4. Timestamp, Nonce, and Retry Handling

A valid HMAC signature can be captured and replayed multiple times if the server lacks an anti-replay mechanism. HMAC by itself does not prove a request is fresh.

- **Timestamp:** The client records the signing time in epoch seconds. For example, the server only accepts requests with skew within ±300 seconds of server time; that number is an application policy, not an HMAC rule. The client must synchronize its clock via a trusted time source and generate the timestamp close to send time.
- **Nonce:** The client generates at least 128 random bits using `SecureRandom` for **each newly signed request**; never use predictable counters, timestamps alone, or non-cryptographic random functions. The server stores accepted nonces scoped to client/key, with a retention period at least long enough to cover the timestamp window and allowed clock skew.
- **Server-side checks:** Only after validating the HMAC does the server record the nonce using an atomic insert-if-absent operation before executing business logic. Of two concurrent requests using the same nonce, at most one passes the anti-replay step. Checking nonces per instance using a local map is insufficient if the system runs multiple replicas.
- **Retry:** For a retry call, the client should generate a new timestamp/nonce and re-sign. If the first request was already processed but the response was lost, the re-signed request could still trigger duplicate business side effects; a server-enforced **idempotency key** mechanism is needed. For APIs with an idempotency key, the contract should include that key in the signed portion to prevent tampering in transit.

Systems may adopt different retry policies, but they must align with the server's nonce store and idempotency handling. Do not assume automatic HTTP client retries are always safe for transaction-creating operations.

## 5. Server Signature Verification Under the Same Contract

Understanding the server flow helps clients diagnose failures accurately. A reference verification sequence:

1. Apply request size limits, validate structure and presence of required headers; reject duplicate or ambiguous headers per contract policy.
2. From client ID and key ID, retrieve the **exact active secret** bound to the service and caller; never use a client-supplied key ID to access arbitrary files or configs.
3. Validate format of timestamp, nonce, body hash, and signature; ensure the timestamp falls within the valid window.
4. Compute SHA-256 over the exact body bytes verified by the server; compare against `X-Content-SHA256` and reconstruct the canonical request from method, request target, received headers, and body hash.
5. Compute HMAC-SHA256 with the selected secret, Base64-decode `X-Signature`, and compare the **signature bytes** using constant-time comparison, such as `MessageDigest.isEqual` in Java. Do not use ordinary string comparison to verify MACs.
6. After signature validation, check/store the nonce atomically and reject used nonces; proceed to apply **authorization** checks for the endpoint, resource, and action.

The server may hide detailed rejection reasons from external responses to reduce leaking information about keys or policies; internal logs should still capture categorized error codes. Do not log shared secrets, canonical strings containing sensitive data, full bodies, or signatures unless genuinely required.

**Authentication differs from authorization:** HMAC can prove a request was created by a party holding a valid secret; it does not grant the client access to read every order or create every payment. Permissions must be grounded in authenticated identity, scopes, roles, and specific resource checks. HTTPS remains mandatory to protect data confidentiality in transit and mitigate connection-layer attacks.

## 6. Key Rotation: How Does the Client Choose a Secret?

Shared secrets require a clear lifecycle. A key ID names a key version; **it is not a secret** and does not replace HMAC.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    Note over C,S: Transition phase: both old and new keys allowed for verification
    S-->>C: Provision new key ID and new secret via secure channel
    C->>S: Request signed with new key ID
    S->>S: Select secret matching key ID and verify
    S-->>C: Verification result
    Note over C,S: Once all clients migrate and grace period ends
    S->>S: Revoke old key ID
~~~

The client stores **key ID → secret** mappings securely in a secret manager or access-controlled configuration, reads the active key ID, and signs with the matching secret. The server may accept both old and new keys concurrently during a defined transition period; it must not exhaustively try every secret to find a matching signature. Revoking the old key should account for in-flight requests, timestamp bounds, and transition time, though if a key is compromised, immediate revocation and incident response take priority.

When rotating, change both the key ID and the secret per provisioned version. Changing only `X-Key-Id` while continuing to use the old secret will produce invalid signatures. Never embed shared secrets into public frontend JavaScript or apps where end users can easily extract them; the shared-secret HMAC pattern fits servers, backend jobs, and trusted managed clients.

## 7. Common Canonicalization and Gateway Errors

| Symptom | Possible cause | Mitigation |
| --- | --- | --- |
| Signature mismatch despite shared secret | Client signed JSON serialized once, then sent JSON with different bytes; or differing UTF-8 encoding | Hash the exact byte array passed to the HTTP body publisher; test client/server digests. |
| Same data rejected when query order changes | Contract uses raw query verbatim | Preserve the request target or agree on sorting/encoding rules on both sides before signing. |
| Fails only when passing through gateway | Gateway alters path prefix, converts `%2F` to `/`, reorders query, or rewrites headers | Observe request target at the server verification point; place canonicalization at the same trust boundary. |
| Correct header name but signature fails | Header name casing, whitespace, `Content-Type` value, or duplicate headers differ | Normalize strictly per contract and reject non-unique/ambiguous inputs. |
| Intermittent failures | Clock skew or nonce reuse | Synchronize clocks, generate fresh nonces, verify TTL and nonce store atomicity. |
| Signature failure during key change | `X-Key-Id` mismatches secret or server already revoked key | Update key ID/secret pairs in lockstep; select only permitted keys. |
| Fails only through body-compressing proxy | Intermediary alters body bytes that the server feeds into SHA-256 | Agree on which representation is signed and where content encoding applies; avoid post-signing mutations. |

Specifically with reverse proxies and API gateways, decide **which component is the source of truth** for method, path, query, and body. If the gateway verifies signatures before route rewrites, use the request form at the gateway. If the application verifies after rewrites, design preservation or trusted forwarding of original values; never use a client-populated header like `X-Original-URI` as truth unless the gateway controls and authenticates that header. Test both HTTP/1.1 and HTTP/2 when both are deployed.

## 8. Hands-On Exercise and Checklist

**Exercise:** Build a client signing `POST /v1/payments` per the illustrative contract; create a verification endpoint with a dedicated test secret, safely logging hash/sign steps as status codes (never log secrets). Separate canonical generation, SHA-256, HMAC, and nonce generation for isolated unit testing. Have the server accept requests and simulate a nonce store supporting insert-if-absent.

| Test case | Expected result |
| --- | --- |
| Intact request, valid key, fresh timestamp, unused nonce | Valid signature and passes anti-replay step. |
| Modify `amount` in body while keeping old signature | Rejected due to digest/HMAC mismatch. |
| Alter signed method, path, one query character, client ID, or `Content-Type` | Rejected because canonical string changed. |
| Replay exact accepted request with same nonce | Rejected as replay even while signature remains valid. |
| Timestamp outside allowed window | Rejected as expired or invalid time. |
| Two concurrent requests with same nonce across two replicas | At most one request passes the anti-replay step. |
| Nonexistent or revoked key ID | Rejected without trying unauthorized secrets. |
| New key during rotation period | Verified with right key by key ID and validity policy. |
| Duplicate query keys, `%2F`, altered query order, proxied path | Outcome consistent with committed raw request target rules. |
| Empty body, Unicode, JSON whitespace changes, content encoding changes | Hashes exact transmitted bytes and explains when signature changes. |
| Valid client calling unauthorized resource | Signature may be valid, but request is rejected at authorization step. |

**Knowledge self-check:**

1. Why is `SHA-256(body)` insufficient to authenticate a request if it is not inside the HMAC-signed input?
2. If the client signs the original path but the gateway rewrites the path before the server verifies, how must both sides adjust the contract or verification point?
3. Why does a valid timestamp still fail to prevent replay if the server does not track nonces?
4. Why does retrying a payment operation require idempotency even when each retry uses a new nonce and valid signature?
5. Once the server authenticates a client via HMAC, can it skip resource access permission checks?

**Takeaway:** A client reliably signs a request when **the exact same body bytes, same canonical contract, right secret per key ID, and same request target** are used throughout request creation and acceptance. Timestamp and nonce require server enforcement to prevent replay; access permissions must still be checked separately.
