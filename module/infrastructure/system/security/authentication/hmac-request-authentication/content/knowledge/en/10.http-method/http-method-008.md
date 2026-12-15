# Uppercase HTTP Methods in HMAC Canonical Requests

In an **HMAC request authentication** protocol, the client and verifier must produce the **exact same byte sequence** to compute the signature. Even though it occupies only a few characters in an HTTP request, the **method** is a critical component: `GET`, `POST`, `PUT`, or `DELETE` defines the action semantics the server may execute. If the method can be altered because it is excluded from the signed data, a valid HMAC signature could be reused for a different action.

The **"Uppercase method"** lesson belongs to the **HTTP method** chapter of the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module. The module designs HTTP request authentication using a **shared secret** and a canonical request containing the method, URI, headers, or body per signing contract, combined with signature verification, replay protection via timestamp/nonce, key rotation, proxy/gateway testing, and distinguishing authentication from authorization. This lesson explains precisely when methods are uppercase, why the verifier **must not automatically convert lowercase to uppercase**, and how to protect the method actually processed by the router/backend.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish the **uppercase convention** for standard HTTP methods from the **case sensitivity** of method tokens under HTTP semantics.
2. Explain why the canonical request must contain the validated method and must match the method actually executed.
3. Build an allowlist policy rejecting `post`/`PoSt` when an endpoint requires `POST` without accidentally accepting a different extension method.
4. Identify risks from `X-HTTP-Method-Override`, proxy/gateway rewrites, HTTP/2 `:method`, CORS preflight, and framework filters.
5. Write a Java 17 example signing and verifying the method with HMAC-SHA256, body digest, timestamp/nonce, and safe tag comparison.
6. Design tests for tampering, case mismatch, replay, key rotation, and authorization.

## 2. What does "uppercase method" actually mean?

An HTTP/1.1 request begins with a request line:

~~~http
POST /v1/transfers?dryRun=false HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"from":"A","to":"B","amount":250000}
~~~

`POST` is a **method token**. Common methods are defined with uppercase ASCII names: `GET`, `HEAD`, `POST`, `PUT`, `DELETE`, `CONNECT`, `OPTIONS`, `TRACE`; many APIs also use `PATCH`. These are method names, **not header names**.

Under HTTP semantics, **method tokens are case-sensitive**. Thus:

~~~text
POST   != post
POST   != PoSt
GET    != get
PATCH  != Patch
~~~

A system may define its own extension method with different casing, yet `post` **is not automatically a standard alias for `POST`**. The fact that a framework or proxy accepts `post` as `POST` is a quirk of that implementation/configuration, not justification for an HMAC contract to merge the two values.

| Data | Is HTTP case-sensitive? | How handled in this lesson |
| --- | --- | --- |
| Method token: `POST` | **Yes** | Accept only exact forms in the endpoint allowlist. |
| Method token: `post` | **Yes** | Do not auto-uppercase and treat as `POST`; reject unless separately defined. |
| Header field name: `Content-Type` / `content-type` | **No** per HTTP field-name rules | Contract may normalize **header names** to lowercase. |
| Header field value: `application/json` | Depends on field semantic definition | Do not blindly apply method casing rules to all header values. |
| Path, query, and body | Have own URI/application/byte rules | Never auto-lowercase/uppercase as it can change the resource or content. |

Therefore **"canonical uppercase method"** should be understood as: **the client emits the exact standard uppercase method and the verifier accepts only exact tokens matching policy**. It does not mean "the verifier takes any received string and calls `toUpperCase()`."

### 2.1. Why not call `toUpperCase` blindly?

Suppose a verifier does:

~~~java
// NOT RECOMMENDED: can erase method token distinctions.
String canonicalMethod =
    receivedMethod.toUpperCase(java.util.Locale.ROOT);
~~~

If it receives `post` and still verifies using canonical `POST`, the system accepts a token different from what the client actually transmitted. Worse, proxy, gateway, and backend might route or authorize under different rules: the verification layer treats `post` as `POST`, while another layer treats it as an extension method or a different route.

