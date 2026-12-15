# Gateway Re-Signing of Requests in HMAC Authentication

## 1. Goal and Context

In the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module, a client proves possession of a shared secret with an HMAC signature over a **canonical request**: HTTP method, URI, headers, and/or body as defined by the signing contract. A gateway/proxy may modify the request before forwarding it to the backend. When that happens, the client's signature may no longer match the bytes and fields that the backend actually receives.

This lesson in the **Gateways and Proxies** chapter focuses on **gateway re-signing**: after authenticating the sender and completing permitted transformations, the gateway generates a new HMAC signature for the outbound request sent to the backend using the **gateway's own credential**. The backend verifies the new signature, enforces replay protection, and uses the identity attested by the gateway for authorization.

After completing this lesson, learners will be able to:

- Explain why a client signature valid at the gateway can become invalid at the backend after path/query rewrites, body modifications, or added headers.
- Design two signing contracts and two trust boundaries: **client → gateway** and **gateway → backend**.
- Include the authenticated client/tenant identity inside **signed** fields on the internal hop, and prevent spoofing of these headers from the Internet.
- Implement an HMAC-SHA256 signing function for post-transformation requests, and verify it at the backend with body bytes, timestamp, nonce, and audience checks.
- Handle retries, key rotation, multi-instance deployments, body streaming, and end-to-end testing through the gateway.
- Distinguish gateway identity attestation from **authorization** decisions on business resources.

## 2. Why Is Re-Signing Needed?

Suppose a partner sends:

```http
POST /api/v1/orders?dryRun=false HTTP/1.1
Host: api.example.test
X-Client-Key-Id: partner-42-k2
X-Client-Timestamp: ...
X-Client-Nonce: ...
X-Client-Signature: ...
Content-Type: application/json

{"sku":"A7","quantity":1}
```

The gateway verifies the client signature using `POST`, raw path `/api/v1/orders`, raw query `dryRun=false`, and the body digest. Next, the gateway rewrites the path to `/internal/orders` and adds a routing header. If the backend uses the raw path it receives to verify the **original client signature**, the canonical request differs and the signature must be rejected.

The same applies if the gateway transforms the body from `{"sku":"A7","quantity":1}` to `{"quantity":1,"sku":"A7"}`: the JSON has equivalent meaning, yet the SHA-256 digests of the two byte sequences differ. The client's signature cannot implicitly prove the integrity of a transformed request.

There are two valid architectural approaches:

| Approach | How it works | When appropriate |
|---|---|---|
| **End-to-end preservation** | The gateway does not modify any component covered by the signing contract; the backend verifies the client signature itself. | When the backend must inspect client proof directly and the original request can be preserved intact. |
| **Verify at gateway then re-sign** | The gateway verifies the original request, applies controlled transformations, and signs the **outbound** request with a gateway–backend key. | When the gateway is responsible for normalization/routing and the backend trusts the gateway as an internal authentication authority. |

This lesson implements the second approach. Re-signing **does not mathematically chain the old signature**: it creates fresh proof that a trusted gateway sent that exact outbound request. That the gateway actually verified the client signature beforehand is a property of the **workflow and trust boundary**; the backend must rely on the gateway's credential, policies, and signed claims rather than inferring from the new signature that the backend itself verified the original client request bytes.

## 3. Two-Hop Flow and Trust Boundaries

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant R as Credential/Nonce Store
    participant B as Backend
    C->>G: Original request + HMAC(client)
    G->>R: Lookup client key; check timestamp/nonce
    R-->>G: Valid credential; atomic nonce claim
    G->>G: Verify client HMAC + ingress policy
    G->>G: Rewrite route/headers/body per config
    G->>G: Strip gateway headers injected by client
    G->>G: Sign final request with internal secret
    G->>B: Transformed request + HMAC(gateway)
    B->>B: Verify body/MAC/audience/timestamp/nonce
    B->>B: Build principal + check scope/tenant/resource
    B-->>C: Response via gateway
