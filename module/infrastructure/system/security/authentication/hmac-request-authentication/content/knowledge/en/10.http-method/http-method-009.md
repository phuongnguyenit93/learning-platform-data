# Unsupported Methods

## 1. Context: HTTP method is part of the authenticated request

In HTTP, the **method** indicates the action the client wants to perform on a resource—for example, `GET` reads data, `POST` creates or submits an operation, `PUT` replaces a resource representation, `PATCH` applies a partial update, and `DELETE` requests deletion. An API does not necessarily support all of those methods on every endpoint.

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, client and server use a shared secret to sign/verify a **canonical request** containing the HTTP method, URI, selected headers, and body or body hash per contract. The question of this lesson is: **what must the server do when a request uses a method unsupported by the endpoint, even when the HMAC is valid?**

Suppose a service allows only:

```text
POST /v1/transfers             Create a transfer request
GET  /v1/transfers/tr-101      View a transfer request
```

A client sending `PUT /v1/transfers` or `DELETE /v1/transfers/tr-101` must be rejected under method policy, **not because the HMAC algorithm fails to compute**. Even if the caller holds a valid secret and signs a fresh `DELETE` request, **succeeding in authentication does not grant permission to use an unimplemented method**.

Learning objectives:

- Distinguish syntactically valid HTTP methods, methods unsupported by the server, methods disallowed by the endpoint, and methods forbidden by authorization.
- Explain common responses: `400`, `404`, `405 Method Not Allowed`, `501 Not Implemented`, `401`, and `403`.
- Understand why the HTTP method must be in the HMAC signature input and why `post` must not be auto-converted to `POST` before checking.
- Design allowlist enforcement at gateway, router, and service without creating authentication bypasses.
- Identify method overrides, automatic `HEAD`/`OPTIONS` support, CORS preflight, and proxy method rewriting.
- Practice Java 17, testing timestamp/nonce, key rotation, and distinguishing authentication from authorization.

## 2. "Unsupported" can mean different things

First separate **server level**, **resource/endpoint level**, **authentication level**, and **authorization level**.

| Situation | Meaning | Typical response |
| --- | --- | --- |
| Method token is invalid HTTP syntax | Request is rejected by parser | `400 Bad Request` or rejected immediately by HTTP server during parsing |
| Server does not recognize/support implementing that method globally | E.g., API has no implementation for an arbitrary extension method | `501 Not Implemented` |
| Server supports the method, but the **target resource disallows** it | Server supports `PUT` elsewhere, yet `PUT /v1/transfers` is not declared | **`405 Method Not Allowed`**, with `Allow` |
| No matching resource/route exists, even for other methods | Path does not exist or is unpublished | Usually `404 Not Found` |
| HMAC credential failed authentication | Missing signature, wrong key ID, HMAC mismatch, invalid nonce/timestamp | Usually `401 Unauthorized` |
| Authenticated, yet **principal lacks permission** for a valid action on the resource | E.g., `DELETE` route exists, but account only has `transfers:read` | **`403 Forbidden`** |
| Gateway blocks method per security policy before router | Method banned at ingress, even if service/framework understands it | Per API contract, usually `405`, `403`, or appropriate block response; must be consistent |

### 2.1. `405 Method Not Allowed`

`405` indicates that **the method is known to the server, but does not apply to the target resource**. Example:

```http
PUT /v1/transfers HTTP/1.1
Host: api.example.test
X-Client-Id: merchant-42
X-Signature: <signature>
```

If `/v1/transfers` allows only `POST`, the response may be:

```http
HTTP/1.1 405 Method Not Allowed
Allow: POST
Content-Type: application/problem+json

{"title":"Method Not Allowed","status":405}
```

Under HTTP semantics, a server generating a `405` response must send an **`Allow`** field listing the methods currently supported by that resource. This value must reflect **actual** routing and behavior, not merely a wish list in documentation. If a framework layer automatically enables `HEAD` or `OPTIONS`, verify carefully whether they are truly supported or disabled.

**Security note:** `Allow` can disclose internal route capabilities. For sensitive APIs, policy may require authenticating before disclosing route information, or returning responses that hide resource existence per contract. Ordering decisions must be consistent between gateway and backend; never use returning `405` as an excuse to skip authentication for another operation.

### 2.2. `501 Not Implemented` is not another version of `405`

`501` fits when the server **does not recognize or support executing the method** globally. For instance, an HTTP server implementing only `GET`/`POST` that receives a syntactically valid extension method `FROB` may return `501`, depending on implementation.

Do not return `501` merely because `PUT` is disallowed on **one endpoint** when the application supports `PUT` on another endpoint. That case fits `405` better.

### 2.3. `401` and `403` do not mean "method unsupported"