`Locale.ROOT` makes case conversion deterministic for certain text operations, yet it **does not** turn merging case-sensitive HTTP methods into a sound design. For APIs supporting only standard uppercase methods, **enforce an exact match** and reject other variants. If legacy requirements force supporting an alias, define an explicit protocol contract, map unambiguously at the trust boundary, and ensure the exact same verified method drives routing, authorization, and execution.

## 3. The role of method in HMAC signatures

HMAC-SHA256 computes an authentication tag from a shared secret and canonical bytes:

~~~text
bodyHash     = lowerHex(SHA256(bodyBytes))
canonical    = JoinWithLF(version, method, requestTarget,
                          signedHeaders, bodyHash)
signatureB64 = Base64(HMAC_SHA256(secretBytes, UTF8(canonical)))
~~~

If the canonical string **omits the method**, two requests can yield the same HMAC despite differing actions:

~~~http
GET /v1/orders/42 HTTP/1.1
Host: api.example.test
~~~

~~~http
DELETE /v1/orders/42 HTTP/1.1
Host: api.example.test
~~~

An adversary able to alter a request at a proxy can swap `GET` to `DELETE`, and if all other signed fields stay unchanged, the signature remains valid. Actual execution still depends on routing/authorization, yet this is a **signing-scope flaw** to eliminate directly in the contract.

When the method is inside the canonical request, changing one byte from `GET` to `DELETE` yields **different HMAC input**. Without the secret, an adversary cannot forge a valid new tag under standard HMAC security assumptions.

| Case | Method signed? | Conclusion |
| --- | --- | --- |
| Sign only body digest | No | Proxy can change method while body/tag still match. |
| Sign method without URI | Yes, URI no | Route/resource can be swapped while signature passes; still unsafe. |
| Sign method + raw URI + business headers + body digest | Yes | Detects tampering in signed fields when verifier sees the same representation. |
| Sign everything, but lack nonce store | Yes | Exact request can still be replayed inside timestamp window. |
| Sign everything, but backend lacks authorization | Yes | Valid HMAC can still perform actions beyond granted scope. |

**Method, URI, and body must go together** in security analysis: `DELETE /v1/orders/42` differs from `DELETE /v1/orders/43`, and a transfer `POST` with a different body amount is a different operation.

## 4. Determining the method in HTTP/1.1, HTTP/2, and gateways

### 4.1. HTTP/1.1: request line

~~~http
POST /v1/payments?currency=VND HTTP/1.1
Host: api.example.test
~~~

The method is the token before the first space in the request line. The HTTP stack must parse/validate tokens per spec. On a Java Servlet server, `HttpServletRequest.getMethod()` returns the method observed by the container, yet a **filter/adapter** could alter how it is presented or the effective method before the controller receives the request.

### 4.2. HTTP/2 and HTTP/3: `:method` pseudo-header

In HTTP/2 and HTTP/3, there is no text request line like `POST /... HTTP/1.1`. The method is carried by the **`:method` pseudo-header**, for example:

~~~text
:method: POST
:scheme: https
:authority: api.example.test
:path: /v1/payments?currency=VND
content-type: application/json
~~~

The lowercase pseudo-header name `:method` is a **protocol field name**, while **the `POST` value remains a case-sensitive method token**. Never confuse HTTP/2's lowercase header-name rule with lowercasing **method values**.

A gateway translating HTTP/2 to HTTP/1.1 must ensure:

- The `:method` value translates to a method the backend interprets with the **exact same meaning**.
- `:path` maps to the request target per signing contract; never auto-decode or sort queries causing canonical divergence.
- `:authority` and `Host` are validated/bound per audience policy; never trust externally supplied `X-Forwarded-Host`.
- If the gateway rewrites or filters methods, verification must sit **before** any security-semantic change, or rely on trusted original metadata with strict mapping.

### 4.3. The verified method must be the executed method

~~~mermaid
flowchart LR
    C["Client signs POST + URI + headers + body digest"] --> P["Proxy or gateway"]
    P --> V["HMAC Verifier"]
    V --> R["Router / method override filter"]
    R --> B["Backend action"]
    style R fill:#fff2d6,stroke:#c99121,color:#593b00
~~~

