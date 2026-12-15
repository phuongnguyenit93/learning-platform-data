# TLS Termination in HMAC HTTP Request Authentication

## 1. Context and Objectives

In the **Gateways and Proxies** chapter, the **TLS termination** topic explains where an HTTPS connection is decrypted, where a new connection to the backend begins, and how trust boundaries shift. This is critical when a client signs HTTP requests using **HMAC with a shared secret**: a gateway can read and forward requests after decrypting TLS, yet HMAC verification at the backend succeeds only if the data used to reconstruct the **canonical request** aligns with the signing contract.

This lesson belongs to the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module designs HTTP request authentication under a signing contract covering method, URI, headers, and/or body; the receiver verifies the signature, checks timestamp/nonce to prevent replays, manages key rotation, tests with proxies/gateways, and separates authentication from authorization. TLS termination is the operational context that requires designing those steps **per hop** and **per trust boundary**.

After this lesson, learners should be able to:

- Explain TLS termination, TLS re-encryption, and mutual TLS (mTLS) between gateway and backend.
- Distinguish TLS protections from HMAC protections and identify which party actually authenticates client identity.
- Identify proxy transformations that can cause method, URI, query, headers, or body to diverge from the signed data.
- Safely handle `Forwarded`, `X-Forwarded-*`, client certificate forwarding, and direct backend access.
- Design where HMAC verification, replay protection, key management, and authorization live across multiple gateways/nodes.
- Test TLS handshakes, header spoofing, URI rewrites, body transformations, replays, and upstream transport failures.

**Scope:** examples use HTTP(S), reverse proxies, and Spring applications (Servlet/Spring MVC or reactive WebFlux). Proxy configurations are presented as principle-based examples that must be adapted to your actual gateway, certificate paths, and deployment policies.

## 2. Where Does TLS Termination Actually Occur?

TLS protects exchanged data **over a single TLS connection**. When a client opens `https://api.example.test`, it establishes TLS with the first receiver holding a certificate for that domain. In common architectures, that receiver is a load balancer, ingress controller, or API gateway—not necessarily the Java application.

Once the TLS handshake completes, the gateway can:

1. Decrypt TLS records into the HTTP request form the proxy processes.
2. Apply routing, WAF, rate limiting, authentication, and HTTP-layer policies.
3. Construct a new request or forward the request over an upstream connection.
4. Receive the backend response and wrap it into the client-side TLS connection.

Boundary diagram:

```mermaid
flowchart LR
    C["HMAC client"]
    subgraph E["Hop 1: Client → Gateway"]
      L["HTTPS / TLS with api.example.test cert"]
    end
    G["Gateway / TLS termination"]
    subgraph U["Hop 2: Gateway → Backend"]
      R["Separate HTTPS / TLS or mTLS"]
    end
    B["Spring Boot / HMAC verifier"]
    P["Authorization + Business handler"]

    C --> L --> G --> R --> B --> P
```

At the gateway, **the client's TLS session ends**. If the gateway opens another HTTPS connection to the backend, that is **a separate TLS session** with its own session keys, certificate validation, and peer authentication boundary. There is no "continuous end-to-end TLS tunnel from client to application" merely because both hops use HTTPS.

### Common Deployment Patterns

| Pattern | Client → gateway hop | Gateway → backend hop | Security implications |
| --- | --- | --- | --- |
| TLS termination then internal HTTP | TLS | Plaintext HTTP | Gateway can inspect requests; internal network must be protected per risk model because the HTTP hop lacks transport confidentiality/integrity. |
| TLS termination then re-encryption | TLS | TLS with backend certificate verification | Both hops are encrypted; gateway verifies upstream server identity via certificate. |
| TLS termination then upstream mTLS | TLS | TLS, mutual certificate authentication | Gateway and backend authenticate each other at the connection layer; suited when backend accepts traffic only from authorized gateways. |
| TLS passthrough | TLS passes through TCP/SNI proxy to backend | No separate HTTP hop at gateway | Backend terminates TLS directly; passthrough proxy cannot read or modify HTTP requests like a standard reverse proxy. |

TLS passthrough is not TLS termination in the sense of the gateway decrypting HTTP. A system may combine patterns—for example, a public gateway terminating TLS and using mTLS to services; the actual path must be documented hop by hop.

### Who Does TLS Authenticate?

In standard TLS server authentication, **the client verifies the gateway's certificate** against hostname, CA chain, validity period, and client policy. The gateway does not automatically know the calling application's identity merely because TLS succeeded; HMAC, OAuth2, mTLS client certificates, or another mechanism remain necessary when client authentication is required.

