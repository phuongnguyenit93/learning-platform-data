# Path in HTTP Requests and HMAC Signing Contracts

> **Chapter:** Request components  
> **Topic:** Path  
> **Scope:** Designing HTTP request authentication using HMAC with a shared secret and a canonical request consisting of method, URI, headers, and/or body per the signing contract. This lesson focuses on **path**: how to identify and represent it, include it in the signature, avoid discrepancies across proxies/gateways, test it, and separate authentication from authorization.

## 1. What Is Path and Why Must It Be Included When Signing HTTP Requests?

**Path** is the path component in a URI used to locate a resource within the scope of an authority. For example:

~~~text
https://api.example.test/v1/payments/order-123?include=receipt#details
|------ scheme -----|----- authority -----|---- path ----|--- query ---|fragment

Path:     /v1/payments/order-123
Query:    include=receipt
Fragment: details
~~~

In practice, the path usually determines the API endpoint or resource being acted upon: `/v1/payments` represents the payments collection, while `/v1/payments/order-123` can identify a specific payment. **HTTP method + path** often participate in selecting the action; however, actual routing may also depend on host, method, version, and other information.

**Fragment** (the part after `#` in the example URI above) is processed on the client side and **is not part of a normal HTTP request target**; do not rely on the fragment for HTTP request authentication.

Suppose a partner is allowed to call:

~~~http
POST /v1/payments HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"orderId":"order-123","amount":150000}
~~~

If the system signs only the body and omits the method and path, a request can be redirected to another endpoint while the body MAC remains valid. For example, the same body could be sent to `POST /v1/refunds` or to a different tenant. Including the path and method in the **canonical request** binds the signature to the exact HTTP target chosen at signing time.

In other words, with HMAC:

\[
T = \operatorname{HMAC\text{-}SHA256}(K,\operatorname{CanonicalRequest}(R)).
\]

If path is a component of `CanonicalRequest(R)`, changing the path after signing changes the input fed into HMAC. The receiver recomputes the tag and detects the mismatch, provided **sender and receiver interpret the path consistently**.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **path**, **query**, **fragment**, **authority**, **request target**, and a router's path template.
2. Explain the differences between **raw/encoded path**, decoded path, normalized path, and path after gateway rewrite.
3. Design a signing contract that protects path together with method, query, headers, and body using explicit byte rules.
4. Collect the right path at the verification point in Java Servlet/Spring or an API gateway, while controlling ambiguous path forms.
5. Test tampering, percent-encoding, dot-segments, slashes, path prefixes, routing, key rotation, and replay.
6. Distinguish **authentication of a signed request** from **authorization for the routed resource**.

## 2. Where Does Path Appear in HTTP/1.1 and HTTP/2?

### 2.1. HTTP/1.1: request target

In a typical HTTP/1.1 request to an origin server, the part after the method and before the HTTP version is the **request target** in *origin-form*:

~~~http
GET /v1/orders/order-123?expand=items HTTP/1.1
Host: api.example.test
~~~

Here:

~~~text
Method:           GET
Request target:   /v1/orders/order-123?expand=items
Path:             /v1/orders/order-123
Query:            expand=items
Authority:        api.example.test  (from Host)
~~~

Path and query are **two distinct components**. The `?` character separates path from query, while `&` and `=` in the query are commonly interpreted by applications as parameter pairs. However, at the HMAC signing layer, it is the URI string bytes defined by the contract that determine the signature.

In some HTTP/1.1 scenarios, a proxy receives an **absolute-form** request target, such as:

~~~http
GET https://api.example.test/v1/orders/order-123 HTTP/1.1
~~~

An API application must clearly define which request-target forms the **verification point** accepts. If the signing contract only uses origin-form, the receiver should reject out-of-contract forms or verify conversions performed by a trusted proxy; do not silently slice URL strings by guessing.

### 2.2. HTTP/2 and HTTP/3: pseudo-headers

In HTTP/2, target information typically lives in the `:path` pseudo-header, for example:

~~~text
:method = POST
:scheme = https
:authority = api.example.test
:path = /v1/payments?currency=VND
~~~