```

Four design principles:

1. **Ingress must authenticate before internally signing.** If the gateway signs arbitrary Internet requests without verifying credentials and ingress policies, the backend will treat spoofed requests as coming from a valid gateway.
2. **The two hops use independent keys.** Partner secrets sent to the gateway must never be copied as gateway → backend secrets. A gateway can hold separate keys per backend/audience.
3. **Claims about the client must be attested by the gateway and covered by the new HMAC.** Self-declared client headers such as `X-Tenant-Id` or `X-Verified-Client-Id` are not authentication proof.
4. **The backend authenticates the gateway and authorizes separately.** The gateway key proves the gateway entity; the client/tenant identity inside the signature is a gateway-attested claim. The backend must still check whether the client is allowed to act on the specific resource.

The trust boundary must also be enforced at the network layer: accept traffic only from trusted ingresses (e.g., mTLS, network policy, private listener), and restrict access to secrets and routes. HMAC does not replace TLS.

## 4. Signing Contract for the Gateway → Backend Hop

To prevent two systems from interpreting fields differently, define a **contract version** and publish the exact bytes that are signed. The contract below is an **illustrative custom design** named `HMAC-GW-V1`. Do not assume this is a built-in standard provided by Spring Cloud Gateway or Spring Security.

### 4.1. Gateway-Generated Headers

| Header sent to backend | Meaning | Control |
|---|---|---|
| `X-Gw-Key-Id` | Gateway credential ID used to look up the corresponding secret | Generated by gateway; backend accepts only active keys authorized for the target service |
| `X-Gw-Timestamp` | Unix epoch seconds in UTC | Clock skew within window, e.g., ±300 seconds |
| `X-Gw-Nonce` | 16 random bytes, unpadded Base64URL | Single-use per key ID; backend records in a shared replay store |
| `X-Gw-Audience` | Logical target service identifier, e.g., `orders-service` | Backend must compare against a **locally** configured value |
| `X-Verified-Client-Id` | Client authenticated by the gateway at ingress | Derived from the verified credential, never from self-declared headers |
| `X-Verified-Tenant-Id` | Tenant bound to the verified credential | Used to check tenant-scoped resource access |
| `X-Gw-Body-SHA256` | Lowercase hex SHA-256 of the **outbound body bytes** | Backend recomputes from actual received bytes |
| `X-Gw-Signature` | Unpadded Base64URL of HMAC-SHA256 | Compare MAC using a constant-time comparison function |

All headers above must be **stripped from incoming client requests** before the gateway sets new values. When reading headers at the backend, reject missing, duplicate, malformed, or unexpectedly concatenated multi-value headers. Fields included in the canonical string must enforce syntactic constraints (e.g., client/tenant/audience/key ID restricted to `[A-Za-z0-9._-]`) to prevent newline injection and field-boundary confusion.

### 4.2. Canonical Request V1

Use **UTF-8**, each line terminated by **LF** (`\n`), **with no trailing LF**. Fields in exact order:

```text
HMAC-GW-V1
<HTTP_METHOD_UPPERCASE>
<RAW_PATH>
<RAW_QUERY_OR_EMPTY>
<X-GW-AUDIENCE>
<X-VERIFIED-CLIENT-ID>
<X-VERIFIED-TENANT-ID>
<X-GW-KEY-ID>
<X-GW-TIMESTAMP>
<X-GW-NONCE>
<LOWERCASE_HEX_SHA256_OF_FINAL_BODY_BYTES>
```

Formula:

```text
bodyDigest = lowercaseHex(SHA256(finalOutboundBodyBytes))
signature  = Base64URL_NoPadding(
               HMAC_SHA256(gatewayBackendSecret, UTF8(canonicalRequest))
             )
```

**Meaning of each component:**

- **Method:** bytes corresponding to the actual HTTP method sent; `POST` and `GET` differ.
- **Raw path:** the path **after rewrite**, as received by the backend, preserving percent-encoding per contract; `/orders/%2F` differs from `/orders//`.
- **Raw query:** the query string in the exact order and encoding transmitted. Distinguishes `a=1&b=2` from `b=2&a=1`, and an empty query from a populated one if required by the system. V1 here normalizes both `null` and an empty query to the empty string; proxies must be tested to comply with this rule.
- **Audience:** prevents replaying a signature meant for service A against service B if multiple backends share a secret or a route is misconfigured. Never derive audience for routing from client headers.
- **Client/tenant:** gateway-attested identity claims; must be covered by the MAC. Never allow the backend to implicitly trust unsigned headers.
- **Key ID, timestamp, nonce:** support key lookup, replay protection, and validity windows.
- **Body hash:** binds the signature to the final bytes after all body transformations. An empty body has SHA-256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.