If the verifier checks `POST`, yet a **post-verification** filter turns the request into `DELETE`, the backend can execute an action **that was not the signed action**. This is a **time-of-check/time-of-use gap** in authorization design. Never infer safety merely from one filter's placement; verify where method override, routing, and authorization execute across the specific stack.

The design must guarantee **executed method = signed and verified method**, with routing and authorization driven by that same data. If an untrusted proxy alters the method before the verifier, the signature must fail; if a proxy alters it after the verifier, an authenticated internal channel and end-to-end hop control are required to prevent bypass.

## 5. Method override: a frequently overlooked vulnerability

Some web frameworks or legacy apps support **HTTP method override** via a header or parameter:

~~~http
POST /v1/orders/42 HTTP/1.1
X-HTTP-Method-Override: DELETE
Content-Type: application/json
~~~

Or via a query/form field like `_method=DELETE`. This is an application-defined mechanism and **does not** change the wire method from `POST` to `DELETE`. Yet if the router applies the override, the backend can behave as if it received `DELETE`.

Suppose a system does this:

1. Client signs only the wire method `POST`.
2. Verifier accepts the `POST` signature.
3. Downstream middleware trusts the unsigned `X-HTTP-Method-Override: DELETE` and invokes the delete handler.

An attacker adding or altering the override header can cause the backend to run an operation **not bound by HMAC**.

**Recommended choice for new HMAC APIs:** **disable method override** on signed routes, reject disallowed override headers/fields, and route strictly on the verified actual HTTP method. If compatibility mandates supporting overrides, explicitly define **wire method + effective method + override value + URI** in the signing contract, validate before execution, and ensure the same effective method governs authorization. Never create a "compatibility path" by removing the method from HMAC.

| Risk area | Symptom | Defense |
| --- | --- | --- |
| Unsigned override header | `X-HTTP-Method-Override: DELETE` switches handlers | Disable or reject; if supported, bind effective value and override into contract. |
| Query/form override | `_method=PUT` honored by middleware while HMAC signs POST | Disable on signed routes or canonicalize/verify exact effective control inputs. |
| Proxy/gateway silently changes method | Client signs `POST`, backend receives `PATCH` | Verify at appropriate trust boundary and validate executed method. |
| Wrong framework filter ordering | HMAC verifies first, later filter swaps method | Audit filter chain; drive routing/authorization from verified data. |
| Cache or policy ignores method | GET treated like HEAD or POST | Configure caches/policies per method semantics; never merge methods in signatures. |

## 6. Sample canonical request contract with uppercase method

The following **HMAC-METHOD-V1** contract is **solely an educational example**, not a mandatory standard across all services:

~~~text
HMAC-METHOD-V1
POST
/v1/payments?currency=VND&dryRun=false
audience:payments-api
x-client-id:partner-42
x-key-id:<key-id>
x-timestamp:<unix-epoch-seconds>
x-nonce:<32-lowercase-hex-characters>
content-type:application/json
x-content-sha256:<64-lowercase-hex-characters>
~~~

`<...>` placeholders show where real values belong. Conventions:

1. **Method:** only uppercase ASCII `POST` is allowed on this example payment route. Verifier compares **exactly** `"POST".equals(receivedMethod)`; never call `toUpperCase` or `equalsIgnoreCase`.
2. **Raw request target:** raw path + raw query matching the actual transmitted request; preserve query order/percent-encoding and ensure executed routing matches. `/v1/payments` is the route; `currency=VND` and `dryRun=false` affect business logic and thus sit within signing scope.
3. **Audience:** literal `payments-api` only when the verifier genuinely guards that service; never derive audience from unauthenticated forwarded headers.
4. **Client/key ID:** signed fields; verifier fetches the right secret by identity and key ID, checking audience, expiry, and key rotation.
5. **Timestamp/nonce:** canonical ASCII decimal epoch seconds and a random 128-bit nonce as 32 lowercase hex characters; server checks freshness and claims nonce atomically.
6. **Content-Type:** exact `application/json` per contract; reject variants/duplicates unless defined.
7. **Body hash:** SHA-256 of **actually sent body bytes**, encoded as 64 lowercase hex characters; verifier recomputes from actually received body bytes.
8. **Delimiter:** join lines with exact **LF (0x0A)**, **no** trailing LF; canonical string encoded in **UTF-8**.
9. **Signature:** HMAC-SHA256 over full canonical bytes, full **32-byte** tag, sent as **standard padded Base64** in `X-Signature`; never include `X-Signature` itself in the signed data.

