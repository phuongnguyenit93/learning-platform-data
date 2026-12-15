# HMAC at the Service When Requests Pass Through Gateways and Proxies

## 1. Why Place the HMAC Verification Step at the Service?

In the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module, a client signs an HTTP request using **HMAC with a shared secret** and an agreed **canonical request**. The signed message may include the HTTP method, URI, a set of headers, and/or the body digest. The server must verify the signature, check the timestamp/nonce to prevent replay attacks, handle key rotation, and make authorization decisions **after** authenticating the identity.

The **Gateways and Proxies** chapter examines a very practical problem: requests pass through one or more intermediary layers before reaching the Java application. The **HMAC at the service** lesson explains how a service verifies the HMAC signature itself at the endpoint of the HTTP path, while the gateway still handles tasks such as routing, TLS termination, rate limiting, traffic observability, and load balancing.

For example, a partner calls:

~~~http
POST /public/v1/payments?source=partner HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: merchant-a-k7
X-Timestamp: 2026-11-28T03:20:00Z
X-Nonce: 377eb9ab-a711-4ec2-b4a4-19b9dfd2f6a1
X-Signature: <base64-hmac-sha256>

{"amount":125000,"currency":"VND"}
~~~

The gateway forwards the request to the service, possibly with an internal URI such as `/payments`. If the service uses the internal URI to construct the canonical request while the client signed `/public/v1/payments`, signature verification will fail even if the client holds the correct secret. More dangerously, if the service blindly trusts a header like `X-Original-URI` supplied by the caller, an attacker can decouple the verified data from the actual resource being invoked.

**The learning objective** is to design the signing contract and trust boundaries so that the service verifies the exact **request signed by the client**, binds it to the actual action the service will execute, does not trust data from unauthenticated proxies, and prevents invalid requests from executing business logic.

## 2. Verification Placement in the Architecture

~~~mermaid
flowchart LR
    C[Client / Partner] -->|HTTPS + HMAC| G[Gateway]
    G -->|Protected internal channel| P[Reverse proxy / service mesh]
    P -->|Routed request| S[Payment service]
    S --> V{HMAC + timestamp + nonce}
    V -- Invalid --> X[401 / 503; stop processing]
    V -- Valid --> A{Authorized?}
    A -- No --> F[403]
    A -- Yes --> B[Controller + business logic]
~~~

**HMAC verification at the service** means the service itself decides whether a request has valid authentication proof. The gateway may block dangerous connections or rate-limit requests, but the service must have complete, trustworthy data to verify the signed components. Three architectural approaches must be distinguished:

| Approach | Where signature is verified | Characteristics |
|---|---|---|
| HMAC at the service | Destination service | Secrets and authentication decisions reside at the service; the gateway must preserve or securely transfer the signed data |
| HMAC at the gateway | Gateway | The gateway authenticates once, then forwards a **protected identity assertion** to the service; the service must trust the assertion and still check authorization |
| Verification at both layers | Gateway and service | Can increase control across multiple boundaries, but requires aligning canonical contracts and secret/trust management; adds latency and complexity |

No single option fits every system. This lesson focuses in depth on the **first approach**. Placing HMAC at the service is often useful when the service manages partner keys independently, needs to verify signatures itself before executing business logic, or when the gateway is responsible only for routing and is not permitted to access secrets.

However, verification placement is an **architectural decision** that does not automatically create end-to-end guarantees. If the gateway modifies body bytes before delivering them to the service, the service may lack the data needed to verify the original signature. If a proxy sends unauthenticated metadata, the service may be misled about the URI the client called.

## 3. Division of Responsibilities Between Gateway and Service

