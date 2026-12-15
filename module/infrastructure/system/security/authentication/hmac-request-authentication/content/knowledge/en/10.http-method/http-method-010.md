# Method in Signature

> **Chapter:** HTTP method  
> **Topic:** Binding the HTTP method into the HMAC signature to prevent requests from having their action altered across client, proxy/gateway, and backend.  
> **Context:** HTTP request authentication using a shared secret and a canonical request containing method, URI, headers, or body per signing contract. This lesson includes Java 17 examples, timestamp/nonce replay-prevention tests, key rotation, and distinguishing authentication from authorization.

## 1. Why must the HTTP method be signed?

Consider two requests pointing to the same order yet carrying different business meanings:

```http
GET /v1/orders/ORD-1001 HTTP/1.1
Host: orders.example.test
X-Client-Id: partner-01
X-Key-Id: key-2026-11
X-Timestamp: 1795800000
X-Nonce: YowIqm3CAivhwx8w5P7spA
X-Signature: <base64url-hmac>

```

```http
DELETE /v1/orders/ORD-1001 HTTP/1.1
Host: orders.example.test
X-Client-Id: partner-01
X-Key-Id: key-2026-11
X-Timestamp: 1795800000
X-Nonce: YowIqm3CAivhwx8w5P7spA
X-Signature: <old-signature>
```

Suppose the system signs **only URI, timestamp, nonce, and body hash**, while **omitting the HTTP method**. An attacker who captures a valid GET could change it to DELETE and keep the same signature: every **signed** component stays unchanged, so recomputing HMAC can still match. If the backend also permits this client to invoke DELETE and lacks other barriers, the method-swapped request risks deleting the resource.

**Goal of this lesson:** You must sign the **method that is actually effective for the processed request**, not merely a method self-asserted by the client in a header. When GET changes to DELETE, canonical bytes change and the old GET signature must not verify for DELETE.

Illustrative formula:

```text
canonical_request = version || LF || audience || LF ||
                    method || LF || raw_target || LF ||
                    signed_headers || LF || body_digest || ...
tag = HMAC_SHA256(shared_secret, UTF8(canonical_request))
```

HMAC protects **the exact bytes placed into it by the signing contract**. It does not read the HTTP method on its own and cannot protect a field left out of the canonical request.

## 2. What is an HTTP method and why is it security-critical?

An HTTP method specifies the **action semantics** the client requests on the target resource. The method affects routing, access policies, caching, retries, and how the application handles the body.

| Method | Common meaning | Key signing considerations |
| --- | --- | --- |
| `GET` | Retrieve a resource representation | Can be cached; sign exact `GET`, never infer from handler |
| `HEAD` | Same as GET without response content | Many frameworks reuse GET handlers; signature still needs to bind `HEAD` when actual request is HEAD |
| `POST` | Request processing per resource semantics | Often causes side effects; sign method, target, and payload/metadata |
| `PUT` | Create or replace target resource state | Semantics differ from POST/PATCH; a POST tag cannot sign PUT |
| `PATCH` | Apply partial modifications | Sign method and body/Content-Type matching patch format |
| `DELETE` | Request removal of target resource association | Never confuse GET/POST tags with DELETE authority |
| `OPTIONS` | Describe communication options or handle CORS preflight | Any auth exemption must be tightly restricted to preflight, never applied to business actions |
| `TRACE` / `CONNECT` | Path diagnostics / tunnel establishment | Usually unnecessary for business APIs; establish clear policy and disable when unused |

Under HTTP semantics, method tokens are **case-sensitive**: `GET` is not automatically equivalent to `get`. Standard methods are uppercase, while **supporting extension methods** must be explicitly defined by protocol and application. Never arbitrarily normalize an unfamiliar method by calling `toUpperCase()` and treating it as a valid request.

Some methods are described as *safe* or *idempotent* in HTTP semantics; that **does not** prove a request is authenticated or authorized. For example, GET is semantically safe, yet a forged GET can still leak data without permission checks; DELETE is idempotent in its intended method outcome, yet remains a sensitive action.

### 2.1 What form of method must a signing contract specify?

A signing contract should answer:

- Which methods are allowed for the endpoint and the current signing profile?
- Does the client sign the exact **wire method** or a defined post-transformation "effective" method?
- Does the system accept extension methods or only an explicit set such as `GET`, `POST`, `PUT`, `PATCH`, `DELETE`?
- Are there any method overrides or rewrites before/after verification?
- When HTTP/2 or HTTP/3 is translated to HTTP/1.1, where does the verifier read the method?
- If a request is rejected for an unsupported method, does it consume a nonce or invoke business logic?

**Easy-to-verify default direction:** Use the **actual method at the agreed trust boundary**, match it **exactly** against the endpoint's allowlist, bind that verbatim method in the canonical request, and then verify HMAC. Never convert `get` to `GET` after receipt.

## 3. Where does the method live in HTTP/1.1 and HTTP/2?

### HTTP/1.1: request line

```http
POST /v1/transfers?mode=commit HTTP/1.1
Host: payments.example.test
Content-Type: application/json
```

Here the method is `POST` and the request target is `/v1/transfers?mode=commit`. The contract can sign the method and raw target directly at a defined trust boundary.

### HTTP/2: pseudo-header

```text
:method: POST
:scheme: https
:authority: payments.example.test
:path: /v1/transfers?mode=commit
content-type: application/json
```

In HTTP/2, the method is carried in the `:method` pseudo-header rather than an HTTP/1.1 request line. When a reverse proxy translates protocols, the verifier should pull the **actually received method provided by the standard HTTP stack**, never reading custom headers like `X-Method` or `X-HTTP-Method` as if they were the request method.

If a gateway performs HTTP/2 -> HTTP/1.1 translation, the same method token such as `POST` can be preserved. However, canonicalization must still validate **URI, authority, content type, query, and body** thoroughly because those parts can shift during translation.

### HTTP method is a value, not an identity

The server must never infer the method from another header, JSON body, or route name:

```text
X-Client-Method: DELETE
{"method":"DELETE"}
```

Those fields are sender-asserted data and do not replace the HTTP method at the processing boundary. If the application has its own method-override mechanism, treat it as a **trusted, controlled protocol transformation**, never accepting it automatically.

## 4. A canonical request contract with signed method

Suppose we design the `request-hmac-v1` signing profile for a payment API, using HMAC-SHA256 with a shared secret.

| Position | Field | Canonical example | Condition |
| --- | --- | --- | --- |
| 1 | Contract version | `request-hmac-v1` | Fixed and included in MAC |
| 2 | Audience | `payments-api-prod` | Bound to target API/environment from server policy |
| 3 | Method | `POST` | Actual method at verification point, allowlisted |
| 4 | Raw request target | `/v1/transfers?mode=commit` | Path/query matching contract representation |
| 5 | Content-Type | `application/json` | Per API header-signing rules |
| 6 | Client ID | `billing-service` | Bound to registered secret |
| 7 | Key ID | `key-2026-11` | Select only active/valid keys |
| 8 | Timestamp | `1795800000` | Signed, then checked against time window |
| 9 | Nonce | `YowIqm3CAivhwx8w5P7spA` | Signed, then claimed once |
| 10 | Body digest | Lowercase hex SHA-256 of raw body bytes | Detects payload tampering |

Under this contract, the fields above are joined with **one LF byte `0x0A`** between lines, encoded in UTF-8, with **no trailing LF**:

```text
request-hmac-v1
payments-api-prod
POST
/v1/transfers?mode=commit
application/json
billing-service
key-2026-11
1795800000
YowIqm3CAivhwx8w5P7spA
<sha256-hex-of-raw-body>
```

Signature:

```text
bodyDigest = lowercase_hex(SHA256(raw_body_bytes))
canonicalBytes = UTF8(join_fields_with_LF_without_final_LF)
tag = HMAC_SHA256(secret_for_client_and_key_id, canonicalBytes)
signature = BASE64URL_NO_PADDING(tag)
```

This is an **illustrative contract**, not a universal canonical request across all applications. If `Host`/authority, tenant, request content encoding, conditional headers, or other fields determine the action, they must be signed or fixed by trusted infrastructure. Never assume that signing the method alone makes it safe to omit URI/body.

### 4.1 Why does the method need its own position?

HMAC operates over byte sequences; it does not understand field names. An explicit canonical structure prevents mixing the method value with other components.

For example, two strings:

```text
request-hmac-v1
payments-api-prod
GET
/v1/orders/ORD-1001
...
```