HTTP/3 also uses HTTP pseudo-headers with corresponding protocol rules. When a gateway translates HTTP/2/3 to HTTP/1.1 or a framework maps pseudo-headers to an application URI, the data may already have been interpreted or rewritten. **Do not assume the path value seen by the backend always equals the exact string the sender signed at the edge.**

### 2.3. URI path vs. router path

| Concept | Example | Nature |
|---|---|---|
| **Raw path** | `/v1/files/a%2Fb` | Encoded path string at the receiving point; `%2F` remains three literal characters |
| Decoded path | `/v1/files/a/b` | Result after one percent-decoding pass; may change segment boundaries |
| Normalized path | `/v1/a` instead of `/v1/x/../a` | Path after dot-segment removal or normalization rules |
| Effective routed path | `/payments/123` after stripping prefix `/public` | Path actually used by the backend router |
| Route template | `/v1/payments/{paymentId}` | Route configuration pattern, **not** the URI passed by the client |
| Filesystem path | `C:\data\reports` or `/var/log/...` | Operating system path; not equivalent to an HTTP URI path |

Do not use a route template such as `/v1/payments/{paymentId}` in place of the actual path when signing; the concrete `paymentId` value is a security-relevant component. In addition, **path may select the resource**, but authorization must still determine who owns that resource.

## 3. Path Representations Prone to Signature Mismatches

### 3.1. Percent-encoding and Unicode

In URIs, characters can be represented in byte-level percent-encoded form:

~~~text
/v1/documents/a%20b     # path with percent-encoded representation of a space
/v1/files/a%2Fb         # encoded slash
/v1/files/a/b           # slash as a segment separator
/v1/users/%E1%BA%A1    # percent-encoded UTF-8 bytes, illustrating the letter 'ạ'
~~~

**`%2F` and the `/` character can create different segmentation** in a router or proxy layer. Even if some URI variants may be considered equivalent under normalization rules, in a **raw-path signing contract**, different byte sequences produce different signing inputs.

Do not habitually apply `URLDecoder.decode` to HTTP paths. Java's `URLDecoder` is designed for *application/x-www-form-urlencoded* and turns `+` into a space; a `+` in a URI path does not default to meaning a space. To accept encoded paths, there must be an explicit specification for percent-encoding, Unicode/UTF-8, single-pass decoding, and segment boundaries.

### 3.2. Dot-segments and slashes

~~~text
/v1/payments/./123
/v1/payments/tmp/../123
/v1/payments//123
/v1/payments/123/
/v1/payments/123
~~~

Proxies, servlet containers, or routers can handle these strings differently. One layer may treat `/a/../b` as `/b`; another may reject it. **If one layer verifies the signature on path A while another processes the resource under path B, security policy can diverge.**

For sensitive APIs, a pragmatic contract is to **reject ambiguous path forms**: dot-segments, encoded slashes or backslashes, consecutive slashes, semicolon path parameters if unsupported by the app, malformed percent-encoding, and double-encoding patterns. An application that needs to support them must define **a single, testable normalization** across all layers.

### 3.3. Case differences and trailing characters

Do not assume paths are case-sensitive or case-insensitive across all servers. For example:

~~~text
/v1/Payments       != /v1/payments
/v1/payments       != /v1/payments/
/v1/payments?id=1  != /v1/payments?id=1&
~~~

If the contract signs the raw target, these three pairs differ byte-for-byte, even if the router happens to dispatch them to the same handler. HMAC does not decide URI equivalence on its own; **the signing contract must decide it**.

### 3.4. Double-decoding risk

For example, a path containing `%252F`. After one percent-decoding pass, it can become `%2F`; after a second pass, `/`. If the gateway decodes once and the backend decodes once more, the routed target can change. Merely signing the original path without controlling downstream handling is insufficient to protect a system with inconsistent decoding paths.

## 4. Which Contract Should Be Used to Sign the Path?

There is no single path canonicalization rule applicable to **every** HMAC API. Some protocols preserve the raw path; some apply specific encoding/sorting rules; for example, AWS Signature Version 4 defines specific canonical URI rules. Both sides must use **the exact agreed contract**, without mixing vendor A's rules into system B.

### 4.1. Three design options

