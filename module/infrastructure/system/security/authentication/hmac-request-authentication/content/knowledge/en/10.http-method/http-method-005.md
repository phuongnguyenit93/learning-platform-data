# DELETE Requests in HMAC Request Authentication

## Learning Objectives

In the **HTTP method** chapter, the **DELETE request** lesson focuses on sending and verifying HTTP resource deletion requests when an API uses HMAC request authentication. DELETE is a method with distinct semantics: **unsafe yet idempotent under HTTP semantics**. That does not mean DELETE is always safe to resend, always returns the same status, or can skip signature verification and replay protection.

This lesson belongs to the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module: designing HTTP request authentication using a **shared secret** and a **canonical request** containing the method, URI, headers, or body per signing contract; practicing HMAC verification, replay protection with timestamp/nonce, key rotation management, proxy/gateway testing, and distinguishing authentication from authorization.

After this lesson, you will be able to:

- Distinguish **DELETE**, **logical deletion**, **physical deletion**, **idempotency**, and **replay protection**.
- Explain why the `DELETE` method and target URI **must be included in the signed data**.
- Design a concrete HMAC contract for a **bodyless** DELETE in which the conditional header `If-Match` is also MAC-protected.
- Write Java 17 using `Mac`/`SecretKeySpec` to sign and verify DELETE, testing tampering with method, URI, or ETag after signing.
- Design server-side verification with timestamp/nonce, credentials scoped by `(clientId, keyId)`, audience, resource permission checks, and rotation policies.
- Test retries, gateway rewrites, method overrides, preconditions, response status codes, and concurrent deletion scenarios.

## 1. What does DELETE actually mean in HTTP?

The `DELETE` method requests that the server **remove the association between the target resource and its current functionality**. How an API implements this depends on its design: deleting a record, marking a soft delete, scheduling asynchronous deletion, or unpublishing a resource. HTTP does not force the server to physically erase data from every disk/backup immediately upon sending the response.

Example:

```http
DELETE /v1/orders/ord-381 HTTP/1.1
Host: orders.example.test
Authorization: <placeholder-for-other-auth-if-present>
```

For an API using HMAC, the mechanism proving the caller is not an arbitrary bearer `Authorization` header as in the example above; instead, the client may send `X-Client-Id`, `X-Key-Id`, and a MAC over the canonical request. What matters is **verifying the exact DELETE operation on the exact resource** before executing it.

### 1.1. DELETE is unsafe yet idempotent

| Property | DELETE | Practical implication |
| --- | --- | --- |
| **Safe** | No | Request intentionally alters resource state. Never treat DELETE like read-only GET. |
| **Idempotent** | Yes under HTTP semantics | Multiple identical DELETE requests have the same **intended effect** on the target resource as a single request. |
| **Same response when repeated?** | Not guaranteed | First call may return `204`, later calls `404`; the intended effect remains idempotent. |
| **No other side effects?** | Not guaranteed | Audit logs, metrics, events, cache invalidation, or secondary side effects can occur. |
| **No need for replay protection?** | **False** | A valid HMAC can still be replayed without timestamp and nonce checks. |
| **No need for authorization?** | **False** | A client with read permission does not necessarily have delete permission. |

DELETE's idempotency describes the **semantics of the method**, not a promise that the entire processing pipeline writes only one audit event, sends one email, or runs one job. If the application performs billable work per DELETE, design dedicated controls to avoid duplicate side effects.

### 1.2. Can DELETE have a request body?

HTTP does not forbid all content bytes on DELETE at the framing level, yet **content in DELETE has no generally defined semantics** and must not implicitly change the request's meaning or target. Some implementations/proxies may reject DELETE requests with content due to inconsistent processing or request-smuggling risks. Do not send a body in DELETE unless the API **explicitly specifies it** and client/server share an appropriate agreement.

In **this lesson's practical contract**, we choose a simple rule:

- DELETE **has no request body**.
- `Content-Type` **is absent**, because no representation is sent.
- The contract still includes the **SHA-256 of an empty body byte array** in the canonical request to explicitly bind "no body."
- If a client sends a payload or an inappropriate `Content-Type` header, the ingestion boundary rejects it rather than silently ignoring it or altering meaning.

If a real API defines DELETE with a JSON body, it must publish a **different contract** specifying how exact body bytes are read, `Content-Type`, body hash, size limits, content encoding, and signed semantics. Do not apply this exercise's rule blindly to every other service.

## 2. Why must the DELETE method be signed explicitly?

Consider this API:

```http
GET    /v1/orders/ord-381
PUT    /v1/orders/ord-381
DELETE /v1/orders/ord-381
```

Three requests share the **same URI** yet ask for three different actions. If HMAC signs only path, query, timestamp, and nonce, a party modifying the request in transit can swap the method **without changing any signed field**. A valid MAC then fails to prove the client actually requested deletion.

With the method included in the canonical request:

```text
Client signed: DELETE
               /v1/orders/ord-381

Server got:    GET
               /v1/orders/ord-381
```

Changing even the method line alters the expected HMAC with overwhelming probability when the secret and algorithm are secure. The server must construct the canonical request from the **actually received method**, never trusting a canonical string self-reported by the client.