With upstream mTLS, **the backend verifies the gateway's client certificate**. That proves the connection originated from a gateway issued an appropriate certificate; **it does not prove which specific end HMAC client sent the original request**. End-client identity must be verified via HMAC at the gateway or backend and carried across trust boundaries by design.

## 3. TLS and HMAC Protect Different Properties

A single request can use both HTTPS and HMAC because they solve different problems:

| Property | TLS | Request HMAC |
| --- | --- | --- |
| Confidentiality in transit | Yes, within each properly established TLS connection. | No; HMAC does not encrypt bodies or headers. |
| Data integrity in transit | Yes, within each TLS hop. | Yes, for the **exact bytes/fields** covered by the signing contract. |
| Server/gateway authentication | Usually via TLS certificate verified by client. | Does not replace server certificate validation. |
| Application client authentication | Only with a client authentication mechanism like mTLS or another auth scheme. | Can authenticate a holder of the shared secret bound to a valid client/key ID. |
| HTTP request replay protection | TLS does not automatically guarantee an application request is processed only once. | Requires timestamp/nonce plus an atomic replay store; a MAC alone is insufficient. |
| Resource authorization | Does not determine business authorities. | HMAC authenticates identity; authorization remains a separate step. |
| Protection across terminating/rewriting proxies | TLS protects each hop, allowing middle proxies to read/modify requests. | MAC detects tampering with signed components, provided the server verifies the exact contract. |

Even a properly HMAC-signed request **must still use HTTPS**. Over plaintext, requests and sensitive fields are exposed; attackers can copy valid requests or exploit unsigned data. Conversely, HTTPS between client and gateway does not automatically protect the gateway–backend hop if that hop is plaintext HTTP or if the backend allows unauthorized direct access.

## 4. Impact on the Canonical Request

Suppose a client signs a public request:

```http
POST /public/v1/orders?channel=partner HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: service-a
X-Key-Id: key-2026-11
X-Timestamp: 2026-11-28T03:00:00Z
X-Nonce: 7b6360c3-46a2-40dc-a89c-934bcf638bde
X-Signature: <Base64 HMAC>

{"sku":"P100","quantity":2}
```

The gateway terminates TLS and routes `/public/v1/orders` to `/v1/orders` at the backend. If the backend builds the canonical request from `request.getRequestURI()` or the internal path, the server computes the MAC over `/v1/orders` while the client signed `/public/v1/orders`: the two strings differ, and the signature fails.

This is not a bug in the HMAC algorithm or TLS certificate. It is a **mismatch in the inputs to the signing contract**.

### Proxy Changes That Commonly Cause Mismatches

| Component | Example transformation | Consequence if included in signed data |
| --- | --- | --- |
| HTTP method | Gateway changes method on a special route or applies override header | Canonical method differs; MAC mismatches. |
| Path | Strips `/public`, prepends prefix, normalizes `/a/../b`, or decodes `%2F` | Raw/normalized path differs between client and backend. |
| Query | Sorts parameters, converts `+` to `%20`, handles duplicate params | Signature mismatches if contract binds raw query or uses different normalization rules. |
| Scheme | Client uses `https`; backend sees `http` on plaintext upstream | Fails if canonical request includes scheme or backend uses scheme to build signed URL. |
| Host/port | `api.example.test:443` becomes `orders.internal:8080` | Fails if `Host` or authority is signed. |
| Headers | Changes casing, whitespace, duplicate headers, strips headers, edits `Content-Type` | Fails if the two sides canonicalize with different rules. |
| Body | JSON parsed/re-serialized, gzip/decompressed, newlines normalized | Body digest differs even when JSON semantics match. |
| Transfer framing | HTTP/2 → HTTP/1.1, chunked → Content-Length | Avoid signing raw framing unless the spec has a strong reason and stable canonicalization. |

Not every change breaks HMAC: only **signed** fields or changes affecting reconstruction of signed data directly break the MAC. Yet **unsigned** fields that influence routing, identity, permissions, or processing semantics can still create vulnerabilities. Therefore, choosing which fields to sign is a threat-model decision, not merely a way to avoid proxy errors.

### Example Canonical Request

An `HMAC-V1` contract might define:

```text
HMAC-V1
POST
/public/v1/orders?channel=partner
host:api.example.test
content-type:application/json
x-client-id:service-a
x-key-id:key-2026-11
x-timestamp:2026-11-28T03:00:00Z
x-nonce:7b6360c3-46a2-40dc-a89c-934bcf638bde
body-sha256:<64 hex chars SHA-256 of original body bytes>
```

