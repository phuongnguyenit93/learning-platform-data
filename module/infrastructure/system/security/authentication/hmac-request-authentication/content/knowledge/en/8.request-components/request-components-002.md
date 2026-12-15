# Request Target: Binding the Called URI into the HMAC Signature

In HTTP, the **request target** is the part of the request used to indicate **the destination that the client wants to access**. In typical APIs, we encounter paths and query strings such as `/v1/orders/42?view=full`. When authenticating HTTP requests with HMAC, the request target must be determined **precisely and consistently** between the signer (client) and the verifier (server or API gateway). A single-byte difference, such as changing `%2F` to `/` or reordering query parameters, can cause a signature mismatch. More dangerously, if the verifier and the backend **interpret the request target differently**, the signature may protect one destination while the system executes another.

This is the **Request target** lesson in the **Request components** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. We will focus on identifying, signing, verifying, and handling the request target across proxies/gateways in an HMAC protocol with a shared secret and a canonical request containing the method, URI, headers, or body according to the signing contract. Timestamp/nonce replay protection, key rotation, and the distinction between authentication and authorization are placed in direct relation to the request target.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish the **request target** from a full URL, path, query, fragment, `Host`, and post-proxy routing destination.
2. Recognize HTTP/1.1 request-target forms and the role of `:path` in HTTP/2/HTTP/3; determine which forms are allowed by an HMAC API.
3. Build a canonical request contract that binds **raw path + raw query** together with the HTTP method, critical headers, body digest, and audience.
4. Explain signature errors caused by percent-encoding, duplicate parameters, URI normalization, and gateway rewrites, and identify the risk when the verification point interprets the URI differently from the execution point.
5. Practice constructing and verifying HMAC-SHA256 signatures in Java 17 using the original request target provided by a trusted HTTP layer.

## 2. Where Does the Request Target Appear in an HTTP Request?

Consider an HTTP/1.1 request:

```http
POST /v1/orders/42?include=items&lang=vi HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"status":"confirmed"}
```

The request line has three parts:

| Component | Value | Meaning |
| --- | --- | --- |
| HTTP method | `POST` | The action requested to be performed. |
| **Request target** | `/v1/orders/42?include=items&lang=vi` | The destination in the request line, including the path and query in the form used. |
| HTTP version | `HTTP/1.1` | The protocol version on the current connection. |

`Host: api.example.test` is a header specifying the authority/virtual host in HTTP/1.1, **not part of the origin-form request target** in this example. The complete URL that a client typically thinks of is `https://api.example.test/v1/orders/42?include=items&lang=vi`, but `https://` and `api.example.test` do not appear inside an origin-form request target.

### Path, query, and fragment

For the request target `/v1/orders/42?include=items&lang=vi`:

- **Path** is `/v1/orders/42`; the `/` character separates path segments.
- **Query** is the string **after the first `?`**, here `include=items&lang=vi`. The `&` and `=` characters are commonly used to represent parameters by application convention, but at the URI layer they are characters in the raw query.
- **Fragment** is the part after `#` in a URL used on the client; the fragment is not sent as part of an HTTP request target. For example, a browser opening `/docs#section2` normally sends a request for `/docs`, not `#section2`, to the server.

In the HMAC signing contract, it must be clearly stated **whether the `?` character is included** and which query string is preserved. `/v1/orders`, `/v1/orders?`, and `/v1/orders?x=` are **three different raw request targets**. If the contract signs the raw target, you must not arbitrarily merge them simply because application code treats some cases as having equivalent meaning.

## 3. Request-Target Forms in HTTP

In HTTP/1.1 there are several request-target forms. If a system accepts them ambiguously, the verifier can easily sign the wrong part or reconstruct different data.

| HTTP/1.1 Form | Example | Typical Context | Policy for the Illustrative HMAC API |
| --- | --- | --- | --- |
| **Origin-form** | `/v1/orders?limit=20` | Request sent to a standard origin server. | **Accept and sign raw path + query**, according to V1 rules. |
| **Absolute-form** | `https://api.example.test/v1/orders?limit=20` | Request sent to a forward proxy. | Reject at this V1 endpoint, unless there is a dedicated supporting contract. |
| **Authority-form** | `api.example.test:443` | `CONNECT` request to establish a tunnel. | Not part of the V1 business API; reject. |
| **Asterisk-form** | `*` | `OPTIONS *`, targeting the server in general. | Not part of the V1 business API; reject. |