and:

```text
request-hmac-v1
payments-api-prod
DELETE
/v1/orders/ORD-1001
...
```

differ at least on the method line; hence a valid HMAC for GET **cannot become** a valid HMAC for DELETE while the remaining bytes stay the same.

When joining fields with LF, the server must prohibit CR/LF inside individual fields or use a consistently specified length-prefixed/escaped format. Otherwise string concatenation can create field ambiguity.

### 4.2 Do not coerce method to GET just for sharing a handler

Some frameworks handle HEAD by reusing GET's handler, or route `GET /resource` and `HEAD /resource` to the same business code. **Sharing a handler does not make the HTTP methods identical.** A signature for HEAD must sign `HEAD` when the real request method is HEAD, unless a separate contract is explicitly designed and risk-analyzed.

Likewise, the same method with different targets (e.g., `POST /v1/transfers` and `POST /v1/refunds`) must produce different canonical bytes. Signing **both** method and URI is required to guard the action boundary.

### 4.3 Do not infer the method from body or signature headers

A common bug:

```text
server receives a header X-Signed-Method: GET
server signs/verifies over X-Signed-Method
server actually processes an HTTP DELETE request
```

In that case, the MAC matches the claimed `GET` value while the backend executes `DELETE`. If a protocol transmits a copy of the method in a header, the verifier must **match it exactly against the real method** before accepting. By default, eliminate the need for such a duplicate header and read the method from the trusted request object at the verification boundary.

## 5. Threat model when the HTTP method is unsigned or misinterpreted

| Situation | Exploit technique or root cause | What can happen | Countermeasure |
| --- | --- | --- | --- |
| Method not signed | MAC covers only path/body/timestamp | Swap GET to DELETE with old tag | Sign real method in canonical request |
| Sign client-asserted method | `X-Signed-Method: GET` on a DELETE request | MAC valid for wrong field | Match against effective method or drop duplicate header |
| Auto-uppercase all methods | `get` becomes `GET` after normalization | Two distinct requests treated as one | Exact token match per contract; reject unfamiliar methods |
| Method override | `X-HTTP-Method-Override: DELETE` inside a POST | Backend may run DELETE after POST HMAC check | Disable unnecessary overrides; verify effective method |
| Form method override | Body has `_method=DELETE` and framework reroutes | Request signs POST yet executes DELETE | Control filter order; disallow overrides on signed endpoints |
| Proxy rewrites method | Gateway turns POST into PUT | Verifier signs one method, backend handles another | Align verification point and rewrite policy |
| HEAD -> GET handler fallback | Framework reuses handler | Confuses HEAD and GET during canonicalization | Read real method, not handler name |
| CORS preflight bypass | OPTIONS route exempted without constraints | Can create auth bypass if middleware misapplied | Exempt only valid preflights; still protect business methods |
| Unsupported extension method | Proxy/backend interpret a token differently | Parser differential or unexpected routing | Method allowlist; reject unsupported methods |
| Query/route changed with same method | Only method signed | Endpoint/action can be swapped | Sign raw target and impactful headers/body too |
| Replay verbatim request | Signed method stays unchanged | Valid HMAC yet operation runs again | Signed timestamp and atomic nonce store |
| Valid method and HMAC, unauthorized | Client validly signs DELETE without delete rights | Privilege escalation if unchecked | Authorize per client + resource + action |

**Note:** Someone lacking the secret generally cannot forge a new MAC for a different method. However, if the method is omitted from signing scope, they **need no new MAC**—they just keep the existing tag over the signed fields. That is a *signing coverage* flaw, not a flaw in the HMAC cryptographic primitive.

### 5.1 Method override requires an upfront policy decision

Some legacy systems allow sending POST yet handling it as PUT/DELETE via:

```http
POST /v1/orders/ORD-1001 HTTP/1.1
X-HTTP-Method-Override: DELETE
```

or:

```text
POST /form-endpoint
_method=DELETE
```

If the HMAC verifier runs **before** the override filter while the backend executes **after** the filter, a gap opens between "verified method" and "executed method."

Pick **one** testable policy:

1. **Preferred:** Do not support method override on HMAC APIs; reject override headers/fields at gateway and framework.
2. **If support is required:** Determine the unique effective method **before** canonicalization, bind both transport method and effective method into the signed data if required by contract, ensure verifier and router consume **the exact same verified value**, and verify middleware ordering.

