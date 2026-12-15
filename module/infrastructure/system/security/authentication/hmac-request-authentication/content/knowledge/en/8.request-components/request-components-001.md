# HTTP Methods in HMAC Request Authentication

## Lesson Objectives

In the **Request components** chapter, the **HTTP method** is a critical request component that must be included in the HMAC signing contract. `GET`, `POST`, `PUT`, or `DELETE` may target the same URI yet carry different business semantics. If a signature protects the URI and body **without protecting the method**, the server may accept a request whose operation type was altered without detecting the alteration.

This lesson belongs to the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module: designing HTTP request authentication using a shared secret and a **canonical request** including method, URI, headers, or body per the signing contract; as well as verifying signatures, preventing replay with timestamp/nonce, managing key rotation, testing proxies/gateways, and distinguishing authentication from authorization.

After this lesson, learners will be able to:

- Explain what a method is, identify the **safe** and **idempotent** properties of common methods, and understand the limits of those properties.
- Determine precisely **which method** must be signed and verified in an HMAC canonical request.
- Design a consistent method contract across client, gateway, and application, including case-sensitivity rules, allowlists, and method overrides.
- Write a Java example using `Mac` and `SecretKeySpec` to sign the method as well, demonstrating that changing `POST` to `PUT` causes a signature mismatch.
- Analyze the interaction between method, authorization, timestamp/nonce, retries, redirects, rotation, and proxies/gateways.

## 1. What Is an HTTP Method?

An HTTP method is a token representing the **requested action** on the resource identified by the request target. In HTTP/1.1, the method appears at the start of the request line:

```http
POST /v1/orders?dryRun=false HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"sku":"A-100","quantity":2}
```

In HTTP/2 and HTTP/3, the corresponding information typically resides in the `:method` pseudo-header. Client and server must still agree exactly on the **actual received method** at the verification boundary.

Method and URI are two distinct components:

- `POST` answers the question **what kind of operation to perform** per semantics and the API contract.
- `/v1/orders?dryRun=false` answers **which resource/request target the operation is directed at**.
- Body and headers supply content, data representation, and context.

For example, the same URI `/v1/orders/123` may be defined by an API for `GET` to read, `PUT` to replace, and `DELETE` to delete. A signature covering only the URI will not bind the request to a specific HTTP action.

### 1.1. Semantics of common methods

| Method | Common Purpose | Safe? | Idempotent? | API Design Notes |
| --- | --- | --- | --- | --- |
| `GET` | Retrieve a representation of a resource. | Yes | Yes | Do not design GET to intentionally alter business state; read results may differ over time. |
| `HEAD` | Retrieve metadata of a GET response without receiving the response body. | Yes | Yes | May share routing logic with GET, but the method on the wire remains HEAD. |
| `POST` | Process the representation per the target resource's semantics, often creating or triggering an operation. | No | Not guaranteed | Use an **idempotency key** if business logic must avoid duplicate processing on retries. |
| `PUT` | Create/replace the state of the target resource with the sent representation. | No | Yes | Two identical PUTs have the same **intended effect** when repeated; responses/statuses need not be identical. |
| `PATCH` | Apply a set of changes to a resource. | No | Not guaranteed | An idempotent PATCH operation can be designed, but do not assume every PATCH is idempotent. |
| `DELETE` | Request removal of the target resource's association/state. | No | Yes | Repeated deletions may receive different status codes, but the intended effect remains idempotent. |
| `OPTIONS` | Query communication options for a resource. | Yes | Yes | CORS preflight is typically a **separate** OPTIONS request requiring its own gateway policy. |
| `TRACE` | Perform a message loop-back test. | Yes | Yes | Commonly disabled for security reasons; unnecessary for business HMAC APIs. |
| `CONNECT` | Establish a tunnel to a destination. | No | No | Not used for ordinary resource endpoints of an HMAC API. |

**Safe** means the standardized semantics do not request a state change as the primary purpose of the request; it does not mean the request is exempt from authentication/authorization. A `GET` reading sensitive data must still be access-controlled.

**Idempotent** means that when multiple identical requests are sent consecutively, the **intended effect** on the server is equivalent to sending it once. It does not mean the network cannot duplicate requests, responses are always identical, or nonces are unnecessary. HMAC replay protection and business idempotency solve different problems.

### 1.2. Are methods case-sensitive?