If the API depends on `Content-Type`, `Content-Encoding`, tenant scope, an idempotency key, or another header, **add those headers to a new versioned signing contract** or enforce fixed/strictly validated values at the backend. V1 here binds only the listed fields: altering an uncovered header could change how the backend interprets the body even while the MAC remains valid. For the JSON lab example, require the gateway to send `Content-Type: application/json` and have the backend reject mismatched formats.

### 4.3. Example Before and After Rewrite

Client calls:

```text
GET /public/v1/orders?status=ready%2Fhold HTTP/1.1
X-Client-Key-Id: partner-42-k2
...
```

The gateway verifies the client signature on the original request, routes to `orders-service`, and prepares the outbound request:

```text
GET /internal/orders?status=ready%2Fhold HTTP/1.1
X-Gw-Audience: orders-service
X-Verified-Client-Id: partner-42
X-Verified-Tenant-Id: tenant-acme
X-Gw-Key-Id: edge-orders-k3
X-Gw-Timestamp: 1795800000
X-Gw-Nonce: AbCdEfGhIjKlMnOpQrStUv
X-Gw-Body-SHA256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
X-Gw-Signature: <base64url of MAC>
```

The new canonical request is:

```text
HMAC-GW-V1
GET
/internal/orders
status=ready%2Fhold
orders-service
partner-42
tenant-acme
edge-orders-k3
1795800000
AbCdEfGhIjKlMnOpQrStUv
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

Values in `<...>` are placeholders, not real signatures. The fixed timestamp is for illustration; real requests must use the current time. If a downstream filter changes `/internal/orders` to `/v2/internal/orders`, the signature above no longer matches and the backend must reject authentication.

## 5. Implementing the Signing Function in Java

Signing logic can be isolated into a pure Java class that is easy to test independently of Spring Cloud Gateway, Envoy, or NGINX. Its input must be a **snapshot of the finalized outbound request**: method, raw path/query, body bytes, and audience. `Caller` data must come from ingress verification results.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Locale;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

record VerifiedCaller(String clientId, String tenantId) {}

record OutboundRequest(
        String method,
        String rawPath,
        String rawQuery,
        String audience,
        byte[] finalBody) {}

record GatewayProof(
        String keyId,
        String timestamp,
        String nonce,
        String audience,
        String verifiedClientId,
        String verifiedTenantId,
        String bodySha256,
        String signature) {}

final class GatewayHmacV1Signer {
    private static final Base64.Encoder BASE64URL =
            Base64.getUrlEncoder().withoutPadding();

    static GatewayProof sign(
            OutboundRequest request,
            VerifiedCaller caller,
            String keyId,
            byte[] secret,
            Clock clock,
            SecureRandom random) {

        requireToken(request.audience());
        requireToken(caller.clientId());
        requireToken(caller.tenantId());
        requireToken(keyId);
        requireRaw(request.rawPath());
        requireRaw(request.rawQuery());

        if (request.rawPath() == null || !request.rawPath().startsWith("/")) {
            throw new IllegalArgumentException("Invalid path");
        }
        if (secret == null || secret.length < 32) {
            throw new IllegalArgumentException("Invalid key material");
        }

        String method = request.method().toUpperCase(Locale.ROOT);
        if (!method.matches("[A-Z]+")) {
            throw new IllegalArgumentException("Invalid method");
        }

        // Snapshot final body bytes to prevent mutation before transmission.
        byte[] body = request.finalBody().clone();

        byte[] nonceBytes = new byte[16];
        random.nextBytes(nonceBytes);
        String nonce = BASE64URL.encodeToString(nonceBytes);
        String timestamp = Long.toString(clock.instant().getEpochSecond());
        String rawQuery = request.rawQuery() == null ? "" : request.rawQuery();

        try {
            byte[] digest = MessageDigest.getInstance("SHA-256").digest(body);
            String hexDigest = HexFormat.of().formatHex(digest);

            String canonical = String.join("\n",
                    "HMAC-GW-V1",
                    method,
                    request.rawPath(),
                    rawQuery,
                    request.audience(),
                    caller.clientId(),
                    caller.tenantId(),
                    keyId,
                    timestamp,
                    nonce,
                    hexDigest);

            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret, "HmacSHA256"));
            byte[] signature = mac.doFinal(
                    canonical.getBytes(StandardCharsets.UTF_8));

            return new GatewayProof(
                    keyId,
                    timestamp,
                    nonce,
                    request.audience(),
                    caller.clientId(),
                    caller.tenantId(),
                    hexDigest,
                    BASE64URL.encodeToString(signature));
        } catch (GeneralSecurityException error) {
            throw new IllegalStateException("HMAC algorithm unavailable", error);
        }
    }

    private static void requireToken(String text) {
        if (text == null || !text.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid signed identifier");
        }
    }

    private static void requireRaw(String text) {
        if (text == null) {
            return; // Only raw query may be null; raw path is checked separately.
        }
        if (text.indexOf('\r') >= 0 || text.indexOf('\n') >= 0) {
            throw new IllegalArgumentException("CR/LF in request target");
        }
    }
}
```