Never accept "sign POST, execute DELETE" without a dedicated contract binding everything and testing that boundary.

### 5.2 OPTIONS, HEAD, and caching

- **OPTIONS/CORS:** A browser-generated preflight usually does not carry the application request's HMAC signature. Preflights can be handled on a separate branch **strictly for valid preflight requests**, never granting POST/DELETE authority just because OPTIONS is exempt. `Access-Control-Request-Method` describes the next request's intended method, **not** the current HTTP method.
- **HEAD:** Never automatically assign GET into the signed string just because the framework falls back to a GET handler.
- **Cache/CDN:** When caching exists, verify HMAC/identity at the proper point per contract and ensure cache keys, scope, tenant, and authorization cannot leak responses. "GET is cacheable" does not mean skipping authentication along the data-retrieval path.

## 6. HMAC verification flow with method in canonical request

```mermaid
flowchart TD
    A["HTTP request at verification point"] --> B{"Method syntactically valid and allowlisted?"}
    B -->|No| R["Reject"]
    B -->|Yes| C{"Method override / duplicate headers / ambiguous route?"}
    C -->|Yes| R
    C -->|No| D["Read raw target, signed headers, raw body"]
    D --> E["Lookup secret by client ID + key ID + audience"]
    E --> F{"Key active and compliant with policy?"}
    F -->|No| R
    F -->|Yes| G["Build canonical bytes with real method"]
    G --> H["HMAC(secret, canonical bytes)"]
    H --> I{"MAC bytes match?"}
    I -->|No| R
    I -->|Yes| J{"Signed timestamp within window?"}
    J -->|No| R
    J -->|Yes| K["Claim signed nonce once"]
    K --> L{"Fresh nonce and store definitely succeeded?"}
    L -->|"Duplicate / error / uncertain"| R
    L -->|Yes| M["Authorize by client, method, resource"]
    M --> N["Execute business logic and idempotency"]
```

**Order may be optimized for performance**, yet the final outcome must enforce every mandatory condition. If the key is missing, MAC fails, timestamp is stale, nonce is reused, replay store errors, or client lacks permission, the business handler must not run.

When selecting method and key, never treat self-asserted `X-Client-Id` or `X-Key-Id` as an authenticated identity. They only locate candidate keys permitted by policy. Only after MAC verification passes is the client identity authenticated and passed to authorization.

## 7. Java 17 hands-on: changing the method causes a MAC mismatch

The code below is a standalone JDK 17 demo. We sign a bodyless GET request and then try changing it to DELETE while keeping the same signature. This demonstrates the scenario where omitting the method from the canonical request becomes dangerous.

Illustrative contract of the program:

- Accepts allowlisted standard methods; **does not** uppercase input before verification.
- Uses the raw target from the request at the trust boundary, constrained to the example's character/percent-encoding limits.
- For an empty body without `Content-Type`, uses sentinel `-`; for JSON bodies, uses `application/json`.
- Signs version, audience, method, raw target, Content-Type, client ID, key ID, timestamp, nonce, and SHA-256 of raw body.
- HMAC-SHA256 produces a 32-byte tag; unpadded Base64URL encodes it to 43 characters.
- The demo checks only syntax and MAC; timestamp/nonce are not validated against a real replay store.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Set;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class MethodSignatureDemo {
    private static final String ALGORITHM = "HmacSHA256";
    private static final String AUDIENCE = "orders-api-prod";

    private static final Set<String> ALLOWED_METHODS =
            Set.of("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE");

    private MethodSignatureDemo() {}

    public record Request(
            String method,
            String rawTarget,
            String contentType,
            String clientId,
            String keyId,
            String timestamp,
            String nonce,
            byte[] body) {

        // Copy defensively so nobody mutates body after signing.
        public Request {
            body = body == null ? null : body.clone();
        }

        @Override
        public byte[] body() {
            return body == null ? null : body.clone();
        }
    }

    private static boolean validRawTarget(String value) {
        if (value == null || value.length() > 2048
                || !value.startsWith("/") || value.contains("#")) {
            return false;
        }
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            if (c <= 0x20 || c > 0x7e) return false;

            if (c == '%') {
                if (i + 2 >= value.length()
                        || !isAsciiHex(value.charAt(i + 1))
                        || !isAsciiHex(value.charAt(i + 2))) {
                    return false;
                }
                i += 2;
            }
        }
        return true;
    }

    private static boolean isAsciiHex(char c) {
        return (c >= '0' && c <= '9')
                || (c >= 'a' && c <= 'f')
                || (c >= 'A' && c <= 'F');
    }

    private static boolean validRequest(Request request) {
        if (request == null || request.body() == null
                || request.body().length > 1_048_576) {
            return false;
        }
        if (request.method() == null
                || !ALLOWED_METHODS.contains(request.method())
                || !validRawTarget(request.rawTarget())) {
            return false;
        }
        if (!"application/json".equals(request.contentType())
                && !"-".equals(request.contentType())) {
            return false;
        }
        if ("-".equals(request.contentType())
                && request.body().length != 0) {
            return false;
        }

        return request.clientId() != null
                && request.clientId().matches("[A-Za-z0-9._-]{1,64}")
                && request.keyId() != null
                && request.keyId().matches("[A-Za-z0-9._-]{1,64}")
                && request.timestamp() != null
                && request.timestamp().matches("[0-9]{10,12}")
                && validNonce(request.nonce());
    }

    private static boolean validNonce(String value) {
        if (value == null || !value.matches("[A-Za-z0-9_-]{22}")) {
            return false;
        }
        try {
            byte[] bytes = Base64.getUrlDecoder().decode(value);
            return bytes.length == 16
                    && Base64.getUrlEncoder().withoutPadding()
                            .encodeToString(bytes).equals(value);
        } catch (IllegalArgumentException invalid) {
            return false;
        }
    }

    private static byte[] canonicalBytes(Request request)
            throws GeneralSecurityException {
        if (!validRequest(request)) {
            throw new IllegalArgumentException("Invalid signed request");
        }

        byte[] body = request.body();
        String digest = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));

        String canonical = String.join("\n",
                "request-hmac-v1",
                AUDIENCE,
                request.method(), // Must be validated real method.
                request.rawTarget(),
                request.contentType(),
                request.clientId(),
                request.keyId(),
                request.timestamp(),
                request.nonce(),
                digest);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmac(byte[] secret, byte[] input)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(secret, ALGORITHM));
        return mac.doFinal(input);
    }

    private static String signForDemo(
            byte[] secret, Request request)
            throws GeneralSecurityException {
        byte[] tag = hmac(secret, canonicalBytes(request));
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(tag);
    }

    private static boolean verify(
            byte[] resolvedSecret, Request actual,
            String encodedSignature)
            throws GeneralSecurityException {
        if (resolvedSecret == null || resolvedSecret.length == 0
                || !validRequest(actual)
                || encodedSignature == null
                || !encodedSignature.matches("[A-Za-z0-9_-]{43}")) {
            return false;
        }

        byte[] provided;
        try {
            provided = Base64.getUrlDecoder()
                    .decode(encodedSignature);
        } catch (IllegalArgumentException malformed) {
            return false;
        }

        if (provided.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(provided)
                        .equals(encodedSignature)) {
            return false;
        }

        byte[] expected = hmac(
                resolvedSecret, canonicalBytes(actual));
        return MessageDigest.isEqual(expected, provided);
    }

    private static String newNonce(SecureRandom random) {
        byte[] bytes = new byte[16];
        random.nextBytes(bytes);
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(bytes);
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        SecureRandom random = new SecureRandom();
        byte[] secret = new byte[32];
        random.nextBytes(secret);

        String timestamp = Long.toString(
                Instant.now().getEpochSecond());
        byte[] emptyBody = new byte[0];
        String nonce = newNonce(random);

        Request get = new Request(
                "GET", "/v1/orders/ORD-1001",
                "-", "partner-01", "key-2026-11",
                timestamp, nonce, emptyBody);

        String originalTag = signForDemo(secret, get);
        Request delete = new Request(
                "DELETE", get.rawTarget(), get.contentType(),
                get.clientId(), get.keyId(),
                get.timestamp(), get.nonce(), get.body());

        Request lowercaseGet = new Request(
                "get", get.rawTarget(), get.contentType(),
                get.clientId(), get.keyId(),
                get.timestamp(), get.nonce(), get.body());

        Request otherTarget = new Request(
                "GET", "/v1/orders/ORD-9999",
                get.contentType(), get.clientId(), get.keyId(),
                get.timestamp(), get.nonce(), get.body());

        System.out.println("Original GET: "
                + verify(secret, get, originalTag));
        System.out.println("Changed to DELETE: "
                + verify(secret, delete, originalTag));
        System.out.println("Lowercase get: "
                + verify(secret, lowercaseGet, originalTag));
        System.out.println("Changed URI: "
                + verify(secret, otherTarget, originalTag));
        System.out.println("Exact replay (MAC only): "
                + verify(secret, get, originalTag));
    }
}
```

Save as `MethodSignatureDemo.java` and run:

```bash
javac MethodSignatureDemo.java
java MethodSignatureDemo
```

Expected output:

```text
Original GET: true
Changed to DELETE: false
Lowercase get: false
Changed URI: false
Exact replay (MAC only): true
```

Explanation:

- **Original GET:** Tag is computed using the right secret and GET's canonical bytes, so it matches.
- **Changed to DELETE:** The method line in canonical bytes differs from GET; the old tag cannot be used for DELETE.
- **Lowercase get:** The contract accepts only exact-case `GET`, never transforming `get`.
- **Changed URI:** Raw target is also signed, so the tag cannot be moved to another order.
- **Exact replay (MAC only):** The request retains every byte verbatim, so HMAC comparison still passes. A timestamp/nonce store must be added to block the second use.

**Demo limitations:** This is a core format and HMAC verifier. It does not perform real HTTP parsing, has no key resolver by client/key ID, does not reject duplicate headers, does not block gateway method overrides, does not verify timestamp/nonce, and does not check permissions. In production, the adapter must supply the **method and raw target actually processed by the backend**, and use the exact verified body bytes to avoid *time-of-check/time-of-use* discrepancies.

### 7.1 Safe MAC comparison and key protection

The sample uses a fresh `Mac` per calculation and compares bytes using `MessageDigest.isEqual` instead of a loop that exits on the first differing byte. Signature input is strictly constrained to unpadded Base64URL of a 32-byte HMAC-SHA256 tag.

The secret in the example is randomly generated **solely for the demo run**. In real deployments, use a secret manager/KMS or key store registered by `clientId + keyId + audience`; revoked key IDs must be rejected. Never hardcode secrets, log raw shared secrets or expected MACs, or loop through all keys until a MAC matches.

### 7.2 Example with POST and a body

For `POST /v1/transfers`, the canonical request still contains the method like GET, plus typically `Content-Type` and SHA-256 of the raw JSON body:

```text
request-hmac-v1
payments-api-prod
POST
/v1/transfers
application/json
billing-service
key-2026-11
<unix-timestamp>
<random-nonce>
<sha256-hex-of-raw-json-bytes>
```

If an attacker changes `POST` to `PUT` or `PATCH` while keeping the old tag, the MAC must fail. If they change the body while keeping the method, the MAC must also fail because the body digest is signed. If they only change a business header **omitted from the signing contract**, HMAC may not detect it; that is why you must audit every input influencing the action.

## 8. Gateways, frameworks, and method-handling boundaries

In real systems, requests traverse multiple layers:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant F as Method override filter
    participant V as HMAC Verifier
    participant B as Business handler
    C->>G: GET /v1/orders/ORD-1001 + HMAC
    G->>F: Forward HTTP protocol / route
    F->>V: Effective method per policy
    V->>V: Re-sign real method in canonical
    alt Method or tag mismatch
        V-->>C: Reject
    else Valid method and tag
        V->>B: Forward only authenticated request
        B->>B: Check permissions by method/resource
    end
```