If a resource supports `DELETE` yet the caller **fails to present a valid signature**, the failure is **authentication**. If the caller authenticates successfully yet the principal lacks `transfers:delete` scope, the failure is **authorization**. Only when the method itself is unsupported by the resource is it a `405` decision.

Never deduce "has valid HMAC" means "must allow all HTTP methods." HMAC answers **who is using a credential**, not which methods the API supports or what permissions the caller holds.

## 3. HTTP methods are case-sensitive tokens

Under HTTP semantics, **method tokens are case-sensitive**. `POST`, `Post`, and `post` are not three equivalent spellings of the same HTTP method. Common methods are written in **uppercase by convention**, yet that does not permit the verifier to auto-convert any value to uppercase and treat the original request as carrying `POST`.

Compare:

```text
POST /v1/transfers   -> POST method that the endpoint may support
post /v1/transfers   -> different valid token, not POST
PoSt /v1/transfers   -> different valid token, not POST
```

Some libraries or gateways may auto-normalize or reject unusual method tokens before the handler sees them. A safe design:

1. Validate the **actually received** method against HTTP syntax at ingress.
2. Accept only **exact-case** methods published in the allowlist; for typical APIs, allowed tokens are uppercase.
3. Put **that exact method** into the canonical request and never alter it after signing/verifying.
4. If a proxy must translate methods, establish an explicit transformation contract; never let verifier and router see two different methods.

Typical mistake:

```java
// Should not be used to turn arbitrary network methods into a signed method.
String methodForSignature =
        requestMethod.toUpperCase(java.util.Locale.ROOT);
```

If the verifier computes HMAC for `POST` while the backend dispatches on a different method, the binding between signature and executed behavior breaks. **Never modify inputs to make a signature pass**: reject tokens outside the allowlist or apply a single canonicalization protocol tested across all layers.

## 4. Why must the method be in the canonical request?

Suppose an HMAC contract signs only path and body:

```text
/v1/transfers
SHA256({"transferId":"tr-101","amount":250000})
```

A signature over this string **does not distinguish** `POST /v1/transfers` from `DELETE /v1/transfers` or `GET /v1/transfers`. If the API exposes multiple methods on the same path, or a gateway applies method override, a request can be switched to another action without changing the signature.

A sound contract binds the method into the input:

```text
canonical = METHOD + LF
          + RAW_PATH + LF
          + RAW_QUERY + LF
          + SIGNED_HEADERS + LF
          + SHA256_HEX(BODY_BYTES)

tag = HMAC_SHA256(sharedSecret, UTF8(canonical))
```

Changing `POST` to `DELETE` **while keeping the old tag** must fail HMAC. Conversely, if a sender **holds the shared secret** and re-signs a `DELETE` request, the HMAC may pass cryptographically; the router must still check whether the method is supported and authorization must decide permission to execute.

### 4.1. Illustrative contract HTTP-HMAC-METHOD-V1

Self-contained example for endpoint `POST /v1/transfers?currency=VND`. Lines are joined with **LF (`\n`)**, no trailing LF; the whole string is encoded in **UTF-8** before computing HMAC-SHA256:

```text
HTTP-HMAC-METHOD-V1
POST
/v1/transfers
currency=VND
authority:api.example.test
content-type:application/json
x-client-id:merchant-42
x-key-id:k-2026-11
x-timestamp:<unix-seconds>
x-nonce:<unique-random-nonce>
<lowercase-sha256-hex-of-exact-body-bytes>
```

That is **11 lines**. Values in angle brackets are **placeholders**, not directly runnable signing vectors. The body digest line has exactly 64 lowercase hex characters when using SHA-256.

| Component | How included in contract |
| --- | --- |
| Domain/version | `HTTP-HMAC-METHOD-V1` line to distinguish the contract |
| **Method** | Preserves **exact-case** method token permitted by the endpoint |
| Raw path/query | Captured at the agreed verification point; no auto-rewrites/URL-decoding |
| Authority | Normalized from trusted ingress source; used for tenant/routing binding |
| Content-Type | Signed header; demo accepts only `application/json` |
| Client ID / Key ID | Signed headers, also bound to credential in trusted store |
| Timestamp / nonce | Signed headers checked separately for freshness/replay |
| Body digest | SHA-256 of exact agreed body bytes before parsers alter content |

**This is solely an instructional contract, not a mandatory standard.** A real API must specify URI encoding, duplicate headers, whitespace, HTTP authority, query, empty body, content codings, and per-route method sets. You cannot merely say "sign the HTTP method" while ignoring details that can make client and server compute different bytes.

### 4.2. Why not sign a method name "inferred" from the route?

For example, middleware might take a route handler name like `createTransfer` and substitute it for the method in the input. If the gateway rewrites `PUT` to `POST` before the handler, two distinct requests could hit the same route and produce the same signed string. The contract must bind **the request method published by the system for verification**, and any transformation before calling the verifier must be explicitly designed.