If an API needs `GET`, `PUT`, `PATCH`, or `DELETE`, it can share the same canonical format while **each route enforces its own method allowlist**. For instance, `GET /v1/orders/42` must never automatically reuse a signature from `HEAD /v1/orders/42`, even though HEAD relates semantically to GET. If an API supports an extension method like `PROPFIND`, its name must appear in the contract **verbatim** and be explicitly allowlisted.

### 6.1. Uppercase form does not mean dropping method from HMAC

A broken implementation looks like:

~~~text
if method in {"GET", "POST", "DELETE"} then
    canonical = URI + bodyHash
else
    reject
~~~

Despite the allowlist, `GET` and `DELETE` yield the same canonical string when URI/bodyHash match. **Validating the method and signing the method are two separate tasks**, both required.

### 6.2. Normalizing header names differs from normalizing methods

The sample contract uses `x-client-id`, `x-timestamp`, and `content-type` in the canonical string, even though an HTTP client may send title-cased headers like `X-Client-Id`. That is a **header-name** rule; never extrapolate that `post` can likewise be turned into `POST`. Header values require their own policies for whitespace, duplicates, CR/LF, and content codings.

## 7. Java 17: signing exact methods and rejecting method tampering

The self-contained Java snippet below uses **HMAC-SHA256** via `javax.crypto.Mac`, builds a request with `java.net.http.HttpRequest`, and verifies signing outcomes within one test process. The secret is randomly generated **solely for the example**, with no network calls. In real deployments, client and server must receive the **same provisioned secret** via a secret manager and key ID, rather than each side generating its own.

