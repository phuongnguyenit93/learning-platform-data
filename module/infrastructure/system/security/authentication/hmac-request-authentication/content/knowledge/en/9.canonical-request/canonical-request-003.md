# Canonical Method: Binding the HTTP Method to the HMAC Signature

In HMAC HTTP request authentication, the **canonical method** is the representation defined by the signing contract for **the HTTP method that the server will actually process**. When a client signs `POST /v1/orders`, the signature must bind both `POST` and the target `/v1/orders`. If the server only signs the body or URI, a request could be switched to a different action without detection by the verifier.

This lesson belongs to the **Canonical request** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module focuses on designing HTTP authentication using a **shared secret** and a canonical string containing the method, URI, headers, and body per contract; verifying signatures, preventing replay with timestamps/nonces, managing key rotation, testing through proxies/gateways, and separating authentication from authorization. This lesson focuses on **selecting, normalizing per contract, and verifying the HTTP method**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why the HTTP method must appear in the canonical request and its impact on action integrity.
2. Distinguish between the **received method token**, the **canonical method**, and the **effective method executed by the router/backend**, including across reverse proxies or method-override middleware.
3. Apply explicit method policies: case sensitivity, allowlisting, handling invalid methods, and exact byte-signing rules.
4. Build and verify HMAC-SHA256 in Java 17 so that changing `POST` to `PUT` causes the old signature to fail.
5. Design integration tests across HTTP/1.1, HTTP/2, gateways, and middleware; combining checks for timestamp/nonce, key rotation, and authorization.

## 2. The HTTP Method Is Part of Request Meaning