Configuration review questions that must be answered explicitly:

- Does the verifier run **before or after** reverse-proxy rewrites and method-override filters?
- Does the API support `X-HTTP-Method-Override`, `X-Method-Override`, or form field `_method`? Can they be disabled on signed endpoints?
- If using Spring MVC/WebFlux or a servlet stack, does the verifier read the **real request's** method or a wrapper/router that already altered the method?
- Does the proxy map HTTP/2 `:method` to HTTP/1.1 methods accurately? Are there routes bypassing the HMAC verifier?
- Does CORS preflight OPTIONS have dedicated middleware, and could that route be abused to run business logic?
- Can a request signed as GET be silently redirected/rewritten into POST/DELETE by the backend?

**Principle:** The same signing contract must govern both where the MAC is computed and where authorization/execution occur. If the verifier checks `POST` while the backend runs `DELETE`, the signature no longer protects the action even though the HMAC primitive works properly.

### 8.1 Key rotation does not remove method binding

When transitioning from an old key to a new key, client and server may temporarily accept both during a defined transition period. Regardless of which key is used, the canonical request must still contain the method; there is no exception "old keys don't sign the method" if the endpoint requires method protection.

If changing the signing format—for example, v1 omitted the method while v2 signs it—that is a **protocol security change**. Issue a new profile/version, sunset the weak version, and disallow downgrades rather than auto-falling back to v1 when a v2 signature fails.