### 7.1. Signer and verifier example

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class CanonicalHttpMethodExample {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final String TARGET =
        "/v1/payments?currency=VND&dryRun=false";
    private static final String CONTENT_TYPE = "application/json";
    private static final String CLIENT_ID = "partner-42";
    private static final String KEY_ID = "key-2026-11";
    private static final long PAST_SECONDS = 300;
    private static final long FUTURE_SECONDS = 60;

    // Example only: a payment endpoint permitting only POST.
    private static final Set<String> PAYMENT_METHODS = Set.of("POST");

    record SignedRequest(
        String method,
        String rawTarget,
        String clientId,
        String keyId,
        String timestamp,
        String nonce,
        String bodyHash,
        String signature,
        byte[] body
    ) {}

    // In production, replay state must use a shared store with TTL.
    static final class DemoNonceStore {
        private final Set<String> seen =
            ConcurrentHashMap.newKeySet();

        boolean claim(String clientId, String nonce) {
            return seen.add(clientId + ":" + nonce);
        }
    }

    static String requirePaymentMethod(String method) {
        // Never alter case or use equalsIgnoreCase.
        if (method == null || !PAYMENT_METHODS.contains(method)) {
            throw new IllegalArgumentException(
                "Method must be exact POST token (case-sensitive)"
            );
        }
        return method;
    }

    static String sha256Hex(byte[] bytes)
            throws GeneralSecurityException {
        return HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(bytes)
        );
    }

    static byte[] hmacSha256(byte[] secret, byte[] canonicalBytes)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonicalBytes);
    }

    static String canonical(String method, String rawTarget,
            String clientId, String keyId,
            String timestamp, String nonce, String bodyHash) {
        requirePaymentMethod(method);
        // Sample contract accepts only fixed format/route.
        if (!TARGET.equals(rawTarget) ||
            !CLIENT_ID.equals(clientId) ||
            !KEY_ID.equals(keyId) ||
            timestamp == null ||
            !timestamp.matches("[1-9][0-9]{0,18}") ||
            nonce == null ||
            !nonce.matches("[0-9a-f]{32}") ||
            bodyHash == null ||
            !bodyHash.matches("[0-9a-f]{64}")) {
            throw new IllegalArgumentException("Invalid canonical field");
        }
        return String.join("\n",
            "HMAC-METHOD-V1",
            method,                 // Use validated token verbatim.
            rawTarget,
            "audience:payments-api",
            "x-client-id:" + clientId,
            "x-key-id:" + keyId,
            "x-timestamp:" + timestamp,
            "x-nonce:" + nonce,
            "content-type:" + CONTENT_TYPE,
            "x-content-sha256:" + bodyHash
        );
    }

    static SignedRequest sign(byte[] secret, Clock clientClock)
            throws GeneralSecurityException {
        byte[] body = "{\"orderId\":\"ord-123\",\"amount\":50000}"
            .getBytes(StandardCharsets.UTF_8);
        String method = requirePaymentMethod("POST");
        String timestamp = Long.toString(
            clientClock.instant().getEpochSecond()
        );
        byte[] randomNonce = new byte[16]; // 128 bits
        RANDOM.nextBytes(randomNonce);
        String nonce = HexFormat.of().formatHex(randomNonce);
        String bodyHash = sha256Hex(body);

        String canonical = canonical(
            method, TARGET, CLIENT_ID, KEY_ID,
            timestamp, nonce, bodyHash
        );
        String signature = Base64.getEncoder().encodeToString(
            hmacSha256(
                secret, canonical.getBytes(StandardCharsets.UTF_8)
            )
        );

        return new SignedRequest(
            method, TARGET, CLIENT_ID, KEY_ID, timestamp,
            nonce, bodyHash, signature, body
        );
    }

    static boolean verify(SignedRequest request, byte[] secret,
            Clock serverClock, DemoNonceStore nonceStore)
            throws GeneralSecurityException {
        // Production must read method from HTTP parser at trusted boundary.
        // Reject instead of uppercasing "post" to "POST".
        if (request == null ||
            !PAYMENT_METHODS.contains(request.method()) ||
            request.body() == null ||
            request.signature() == null) {
            return false;
        }
        final String canonical;
        try {
            String bodyHash = sha256Hex(request.body());
            if (!bodyHash.equals(request.bodyHash())) {
                return false;
            }
            canonical = canonical(
                request.method(), request.rawTarget(),
                request.clientId(), request.keyId(),
                request.timestamp(), request.nonce(), bodyHash
            );
        } catch (IllegalArgumentException badCanonical) {
            return false;
        }
        final long timestampSeconds;
        try {
            timestampSeconds = Long.parseLong(request.timestamp());
        } catch (NumberFormatException badNumber) {
            return false;
        }
        long now = serverClock.instant().getEpochSecond();
        if (timestampSeconds < now - PAST_SECONDS ||
            timestampSeconds > now + FUTURE_SECONDS) {
            return false;
        }

        final byte[] supplied;
        try {
            supplied = Base64.getDecoder().decode(request.signature());
        } catch (IllegalArgumentException badBase64) {
            return false;
        }
        // Full HMAC-SHA256 = 32 bytes; no short prefixes accepted.
        if (supplied.length != 32 ||
            !Base64.getEncoder().encodeToString(supplied)
                .equals(request.signature())) {
            return false;
        }

        byte[] expected = hmacSha256(
            secret, canonical.getBytes(StandardCharsets.UTF_8)
        );
        if (!MessageDigest.isEqual(expected, supplied)) {
            return false;
        }
        // Claim nonce ONLY after HMAC passes.
        return nonceStore.claim(request.clientId(), request.nonce());
    }

    public static void main(String[] args) throws Exception {
        byte[] secret = new byte[32];
        RANDOM.nextBytes(secret); // Single-process test use only.
        Clock fixed = Clock.fixed(
            Instant.parse("2026-11-28T02:00:00Z"), ZoneOffset.UTC
        );
        SignedRequest request = sign(secret, fixed);

        // HTTP client sends exact "POST", not "post".
        HttpRequest httpRequest = HttpRequest.newBuilder(
                URI.create("https://api.example.test" + request.rawTarget()))
            .header("Content-Type", CONTENT_TYPE)
            .header("X-Client-Id", request.clientId())
            .header("X-Key-Id", request.keyId())
            .header("X-Timestamp", request.timestamp())
            .header("X-Nonce", request.nonce())
            .header("X-Content-SHA256", request.bodyHash())
            .header("X-Signature", request.signature())
            .POST(HttpRequest.BodyPublishers.ofByteArray(request.body()))
            .build();
        if (!"POST".equals(httpRequest.method())) {
            throw new AssertionError("HTTP client method was altered");
        }

        if (!verify(request, secret, fixed, new DemoNonceStore())) {
            throw new AssertionError("Intact POST must pass");
        }
        SignedRequest lower = new SignedRequest(
            "post", request.rawTarget(), request.clientId(),
            request.keyId(), request.timestamp(), request.nonce(),
            request.bodyHash(), request.signature(), request.body()
        );
        if (verify(lower, secret, fixed, new DemoNonceStore())) {
            throw new AssertionError("post must be rejected");
        }
        SignedRequest changed = new SignedRequest(
            "DELETE", request.rawTarget(), request.clientId(),
            request.keyId(), request.timestamp(), request.nonce(),
            request.bodyHash(), request.signature(), request.body()
        );
        if (verify(changed, secret, fixed, new DemoNonceStore())) {
            throw new AssertionError("DELETE must be rejected");
        }

        DemoNonceStore replayStore = new DemoNonceStore();
        if (!verify(request, secret, fixed, replayStore) ||
            verify(request, secret, fixed, replayStore)) {
            throw new AssertionError("Replay must be rejected");
        }
        System.out.println("PASS: Uppercase POST, tampering, replay");
    }
}
~~~