An HTTP request carries a method that defines the **intended action** on the specified resource:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"sku":"BK-42","quantity":2}
```

In this example:

| Component | Value | Role in HMAC authentication |
| --- | --- | --- |
| Method | `POST` | Binds the signature to the create/submit action per API contract. |
| Request target | `/v1/orders` | Binds the signature to the target resource. |
| Signed header | `Content-Type: application/json` | Binds how the body is interpreted. |
| Body | Request JSON bytes | Binds the payload content, typically via SHA-256 of the raw body. |
| Timestamp and nonce | Client-generated headers | Prevents reuse of valid requests when signed and verified per policy. |

Imagine a verifier that only computes `HMAC(secret, SHA256(body))`. Someone keeps the body and signature unchanged and alters the request line to:

```http
PUT /v1/orders/42 HTTP/1.1
```

If the method and URI are **not signed**, the cryptographic layer cannot detect that the request switched to updating order 42. Whether the backend accepts that switch depends on the API, yet the signature design omitted information that determines the action. Hence, in request authentication protocols, **method and request target must usually be bound under the same MAC**.

### Common Methods and Their Properties

| Method | Standard HTTP semantics | Contract design notes |
| --- | --- | --- |
| `GET` | Retrieve a resource representation; defined as a safe method. | Do not infer "no need to sign" because query, path, and read access remain sensitive. |
| `HEAD` | Same as GET without response content; safe. | Do not automatically equate `HEAD` with `GET` in the signature. |
| `POST` | Process data according to target resource semantics. | Often used to create/trigger actions; sign method, target, and body. |
| `PUT` | Create/replace target resource state with enclosed representation; HTTP-idempotent. | Never allow a `POST` signature to stand in for `PUT`. |
| `PATCH` | Apply partial modifications per a patch document. | Requires an explicit contract for media type and body. |
| `DELETE` | Request deletion of the target resource association; HTTP-idempotent. | Idempotent does not mean everyone is authorized to delete. |
| `OPTIONS` | Query communication options; involved in browser CORS preflight. | If the HMAC API does not support this method, define gateway handling explicitly. |

"Safe" or "idempotent" in HTTP describes the **expected semantics of a method**; it does not imply access permission, eliminate the need for authentication, or automatically remove replay protection requirements. Business operations with side effects require dedicated controls.

## 3. Method Is a Case-Sensitive Token

Under HTTP semantics, **method tokens are case-sensitive**. Standard methods are conventionally written in uppercase: `GET`, `POST`, `PUT`, `PATCH`, `DELETE`. In a signing protocol, the safest and easiest-to-test choice is to **accept only exact uppercase tokens from an allowlist**.

| Received method | Handling in illustrative V1 contract | Reason |
| --- | --- | --- |
| `POST` | Accepted if endpoint allows it. | Exact byte token specified. |
| `PUT` | Accepted if endpoint allows it. | Standard token, distinct from `POST`. |
| `PATCH` | Accepted if endpoint allows it. | Standard token, only if API genuinely supports it. |
| `post` | **Rejected**. | Do not auto-correct to `POST`; tokens are not identical. |
| `Post` | **Rejected**. | Do not apply `equalsIgnoreCase` or `toUpperCase` to legitimize it. |
| `POST ` | **Rejected** if extra whitespace appears in the provided method value. | Method tokens contain no whitespace; adapter must parse HTTP framing strictly. |
| `GET`, `DELETE`, `TRACE`, `CONNECT` | Rejected on a V1 API accepting only JSON state-changing operations. | Not in the illustrative API allowlist; other APIs may define different policies. |
| Unknown extension method | Rejected unless contract explicitly states token and semantics. | Prevent any layer from implicitly mapping it to an allowed method. |

**Why not use `method.toUpperCase()`?** It turns `post` into `POST` in the signing string, while another server, proxy, or router may treat the two tokens as different methods. Consequently, the verifier and handler can disagree on what the client actually requested. `toUpperCase(Locale.ROOT)` avoids locale bugs, yet **still fails to solve the semantic mismatch**. For a strict V1 contract, check exact `equals("POST")` before constructing the canonical string.

When an API intentionally supports a valid extension method, publish the **exact token**, how the gateway forwards it, and corresponding test vectors. Do not assume all HTTP requests must have uppercase methods; that is a **design choice of the V1 contract**.

## 4. Distinguishing Three Places the HTTP Method Can Appear

In a multi-tier system, separate:

1. **Wire method**: the token the client actually sends at the trusted HTTP ingress; HTTP/1.1 places it in the request line, HTTP/2/HTTP/3 use the `:method` pseudo-header.
2. **Canonical method**: the token chosen per the signing contract; in V1, this is **precisely** the wire token from the allowlist, with no case changes or method substitution.
3. **Effective method**: the method that routing/handlers/business logic **actually execute**, which may be altered by proxy rewrites or method-override middleware.

These three values must remain semantically consistent under policy. If the gateway verifies a signature for `POST` while downstream middleware turns the request into `DELETE`, one action was signed and another executed.

```mermaid
sequenceDiagram
    participant C as HMAC Client
    participant G as Edge / HMAC Gateway
    participant P as Proxy or Middleware
    participant B as Backend
    C->>G: POST /v1/orders + keyId, nonce, timestamp, signature
    G->>G: Canonical method = POST
    G->>G: Verify HMAC over POST and URI
    G->>P: Forward request with authenticated identity
    P->>B: Executed method must match verified POST
    B->>B: Authorize by principal, method, and resource