| Strategy | How Signed Path Is Determined | Pros | Risks / Caveats |
|---|---|---|---|
| **Sign raw path** | Use the exact encoded path at the verification point | Byte-simple, loses no representation details | Prone to mismatches if a proxy normalizes/rewrites |
| Sign canonicalized path | Both sides apply the exact same documented normalization | Can accept certain equivalent URI forms | Very easy to disagree on percent-encoding, reserved chars, dot-segments, and Unicode |
| Sign post-routing endpoint target | Use the representation determined by the routing system | Can fit controlled internal protocols | Must prove sender and verifier know the same representation and prevent downstream resource substitution |

**For this lesson, we choose the illustrative contract `hmac-v1-path`: sign the exact raw origin-form request target (encoded path + query) at the receiver boundary, while accepting only simple, unambiguous path forms.** That way both path and query are protected, and the example can be implemented directly with the JDK.

### 4.2. Detailed conventions of `hmac-v1-path`

| Component | Illustrative Contract Rule |
|---|---|
| Algorithm | HMAC-SHA-256 with a per-client/per-audience secret, recommended 32 CSPRNG bytes |
| Version | First line literal `hmac-v1-path` |
| Method | Method line, keeping the exact token signed by sender (e.g., `POST`) |
| **Request target** | Origin-form: `/path` or `/path?rawQuery`; **preserve the entire string** |
| **Allowed paths** | Example accepts only `/v1/payments` or `/v1/payments/{id}` with ID from `[A-Za-z0-9_-]` (1–64 chars), no percent-encoding in path |
| Query | If present, preserve order and raw encoding; business parser must still reject duplicate/invalid queries when ambiguous |
| Content-Type | Single value or absent; trim both ends, lowercase with `Locale.ROOT` |
| Client ID and key ID | Two lines in order from `X-Client-Id`, `X-Key-Id`, signed |
| Timestamp | One line decimal Unix epoch seconds canonicalized from `X-Timestamp` |
| Nonce | One line unpadded Base64URL of 16–32 random bytes from CSPRNG |
| Body | One line lowercase hex SHA-256 of **raw body bytes** |
| Line separator | LF (`\n`), no trailing LF; no CR/LF inside field values |
| Signature | Full 32-byte HMAC-SHA-256, unpadded Base64URL in `X-Signature` |

Restricting to a small path grammar is an **example decision** to avoid ambiguity, not a universal HTTP rule. Real APIs requiring dynamic paths, Unicode, or percent-encoding must extend the contract along with tests and compatible routing rules.

### 4.3. Concrete canonical request

Suppose the sender transmits:

~~~http
POST /v1/payments/order-123?include=receipt HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-17
X-Key-Id: key-2026-11
X-Timestamp: 1795824000
X-Nonce: b75sZVQmhTBcfnX-bNbGqw
X-Signature: <hmac-base64url>

{"amount":150000}
~~~

The canonical text has **nine lines**:

~~~text
hmac-v1-path
POST
/v1/payments/order-123?include=receipt
application/json
merchant-17
key-2026-11
1795824000
b75sZVQmhTBcfnX-bNbGqw
<sha256-hex-of-raw-body>
~~~

Strings inside `<...>` are **placeholders**, not actual digest/HMAC values. The final line must be the digest computed from **the exact UTF-8 bytes** of `{"amount":150000}` in the example. If method, path, query, body, or signed metadata changes, the receiver computes a different tag. The secret is **not** sent in the request.

Note: `Host` does not appear in the illustrative canonical text. Therefore keys must be **bound to the right service/host/audience** in the key store and trusted routing. Systems supporting one secret across multiple hosts should consider adding trusted audience or authority to the signed components in the contract.

## 5. How Does the Receiver Extract the Path Accurately?

### 5.1. Verification location determines the data source

~~~mermaid
sequenceDiagram
    participant C as Sender
    participant G as Proxy / API Gateway
    participant V as HMAC verifier
    participant R as Router / Controller
    C->>C: Sign method + raw target + headers + body digest
    C->>G: POST /external/v1/payments/order-123
    G->>G: May rewrite /external to empty
    G->>V: Request target may have changed
    V->>V: Rebuild canonical request and compare MAC
    V->>R: Authenticated principal + request
    R->>R: Route and check permissions on actual resource