### 2.1. Casing policy and method override

HTTP method tokens are case-sensitive. Standard methods use `DELETE`, not `delete`. Therefore the sample contract accepts only exact `DELETE`, never automatically calling `toUpperCase()` and signing/verifying a modified value.

Some frameworks support method override:

```http
POST /v1/orders/ord-381 HTTP/1.1
X-HTTP-Method-Override: DELETE
```

If HMAC verifies only `POST` before middleware switches it to DELETE, the handler could delete the resource under an initial request **not explicitly bound to the final deletion action**. For M2M HMAC APIs:

1. **Prefer disabling method override** on signature-authenticated endpoints and reject `X-HTTP-Method-Override` or `_method` parameters.
2. If business requirements force override support, define a contract protecting both **transport method** and **effective method** (or verify at a boundary ensuring an immutable effective method), and authorize against the **executed action**.
3. Trust original-method headers only when set by a **trusted proxy** after stripping any matching headers sent by external clients.

**Protecting the method does not grant delete permission.** After verifying the signature, the server must still check whether the client holds delete scope on that specific order, tenant, and business state.

## 3. What needs protection when signing DELETE?

For a deletion request, the following components carry significant security meaning:

| Component | Example | Why must it be protected? |
| --- | --- | --- |
| Method | `DELETE` | Confirms the client requested deletion, not read/modify. |
| Raw request target | `/v1/orders/ord-381?tenant=merchant-42` | Pins the target resource ID and tenant. |
| Audience | `orders-api-prod` | Prevents replaying signed requests against another API/environment. |
| Client ID | `partner-orders-prod` | Binds the claimed client identity into the MAC. |
| Key ID | `key-2026-11` | Binds credential version into the MAC, supporting rotation. |
| `If-Match` | `"rev-7"` | Pins the precondition on the resource version the client intends to delete. |
| Body hash | SHA-256 of empty body | Locks this DELETE contract to **no payload**. |
| Timestamp | Epoch seconds | Bounds the request's acceptance time window. |
| Nonce | 16 random bytes, Base64URL | Enables the server to detect already-used requests. |
| Contract/algorithm | `delete-v1`, `HMAC-SHA256` | Prevents confusion of signing layout or algorithms across versions. |

In this contract, `Host` is not signed. Instead, the server relies on the `orders-api-prod` audience **from trusted configuration**, already bound to the credential in the registry. If a deployment needs to bind the actual host/authority, define an explicit signing rule for that field; never blindly trust `X-Forwarded-Host` from the Internet.

### 3.1. What problem does `If-Match` solve?

Suppose a user sees an order at version `"rev-7"` and clicks delete. Before the DELETE arrives at the server, another process updates the order to `"rev-8"`. If deletion is unconditional, the client may delete a resource that changed after the user made their decision.

When the API uses a **conditional request**:

```http
DELETE /v1/orders/ord-381 HTTP/1.1
If-Match: "rev-7"
```

the server checks the precondition under HTTP semantics via **strong comparison**. If the current ETag no longer matches, the server usually returns **`412 Precondition Failed`** instead of deleting. If the API requires a precondition and the client omits `If-Match`, the server may return **`428 Precondition Required`**.

**HMAC must sign `If-Match`** if the endpoint relies on this header to prevent deleting the wrong version. Otherwise, an attacker could change `If-Match: "rev-7"` to `If-Match: *` to weaken the precondition while the signature over method/URI still passes.

In the illustrative `delete-v1` contract, to keep things simple and reduce ambiguity, `If-Match` is **mandatory** and contains **a single strong ETag as a quoted opaque-tag** with safe ASCII characters per the example policy; wildcards, weak ETags `W/"..."`, or lists of multiple ETags are not supported. This is a constraint of the sample API, **not** a limitation of HTTP `If-Match` in general.

### 3.2. Conditional deletion still requires authorization

If `If-Match` matches yet the client is not authorized to delete orders for tenant `merchant-42`, the server must deny at the **authorization** layer. An ETag merely guards the state the client observed; it is **not a credential**, nor does it prove resource ownership.

In real flows, the exact ordering between preconditions and authorization must avoid leaking information about unauthorized resources. A sound design verifies HMAC first, resolves the resource/tenant, checks permissions, and then evaluates the precondition right alongside the mutation—ideally atomically inside a transaction.

## 4. The `delete-v1` canonical request contract

There is no universal HMAC canonical request across all APIs. The contract below is a **concrete educational example** for bodyless DELETE requiring `If-Match` and HMAC-SHA256.

### 4.1. Illustrative HTTP request

```http
DELETE /v1/orders/ord-381?tenant=merchant-42 HTTP/1.1
Host: orders.example.test
If-Match: "rev-7"
X-Client-Id: partner-orders-prod
X-Key-Id: key-2026-11
X-Timestamp: 1795800000
X-Nonce: ZNtbmRw-5vR3NDGWFafXLg
X-Content-SHA256: 47DEQpj8HBSa-_TImW-5JCeuQeRkm5NMpJWZG3hSuFU
X-Signature: <base64url-hmac-sha256>

```