In HTTP/2 and HTTP/3, requests do not have a request line in the same HTTP/1.1 format. The path and query of a typical request are represented by the `:path` pseudo-header; the `:method`, `:scheme`, and `:authority` pseudo-headers provide additional information. The HMAC verification layer must construct the signing input from **trusted protocol values** received by the HTTP stack, according to the published contract. Do not assume that arbitrarily concatenating `:scheme + "://" + :authority + :path` produces the same signing input that the client used in an origin-form contract.

In this lesson's example, **V1 only supports standard requests in raw origin-form**; a gateway receiving HTTP/2 must map `:path` to the exact agreed signing representation before modifying any path. Other forms require separate versions/policies; do not silently convert them to one form and continue verification.

## 4. "Raw" Request Target vs. Normalized Path

HTTP components can interpret paths and queries in multiple ways. "Raw" in this contract means **preserving the URI representation received at the trusted verification point**, specifically keeping percent-encoding and query order intact; do not decode, merge, sort, or re-serialize before signing.

| Two Representations | Same Raw Target? | What to Do |
| --- | --- | --- |
| `/v1/items?a=1&b=2` and `/v1/items?b=2&a=1` | No | A raw-query signing contract preserves exact order, even if the application parses them into the same map. |
| `/v1/items?tag=a&tag=b` and `/v1/items?tag=b&tag=a` | No | Preserve order; clearly decide how the backend handles duplicate parameters. |
| `/v1/a%2Fb` and `/v1/a/b` | No | `%2F` may be decoded to `/` by one layer; a safe policy may reject encoded slashes. |
| `/v1/a%2fb` and `/v1/a%2Fb` | No | Two strings with different bytes even though percent-escapes may represent the same octet. |
| `/v1/./orders` and `/v1/orders` | No | Some layers may remove dot segments. Handle consistently or reject dot segments. |
| `/v1/items?q=a+b` and `/v1/items?q=a%20b` | No | In form-encoded queries, `+` often means space; raw bytes still differ. |
| `/v1/items?x=` and `/v1/items?x` | No | Do not convert the query into a map and rebuild it if the contract signs the raw query. |
| `/v1/items` and `/v1/items?` | No | Must agree on preserving or rejecting an empty query delimiter; illustrative V1 preserves it. |

### Why is hashing only "parsed parameters" not enough?

Suppose a client signs `/transfer?to=alice&to=bob`. One framework may pick the **first** `to` parameter, another the **last**, and another may return both. If the gateway signs a parsed map object while the backend decides the transfer destination using a different rule, **the authenticated data no longer clearly binds the action being executed**.

Similarly, a route with path `/users/%2e%2e/admin` may be treated by one layer as encoded characters while another layer decodes and resolves `..`. There is no ad-hoc "normalization" that is safe across all proxies/frameworks. For sensitive paths, the contract should **specify a single accepted form**, reject ambiguous forms, and test the exact combination of gateway and backend in use.

**Principle:** The signed request target must be bound to the **same resource and the same interpretation** that the routing/application layer executes. A valid HMAC does not prevent URI parsing bugs if the verifier and the handler use two different interpretations.

## 5. Request Target in the HMAC Canonical Request

HMAC-SHA256 verifies the bytes of a message. The V1 example below is an **illustrative contract** for a JSON API, not a universal standard for every HTTP API:

| Component Included in Signing String | V1 Rule |
| --- | --- |
| Version and audience | Two fixed lines: `HMAC-SHA256-V1` and `orders-api-prod`. |
| Method | Uppercase method from the actually received request, e.g., `POST`. |
| **Request target** | Raw origin-form: `/path` plus `?rawQuery` if present, preserving accepted bytes/representation. |
| Content type | Verified header: `content-type:application/json`. V1 rejects other values and duplicate headers. |
| Key ID | `x-key-id:<keyId>`, used to look up the matching `ACTIVE` secret. |
| Timestamp | `x-timestamp:<UTC ISO-8601>`, signed and checked within the allowed window. |
| Nonce | `x-nonce:<random nonce>`, signed and recorded once. |
| Body digest | `sha256:<lowercase hex of SHA-256 over raw body bytes>`. |
| Line joining | UTF-8, each line separated by LF (`\n`), **no trailing LF**. |
| Wire signature | `X-Signature: v1=<standard Base64 with padding of full 32-byte HMAC>`. |

Request:

```http
POST /v1/orders?channel=partner&currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a-202611
X-Timestamp: 2026-11-28T02:00:00Z
X-Nonce: xAr7CQJgX0C34prB8gYbVw
X-Signature: v1=<BASE64_HMAC>

{"sku":"BK-42","quantity":2}
```

Canonical string (the last line is replaced by the actual SHA-256 value at runtime):

```text
HMAC-SHA256-V1
orders-api-prod
POST
/v1/orders?channel=partner&currency=VND
content-type:application/json
x-key-id:partner-a-202611
x-timestamp:2026-11-28T02:00:00Z
x-nonce:xAr7CQJgX0C34prB8gYbVw
sha256:<LOWERCASE_HEX_SHA256_OF_RAW_BODY_BYTES>
```

In this example, **the entire raw target is a single line**, without splitting the query into a map, sorting parameters, or implicitly adding scheme/Host. The signature is generated by:

\[
\operatorname{Base64}\big(\operatorname{HMAC\mbox{-}SHA256}(K,\operatorname{UTF8}(C))\big)
\]

Where `K` is the shared secret retrieved from the corresponding credential and `C` is the canonical string after substituting the body digest. The two `<...>` values are placeholders only; they are **not** usable digests or signatures.

### Must Host, scheme, and port always be signed?

There is no single answer for every protocol, but **the service identity scope must be bound**. In V1, we use a fixed audience `orders-api-prod` inside the signing string, while the gateway checks Host/authority, environment, and routing from a trusted source. If an API serves multiple tenants based on host, or a signature might be accepted across multiple virtual hosts, the contract must also bind the business-significant host/tenant (for example, signing a normalized authority under explicit rules). Signing only the raw path while ignoring host/tenant can cause **cross-service replay** when a secret is shared.

The scheme can change from HTTPS on the client to internal HTTP after TLS termination; do not blindly sign the scheme seen by the backend if the client signs the public scheme. Whatever is signed must correspond to trusted semantics and have stable rules across layers.

## 6. Java 17: Building the Canonical Request from the Raw Target

The following Java snippet illustrates the cryptographic portion and **validation of the origin-form request target** in an intentionally strict V1 contract. It receives the raw target provided by a **trusted** HTTP adapter/gateway; do not read a client-supplied header such as `X-Original-URI` to replace this value.