Under HTTP semantics, method names are **case-sensitive** tokens. Standard methods are normally uppercase (`GET`, `POST`), so `post` is not automatically the same token as `POST`.

For a new HMAC API, a straightforward policy is:

1. **Accept only the exact uppercase ASCII spelling** of published API methods, e.g., `GET`, `HEAD`, `POST`, `PUT`, `PATCH`, `DELETE`.
2. **Sign the exact accepted method token**, without calling `toUpperCase()` and silently turning an unfamiliar method into another method.
3. Reject unsupported methods at a consistent boundary before the application performs any side effects.

This is a **rule of the illustrative API**, not a claim that every HTTP server in the world supports only uppercase tokens. If a system requires custom methods, it must publish the exact token, semantics, and signing rules for that method.

## 2. Why Must the Method Be Included in the HMAC Signature?

Suppose a client holds a valid shared secret and sends a signed request:

```http
POST /v1/orders/123 HTTP/1.1
X-Client-Id: partner-orders-prod
X-Key-Id: key-2026-11
X-Timestamp: <epoch-seconds>
X-Nonce: <nonce>
X-Signature: <signature>
```

If the HMAC input includes only `/v1/orders/123`, timestamp, and nonce, an intermediary capable of modifying the method could replace `POST` with `DELETE` **without changing any signed field**. An attacker who does not know the secret still has an opportunity to divert the request to another operation **if the API/gateway executes different methods on the same target and does not bind the method by another mechanism**.

If the canonical request includes `POST`, a server verifying a request actually received as `DELETE` will produce **different canonical bytes**, and the signature will not match:

```text
# Data signed by client
POST
/v1/orders/123

# Data received by server after method alteration
DELETE
/v1/orders/123
```

Same secret but different input ⇒ different MAC with overwhelming probability, provided a secure HMAC is used.

**Signing only the method is still not enough:** you must also sign the request target and the body/header fields that affect how the application processes the request. For example, keeping `POST` while changing a `tenant` query parameter or altering `amount` in the body must also be detected per the signing contract.

### 2.1. Which method does HMAC protect: the wire method or the transformed method?

The answer must be **fixed according to the trust boundary**:

- If verification occurs at the **gateway**, the canonical method is the token the gateway actually receives from the client, **before** any middleware rewrites or overrides the method.
- If verification occurs at the **backend**, the gateway must preserve the method per contract; if a transformation occurs, there must be a mechanism to pass the original method over a trusted channel and bind it to the final operation.
- If the application **intentionally** supports method override, the contract must clearly specify whether the transport method, the effective method, or **both** are signed, the order of verification, and the permission required to override.

For new M2M integrations, the simplest and most verifiable approach is to **disallow method overrides on HMAC endpoints** and preserve the method unchanged from signing time through application handling.

## 3. Illustrative Canonical Request Contract Containing Method

There is no single universal canonical request format across all HMAC APIs. Client and server must publish the same version, field order, URI/header/body handling, charset, algorithm, and signature format.

The following `v1` contract has **11 UTF-8 lines**, uses LF (`\n`) as separator, and has **no trailing LF**:

```text
HMAC-SHA256
v1
<fixed-audience>
<client-id>
<key-id>
<http-method>
<raw-path-and-query>
<normalized-content-type>
<base64url-sha256-body>
<unix-timestamp-seconds>
<nonce>
```

Meaning of the fields:

| Line | Field | Illustrative Rule |
| --- | --- | --- |
| 1 | `HMAC-SHA256` | Contract algorithm label; JCA calls `HmacSHA256`. |
| 2 | `v1` | Canonicalization version. |
| 3 | Audience | Stable, trusted target API identifier, e.g., `inventory-api-prod`. |
| 4–5 | Client ID, key ID | Client identifier and server-registered credential; **both are included in the signature**. |
| **6** | **HTTP method** | Uppercase token strictly from the allowlist; sign **the exact accepted string**. |
| 7 | Raw path and query | Preserve percent-encoding, slashes, ordering, and duplicate parameters per contract. |
| 8 | Content-Type | Trim leading/trailing ASCII space/tab; empty string if absent. |
| 9 | Body SHA-256 | Hash of **the exact body bytes**; unpadded Base64URL. |
| 10–11 | Timestamp, nonce | Signed so the server can enforce the time window and detect replay. |

Example `POST` creating or updating inventory:

```http
POST /v1/stock?warehouse=HN-1 HTTP/1.1
Host: inventory.example.test
Content-Type: application/json
X-Client-Id: partner-orders-prod
X-Key-Id: key-2026-11
X-Timestamp: 1795800000
X-Nonce: 9-EdarZXdHuLo3CE_5CAZQ
X-Content-SHA256: <computed-body-hash>
X-Signature: <computed-hmac>

{"sku":"A-100","quantity":12}
```

Corresponding canonical data:

```text
HMAC-SHA256
v1
inventory-api-prod
partner-orders-prod
key-2026-11
POST
/v1/stock?warehouse=HN-1
application/json
<computed-body-hash>
1795800000
9-EdarZXdHuLo3CE_5CAZQ
```

**Values in `<...>` are placeholders**, not hashes/signatures that can be sent directly. The fixed timestamp in the example is illustrative only; production systems must use the current timestamp and a fresh nonce.

### 3.1. Specifying method signing rules

Under the sample contract:

- Accept only `GET`, `HEAD`, `POST`, `PUT`, `PATCH`, and `DELETE`. `OPTIONS` for CORS preflight is handled by a separate HTTP policy; if business `OPTIONS` signing is needed, that method must be added to a controlled contract version.
- Do not use `method.toUpperCase()` to fix incoming requests. If `post` is received, reject it as not in the allowlist rather than treating it as `POST`.
- Do not add whitespace before/after the method; the canonical string uses **the exact** validated token. Reject CR/LF in any canonical field.
- If a client sends `GET` or `HEAD`, the contract **requires an empty request body** and absent `Content-Type` to reduce ambiguity. This is a constraint of the sample application, not a universal rule stating that no HTTP GET can carry content.
- `POST`, `PUT`, `PATCH`, and `DELETE` may carry a body; whether present or not, the body hash must reflect **the exact received bytes**. For an empty body, the unpadded Base64URL SHA-256 hash is `47DEQpj8HBSa-_TImW-5JCeuQeRkm5NMpJWZG3hSuFU`.
- In the illustrative contract, `Content-Encoding` must be either absent or `identity`, avoiding decompression issues that alter body bytes prior to verification.

A client that properly signs `POST` must transmit **that same method**. HTTP software, reverse proxies, or gateways must not alter the method after signature generation without renegotiating the signing/verification boundary.

### 3.2. Method cannot be isolated from URI, headers, and body

HMAC over the method protects the operation name, while the other components protect the target and payload of the operation.

| Signing Only | Risk from Remaining Unprotected Fields |
| --- | --- |
| Method only | URI/query/body/tenant can be altered without the MAC reflecting those changes. |
| URI + body only | Method can be changed if the API treats different methods as different actions. |
| Method + URI but omitting body | POST/PUT/PATCH/DELETE payloads can be modified. |
| Method + URI + body but omitting relevant Content-Type | Payload parsing behavior may be altered in some APIs. |
| Method + URI + body but omitting timestamp/nonce | Signed requests can be replayed for a long time or indefinitely under the key policy. |

The exact scope must derive from **the signing contract and request-handling semantics**, not merely from having code that calls `Mac.doFinal`.

## 4. Generating and Verifying Signatures Containing HTTP Method in Java

The following example uses JDK 17+ and standard APIs only. The program simulates both sides sharing the same secret to observe the effect of changing the method. In production applications, the secret must come from the secret manager/registry for the exact `(clientId, keyId)`; the server must obtain the method and body bytes from the actually received HTTP request.