When both original method and effective method need protection (in apps permitting overrides), **both** can be placed into a versioned contract. The simpler, safer path for HMAC APIs in this lesson is to **disable method override completely**.

## 5. At which layers should unsupported methods be blocked?

```mermaid
flowchart TD
    A["HTTP request arrives at gateway"] --> B{"Method token syntactically valid?"}
    B -- "No" --> F400["400 / parser reject"]
    B -- "Yes" --> C{"Does server recognize method?"}
    C -- "No" --> F501["501 or policy reject"]
    C -- "Yes" --> D{"Path/resource exists?"}
    D -- "No" --> F404["404"]
    D -- "Yes" --> E{"Method allowed by route?"}
    E -- "No" --> F405["405 + Allow per policy"]
    E -- "Yes" --> H["Lookup credential, build canonical request"]
    H --> I{"Valid HMAC? Key active?"}
    I -- "No" --> F401["401"]
    I -- "Yes" --> J{"Timestamp + nonce valid?"}
    J -- "No" --> F401
    J -- "Yes" --> K["Verified principal"]
    K --> L{"Authorized for scope/resource?"}
    L -- "No" --> F403["403"]
    L -- "Yes" --> M["Idempotency + business logic"]
```

The flowchart shows **one approach**: validating syntax and route/method before HMAC verification, saving cryptographic cost on requests guaranteed not to run. This is **not the single mandatory order** for all APIs. For sensitive resources, implementations may authenticate before revealing routes or `Allow` headers; whichever order is chosen, guarantee that:

- **Unsupported** methods never execute business logic.
- No "authenticated" principal is created from a self-asserted client ID.
- The method never changes between the HMAC verifier and the router/business layer.
- Signatures omitting the method from the canonical request are never accepted.
- A client's nonce is never claimed from a forged request before HMAC passes.
- Returning `405` is never treated as proof that the request was authenticated.

### 5.1. Separating gateway and service policies

**Gateway:** should reject unexpected methods, restrict unused dangerous methods, and protect against request smuggling. Obtain a trusted method source from the HTTP parser and avoid altering methods before verification without a contract.

**Router/service:** should enforce **per-endpoint** allowlists matching exact path patterns. `GET /v1/transfers/tr-101` may be allowed while `DELETE` is rejected; `POST /v1/transfers` is allowed while `PUT` has no route.

**Authorization:** after authn succeeds, check scopes/permissions for the route and resource—such as `transfers:create`, `transfers:read`; a method permitted by the router does not mean the credential is authorized to invoke it.

To prevent bypass paths, ingress and backend rules must stay aligned on **effective method** and routes. The backend must not expose direct access to sensitive endpoints bypassing the gateway unless it enforces an independent trusted authentication boundary.

### 5.2. Per-resource method allowlists, not just global

A single global allowlist like `{GET, POST, PUT, PATCH, DELETE}` is **insufficient**: it still allows `DELETE` on every route if code fails to check further. Combine layers:

```text
Global capability:
  GET, HEAD, POST, PUT, PATCH, DELETE, OPTIONS

Route policy:
  /v1/transfers                 -> POST
  /v1/transfers/{transferId}    -> GET
  /v1/health                    -> GET

Authorization policy (post-authentication):
  merchant-42 + POST /v1/transfers -> transfers:create
  merchant-42 + GET /v1/transfers/{id} -> transfers:read + owner check
```

**Never** reflect a principal's permissions into the `Allow` header as though they were the resource's actual supported methods; `Allow` reflects methods the resource supports, while authorization can prevent a principal from using some of them.

## 6. Java 17: method control gate and HMAC method binding