The illustrative V1 policy **rejects** paths with `//`, `.` or `..` path segments, and percent escapes that can represent `/`, `\`, or `.` in the **path**. This is a rule **chosen for the example API** to avoid certain rewrite/route traversal cases; it must not be misunderstood as a requirement that every API or URI standard must reject those representations.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Locale;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class RequestTargetHmacV1 {
    private static final String ALGORITHM = "HmacSHA256";
    private static final String AUDIENCE = "orders-api-prod";
    private static final String PREFIX = "v1=";

    private RequestTargetHmacV1() {}

    private static boolean hex(char ch) {
        return ch >= '0' && ch <= '9'
                || ch >= 'a' && ch <= 'f'
                || ch >= 'A' && ch <= 'F';
    }

    /**
     * Enforces origin-form, with URI characters percent-encoded as needed.
     * Checks only the path portion for V1 dot/encoded-slash rules.
     * The HTTP adapter must also enforce length limits, headers, and routing semantics.
     */
    public static void validateRawTarget(String rawTarget) {
        if (rawTarget == null || !rawTarget.startsWith("/")
                || rawTarget.length() > 4096) {
            throw new IllegalArgumentException("Invalid origin-form target");
        }

        for (int i = 0; i < rawTarget.length(); i++) {
            char ch = rawTarget.charAt(i);
            // V1 requires printable ASCII, no fragment or backslash.
            if (ch < 0x21 || ch > 0x7e || ch == '#'
                    || ch == '\\') {
                throw new IllegalArgumentException("Invalid target byte");
            }
            if (ch == '%') {
                if (i + 2 >= rawTarget.length()
                        || !hex(rawTarget.charAt(i + 1))
                        || !hex(rawTarget.charAt(i + 2))) {
                    throw new IllegalArgumentException("Invalid percent escape");
                }
                i += 2;
            }
        }

        int question = rawTarget.indexOf('?');
        String path = question < 0
                ? rawTarget : rawTarget.substring(0, question);
        if (path.startsWith("//") || path.contains("//")) {
            throw new IllegalArgumentException("Ambiguous path separators");
        }

        for (String segment : path.split("/", -1)) {
            if (segment.equals(".") || segment.equals("..")) {
                throw new IllegalArgumentException("Dot segment forbidden");
            }
        }

        String lowerPath = path.toLowerCase(Locale.ROOT);
        if (lowerPath.contains("%2f") || lowerPath.contains("%5c")
                || lowerPath.contains("%2e")) {
            throw new IllegalArgumentException("Encoded path delimiter/dot");
        }
    }

    public static byte[] canonicalBytes(
            String method, String rawTarget, String keyId,
            String timestamp, String nonce, byte[] rawBody)
            throws GeneralSecurityException {
        if (!"POST".equals(method) && !"PUT".equals(method)) {
            throw new IllegalArgumentException("Method not allowed");
        }
        validateRawTarget(rawTarget);
        if (keyId == null || !keyId.matches("[A-Za-z0-9_-]{1,80}")
                || timestamp == null
                || !timestamp.matches("[0-9TZ:.-]{20,40}")
                || nonce == null
                || !nonce.matches("[A-Za-z0-9_-]{22,128}")
                || rawBody == null) {
            throw new IllegalArgumentException("Invalid signed fields");
        }

        byte[] digest = MessageDigest.getInstance("SHA-256").digest(rawBody);
        String bodyHash = HexFormat.of().formatHex(digest);
        String canonical = String.join("\n",
                "HMAC-SHA256-V1",
                AUDIENCE,
                method,
                rawTarget,
                "content-type:application/json",
                "x-key-id:" + keyId,
                "x-timestamp:" + timestamp,
                "x-nonce:" + nonce,
                "sha256:" + bodyHash);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] mac(byte[] secret, byte[] canonicalBytes)
            throws GeneralSecurityException {
        // Production credential provisioning rules are enforced by the key management system.
        if (secret == null || secret.length < 32) {
            throw new IllegalArgumentException("Invalid HMAC credential");
        }
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(secret, ALGORITHM));
        return mac.doFinal(canonicalBytes);
    }

    public static String sign(byte[] secret, byte[] canonicalBytes)
            throws GeneralSecurityException {
        return PREFIX + Base64.getEncoder()
                .encodeToString(mac(secret, canonicalBytes));
    }

    public static boolean verify(
            byte[] secret, byte[] canonicalBytes, String signature)
            throws GeneralSecurityException {
        if (signature == null || !signature.startsWith(PREFIX)) {
            return false;
        }
        String encoded = signature.substring(PREFIX.length());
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
        byte[] expected = mac(secret, canonicalBytes);
        return MessageDigest.isEqual(expected, supplied);
    }

    public static void main(String[] args) throws Exception {
        // Fixed secret is for illustration/testing only; production uses a CSPRNG.
        byte[] testSecret = new byte[32];
        java.util.Arrays.fill(testSecret, (byte) 0x4a);
        byte[] body = "{\"sku\":\"BK-42\",\"quantity\":2}"
                .getBytes(StandardCharsets.UTF_8);

        byte[] signed = canonicalBytes(
                "POST", "/v1/orders?a=1&b=2", "partner-a-202611",
                "2026-11-28T02:00:00Z", "xAr7CQJgX0C34prB8gYbVw", body);
        String signature = sign(testSecret, signed);
        if (!verify(testSecret, signed, signature)) {
            throw new AssertionError("Expected valid signature");
        }

        // Reordering query parameters alone changes the signed input.
        byte[] reordered = canonicalBytes(
                "POST", "/v1/orders?b=2&a=1", "partner-a-202611",
                "2026-11-28T02:00:00Z", "xAr7CQJgX0C34prB8gYbVw", body);
        if (verify(testSecret, reordered, signature)) {
            throw new AssertionError("Reordered query was accepted");
        }

        try {
            validateRawTarget("/v1/%2e%2e/admin");
            throw new AssertionError("Encoded dot path was accepted");
        } catch (IllegalArgumentException expected) {
            // Matches the strict path policy of illustrative V1.
        }
        System.out.println("Request-target HMAC checks passed.");
    }
}
```