### 4.1. Complete Java program

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Arrays;
import java.util.Base64;
import java.util.Objects;
import java.util.Set;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacHttpMethodDemo {
    private static final String AUDIENCE = "inventory-api-prod";
    private static final Set<String> ALLOWED_METHODS =
            Set.of("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE");

    private static final Base64.Encoder ENCODER =
            Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder DECODER = Base64.getUrlDecoder();

    private HmacHttpMethodDemo() {}

    record Request(
            String method, String rawTarget, String contentType,
            byte[] body, String clientId, String keyId,
            String timestamp, String nonce) {
        Request {
            body = Objects.requireNonNull(body, "body").clone();
        }

        @Override
        public byte[] body() {
            return body.clone(); // Prevent external mutation of body bytes.
        }
    }

    record SignedHeaders(String bodyHash, String signature) {}

    static String hashBody(byte[] body) throws GeneralSecurityException {
        byte[] digest = MessageDigest
                .getInstance("SHA-256")
                .digest(body);
        return ENCODER.encodeToString(digest);
    }

    static String canonical(Request r, String bodyHash) {
        // Must use exact method, do not silently uppercase.
        if (!ALLOWED_METHODS.contains(r.method())) {
            throw new IllegalArgumentException("Unsupported method");
        }
        if ((r.method().equals("GET") || r.method().equals("HEAD"))
                && r.body().length != 0) {
            throw new IllegalArgumentException("GET/HEAD body not allowed");
        }
        if ((r.method().equals("GET") || r.method().equals("HEAD"))
                && r.contentType() != null && !r.contentType().isEmpty()) {
            throw new IllegalArgumentException("GET/HEAD Content-Type not allowed");
        }
        if (r.rawTarget() == null || !r.rawTarget().startsWith("/")) {
            throw new IllegalArgumentException("Invalid raw target");
        }

        String contentType =
                r.contentType() == null ? "" : trimOws(r.contentType());
        String[] fields = {
                "HMAC-SHA256", "v1", AUDIENCE, r.clientId(), r.keyId(),
                r.method(), r.rawTarget(), contentType, bodyHash,
                r.timestamp(), r.nonce()
        };
        for (String field : fields) {
            if (field == null || field.indexOf('\r') >= 0
                    || field.indexOf('\n') >= 0) {
                throw new IllegalArgumentException("Invalid canonical field");
            }
        }
        return String.join("\n", fields); // No trailing LF.
    }

    static String trimOws(String s) {
        int left = 0;
        int right = s.length();
        while (left < right &&
                (s.charAt(left) == ' ' || s.charAt(left) == '\t')) {
            left++;
        }
        while (right > left &&
                (s.charAt(right - 1) == ' ' || s.charAt(right - 1) == '\t')) {
            right--;
        }
        return s.substring(left, right);
    }

    static byte[] computeMac(byte[] secret, String canonical)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8));
    }

    static SignedHeaders sign(Request r, byte[] secret)
            throws GeneralSecurityException {
        String bodyHash = hashBody(r.body());
        String signature = ENCODER.encodeToString(
                computeMac(secret, canonical(r, bodyHash)));
        return new SignedHeaders(bodyHash, signature);
    }

    static boolean verify(Request received, SignedHeaders headers,
                          byte[] secret)
            throws GeneralSecurityException {
        if (headers == null || headers.bodyHash() == null
                || headers.signature() == null) {
            return false;
        }
        try {
            String bodyHash = hashBody(received.body());
            if (!bodyHash.equals(headers.bodyHash())) {
                return false;
            }
            // 32-byte HMAC-SHA256 -> 43 unpadded Base64URL chars.
            if (!headers.signature().matches("[A-Za-z0-9_-]{43}")) {
                return false;
            }
            byte[] supplied = DECODER.decode(headers.signature());
            if (supplied.length != 32 ||
                    !ENCODER.encodeToString(supplied)
                            .equals(headers.signature())) {
                return false;
            }
            byte[] expected = computeMac(secret, canonical(received, bodyHash));
            return MessageDigest.isEqual(expected, supplied);
        } catch (IllegalArgumentException ex) {
            return false;
        }
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        byte[] secret = new byte[32];
        SecureRandom random = new SecureRandom();
        random.nextBytes(secret);

        byte[] nonce = new byte[16];
        random.nextBytes(nonce);
        byte[] body = "{\"sku\":\"A-100\",\"quantity\":12}"
                .getBytes(StandardCharsets.UTF_8);

        Request originalPost = new Request(
                "POST", "/v1/stock?warehouse=HN-1", "application/json",
                body, "partner-orders-prod", "key-2026-11",
                Long.toString(Instant.now().getEpochSecond()),
                ENCODER.encodeToString(nonce));

        SignedHeaders signed = sign(originalPost, secret);
        System.out.println("Valid POST: " +
                verify(originalPost, signed, secret));

        Request changedToPut = new Request(
                "PUT", originalPost.rawTarget(), originalPost.contentType(),
                originalPost.body(), originalPost.clientId(), originalPost.keyId(),
                originalPost.timestamp(), originalPost.nonce());
        System.out.println("POST changed to PUT accepted: " +
                verify(changedToPut, signed, secret));

        Request lowercase = new Request(
                "post", originalPost.rawTarget(), originalPost.contentType(),
                originalPost.body(), originalPost.clientId(), originalPost.keyId(),
                originalPost.timestamp(), originalPost.nonce());
        System.out.println("Lowercase method accepted: " +
                verify(lowercase, signed, secret));

        Arrays.fill(secret, (byte) 0);
    }
}
```

Expected output:

```text
Valid POST: true
POST changed to PUT accepted: false
Lowercase method accepted: false
```

Generating a random secret at runtime in the example is **only to simulate signing**; do not print secrets or embed them in production source code. `Request` clones the body array to reduce bugs where the body is mutated after signing. In real systems, the HTTP adapter must enforce size limits, check for duplicate headers, and preserve exact body bytes before parsing.

### 4.2. Why does verification still fail with the same secret after changing the method?

`Mac` operates on **the bytes of the canonical string**. `POST` has different UTF-8 bytes from `PUT`; therefore, the canonical request differs on the method line even though URI, body, timestamp, nonce, and secret remain identical. `MessageDigest.isEqual` compares the **MAC bytes** instead of string signature comparisons that are prone to early exit.

Specific points of the verification operation:

- `MessageDigest("SHA-256")` is used to hash the body, **not as a replacement** for `Mac("HmacSHA256")`.
- `SecretKeySpec(secret, "HmacSHA256")` wraps the raw shared secret. If the credential is supplied in Base64URL, it must be **decoded to raw bytes** before constructing `SecretKeySpec`.
- The MAC is encoded in unpadded Base64URL for transport in a header. Encoding does not protect the secret and does not turn the MAC into a different algorithm.
- `verify(...)` currently checks only **the MAC and in-memory canonical rules**, **not full HTTP authentication**: it does not yet check actual timestamp freshness, the nonce store, key/audience state in the registry, or authorization.

## 5. Using the HTTP Method at the Right Boundary Across Gateways and Frameworks

A request may travel through an HTTP client library, CDN/WAF, load balancer, API gateway, reverse proxy, and backend framework. An HMAC signature matches only if the method signed by the client and the method verified by the server are **interpreted the same way**.

### 5.1. HTTP/1.1, HTTP/2, and HTTP/3

- In HTTP/1.1, the method is in the request line.
- In HTTP/2/HTTP/3, the method is normally placed in the `:method` pseudo-header.
- A proxy translating HTTP versions must still preserve the method token and semantics of the signed operation; changing protocol framing is **not** a reason to silently change `POST` into `GET`.

When a backend uses Servlets, `HttpServletRequest.getMethod()` provides the request method received by the container. With Spring MVC, the method may already have passed through filters or gateway processing; you must know clearly **which steps run before the HMAC verification layer**. Do not trust a header such as `X-Original-Method` if external internet clients can inject it themselves.

### 5.2. Method override: a serious source of confusion

Some frameworks support the convention:

```http
POST /v1/orders/123 HTTP/1.1
X-HTTP-Method-Override: DELETE
```

Or a form field `_method=DELETE`. In that case, the method on the wire is `POST`, while the handler may process it as `DELETE`.

If the client signs `POST` and the HMAC filter verifies `POST`, but downstream middleware turns it into `DELETE`, **the final operation is no longer the operation the designer assumed was bound by the signed method**. HMAC does not by itself prevent an internal application component from altering semantics after verification.

For M2M APIs, you should **disable method override** or reject override headers/parameters at the edge for HMAC-protected endpoints. If supporting it is mandatory, the contract must transparently require signing **both the transport method and the effective method**; verification must occur at a trusted boundary before the override takes effect, and authorization must check the final **effective action**.

### 5.3. Route mapping must not alter method semantics

Frameworks may share handler logic for GET and HEAD, or route both POST and PUT to one controller. That does not make the two methods equivalent from a security standpoint.

A request signed as `HEAD` must verify as `HEAD` even if the backing handler calls shared GET read logic. Access policies must still apply to the resource. Similarly, if POST and PUT enter the same handler, the authorized action must accurately reflect **the actual operation semantics** of the method and resource.

### 5.4. Proxy URI rewrites can break signatures even when the method stays unchanged

The method does not change, yet the gateway rewrites:

```text
Client signs:     POST /public/v1/stock?warehouse=HN-1
Backend receives: POST /internal/stock?warehouse=HN-1
```

The signature still fails if the backend computes HMAC over the rewritten raw target. Common solutions are to **verify at the gateway before rewriting**, or pass the original data over a trusted channel while ensuring clients cannot spoof internal fields. If the gateway verifies and forwards a principal, the backend must trust that identity only over a protected channel and must authorize the **final operation**.

Do not "fix" this by removing method or URI from the canonical request; clearly choose the signing/verification boundary and protect permitted transformations.

## 6. Retries, Redirects, and Method: Can a Signature Be Reused?

HTTP clients may automatically retry on connection loss or automatically follow redirects. This is where method and signature require careful handling.

### 6.1. Retrying with the same method

A request retried with **the exact same signed method, URI, body, and headers** may still have a valid MAC. However, if it uses the same timestamp and nonce, the **nonce store** must reject a request that was already accepted. If clients are expected to retry after losing a response, the application must design this explicitly:

- The client may generate a **fresh timestamp/nonce and a new signature**, but a POST operation could still happen twice.
- A business-layer **idempotency key**, bound to client, request, and resource, prevents duplicate processing on intentional retries.
- Define how prior results or in-progress status are returned; never disable nonce checks to "allow retries."

`PUT` and `DELETE` are idempotent per standard semantics, yet still require HMAC and replay protection. Idempotency is not proof that an old request may be accepted indefinitely.

### 6.2. Redirects can change the method

Different redirects have different rules and client behaviors:

| Redirect Code | Notable Method Effect |
| --- | --- |
| `303 See Other` | Clients normally switch to **GET** to fetch another resource after the initial request. |
| `307 Temporary Redirect` | Preserves method and body on automatic forwarding per status code semantics. |
| `308 Permanent Redirect` | Preserves method and body on automatic forwarding per status code semantics. |
| `301` / `302` | Historical implementations may cause some clients to switch `POST` to `GET`; inspect actual library behavior. |

A redirect to a new URI changes **at least the raw target**, and sometimes changes the **method** as well. Therefore the client must construct a **new canonical request and re-sign** with an appropriate timestamp/nonce. Do not automatically forward signatures or shared secrets to hosts/services outside the issued audience. A practical option for signed M2M traffic is to **disable automatic redirect following** or allow only registered destinations, then re-sign the request for the actual target and method.

## 7. Verifying Method Within the Authentication and Authorization Flow

A complete HMAC request authentication system does not stop at verifying that the method was signed. The server-side flow should make clear:

```mermaid
flowchart TD
    A["Receive HTTP request"] --> B["Limit request, read actual method"]
    B --> C{"Method in allowlist and valid syntax?"}
    C -- No --> X["Reject per API policy"]
    C -- Yes --> D["Read clientId, keyId, timestamp, nonce"]
    D --> E["Look up credential by client + key, check audience and validity"]
    E --> F["Compute body hash and canonical request containing method"]
    F --> G{"MAC matches registered shared secret?"}
    G -- No --> Y["401: authentication failed"]
    G -- Yes --> H{"Timestamp within window, nonce unused?"}
    H -- No --> Y
    H -- Yes --> I["Atomically claim nonce in shared store"]
    I --> J["Create authenticated client principal from registry"]
    J --> K{"Client permitted to perform action on resource and tenant?"}
    K -- No --> Z["403: authorization failed"]
    K -- Yes --> L["Execute exact verified HTTP operation"]