**Intentional limitations of the example:**

- `SignedRequest` simulates a received request and is not a production HTTP parser. A real verifier must pull **method, raw URI, signed headers, and body bytes from the actually received request at the trust boundary**, never trusting a caller-supplied object or canonical string.
- `canonical` locks onto one specific endpoint `POST /v1/payments?currency=VND&dryRun=false` to illustrate strict matching. Across multiple routes, use explicit routing/allowlists and ensure the signed method is the effective method executed.
- `DemoNonceStore` uses a single JVM and keeps no TTL. Multi-replica environments must use a **shared nonce store**, atomic claims, and expiration covering the entire timestamp window.
- `KEY_ID` is fixed for readability; production selects secrets by **client ID + key ID** and verifies active/revoked status, audience, and rotation schedule before verifying.
- Checks for `Content-Type`, duplicate headers, method overrides, Content-Encoding, raw URI ambiguity, body size, and trust boundaries must occur when reading the real request; this example focuses on **uppercase method and HMAC signature**.
- The secret is generated with `SecureRandom` in the test. Production clients/servers must use the **same securely distributed secret**; never log keys or sensitive data.

## 8. Testing case mismatches and special methods

### 8.1. Table of common methods

| Canonical method | Typical HTTP semantics | HMAC notes |
| --- | --- | --- |
| `GET` | Retrieve resource representation; safe method | Sign exact `GET`, URI/query, and protected headers. Never assume a GET body has uniform semantics across all stacks. |
| `HEAD` | Same as GET without response content | `HEAD` and `GET` are **two different strings**; never share a canonical method. |
| `POST` | Perform processing per endpoint semantics | Use nonces and idempotency if the operation has side effects. |
| `PUT` | Usually create/replace resource state; idempotent by semantics when implemented right | Sign URI, body, and method; authorization still required. |
| `PATCH` | Apply partial modifications | Sign method/URI/body and patch-format headers; not idempotent by default. |
| `DELETE` | Request deletion or deactivation of resource state; idempotent by semantics when implemented right | Authorization is especially critical; must never switch from GET/POST. |
| `OPTIONS` | Query communication options; may be used in CORS preflight | Typically routed through a separate gateway policy branch, never turned into a business method. |
| `TRACE`, `CONNECT` | Special protocol semantics | Enable only when needed and allowed by policy; do not treat as default API methods. |

A method's **safe** or **idempotent** property does not come from being uppercase or from an HMAC signature. For instance, a poorly written `GET` handler that triggers side effects can still cause harm; a `POST` with an idempotency key can handle retries more safely. Signatures do not replace HTTP semantics and business logic.

### 8.2. CORS preflight, HEAD, and the router