**Limitations of the example:** This is the canonicalization/HMAC core, **not production middleware**. `canonicalBytes` assumes the HTTP adapter has already verified that `Content-Type: application/json` is the only allowed header, accurately extracted key ID/timestamp/nonce, preserved raw body bytes, and enforced size limits. The timestamp regex checks only basic syntax, **not time validity**; the verification layer must parse the actual timestamp and compare it against the server clock. The function does not handle the registry, nonce store, authorization, or provider/HSM differences. The validator also does not replace protections against double decoding, request smuggling, or router/proxy policies.

Do not use `java.net.URI.normalize()`, `URLDecoder.decode()`, or `getPath()` to rebuild the URI before computing the V1 signature if the contract requires the **raw target**. With `java.net.URI`, `getPath()` returns the decoded path while `getRawPath()` preserves encoding; however, the HTTP adapter/container itself may already have normalized the path before it reaches your code, so merely switching to `getRawPath()` **does not guarantee** obtaining the original bytes from the client.

## 7. Where to Obtain the Raw Request Target in the Java Web Stack

There is no single Java HTTP API guaranteed across all server configurations to return the raw target **before every rewrite**. The source of the signing input must be chosen and tested against the actual infrastructure.

| Verification Point | Request Target Source to Inspect | Risks |
| --- | --- | --- |
| **Edge gateway** before rewrite | Raw target form / `:path` received by the HTTP listener per protocol. | Must verify whether URI normalization/parsing runs before the filter/plugin. |
| Servlet backend (`HttpServletRequest`) | `getRequestURI()` and `getQueryString()` can be used to access the URI/query corresponding to the request received by the container. | Servlet container, security filter, proxy, or framework may have transformed/normalized it; must test the exact configuration. |
| Spring MVC | `HttpServletRequest` at the filter layer or the framework's raw request object. | Path matcher/router may decode/normalize differently from the verifier; avoid signing only `@PathVariable` values or parsed query maps. |
| Reverse proxy → backend | Original info forwarded by a trusted proxy over a protected channel. | An external client's `X-Original-URI` header can be spoofed if the gateway does not strip it. |

Conceptual Servlet example **only when the deployment guarantees that both APIs reflect the target per contract**:

```java
// request: jakarta.servlet.http.HttpServletRequest
String rawTarget = request.getRequestURI();
String rawQuery = request.getQueryString();
if (rawQuery != null) {
    rawTarget += "?" + rawQuery;
}
// Must test rawTarget against edge-received data, including %2F and empty ?.
RequestTargetHmacV1.validateRawTarget(rawTarget);
```

This is an integration snippet and **does not guarantee** recovering the exact original client request-target bytes across all containers or before rewrites. If an endpoint uses a context path or servlet mapping, confirm specifically whether that prefix **is part of the request target signed by the client** and avoid accidentally stripping it. With HTTP/2, test how `:path` maps through the server; do not assume a corresponding HTTP/1.1 request line always exists.

### Trust rules between gateway and backend

Suppose the gateway verifies HMAC at the network edge and forwards the `clientId` principal to the backend. The backend may trust that context only if clients cannot call it directly or inject gateway-like headers, the internal channel is protected, and the gateway strips self-declared identity headers before adding verified information. If the backend must verify again, clearly define where to obtain the **pre-rewrite raw target** and how to protect the integrity of that information.