```

An implementation may check the timestamp **before** computing the MAC to save cost, but only after MAC verification may the client-declared timestamp be trusted as a protected component. Nonces should be claimed only after the MAC is valid, preventing forged requests from occupying the nonce namespace.

### 7.1. Authorization by method and actual resource

For example, the registry grants `partner-orders-prod` scope `stock:read` but **not** `stock:update`.

| Request | MAC | Client Permissions | Outcome |
| --- | --- | --- | --- |
| `GET /v1/stock/A-100` | Valid, fresh nonce | Has `stock:read` for right tenant | Allowed to read when other conditions pass. |
| `PUT /v1/stock/A-100` | Valid, fresh nonce | Lacks `stock:update` | **403 Forbidden**. |
| Signed `POST /v1/stock`, altered to `PUT` | Invalid MAC | Authorization not evaluated | **401 Unauthorized** per sample policy. |
| `DELETE /v1/stock/A-100` | Valid, fresh nonce | Lacks `stock:delete` | **403 Forbidden**. |

**Authentication** answers whether the request carries valid proof from a client holding the issued secret. **Authorization** answers whether the authenticated client is allowed to perform the action corresponding to the specific method, URI, tenant, and resource. A valid MAC does not prove that a `userId` in the body is an authenticated end user.

### 7.2. What if the method is signed, but the credential is expired?

The server must look up the exact credential by `(clientId, keyId)`. During **key rotation**, both old and new keys may verify during a bounded transition period, but once the old key is revoked, any request using that key must be rejected even if the HMAC mathematically matches. The method is part of the canonical request, whereas **key validity policy** belongs to the registry/secret manager.

Sign `clientId`, `keyId`, audience, timestamp, and nonce as well; avoid reading scopes/roles directly from client-declared headers.

## 8. Method and Replay Protection Are Not the Same Mechanism

HMAC protects the method against **post-signing modification**. If an attacker simply replays **the exact signed POST request**, the method is still POST, so canonical bytes and MAC may still match. Therefore you need:

1. Signed timestamp: for example, accept skew within a **±300-second** window against a synchronized server clock.
2. Signed nonce: generated via CSPRNG, at least 128 bits of randomness, single-use within the credential/audience scope.
3. Shared nonce store across instances with an **atomic put-if-absent** operation (such as Redis `SET key value NX EX 610`), **failing closed** when replay protection cannot be guaranteed.
4. Nonce TTL long enough to cover the period a request can still be replayed; with a ±300-second margin, a TTL around **610 seconds from claim time** is an example with buffer.
5. Dedicated retry/idempotency policy for the business effects of POST/PUT/PATCH/DELETE.

Do not use safe/idempotent methods as an excuse to drop timestamp/nonce arbitrarily. Even though GET is not supposed to modify the requested resource, replaying a GET on a sensitive API can still repeat queries, generate load, or trigger infrastructure side effects.

## 9. Common Mistakes When Signing HTTP Methods

| Mistake | Symptom | Fix |
| --- | --- | --- |
| Omitting method from canonical request | Signature may still match after changing POST to PUT/DELETE. | Sign the method in the contract; server reconstructs from the actual received method. |
| Uppercasing every token automatically | `post` is silently processed as POST even though HTTP tokens are case-sensitive. | Allowlist exact names, reject invalid input. |
| Uncontrolled `X-HTTP-Method-Override` | Signed as POST, but handler executes DELETE. | Disable overrides or sign/bind the effective method under an explicit contract. |
| Verifying too late after proxy rewrites | Raw target/method at backend no longer matches what client signed. | Choose a trust boundary, verify before rewrites, or preserve trusted original data. |
| HEAD converted to GET by framework before verifier | HEAD signature mismatches or is assigned the wrong action. | Preserve the original method through the verification layer; authorize the real operation. |
| Client follows redirect automatically without re-signing | MAC fails at new URI/method, or is sent to another audience. | Control redirects, re-sign for the final request, and restrict audience. |
| Signing only method/URI, omitting body hash | POST/PUT/PATCH payload can be altered. | Sign the digest of exact body bytes and relevant headers. |
| Using GET for data-mutating operations | Crawlers, caches, prefetches, or clients may trigger unintended side effects. | Respect semantics; choose the proper method and endpoint for the operation. |
| Treating idempotency as replay protection | Old requests can still be accepted multiple times. | Use signed timestamp/nonce and an atomic nonce store. |
| Skipping authorization because MAC is valid | Client can invoke methods across unauthorized scopes/tenants. | Map method + resource to an action and enforce authorization independently. |
| Inconsistent raw target between HTTP/1.1 and HTTP/2 | Method matches, but canonical differs due to gateway conversion. | Test protocol translation, raw path/query, and headers at the verification point. |

Another operational mistake is logging the entire canonical request for diagnostics. The canonical string typically contains the URI/query, identifiers, and potentially sensitive data under some contracts. Store only sanitized diagnostics with restricted access; never log shared secrets.

## 10. Test Matrix for HTTP Methods in HMAC

Tests must run through the **real path** from client → gateway → application, checking both the MAC outcome and the **action** the application ultimately executes.

| Test Scenario | Expectation |
| --- | --- |
| Sign POST, server receives POST; URI/body/headers/secret valid | MAC valid; passes authentication if timestamp/nonce/key are valid. |
| Sign POST, change to PUT before verifier | MAC invalid; PUT is not executed. |
| Sign POST, change to DELETE before verifier | MAC invalid; DELETE is not executed. |
| Sign POST, change to `post` | Method rejected by exact allowlist. |
| Sign GET, server receives HEAD | MAC invalid because method differs, even if controller is shared. |
| GET/HEAD carrying a request body under the sample contract | Rejected by the sample API's empty-body constraint. |
| Sign DELETE with empty body, change resource URI | MAC invalid because raw target changed. |
| Sign POST, client follows 303 to GET keeping old signature | MAC invalid; must re-sign new request if redirect is allowed. |
| Sign POST, proxy switches to PUT via method override | Reject override or enforce signed-method rules; never silently run another action. |
| Sign POST, gateway rewrites path only while keeping method | Must verify before rewrite or use a trusted original raw target. |
| Sign POST, JSON body re-serialized by middleware | Body hash/MAC no longer matches. |
| Sign valid request then replay with same nonce | Only the first nonce claim succeeds. |
| Two identical requests hit two instances | Shared nonce store allows at most one request to claim. |
| Valid MAC, but scope disallows the method/action | Authentication succeeds, authorization returns 403. |
| Valid MAC, but key ID has been revoked | Authentication rejects per key-rotation policy. |
| Unsigned CORS preflight OPTIONS | Handled by separate CORS policy; do not treat preflight as an authenticated business request. |

Prepare multi-SDK **test vectors** containing: method, raw URI/path+query, Content-Type, exact body bytes, audience, client ID, key ID, timestamp, nonce, canonical string, body hash, and expected MAC. Every SDK must yield identical results for the same secret bytes and inputs. You can create two vectors differing only on the `POST`/`PUT` line to confirm the signature changes.

## 11. Hands-on Exercise

Build a Java client and a mock server for `/v1/stock` using HMAC-SHA256:

1. **Declare an allowlist** of `GET`, `HEAD`, `POST`, `PUT`, `PATCH`, `DELETE`. Block lowercase methods and disable method overrides.
2. **Build canonical request `v1`** with method before raw target, along with audience, client ID, key ID, Content-Type, body hash, timestamp, and nonce.
3. Use `Mac.getInstance("HmacSHA256")`, `SecretKeySpec`, and UTF-8 to sign. On the server, read the method from the actually received request, rebuild the canonical string, and compare the MAC byte-for-byte.
4. Sign a valid POST, then change it to PUT/DELETE/GET/HEAD while **keeping the signature**. Record the results; all method-tampered variants must be rejected.
5. Attach a gateway or middleware capable of method override and route rewriting. Identify filter order, verification point, original method, executed handler method, and how authorization is applied.
6. Create a new POST request with a fresh nonce but the same business data to test idempotency. Try sending **the exact old request** to verify the nonce store blocks replay. Do not confuse the two results.
7. Grant a client scope `stock:read` without `stock:update`. Sign a completely valid PUT, confirming authentication succeeds and authorization returns **403**.
8. Issue a new key ID during a rotation window; verify the same method/URI verifies under the new key, while a revoked key is rejected.

**Self-assessment questions:** Why might `POST` and `PUT` on the same URI require different permissions? Why can converting `post` to `POST` before signing/verifying introduce ambiguity? When a gateway changes the method after HMAC verification, what else must be bound to avoid executing the wrong action? Why does an idempotent GET still need replay protection under HMAC policy? After a 303 redirect, can an old POST signature be used for the new GET? If the MAC is valid but the client lacks resource-deletion scope, which layer must reject it?

## 12. References

- **RFC 9110 — HTTP Semantics:** method token definitions, case-sensitivity, semantics of GET, HEAD, POST, PUT, DELETE, OPTIONS, TRACE, CONNECT; safe and idempotent; redirects.
- **RFC 5789 — PATCH Method for HTTP:** semantics of PATCH and notes on idempotency.
- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication:** MAC construction using a secret key and a hash function.
- **Java SE API — `javax.crypto.Mac` and `javax.crypto.spec.SecretKeySpec`:** APIs for generating and verifying HMAC-SHA256.
- **RFC 4648 — Base Encodings:** Base64URL representation of body hash and MAC.
- **RFC 9113 / RFC 9114:** HTTP/2 and HTTP/3, including request representation with the `:method` pseudo-header.

**The HTTP method is part of the requested action**, so HMAC request authentication must bind the method into the signed bytes and verify against the same method the system uses to process the request. Only when method, URI, headers, body, timestamp/nonce, and secret are all consistent across client–gateway–server does the signature carry authentication meaning; permission to perform the action on the resource must still be checked separately.