The example request **has no payload**; the blank line after the headers merely marks the end of the HTTP/1.1 header section. `X-Signature` must be computed properly by the client—never send the placeholder string. The timestamp above is a fixed illustration and is **not permanently valid**; real requests must use the current time.

The signing contract has **11 UTF-8 lines**, separated by a single LF (`\n`) and **no trailing LF**:

```text
HMAC-SHA256
delete-v1
orders-api-prod
partner-orders-prod
key-2026-11
DELETE
/v1/orders/ord-381?tenant=merchant-42
"rev-7"
47DEQpj8HBSa-_TImW-5JCeuQeRkm5NMpJWZG3hSuFU
1795800000
ZNtbmRw-5vR3NDGWFafXLg
```

| Line | Component | Trusted source / format |
| --- | --- | --- |
| 1 | `HMAC-SHA256` | Fixed contract algorithm label; JCA uses `HmacSHA256`. |
| 2 | `delete-v1` | Fixed version, avoiding ambiguity with contracts for other methods. |
| 3 | `orders-api-prod` | Audience configured on client/server and verified by server against registry. |
| 4 | `partner-orders-prod` | `X-Client-Id` from request, **untrusted** until verified. |
| 5 | `key-2026-11` | `X-Key-Id`, looks up `(clientId, keyId)` pair in registry. |
| 6 | `DELETE` | Actual received method, not determined by an override header. |
| 7 | Raw target | Path + query **verbatim at the verifier's trust boundary**. |
| 8 | `"rev-7"` | Validated `If-Match` value, trimming only leading/trailing OWS per contract. |
| 9 | Base64URL(SHA-256(empty body)) | 43-character constant confirming no body. |
| 10 | Epoch seconds | Signed ASCII numeric form. |
| 11 | Nonce | Signed unpadded Base64URL of 16 random bytes. |

**Empty body** has the standard SHA-256:

```text
SHA256(empty bytes) in hex:
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855

Base64URL_no_padding(SHA256(empty bytes)):
47DEQpj8HBSa-_TImW-5JCeuQeRkm5NMpJWZG3hSuFU
```

This is the public hash of an empty byte array, **not a secret or HMAC signature**. The receiver must still verify the HMAC over the canonical request with the registered shared secret.

### 4.2. Canonicalization rules must be explicitly published

1. **Method:** accept only the exact token `DELETE` on this endpoint; never auto-lowercase/uppercase or override.
2. **Raw target:** starts with `/`, includes path and query (including `?` if present), preserving percent-encoding, slashes, and query order. The sample contract does not support URI fragments, absolute-form, or control characters in the target.
3. **`If-Match`:** exactly one header; after stripping leading/trailing ASCII space/tab, it must be a strong ETag such as `"rev-7"` or an allowed opaque-tag. Never strip quotes, unescape, or alter the ETag content.
4. **Body:** strictly zero bytes. Do not send `Content-Type`. `Content-Encoding` may only be absent or `identity` per test policy. Reject requests carrying a body; never "sign an empty body yet still parse a payload."
5. **IDs:** `clientId` and `keyId` have syntax and length bounds and are included in the canonical request; the key must belong to the exact client and audience.
6. **Timestamp:** decimal ASCII Unix epoch seconds, no `+` sign, no whitespace. Check acceptance window, e.g., ±300 seconds against server clock.
7. **Nonce:** at least 128 random bits; e.g., unpadded Base64URL of exactly 16 bytes; reject non-canonical encodings or reused nonces.
8. **Delimiters:** fields must not contain CR/LF; join with a single LF character and no trailing LF. Use UTF-8, never `System.lineSeparator()`.
9. **Signature:** compute `HMAC-SHA256(secretBytes, UTF8(canonical))`, encode MAC as unpadded Base64URL (32 bytes -> 43 characters). `X-Signature` is omitted from the canonical request.
10. **Duplicate headers:** reject duplicate or ambiguous `If-Match`, `X-Client-Id`, `X-Key-Id`, `X-Timestamp`, `X-Nonce`, or `X-Signature` at the ingestion point, regardless of case differences.

Note: canonicalization does not automatically resolve cases where gateway and backend **interpret duplicate query keys differently**. Unless needed, sensitive DELETE APIs should reject duplicate parameters rather than letting each layer pick a value.

## 5. Java 17: signing and verifying DELETE with `If-Match`

The example below uses JDK 17+, is self-contained, and needs no framework. It simulates client/server sharing a secret to demonstrate **what data HMAC protects**; it does not implement an HTTP parser, database, nonce store, or production authorization.