~~~

If the sender signs `/external/v1/payments/order-123` while the gateway forwards `/v1/payments/order-123` to the backend, the MAC under a raw-target contract will fail. Two common design approaches:

1. **Verify at the edge before rewriting**, then pass the authenticated principal over a protected internal connection.
2. **Forward the original request target from a trusted proxy to the verifier** via a controlled internal mechanism and header, while still ensuring the downstream resource processed matches the verified target.

Do not trust `X-Original-URI`, `X-Forwarded-Uri`, or `X-Forwarded-*` headers injected by an internet client. If a proxy produces trusted metadata, it must strip client-supplied values, set fresh values, and protect the proxy → backend connection (e.g., mTLS, network policy, and internal authentication).

### 5.2. Java Servlet/Spring: differences between getters

In Servlet, common APIs include:

| Servlet API | Conceptually Returns | Usable Directly for Signing? |
|---|---|---|
| `getRequestURI()` | URI path seen by the application, excluding query string | **Candidate** for getting the path, but verify whether container/proxy altered the raw target |
| `getQueryString()` | Query string if present, excluding the `?` | Use together with path if the contract signs raw target at the application point |
| `getServletPath()` | Path portion mapped to the servlet | **Does not replace** the original request target |
| `getPathInfo()` | Extra path info per mapping, may be container-decoded | **Do not default** to using as raw path for signing |
| `getRequestURL()` | Container-built URL, usually scheme/host/path, excluding query | **Not** the raw request target |

Example of assembling an origin-form target **at the Servlet boundary**:

~~~java
String pathAtServlet = request.getRequestURI();
String rawQueryAtServlet = request.getQueryString();
String targetAtServlet = pathAtServlet
        + (rawQueryAtServlet == null ? "" : "?" + rawQueryAtServlet);
~~~

This is only a **candidate verifier input**. It does not prove `targetAtServlet` matches the request-target bytes the client sent before the gateway. It must be verified on the exact server, servlet container, Spring filter chain, routing, and proxy of the system; especially with encoded slashes, path parameters, path traversal, Unicode, and HTTP/2.

Do not mechanically call `URLDecoder.decode(request.getRequestURI(), UTF_8)`. Decoding or normalization should occur at **one explicitly specified place**, or disallowed path patterns should be rejected at the authentication boundary.

### 5.3. Timing of path checking relative to routing

**The signed path** and **the path the router uses to select the controller** must have consistent semantics. If the signature is verified on the raw path while the gateway or framework routes to a different endpoint due to normalization, path protection loses its guarantee.

For example:

~~~text
Sender signs:    /v1/files/a%2Fb
Verifier reads:  /v1/files/a%2Fb
Router sees:     /v1/files/a/b
~~~

The signature may succeed on the raw string, yet the handler receives **two segments** instead of one ID containing a slash. If the controller or authorization uses the decoded ID without a consistent rule, access to the wrong resource can occur. Therefore, beyond signing the path, the system must **unify parsing/routing and authorization against the final resource**.

## 6. Java 17: Protecting Path in the Canonical Request

The code below illustrates the `hmac-v1-path` contract in Java 17+. To avoid ambiguity, the example only accepts payment paths of the form:

~~~text
/v1/payments
/v1/payments/order-123
~~~