The client computes `mac = HMAC_SHA256(sharedSecret, UTF8(canonicalRequest))`, Base64-encodes it, and sends it in `X-Signature`. The server must reconstruct **the exact same byte sequence**, verify the signature, and check freshness/replay. In this example, scheme is omitted while host/path/query are signed; real systems may choose a different contract, provided it is published and consistently tested.

Two JSON payloads with identical data still have different body digests if their bytes differ:

```json
{"sku":"P100","quantity":2}
```

```json
{ "quantity": 2, "sku": "P100" }
```

Do not parse JSON and re-serialize it to "fix" mismatches unless the signing contract itself defines a deterministic JSON canonicalization standard executed identically by both sides.

## 5. Choosing the HMAC Verification Point Relative to TLS Termination

There are two primary architectural approaches, each with clear implications for path rewrites, identity forwarding, and replay stores.

### Option A — Backend Verifies HMAC

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as TLS Gateway
    participant B as Backend HMAC Filter
    participant S as Replay Store
    participant A as Authorization/Handler

    C->>G: HTTPS + HMAC-signed request
    Note over G: Terminate TLS, forward request per contract
    G->>B: Upstream HTTPS/mTLS, keeping signed inputs consistent
    B->>B: Lookup key, canonicalize, verify MAC
    B->>S: Atomic reserve nonce with TTL
    S-->>B: New / already seen
    alt Invalid HMAC, timestamp, or nonce
       B-->>C: 401 Unauthorized
    else Valid HMAC
       B->>A: Authentication principal + server-side authorities
       alt Insufficient permission
          A-->>C: 403 Forbidden
       else Permitted
          A-->>C: Business response
       end
    end
```

In this approach, the gateway generally does not need to hold HMAC shared secrets. The backend must ensure it has sufficient data to reconstruct the canonical request signed by the client. If the gateway rewrites routes, preserve the signed path or pass **authenticated metadata** over a trusted internal channel. Never let an arbitrary client supply an "original URI" header and force the backend to trust it without source validation.

Advantage: identity and permissions are verified close to the application. Trade-off: each backend/service may need a verifier and replay-store connectivity, and the gateway must uphold a consistent routing contract.

### Option B — Gateway Verifies HMAC Before Rewriting

The gateway is configured to verify signatures on public requests **before** changing URIs, headers, or bodies. Upon success, the gateway can forward the verified identity and controlled claims to the backend:

```text
Client HTTPS + HMAC
        |
Gateway: verify MAC, timestamp, nonce, key
        |
Gateway: route /public/v1/orders -> /v1/orders
        |
Authenticated HTTPS/mTLS to backend
        |
Backend: authenticate gateway + trust validated assertion
        |
Backend: authorize service-a for orders:write
```

This centralizes client-facing canonicalization at the gateway. However, if the backend merely reads `X-Authenticated-Client: service-a` without verifying that a **trusted gateway** produced it, an attacker able to reach the backend directly can impersonate clients.

Therefore, all of the following are required simultaneously:

- Block direct access from untrusted networks to the backend; allow only gateways or authorized upstreams.
- Authenticate the gateway on backend connections, typically via mTLS or an equivalent service-identity mechanism.
- Strip/overwrite client-supplied assertion headers at the gateway and verify provenance at the backend.
- If using internally signed tokens/assertions, bind issuer, audience, client identity, expiration, permissions, and needed request context; protect against replay if assertions can be copied.
- Keep authorization at the backend. A valid HMAC and trusted gateway do not mean the client may perform every business operation.

**Never equate "TLS terminates at the gateway" with "the gateway authenticated HMAC."** TLS termination and HMAC verification are distinct configuration steps that may reside at the same layer or at different layers.

### Which Option Should You Choose?

| Criterion | Backend verifies | Gateway verifies |
| --- | --- | --- |
| Signature bound to public request | Backend must receive exact canonical inputs; rewrites easily cause mismatches. | Gateway sees public request before rewrite, making verification convenient. |
| Shared secret management | Backend/service or dedicated credential service. | Gateway or edge authentication system. |
| Replay protection | Store shared across all backends that can receive requests. | Store shared across all edge gateways/verifiers. |
| Trust boundary | Gateway forwards request; backend authenticates client directly. | Backend must authenticate gateway and client assertions. |
| Business authorization | Typically directly at backend. | Still required at backend, optionally supplemented by coarse checks at gateway. |
| Primary risk | Canonicalization drift when proxies alter requests. | Spoofed identity headers, gateway bypass, overly broad assertions. |

If the system has multiple gateway layers, specify **exactly which layer** is the verifier and which layers may modify signed fields beforehand. Never run two verifiers with differing canonicalization contracts without explicit versioning or re-signing contracts.

## 6. Forwarded Headers: Necessary Yet Not Implicitly Trusted

A backend behind TLS termination may see an upstream connection such as `http://orders.internal:8080` or `https://orders.internal:8443`, while the client called `https://api.example.test`. Proxies commonly add:

- `Forwarded` (HTTP standard, e.g., `proto=https;host=api.example.test`).
- `X-Forwarded-Proto` (original scheme), `X-Forwarded-Host`, `X-Forwarded-Port`.
- `X-Forwarded-For` or `X-Real-IP` (client IP / hop chain seen by proxy).
- `X-Forwarded-Prefix` / `X-Original-URI` in some architectures; these are not self-authenticated by the Servlet API.

These headers **carry no cryptographic proof merely because they start with `X-Forwarded-`**. Clients can send them directly. The gateway must normalize/strip them and set trusted values at the entry boundary, and the backend may consume them only when the request originates from a verified proxy identity.

A safe operational rule:

1. Identify the trusted proxy/ingress set and block unauthorized direct backend access.
2. At the first trust boundary, **strip** untrusted client-supplied forwarding headers and set values from the actual connection observed by the gateway.
3. If multiple valid proxies exist, align how `Forwarded` / `X-Forwarded-For` lists are built and parsed; never implicitly trust client-prepended elements.
4. Configure the application to honor forwarded headers only from authenticated hops; if that cannot be guaranteed, do not use these headers as an authority source for HMAC canonicalization.
5. Never confuse "client IP" in a forwarded header with an HMAC principal. NATs and load balancers make IPs unsuitable substitutes for credentials.

### Spring Boot Handling of Forwarded Headers

In some Spring Boot deployments, you may configure:

```yaml
server:
  forward-headers-strategy: framework
```

This instructs the framework to process forwarding metadata (such as `ForwardedHeaderFilter` on Servlet or `ForwardedHeaderTransformer` on WebFlux, depending on stack). **It does not verify that headers came from a trusted proxy.** Network/gateway controls must still block and overwrite client-supplied headers.

If the HMAC contract signs the raw URI, having the framework or proxy transform the request URI before the verification filter can affect signatures. Decide whether the verifier reads the URI **before or after** transformation, test against the real execution path, and never rely on a caller-declared header.

If you only need to ensure untrusted metadata is removed, configure the *remove-only* mode of the corresponding filter/transformer rather than using forwarded metadata for URL reconstruction.

### Special Caution With Client Certificate Forwarding

Some gateways emit `X-SSL-Client-Cert` or a similar header after checking client mTLS. The backend must never trust this header from public clients. Gateway-verified certificates must be tied to a trusted-source assertion sent over an authenticated upstream channel and validated by the backend. Certificate forwarding does not replace HMAC verification if the API requires both.

## 7. NGINX Example: Terminate TLS Then Re-Encrypt to Backend

Illustrative configuration for a gateway with fixed hostname `api.example.test` and backend `backend.internal.example.test:8443`:

```nginx
server {
    listen 443 ssl;
    server_name api.example.test;

    ssl_certificate     /etc/nginx/tls/api.example.test.crt;
    ssl_certificate_key /etc/nginx/tls/api.example.test.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    location /api/ {
        # No URI path on proxy_pass: this simple setup
        # preserves the request-target rather than stripping a prefix.
        proxy_pass https://backend.internal.example.test:8443;

        # Verify server certificate on upstream TLS.
        proxy_ssl_server_name on;
        proxy_ssl_name backend.internal.example.test;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/tls/backend-ca.pem;
        proxy_ssl_verify_depth 2;

        # If upstream requires mTLS, configure a dedicated client cert:
        # proxy_ssl_certificate /etc/nginx/tls/gateway-client.crt;
        # proxy_ssl_certificate_key /etc/nginx/tls/gateway-client.key;

        # Prevent clients from dictating forwarding headers.
        proxy_set_header Host api.example.test;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host api.example.test;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header Forwarded "";
        proxy_set_header X-Original-URI "";

        # Other signed headers must be preserved per contract.
    }
}
```

This configuration is only a partial illustration; it assumes valid certificates/CAs and reachable paths exist. Add logging, body limits, timeouts, additional routing, upstream hostname checks, and ingress policies per your infrastructure. If upstream requires **mTLS**, the backend must require and verify the gateway's client certificate while the gateway sets `proxy_ssl_certificate`/`proxy_ssl_certificate_key`. Gateway private keys must never be committed to repos or logs.

Points to verify:

- `proxy_ssl_verify on` and `proxy_ssl_trusted_certificate` validate the backend certificate chain. `proxy_ssl_name`/SNI must match the identity issued to the backend certificate; never disable verification to "fix" handshake failures.
- `proxy_pass` omits a target URI component in this example to avoid path-replacement rules when proxying upstream. NGINX still processes URIs per rewrite/location directives; test actual raw paths and encodings.
- `Host` is fixed to the public endpoint value. If HMAC signs host, the backend contract must use that same value. For multiple hostnames/virtual hosts, validate and map explicitly; never trust arbitrary client-sent `Host` values.
- `X-Forwarded-Proto: https` is metadata reset by the gateway after confirming client-side TLS. The backend must restrict trusted sources for this value to be meaningful.
- The gateway should strip/overwrite **all relevant forwarding and assertion headers**; the snippet illustrates only a subset. Never allow an `X-Authenticated-Client` from a client to leak into the backend.
- If upstream TLS fails due to an expired cert, hostname mismatch, or untrusted CA, the gateway must fail the upstream request along a defined error path (typically `502 Bad Gateway`), rather than falling back to unencrypted HTTP.
- HTTP/2 at the client and HTTP/1.1 upstream can alter headers/framing; canonicalization must remain framing-independent and specify how signed fields are handled.

**Specifically:** termination proxies do not have to use this exact setup. Other ingresses/controllers/LBs have their own TLS policies and certificate managers, so verify actual settings at every layer rather than copying NGINX configs verbatim.

## 8. HMAC Integration Points in Spring Security

Once the gateway forwards the HTTP request, the Spring Security application still needs a dedicated point to verify HMAC before executing business logic.

For **Spring MVC/Servlet**:

```text
Client TLS -> Gateway -> Servlet FilterChainProxy
                          -> SecurityFilterChain
                          -> HMAC authentication filter
                          -> AuthorizationFilter
                          -> DispatcherServlet/controller
```

If the HMAC filter throws `AuthenticationException` and relies on `ExceptionTranslationFilter` to convert it into `401`, place it downstream of `ExceptionTranslationFilter` and before `AuthorizationFilter`, or invoke `AuthenticationEntryPoint` directly at the appropriate position.

For **Spring WebFlux**:

```text
Client TLS -> Gateway -> WebFlux SecurityWebFilterChain
                          -> authentication WebFilter / manager
                          -> authorization WebFilter
                          -> router/handler
```

WebFlux security context flows through the Reactor Context, not Servlet's thread-local `SecurityContextHolder`. If HMAC covers the body, the WebFlux verifier must handle `Flux<DataBuffer>` properly and replay the body downstream rather than subscribing and draining it.

In both stacks, **authentication** succeeds only after a valid MAC, valid timestamp/nonce, active key, and principal construction from trusted data. **Authorization** evaluates the authorities granted to that principal. Gateway termination does not replace either step.

### When the Body Is Covered by the Signing Contract

A request traversing proxies may be read or buffered at the gateway, backend, and security filter. Preserving body bytes means:

- SHA-256 must be computed over the contract-defined bytes, never over parsed and re-serialized JSON.
- If `Content-Encoding` is used, agree on signing compressed vs. decompressed bytes and where transformation occurs.
- In Spring MVC, draining `ServletInputStream` in a filter and passing the original request onward leaves `@RequestBody` empty; use a size-bounded replayable request wrapper.
- In WebFlux, you cannot subscribe to `Flux<DataBuffer>` twice by default; use a size-bounded decorator/body cache and manage pooled buffers properly.
- For streaming or large files, never buffer unboundedly; design dedicated bounded verification, hashing, and staging.

Having a gateway read the body for WAF inspection does not automatically alter the body; nevertheless, verify this on the real path via tests, especially when normalization or body-rewriting modules exist.

## 9. TLS Certificate Rotation Differs From HMAC Key Rotation

These two credential types have distinct lifecycles, scopes, and policies:

| Item | TLS certificate/private key | HMAC shared secret |
| --- | --- | --- |
| Where used | TLS endpoints: client ↔ gateway, gateway ↔ backend. | Signer and verifier of canonical HTTP requests. |
| Role | Authenticates TLS endpoints and secures each connection. | Computes/verifies MAC on application requests. |
| Identifiers | Certificate subject/SAN, issuer, CA trust, policy identity. | Client/tenant, key ID, secret version, credential state. |
| Rotation | Replace certificate/key, update trust stores, reload listeners/connections as needed. | Provision new key, `ACTIVE`/`VERIFY_ONLY` overlap phase, revoke old key. |
| Common failures | Expired cert, hostname mismatch, untrusted CA. | Invalid key ID, signature mismatch, revoked/expired key. |
| Observability | TLS handshake failures, cert expiry, negotiated version/ciphers. | HMAC success/failure, replay, timestamp skew, key version. |