| Responsibility | Gateway / proxy | Service |
|---|---|---|
| Internet-facing TLS, connection limits, anomalous traffic protection | Usually handled at the edge | Accepts traffic only from protected paths |
| Mapping public routes to internal routes | Performs and records the mapping | Knows which internal route corresponds to the resource the client is permitted to sign |
| Forwarding method, path/query, headers, body | Must not break the signing contract; protects forwarded metadata | Reads the exact signed representation |
| Shared secret / key rotation | Does not need to hold secrets in the service-verify model | Looks up keys by key ID, validity, and client/tenant scope |
| HMAC signature | May perform syntactic prechecks; has no authority to self-authenticate unless delegated | Computes the expected HMAC and compares |
| Timestamp, nonce, and replay | May assist with rate limiting | Verifies time and atomically claims the nonce before business logic |
| Authentication | Must not assign a client ID based on caller-supplied headers | Builds the principal from the verified key |
| Authorization | Coarse-grained edge blocking if needed | Checks authorities, tenant, and resource permissions |
| Audit and response | Attaches trusted request ID, observes edge errors | Records authentication/authorization outcomes and sends appropriate status |

A client sending `X-Key-Id: merchant-a-key-7` is only **declaring which key it intends to use**. Only after the service verifies the HMAC using the corresponding key does the identity carry authentication proof. `X-Forwarded-For`, the gateway IP, or an `X-Client-Id` header cannot replace this step.

## 4. Sign the "External Request" or the "Internal Request"?

This is the most critical decision when HMAC resides at the destination service.

### 4.1. Two URIs Can Differ

For example:

~~~text
Client sees:  POST https://api.example.test/public/v1/payments?source=partner
Gateway:      rewrite /public/v1/payments  ->  /payments
Service sees: POST http://payment-service:8080/payments?source=partner
~~~

If the signing contract includes the public raw path `/public/v1/payments`, the service must not substitute `/payments` when computing HMAC; both sides would use different canonical strings.

Three viable models exist:

1. **Preserve the signed representation.** The gateway forwards the path/query and body in a form the service can observe identically to the client; the service canonicalizes over that exact representation.
2. **Transfer authenticated original metadata.** The gateway rewrites for routing but passes the public target in protected internal metadata. The service uses the metadata only after identifying the trusted gateway and verifying the public target against allowed internal routes.
3. **Sign a logical resource independent of physical routes.** The contract signs a stable logical identifier, such as a resource ID or canonical endpoint ID; both the service and gateway must map this identifier to a single operation. Do not allow the client to pick one logical route and affect a different endpoint.

**Do not blindly treat `X-Original-URI` or `X-Forwarded-Prefix` as truth.** These headers can be sent by an Internet client or concatenated/overlaid across multiple hops. If the public target must be transferred, specify who is authorized to issue the metadata, who may modify it, and how the service verifies it.

### 4.2. Pattern for Transferring Trusted Metadata

Suppose an environment allows the gateway to pass internal headers to the service:

~~~text
X-Internal-Original-Method: POST
X-Internal-Original-Target: /public/v1/payments?source=partner
X-Internal-Route-Id: payments.create.v1
~~~

**These headers are an illustrative convention of a single system**, not a universal standard. They may be trusted only when **all** of the following conditions hold simultaneously:

- The ingress **strips or overwrites** any headers with the same names arriving from untrusted clients; it does not keep old values or append multiple entries.
- The service accepts connections only from authenticated gateways/proxies, such as via mTLS with workload identity and network policy; there is no direct call path from the Internet or from unauthorized workloads.
- Every intermediate hop is trusted, or the metadata is protected by a dedicated integrity/provenance verification mechanism. An untrusted hop could alter headers after ingress.
- The service checks a **valid mapping** from the public method/target/route ID to the internal endpoint being executed. Metadata claiming `payments.create.v1` must not be allowed to execute `payments.refund.v1`.
- The service still verifies the **original client HMAC signature** over the agreed canonical request. Having the gateway send metadata does not make that metadata proof of the partner's identity.

If this chain of conditions cannot be guaranteed, prefer a design that does not rely on trusting forwarded headers, or use an assertion signed separately by the gateway for the service to verify. **The gateway's signature and the client's HMAC are two layers with two distinct identities and trust models.**

### 4.3. Mapping Must Bind to the Business Operation