```

### Mechanisms Requiring Control

- **HTTP method override headers** such as `X-HTTP-Method-Override`: some frameworks accept `POST` and dispatch `PUT` or `DELETE` based on the header. Without an explicitly signed override protocol, disable or strip this mechanism for HMAC APIs.
- **Form field overrides** such as `_method`: form-processing middleware can change the method seen by the router. Verify the ordering of authentication middleware, body parsers, and routers; prevent method changes after signature verification.
- **Reverse proxy / API gateway**: may be configured to translate methods or handle preflight; verify at the right boundary and preserve the effective method, or design an explicit contract for controlled translation.
- **HTTP/1.1 to HTTP/2/HTTP/3**: protocol versions represent the method differently. Never infer the method from a route name, controller annotation, or client-supplied header when a trusted HTTP parser or pseudo-header is available.

If a legacy workflow forces method translation, design a protocol that **signs both the original method and intended method**, enforces the exact translation policy on the server, and assigns a distinct contract version. Never silently "normalize" or accept overrides outside the signed data.

## 5. A Concrete Canonical Method Signing Contract

Suppose the ordering API `orders-api-prod` defines contract **HMAC-SHA256-V1** for JSON `POST`, `PUT`, and `PATCH` operations. Canonical lines are joined by LF (`\n`), UTF-8 encoded, with **no trailing LF**:

| Order | Component | Rule |
| --- | --- | --- |
| 1 | Signature version | Exact string `HMAC-SHA256-V1`. |
| 2 | Audience | Exact string `orders-api-prod` to bind API/environment. |
| 3 | **Canonical method** | Exact `POST`, `PUT`, or `PATCH` matching the received and allowed HTTP method; no trimming or case folding. |
| 4 | Request target | Raw origin-form path + `?rawQuery` if present, preserving order and percent-encoding. |
| 5 | Content type | `content-type:application/json`; header must appear exactly once with that exact value. |
| 6 | Key ID | `x-key-id:<id>`, used to look up exactly one active secret. |
| 7 | Timestamp | `x-timestamp:<UTC timestamp>`, must be signed. |
| 8 | Nonce | `x-nonce:<random nonce>`, must be signed. |
| 9 | Body digest | `sha256:<lowercase hex of SHA-256(raw body bytes)>`. |

Request sent by the client:

```http
POST /v1/orders?channel=partner HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a-202611
X-Timestamp: 2026-11-28T02:00:00Z
X-Nonce: u3vlOYs0rAS65M6h0y8ClQ
X-Signature: v1=<BASE64_FULL_HMAC_SHA256>