Rotating a TLS certificate does not automatically rotate HMAC keys, and changing HMAC keys does not require changing TLS certificates. Store both secret types in dedicated key management systems with strict read permissions, and keep private keys and HMAC secrets out of public configs.

Across multiple gateways/backends, roll out rotations in a non-disruptive sequence: propagate trust and verification support before switching signers to the new key, maintain a finite transition window, monitor traffic still using the old key, and revoke on schedule. Never disable TLS certificate verification or brute-force all tenant secrets when a key check fails.

## 10. Replay Protection When TLS Terminates in Multiple Places

Suppose a client sends a validly signed request through gateway A. An attacker or retry mechanism could replay that exact request through gateway B within the timestamp window. **A new TLS connection does not invalidate an old request's HMAC.**

The verifier must enforce replay protection at the **application layer**:

1. Require timestamp and nonce to be covered by the MAC.
2. Check timestamp within the allowed window, bounding clock skew in both past and future directions.
3. Verify the MAC before recording the nonce so forged requests cannot fill the replay store.
4. Use a replay store **shared across every node that actually verifies**: shared across gateways if verifying at the gateway; shared across backends if verifying at the backend.
5. Use an atomic insert-if-absent operation such as Redis `SET key 1 NX PX ttl` or equivalent.
6. Namespace replay keys appropriately by tenant/client, key ID, and nonce; TTL must cover the timestamp acceptance window.
7. If the replay store is unavailable on an endpoint requiring anti-replay, **fail closed** rather than letting requests pass automatically.

If a gateway automatically retries a side-effecting request after the backend processed it but the response was lost, the nonce may already be consumed. Use a business **idempotency key** and explicit retry policy for order/payment creation; nonces prevent replay of signed messages, not duplicate business retries.

## 11. TLS Termination Failure Scenarios and Appropriate Responses

Do not lump every gateway failure into "invalid HMAC":

| Scenario | Detection layer | Expected behavior/response |
| --- | --- | --- |
| Client does not trust gateway certificate | TLS client | TLS handshake/connection fails, typically before any HTTP response. |
| Gateway does not trust upstream cert or hostname mismatches | Gateway → backend TLS | Gateway rejects upstream, typically returning `502` or a defined gateway error. |
| Upstream mTLS missing valid gateway client certificate | Backend TLS listener | Upstream handshake fails; gateway maps to upstream error. |
| Client spoofs `X-Forwarded-Proto` or identity headers | Gateway/backend trust policy | Gateway strips/overwrites; does not alter canonical identity or permissions. |
| Gateway rewrites path outside contract | HMAC verifier | Signature mismatches; fix canonicalization/routing rather than skipping verification. |
| Invalid HMAC, stale timestamp, used nonce | HMAC verifier | `401 Unauthorized` per API contract. |
| Valid HMAC but missing authority | Authorization layer | `403 Forbidden`. |
| Body exceeds threshold | Gateway/app limit | `413 Content Too Large`. |
| Replay store unavailable | Verifier/infrastructure | Fail closed; may return `503` per error contract. |

Sometimes a client is blocked by a WAF or another policy before reaching the HMAC verifier. During testing, verify **which layer** produced the error code; seeing a 4xx response alone does not prove HMAC was evaluated.

## 12. Testing TLS Termination and Canonicalization Through Gateways

An HMAC unit test cannot catch every load balancer or proxy discrepancy. Include integration tests running across at least one real HTTP path resembling production.

### 12.1. Key Test Matrix

| Category | Input or transformation | Expectation |
| --- | --- | --- |
| Client-side TLS | Wrong cert hostname, untrusted CA, expired cert | Client rejects handshake; no "bypass TLS verification." |
| Upstream TLS | Untrusted CA, wrong SNI/hostname | Gateway does not fall back to plaintext HTTP toward backend. |
| Upstream mTLS | Missing/wrong gateway client certificate | Backend rejects connection. |
| Path rewrite | `/public/v1/orders` → `/v1/orders` | Signature verified per contract at designated layer; unsigned paths rejected. |
| Query encoding | `a=1&b=2`, `b=2&a=1`, `+`, `%20`, duplicate params | Consistent with canonical query rules; never silently drop signed components. |
| Host/scheme | Client `https://api.example.test`, internal upstream host | Canonical host/scheme match spec and come from trusted sources. |
| Spoofed headers | Client injects `Forwarded`, `X-Forwarded-*`, `X-Authenticated-Client` | Cannot hijack identity, alter valid signatures, or bypass gateway policy. |
| Body transformation | UTF-8 body, JSON whitespace, compression/decompression, chunked | Hash matches exact signed bytes; altered payloads rejected. |
| Freshness/replay | Identical timestamp/nonce/HMAC sent through two gateways | At most one request accepted by atomic nonce guard. |
| Key rotation | New key, verify-only key, revoked key | Accepted/rejected per validity window; no indiscriminate secret scanning. |
| Authorization | Valid HMAC, client holds only `orders:read` | `403`, no order created. |
| Bypass | Direct call to backend with forged headers | Cannot cross trust boundary even if backend address is known. |
| Failure mode | Gateway loses upstream connectivity, replay store times out | Fail closed per policy, log layer-accurate reason. |