In production projects, also enforce raw URI length limits, exact canonical request-target rules (including percent-encoding), header counts and lengths, and other control characters. Never hard-code secrets in source code; fetch keys from a key manager/vault, provision them per audience, and follow a rotation schedule. A secret of at least 32 random bytes is a sound choice for HMAC-SHA256.

**Calling from the gateway:** once you have a valid `VerifiedCaller` and finalized `OutboundRequest`, call `sign` to produce `GatewayProof`; set all eight headers from the record on the outbound request; and ensure the transmitted request uses the **exact same method, raw path/query, and body bytes** passed to the signing function. In particular, HTTP clients may re-encode URIs or add compression/transcoding layers; verify signatures against the actual request arriving at the backend.

In Spring Cloud Gateway WebFlux, the request body is a reactive stream that may be consumable only once. If modifying the body, use bounded body buffering/transformation, manage `DataBuffer` lifecycles properly, and provide the bytes back to the forwarding pipeline. Do not call `block()` on the event loop to sign; crypto operations over bytes already in memory are brief and synchronous, whereas retrieving secrets or nonces from external services requires async APIs or a suitable scheduler. For large bodies or streaming, design dedicated streaming/chunk signing rather than buffering everything in RAM.

An orchestration example in **pseudocode** (exact placement depends on how the gateway routes and dispatches HTTP):

```text
ingress:
  strip all externally supplied X-Gw-*, X-Verified-*
  verify client HMAC + timestamp + nonce
  resolve clientId, tenantId, scopes from verified credential
  check route policy and backend authorization
  store VerifiedCaller in trusted internal context

outbound, on each actual send attempt:
  apply all path/query rewrites and body/header changes
  capture final raw request-target and immutable body bytes
  resolve audience, gateway keyId, and secret from trusted route
  generate fresh timestamp and nonce for this attempt
  sign(finalRequest, verifiedCaller, keyId, secret)
  set system-generated gateway headers
  send exact signed bytes/path/query to backend
```

A common implementation bug is placing the signing step in a `GlobalFilter` **before** route filters that can still alter the request. Filter order alone does not guarantee what bytes actually leave on the wire; inspect the HTTP client layer as well, especially with rewrites, body compression filters, or retries. Semantically, the right place is after the final transformation and immediately before the request leaves the gateway.

## 6. Backend Verification: Conditional Trust in the Gateway

The backend must verify **all** conditions before creating an authentication object:

1. The request arrives on the listener/route dedicated to trusted gateways; mTLS and network policies may be required to block direct calls from other callers.
2. Read **exactly one** valid value for each required signed header; bound byte/character lengths, reject duplicates and invalid characters, and reject missing data.
3. `X-Gw-Audience` must equal the service ID configured at the backend; never select the audience based on client input.
4. `X-Gw-Key-Id` must resolve to an **active** gateway credential authorized for that backend/audience, neither expired nor revoked.
5. The timestamp is a valid UTC epoch second within the allowed skew window; the nonce matches the required format and has not been seen across nodes.
6. Read the body with a size limit; recompute SHA-256 over the received bytes; compare against the declared digest.
7. Build the V1 canonical string from the **received method/raw URI** and bounded claims/headers; recompute HMAC-SHA256 using the resolved secret; decode Base64URL and compare MACs with `MessageDigest.isEqual` (never use `String.equals` to compare signatures).
8. Only **after the MAC is valid**, claim the nonce atomically. Previously used nonce: reject as replay. Replay store failure: fail closed; never bypass the check.
9. Build an internal principal containing both the gateway identity and the verified client/tenant with `gateway-attested` provenance, then perform separate authorization checks by scope, tenant, and resource.

Backend verification pseudocode:

```text
function verifyGatewayRequest(httpRequest):
  headers = parseStrictUniqueGatewayHeaders(httpRequest)
  require(headers.audience == THIS_BACKEND_AUDIENCE)

  key = activeGatewayKey(headers.keyId, audience=THIS_BACKEND_AUDIENCE)
  require(key != null && key.canCallThisService)

  require(timestampWithinSkew(headers.timestamp, nowUTC))
  require(validCanonicalNonce(headers.nonce))
  require(validClientAndTenantClaims(headers))

  body = readBodyWithLimit(httpRequest)
  require(constantTimeEqual(sha256(body), hexDecode(headers.bodySha256)))

  canonical = buildHmacGwV1(
      method=httpRequest.actualMethod,
      rawPath=httpRequest.actualRawPath,
      rawQuery=httpRequest.actualRawQuery,
      audience=headers.audience,
      clientId=headers.verifiedClientId,
      tenantId=headers.verifiedTenantId,
      keyId=headers.keyId,
      timestamp=headers.timestamp,
      nonce=headers.nonce,
      bodyDigest=headers.bodySha256
  )
  expectedMac = hmacSha256(key.secret, utf8(canonical))
  claimedMac = strictBase64UrlDecode(headers.signature)
  require(constantTimeEqual(expectedMac, claimedMac))

  require(atomicClaim("gw:" + headers.keyId + ":" + headers.nonce, ttl))
  return GatewayAttestedPrincipal(
      gateway=key.gatewayId,
      client=headers.verifiedClientId,
      tenant=headers.verifiedTenantId
  )
```

Note: verifying against `httpRequest.actualRawPath` requires internal HTTP servers/proxies to agree on URI representation. Do not parse and re-serialize JSON or auto-sort query parameters, as that changes the canonical string. If the backend applies additional proxy rewrites **after** the gateway signs, move verification before that rewrite or adjust the signing contract/architecture accordingly.

In Spring WebFlux, verification can be integrated into a `WebFilter` or Spring Security's `AuthenticationWebFilter` / `ReactiveAuthenticationManager`. On success, store the security context in the Reactor Context, then let `authorizeExchange` policies, method security, or the business layer check permissions. HMAC-protected client/tenant headers prove **the gateway asserted** those values, not that the tenant is authorized for everything.

### 6.1. Replay Prevention at the Backend

A typical atomic Redis operation:

```text
SET gw:edge-orders-k3:AbCdEfGhIjKlMnOpQrStUv 1 NX EX 660
```

With ±300-second skew, a 660-second nonce TTL provides a conservative buffer. All backend instances must share the same replay store. Separate `GET` then `SET` checks are **unsafe under concurrency**. Replay keys should be namespaced by version/hop/key ID; credential revocation policies must still apply during lookup.

If the gateway automatically retries a request on timeout, each **new send attempt** must carry a fresh timestamp, nonce, and signature. Re-sending the exact same HMAC header set will be treated as a replay by the backend if the first request was already accepted. A new signature does not replace business idempotency: two valid requests with different nonces could still create two orders, so dedicated idempotency is required for non-idempotent operations.

## 7. Route Rewrites, Header Forwarding, and Body Transformations