Suppose a client signs the public route `POST /public/v1/payments`. The gateway accidentally maps it to `POST /internal/refunds`. If the service verifies only the public route signature without cross-checking the route mapping, a valid signature could be applied to a different operation.

The service should enforce an invariant:

~~~text
signedMethod + signedPublicTarget
        must map to
actualInternalMethod + actualRouteId
        according to server-controlled configuration.
~~~

For example, a fixed route ID is attached during routing, and the service then compares it against the endpoint handler and the declared URI contract. Do not construct identity or resources from untrusted headers and assume they represent the client's authority.

## 5. A Proxy-Stable Canonical Request Contract

For illustration, suppose HMAC-V1 signs the following components:

~~~text
HMAC-V1
<UPPERCASE_HTTP_METHOD>
<PUBLIC_RAW_PATH>
<PUBLIC_RAW_QUERY_OR_EMPTY>
<KEY_ID>
<UTC_TIMESTAMP>
<NONCE>
<LOWERCASE_HEX_SHA256_OF_RAW_BODY_BYTES>
~~~

For the opening request, an example canonical string is:

~~~text
HMAC-V1
POST
/public/v1/payments
source=partner
merchant-a-key-7
2026-11-28T03:20:00Z
377eb9ab-a711-4ec2-b4a4-19b9dfd2f6a1
<64-char-hex-sha256-of-body-bytes>
~~~

Then compute:

~~~text
expected = HMAC-SHA256(secret(keyId), UTF8(canonical))
received = strictBase64Decode(X-Signature)
valid = constantTimeCompare(expected, received)
~~~

This is only an **illustrative contract**. A real contract must specify the algorithm, encoding, version, normalization rules for each field, which bytes are signed, and line ordering. To prevent ambiguity caused by newlines or control characters, restrict valid header/URI characters and per-field lengths, or use a canonical format with explicit length prefixes.

### 5.1. Path, Query, and Host

For requests traversing proxies, these fields easily change:

| Component | Risk | Rule to agree upon |
|---|---|---|
| Method | `X-HTTP-Method-Override` or routing changes the method | The signed method must be bound to the actual business method |
| Path | Prefix rewrites, `%2F` decoding, dot-segments, double slashes, trailing slashes | Sign a deterministic URI representation; route mapping must be consistent |
| Query | Key order, duplicate keys, `+` vs `%20`, percent-encoding | Choose raw query or a fully specified canonical query |
| Host/scheme | TLS termination changes `https` to `http`; internal host differs from public host | If signing host/scheme, use a protected public authority or a logical endpoint identifier |
| Header | Header name casing, OWS, duplicate/merged values, proxy-added headers | Sign only a defined set of headers with explicit canonicalization and duplicate-handling rules |
| HTTP version | HTTP/2 pseudo-headers differ from HTTP/1.1 | Sign agreed semantics, independent of per-version wire syntax |

A change that **does not alter business semantics** can still break HMAC if the canonical bytes differ. For example, `a=1&b=2` differs from `b=2&a=1` when the contract signs the raw query verbatim; therefore, shared test vectors across client, gateway, and service are essential.

If choosing a sorted canonical query, specify how duplicate parameters such as `role=user&role=admin` are handled; otherwise, the service might verify one value while the handler consumes another, creating **HTTP parameter pollution**.

### 5.2. Headers and Data Not Suitable for Proving Identity

Do not blindly include every HTTP header in the signing string: `Connection`, `Transfer-Encoding`, and hop-by-hop headers may be stripped by proxies; `Via`, `X-Request-Id`, or `X-Forwarded-*` may be added at various hops. Choose a semantically meaningful, contractually stable set of headers, such as `Content-Type` if it determines how the payload is interpreted.

If a header can have multiple values, the contract must specify whether they are allowed, how they are joined, and how whitespace is treated. For authentication-critical headers such as `X-Signature`, `X-Key-Id`, `X-Timestamp`, and `X-Nonce`, **reject duplicates or malformed syntax**, rather than letting the gateway pick the first value and the service pick the last.