Save the example separately in a learning environment (not inside this lesson's data module) as `DeleteRequestHmacDemo.java` if you want to run it:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Arrays;
import java.util.Base64;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class DeleteRequestHmacDemo {
    private static final String AUDIENCE = "orders-api-prod";
    private static final String CONTRACT = "delete-v1";
    private static final Base64.Encoder ENCODER =
            Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder DECODER =
            Base64.getUrlDecoder();

    private DeleteRequestHmacDemo() {}

    record DeleteRequest(
            String method, String rawTarget, String ifMatch,
            byte[] body, String clientId, String keyId,
            String timestamp, String nonce) {
        DeleteRequest {
            body = Objects.requireNonNull(body, "body").clone();
        }

        @Override
        public byte[] body() {
            return body.clone();
        }
    }

    record SignedHeaders(String contentSha256, String signature) {}

    static String bodyHash(byte[] body) throws GeneralSecurityException {
        byte[] digest = MessageDigest.getInstance("SHA-256").digest(body);
        return ENCODER.encodeToString(digest);
    }

    static String trimOws(String text) {
        int begin = 0;
        int end = text.length();
        while (begin < end
                && (text.charAt(begin) == ' '
                    || text.charAt(begin) == '\t')) {
            begin++;
        }
        while (end > begin
                && (text.charAt(end - 1) == ' '
                    || text.charAt(end - 1) == '\t')) {
            end--;
        }
        return text.substring(begin, end);
    }

    static String canonical(DeleteRequest request, String hash) {
        if (!"DELETE".equals(request.method())) {
            throw new IllegalArgumentException("Only DELETE is supported");
        }
        if (request.body().length != 0) {
            throw new IllegalArgumentException("DELETE body must be empty");
        }

        String target = request.rawTarget();
        if (target == null || target.length() > 2048
                || !target.startsWith("/") || target.indexOf('#') >= 0
                || !target.chars().allMatch(c -> c >= 0x21 && c <= 0x7E)) {
            throw new IllegalArgumentException("Invalid raw target");
        }

        // Example permits only a single simple strong ETag.
        String ifMatch = request.ifMatch() == null
                ? "" : trimOws(request.ifMatch());
        if (!ifMatch.matches("\"[A-Za-z0-9._-]{1,80}\"")) {
            throw new IllegalArgumentException("Invalid If-Match");
        }
        if (request.timestamp() == null
                || !request.timestamp().matches("[1-9][0-9]{0,18}")) {
            throw new IllegalArgumentException("Invalid timestamp");
        }
        String nonce = request.nonce();
        if (nonce == null || !nonce.matches("[A-Za-z0-9_-]{22}")) {
            throw new IllegalArgumentException("Invalid nonce syntax");
        }
        byte[] nonceBytes = DECODER.decode(nonce);
        if (nonceBytes.length != 16
                || !ENCODER.encodeToString(nonceBytes).equals(nonce)) {
            throw new IllegalArgumentException("Noncanonical nonce");
        }

        String[] fields = {
                "HMAC-SHA256", CONTRACT, AUDIENCE,
                request.clientId(), request.keyId(), request.method(),
                target, ifMatch, hash, request.timestamp(), nonce
        };
        for (String field : fields) {
            if (field == null || field.length() > 2048
                    || field.indexOf('\r') >= 0
                    || field.indexOf('\n') >= 0) {
                throw new IllegalArgumentException("Invalid canonical field");
            }
        }
        return String.join("\n", fields); // 11 lines, no trailing LF.
    }

    static byte[] mac(byte[] secretBytes, String canonical)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secretBytes, "HmacSHA256"));
        return mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8));
    }

    static SignedHeaders sign(DeleteRequest request, byte[] secretBytes)
            throws GeneralSecurityException {
        String hash = bodyHash(request.body());
        String signature = ENCODER.encodeToString(
                mac(secretBytes, canonical(request, hash)));
        return new SignedHeaders(hash, signature);
    }

    static boolean verifyMac(
            DeleteRequest received, SignedHeaders receivedHeaders,
            byte[] serverSecretBytes) throws GeneralSecurityException {
        if (receivedHeaders == null || receivedHeaders.contentSha256() == null
                || receivedHeaders.signature() == null) {
            return false;
        }
        try {
            String actualHash = bodyHash(received.body());
            if (!actualHash.equals(receivedHeaders.contentSha256())) {
                return false;
            }
            String signature = receivedHeaders.signature();
            if (!signature.matches("[A-Za-z0-9_-]{43}")) {
                return false;
            }
            byte[] receivedMac = DECODER.decode(signature);
            if (receivedMac.length != 32
                    || !ENCODER.encodeToString(receivedMac)
                            .equals(signature)) {
                return false;
            }
            byte[] expected = mac(serverSecretBytes,
                    canonical(received, actualHash));
            return MessageDigest.isEqual(expected, receivedMac);
        } catch (IllegalArgumentException ex) {
            return false;
        }
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        byte[] sharedSecret = new byte[32];
        byte[] nonceBytes = new byte[16];
        SecureRandom random = new SecureRandom();
        random.nextBytes(sharedSecret);
        random.nextBytes(nonceBytes);

        DeleteRequest original = new DeleteRequest(
                "DELETE",
                "/v1/orders/ord-381?tenant=merchant-42",
                "\"rev-7\"",
                new byte[0],
                "partner-orders-prod",
                "key-2026-11",
                Long.toString(Instant.now().getEpochSecond()),
                ENCODER.encodeToString(nonceBytes)
        );

        SignedHeaders signed = sign(original, sharedSecret);
        System.out.println("Original DELETE valid: "
                + verifyMac(original, signed, sharedSecret));

        DeleteRequest otherResource = new DeleteRequest(
                original.method(),
                "/v1/orders/ord-999?tenant=merchant-42",
                original.ifMatch(), original.body(), original.clientId(),
                original.keyId(), original.timestamp(), original.nonce());
        System.out.println("Changed URI valid: "
                + verifyMac(otherResource, signed, sharedSecret));

        DeleteRequest weakerPrecondition = new DeleteRequest(
                original.method(), original.rawTarget(), "\"rev-8\"",
                original.body(), original.clientId(), original.keyId(),
                original.timestamp(), original.nonce());
        System.out.println("Changed If-Match valid: "
                + verifyMac(weakerPrecondition, signed, sharedSecret));

        DeleteRequest changedMethod = new DeleteRequest(
                "POST", original.rawTarget(), original.ifMatch(),
                original.body(), original.clientId(), original.keyId(),
                original.timestamp(), original.nonce());
        System.out.println("Changed method valid: "
                + verifyMac(changedMethod, signed, sharedSecret));

        Arrays.fill(sharedSecret, (byte) 0);
    }
}
```

Expected output:

```text
Original DELETE valid: true
Changed URI valid: false
Changed If-Match valid: false
Changed method valid: false
```

**Explanation:** the code uses `MessageDigest.getInstance("SHA-256")` to hash the empty body and `Mac.getInstance("HmacSHA256")` with `SecretKeySpec` to compute the HMAC. `canonical(...)` explicitly signs the `DELETE` method, raw target, and `If-Match`. If the URI, ETag, or method is altered after signing, the server computes the MAC over different data and returns `false`.

This **is not a complete HTTP authenticator**: `verifyMac(...)` does not query a registry, verify timestamp freshness, claim a nonce, check for revoked keys, read headers directly from an HTTP server, or verify authorization. In a real implementation, the server must construct the inputs from the **actually received request**, check duplicate headers, actual body, and policies before establishing a principal.

### 5.1. What to watch out for when reading real requests in Java/Spring?

When integrating with Servlet or Spring:

- `HttpServletRequest.getMethod()` gives the method seen by the container; verify whether any override filters run before the HMAC verifier.
- Obtain the **raw path/query** from an ingestion point capable of preserving exact bytes per contract. Do not reconstruct it from decoded path variables or a gateway-rewritten request URL.
- Read `If-Match` under a **single-value-only** policy rather than silently accepting two conflicting headers. Header names are case-insensitive, while the ETag value must follow HTTP semantics and the contract.
- Constrain `Content-Length`/`Transfer-Encoding` with a strict HTTP parser to prevent request smuggling. Never ignore a payload when the DELETE contract forbids a body.
- Never treat `X-Client-Id` or `X-Role` headers as the real principal prior to verification. Only after verification, construct the `Authentication`/principal from the registry and place it into the framework's security context.
- Avoid invoking a mutable `Mac` instance across multiple threads. Create a fresh `Mac` per calculation or manage instances safely.

## 6. Server-side verification flow for DELETE

A sensitive deletion endpoint should layer **authentication**, **replay protection**, **authorization**, **precondition**, and **atomic deletion** clearly:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway/Edge
    participant A as HMAC verifier
    participant K as Client+Key registry
    participant N as Shared nonce store
    participant D as Order service/DB
    C->>G: DELETE + If-Match + clientId/keyId + timestamp/nonce + MAC
    G->>A: Forward exact raw target, method, signed headers
    A->>A: Validate syntax, no-body, canonical delete-v1
    A->>K: Lookup (clientId, keyId) and audience
    K-->>A: Credential and registered permissions
    A->>A: Verify HMAC and timestamp window
    alt Invalid MAC or invalid key
        A-->>C: 401 Unauthorized
    else Valid HMAC
        A->>N: Atomic nonce claim
        alt Nonce already used
            N-->>A: Replay
            A-->>C: 401 Unauthorized
        else Fresh nonce
            N-->>A: Claim succeeded
            A->>D: Authenticated principal + DELETE target + If-Match
            D->>D: Check scope, tenant, resource
            alt Unauthorized
                D-->>C: 403 Forbidden
            else Authorized
                D->>D: Compare strong ETag and delete conditionally, atomically
                alt ETag mismatch
                    D-->>C: 412 Precondition Failed
                else ETag matched
                    D-->>C: 204 No Content or specified API response
                end
            end
        end
    end
```