The following Java code is a **servlet-framework-independent model** illustrating two tasks: (1) syntax/token + method/route allowlist checks; (2) putting the exact method into canonical HMAC input. `RequestData` inputs must be constructed by an HTTP adapter from the actually received request **before** middleware rewrites method/path. The code does not replace real parsers, credential stores, nonce stores, or authorization.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacMethodBoundary {
    private static final String ALGORITHM = "HmacSHA256";
    private static final Set<String> IMPLEMENTED = Set.of(
        "GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS");

    // Exact-path demo; production must use a trusted route matcher.
    private static final Map<String, Set<String>> ALLOWED = Map.of(
        "/v1/transfers", Set.of("POST"),
        "/v1/transfers/tr-101", Set.of("GET")
    );

    public record Decision(int status, String allowHeader) {
        public boolean accepted() { return status == 0; }
    }

    public record RequestData(
        String method,
        String rawPath,
        String rawQuery,
        String authority,
        String contentType,
        String clientId,
        String keyId,
        String timestamp,
        String nonce,
        byte[] body
    ) {}

    private HmacMethodBoundary() {}

    // HTTP field token tchar syntax; method is a case-sensitive token.
    private static boolean token(String method) {
        if (method == null || method.isEmpty() || method.length() > 32) {
            return false;
        }
        String symbols = "!#$%&'*+-.^_`|~";
        for (int i = 0; i < method.length(); i++) {
            char c = method.charAt(i);
            boolean letter = c >= 'A' && c <= 'Z'
                          || c >= 'a' && c <= 'z';
            boolean digit = c >= '0' && c <= '9';
            if (!letter && !digit && symbols.indexOf(c) < 0) {
                return false;
            }
        }
        return true;
    }

    public static Decision methodDecision(String method, String rawPath) {
        if (!token(method)) {
            return new Decision(400, "");
        }
        if (!IMPLEMENTED.contains(method)) {
            // Valid token, but service implements it nowhere.
            return new Decision(501, "");
        }

        Set<String> allowedForPath = ALLOWED.get(rawPath);
        if (allowedForPath == null) {
            return new Decision(404, "");
        }
        if (!allowedForPath.contains(method)) {
            // Servlet/API adapter must emit Allow when returning 405.
            return new Decision(405,
                    String.join(", ", new TreeSet<>(allowedForPath)));
        }
        return new Decision(0, "");
    }

    private static String oneLine(String s) {
        if (s == null || s.indexOf('\r') >= 0 || s.indexOf('\n') >= 0) {
            throw new IllegalArgumentException("Invalid signed component");
        }
        return s;
    }

    public static byte[] canonicalBytes(RequestData r)
            throws GeneralSecurityException {
        if (r == null || r.body() == null) {
            throw new IllegalArgumentException("Missing request/body");
        }
        if (!methodDecision(r.method(), r.rawPath()).accepted()) {
            throw new IllegalArgumentException("Unsupported method/route");
        }
        // HTTP adapter must validate method/raw path/query, signed
        // header uniqueness, authority, and content codings completely.
        String query = r.rawQuery() == null ? "" : r.rawQuery();
        String bodyHash = HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(r.body()));

        String text = String.join("\n",
            "HTTP-HMAC-METHOD-V1",
            oneLine(r.method()),  // DO NOT convert to uppercase.
            oneLine(r.rawPath()),
            oneLine(query),
            "authority:" + oneLine(r.authority()),
            "content-type:" + oneLine(r.contentType()),
            "x-client-id:" + oneLine(r.clientId()),
            "x-key-id:" + oneLine(r.keyId()),
            "x-timestamp:" + oneLine(r.timestamp()),
            "x-nonce:" + oneLine(r.nonce()),
            bodyHash
        );
        return text.getBytes(StandardCharsets.UTF_8);
    }

    public static byte[] hmac(byte[] secret, byte[] input)
            throws GeneralSecurityException {
        if (secret == null || secret.length < 32) {
            throw new IllegalArgumentException("Invalid secret");
        }
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(secret, ALGORITHM));
        return mac.doFinal(input);
    }

    public static String sign(RequestData r, byte[] secret)
            throws GeneralSecurityException {
        return Base64.getUrlEncoder().withoutPadding()
            .encodeToString(hmac(secret, canonicalBytes(r)));
    }

    public static boolean verify(
            RequestData r, byte[] secret, String suppliedSignature)
            throws GeneralSecurityException {
        if (suppliedSignature == null
                || !suppliedSignature.matches("[A-Za-z0-9_-]{43}")) {
            return false;
        }
        byte[] received;
        try {
            received = Base64.getUrlDecoder().decode(suppliedSignature);
        } catch (IllegalArgumentException ex) {
            return false;
        }
        if (received.length != 32) return false;
        String encoded = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(received);
        if (!encoded.equals(suppliedSignature)) return false;

        byte[] expected = hmac(secret, canonicalBytes(r));
        return MessageDigest.isEqual(expected, received);
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        byte[] secret = new byte[32];
        new SecureRandom().nextBytes(secret); // For lab use only.

        RequestData allowed = new RequestData(
            "POST",
            "/v1/transfers",
            "currency=VND",
            "api.example.test",
            "application/json",
            "merchant-42",
            "k-2026-11",
            "1790000000", // Illustrative timestamp, not valid by default.
            "Rk8t15Yv0jOa8Pn6",
            "{\"transferId\":\"tr-101\",\"amount\":250000}"
                .getBytes(StandardCharsets.UTF_8)
        );

        if (!methodDecision(allowed.method(), allowed.rawPath()).accepted()) {
            throw new AssertionError("POST must be supported");
        }

        String tag = sign(allowed, secret);
        if (!verify(allowed, secret, tag)) {
            throw new AssertionError("Valid tag must pass");
        }

        Decision unsupported = methodDecision("PUT", "/v1/transfers");
        if (unsupported.status() != 405
                || !"POST".equals(unsupported.allowHeader())) {
            throw new AssertionError("Expect 405 and Allow: POST");
        }

        // Must not canonicalize PUT into POST to reuse a tag.
        Decision lowerCase = methodDecision("post", "/v1/transfers");
        if (lowerCase.accepted()) {
            throw new AssertionError("Method token is case-sensitive");
        }
    }
}
```

### 6.1. Limitations to state clearly

- Routes in the example use **exact paths** for readability. Production requires a proper route matcher handling path variables, trailing slashes, percent-encoding, and post-proxy request targets.
- `methodDecision` picks **400/501/404/405 per demo policy**, not claiming every HTTP stack must return the exact same codes in all cases. The HTTP server may block unknown methods before Java even sees the request.
- The code checks global methods before routes; `post` differs from `POST` and is treated as an unimplemented method. Never uppercase `post` to merge it into `POST`.
- The sample signing contract treats a query without `?` and an empty query identically; APIs needing to distinguish them must add an explicit rule.
- `oneLine` blocks only CR/LF and null, which is **not** enough to stop duplicate headers, inconsistent percent-encoding, disallowed authorities, oversized bodies, differing content codings, or request smuggling. The HTTP adapter/gateway must enforce those first.
- `verify` checks cryptography over already normalized bytes only. A real application must verify client ID + key ID against a **trusted credential store**, key status, timestamp, nonce, and authorization before execution.
- `Mac` holds mutable internal state, so the example creates a fresh instance per computation. Never share a single `static Mac` across threads.
- JCA `NoSuchAlgorithmException` or `InvalidKeyException` is never an excuse to skip HMAC or fall back to weaker algorithms. The system must fail closed if the verifier malfunctions.

### 6.2. When a method is already rejected, should HMAC still be checked?

You may **reject early** `PUT /v1/transfers` with `405` without computing HMAC if policy does not require authentication before disclosing routes. Yet never consider that request authenticated and **never execute business logic**. On sensitive routes, you can authenticate early before deciding whether to expose `405`/`Allow`. Either way, prevent requests from bypassing via another routing path.

Also never record a client's nonce merely upon seeing an `X-Nonce` header on an unverified request; someone without the secret could use forged requests to consume another client's nonces. Claim the nonce atomically only after HMAC verification passes per authentication policy.

## 7. Method override: a dangerous bypass path

Quite a few frameworks support "method override," for example:

```http
POST /v1/transfers/tr-101 HTTP/1.1
Host: api.example.test
X-HTTP-Method-Override: DELETE
Content-Type: application/json
X-Signature: <signature-of-POST>
```

Another variant uses query `?_method=DELETE` or form field `_method=DELETE`. Problems arise when:

1. Client or attacker sends **`POST`** on the wire.
2. HMAC verifier signs/verifies **`POST`**.
3. Downstream middleware reads the override and executes **`DELETE`**.
4. Router and authorization layers may apply policies different from the signed method.

If the override is not bound into the signature and policy, a valid `POST` tag can be reused with a **different effective action**.

**Recommendation for HMAC APIs:** disable method override unless genuinely required. Also reject `X-HTTP-Method-Override`, `X-Method-Override`, `_method` form fields, or similar mechanisms right at the ingress layer so internal middleware cannot re-enable them. Do not merely strip the header at the backend after middleware has already changed routing.

If business needs force intentional override support, version the signing contract to **bind original method, effective method, and override signal** into the signature input; check authorization on the **effective method** and ensure gateway, verifier, and router share the exact same interpretation. This is substantially more complex than a "no overrides" policy.

### 7.1. Proxy rewriting methods before or after verification

```mermaid
flowchart LR
    C["Client sends signed POST"] --> G["API Gateway"]
    G --> V["HMAC verify"]
    V --> S["Backend router"]
    G -. "Rewrite POST -> DELETE before verify?" .-> E["Canonical mismatch / policy ambiguity"]
    V -. "Override after verify?" .-> F["Signature no longer binds action"]