Do not include `X-Forwarded-For` in partner identity: IP addresses may be used as a rate-limiting/throttling signal after identifying a trusted proxy, but proof of possessing the shared secret comes solely from the verified HMAC signature.

### 5.3. Body Bytes, Compression, and Buffering

If the contract signs the SHA-256 of **raw body bytes**, those exact bytes must be preserved from the signing point to the verification point:

- The gateway/WAF must not parse JSON and re-serialize it, changing field order, whitespace, newlines, or charset before the service verifies.
- If gzip is used, specify whether the signature applies to **compressed bytes** or **decompressed bytes**; do not choose implicitly based on service state.
- HTTP chunked framing and transport headers can change across hops; sign the **entity body bytes defined in the contract**, not raw framing tied to a connection version.
- The service must read the payload within a size limit and ensure the handler can still read the body after verification (a Servlet wrapper that replays the body, or an appropriate WebFlux `DataBuffer`/request decorator).
- For large uploads or streaming, use a purpose-built streaming signing protocol or integrity digest design, rather than unbounded buffering or skipping signature checks.

For example, these two JSON strings produce the same data object but **have different bytes**:

~~~json
{"amount":125000,"currency":"VND"}
~~~

~~~json
{ "currency": "VND", "amount": 125000 }
~~~

If the signature protects the raw body, the two payloads have different SHA-256 digests. Parsers/serializers in proxies must not silently alter the data.

## 6. HMAC Verification Flow at the Service

### 6.1. From Receiving the Request to Issuing Authentication

~~~mermaid
flowchart TD
    A[Receive request from gateway] --> B{Are proxy source and metadata trusted?}
    B -- No --> X[Block at internal boundary]
    B -- Yes --> C[Enforce size limit + read input]
    C --> D{Reconstruct signed public target and valid mapping?}
    D -- No --> R[Reject]
    D -- Yes --> E[Parse keyId, timestamp, nonce, signature]
    E --> F[Look up active key by client/tenant]
    F --> G{Timestamp within window?}
    G -- No --> U[401]
    G -- Yes --> H[Canonical HMAC + constant-time compare]
    H -- Mismatch --> U
    H -- Match --> I{Atomic nonce claim succeeded?}
    I -- Already seen --> U
    I -- Nonce store error --> S[503 fail closed]
    I -- New --> J[Authenticated principal]
    J --> K{Sufficient authorities and resource ownership?}
    K -- No --> L[403]
    K -- Yes --> M[Controller and side effects]
~~~

A sound sequential flow:

1. The service receives the request over a protected network path; if external target metadata is present, verify the gateway source, sanitization, and configured route mapping.
2. Validate the method, required headers, encoding, version, body size limits, and URI syntax. Do not trust a value merely because it appears in a header.
3. Extract the key ID and look up the secret and validity scope from the server-side key store. The key ID is only a **lookup hint**, not authentication.
4. Parse the timestamp and check clock skew against the server's UTC clock. For example, use a ±5-minute window if permitted by the contract; do not assume this duration is an HMAC standard.
5. Canonicalize according to the version, use the agreed body bytes, and compute the expected HMAC. Strictly decode the signature and compare bytes using a comparison with minimal data-dependent timing, such as `MessageDigest.isEqual`.
6. Only after the signature matches, **atomically claim the nonce** scoped by client/key with a TTL. A duplicate nonce is a replay; if Redis/DB is unavailable, do not let the request pass.
7. Build the `Authentication` with principal, tenant, and authorities from trusted server-side data. Do not take self-declared roles from the request to grant privileges.
8. Authorization checks endpoint, tenant, and resource permissions before executing business logic. The service should distinguish **401 unauthenticated** from **403 authenticated but lacking permission**.

If timestamp/nonce are signed but **not checked**, a signature can be replayed for a long time. If the nonce is checked and then recorded in two separate operations, two concurrent requests can both get through.

### 6.2. Atomic Nonce Checking Across Multiple Replicas