{"sku":"BK-42","quantity":2}
```

The V1 canonical string is:

```text
HMAC-SHA256-V1
orders-api-prod
POST
/v1/orders?channel=partner
content-type:application/json
x-key-id:partner-a-202611
x-timestamp:2026-11-28T02:00:00Z
x-nonce:u3vlOYs0rAS65M6h0y8ClQ
sha256:<LOWERCASE_HEX_SHA256_OF_RAW_BODY>
```

The two strings in `<...>` are illustrative placeholders; they must be replaced with the actual digest/signature computed by the program. The client retrieves the shared secret `K` for the key ID, constructs the exact canonical bytes `C`, and computes:

\[
\text{signatureBytes}=\operatorname{HMAC\mbox{-}SHA256}(K,\operatorname{UTF8}(C))
\]

Protocol V1 encodes all 32 HMAC bytes in **standard padded Base64** with the `v1=` prefix. The server retrieves the secret by `X-Key-Id`, **reconstructs the canonical string from the actually received request**, computes the HMAC, and compares bytes safely. Never send the shared secret in the HTTP request.

### Why Does Changing the Method Invalidate the Old Signature?

With the same key, URI, headers, timestamp, nonce, and body:

```text
HMAC-SHA256-V1
orders-api-prod
POST
/v1/orders?channel=partner
...
```

and:

```text
HMAC-SHA256-V1
orders-api-prod
PUT
/v1/orders?channel=partner
...
```

are two messages with **different bytes**, so they almost certainly yield different HMACs. An attacker cannot simply change `POST` to `PUT` while keeping the old signature, provided the verifier signs the actually executed method and the secret has not leaked.

Likewise, altering the raw query, signed headers, timestamp, nonce, or raw body changes the canonical bytes. If a sensitive element is omitted from the signing contract, HMAC does **not** protect it merely by having a 256-bit tag.

## 6. Java 17: Canonical Method and HMAC-SHA256

The following example demonstrates a signing/verification core with an explicit method policy:

- Allow only exact `POST`, `PUT`, `PATCH`; never alter casing.
- Receive the raw request target provided by a **trusted HTTP adapter**; check basic origin-form syntax.
- Preserve the method verbatim in the canonical string; compute SHA-256 over the exact received body bytes.
- Use the shared secret looked up for `keyId` to compute a **full 32-byte HMAC-SHA256** and compare tags byte-for-byte.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class CanonicalMethodHmacV1 {
    private static final String AUDIENCE = "orders-api-prod";
    private static final String ALGORITHM = "HmacSHA256";
    private static final String PREFIX = "v1=";

    private CanonicalMethodHmacV1() {}

    // HTTP method is a case-sensitive token. Do not use toUpperCase().
    public static String canonicalMethod(String actualMethod) {
        if ("POST".equals(actualMethod)
                || "PUT".equals(actualMethod)
                || "PATCH".equals(actualMethod)) {
            return actualMethod;
        }
        throw new IllegalArgumentException("HTTP method not allowed");
    }

    public record RequestToSign(
            String actualMethod, String rawTarget, String contentType,
            String keyId, String timestamp, String nonce, byte[] rawBody) {}

    private static void validateTarget(String rawTarget) {
        if (rawTarget == null || rawTarget.length() > 4096
                || !rawTarget.startsWith("/") || rawTarget.startsWith("//")) {
            throw new IllegalArgumentException("Invalid request target");
        }
        for (int i = 0; i < rawTarget.length(); i++) {
            char c = rawTarget.charAt(i);
            if (c < 0x21 || c > 0x7e || c == '#' || c == '\\') {
                throw new IllegalArgumentException("Invalid target character");
            }
            if (c == '%') {
                if (i + 2 >= rawTarget.length()
                        || Character.digit(rawTarget.charAt(i + 1), 16) < 0
                        || Character.digit(rawTarget.charAt(i + 2), 16) < 0) {
                    throw new IllegalArgumentException("Invalid percent escape");
                }
                i += 2;
            }
        }
    }

    public static byte[] canonicalBytes(RequestToSign req)
            throws GeneralSecurityException {
        if (req == null) {
            throw new IllegalArgumentException("Missing request");
        }
        String method = canonicalMethod(req.actualMethod());
        validateTarget(req.rawTarget());

        if (!"application/json".equals(req.contentType())
                || req.keyId() == null
                || !req.keyId().matches("[A-Za-z0-9_-]{1,80}")
                || req.timestamp() == null
                || !req.timestamp().matches(
                        "[0-9]{4}-[0-9]{2}-[0-9]{2}T"
                        + "[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
                || req.nonce() == null
                || !req.nonce().matches("[A-Za-z0-9_-]{22,128}")
                || req.rawBody() == null) {
            throw new IllegalArgumentException("Invalid signed fields");
        }

        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(req.rawBody());
        String bodyHash = HexFormat.of().formatHex(digest);

        String canonical = String.join("\n",
                "HMAC-SHA256-V1",
                AUDIENCE,
                method,
                req.rawTarget(),
                "content-type:application/json",
                "x-key-id:" + req.keyId(),
                "x-timestamp:" + req.timestamp(),
                "x-nonce:" + req.nonce(),
                "sha256:" + bodyHash);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmac(byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        // Example requires production secrets to be at least 32 random bytes.
        if (secret == null || secret.length < 32) {
            throw new IllegalArgumentException("Invalid credential");
        }
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(secret, ALGORITHM));
        return mac.doFinal(canonical);
    }

    public static String sign(byte[] secret, RequestToSign request)
            throws GeneralSecurityException {
        return PREFIX + Base64.getEncoder()
                .encodeToString(hmac(secret, canonicalBytes(request)));
    }

    // Server must build RequestToSign from the actually received HTTP request.
    // Credential registry, timestamp, nonce, and authorization are handled separately.
    public static boolean verify(
            byte[] activeSecret, RequestToSign receivedRequest,
            String signatureHeader) throws GeneralSecurityException {
        if (signatureHeader == null
                || !signatureHeader.startsWith(PREFIX)) {
            return false;
        }
        String encoded = signatureHeader.substring(PREFIX.length());
        byte[] supplied;
        try {
            supplied = Base64.getDecoder().decode(encoded);
        } catch (IllegalArgumentException ex) {
            return false;
        }
        if (supplied.length != 32
                || !Base64.getEncoder().encodeToString(supplied)
                         .equals(encoded)) {
            return false;
        }
        byte[] expected = hmac(activeSecret, canonicalBytes(receivedRequest));
        return MessageDigest.isEqual(expected, supplied);
    }

    public static void main(String[] args) throws Exception {
        // Test key data, not a production secret.
        byte[] testSecret = new byte[32];
        java.util.Arrays.fill(testSecret, (byte) 0x5a);
        byte[] body = "{\"sku\":\"BK-42\",\"quantity\":2}"
                .getBytes(StandardCharsets.UTF_8);

        RequestToSign post = new RequestToSign(
                "POST", "/v1/orders?channel=partner", "application/json",
                "partner-a-202611", "2026-11-28T02:00:00Z",
                "u3vlOYs0rAS65M6h0y8ClQ", body);
        String signature = sign(testSecret, post);
        if (!verify(testSecret, post, signature)) {
            throw new AssertionError("Valid POST was rejected");
        }

        RequestToSign put = new RequestToSign(
                "PUT", post.rawTarget(), post.contentType(), post.keyId(),
                post.timestamp(), post.nonce(), post.rawBody());
        if (verify(testSecret, put, signature)) {
            throw new AssertionError("POST signature accepted for PUT");
        }

        try {
            canonicalMethod("post");
            throw new AssertionError("Lowercase method was accepted");
        } catch (IllegalArgumentException expected) {
            // Matches policy: do not convert "post" to "POST".
        }
        System.out.println("Canonical-method HMAC checks passed.");
    }
}
```