Percent-encoding in the path, dot-segments, backslashes, double slashes, and `;` are disallowed. The query is still signed as a raw string; a real adapter must validate query syntax and duplicate-parameter rules per the API contract.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Locale;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacPathDemo {
    private HmacPathDemo() {}

    public record Request(
            String method,
            String rawTarget,
            String contentType,
            String clientId,
            String keyId,
            String timestamp,
            String nonce,
            byte[] body) {}

    public static String validatedPath(String rawTarget) {
        if (rawTarget == null || rawTarget.length() > 8192
                || !rawTarget.startsWith("/")
                || rawTarget.indexOf('#') >= 0) {
            throw new IllegalArgumentException("Invalid request target");
        }
        for (int i = 0; i < rawTarget.length(); i++) {
            char c = rawTarget.charAt(i);
            if (c < 0x21 || c > 0x7E || c == '\\') {
                throw new IllegalArgumentException("Invalid target character");
            }
        }
        int queryAt = rawTarget.indexOf('?');
        String rawPath = queryAt < 0
                ? rawTarget : rawTarget.substring(0, queryAt);

        // Grammar of the illustrative endpoint: path has no %, dot, ;, etc.
        if (!rawPath.matches("/v1/payments(?:/[A-Za-z0-9_-]{1,64})?")) {
            throw new IllegalArgumentException("Path outside contract");
        }
        return rawPath;
    }

    public static byte[] canonicalBytes(Request r)
            throws GeneralSecurityException {
        if (r == null || r.body() == null) {
            throw new IllegalArgumentException("Request/body missing");
        }
        validatedPath(r.rawTarget());
        String bodyHex = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(r.body()));
        String contentType = r.contentType() == null ? ""
                : safeLine(r.contentType()).trim().toLowerCase(Locale.ROOT);
        String canonical = String.join("\n",
                "hmac-v1-path",
                safeLine(r.method()),
                r.rawTarget(), // Signs both raw path and query.
                contentType,
                safeLine(r.clientId()),
                safeLine(r.keyId()),
                safeLine(r.timestamp()),
                safeLine(r.nonce()),
                bodyHex);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    public static byte[] computeHmac(byte[] secret, byte[] message)
            throws GeneralSecurityException {
        if (secret == null || secret.length != 32 || message == null) {
            throw new IllegalArgumentException("Invalid key/message");
        }
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(message);
    }

    public static String sign(Request r, byte[] secret)
            throws GeneralSecurityException {
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(computeHmac(secret, canonicalBytes(r)));
    }

    // Checks HMAC only; does not yet check timestamp, nonce, or key status.
    public static boolean verifyMac(Request r, byte[] secret, String sig)
            throws GeneralSecurityException {
        if (sig == null || sig.length() != 43) return false;
        final byte[] received;
        try {
            received = Base64.getUrlDecoder().decode(sig);
        } catch (IllegalArgumentException ex) {
            return false;
        }
        if (received.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                          .encodeToString(received).equals(sig)) {
            return false;
        }
        byte[] expected = computeHmac(secret, canonicalBytes(r));
        return MessageDigest.isEqual(expected, received);
    }

    private static String safeLine(String value) {
        if (value == null || value.indexOf('\r') >= 0
                || value.indexOf('\n') >= 0) {
            throw new IllegalArgumentException("Invalid canonical field");
        }
        return value;
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        byte[] secret = new byte[32];
        new SecureRandom().nextBytes(secret); // Runtime test key.
        byte[] body = "{\"amount\":150000}".getBytes(StandardCharsets.UTF_8);
        Request r = new Request(
                "POST",
                "/v1/payments/order-123?include=receipt",
                "application/json",
                "merchant-17",
                "key-2026-11",
                "1795824000",
                "b75sZVQmhTBcfnX-bNbGqw",
                body);

        String sig = sign(r, secret);
        if (!verifyMac(r, secret, sig)) {
            throw new AssertionError("Unmodified path must verify");
        }
        Request tampered = new Request(
                r.method(), "/v1/payments/order-999?include=receipt",
                r.contentType(), r.clientId(), r.keyId(),
                r.timestamp(), r.nonce(), r.body());
        if (verifyMac(tampered, secret, sig)) {
            throw new AssertionError("Changed path must fail MAC");
        }
        System.out.println("PASS path-bound HMAC test");
    }
}
~~~

Save as `HmacPathDemo.java` and run:

~~~bash
javac HmacPathDemo.java
java HmacPathDemo
~~~

Expected output: `PASS path-bound HMAC test`. The example demonstrates that **the signature changes when the ID in the path changes** and validates the path against a simple grammar.

**Intentional limitations of the snippet:**

- `verifyMac` is only the cryptographic core, **not a complete authentication filter**: it does not yet check timestamp within the window, used nonces, key state, audience, or authorization.
- The query check above only restricts characters and overall target length; **it does not fully define query parsing**, percent-encoding in the query, or duplicate parameters. Production endpoints must perform additional validation per contract.
- `Request.body` is a byte array mutable via reference; the adapter needs to snapshot/copy buffers and enforce body size limits before verification to prevent the request from being modified between signing and business processing.
- Allowing an ID through the path pattern does not prove the ID belongs to the client. **Authorization** must still look up the actual resource.
- The secret generated in `main` is for testing only; production must provision/retrieve it from a secret manager, not generate a new secret on each verification.
- The timestamp in the example is a fixed number for reproducible signing data; **do not use it in place of real-time checks**.