Technical points to remember:

1. **Validate request:** method, body, Content-Type, URI, `If-Match`, header syntax, size limits; reject duplicate/ambiguous representations. Do not assign an identity yet.
2. **Look up key:** retrieve credential from the registry by `(clientId, keyId)`, check client/key active status, matching audience/algorithm. Secret never comes from caller headers.
3. **Verify MAC:** server builds the 11-line canonical request itself; compute HMAC-SHA256 and compare MAC bytes with `MessageDigest.isEqual`. Never fall back to other keys/algorithms trying to find a match.
4. **Prevent replay:** timestamp is signed with the request and must be within the allowed window; after valid MAC, use a shared nonce store with an atomic operation (`SET key value NX EX` or equivalent). Reject already-claimed nonces.
5. **Create principal:** only after full authentication, load scopes/tenants from the registry. Never trust `X-Scope` or a tenant name merely because it appeared in the request.
6. **Authorization:** verify `orders:delete`, ownership/tenant, business state, and the specific target object. Never treat MAC success as default delete permission.
7. **Conditional delete:** verify `If-Match` against the strong ETag at mutation time. A common approach is a **conditional update/delete within the same transaction**, avoiding races between reading the version and performing the delete.

### 6.1. Example of an atomic precondition check

In a database using soft delete, a simple implementation can check the version directly inside the update statement:

```sql
-- Illustration: client already authenticated and authorized before running.
UPDATE orders
SET deleted_at = CURRENT_TIMESTAMP, version = version + 1
WHERE id = :order_id
  AND tenant_id = :authorized_tenant_id
  AND version = :etag_version
  AND deleted_at IS NULL;
```

If affected rows equal 0, the server must classify the reason per policy: non-existent/already-deleted resource, version mismatch, or unauthorized access. **Do not return details that leak the existence of another tenant's resource.** This is only one version-based ETag model; the system must maintain a safe ETag <-> version mapping and enforce HTTP precondition semantics.

If the handler reads the ETag first and then runs an unconditional DELETE in a subsequent step, concurrent updates can slip into the **time-of-check/time-of-use** gap. Guard via transaction/locking or conditional UPDATE/DELETE to handle concurrency properly.

### 6.2. Timestamp, nonce, and key lifecycle

An example policy accepts timestamps within **±300 seconds** of a synchronized server clock. Nonces need sufficient entropy (e.g., 128 bits), are signed alongside the timestamp, and are stored scoped by `(audience, clientId, keyId, nonce)` with a **one-time claim** operation.

With a ±300-second window, the nonce record must survive long enough to cover the entire span during which the request remains acceptable—for instance, around **610 seconds from claim time**. With multiple instances, never use a local nonce cache; if the nonce store is unavailable, never silently skip the check on sensitive delete APIs.

During **key rotation**, the client ID can stay fixed while the key ID and secret change. The server verifies only with the declared key ID in `ACTIVE`/`RETIRING` state during a bounded transition period, and rejects `REVOKED` keys even if the HMAC matches mathematically. Changing secrets **does not** fix proxy URI rewrites or body-parsing discrepancies.

## 7. DELETE is idempotent, yet replay remains dangerous

Distinguish these three cases:

| Situation | HMAC | Replay protection | Business behavior |
| --- | --- | --- | --- |
| Resending the **exact old DELETE request** with the same timestamp, nonce, and MAC | MAC may still match | **Rejects used nonce** | Does not execute DELETE again. |
| Client sends a **new DELETE** for the same resource with new timestamp/nonce/MAC | Valid MAC | Fresh nonce, so it passes replay gate | API checks permissions, precondition, resource state; may return 404/412/204 per contract. |
| Client sends a **different delete** for a new resource with new nonce/MAC | Valid MAC | Fresh nonce | Authorization and business rules decide. |

Nonce-based replay prevention does not stop **a client from intentionally submitting a new business request**. Even though DELETE is idempotent in intended effect on the resource, the system might emit delete events, run jobs, write audits, or bill per call. If **a single business execution** must be guaranteed, use application-level idempotency design—such as a signed idempotency key storing the result per client/resource/operation within the same transaction as the state change when needed.

### 7.1. Retrying when the client misses the response

Suppose DELETE completed and the server sent `204`, but the connection dropped before the client read it. The client cannot be certain the request succeeded.

- **Do not replay the original signature and nonce** expecting the verifier to ignore replay; that will be rejected.
- The client can create a fresh nonce/timestamp and **sign a new request**; the outcome may be `404` because the resource is already deleted, or another status per contract.
- If the API uses `If-Match`, the old version may no longer match -> `412`, or the resource is gone -> `404/410` per policy.
- If the application needs final confirmation, it can use an authorized status-check API (GET) or an idempotency key tracked across retries.
- If DELETE runs asynchronously and returns `202`, provide a job-tracking mechanism with proper security checks on status polling.

Never assume DELETE's idempotency allows sending requests with old nonces indefinitely or omitting authentication for deletions.

### 7.2. Two DELETEs arriving simultaneously

Two requests with **different nonces** targeting the same resource can pass the HMAC layer simultaneously. Replay protection does not arbitrate duplicate business requests. When using `If-Match: "rev-7"` with a conditional DB update, typically only one operation can transition the resource off version `rev-7`. The second operation will be handled according to the precondition/actual state without silently overwriting a committed change.

This is why **`If-Match` + atomic operations** handle data concurrency, whereas **timestamp + nonce** handle replay of the same signed request; the two mechanisms complement rather than replace one another.

## 8. Common HTTP status codes for DELETE

Do not return the exact same error for every condition, yet also avoid leaking sensitive resource information to unauthorized callers.