**Scope boundary of this example:** This is the canonical-byte and HMAC core, **not a complete HTTP filter**. The HTTP adapter must guarantee the method is the actual parser-received token, `Content-Type` has exactly one valid value, the URI matches the verification point, and the raw body is preserved intact. The function above only checks the **syntax** of timestamp/nonce, not server clock or nonce store; nor does it decide whether a specific endpoint permits `PATCH`. Routing and authorization must ensure the post-authentication method matches the method the application executes.

Never feed `X-HTTP-Method-Override`, `X-Original-Method`, or an externally supplied header into `actualMethod` to "recover" the method unless a trusted proxy generated and protected that information under a tested contract.

## 7. Integrating with Servlets, Frameworks, and Gateways

In a Java application, reading the method often looks deceptively simple:

```java
// jakarta.servlet.http.HttpServletRequest request
String methodFromContainer = request.getMethod();
String canonical = CanonicalMethodHmacV1.canonicalMethod(
        methodFromContainer);
```

However, `getMethod()` reflects what the **servlet container represents** at that point. If middleware changes the method before the authentication filter runs, the value may no longer be the method sent by the client at the edge. Inspect the actual order of filters, handlers, and proxies, and establish which layer is allowed to modify the method.

In Spring MVC, certain configurations or middleware support changing the method from form data or headers. When using HMAC client authentication:

- Prefer **disabling method override** if the endpoint does not need it.
- If override is a mandatory business requirement, define a signing contract covering both the original and effective methods, and ensure the verifier and router use the **exact same result**.
- Never rely solely on the method in `@RequestMapping` or controller names to build the canonical string; that is a resolved route detail that may differ from the client-sent token.
- Never pass authenticated identity in a header to the backend if external clients can spoof that header. The gateway must strip forged input and forward the principal over a trusted internal connection.

### HTTP/2 and HTTP/3

In HTTP/2 and HTTP/3, the `:method` pseudo-header represents the HTTP method of a normal request. If a gateway translates HTTP/2 to HTTP/1.1 toward the backend, the verified method must preserve the exact **token and meaning**, including for requests outside the allowlist. Never silently convert `HEAD` to `GET` or `post` to `POST` just to make a signature match. The V1 contract in this lesson rejects non-allowlisted methods at ingress.

### CORS Policy and Health Checks

Browsers may send `OPTIONS` preflight requests before real requests; load balancers may run `GET` health checks. Public/health/CORS paths can be separated from HMAC-protected business endpoints by routing policy, provided they are explicitly defined. Never let an `OPTIONS` or `GET` exception bypass authentication and then be rewritten by middleware into `POST`/`DELETE` on the same writable endpoint.

## 8. Verifying HMAC with the Right Method Still Requires Other Controls

HMAC verifies the signed bytes. For a request to be accepted, the system must still:

1. **Look up credential:** `X-Key-Id` is only an identity claim; the server looks up the ACTIVE secret for the client, audience, and environment. Never try all secrets when a tag fails.
2. **Build canonical request:** the server uses the **actually received method**, raw target, signed headers, timestamp, nonce, and **server-computed body digest**, preserving UTF-8, LF, and ordering rules.
3. **Compare MAC safely:** HMAC-SHA256 produces a 32-byte raw tag; the `v1=Base64` header is decoded, checked for 32 bytes, and compared using `MessageDigest.isEqual`.
4. **Block replay:** the signed timestamp must be within the window and the signed nonce must be fresh. Claim `(keyId, nonce)` atomically in a store shared across all instances **after** verifying the signature and **before** executing business logic.
5. **Authorize:** the authenticated `clientId` principal must also have permission for that **method + resource**; a signed method does not grant authorization.

**Note on nonce lifetime:** with a ±5-minute timestamp window, a request timestamped 5 minutes in the future can remain valid for up to roughly 10 minutes from earliest receipt. The nonce must be retained until after `timestamp + window` plus a safety margin; retaining it for only 5 minutes from receipt can reopen a replay window.

**Retries and idempotency:** retrying a valid `POST` after a network failure requires a new timestamp/nonce and a new signature. However, HMAC and nonces do not guarantee against creating duplicate orders; the backend still needs an `Idempotency-Key` or business deduplication bound to the client, target, and content.

## 9. Key Rotation Does Not Change the Canonical Method Definition

During key rotation, a client may hold two `keyId` values during an overlap period:

| Credential | Secret | Client principal | Signing contract |
| --- | --- | --- | --- |
| `partner-a-202611` | Secret A | `partner-a` | `HMAC-SHA256-V1`, exact method. |
| `partner-a-202702` | Secret B | `partner-a` | `HMAC-SHA256-V1`, exact method. |
| `partner-a-202608` | Revoked | `partner-a` | Must not be used to verify new requests. |

The server selects **exactly one secret** based on key ID and registry status. Rotating keys does not permit clients to change how the method is written or justify fallbacks like "if V1 signature fails, try uppercase method." To change the **canonicalization contract**, create a **new protocol version** with clear test vectors and migration timeline.

Never share one secret across multiple clients or environments and rely on the method to tell them apart. Canonical method only binds the **action**; trusted audience/host, key ID, URI, and scopes must still be protected by policy.

## 10. Method Authentication Differs from Method Authorization

Suppose a client with a valid credential properly signs:

```http
PATCH /v1/orders/42 HTTP/1.1
Content-Type: application/json
```

The server verifies the HMAC over method `PATCH` and target `/v1/orders/42`. That answers: **was the request signed using the secret belonging to the registered client, and are the signed bytes intact?**

Subsequent checks are still required:

| Check | Question | Example outcome |
| --- | --- | --- |
| **Authentication** | Is `partner-a`'s signature valid for `PATCH /v1/orders/42`? | Yes, if HMAC, key, timestamp, and nonce are all valid. |
| **Authorization** | Does `partner-a` have `orders:update` permission on order 42 in this tenant? | Possibly **no** → deny with `403`. |
| **Business validation** | Can order 42 be modified in its current state? | A delivered order may be immutable → reject per business rules. |

Typically, invalid signatures or credentials are authentication failures (`401`), whereas authenticated requests lacking permissions are authorization failures (`403`). Never treat an unverified `X-Key-Id` as a business identity; nor assume "properly signed `DELETE`" implies permission to delete.

## 11. Canonical Method Test Matrix