### 12.2. Verification Example With curl in a Test Environment

The commands below use **simulated** hostnames and addresses in a lab:

```bash
# Send request using public TLS domain, routed to lab IP.
curl --verbose --resolve api.example.test:443:127.0.0.1 \
  https://api.example.test/api/health

# Attempt to spoof forwarded headers at the edge.
curl --verbose --resolve api.example.test:443:127.0.0.1 \
  -H 'X-Forwarded-Proto: http' \
  -H 'X-Forwarded-Host: attacker.example.test' \
  https://api.example.test/api/health
```

Valid trusted certificates or a test CA are required for these commands to connect; never use `-k`/`--insecure` to claim TLS security. `/api/health` is only an example to observe routing/headers in a test environment and may not exist in your project.

To test HMAC, the test signer must sign requests **after finalizing body bytes and the public request-target**, send all signing headers, and test identical data with and without rewrites. Never print secrets or full signatures in CI terminal output.

### 12.3. Integration Test Example With WebTestClient

In Spring WebFlux tests, `WebTestClient.bindToApplicationContext(...)` tests the security chain but **does not traverse a real proxy**. To test an HTTPS gateway, target the lab URL with `bindToServer()`:

```java
WebTestClient gatewayClient = WebTestClient
    .bindToServer()
    .baseUrl("https://api.example.test")
    .build();

// TestHmacSigner is a project-written helper following HMAC-V1.
// body byte[] must match exact bytes signed by the signer.
byte[] body =
    "{\"sku\":\"P100\",\"quantity\":2}"
        .getBytes(StandardCharsets.UTF_8);
HttpHeaders signed = testSigner.sign(
    "POST", "/public/v1/orders?channel=partner", body);

gatewayClient.post()
    .uri("/public/v1/orders?channel=partner")
    .headers(h -> h.addAll(signed))
    .bodyValue(body)
    .exchange()
    .expectStatus().isCreated();
```

`testSigner` and `sign(...)` are **project-implemented utilities**; the snippet will not run without credential fixtures, endpoints, certificates, and a running gateway. In HTTPS tests, configure the client to trust the appropriate CA; only testing through a gateway with real path rewrites proves the backend handles canonical URIs properly. In Spring MVC, an HTTP client/`MockMvc` covers respective layers, though `MockMvc` alone bypasses real TLS proxies.

### 12.4. Testing Signed Content and Actual Handler Execution

A strong security test suite asserts more than HTTP status codes; it must also prove:

- Properly signed and authorized requests reach the handler with intact bodies.
- Requests altering signed path/query/host/headers or body bytes are rejected **before business logic runs**.
- The gateway never constructs a principal from client-supplied headers.
- Two requests carrying the same nonce on two nodes cannot both pass the replay guard.
- Valid HMAC lacking authority yields `403` and creates no data.
- Upstream TLS failures never trigger automatic fallback to unencrypted HTTP.

Use correlation IDs and non-sensitive audit events to trace requests across hops. Never use an arbitrary client-supplied `X-Request-Id` as a credential; if accepting external IDs, bound length/format and optionally regenerate at ingress.

## 13. Logging, Observability, and Operations

When TLS terminates at the gateway, gateway logs and backend logs capture different perspectives. Record enough to diagnose issues without exposing data:

- **Gateway:** TLS handshake errors, certificate expiry, upstream TLS verification errors, selected route, 4xx/5xx counts, latency, and request correlation ID.
- **Backend/verifier:** reason codes `HMAC_SIGNATURE_INVALID`, `HMAC_TIMESTAMP_EXPIRED`, `HMAC_NONCE_REPLAY`, `HMAC_KEY_DISABLED`, key-lookup/replay-store latency, and policy errors.
- **Gateway + backend:** distinguish client TLS, upstream TLS, HMAC authentication, authorization, and business errors. Aggregate by layer so a certificate error is not misread as a "login-failure spike."
- **Protect secrets:** never log shared secrets, TLS private keys, raw bodies containing PII, full signatures, internal bearer assertions, raw client certificates, or full nonces.
- **Bound metadata:** metric labels must avoid nonces, request IDs, or millions of distinct client IDs that cause cardinality explosions.