| Gateway/proxy transformation | Original client signature | What gateway must sign for backend |
|---|---|---|
| Rewrite `/api/v1` → `/internal` | Invalidated because raw path changed | **Final raw path** received by the backend |
| Reorder query params, encode spaces `+`/`%20` | Invalidated even if logical params are equivalent | Exact raw query order and encoding transmitted |
| Add or remove `Content-Type`, `Content-Encoding` | Protected only if covered by ingress canonical/policy | Align with backend policy; include critical headers in signing contract |
| Compress/decompress, edit JSON, normalize newlines | Old body digest no longer matches | Hash of **final body bytes** |
| Add `X-Verified-Client-Id` | New data absent from client signature | Claim from verified credential, covered by gateway MAC |
| Load balance to another backend | Client signature not necessarily bound to target service | Audience binds signature to service; key authorized for that service |
| HTTP retry by gateway | Old nonce may be flagged as replay | Re-sign each attempt with a new nonce; keep business idempotency key |
| Route from gateway through a second internal proxy | Depends on whether the second proxy alters the request | Ensure the second proxy preserves signed components, or verify/re-sign at the new trust boundary |

### 7.1. Never Rely on Self-Declared Client Headers

An Internet request can deliberately inject:

```http
X-Verified-Client-Id: admin
X-Verified-Tenant-Id: tenant-other
X-Gw-Audience: billing-service
X-Gw-Key-Id: trusted-gateway
```

The gateway must strip all **internal-namespace headers** before authenticating and generating fresh headers. Do not rely on `X-Forwarded-For`, `X-Forwarded-Host`, `Forwarded`, or an arbitrary client-supplied `X-Original-URI` to construct canonical inputs unless trusted proxy settings and standard strip/overwrite policies are in place. At the backend, reject ordinary Internet-originated requests carrying internal signing headers.

When forwarding the original client IP for audit or rate limiting, treat it as a separate gateway-attested claim; if the backend uses that claim for security decisions, include it in the signed content or use an equivalently authenticated metadata channel.

### 7.2. Who Is Responsible for Fixing Canonical Mismatches?

If direct gateway tests pass but proxied tests fail, compare controlled diagnostics at **two points**:

- The ingress canonical input used by the gateway to verify the client signature.
- The outbound canonical input signed by the gateway and the actual ingress canonical input verified by the backend.

Record method, raw path/query, body digest, audience, key ID, and non-sensitive claims **in a controlled test environment**. Avoid logging secrets, sensitive raw bodies, full MACs, or canonical strings containing PII in production logs. Store truncated signatures or request IDs if correlation is needed; never expose information that enables request replay.

## 8. Key Rotation and Credential Management Across Both Hops

Client keys and gateway keys have **independent lifecycles**. During rotation, manage keys by `keyId` so two versions coexist throughout the transition window:

1. Provision a new gateway key ID (`edge-orders-k4`) and new shared secret, scoped to audience `orders-service` and permitted routes.
2. The backend accepts both old and new keys for the defined overlap window. The gateway signs new requests with the new key.
3. Monitor traffic volume using the old key; verify retry/canary instances and the multi-node replay store.
4. Revoke the old key once migration is complete; all requests using the old key must be rejected even if the MAC is valid.

If a client key is compromised, rotate/revoke at ingress. If a gateway key is compromised, the **backend** must revoke that key immediately and assess impact across all clients/tenants the gateway was authorized to represent. Avoid sharing one key across too many audiences when isolation is feasible.

Secrets must never appear in URLs, logs, metric labels, repositories, or error messages. The credential store must enforce versioning, active status, owner, audience, expiration, access controls, and audit policies. Rotation management must account for instances that have not yet received updates; never iterate over every key in the store when `keyId` is invalid.

## 9. Errors and Operational Observability

| Detection point | Scenario | Expected behavior |
|---|---|---|
| Gateway ingress | Wrong client signature, expired timestamp, duplicate nonce | Generic HTTP 401; do not forward to backend |
| Gateway policy | Client authenticated validly but route/service forbidden | HTTP 403; do not re-sign a rejected request |
| Gateway outbound | Gateway key missing or key management failure | Do not emit an unsigned request; return appropriate infrastructure error |
| Backend verification | Missing headers, wrong audience/MAC/body digest, replay | HTTP 401 or authentication error per internal contract; do not run handler |
| Backend authorization | Valid gateway/MAC but client lacks resource permission | HTTP 403 |
| Gateway/backend | Body exceeds safe processing limit | HTTP 413; do not buffer unbounded bodies |
| Backend dependency | Nonce store/credential store failure | Fail closed; surface infrastructure error (e.g., 503) and alert |