When a service runs multiple instances behind a load balancer:

~~~text
Gateway  -->  payment-service-1  --\
                                  +--> Shared atomic nonce store
Gateway  -->  payment-service-2  --/
~~~

**Do not use an in-memory `HashSet` or per-instance cache** to prevent replays across replicas. A nonce processed by instance A and later replayed to instance B would still succeed.

Example Redis operation:

~~~text
SET hmac:nonce:<client-id>:<key-id>:<hash(nonce)> 1 NX PX <ttl-ms>
~~~

Meaning: store the key only if it does not already exist, along with its time-to-live **in a single atomic operation**. If the result indicates the key already existed, return an authentication failure. The nonce key should be built from server-verified scope and a format/length-validated hash of the nonce, rather than concatenating arbitrary input directly.

The TTL must cover the entire **remaining replay acceptance window**, measured from the claim time. For example, if timestamps are accepted within `now ± W`: a request with a future-skewed timestamp near `now + W` can remain valid until `now + 2W`. Using a fixed TTL of `W` from the claim time risks letting the nonce record expire before the timestamp expires. You can set the expiry to `signedTimestamp + W + safetyMargin` (if evaluated strictly under the contract), or use a TTL large enough for any accepted request.

Redis unavailability means **replay protection cannot be guaranteed**, typically returning 503. Do not automatically allow requests through to "preserve uptime." For write requests such as creating a payment, **an HMAC nonce differs from an idempotency key**: the nonce prevents reuse of a signed message; the idempotency key protects retry semantics and avoids creating duplicate transactions.

### 6.3. Key Rotation in the Backend

Each key ID should be associated with a client/tenant, secret, algorithm, status, validity window, and assigned permissions. To rotate safely:

- The client switches to the new key ID; the service continues accepting the old key **only during the approved overlap window**.
- Every instance and key cache must update validity and revocation policies consistently; avoid instances accepting revoked keys due to stale caches.
- Do not try all secrets and pick whichever matches; that weakens key transparency and scoping while increasing verification cost.
- Do not let the gateway decide tenant/authority from the key ID before the service verifies the signature; the service must resolve it against the trusted key store.
- When key compromise is suspected, revoke and stop accepting it immediately per policy; rotating keys does not prevent replays if nonce/timestamp are not checked.

## 7. Java Example: Computing and Verifying Signatures Using the Public Request

The following Java 17+ example focuses on the **expected signature computation** and comparison over values already extracted, source-verified, and normalized by the HTTP adapter. This is a component used inside the service; it **does not** by itself handle gateway authentication, raw body capture, authorization, nonce storage, or secret management.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacV1 {
    private HmacV1() {}

    public static String canonical(
            String method,
            String signedPublicRawPath,
            String signedPublicRawQuery,
            String keyId,
            String timestamp,
            String nonce,
            byte[] bodyBytes) {

        // Call after the adapter has authenticated the public target source and
        // rejected control characters, duplicate header values, and malformed values.
        // signedPublicRawQuery = "" if there is no query.
        String bodyDigest = sha256Hex(bodyBytes);
        return String.join("\n",
                "HMAC-V1",
                method,
                signedPublicRawPath,
                signedPublicRawQuery,
                keyId,
                timestamp,
                nonce,
                bodyDigest);
    }

    public static boolean validSignature(
            byte[] secret, String canonical, String signatureBase64) {
        try {
            // Base64.getDecoder() rejects invalid characters.
            // The adapter must bound header length before decoding.
            byte[] provided = Base64.getDecoder().decode(signatureBase64);
            if (provided.length != 32) {
                return false; // HMAC-SHA256 always produces 32 bytes.
            }

            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret, "HmacSHA256"));
            byte[] expected = mac.doFinal(
                    canonical.getBytes(StandardCharsets.UTF_8));
            return MessageDigest.isEqual(expected, provided);
        } catch (IllegalArgumentException badBase64) {
            return false;
        } catch (GeneralSecurityException cryptoFailure) {
            // Algorithm/crypto provider failures must be handled as system errors.
            throw new IllegalStateException("Cannot evaluate HMAC", cryptoFailure);
        }
    }

    private static String sha256Hex(byte[] bytes) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            return HexFormat.of().formatHex(digest.digest(bytes));
        } catch (GeneralSecurityException cryptoFailure) {
            throw new IllegalStateException("Cannot compute SHA-256", cryptoFailure);
        }
    }
}
~~~