## 7. Security Mistakes When Signing Path Incorrectly

### 7.1. Not signing the path

If only the body is signed, an attacker can redirect the request to another URI without changing the body tag:

~~~text
Original: POST /v1/payments      Body: {"amount":150000}
Modified: POST /v1/refunds       Body: {"amount":150000}
~~~

If the application still accepts the MAC because method/path are absent from the signing input, the signature is no longer bound to the endpoint. Defense: **sign method + path/target + critical fields**, and enforce authorization.

### 7.2. Signing one path, handling another

~~~text
Sender signs:     /v1/a%2Fb
Verifier checks:  /v1/a%2Fb
Router handles:   /v1/a/b
~~~

HMAC may validate the signed string, yet the router may interpret it differently. The necessary control is **a unified parse/normalize policy** across gateway/verifier/router, or rejecting paths outside the allowed grammar.

### 7.3. Signing a route template instead of the actual path

~~~text
Wrong:   HMAC("GET\n/v1/payments/{id}\n...")
Correct: HMAC("GET\n/v1/payments/order-123\n...")
~~~

If you sign the template instead of the concrete path, two different resources can share the same signed string. This removes the critical binding between the tag and the resource ID. Templates can be used in the router, but **the actual path** must go into the signing contract.

### 7.4. Not binding service/audience

A MAC signed for `/v1/payments` on one host can be tried against another host if both use the same secret and the canonical text omits audience/authority. Defense: **isolate secrets by service/environment**, look up keys bound to the audience on the server, or sign a stable trusted audience/authority per contract.

### 7.5. Not authorizing against the final resource

A valid HMAC only confirms **the client holds the secret**. If a client signs `GET /v1/payments/order-999`, the API must still determine whether `order-999` belongs to the client's tenant. Otherwise, the system suffers from **Broken Object Level Authorization (BOLA)** even though the HMAC signature is valid.

## 8. Testing Path: From Unit Tests to the Gateway

### 8.1. Byte-by-byte signing contract tests

| Test | Change / Input | Outcome with `hmac-v1-path` |
|---|---|---|
| Happy path | `POST /v1/payments/order-123`, valid secret | MAC matches |
| Change ID | `order-123` → `order-999`, keep signature | MAC mismatch |
| Change endpoint | `/v1/payments` → `/v1/refunds` | Path rejected by grammar; unauthenticated |
| Change method | `POST` → `GET` | MAC mismatch |
| Change query | `?include=receipt` → `?include=details` | MAC mismatch because raw target is signed |
| Reorder query | `?a=1&b=2` → `?b=2&a=1` | MAC mismatch |
| Encoded slash | `/v1/payments/a%2Fb` | Path rejected because example disallows percent-encoding |
| Dot-segment | `/v1/payments/../refunds` | Path rejected |
| Double slash | `/v1/payments//order-1` | Path rejected |
| Trailing slash | `/v1/payments/order-1/` | Rejected by illustrative grammar |
| Semicolon | `/v1/payments/order-1;v=2` | Rejected by illustrative grammar |
| Backslash | `/v1/payments\order-1` | Rejected |
| Path without leading slash | `v1/payments` | Rejected as non-origin-form |
| Absolute URL | `https://api.example.test/v1/payments` | Rejected, not origin-form |
| Fragment in target | `/v1/payments#x` | Rejected |
| Change signed body/header | Keep path, change body/`Content-Type` | MAC mismatch per contract |

**Testing note:** negative tests for rejected path forms should verify **the validation-layer reason** or reject status; do not assume all will return "MAC mismatch." When a path is rejected before MAC computation, that is intentional behavior.

### 8.2. Multi-layer parse/normalize tests

Send requests through **the real configuration of gateway, reverse proxy, service mesh, servlet container, and router** with these variants:

~~~text
/v1/payments/order-1
/v1/payments/order-1/
/v1/payments//order-1
/v1/payments/%2e%2e/order-1
/v1/payments/%252e%252e/order-1
/v1/payments/order-1;version=1
/v1/payments/order-1?b=2&a=1
~~~

If the edge blocks a request before the backend, the test must record that block. If a request reaches the verifier, compare the raw target at **the exact MAC check point** against the expected test vector. If it reaches the router, verify the handler and resource ID actually processed. Never let two layers interpret a URI differently while both claim "verified successfully."

### 8.3. Host, path prefix, and multi-version API tests

| Scenario | Question to Answer |
|---|---|
| Gateway adds or strips `/api` prefix | Does the sender sign the pre-rewrite or post-rewrite path? |
| Backend has `/v1` and `/v2` routes | Is enough of the version path signed to avoid endpoint confusion? |
| Host A and Host B share the same path | Are secrets/audiences properly separated? |
| Case-sensitive path matching | Do verifier and router interpret case identically? |
| Spring Security matches path differently from router | Is there a discrepancy in authorization matchers? |
| HTTP/2 to edge, HTTP/1.1 to backend | Is `:path` translated to the request target consistently? |

In Spring systems, test security matcher policies against the **actual effective route**, not just Postman URLs. Filter ordering, forwarded headers, and reverse proxies affect the values observed by each layer.

### 8.4. Nonce and key rotation tests with path

A signed path still **does not guarantee freshness**: a copy of a valid request can be replayed. The receiver must verify timestamp and nonce independently of HMAC:

~~~text
Time check: now - 300 <= signedTimestamp <= now + 300
Verify MAC with secret matching client/keyId/audience
Reserve nonce: atomic insert-if-absent in namespace(clientId,keyId)
Nonce TTL: long enough to cover the period the timestamp may remain valid
Only then create the authenticated principal.
~~~

With a ±300-second window, a TTL of roughly 600 seconds from first receipt is an appropriate example when using a distributed nonce store. Do not use "GET then SET" because two concurrent requests can both slip through. If the nonce store fails, the verifier must **fail closed** per policy; never skip replay checks simply because the MAC is valid.

| Test Case | Outcome |
|---|---|
| Same path/MAC/nonce replayed | Second attempt rejected as replay |
| Same path, new nonce, recomputed MAC | May authenticate if timestamp/key are valid |
| Valid signature with `REVOKED` key | Rejected even though path matches |
| `VERIFY_ONLY` key past transition period | Rejected |
| Client uses a key ID belonging to another merchant | Must not look up the wrong secret/principal |
| Concurrent replay across two nodes | At most one nonce reservation succeeds |
| Valid path but resource belongs to another tenant | Authentication may pass, authorization must deny |

## 9. Authentication Does Not Replace Authorization on Path

Example request:

~~~http
GET /v1/payments/order-999 HTTP/1.1
X-Client-Id: merchant-17
X-Key-Id: key-2026-11
X-Timestamp: 1795824000
X-Nonce: b75sZVQmhTBcfnX-bNbGqw
X-Signature: <hmac-base64url>
~~~

Suppose MAC and timestamp/nonce are valid:

~~~text
Authentication:
  principal = merchant-17
  signedPath = /v1/payments/order-999
  signature = valid

Authorization:
  action = payments:read
  resource = order-999
  resource.owner = merchant-42
  principal = merchant-17
  decision = DENY
~~~

The receiver authenticates **who holds the key**, whereas authorization checks **who has permission for the final resource**. Properly signing the path detects ID tampering after signing; it **does not** prove the ID is owned by the principal. Handlers must enforce authorization policies at the domain/data layer, typically applying least privilege and ownership/tenant checks.

When retrying resource creation, a new timestamp/nonce and new signature can be valid yet cause duplicate execution. For APIs with side effects, add a business-layer **idempotency key**, and sign the idempotency key if it affects processing decisions.

## 10. Practical Implementation Design Guide

A design checklist for path in HMAC request authentication:

1. **Finalize the signing contract:** raw origin-form target or canonical path; which method, query, headers/body are signed; charset, delimiter, algorithm, signature encoding.
2. **Choose the verification point:** edge or backend; determine whether the gateway/container rewrites, normalizes, or decodes the path beforehand.
3. **Restrict ambiguous paths:** define route grammar, percent-encoding, and dot-segment rules; reject out-of-contract forms.
4. **Sign the real path:** do not use route templates; sign business-significant query parts and bind audience via separate secrets or an explicit signed field.
5. **Read data from trusted sources:** do not trust client-defined forwarding headers; prevent raw path loss before the adapter.
6. **Use standard HMAC:** `Mac.getInstance("HmacSHA256")`, `init` with shared secret looked up by key ID, recompute canonical bytes, compare tags with `MessageDigest.isEqual`.
7. **Prevent replay:** bounded timestamp; random unique nonce stored atomically in a shared store across nodes; fail closed.
8. **Manage keys:** key ID, rotation, controlled short overlap, revocation; never share secrets across tenants/environments.
9. **Authorize on the real resource:** after verification, check route/action/owner/tenant; do not rely on MAC alone to grant access.
10. **Test end-to-end:** cover percent-encoding, slashes, dot-segments, query ordering, headers/body, proxy rewrites, HTTP/2, concurrency, and key states.

Monitor signature-failure metrics by route/version, raw-target mismatches, duplicate headers, key lookups, timestamp skew, and replay rejections. Logs should contain only request IDs, safely handled client/key IDs, and categorized error codes; **never log shared secrets, expected HMACs, or sensitive bodies**.

## 11. Practice Questions

**Exercise 1 — URI Breakdown:** For `https://shop.example.test/api/v1/items/A%2FB?expand=price#summary`, identify scheme, authority, raw path, query, and fragment. Which component is not sent in a normal HTTP request target?

**Exercise 2 — Signing Path vs. Route Template:** Both `GET /v1/payments/order-100` and `GET /v1/payments/order-200` match route `/v1/payments/{id}`. Why does signing the template create risk? Write a test that changes the ID while keeping the signature.

**Exercise 3 — Path Through a Gateway:** Sender signs `/external/v1/payments`, and the gateway rewrites it to `/v1/payments`. Design the verification placement and a mechanism to protect the raw target without trusting client-declared headers.

**Exercise 4 — Percent-encoding:** An API has a route for document ID `a/b`. Analyze the difference between `/docs/a%2Fb` and `/docs/a/b` when client, proxy, and router use different decoding rules. If the system does not genuinely need encoded slashes, what policy should be chosen?

**Exercise 5 — Query and Path:** Under a raw-target signing contract, does swapping `?a=1&b=2` to `?b=2&a=1` affect HMAC? Why must duplicate query parameters still be checked even when the raw target is signed?

**Exercise 6 — Authorization:** Merchant A generates a valid HMAC signature for `GET /v1/payments/order-of-merchant-B`. Which step must reject it and what resource condition must be checked?

**Exercise 7 — Replay and Keys:** One request has a valid path and MAC but an out-of-window timestamp; another uses a revoked key. At which step must each request be rejected, even though the path was signed?

## 12. Conclusion

**Path is the component that determines the HTTP resource**, so it must be bound into the HMAC signature together with the method and remaining request parts that have business impact. The hard part lies not in the HMAC operation itself, but in whether both sides feed **the exact same path/target bytes** into it—especially across percent-encoding, routing, proxy rewrites, and the difference between raw path and decoded/normalized path. A secure design requires **an explicit signing contract, a trusted raw-target source, consistent normalization policy, key rotation, timestamp/nonce replay protection, gateway testing, and authorization against the final resource**.

**References:**

- [RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): path, percent-encoding, dot-segments, and URI structure.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): URI targets, request semantics, and HTTP components.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request line, request target, and intermediary behavior.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): `:path`, `:method`, and `:authority` pseudo-headers.
- [Java Servlet API — HttpServletRequest](https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/http/httpservletrequest): `getRequestURI`, `getQueryString`, `getServletPath`, and `getPathInfo`; cross-check against the Servlet version in use.
- [RFC 2104 — HMAC](https://www.rfc-editor.org/rfc/rfc2104): keyed-hash message authentication mechanism.
- [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): a standard for signing HTTP components; this lesson's `hmac-v1-path` contract is an illustrative example and does not inherently conform to RFC 9421.