| Scenario | Expectation |
| --- | --- |
| `POST` signed correctly per V1, ACTIVE key, other fields valid. | MAC matches and verification proceeds to freshness/authorization checks. |
| Keep `POST` signature but change request method to `PUT`. | MAC mismatch, rejected. |
| Change `POST` to `PATCH` while keeping signature unchanged. | MAC mismatch even though both are in the allowlist. |
| Client sends `post` or `Post`. | V1 rejects; never auto-uppercases. |
| Client sends `TRACE`, `CONNECT`, or non-allowlisted extension token. | Rejected by policy before business processing. |
| Whitespace or control characters in method token. | Rejected by HTTP parser or adapter; never build an ambiguous canonical string. |
| HMAC verifier runs before `X-HTTP-Method-Override: DELETE` middleware, router handles DELETE. | Integration test must catch this; config must block override or sign effective method. |
| Gateway receives HTTP/2 `:method=POST` and forwards HTTP/1.1 `POST`. | Consistent canonical method; signature valid if other fields are preserved. |
| Gateway changes `HEAD` to `GET` or alters method after verification. | Do not silently accept; routing/policy must align with the signed method. |
| Same method/body but modified raw path or query. | MAC mismatch when target is properly signed. |
| Same method/target but modified body, signed header, timestamp, or nonce. | MAC mismatch when signed bytes change. |
| Valid signature but reused nonce or expired timestamp. | Rejected for replay/freshness; zero side effects. |
| REVOKED key ID or key from another environment. | Authentication rejected; do not try other secrets. |
| Valid `PATCH` signature yet client lacks order-update permission. | Authentication may succeed, authorization denies. |

Store **cross-language test vectors**: dummy secret bytes, exact method, raw target, signed headers, raw body, body hash, UTF-8 canonical string, HMAC output (hex), and Base64 signature. When testing method changes, ensure **all other fields remain identical** to isolate method as the cause of signature failure.

For integration tests, run requests through the **actual gateway, reverse proxy, HTTP stack, and middleware** deployed in production. A pure Java unit test can verify HMAC math yet miss a method rewritten between signing and the handler.

## 12. Practice Exercises

### Exercise 1 — Should You Uppercase the Method?

A developer writes:

```java
String methodForSignature = request.getMethod()
        .toUpperCase(java.util.Locale.ROOT);
```

**Task:** Analyze why this violates a strict V1 contract and propose a fix.

**Hint:** HTTP method tokens are case-sensitive. Uppercasing can collapse distinct requests into one HMAC message and create semantic divergence between verifier and router. Compare exact tokens `POST`, `PUT`, and `PATCH` against an allowlist; reject any other token and read the method at a trusted boundary.

### Exercise 2 — Detecting Method Override

The gateway validates `POST /v1/orders/42`. Downstream middleware reads `X-HTTP-Method-Override: DELETE` and the backend deletes order 42.

**Task:** Identify the flaw and propose two controlled fixes.

**Hint:** HMAC protected `POST`, while the backend executed `DELETE`. You can either (1) disable/strip method override for HMAC APIs, or (2) design a versioned contract signing both the original and target methods with consistent server-side policy enforcement, covered by gateway-to-endpoint tests.

### Exercise 3 — Does Method Imply Permission?

A request has a valid signature for `PATCH /v1/orders/42`. The client only holds the `orders:read` scope.

**Task:** Can the endpoint allow modifying the order because `PATCH` was validly signed?

**Hint:** No. HMAC proves possession of the shared secret and protects the signed request. Authorization must deny the request without `orders:update` or equivalent resource permission.

### Exercise 4 — Retrying with the Same Method

A client sends `POST /v1/orders`, loses the response, and retries with the same method and body.

**Task:** May the old nonce and signature be reused? How do you avoid creating duplicate orders?

**Hint:** Never reuse a claimed nonce. The client generates a fresh timestamp/nonce, rebuilds canonical bytes, and re-signs; the backend needs an idempotency key bound to the client and business payload to handle retries safely.

## 13. Key Takeaways

**Canonical method binds the HMAC signature to the HTTP action actually requested.** In a strict V1 contract, the method is the **exact token from a trusted request belonging to an allowlist**—never alter its case, never infer it from route names, and never let middleware change the action after verification. When the signed method, raw URI, headers, or body change, the old signature becomes invalid.

Secure design spans the full chain **client → proxy/gateway → verifier → router/backend**: every layer must agree on the signed method and the executed method. A valid HMAC still requires proper secret management, timestamps/nonces against replay, controlled key rotation, and **separate authorization over method + resource**.