## 8. How Do Replay Protection and Key Rotation Relate to the Request Target?

**HMAC only checks the exact signed message.** A client can replay the exact same `POST /v1/orders?...`, body, and signature if freshness controls are absent. In V1, timestamp and nonce are included in the canonical request **alongside the request target**; changing any of those components requires recomputing the signature.

Complete verification flow:

1. Validate method, raw request target, signed headers, and request size/format per contract.
2. Use `X-Key-Id` to look up an active credential matching the right audience and environment; retrieve the corresponding secret.
3. Reconstruct canonical bytes containing method, **raw target**, timestamp, nonce, required headers, and body digest; compute HMAC and compare the 32-byte tag safely.
4. Check the timestamp within the allowed window (e.g., ±300 seconds) and **atomically** claim `(keyId, nonce)` in a store shared across instances.
5. Only after these checks succeed, create the authenticated principal, evaluate authorization, and execute business logic.

If the nonce store loses connectivity, APIs requiring replay protection must **fail closed**. When timestamps may be up to 300 seconds ahead of the server, a request accepted early can still be valid 600 seconds later; nonce retention must last until `timestamp + window` expires, plus a safety margin. When a client retries an order-creation operation, nonce/timestamp must be refreshed and the request re-signed; business **idempotency** is still required to prevent duplicate execution.

During **key rotation**, each `keyId` points to a specific versioned shared secret. For example, `partner-a-202611` → secret A and `partner-a-202702` → secret B; same `clientId` but different secrets. The server selects **the exact** secret based on the declared key ID and registry policy, rather than trying all secrets until a MAC matches. A signature created for order A's raw target cannot be reused for order B's raw target if the target is part of the signed input.

## 9. Request Target, Authentication, and Authorization

These three verification layers answer three different questions:

| Layer | Question | Example |
| --- | --- | --- |
| **Authentication** | Does the request have a valid signature for **method + request target + signed fields** under client A's secret? | `POST /v1/orders/42` validly signed by `partner-a`. |
| **Authorization** | Is client A **allowed** to invoke that method and resource? | Has `orders:create` permission but lacks `orders:cancel`, so cancellation is denied. |
| **Business validation** | Does the operation on the resource satisfy business conditions? | A delivered order cannot be canceled even if the client has cancel permission. |

If only the body is signed without the request target, an attacker knowing a body signature could try redirecting the same body to another endpoint; depending on the contract, the server might not detect the destination change. Similarly, signing only the path while omitting the method may fail to bind `GET` versus `DELETE`. Therefore, whenever the URL determines the resource and action, **method and request target are typically mandatory components to sign**.

The request target may contain resource or tenant IDs such as `/tenants/a/orders/42`. **Validly signing this value does not automatically grant permission** to read/modify order 42. The server must still check whether the principal has access to tenant A and that order, while ensuring the value used by the router is the exact value that was checked. `403 Forbidden` due to missing permissions is distinct from `401 Unauthorized` when authentication fails.

## 10. Request-Target Test Scenarios

| Scenario | Expected Outcome |
| --- | --- |
| `POST /v1/orders?a=1&b=2` signed with an `ACTIVE` key and valid data. | Verification succeeds when the server receives the exact raw target and other signed fields. |
| Change raw query to `?b=2&a=1`, keeping the signature. | MAC mismatch, rejected. |
| Change `POST` to `PUT` while keeping target/body/signature. | MAC mismatch or method rejected by policy. |
| Change `/v1/orders` to `/v1/orders?`. | Raw-target signatures differ under V1. |
| Change `q=a+b` to `q=a%20b` or change percent-escape uppercase/lowercase. | Signatures must differ because raw target bytes differ. |
| Invalid percent escape, fragment, raw space, or path containing `..`. | V1 validator rejects before HMAC computation. |
| Path containing `%2F`, `%5C`, or `%2E`. | Illustrative V1 policy rejects due to decoding/routing ambiguity risk. |
| Query has duplicate parameter names where gateway/backend frameworks pick different values. | Testing detects discrepancy; apply consistent parameter parsing policy or reject ambiguous queries. |
| Gateway rewrites `/public/v1/orders` to `/v1/orders` before backend verification. | If backend signs the rewritten target, signature mismatches; adjust verification point/contract. |
| Client sends a spoofed `X-Original-URI` header. | Do not use a header not verified by a trusted proxy to build signing input. |
| HTTP/2 `:path` in origin-form passing through an HTTP/1.1 gateway. | Test with the exact canonical bytes/target signed by client, preserving query and encoding. |
| Client sends HTTP/1.1 absolute-form, `CONNECT` authority-form, or `OPTIONS *`. | V1 rejects because only origin-form is allowed for business endpoints. |
| Expired timestamp or already-used nonce. | Rejected even when raw target and MAC were initially valid. |
| Revoked Key ID or key from another environment. | Rejected even when method and raw target match. |
| Valid MAC but client lacks access to the resource in the target. | Authentication may succeed; authorization rejects. |