In Java, `Mac` is a mutable object; the example creates a fresh instance per computation rather than sharing a single `Mac` across requests or threads. `MessageDigest.isEqual` compares two byte arrays more safely than `String.equals` on a client-supplied signature. Decode and evaluate the signature **only after bounding header size**, avoiding wasted CPU and memory before input validation.

### 7.1. Service Adapter: Reading the Right Data and Stopping at the Right Place

The pseudocode below illustrates orchestration inside a Servlet filter or reactive security filter. I/O operations must match the framework's model; in particular, **never call `block()` on the WebFlux event loop**.

~~~text
authenticate(exchange):
    assertRequestArrivedThroughTrustedGatewayChannel()
    route = resolveActualInternalRoute(exchange)
    external = resolveAuthenticatedPublicTarget(exchange)
    assertAllowedMapping(external.method, external.target, route)

    headers = parseSingleRequiredHmacHeaders(exchange)
    assertAllowedAlgorithmAndVersion(headers)
    bodyBytes = readBodyWithLimitAndReplayForDownstream(exchange)

    key = keyStore.findActiveById(headers.keyId)
    if key missing/revoked: throw InvalidCredentials
    if timestamp outside allowed UTC window: throw InvalidCredentials

    canonical = HmacV1.canonical(
        external.method, external.rawPath, external.rawQuery,
        headers.keyId, headers.timestamp, headers.nonce, bodyBytes)

    if !HmacV1.validSignature(key.secret, canonical, headers.signature):
        throw InvalidCredentials

    if !nonceStore.atomicClaim(
        key.clientId, key.keyId, headers.nonce, calculatedExpiry):
        throw InvalidCredentials

    principal = authenticatedPrincipal(
        key.clientId, key.tenant, key.serverGrantedAuthorities)
    continueSecurityChainWith(principal)
    // Authorization decides whether the handler may be invoked.
~~~

**Do not place `nonceStore.atomicClaim` before signature verification.** An attacker could use forged requests to consume valid nonces of legitimate requests or flood the nonce store. Exceptions from key/nonce store failures must be classified separately as infrastructure errors and handled fail-closed.

In Servlet stacks, if a filter consumes `ServletInputStream` to hash it, a request wrapper must support replaying the body to the controller; `ContentCachingRequestWrapper` caches only bytes already read and **does not automatically guarantee** that a controller can re-read a stream consumed by a filter. In WebFlux, working with `Flux<DataBuffer>` requires bounding size, releasing buffers per contract, and using an appropriate `ServerHttpRequestDecorator` once the body has been collected.

### 7.2. The Gateway ↔ Service Contract Is Dedicated Configuration

Example deployment contract documentation (pseudoconfiguration, **not a directly runnable Nginx/Envoy configuration file**):

~~~yaml
externalRoute: "POST /public/v1/payments"
internalRouteId: "payments.create.v1"
internalMethod: "POST"
internalPath: "/payments"
clientSigns:
  scheme: "HMAC-V1"
  uri: "public-raw-path-and-query"
  body: "SHA-256-of-original-body-bytes"
gatewayRules:
  rejectOrStripClientHeaders:
    - "X-Internal-Original-Method"
    - "X-Internal-Original-Target"
    - "X-Internal-Route-Id"
  forwardTrustedMetadataOnlyOver: "authenticated-internal-channel"
serviceRules:
  validateGatewayIdentity: true
  validatePublicToInternalRouteMapping: true
  verifyClientSignature: true
  requireAtomicNonceClaim: true
~~~