| Status | Typical meaning with DELETE | Example |
| --- | --- | --- |
| `200 OK` | Deletion succeeded; response includes a representation describing the outcome. | Returns JSON post-delete status per API contract. |
| `202 Accepted` | Delete request accepted, but work is **not yet complete**. | Large data purge via background job; expose authorized status endpoint. |
| `204 No Content` | Deletion has taken effect; response has no body. | Synchronous success needing no response representation. |
| `400 Bad Request` | Malformed request syntax/contract violation. | Duplicate signed header, forbidden body, invalid target. |
| `401 Unauthorized` | Missing/failed authentication. | Bad MAC, revoked key, replayed nonce, or out-of-window timestamp per sample policy. |
| `403 Forbidden` | Caller authenticated, but **lacks permission** to delete. | Missing `orders:delete` or wrong tenant. |
| `404 Not Found` | Resource not found, or API returns 404 to avoid disclosing out-of-scope resources. | Already-deleted order or non-existent ID. |
| `405 Method Not Allowed` | Endpoint does not allow DELETE. | Read-only route; response should include `Allow` per HTTP semantics. |
| `409 Conflict` | Delete request conflicts with current business state/rules. | Order is currently settling and cannot be deleted. |
| `410 Gone` | Resource no longer exists and server wishes to signal that state. | API uses tombstone policy. |
| `412 Precondition Failed` | `If-Match` does not match current state. | Client signed `"rev-7"` while resource is at `"rev-8"`. |
| `428 Precondition Required` | API requires a precondition and client omitted it. | Missing `If-Match` on conditional DELETE. |

HTTP status is only a **protocol outcome**; how business conditions map to specific status codes belongs in the API contract. For out-of-scope tenants, `404` may be chosen by policy to reduce resource enumeration, while never skipping permission checks.

In HTTP, DELETE is **unsafe** even though it may return `204`. Never expose resource-deletion URLs via GET routes or allow them to be triggered by prefetchers/crawlers.

## 9. Proxy/gateway, redirects, and semantic-shift risks for DELETE

### 9.1. URI rewrites before/after verification

```text
Client signs:    DELETE /public/v1/orders/ord-381?tenant=merchant-42
Gateway sends:   DELETE /internal/orders/ord-381?tenant=merchant-42
Backend sees:    DELETE /internal/orders/ord-381?tenant=merchant-42
```

If the backend computes HMAC from the raw target **after** the rewrite, the MAC cannot match the client's signature. Two valid architectures exist when designed end-to-end:

1. **Verify HMAC at the gateway before rewrite** and establish an authenticated principal. The backend trusts only the principal passed over an integrity- and identity-protected internal channel; the gateway must strip principal headers sent from the Internet.
2. **Verify at the backend using the original raw target** preserved by the gateway as trusted, tamper-resistant internal metadata bound to that specific request. Never trust client-supplied `X-Original-URI`.

Whichever model you choose, ensure **the operation executed by the backend matches the verified method, resource, and precondition**. The gateway must never verify a signature for `ord-381` and silently route to delete `ord-999`.

### 9.2. Redirects with DELETE

An HTTP client following a redirect may automatically send a new request to a different URI/host. `307` and `308` require preserving the method under redirect semantics, yet the new URI **is still different** and therefore requires **re-signing**. `303` can switch the client to GET; a DELETE signature must never be reused for GET.

With HMAC request authentication, disable automatic redirect following or allow redirects only to registered destinations, generating a fresh canonical request, timestamp, nonce, and signature for the actual target endpoint. Never forward credentials/secrets to unauthorized hosts or audiences.

### 9.3. CDN, caching, and CORS

- A successful DELETE can invalidate corresponding cache entries under HTTP caching rules. Do not treat HMAC as an automatic cache-synchronization mechanism.
- DELETE typically has side effects and **must never be triggered via GET** merely to bypass CORS/proxy hurdles.
- A browser's CORS preflight `OPTIONS` is a **different request** from DELETE. The API needs a dedicated CORS policy; an unsigned OPTIONS request is never authorization to execute DELETE.
- A long-lived HMAC shared secret should not be embedded in public JavaScript or mobile clients where it can be extracted; M2M integrations should keep secrets inside an appropriate backend/trust boundary.

## 10. Test matrix for HMAC-signed DELETE

Tests should verify **verification outcomes**, **data mutations**, and **events/side effects**. Checking only HTTP status codes can miss cases where verification succeeds on one resource while another is mutated.

| Test case | Action | Expected result |
| --- | --- | --- |
| Valid DELETE | Exact method/URI/`If-Match`/raw key; fresh nonce. | Valid MAC, authorized, and precondition matches -> deletion succeeds. |
| Method swap | Sign DELETE, change to POST/PUT/GET. | Invalid MAC or method rejected; nothing deleted. |
| Resource swap | Change `ord-381` to `ord-999` after signing. | Invalid MAC; no other order affected. |
| Tenant swap | Change `tenant=merchant-42` to another tenant after signing. | Invalid MAC. |
| `If-Match` tampering | Sign `"rev-7"`, alter to `"rev-8"` or `*`. | Invalid MAC or value outside contract. |
| Duplicate `If-Match` header | Send two different values. | Rejected as ambiguous; never pick one arbitrarily. |
| Forbidden body | Send DELETE with JSON payload while signing empty-body hash. | Rejected; do not ignore the payload. |
| Reordered raw query | Sign `?tenant=m42&a=1`, server sees `?a=1&tenant=m42`. | Invalid MAC under raw-target contract. |
| Valid signature, revoked key | Sign with secret of a `REVOKED` key. | Rejected before establishing a principal. |
| Valid signature, used nonce | Replay exact request. | Shared nonce store rejects replay. |
| Valid signature, expired timestamp | Skew outside allowed window. | Rejected. |
| Valid signature, missing permission | Client has only `orders:read`. | Authentication passes, authorization returns 403; nothing deleted. |
| Valid signature, wrong tenant | Client not authorized for order's tenant. | Rejected per authorization policy. |
| Valid signature, stale ETag | Resource changed `rev-7` -> `rev-8`. | Precondition fails; nothing deleted. |
| Two fresh nonces, same ETag | Two parallel DELETEs on same resource. | At most one transitions the version/intended effect; atomic precondition prevents race. |
| Two duplicate-nonce requests on two nodes | Sent concurrently. | At most one request claims the nonce. |
| Gateway URI rewrite | Path changed before backend. | Verifier uses proper trust boundary; never verifies A and executes B. |
| Method override | `POST` + `X-HTTP-Method-Override: DELETE`. | Override blocked or handled via explicit effective-method signing contract; never silently deleted. |
| Retry after timeout | Sign new DELETE with new nonce after first succeeded. | No dangerous duplicate side effects; response per contract/idempotency. |
| Key rotation | Use old and new keys during overlap, then revoke old key. | Same client identity while valid; revoked key rejected. |