Monitor: `hmac.client.verify.success/failure`, `hmac.gateway.sign.success/failure`, `hmac.backend.verify.success/failure`, replay rate, mismatched audience, secret store latency, requests using old keys, 401 rate by route, and raw path drift after proxy deployments. Bound metric cardinality: never use arbitrary clientId, nonce, or URI values as unbounded labels.

## 10. End-to-End Test Matrix

Test the signer/verifier independently with byte-exact test vectors, then run through a real gateway with routing and rewrites. For exercises, an independent client signer and a mock backend capturing the actual request-target can be used.

| Test case | Expected result |
|---|---|
| Valid client HMAC; gateway rewrites path; re-signs exact body/route | Backend verifies successfully; receives correct client principal and tenant |
| Gateway merely forwards client signature after rewrite | Backend rejects due to canonical mismatch or missing gateway signature |
| Internet request injects `X-Verified-Tenant-Id: admin` | Gateway strips/overwrites; backend sees only verified tenant |
| One byte of body or percent-encoding altered en route to backend | Backend rejects signature/digest |
| Audience changed from `orders-service` to `billing-service` | Backend rejects; does not use header to self-route |
| ClientId/tenantId altered while keeping gateway signature | Backend rejects MAC |
| Valid signature but client lacks access to another tenant's resource | Backend returns 403 |
| Two copies with same key+nonce sent to two backend instances | At most one nonce claim succeeds |
| Gateway retries same signature after first request was accepted | Treated as replay; retry must re-sign |
| Retry uses fresh nonce with same idempotency key | Auth succeeds; business logic prevents duplicate execution |
| Rotate gateway key by keyId, revoke old key | New key succeeds; old key rejected after revocation |
| Replay store fails or gateway cannot fetch secret | Request fails authentication; infrastructure error recorded |
| Empty body, JSON with whitespace, UTF-8 and binary payloads | Signature binds to actual body bytes, not parsed JSON |
| Gateway re-compresses body, adds internal proxy, or normalizes URI | Must sign/verify over final bytes or explicitly reject |

When testing with Spring WebFlux, confirm the body is read/buffered/replayed effectively once, no `DataBuffer` leaks occur, and `block()` is never called on the event loop. Test body size limits and concurrency. Do not assert only HTTP 200; verify that the handler receives the exact identity/tenant and never executes when the signature is invalid.

## 11. Hands-On Exercise

Design the flow for `POST /api/v1/payments` from client through gateway to `payments-service` at `POST /internal/payments`:

1. The client signs the original request with its own key, covering method, path/raw query, and body SHA-256. The gateway verifies and resolves `VerifiedCaller(clientId, tenantId)` from the credential.
2. The gateway rewrites the path, preserves or transforms the body per policy, strips internal headers sent by the client, and signs outbound using `HMAC-GW-V1` with a key dedicated to `payments-service`.
3. The backend verifies `audience`, body digest, MAC, timestamp, nonce, and active key status, then creates the gateway-attested principal. Policy allows only the tenant owning a payment to view or modify that payment.
4. Execute three adversarial tests: client injects a fake `X-Verified-Tenant-Id`; proxy changes `/internal/payments`; gateway replays an old request with the same nonce. Each case must be blocked at the appropriate step.
5. Simulate a timeout after the backend has processed the payment: a retry with a new nonce must not create a second transaction when business logic properly checks the idempotency key.

### Self-Check Questions

- Why cannot the backend take the gateway signature as direct proof that it saw the exact original bytes signed by the client?
- Why must re-signing occur **after** all rewrite and body transformation steps?
- Why must the gateway strip `X-Gw-*` and `X-Verified-*` from Internet requests?
- If a gateway key is compromised, which audiences and tenants can be affected?
- During retries, what is the difference between **replay prevention** via nonce and **business idempotency**?
- If the HMAC signature is valid but the client belongs to a different tenant than the accessed resource, what does the backend return and why?

**Expected outcome:** learners implement two-hop authentication with separate keys; the gateway re-signs only verified client requests after final transformations; and the backend verifies signatures, prevents replays, binds audience/identity, and enforces authorization per operation.