A browser may send an `OPTIONS` request for CORS before executing `POST`. Preflight is **a different request**; you cannot take POST's signature and reuse it for OPTIONS. By design, a gateway can handle OPTIONS in a separate CORS policy layer without demanding a client signature. If unauthenticated OPTIONS is accepted, that route **must not be permitted to execute business operations**. When handling `HEAD`, likewise never reuse a `GET` signature merely because the two methods relate semantically.

In Java Servlet/Spring, check:

- Whether `HttpServletRequest.getMethod()` and actual routing reflect the exact method received from the network.
- Whether any filter, hidden method parameter, method override header, reverse proxy, or adapter changes the method **before/after** HMAC verification.
- Whether authorization policies evaluate the **effective method** and resource bound by HMAC.
- Whether handler configurations auto-map HEAD to GET or auto-enable OPTIONS; ensure unsigned requests stay strictly scoped.

## 9. Replay, key rotation, and proxies/gateways

### 9.1. Signing the method does not by itself prevent replay

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Proxy able to duplicate
    participant V as Verifier
    participant N as Nonce store
    C->>P: POST + URI + timestamp + nonce + HMAC
    P->>V: Forward valid request intact
    V->>N: Atomic nonce claim
    N-->>V: Fresh nonce
    V-->>P: Accept if authorized
    P->>V: Replay intact POST
    V->>N: Claim same nonce
    N-->>V: Already used
    V-->>P: Reject replay
~~~

The server must check that the signed timestamp falls within the allowed window (for example, up to 300 seconds past and 60 seconds future per **application policy**, not an HMAC default). After HMAC passes, the server uses an **atomic, multi-replica shared** nonce store to reject used nonces, with a TTL covering the request's lifetime.

A retry of `POST` with a **fresh timestamp/nonce** can still execute the same transaction a second time. Side-effecting APIs require an **idempotency key** bound into the canonical request and enforced atomically at the business layer.

### 9.2. Key rotation does not weaken method binding

During key transition, the verifier may concurrently accept an old key ID and a new key ID per validity-window policy. For **each key**, specify allowed algorithms, audience, allowed routes, and allowed methods; the key ID sits in the canonical request, yet **policy is managed by the server**, never taken from client claims.

For example, a key permitted only to create payments (`POST /v1/payments`) must not be allowed to delete orders (`DELETE /v1/orders/42`), even if the client possesses the valid secret and computes a valid HMAC-SHA256 on DELETE. That is an **authorization** check, not a failure of the HMAC algorithm.

### 9.3. Untrusted proxies and method misinterpretation

| Event | Potential vulnerability | Remediation |
| --- | --- | --- |
| Proxy changes `POST` to `DELETE` before verifier | Signature fails if method is in canonical | Fail closed; never remove method from signature. |
| Proxy sends `post`, verifier auto-uppercases | Verification layer and router may interpret different methods | Reject tokens outside allowlist; never auto-case-fold. |
| Middleware applies method override after HMAC verification | Backend executes an unsigned method | Disable override or bind effective method in contract too. |
| HTTP/2 `:method` translated to HTTP/1.1 by gateway | Method/authority/path mismatch across hops | Test protocol translation and verify at trusted boundary. |
| Gateway rewrites URI while keeping method | Canonical/route mismatch | Bind both raw URI and mapping, not method alone. |
| Backend trusts `X-Verified: true` from client/proxy | HMAC bypass path | Ingress strips external headers; authenticate gateway->backend and block direct calls. |

HMAC does not encrypt requests, authenticate responses, or stop proxies from intercepting/holding requests. Combine HMAC with **HTTPS to an appropriate trust boundary**, rate limits, timeouts, and internal channel authentication.

## 10. Test matrix for uppercase methods

For a demo endpoint permitting only `POST /v1/payments?currency=VND&dryRun=false`, run the signer/verifier and record outcomes:

| Test case | Data / action | Expected result |
| --- | --- | --- |
| Happy path | Signed `POST`, intact method/URI/body | Valid HMAC, fresh nonce, and authorization decides access. |
| Lowercase | Change `POST` to `post`, keep old signature | **Rejected**, never auto-uppercased. |
| Mixed case | `PoSt` or `Post` | **Rejected** by exact allowlist. |
| Method swap | `POST` to `DELETE` keeping body and tag | Rejected because method is disallowed and/or signature invalid. |
| GET vs. HEAD | Same URI, signed under two different methods | Different canonicals; tags cannot be reused. |
| Sign method without URI | Keep POST, alter account ID in path | Test must catch design flaw; add raw URI to canonical. |
| Body altered | Keep method, alter amount after signing | Digest/HMAC mismatch; rejected. |
| Override header | `POST` plus `X-HTTP-Method-Override: DELETE` | Rejected/ignored on signed route. |
| Query override | Add `_method=DELETE` | Cannot alter effective method; if query is allowed by policy, query must be signed and controlled. |
| Duplicate or ambiguous header | Send two `X-Signature` or two `X-Timestamp` headers | Rejected before layers parse differently. |
| HTTP/2 -> HTTP/1.1 | `:method: POST` to `POST` request line | Preserves exact method and canonical; never alters casing. |
| CORS OPTIONS preflight | `OPTIONS` to endpoint allowing only signed POST | Handled per bounded CORS policy; executes no POST business logic. |
| Key rotation | Active, overlap, revoked key IDs | Only permitted keys within validity/audience/method policy authenticate. |
| Replay | Resend POST with same HMAC/timestamp/nonce | Subsequent attempt rejected by shared nonce store. |
| Concurrent replay | Two replicas receive same POST/timestamp/nonce | At most one nonce claim succeeds. |
| Retry with fresh nonce | Same payment operation, new signature | Idempotency prevents creating a second transaction. |
| Unauthorized client | Client holds valid secret, calls out-of-scope method/resource | Authentication may succeed; **authorization denies**. |

### Self-assessment questions

1. Under HTTP semantics, are `POST` and `post` the same method token? Why should a new HMAC API reject `post` instead of auto-uppercasing it?
2. Why does a canonical string that already protects URI and body hash still need a method line?
3. In HTTP/2, why does lowercase `:method` not mean the `POST` value should be lowercase?
4. If HMAC verifies `POST` and a filter later switches the effective method to `DELETE`, where does the system violate trust boundaries?
5. A browser sends an `OPTIONS` preflight before POST. Can POST's signature authenticate OPTIONS? How should OPTIONS be constrained?
6. Why does a valid HMAC on `DELETE` not prove the client is authorized to delete the requested resource?
7. Why are signed method, timestamp, and nonce still insufficient to stop transaction retries that carry a new nonce?

## 11. Implementation checklist

- [ ] Define an **exact method allowlist** per endpoint, including case sensitivity; standard methods use uppercase names like `GET`, `POST`, `PUT`, `DELETE`.
- [ ] Never use `toUpperCase`/`equalsIgnoreCase` to accept method tokens that violate the contract.
- [ ] Include the **executed method** in the canonical string along with raw URI/query, business headers, and body hash/bytes per signing contract.
- [ ] Audit ordering of filters, routers, method overrides, and proxy rewrites; never let the effective method change unbound after HMAC verification.
- [ ] Verify identical method semantics across HTTP/1.1, HTTP/2/HTTP/3, and protocol-translating gateways.
- [ ] Disable method overrides on signed routes or bind them in an explicit contract verified before routing and authorization.
- [ ] Canonical request specifies unique version, UTF-8, LF, signed fields/headers, key ID, timestamp, and nonce.
- [ ] Secrets are managed/rotated by client/key ID, audience, and method scope; HMAC-SHA256 tag uses full 32 bytes per policy.
- [ ] Nonce store is shared across replicas with atomic claims after HMAC; idempotency guards side-effecting operations.
- [ ] Authentication does not replace authorization; backend checks method, scope, tenant, resource, and refuses identities from unauthenticated proxies.
- [ ] Tests cover method case tampering, method overrides, HTTP/2 translation, proxy rewrites, replay, key rotation, and route bypass.

**Key takeaway:** In HMAC request authentication, **HTTP methods are case-sensitive tokens**, while standard methods are canonically written in **uppercase ASCII**. A safe signing contract must **validate the exact permitted method, sign that exact method, and ensure the router executes the same verified method**. Auto-uppercasing to "fix" methods, omitting the method from the canonical request, or applying post-verification method overrides all weaken protection. Timestamps/nonces, key management, and authorization remain distinct controls that uppercase methods cannot replace.