When debugging backend 401s, inspect canonical method/URI/headers/body digest **using masked values or diagnostic hashes**, key state, and replay checks. If the gateway returns 502 before the backend receives a request, inspect upstream TLS and routing instead of changing the HMAC verifier. Never enable secret-printing logs just to resolve a mismatch.

## 14. Triage Workflow for a Failed HMAC Request Behind TLS Termination

```mermaid
flowchart TD
    A["Client sends HTTPS + HMAC"] --> B{"Client → gateway TLS succeeded?"}
    B -->|No| C["Check hostname, CA, certificate, TLS policy"]
    B -->|Yes| D{"Gateway routed and connected upstream?"}
    D -->|No| E["Check route, upstream TLS/SNI/CA/mTLS"]
    D -->|Yes| F{"Verifier received exact canonical input?"}
    F -->|No| G["Check path/query rewrites, Host, forwarded headers, body bytes"]
    F -->|Yes| H{"MAC + key + timestamp valid?"}
    H -->|No| I["401; check signing contract, key rotation, clock skew"]
    H -->|Yes| J{"Nonce fresh in replay store?"}
    J -->|No| K["401 replay or fail-closed infrastructure error"]
    J -->|Yes| L{"Authorized to access?"}
    L -->|No| M["403 Forbidden"]
    L -->|Yes| N["Handler runs business logic"]
```

Distinguish MAC mismatches from nonce replays: both may return 401 to clients, yet internal telemetry must pinpoint the cause without leaking credentials. For pre-HMAC failures (TLS handshake), the application typically **never receives the request to return 401**.

## 15. Design and Review Checklist

- [ ] Mapped all TLS/HTTP hops, TLS termination point, and HMAC verification point.
- [ ] Client verifies public gateway hostname and certificate; gateway verifies upstream certificate when re-encrypting.
- [ ] Backend has no unauthorized direct access path; mTLS or service identity is enforced if backend trusts gateway assertions.
- [ ] Gateway strips/overwrites untrusted client `Forwarded`, `X-Forwarded-*`, and identity assertion headers.
- [ ] Canonical contract defines method, raw/normalized URI, query, signed headers, body bytes, charset, encoding, algorithm, and signature format.
- [ ] When path/host/scheme rewrites occur, verifier still receives exact signed data or gateway verifies before modifying.
- [ ] Automatic forwarded-header handling is never treated as trusted provenance simply because Spring processes it.
- [ ] HMAC key lookup binds client/tenant, supports bounded rotation, and rejects revoked keys.
- [ ] Timestamp/nonce are signed and protected against replay using a shared atomic store with appropriate TTL.
- [ ] Principal is built only after authentication succeeds; authorization still validates application authorities.
- [ ] Tests cover 401/403, body mutation, query encoding, invalid certificates, spoofed headers, direct-backend bypass, and multi-node replays.
- [ ] Logs never contain secrets, keys, full signatures, or sensitive raw data.
- [ ] Edge TLS, upstream TLS, HMAC, replay-store, and business errors are distinguished and handled properly.

## 16. Self-Check Questions

1. Does TLS termination at a gateway mean the client and backend still share the same TLS session?
2. Does a valid client → gateway HTTPS connection prove gateway → backend is encrypted and authenticated?
3. If the gateway rewrites `/public/v1/orders` to `/v1/orders`, how must the backend handle the canonical path?
4. Why can `X-Forwarded-Proto` and `X-Forwarded-Host` be spoofed if trust boundaries are not enforced?
5. Why does `server.forward-headers-strategy: framework` not replace proxy authentication?
6. When HMAC is verified at the gateway, what mechanism does the backend need to trust client identity without accepting forged headers?
7. If two identical requests pass through two gateways with separate TLS sessions, what stops the replay?
8. When an upstream certificate is invalid, what should happen and why must it not fall back to plaintext HTTP?
9. How does TLS certificate rotation differ from HMAC shared-secret rotation?
10. If HMAC is valid but the client lacks permission to create orders, should the API return 401 or 403?
11. Why are Spring Security tests running inside the application context insufficient to prove a proxy preserves requests?
12. When a gateway re-serializes a JSON body with the same logical meaning, why can the signature still fail?

**Key takeaway:** TLS termination defines the boundary where TLS is decrypted and where the gateway gains visibility to read and forward HTTP. HMAC verifies properly only when signer and verifier agree on canonical bytes across forwarding and rewrites; timestamp/nonce govern replays, and Spring Security enforces access permissions. Securing upstream TLS/mTLS, controlling forwarding headers, and testing through gateways are mandatory parts of trustworthy request authentication.