```

A gateway may route through an adapter translating HTTP/1.1 to HTTP/2, yet it **must never silently change method meaning** while claiming HMAC protects the original request. If transformations exist, explicitly define the verification point and actual inputs in the contract.

A straightforward operational pattern: **verify the received method at public ingress prior to any rewrite**, forward the verified principal and validated action/route over a trusted internal channel, while the backend independently enforces authorization. Never trust `X-Verified-Client`, `X-Original-Method`, or forwarded headers supplied by external clients.

## 8. Special cases: HEAD, OPTIONS, TRACE, and CONNECT

### 8.1. HEAD and automatic GET mapping

`HEAD` requests metadata identical to `GET` except the server **sends no body content in the HEAD response**. Many frameworks automatically provide `HEAD` handling for `GET` routes; some invoke the same handler and discard the response body.

In HMAC, `HEAD` remains a method **distinct from `GET`**, so the canonical requests for the two methods must differ:

```text
GET  /v1/transfers/tr-101    -> input contains "GET"
HEAD /v1/transfers/tr-101    -> input contains "HEAD"
```

If you do not intend to support `HEAD`, check whether your framework/gateway enables it automatically and disable or block it at the proper layer. If supported, list `HEAD` explicitly in routing/`Allow` and design appropriate authentication/authorization. Never allow a `GET` signature to authenticate a `HEAD` request merely because they share a handler.

### 8.2. OPTIONS and CORS preflight

A browser may send a **CORS preflight**:

```http
OPTIONS /v1/transfers HTTP/1.1
Origin: https://merchant.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-signature,x-client-id
```

This is **not** a `POST` request. The actually received HTTP method is `OPTIONS`; `Access-Control-Request-Method: POST` merely declares the method the browser **plans** to use after preflight succeeds.

CORS preflight typically carries no HMAC credential for the business request. A server may allow `OPTIONS` through a **dedicated CORS handling path**, with proper Origin, method, and header policies, **establishing no verified principal and executing no business logic**. The subsequent actual `POST` request must still pass full HMAC, timestamp/nonce, and authorization checks. CORS is not an API authentication mechanism.

If CORS is unused or preflight is unsupported on an endpoint, respond per explicit policy and never treat `Access-Control-Request-Method` as the signed method.

### 8.3. TRACE, CONNECT, and extension methods

- `TRACE` provides HTTP-level diagnostic loop-back and is normally disabled on application APIs due to data/policy disclosure risks.
- `CONNECT` is primarily used to establish proxy tunnels; business APIs generally do not implement this method.
- `PATCH`, `PROPFIND`, `PURGE`, and other extension methods do not become valid merely because an HTTP parser accepts them as tokens.

You must **define the system's exact capabilities and allowlists**. Global policy can disable unused methods; each endpoint also needs a concrete allowlist. Depending on server and routing, requests may receive `405`, `501`, or another blocking response. Never assume every unknown method must yield `405` or every rejected method must yield `501`.

### 8.4. GET with a body and unexpected Content-Type

Request content semantics for `GET` are not generally defined as a substitute for standard parameter passing. An API may reject `GET` carrying a body, or publish an explicit policy. If the backend actually consumes a body in `GET`, that body must be protected by the signing contract; if the backend ignores the body while a gateway routes on it, semantic discrepancies emerge.

With HMAC, do not arbitrarily "omit body from input because the method is GET" when a framework or handler can still read the body. Define **per-method/endpoint request schemas and body policies**, enforcing them consistently before granting access.

## 9. Replay protection, key rotation, and authorization in method decisions

### 9.1. Timestamp and nonce

HMAC-SHA256 only confirms the signed data matches the secret; a valid `POST` request can still be **replayed** if the server checks only the MAC. Add `X-Timestamp` and `X-Nonce` to the canonical input and then:

- Reject timestamps outside the published freshness window, e.g., skewed more than ±300 seconds from server clock.
- After HMAC passes, claim the nonce **atomically** per client (and appropriate key scope) in a store shared across instances, with a TTL covering how long the request remains acceptable.
- Never treat "unsupported method" as a reason to drop nonces on another business operation. Never claim nonces using unverified forged requests before HMAC passes.

If a secret is compromised, an attacker can sign **new** requests with fresh timestamps/nonces; revoke the credential rather than merely tightening the replay window.

### 9.2. Key rotation

`X-Key-Id` must be bound in the input; the server looks up the credential record matching `(clientId, keyId)`, environment, and algorithm. Scheduled rotation may provide a transition window between old and new keys. When **secret compromise is suspected**, the old key must be marked `REVOKED` and rejected across all verifiers/caches.

Even when a new key is valid, it **does not expand the HTTP methods supported by an endpoint**. Keys relate only to proving credentials; method policy and authorization are separate controls.

### 9.3. Authorization and least privilege

Example:

| Authenticated principal | Endpoint/method supported by route | Principal permissions | Outcome |
| --- | --- | --- | --- |
| `merchant-42` | `POST /v1/transfers` | `transfers:create` | May proceed when business conditions pass |
| `merchant-42` | `GET /v1/transfers/tr-101` | `transfers:read` and owner | Can read |
| `merchant-73` | `GET /v1/transfers/tr-101` | `transfers:read` but not owner | **403** or concealed per policy |
| `merchant-42` | `DELETE /v1/transfers/tr-101` | Any scope | **405** if resource does not support DELETE |
| Unauthenticated caller | `POST /v1/transfers` | No principal established | **401** |
| Any caller | `PUT /v1/transfers` | Irrelevant when route unsupported | **405** per example policy |

**Do not confuse them:** `405` is a method/resource policy, while `403` is an **authenticated** principal's permission. In systems requiring endpoint concealment, ordering and response codes may differ to avoid leaking routing, yet permissions and execution capabilities must still be protected consistently.

### 9.4. Idempotency does not replace method policy

`GET` is defined as safe under HTTP semantics; `PUT` and `DELETE` are idempotent under protocol semantics, whereas `POST` carries no general idempotency guarantee. Yet *method characteristics* do not replace business controls. For `POST /v1/transfers`, use an `Idempotency-Key` or transfer ID to prevent duplicate transfer execution during valid client retries. Bind the idempotency key to signed data or an equivalent trusted mechanism.

An unsupported method cannot be "permitted" merely because it is idempotent, and a permitted method does not prevent replay without timestamps/nonces.

## 10. Hands-on lab and test matrix

Set up a test HTTP API with a gateway and backend, exposing two routes: `POST /v1/transfers` and `GET /v1/transfers/{id}`. Use test secrets generated with `SecureRandom`, never production keys. The signing contract includes exact-case method, raw URI/query, selected headers, body digest, timestamp, and nonce.

### 10.1. Testing procedure

1. Confirm the router returns `405` and proper `Allow` for a known method unsupported by the route.
2. Capture the exact method before gateway rewrites; verify it appears in canonical bytes.
3. Sign a valid method request, then alter the method **while keeping the old signature**: HMAC must fail if the request reaches the verifier.
4. Re-sign with a valid secret for a route-disallowed method: HMAC may pass cryptographically, yet the **method gate must still reject**.
5. Test method overrides, CORS preflight, `HEAD`, timestamp/nonce, revoked keys, and authorization.
6. Repeat tests across different instances/backends/gateways to uncover policy drift and cache discrepancies.

### 10.2. Test case matrix

| Test | Action | Expected result |
| --- | --- | --- |
| T1 | `POST /v1/transfers`, valid HMAC, valid key/nonce/time, authorized | Passes method gate + authentication + authorization |
| T2 | `PUT /v1/transfers`, token recognized by server | `405` with `Allow: POST` per demo route |
| T3 | `DELETE /v1/transfers/tr-101`, server supports DELETE elsewhere | `405` with `Allow: GET` |
| T4 | Method token contains whitespace/control chars | HTTP parser rejects; business logic never runs |
| T5 | Extension method `FROB` with valid token syntax, unimplemented on server | `501` or equivalent server blocking policy |
| T6 | `post /v1/transfers` | Not treated as `POST`; rejected per policy |
| T7 | `Post /v1/transfers` | Not auto-uppercased; rejected per policy |
| T8 | No route for path, even with valid `GET` method | `404` or resource-hiding policy |
| T9 | Change `POST` to `PUT` while keeping old signature | If verified, HMAC mismatches; never executed |
| T10 | Newly sign `PUT` with valid secret, but route supports only `POST` | Method gate still blocks; no business processing |
| T11 | Valid `POST`, missing signature | Authentication rejected, typically `401` |
| T12 | Valid `POST` HMAC, missing `transfers:create` scope | Authentication succeeds, authorization returns `403` |
| T13 | `X-HTTP-Method-Override: DELETE` | Rejected under override-disallowing policy |
| T14 | Query `?_method=DELETE` or form field override | Cannot alter effective method outside contract |
| T15 | Gateway turns `POST` into `DELETE` after verification | Prevented by ingress/router contract; no unsigned execution |
| T16 | Gateway turns `POST` into `PUT` before verification | Verification sees different input or method policy blocks |
| T17 | Framework auto-provides `HEAD` for `GET` route | Accepted only if policy allows `HEAD` and HMAC signs `HEAD` |
| T18 | CORS `OPTIONS` preflight before `POST` | Handled as preflight only; creates no principal and calls no business logic |
| T19 | `Access-Control-Request-Method: DELETE` on `OPTIONS` | Never treated as real `DELETE` request or DELETE grant |
| T20 | `TRACE` or `CONNECT` on business API | Blocked per global method policy |
| T21 | `GET` with out-of-policy body | Rejected per schema; never silently alters semantics |
| T22 | `POST` with expired signed timestamp | HMAC may match, yet freshness check rejects |
| T23 | Replay exact `POST` with same nonce | Subsequent request rejected via shared nonce store |
| T24 | Two instances concurrently receive same nonce | At most one claim succeeds |
| T25 | `REVOKED` key ID with valid tag under old secret | Credential rejected; supported method does not rescue key |
| T26 | Caller-sent `X-Verified-Client: admin` | Backend distrusts forged header and prevents authn bypass |
| T27 | Gateway/Backend method lists diverge | Tests detect policy drift with zero bypass paths |
| T28 | HMAC provider or nonce store unavailable | Fail-closed for sensitive endpoints; never pass request through |
| T29 | Add real `PATCH` route in a new API version | Update allowlist, canonical tests, authz, and `Allow` in sync |
| T30 | Retry `POST` with valid key/time and duplicate idempotency key | Protected per idempotency contract; no duplicate transaction |

### 10.3. Scenario A — "HMAC is valid, so PUT must be executed?"

A client with a valid secret signs `PUT /v1/transfers` with a fresh timestamp and nonce. The verifier confirms the HMAC is valid. However, the API only exposes route `POST /v1/transfers`.

**Analysis:** HMAC proves the request was signed with the credential; it **does not** expand endpoint capabilities. `PUT` must be rejected under method policy—usually `405` if the server supports that method elsewhere. Never automatically convert `PUT` into `POST`.

### Scenario B — "Uppercase for convenience"

The gateway receives `post /v1/transfers` and converts it to `POST` before computing canonical HMAC; the backend also permits the `POST` route.

**Analysis:** HTTP methods are **case-sensitive**. Auto-normalizing can cause divergence between the original request and the signed message. Reject methods not in the exact-case allowlist. If a proxy intentionally translates under a custom protocol, enforce a strict contract and test it; never treat this as safe default handling.

### Scenario C — "Override header swaps POST to DELETE"

Client signs `POST /v1/transfers/tr-101` while sending `X-HTTP-Method-Override: DELETE`. The gateway verifies the signature over `POST`, and downstream middleware switches the route to `DELETE`.

**Analysis:** This is an **effective method** bypass. Disable overrides for HMAC APIs or bind both original and effective methods in the signing contract and authorize on the executed method; never allow a downstream layer to switch actions outside verified data.

### Scenario D — "Successful OPTIONS preflight means authenticated?"

A browser sends an `OPTIONS` preflight with `Access-Control-Request-Method: POST`; the gateway returns a successful CORS response, yet the actual `POST` request has no HMAC.

**Analysis:** CORS preflight checks only cross-origin eligibility at the browser level, **not proof of client authentication**. The actual `POST` request must still present a valid signature, valid timestamp/nonce, and sufficient permissions.

### Scenario E — "Method was rejected; should the nonce be claimed?"

A disallowed `DELETE` request carries caller-asserted `X-Client-Id` and `X-Nonce` without a valid HMAC. The gateway wants to record the nonce in Redis before returning `405`.

**Analysis:** Do not do that. Someone lacking the secret could **burn nonces** belonging to legitimate clients and cause denial of service. If the method is rejected early, do not claim the nonce; if the pipeline runs HMAC first, claim the nonce **only after a valid MAC** and per replay policy.

## 11. Checklist for implementing safe method policies

- [ ] Maintain a list of server-implemented methods and **per-endpoint/resource allowlists**, not just a global list.
- [ ] Distinguish `405 + Allow` from `501`, `404`, `400`, `401`, and `403`; avoid unintentionally leaking sensitive route capabilities.
- [ ] Validate HTTP method tokens **case-sensitively**; never convert `post` to `POST` prior to signing or routing.
- [ ] **Executed method** always matches the method bound in canonical HMAC input; maintain versioned contracts and byte-level tests.
- [ ] Disable unused `X-HTTP-Method-Override` and `_method` mechanisms, or design explicit signing/authorization rules if strictly required.
- [ ] Test framework-generated `HEAD` from `GET`, `OPTIONS` CORS preflight, and block `TRACE`/`CONNECT` per policy.
- [ ] Proxies/gateways must never rewrite methods or effective actions outside contract; backend must reject calls bypassing ingress.
- [ ] Canonical request includes method, raw URI/query, selected headers, body/hash, and signing metadata; check duplicate headers and consistent encoding.
- [ ] Shared secrets are strong, looked up by client/key ID, rotation/revocation state; never log secrets.
- [ ] Timestamp and nonce are signed; verify freshness and claim nonce **after valid HMAC** in an atomic shared store.
- [ ] After authentication succeeds, **separate authorization** checks principal, scope, action, and resource; use idempotency for sensitive operations.
- [ ] Test all error codes, method overrides, casing, gateways, multiple instances, revoked keys, and provider failures; fail closed when unable to verify.

**Conclusion:** "Unsupported method" is primarily an **HTTP routing and policy decision**, not an HMAC computation error. In HMAC request authentication, the server must include the **exact HTTP method** in the canonical request, reject methods outside the allowlist, and prevent proxies/overrides from altering the action after verification. A valid credential proves only identity; replay defense, key rotation, and authorization remain mandatory before executing business logic.