This example clarifies which side creates and is authorized to trust metadata; it does not replace a concrete proxy configuration or network deployment policy.

## 8. Error Responses and Authorization

| Condition | Handling at the service | Typical status |
|---|---|---|
| Missing HMAC on a required route | Stop before business logic | **401 Unauthorized** |
| Unknown key ID, wrong signature, expired timestamp, duplicate nonce | Stop without leaking detailed cause to the client | **401 Unauthorized** |
| Valid HMAC but client/tenant lacks resource or action permission | Rejected by authorization | **403 Forbidden** |
| Cannot retrieve key or claim nonce due to infrastructure failure | Fail closed, mark system error | **503 Service Unavailable** (example) |
| Body exceeds limit | Reject before buffering the full payload | **413 Content Too Large** |
| Malformed header per contract | 400 or 401 depending on documented policy | **400 Bad Request** or **401** |
| Rate limited at gateway | Decided by gateway | **429 Too Many Requests** |
| Direct call to service with forged gateway metadata | Blocked at network/proxy trust boundary; if it reaches the service, fail authentication | Depends on boundary config; must not reach business logic |

Per HTTP, a **401** response should include `WWW-Authenticate` with an appropriate challenge. If the system defines its own HMAC scheme, it may agree on `WWW-Authenticate: HMAC realm="signed-api"`; this is a **custom convention**, not an implication that all HTTP libraries support an identical standard HMAC protocol.

The error body should be consistent, for example:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: HMAC realm="signed-api"
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Unauthorized","status":401}
~~~

Do not return the shared secret, internal canonical string, expected signature, whether the key ID exists, or when a nonce was previously used. The system can still record safe reason codes in internal logs so operations can distinguish integration errors, replays, and gateway issues.

## 9. Testing Through the Gateway: Do Not Test Only the Service Directly

A unit test running directly against the service can pass while production requests still fail signature verification when the gateway rewrites them. You must test **the exact same HMAC vector** across real paths:

| Test case | Expectation |
|---|---|
| Client signs public URI; gateway rewrites with valid mapping | Service uses authenticated public target; signature is valid |
| Gateway changes prefix/path outside the contract | Service rejects or fails verification; does not silently fall back to unsigned checks |
| Client injects a forged `X-Internal-Original-Target` | Ingress strips/overwrites it; service does not trust forged value |
| Direct call to internal service with self-declared trusted metadata | Blocked by network/mTLS policy; does not reach handler |
| Raw query reordered, duplicate keys, or encoding changed | Outcome follows the canonical contract; no arbitrary parsing |
| Proxy translates HTTP/2 ↔ HTTP/1.1 and changes internal Host | Remains valid if the contract signing public semantics is preserved |
| Proxy alters JSON body without updating signature | Signature fails; business logic does not execute |
| Proxy decompresses gzip before the service | Valid if designed into the contract; otherwise rejected on byte mismatch |
| Signature has invalid Base64 or duplicate signed headers | Rejected; does not probe multiple values to find a valid one |
| Missing HMAC header on a signed route | 401; service does not run business logic |
| Replay same nonce to **two replicas concurrently** | At most one request claims the nonce |
| Timestamp at ±W boundary, gateway/service clock skew | Outcome follows unified skew policy, tested with a fixed clock |
| Old key within overlap vs revoked key | Only permitted keys authenticate |
| Nonce store unavailable | 503; request must not bypass replay check |
| Valid signature but missing permission/different tenant | 403; zero side effects |
| Client retries POST due to dropped connection | New signature/new nonce and idempotency key preserve retry semantics |
| Request body too large | 413 before consuming excessive memory |

Example structured test walkthrough:

1. Use the shared test secret to compute HMAC for `POST /public/v1/payments?source=partner`, hashing the defined JSON bytes.
2. Send **through a real gateway or equivalent test proxy**, rather than calling `/payments` directly.
3. Verify that the service receives the correct public target over the trusted channel, maps it to route `payments.create.v1`, and authenticates successfully.
4. Change one byte of the body, method, or query while keeping the signature unchanged; it must be rejected and the mock payment handler must not be invoked.
5. Send the same signed request concurrently to two replicas; the nonce store must allow at most one through the authentication layer.