### 8.2 Replay and idempotency are independent of method binding

A `DELETE` request signed with the right method can still be replayed verbatim. To prevent replay, sign the timestamp and nonce, verify the window, and **claim the nonce atomically** in a store shared across instances.

For instance, with a ±300-second timestamp window, a request with a timestamp 300 seconds in the future can remain valid up to nearly **600 seconds after its earliest acceptance**. The nonce record TTL must cover that span plus an appropriate margin—e.g., 660 seconds when the time model permits. When the store times out or cannot confirm nonce freshness, **fail closed** and skip business execution.

For side-effecting operations, also sign a transaction ID or idempotency key and ensure idempotent business handling; nonces do not replace idempotency. Anyone holding a valid shared secret can still sign a fresh request with a fresh nonce, so authorization by method and resource remains mandatory.

## 9. Test matrix for method in signature

Test from unit level up through integration across the API gateway, covering both HTTP/1.1 and HTTP/2. Every case must verify **zero business side effects** when any mandatory check fails.

| Scenario | Modification on send | Expected result |
| --- | --- | --- |
| Baseline | GET with valid method, target, key, and signature | Valid HMAC; proceed to anti-replay, authorization |
| Swap GET -> DELETE | Keep GET tag | Invalid HMAC |
| Swap POST -> PUT | Keep POST body/target/tag | Invalid HMAC |
| Swap POST -> PATCH | Keep POST tag | Invalid HMAC |
| Lowercase method | `get` instead of `GET` | Rejected per allowlist |
| Unfamiliar extension method | `PURGE`, `PROPFIND` if unsupported by endpoint | Rejected |
| Whitespace/control in method | Invalid token or ambiguous parsing | Rejected at HTTP parser/boundary |
| Change URI, keep method | `/orders/A` -> `/orders/B` | Invalid HMAC if raw target is signed |
| Change query, keep method | `mode=preview` -> `mode=commit` | Invalid HMAC if query is signed |
| Body altered | Change `amount` while keeping tag | Invalid HMAC |
| Business header altered | Change signed Content-Type/tenant | Invalid HMAC or policy rejection |
| Duplicate signed header | Two `X-Client-Id`/`X-Timestamp` headers | Ambiguity rejected |
| HEAD fallback | Sign HEAD, framework uses GET handler | Verifier still checks HEAD; permissions match action |
| OPTIONS preflight | `Access-Control-Request-Method: DELETE` header | Handled per CORS policy; never executes DELETE |
| Override header | POST with `X-HTTP-Method-Override: DELETE` | Rejected if overrides banned; if allowed, must match signing contract |
| Form-field override | POST with `_method=DELETE` | Cannot alter method post-verification unbound |
| Proxy alters method | Ingress gets POST, backend sees PUT | Rejected or explicitly signed/controlled transformation |
| HTTP/2 -> HTTP/1.1 | `:method: POST` mapped to request line | Same method token and canonical semantics |
| Key rotation | Request uses expired key | Rejected even though method was signed properly |
| Replay intact request | Same method, nonce, signature | HMAC may match; nonce store rejects |
| Replay store outage | Claim timeout | Fail closed; business logic does not run |
| Unauthorized client | Valid POST/DELETE HMAC, wrong tenant | Authorization rejects |
| Valid client retry | Method unchanged, new nonce, same idempotency key | Does not duplicate business effects |

### 9.1 Golden test vectors per method