### 10.1. Test vectors to share across SDKs

To test Java, Go, or Node.js clients, the test vector suite must specify:

- Dummy **test raw secret**, `clientId`, `keyId`, and audience.
- Exact HTTP method `DELETE`, raw URI/path/query, `If-Match` header including quotes.
- Body = **zero bytes**, constant 43-character body hash, timestamp, and nonce.
- **11-line** canonical string, UTF-8 bytes, no trailing LF.
- Raw HMAC-SHA256 bytes and expected unpadded Base64URL signature.
- Variants modifying URI, ETag, method, key ID, or nonce; each variant must yield a different MAC when re-signed, and the old MAC must be rejected.

Never include production secrets in test vectors or log canonical requests containing sensitive data to shared logs.

## 11. Hands-on exercise: conditionally DELETE an order

Design a `DELETE /v1/orders/{orderId}` API using an HMAC-SHA256 shared secret. Assume client `partner-orders-prod` holds scope `orders:delete` for tenant `merchant-42`.

1. **Create credential:** generate 32 random bytes using `SecureRandom`, store in a secret manager or lab security config; register `clientId`, `keyId`, `audience`, scopes, and tenant.
2. **Create resource:** simulate order `ord-381` with strong ETag `"rev-7"`; the GET endpoint for reading the ETag requires separate authentication/authorization.
3. **Define the `delete-v1` contract:** sign 11 lines covering algorithm, version, audience, client ID, key ID, DELETE, raw target, `If-Match`, empty-body hash, timestamp, and nonce. Reject DELETE with a body and method overrides.
4. **Write the signer:** in Java, use `MessageDigest` for body hash, `Mac`/`SecretKeySpec` for HMAC, and unpadded Base64URL for the signature.
5. **Write the verifier:** reconstruct the canonical string from the actually received request, look up the matching credential, verify MAC, timestamp, and shared-store nonce; only then create the principal.
6. **Authorization and conditional delete:** verify scope, tenant, and order state; apply an atomic version precondition in a transaction. When `If-Match` mismatches, do not delete.
7. **Run negative tests:** alter method, order ID, tenant, `If-Match`, add a body, replay a nonce, and use a revoked key.
8. **Test gateway:** rewrite `/external/v1/orders/ord-381` to `/v1/orders/ord-381`; verify the verification boundary and confirm the backend acts on the exact signed resource.
9. **Test retries:** let the server delete successfully while the client loses the response; generate a fresh nonce/signature and observe the response per API contract. Add a **signed** idempotency key if business rules require avoiding duplicate side effects.

**Self-assessment questions:** Does DELETE being idempotent mean every repeated call returns 204? Why are timestamp/nonce still needed? Why must `If-Match` be in the canonical request if the API uses preconditions? Does a valid DELETE signature allow deleting another tenant's order? If the gateway verifies before rewriting and the backend executes another route, what must be checked? If the body is empty, why include a body hash? When a key is revoked, is a mathematically valid MAC enough to accept the request?

## 12. References

- **RFC 9110 — HTTP Semantics:** definition of DELETE, idempotency, conditional requests (`If-Match`), strong comparison, response statuses, and redirects.
- **RFC 6585 — Additional HTTP Status Codes:** meaning of `428 Precondition Required`.
- **RFC 2104 — HMAC:** shared-secret MAC construction.
- **RFC 4648 — Base Encodings:** Base64URL and digest/MAC encodings.
- **Java SE API — `javax.crypto.Mac`, `javax.crypto.spec.SecretKeySpec`, `java.security.MessageDigest`:** computing HMAC-SHA256 and SHA-256 in Java.

**Conclusion:** DELETE is a state-mutating operation, so the HMAC signature must bind **the exact method, exact URI, and precondition headers affecting deletion**. DELETE's idempotency does not replace timestamps/nonces, and a valid MAC does not grant delete permissions. A secure HMAC API executes DELETE only after verifying the credential and replay state, checking permission scope, and enforcing the resource precondition in a race-free manner at the execution boundary.