Tests must inspect **both status and side effects** (payment records, emitted events, or downstream service calls). Asserting only 401 without verifying whether business logic executed can miss a bug where the filter continues the chain after writing an error.

## 10. Operations, Performance, and Common Design Mistakes

**Enforce limits before hashing:** the gateway can enforce request size and rate limits, but the service must still enforce its own limits because the edge layer can be misconfigured or internal traffic can arrive via another path. For full-body signing, CPU and memory costs scale with payload size.

**Keep secrets out of places that do not need them:** if HMAC is verified at the service, the secret store can be restricted to the service alone. The gateway does not need the secret to route or establish mTLS internal connections. Scope secret access by service/tenant with auditing, rotation, and revocation.

**Observe without leaking credentials:** log request/correlation IDs, route IDs, masked key IDs, authentication failure categories, processing latency, and nonce infrastructure health. Never log raw shared secrets, full signatures, canonical strings containing sensitive data, or payment bodies.

**Keep clocks synchronized:** timestamps and replay windows depend on the service clock; maintain NTP/clock health synchronization, monitor clock drift, and alert proactively. Do not take time from an externally spoofable gateway header as the verification clock.

**Do not confuse 401 with 403:** an invalid HMAC means unauthenticated; missing the `payments:write` authority means authenticated but unauthorized. Configure the Spring Security filter chain so neither case is swallowed into a 500 error or collapsed into a semantically ambiguous response.

**Do not let the service trust any gateway-looking header:** a private IP alone does not establish sender identity. Prefer workload identity/mTLS and network policies; sanitizers must cover duplicate headers, different casing, and every hop authorized to write metadata.

**Do not skip checks when the gateway errors:** if the original signed target cannot be safely determined, fail authentication or return an appropriate infrastructure error. Never fall back to the internal URI just to give the request a chance to run.

**Do not treat HMAC as authorization or idempotency:** a signature proves the caller holds the secret corresponding to an accepted key, but the service must still verify resource permissions and business state preconditions. Nonces prevent replay within the authentication window; idempotency controls side effects when a client retries a write operation.

## 11. Implementation Checklist

- [ ] Clearly choose verification placement: the destination service verifies HMAC using keys fetched server-side.
- [ ] Canonical contract specifies method, public path/query or logical route, signed headers set, body bytes, version, encoding, and algorithm.
- [ ] Gateway rewrites do not lose signed data; all forwarded metadata is sanitized, protected across hops, and source-verified.
- [ ] Service binds the signed public target to the actual internal route/handler, preventing a signature for one operation from being used on another.
- [ ] Body bytes are preserved per contract, with size limits and a mechanism for controllers to re-read them.
- [ ] HMAC headers are validated for syntax, uniqueness, and length; key ID serves only as a lookup hint.
- [ ] Timestamps use a trusted clock with bounded skew; signatures are compared byte-wise with an appropriate function.
- [ ] Nonces use a shared atomic store across replicas; TTL covers the entire replay window; store failures fail closed.
- [ ] Key IDs, rotation, revocation, and tenant/authorities are managed server-side.
- [ ] Every rejection path halts business execution; 401, 403, 413, and 503 are used with accurate semantics.
- [ ] Tests send the same signed request through the proxy/gateway, covering rewrites, body transforms, query edge cases, concurrent replays, and route mapping.
- [ ] Auditing, metrics, and alerts cover signature errors, replays, clock skew, and key/nonce store failures without logging sensitive credentials.

**Key takeaway:** placing HMAC verification at the service is safe only when the service sees the **exact verifiable content signed by the client** and is certain that content corresponds to the action the handler will execute. The gateway may route and protect the network, but every path/header/body transformation must stay within the canonical contract and trust boundaries. Even after signature, timestamp, and nonce succeed, the service must still enforce authorization before any side effects occur.