Maintain a fixed set of test vectors using **test secrets**. For each supported method, the vector should contain:

```text
version: request-hmac-v1
algorithm: HmacSHA256
key_bytes_hex: <test-secret-hex>
method: GET | HEAD | POST | PUT | PATCH | DELETE
raw_target: <exact-path-and-query>
signed_headers: <exact-bytes-or-contract-values>
body_bytes_hex: <exact-bytes>
canonical_utf8_hex: <expected-exact-bytes>
hmac_bytes_hex: <expected-tag>
signature_base64url: <expected-encoding>
```

Test vectors must be cross-verified across at least two implementations if clients use languages other than Java. If a Java client signs and the same Java verifier checks using the exact same buggy canonicalization function, both may still report "true" without catching contract mismatches against external systems.

### 9.2 Procedure for debugging method mismatches

When signatures diverge across a gateway, compare:

1. The method **on the wire** at the client, the method received by ingress/gateway, and the method actually processed by the backend.
2. Middleware/filter ordering: method override, routing, authorization, HMAC verification.
3. Canonical request bytes (with test secrets and non-sensitive payloads) at each hop; check the method line first.
4. Raw target, percent-encoding, query, Host/authority, signed headers, and body hash; the method may match while another field differs.
5. Key ID, key validity, algorithm/profile, signed timestamp, and nonce.
6. Replay store and authorization if HMAC already passed yet the API still rejects.

Never log secrets, expected raw HMACs, or full sensitive payloads in live environments. Use correlation IDs, structured error codes, and scrubbed tracing.

## 10. Applied exercises

**Exercise 1 — Omitting method from canonical:** In the demo program, create an experimental signing helper that leaves the method line out of the canonical string. Sign GET and then verify the same tag against DELETE at the same URI/body. Observe the risk and explain why this is a signing-contract bug, not an HMAC-SHA256 bug.

**Exercise 2 — Casing and allowlist:** Test `GET`, `get`, `GeT`, `PATCH`, and an extension method. Write out which methods the API allows. Why can auto-uppercasing before signing conceal ambiguity?

**Exercise 3 — Method override:** Use a test gateway or framework enabling `X-HTTP-Method-Override`. Send a signed POST accompanied by an override header to DELETE. Identify where to place the verifier so the verified method matches the executed business method; compare with **disabling overrides**.

**Exercise 4 — HEAD and OPTIONS:** Build an endpoint sharing a handler between GET and HEAD, then try signing both methods. For OPTIONS preflight, show that `Access-Control-Request-Method` is not treated as the actual method.

**Exercise 5 — HTTP/2 via gateway:** Sign an HTTP/2 request with `:method: POST` and `:path: /v1/transfers`; proxy it to HTTP/1.1. Verify canonical target, Content-Type, and body digest—not just the method.

**Exercise 6 — Replay and authorization:** Sign a valid DELETE and replay the exact request: HMAC may pass, while the nonce store must reject. Build a new DELETE with a fresh nonce using a client lacking delete permissions; authorization must reject.

## 11. Self-check questions

1. If you sign only URI, timestamp, and body hash without the method, what can happen when GET is changed to DELETE?
2. Why must the HTTP method come from the real request at the trust boundary instead of a client-sent `X-Signed-Method` header?
3. Are `GET` and `get` automatically equivalent? How should a signing contract control them?
4. In HTTP/2, where is the method represented and what needs attention when translating to HTTP/1.1?
5. Why can HEAD and GET share a handler yet should not share a signature by default?
6. If an `X-HTTP-Method-Override` filter exists, how does its ordering relative to the HMAC verifier affect security?
7. Is signing only the method without raw target, query, or body enough to protect an action?
8. Is a request with a valid method and HMAC already protected against replay?
9. During key rotation, can signing the method be skipped on old keys for compatibility?
10. Do a valid HMAC and nonce for a DELETE mean the client is permitted to delete that resource?

**Key takeaway:** The HTTP method is **a core part of the authenticated action**. In HMAC HTTP authentication, the server must validate the real method, place it into canonical bytes alongside URI and meaningful headers/body, and verify the tag using the right shared secret. Never let proxies, method overrides, framework routing, or client headers cause the signed method to diverge from the executed method. Even a valid signature must pass timestamp/nonce anti-replay checks and independent authorization.
