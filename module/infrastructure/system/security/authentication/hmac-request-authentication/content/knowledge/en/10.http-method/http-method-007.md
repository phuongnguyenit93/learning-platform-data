# OPTIONS Requests

## 1. What is OPTIONS and why does it matter in HMAC request authentication?

**`OPTIONS`** is an HTTP method used to inquire about the **communication capabilities or options** supported by a server for a specific resource or for the server in general. Unlike `POST` creating a payment or `DELETE` deleting a resource, the purpose of `OPTIONS` is **discovering communication options**, not requesting business execution.

In **HMAC HTTP request authentication** systems, `OPTIONS` deserves special attention because browsers automatically generate **CORS preflight requests** before sending an actual request carrying headers like `X-Signature`, `X-Timestamp`, or `X-Nonce`. A preflight is an `OPTIONS` request *that does not carry the business operation's HMAC signature*, whereas the actual request—such as `POST /v1/payments`—requires a signature under the contract.

This lesson belongs to the **HTTP method** chapter of the **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`** module. The module covers designing HTTP request authentication using HMAC with a shared secret and a canonical request containing method, URI, headers, or body per signing contract; learners verify signatures, prevent replay with timestamp/nonce, manage key rotation, test proxies/gateways, and distinguish **authentication** from **authorization**.

After this lesson, you will be able to:

- Explain the semantics of `OPTIONS`, `Allow`, and the two request-target forms `/path` and `*`.
- Distinguish **API capability discovery OPTIONS**, **HMAC-signed OPTIONS**, and **browser CORS preflight**.
- Decide when **not to require HMAC on preflight** while still requiring the actual business request to be signed and authorized.
- Define how to sign the **HTTP `OPTIONS` method** when an OPTIONS endpoint genuinely requires authentication.
- Design tests for CORS, timestamp/nonce, key rotation, gateways, and semantically accurate responses.

## 2. HTTP Semantics of `OPTIONS`

Example of a client asking which methods a resource permits:

```http
OPTIONS /v1/payments HTTP/1.1
Host: api.example.test
```

The server may reply:

```http
HTTP/1.1 204 No Content
Allow: GET, POST, OPTIONS
Content-Length: 0
```

This is **one illustrative response**; not all servers are required to return `204` or always include `Allow` for every `OPTIONS` request. By HTTP semantics, a successful response may convey communication options; how those options are represented depends on the server and application.

Key points:

| Property | Practical meaning |
| --- | --- |
| **Safe method** | `OPTIONS` is defined with safe semantics: the client is not requesting a business state change |
| **Idempotent method** | Resending `OPTIONS` with the same intent does not create additional business effects like resending a payment creation |
| **Request body** | General semantics for content in `OPTIONS` are undefined; do not rely on a body to drive business logic by default |
| **`Allow` response header** | Lists HTTP methods currently allowed by the resource; has a different meaning from CORS |
| **`405 Method Not Allowed` response** | When a recognized method is disallowed on a resource, the server must send `Allow` listing supported methods there |
| **`501 Not Implemented` response** | Intended for methods the server does not recognize/support implementing semantically, not as a default replacement for `405` |
| **`OPTIONS` does not mean CORS** | An `OPTIONS` request can easily come from `curl`, a Java backend, or monitoring tools without an `Origin` |

**`Allow` is not an authorization policy.** Advertising `POST` as a supported method does not mean every client is authorized to invoke `POST` on every merchant. Actual permissions still must be evaluated after authentication.

### 2.1. `OPTIONS /resource` and `OPTIONS *` differ

In HTTP/1.1, the request-target can be **origin-form** (a resource path) or **asterisk-form** used with `OPTIONS`:

```http
OPTIONS /v1/payments HTTP/1.1
Host: api.example.test
```

The first request queries the `/v1/payments` resource. Meanwhile:

```http
OPTIONS * HTTP/1.1
Host: api.example.test
```

The second form asks about options applicable to the **server in general** rather than a specific resource. The `*` form is not the path `/*` and should not be silently rewritten to `/` by a router when constructing a canonical request.

In an HMAC-signed API, if both forms are permitted, distinguish the **actual request-target** accurately before signing. Many HTTP clients/frameworks only support OPTIONS conveniently against a URI path; **do not** assume every framework can emit `OPTIONS *` or preserve asterisk-form intact.

## 3. CORS preflight: the most common `OPTIONS` scenario

**CORS** (*Cross-Origin Resource Sharing*) is a mechanism allowing a server to publish policies so **browsers** can decide whether a web page at one origin may issue/read responses from requests to another origin. For requests that do not qualify as simple requests under CORS rules, the browser typically **sends an `OPTIONS` preflight first**.

Suppose an admin console is served at:

```text
https://console.example.test
```

The page wants to call the API:

```http
POST https://api.example.test/v1/payments
Content-Type: application/json
X-Client-Id: client-42
X-Timestamp: <timestamp>
X-Nonce: <nonce>
X-Key-Id: key-demo-01
X-Signature: <hmac>
```

Because `Content-Type: application/json` and custom headers do not satisfy the criteria for a *simple CORS request*, the browser may send a preflight like this:

```http
OPTIONS /v1/payments HTTP/1.1
Host: api.example.test
Origin: https://console.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-client-id,x-key-id,x-nonce,x-signature,x-timestamp
```

The server may allow it:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://console.example.test
Access-Control-Allow-Methods: GET, POST, OPTIONS
Access-Control-Allow-Headers: content-type,x-client-id,x-key-id,x-nonce,x-signature,x-timestamp
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
Content-Length: 0
```

This is a successful preflight example for an allowed origin. If responses vary dynamically by origin, method, or requested header set, setting `Vary` properly prevents caches from reusing CORS decisions for the wrong request.

### 3.1. Preflight is not the signed business request

Note carefully:

- The actual method of the **preflight** is `OPTIONS`.
- `Access-Control-Request-Method: POST` only declares the **method the browser intends to use next**.
- `Access-Control-Request-Headers` only lists the **header names intended for the actual request**, not the `X-Signature` value or a secret.
- The preflight **does not execute a payment**; it only asks the server's policy.
- The `POST` request's HMAC signature is not yet transmitted in the preflight, so `POST` cannot be verified at this step.

Browsers generate preflights automatically under CORS and do not attach the business request's HMAC parameters as part of that mechanism. Consequently, **requiring `X-Signature` on all `OPTIONS` requests usually causes preflights to fail**, blocking the actual `POST` from ever being sent.

### 3.2. Two separate requests in the flow

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant G as API gateway / CORS policy
    participant V as HMAC verifier
    participant P as Payment business logic
    B->>G: OPTIONS /v1/payments + Origin + Access-Control-Request-Method: POST
    G->>G: Check allowed origin/method/headers
    G-->>B: 204 + Access-Control-Allow-*
    Note over B: Preflight succeeds per browser policy
    B->>G: POST /v1/payments + body + HMAC headers
    G->>V: Forward actual request to verifier
    V->>V: Canonicalize POST + URI + headers + body hash
    V->>V: Verify HMAC, timestamp, nonce, key
    V->>P: Forward only when authentication and authorization pass
    P-->>B: Result with appropriate CORS headers
```

Note: the **actual request's** response also needs appropriate CORS headers so JavaScript can read the result when policy allows. Returning CORS headers only on preflight while forgetting them on the `POST` response can let the server-side operation succeed while the browser blocks JavaScript from reading the response.

## 4. Distinguishing `Allow` from `Access-Control-Allow-Methods`

Two easily confused headers:

| Header | Where is it used? | What question does it answer? |
| --- | --- | --- |
| `Allow` | HTTP resource information; required in `405` responses | Which HTTP methods does this resource currently support? |
| `Access-Control-Allow-Methods` | CORS preflight response | Under CORS policy, which methods may browsers from eligible origins use? |

For example, a server may return:

```http
Allow: GET, POST, OPTIONS
Access-Control-Allow-Methods: GET, POST
```

This means the API generally handles `OPTIONS` on the resource, whereas the **CORS policy** only allows browsers from permitted origins to issue actual `GET` and `POST` requests. In `Access-Control-Allow-Methods`, `OPTIONS` does not have to be listed merely because preflight uses `OPTIONS`.

**Never use `Allow` to make authorization decisions:** a client can authenticate validly yet lack permission to call `POST` on another tenant's resource. Likewise, `Access-Control-Allow-Methods` **does not replace HMAC, authorization, or rate limiting**.

## 5. Should HMAC be required on `OPTIONS`?

The answer depends on the kind of `OPTIONS` request and the API contract. Three cases must be distinguished:

| Request type | Caller | Is HMAC required? | Reason |
| --- | --- | --- | --- |
| **Valid CORS preflight** | Auto-generated by browser, with `Origin` and `Access-Control-Request-Method` | **Usually no** | The browser must query policy before sending the signed actual request |
| **Public capability-discovery OPTIONS** | `curl`, monitoring, HTTP clients | Per API policy; often public if non-sensitive | Resource provides basic communication metadata |
| **Private capability-discovery OPTIONS** | Partner backend holding a secret | **Can require its own HMAC** | Response content contains information restricted to authorized clients |

No blanket rule of "skip authentication for all `OPTIONS`" fits every system. **In particular, an `OPTIONS` endpoint returning sensitive data does not automatically become public** merely because its method is OPTIONS.

### 5.1. Recommended policy for a payment API

1. Define **which resources support CORS**, allowed origins, allowed actual methods, and accepted headers.
2. Place the CORS handler **before** the HMAC filter in a tested order.
3. Bypass HMAC only for **structurally valid preflights** that **pass CORS policy checks** and **trigger zero business actions**.
4. The actual `POST /v1/payments` request must always pass HMAC, time checks, nonce checks, and authorization.
5. If a custom OPTIONS endpoint needs authentication, specify an **explicit signing contract** for it; never mix it with browser preflight.

**Do not mechanically apply a "permitAll for all OPTIONS" rule** if your application exposes OPTIONS endpoints delivering authorization-gated content. Nor should you check only `method == OPTIONS` and bypass the entire HMAC filter across every path.

### 5.2. Identifying preflight accurately

Indicators of a CORS preflight are a request containing:

```text
method = OPTIONS
Origin: <origin>
Access-Control-Request-Method: <actual-method>
[Access-Control-Request-Headers: <requested-header-names>]
```

Detecting those indicators **is not authorization**. The server must also match `Origin`, requested method, requested header set, and path against the **CORS allowlist**. A non-browser client can supply these headers itself; therefore, **CORS preflight must never serve as proof of identity or authorization**, and the preflight response branch must produce no sensitive business side effects.

## 6. Designing safe CORS for requests carrying HMAC headers

When a server supports actual requests carrying `X-Client-Id`, `X-Key-Id`, `X-Timestamp`, `X-Nonce`, and `X-Signature`, the CORS policy must allow those header names for origins authorized to call the API from a browser. However, **allowing header names does not mean trusting header values**.

Example policy:

| Property | Example configuration | Security principle |
| --- | --- | --- |
| Allowed origins | `https://console.example.test` | Explicit list; never blindly reflect any `Origin` |
| Allowed actual methods | `GET`, `POST` | Grant only methods the web app genuinely needs |
| Allowed request headers | `Content-Type`, `X-Client-Id`, `X-Key-Id`, `X-Timestamp`, `X-Nonce`, `X-Signature`, `Idempotency-Key` | List matching SDK needs; disallow unnecessary sensitive headers |
| Preflight cache age | `Access-Control-Max-Age: 600` | Browsers may cap this at their own limit; never assume universal 600-second caching |
| Credentials policy | Enable only when explicitly required | For browser requests using credentials, never combine with wildcard `*` for `Access-Control-Allow-Origin` |
| Application auth | HMAC + timestamp/nonce + authorization | Always verify on the **actual request**, never relying on preflight |

### 6.1. Shared secrets should not live in browser JavaScript

There is a fundamental architectural constraint: **a browser cannot keep long-term secrets shipped to end users confidential**. If frontend JavaScript embeds a partner's HMAC shared secret, users or malicious scripts in page context can extract it and sign new requests. CORS **does not protect secrets**, because non-browser clients are not bound by CORS.

Therefore, for shared-secret HMAC APIs:

- Prefer **backend-to-backend**: the partner's server holds the secret and signs requests directly.
- If a web UI needs to trigger payment actions, consider a **Backend for Frontend (BFF)**: the browser authenticates to the application's own backend via an appropriate mechanism, and that backend holds the secret and signs HMAC calls to the payment service.
- Never place secrets in JavaScript bundles, localStorage, source maps, or publicly distributed mobile apps expecting them to remain hidden.
- CORS is only one part of browser interaction policy; it does not replace authentication, CSRF protection (when using cookies), authorization, or key protection.

For pure backend-to-backend integrations, **CORS preflight is unnecessary** because Java's `HttpClient`, `curl`, and server applications do not follow browser preflight rules.

## 7. When signing `OPTIONS` itself, the method must be `OPTIONS`

Some APIs have an OPTIONS endpoint that **genuinely requires HMAC** to expose partner-specific information. In that case, the OPTIONS request is **its own distinct request** and must be signed with the **actual method `OPTIONS`**, not the method mentioned in `Access-Control-Request-Method`.

Example:

```http
OPTIONS /v1/payments HTTP/1.1
Host: api.example.test
X-Client-Id: client-42
X-Key-Id: key-demo-01
X-Timestamp: 1795856400
X-Nonce: AAAAAAAAAAAAAAAAAAAAAA
X-Signature: <base64-hmac-sha256>
```

This is **not** a browser CORS preflight because it carries neither `Origin` nor `Access-Control-Request-Method`. Suppose the `HMAC-SHA256-V1` contract for this endpoint specifies:

- HTTP method **`OPTIONS`**, not `GET` or `POST`.
- Public path `/v1/payments`, **empty raw query**.
- No request body: `SHA-256(empty byte array)`.
- Sign `X-Client-Id`, `X-Key-Id`, `X-Timestamp`, and `X-Nonce`; omit `X-Signature` itself from the signed string.
- Canonical UTF-8 string of **9 lines**, joined by LF with **no trailing LF**.
- Empty raw query field represented by **one intentional blank line**.

Canonical request:

```text
HMAC-SHA256-V1
OPTIONS
/v1/payments

x-client-id:client-42
x-key-id:key-demo-01
x-timestamp:1795856400
x-nonce:AAAAAAAAAAAAAAAAAAAAAA
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

The blank line between `/v1/payments` and `x-client-id` **is part of the signed data**. The final line is the SHA-256 of **0 bytes**. If the server drops the blank line, appends a trailing LF, changes the path, or uses method `POST`, the HMAC will differ.

**Method integrity guarantee:** when the method is included in the canonical request, a valid signature for `OPTIONS` is **not** valid for `POST`. If the method is omitted from the signature, a signed request might be accepted on another endpoint/method if remaining fields fail to distinguish the action.

### 7.1. `OPTIONS *` requires a dedicated contract

For asterisk-form `*` request-targets, the contract must represent the target as `*` (not path `/`). Unless the application truly needs to support it, **avoid exposing signed endpoints for asterisk-form** rather than guessing how to normalize it. Test gateways, load balancers, and HTTP frameworks because some components do not forward special target forms intact.

## 8. Java 17 example: signing a standalone OPTIONS with HMAC-SHA-256

The code below shows building a **signed OPTIONS** request from a Java backend. It **must not be used to replace CORS preflight**. The secret must come from a key store matching the client and key ID, passed only as a byte array inside a trusted backend.

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SignedOptionsRequest {
    private static final SecureRandom RANDOM = new SecureRandom();

    private SignedOptionsRequest() {}

    public static HttpRequest create(
            URI uri, String clientId, String keyId, byte[] sharedSecret)
            throws GeneralSecurityException {
        Objects.requireNonNull(uri, "uri");
        Objects.requireNonNull(sharedSecret, "sharedSecret");
        if (!"https".equalsIgnoreCase(uri.getScheme())) {
            throw new IllegalArgumentException("HTTPS required");
        }
        if (!isSafeIdentifier(clientId) || !isSafeIdentifier(keyId)) {
            throw new IllegalArgumentException("Invalid client/key ID");
        }
        if (sharedSecret.length == 0 || uri.getRawFragment() != null) {
            throw new IllegalArgumentException("Invalid secret or URI");
        }

        String rawPath = uri.getRawPath();
        if (rawPath == null || !rawPath.startsWith("/")) {
            throw new IllegalArgumentException("Expected a public path");
        }
        String rawQuery = uri.getRawQuery() == null
                ? "" : uri.getRawQuery();

        String timestamp = Long.toString(Instant.now().getEpochSecond());
        byte[] nonceBytes = new byte[16];
        RANDOM.nextBytes(nonceBytes);
        String nonce = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(nonceBytes);

        String emptyBodySha256 = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(new byte[0]));

        String canonical = String.join("\n",
                "HMAC-SHA256-V1",
                "OPTIONS",
                rawPath,
                rawQuery, // Blank line if URI has no query.
                "x-client-id:" + clientId,
                "x-key-id:" + keyId,
                "x-timestamp:" + timestamp,
                "x-nonce:" + nonce,
                emptyBodySha256);

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(sharedSecret, "HmacSHA256"));
        byte[] fullTag = mac.doFinal(
                canonical.getBytes(StandardCharsets.UTF_8));
        String signature = Base64.getEncoder().encodeToString(fullTag);

        return HttpRequest.newBuilder(uri)
                .header("X-Client-Id", clientId)
                .header("X-Key-Id", keyId)
                .header("X-Timestamp", timestamp)
                .header("X-Nonce", nonce)
                .header("X-Signature", signature)
                .method("OPTIONS", HttpRequest.BodyPublishers.noBody())
                .build();
    }

    private static boolean isSafeIdentifier(String value) {
        return value != null
                && value.matches("[A-Za-z0-9._-]{1,80}");
    }
}
```

Example invocation from a Java backend:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

// sharedSecretBytes supplied by secret manager.
HttpRequest options = SignedOptionsRequest.create(
        URI.create("https://api.example.test/v1/payments"),
        "client-42", "key-demo-01", sharedSecretBytes);

HttpResponse<String> response = HttpClient.newHttpClient()
        .send(options, HttpResponse.BodyHandlers.ofString());
```

**Limitations of the example:**

- `key-demo-01` is an illustrative name; real secrets must belong to the right client/key and have sufficient entropy. Never hard-code production secrets.
- Use a **local `Mac` per computation** to avoid shared mutable state bugs across concurrent requests.
- `URI.getRawPath()` and `getRawQuery()` are safe only when the contract agrees to sign the **raw public target** and the gateway preserves those components. General URIs with complex encodings/queries require dedicated test vectors.
- The code above **does not** implement a verifier, replay store, authorization, or asterisk-form OPTIONS; those are server and infrastructure responsibilities.
- If a request is retried, the client must generate a new timestamp, nonce, and HMAC per contract; never automatically reuse a request whose nonce the server has already recorded.

## 9. Server design: branching between preflight and signed OPTIONS

The server must distinguish **requests needing a CORS policy answer** from **requests targeting an HMAC-protected OPTIONS resource**.

```mermaid
flowchart TD
    A[Receive HTTP request] --> B{Method is OPTIONS?}
    B -- No --> F[Go through auth flow for actual request]
    B -- Yes --> C{Has Origin and Access-Control-Request-Method?}
    C -- Yes --> D{Origin, requested method, headers, path allowed?}
    D -- No --> X[Reject per CORS policy]
    D -- Yes --> E[Return 2xx preflight + Access-Control-Allow-*]
    C -- No --> G{Dedicated OPTIONS endpoint requires auth?}
    G -- No --> H[Return safe metadata per HTTP policy]
    G -- Yes --> F
    F --> I[Check inputs, timestamp, key ID, and canonical request]
    I --> J{Valid HMAC?}
    J -- No --> Y[Reject authentication]
    J -- Yes --> K{Fresh nonce claimed atomically?}
    K -- No --> Y
    K -- Yes --> L[Authorize and handle exact method]
```

**This is logical flow, not production middleware code.** Any client can spoof `Origin` and `Access-Control-Request-Method`. Therefore, the preflight path should only advertise CORS policy for permitted resources; **it must never trigger transactions or return confidential information**. Validation of allowed methods/paths/headers must actually run, not rely merely on header presence.

### 9.1. Choosing where CORS middleware runs

In Spring Boot/Spring Security or an equivalent gateway, processing CORS **before** requiring HMAC authentication is usually necessary for preflight to work. Example Spring Web configuration direction:

```java
// Illustrative Spring Web snippet; omits SecurityFilterChain,
// HMAC filter, and corresponding imports.
@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration cors = new CorsConfiguration();
    cors.setAllowedOrigins(List.of("https://console.example.test"));
    cors.setAllowedMethods(List.of("GET", "POST"));
    cors.setAllowedHeaders(List.of(
            "Content-Type",
            "X-Client-Id",
            "X-Key-Id",
            "X-Timestamp",
            "X-Nonce",
            "X-Signature",
            "Idempotency-Key"));
    cors.setAllowCredentials(false);
    cors.setMaxAge(600L);

    UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/v1/**", cors);
    return source;
}
```

When integrating with Spring Security, **enable CORS in the security filter chain** and ensure the custom HMAC filter does not block preflight before the CORS filter handles it. Additional configuration may be needed for authentication entry points, filter ordering, authorization, and API gateway policies. This snippet **is not a complete production configuration**.

**Note:** `setAllowedMethods` here lists the **actual methods of CORS requests**; you do not need to add `OPTIONS` merely so browsers can send preflight. The server can also emit `Allow` for resource OPTIONS via separate HTTP logic.

### 9.2. Do not treat "CORS = authentication"

CORS configuration **does not prove the caller** is a trusted application. The `Origin` header is not a credential; non-browser clients can set any origin they choose. A `POST` with an invalid HMAC **must be rejected** even when `Origin` is in the allowlist. Conversely, a Java backend with a valid HMAC does not need to send `Origin` to authenticate.

Continue enforcing:

- HMAC over the **actual canonical request**, including method `POST`, URI, signed headers, and body hash per contract.
- Signed timestamp, nonce, and a shared replay store with atomic writes.
- Key rotation by `clientId`/`keyId`; reject revoked keys.
- **Authorization** by scope, merchant, and resource—never infer permissions from a signature alone.
- **Idempotency** when side-effecting operations require safe retries.

## 10. Hands-on preflight testing with `curl`

You can simulate a preflight using `curl` without a browser:

```bash
curl -i -X OPTIONS 'https://api.example.test/v1/payments' \
  -H 'Origin: https://console.example.test' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type,x-client-id,x-key-id,x-nonce,x-signature,x-timestamp'
```

When policy allows it, a sound result is a 2xx response with `Access-Control-Allow-Origin` matching the origin, `Access-Control-Allow-Methods` allowing `POST`, and `Access-Control-Allow-Headers` covering the requested header names. No sensitive content should appear in the response.

Test a disallowed origin:

```bash
curl -i -X OPTIONS 'https://api.example.test/v1/payments' \
  -H 'Origin: https://unknown.example.test' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: x-signature'
```

The server must **not grant CORS access to this origin** (it may return an error code or omit the allow headers); never blindly reflect `https://unknown.example.test` into `Access-Control-Allow-Origin`.

Test a plain OPTIONS inquiry:

```bash
curl -i -X OPTIONS 'https://api.example.test/v1/payments'
```

The third request **lacks `Origin`/`Access-Control-Request-Method`**, so it is not a CORS preflight as defined above. The server may return general OPTIONS metadata, require HMAC for a dedicated endpoint, or reject the method per API contract.

**Testing note:** `curl` does not enforce CORS rules like a browser; it only lets you inspect status codes and response headers. Therefore **real browser testing** is still necessary to verify preflight caching, credentials, headers, and how JavaScript reads responses.

## 11. Verifying HMAC for the actual request after preflight

An allowed preflight **does not mean the subsequent `POST` is authenticated**. When the actual request reaches the server, the verifier must:

1. Confirm the actually received method is `POST`; place `POST` itself into the canonical request. Never sign using `Access-Control-Request-Method` from the preflight.
2. Use the agreed public URI/route; preserve raw path/query or apply a transparent canonicalization rule.
3. Determine the signed header set per contract version, including `clientId`, `keyId`, timestamp, nonce, and consequential business headers.
4. Compute `SHA-256` over the **actually received** body bytes and include the hash in the canonical request if required by contract.
5. Look up the secret for the active client/key ID, compute `HMAC-SHA-256`, and verify tag length/encoding.
6. Check the timestamp and **used nonces** against the shared replay store; never skip nonce checks just because preflight was cached.
7. Authenticate the principal, enforce **authorization** on merchant/resource, and apply **idempotency** on operation retries.
8. Return the business response with appropriate CORS headers for valid origins when invoked from a browser.

If the gateway verifies HMAC before forwarding to the backend, it must protect the authenticated identity on the internal channel; the backend must never trust an `X-Authenticated-Client` header set by an Internet client.

### 11.1. Preflight cache vs. nonce replay store

| Mechanism | Where stored | Purpose | Interchangeable? |
| --- | --- | --- | --- |
| **CORS preflight cache** | Browser (per browser rules) | Avoid repeating CORS policy queries too often | No |
| **Replay nonce store** | HMAC-verifying server/gateway | Identify already-accepted signed requests | No |
| **Idempotency store** | Business layer | Avoid re-executing the same business intent | No |

`Access-Control-Max-Age: 600` **does not mean nonces have a 600-second TTL**. Nonce TTL must depend on the timestamp acceptance window and acceptance time. Browser caching of preflight results also **never bypasses** HMAC verification or authorization on the actual request.

## 12. Risks across proxies/gateways and HTTP versions

With OPTIONS, the gateway often handles CORS. Yet the authentication boundary must be tight to avoid two opposite bugs: **wrongly blocking preflights** or **bypassing HMAC for actual requests**.

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Browser reports preflight `401` | HMAC/JWT filter runs before CORS and demands signature on OPTIONS | Run CORS policy before auth for **valid preflights** |
| Browser reports `403` despite valid origin | Origin/method/headers incompletely configured | Check requested method, signed header names, route |
| Preflight succeeds yet JS still reports CORS error | Actual response missing CORS headers or wrong credentials policy | Check the **`POST` response**, not just the preflight |
| `curl` HMAC POST works while browser fails | Backend needs no CORS; browser needs preflight | Test through real browser and gateway |
| Custom OPTIONS leaks info | Auth skipped for **every** OPTIONS | Separate public/preflight/HMAC-protected OPTIONS endpoints |
| Gateway path rewrite breaks HMAC | Sender and backend see different paths | Verify at gateway before rewrite or pass trusted public target |
| `OPTIONS *` converted to `/` | Proxy/framework fails to preserve asterisk-form | Disallow or define explicit boundary/signing contract |
| Spoofed `Origin` header | Origin treated as client identity | Never use CORS as authentication |
| Signature header duplicated or merged | Proxy handles duplicate headers differently from verifier | Reject ambiguous input early at boundary |
| OPTIONS cached wrongly across origins | Missing `Vary`/cache configuration | Vary responses properly per policy; test caching |
| Key rotation causes `401` on actual request | Sender uses new key ID with old secret | Verify keyId/secret pair and validity status |
| Bodyless OPTIONS has wrong body hash | One side hashes `""`, other hashes `{}` or newline | Use `SHA-256` of **0 bytes** for noBody contracts |

### 12.1. HTTP/2, HTTP/3, and pseudoheaders

Different HTTP versions transmit methods/paths differently. In HTTP/2, `:method` and `:path` are *pseudoheaders*, not ordinary headers; special `OPTIONS *` forms require proper stack support.

For HMAC, define **public semantic method and request-target** in the canonical contract rather than directly signing HTTP/1.1 wire framing bytes or raw HTTP/2 pseudoheader wire representations. Gateway tests must prove that sender and verifier construct **the exact same method/path/query** after any protocol translation.

## 13. Required test cases

The following matrix separates **CORS behavior** from **HMAC behavior**:

| Test case | Request | Expected result |
| --- | --- | --- |
| Valid preflight | `OPTIONS` + allowlisted origin/method/headers | Returns CORS policy; does not require `POST` HMAC |
| Disallowed origin | Preflight from unfamiliar origin | Does not grant CORS access |
| Disallowed method | Preflight asks for `DELETE` when only `GET`/`POST` allowed | Disallows requested method |
| Disallowed header | Preflight asks for header outside allowlist | Disallows that header set |
| Missing `Origin` | `OPTIONS` without Origin | Handled as ordinary OPTIONS, not auto-treated as preflight |
| Missing requested method | `OPTIONS` with `Origin` only | Not handled as a valid preflight |
| Ambiguous/duplicate header | Two different `Access-Control-Request-Method` values | Rejected or strictly handled by HTTP/CORS stack, never picked arbitrarily |
| Actual request without signature | `POST` after allowed preflight missing HMAC | Authentication rejected |
| Actual request with wrong signature | `POST` with mismatched tag | Authentication rejected |
| Actual request with valid signature | `POST` signing method/URI/headers/body | Proceeds to timestamp/nonce/authorization |
| Swap `POST` to `OPTIONS` | Keep tag signed for POST | Invalid HMAC if OPTIONS endpoint requires signing |
| Valid signed OPTIONS | Backend signs `OPTIONS /v1/payments` with fresh nonce | Server verifies per dedicated contract and enforces permissions |
| Replayed signed OPTIONS | Resend exact request with used nonce | Blocked by that endpoint's replay policy |
| Expired timestamp | Signed OPTIONS or POST with valid HMAC but stale timestamp | Rejected per timestamp window |
| Asterisk-form OPTIONS | `OPTIONS *` via gateway | Accepted only if properly supported; never conflated with `/` |
| Preflight cache | Repeat preflight while browser cache permits | Browser may reuse policy, while POST is still authenticated separately |
| Actual response missing CORS | Preflight passes, POST succeeds without allow-origin | JavaScript cannot read response; fix CORS on actual response |
| Key rotation | POST signed with new/revoked key | Only permitted keys authenticate |
| Proxy rewrite | Preflight passes, POST path altered | HMAC uses contract public target or rejects |
| Unauthorized tenant | Valid HMAC and nonce, POST targets another merchant | Authorization rejects |
| Backend client | Java `HttpClient` sends POST directly | No browser CORS preflight generated |

**Do not test by sending forged requests to unauthorized services.** Use sandboxes and test secrets. `curl` snippets help inspect headers, while real browser tests validate actual preflight behavior.

## 14. Analysis and design exercise

A company has an admin console at `https://console.example.test`, an API at `https://api.example.test`, and a partner backend using HMAC-SHA-256. The API accepts `POST /v1/payments` with `Content-Type: application/json`, `X-Client-Id`, `X-Key-Id`, `X-Timestamp`, `X-Nonce`, and `X-Signature`. The gateway handles CORS and the backend checks HMAC.

Answer the following:

1. What request does the browser send before `POST`? Why do the HMAC headers trigger a preflight?
2. Does `Access-Control-Request-Method: POST` mean the preflight request itself uses method `POST`?
3. If the backend demands `X-Signature` on all `OPTIONS` requests, what issue will browsers encounter?
4. If the gateway allows all origins and returns `Access-Control-Allow-Methods: POST`, does that make `POST` valid without HMAC?
5. Why should the partner's shared secret not be embedded in the admin console's JavaScript?
6. If the backend exposes `OPTIONS /v1/payments` containing private details, can it require HMAC? Is that the same as CORS preflight?
7. A client signs an `OPTIONS` request using `POST` in the canonical string. What happens when the server verifies using the actual `OPTIONS` method?
8. Do `OPTIONS *` and `OPTIONS /` have the same request-target? What must be checked at the proxy?
9. Preflight succeeds, yet JavaScript still cannot read the `POST` response. Besides HMAC, what should you inspect?
10. If the server receives a validly signed `POST` with an old nonce or lacking merchant permission, which steps must still reject it?
11. When testing preflight via `curl`, can you conclude browsers will definitely behave identically?
12. Is `Access-Control-Max-Age` the TTL of the replay nonce store?

**Answer hints:** (1) CORS `OPTIONS` when preflight rules apply; (2) no, OPTIONS is the preflight's method, POST is only the intended method; (3) preflight lacks a business signature and may get 401; (4) no, CORS does not authenticate; (5) secrets can be extracted, so sign at backend/BFF; (6) yes, that is a dedicated OPTIONS needing auth policy; (7) HMAC mismatch; (8) no, preserve `*`; (9) CORS headers on the actual response and credentials policy; (10) replay store/authorization; (11) no, `curl` does not run browser CORS algorithms; (12) no, the two caches serve different purposes.

## 15. Summary

**`OPTIONS` is a capability-discovery HTTP method, not automatically a business operation and not synonymous with CORS.** CORS preflight is a specific browser-generated use of OPTIONS to ask in advance whether the actual request is permitted by CORS policy. Consequently, an HMAC API must **handle valid preflights per policy before signature-enforcing filters**, yet **never skip authentication for actual requests** or sensitive OPTIONS endpoints.

When a dedicated OPTIONS endpoint requires HMAC, **the `OPTIONS` method must be signed** along with the proper URI, headers, and body/body-hash per contract; timestamp/nonce, key rotation, and authorization must still be verified like any other signed request. Test the entire path **sender -> gateway/CORS -> verifier -> business service**, distinguish `Allow` from `Access-Control-Allow-Methods`, never treat `Origin` as proof of identity, and never embed shared secrets in the browser.