Maintain **test vectors** across client SDKs using non-sensitive data consisting of: method, raw request target, selected headers, timestamp, nonce, raw body bytes, body digest, UTF-8 canonical string, test secret, hex MAC output, and Base64 signature header. Also test scenarios where **the signature is valid but the router processes a different target**, because an HMAC unit test over a prebuilt string will not catch this bug.

## 11. Practice Exercises

### Exercise 1: Two Queries with the Same Meaning?

A client sends `GET /v1/items?sort=price&page=1`; the gateway rewrites it to `GET /v1/items?page=1&sort=price` before the backend verifies it. If both sides use a raw-target signing contract, what happens?

**Hint:** The raw target strings have different bytes, so expected HMACs differ. Do not solve this by arbitrarily sorting on the backend outside the contract; choose a verification point before rewrites or agree on a tested canonicalization version.

### Exercise 2: Target Without Host

A client signs `POST /v1/orders` with a secret shared across two hosts `orders.example.test` and `admin.example.test`; the canonical request contains only path/body, without audience or host. What is the risk?

**Hint:** The signature can be replayed on the other service/host if those systems accept the same secret and contract. Separate secrets per audience/environment and bind the trusted host/audience; ensure consistent routing checks.

### Exercise 3: Verifier Parser Differs from Backend Parser

The gateway treats `/accounts/%2e%2e/admin` as a signed path string, but the backend decodes and normalizes it to `/admin`. Does a valid signature guarantee the request only accesses `/accounts/...`?

**Hint:** No. The MAC only protects the signed bytes; if the router executes a different resource after normalization, the security conclusion is false. Verify that the executed target and signed target share the same semantics, reject ambiguous paths, or standardize parsing.

### Exercise 4: HTTP/2 and HTTP/1.1 Backend

An HTTP/2 client signs `:path = /v1/orders?q=a%2Fb`, and the gateway converts it into an HTTP/1.1 request with path `/v1/orders?q=a/b`. Which target must the server compute the MAC over to obtain the same tag as the client?

**Hint:** Only the target matching the original contract representation yields the same canonical bytes. If the gateway already decoded the query, the value differs; the server needs to verify before conversion or reliably preserve the raw target. You cannot obtain a valid signature by guessing and altering signed data.

### Exercise 5: Valid Signature for Another Tenant

HMAC is valid for `PUT /tenants/a/orders/42` with principal `partner-a`, but the principal only has permission to operate on tenant B. Can the API allow the request to proceed?

**Hint:** No. The signature authenticates the secret holder and protects the target, while authorization policy must deny access to tenant A; a signed request target does not grant permissions on the resource.

## 12. Key Takeaways

**The request target is a core component of the HMAC canonical request because it binds the signature to the HTTP resource/destination being called.** In a raw origin-form signing contract, client and server must agree exactly on **path, the `?` delimiter, query, percent-encoding, and character order**. Computing HMAC over a parser-modified target causes mismatches; worse, inconsistent parsers between verifier and backend can result in one target being signed while another is executed.

A verifiable solution is to **define a versioned contract, verify at the trust boundary, reject ambiguous paths, and test against the real gateway**, while continuing to apply shared-secret policies, timestamp/nonce checks, key rotation, and separate authorization. In HTTP request authentication, signing **where the request is going** accurately is just as important as signing **the request content**.
