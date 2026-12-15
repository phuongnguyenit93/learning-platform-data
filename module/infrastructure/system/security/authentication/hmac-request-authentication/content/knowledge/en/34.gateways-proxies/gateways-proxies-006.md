# Forwarded Headers in Gateways/Proxies and HMAC Request Authentication

## 1. Why Do Forwarded Headers Affect HMAC Authentication?

In systems with an API gateway, load balancer, or reverse proxy, the HTTP request a client **sends over the Internet** often differs from the request a Spring Boot service **receives internally**. Proxies may terminate HTTPS, rewrite host/port, alter path prefixes, add or reorder headers, or decompress bodies.

The `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module authenticates HTTP requests using HMAC and a shared secret. The client computes a signature over a **canonical request** defined by contract: method, URI, and selected headers or body hash. The service must recompute that **exact representation** to verify the signature, validate timestamp/nonce against replays, resolve key versions during rotation, and only then enforce authorization.

For example, a client calls:

```http
POST https://api.example.test/v1/orders?item=7 HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: client-42
X-Timestamp: 2026-11-28T03:00:00Z
X-Nonce: n-42-01
X-Signature: <valid-hmac-over-public-request>

{"quantity":2}
```

The gateway forwards the request to the service over internal HTTP:

```http
POST /internal/orders?item=7 HTTP/1.1
Host: orders-service:8080
Forwarded: for=192.0.2.17;proto=https;host=api.example.test
X-Original-URI: /v1/orders?item=7
Content-Type: application/json
X-Key-Id: client-42
X-Timestamp: 2026-11-28T03:00:00Z
X-Nonce: n-42-01
X-Signature: <same-signature>

{"quantity":2}
```

On the two sides, `Host` and path now differ. If the service constructs the canonical request using `orders-service:8080` and `/internal/orders` while the client signed `api.example.test` and `/v1/orders`, the HMAC will mismatch even though both sides share the correct secret.

**Forwarded headers** are proxy-relayed metadata describing upstream connection attributes such as protocol, host, or client address. This metadata can help reconstruct external request attributes; however, **it does not by itself prove provenance and is not a digital signature**. It should be used only with clearly controlled trust boundaries and canonicalization contracts.

After this lesson, learners should be able to explain:

1. The difference between the standard `Forwarded` header and the common `X-Forwarded-*` header family.
2. When they can be used to recover public scheme/host/port information.
3. Why the original raw path cannot be recovered by default solely from `Forwarded`.
4. How to prevent forwarding header spoofing and HMAC verification failures during gateway rewrites.
5. How to configure Spring MVC/WebFlux and test multi-hop proxies, timestamps/nonces, key rotation, and authorization.

## 2. How Does a Gateway Transform Requests?

```mermaid
flowchart TD
    A["Client\nHTTPS api.example.test/v1/orders"]
    B["Edge gateway\nTLS termination + path rewrite"]
    C["Upstream service\nHTTP orders-service:8080/internal/orders"]
    D["HMAC verifier\nCanonicalization + key + nonce"]
    E["Spring Security\nAuthentication then Authorization"]
    F["Controller"]
    A -->|"Original URL + HMAC signature"| B
    B -->|"Internal request + trusted forwarding metadata"| C
    C --> D
    D -->|"Invalid signature: 401"| G["Reject before business logic"]
    D -->|"Valid signature"| E
    E -->|"Insufficient permission: 403"| H["Access denied"]
    E -->|"Authorized"| F
```

A proxy can modify the following components:

| Component | Seen by client | Potentially seen by service | Risk to HMAC |
| --- | --- | --- | --- |
| Scheme | `https` | `http` after TLS termination | Canonical URL differs if scheme is signed |
| Host/port | `api.example.test:443` | `orders-service:8080` | Signed host is altered |
| Path | `/v1/orders` | `/internal/orders` | URI differs after rewrite |
| Query | `item=7&tag=a` | May be normalized/reordered | Canonical query differs |
| Headers | `Host`, `Content-Type`, signature headers | Proxy adds/strips/merges headers | Signed headers data differs |
| Body | Original JSON bytes | May be decompressed or transformed | Body hash differs |
| Client IP | Client or NAT IP | Proxy IP on the TCP connection | Logs/rate limits attribute wrong source |

Not every proxy transforms every field. Inspect the **actual proxy chain** from where the client signs to where the server verifies, rather than guessing from unit-test HTTP requests.

## 3. Standard `Forwarded` Header per RFC 7239

`Forwarded` is the standardized HTTP header defined in RFC 7239. A header element typically contains semicolon-separated parameters; multiple elements represent hops and are comma-separated. Parameter names are case-insensitive.

Example:

```http
Forwarded: for=192.0.2.17;by=198.51.100.10;proto=https;host=api.example.test
```

Key parameters:

| Parameter | Meaning | Caveats to remember |
| --- | --- | --- |
| `for` | Party sending the request to the proxy at that hop | May be an IP, quoted IPv6, or obfuscated identifier; does not prove identity |
| `by` | Proxy receiving the request at that hop | May be an obfuscated identifier or absent |
| `host` | Host value observed by the proxy | Trustworthy only when controlled and validated by the proxy |
| `proto` | Protocol observed by the proxy, usually `http` or `https` | Does not by itself prove TLS was used on the client side |

Multi-proxy example:

```http
Forwarded: for=192.0.2.17;proto=https;host=api.example.test,
           for=198.51.100.10;proto=http;host=internal-gateway
```

Ordering and values must be interpreted according to the per-hop architecture. **Do not blindly pick the first or last element** without establishing which proxies are trusted and whether upstream stripped client-supplied data.

In practice, values may require quoted-strings:

```http
Forwarded: for="[2001:db8::1234]";proto=https;host="api.example.test:443"
Forwarded: for=_hidden;proto=https;host=api.example.test
```

Because syntax includes commas, semicolons, quotes, and escapes, never parse the header with naive `split(",")` or `split(";")`. Use a standard/framework parser and an explicit hop-selection policy.

**Crucially:** RFC 7239 `Forwarded` **has no standard parameter for storing the original URI path/query**. `host` and `proto` are insufficient to reconstruct `/v1/orders?item=7` once a proxy has rewritten it to `/internal/orders?item=7`.

## 4. Common `X-Forwarded-*` Headers

Although `Forwarded` is the standard, many gateways, proxies, and cloud platforms emit a non-uniform family of headers named `X-Forwarded-*`.

| Header | Typical content | What to verify |
| --- | --- | --- |
| `X-Forwarded-For` | Chain of IPs across proxies | Trusted source, hop list, append vs. overwrite behavior |
| `X-Forwarded-Proto` | `https` or `http` at prior hop | Trust ingress; prevent client scheme spoofing |
| `X-Forwarded-Host` | Public hostname sent by client | Host allowlist, port, and valid syntax |
| `X-Forwarded-Port` | External port, e.g., `443` | Consistency with scheme/host |
| `X-Forwarded-Prefix` | Path prefix added/stripped by proxy | No uniform standard semantics across proxies |
| `X-Original-URI` | Original URI by gateway convention | Non-standard; use only under a concrete ingress contract |
| `X-Real-IP` | IP inferred by a proxy | Never treat as authentication proof |

Example:

```http
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.test
X-Forwarded-Port: 443
X-Forwarded-For: 192.0.2.17
X-Forwarded-Prefix: /v1
X-Original-URI: /v1/orders?item=7
```

Not every proxy emits all of these headers; some environments carry both `Forwarded` and `X-Forwarded-*`. If the two header families conflict, enforce **a single precedence policy** or reject inconsistent metadata. Never try values opportunistically to make a signature pass.

In particular, `X-Forwarded-Prefix` does not necessarily capture the exact original URI. Concatenating prefix and URI can break if the gateway also rewrites paths, decodes `%2F`, or strips multiple segments. If the HMAC contract requires the pre-rewrite raw path, use a metadata source that preserves that representation or move the verification point.

## 5. Trust Boundary: Client-Supplied Headers Can Also Be Named Forwarded

An attacker can send:

```http
GET /api/orders/42 HTTP/1.1
Host: internal-service
Forwarded: proto=https;host=trusted.example.test
X-Forwarded-Host: tenant-admin.example.test
X-Original-URI: /tenant-admin/api/orders/42
```

If the application trusts these values without verifying that the request arrived via a trusted proxy, an attacker can manipulate reconstructed URLs, host-based routing, redirects, audit trails, rate limiting, or the inputs used by the verifier to build the canonical request.

### 5.1. Conditions for Trusting Forwarding Metadata

A secure architecture requires all of the following:

1. **The public ingress receives client requests and strips client-declared forwarding headers** within the scope it owns.
2. **The ingress writes trusted headers** from the connection and request attributes it directly observes, per configured contract.
3. **The service accepts traffic only from authorized proxies** using appropriate network policies, firewalls, service mesh, or mTLS.
4. **Each intermediate proxy has clear rules** on preserving, appending, or replacing forwarding metadata; the service knows which hop represents the public origin.
5. **The application enforces host/scheme/port allowlists and route mappings**, never using an arbitrary host to select a tenant or privileged URL.
6. **The HMAC verifier checks canonical data per contract**, never treating forwarding headers as a substitute credential for HMAC.

A trust boundary cannot be created simply by enabling a Spring Boot property. If the service remains directly reachable from the Internet, or the proxy fails to strip malicious forwarding headers, metadata can still be forged.

### 5.2. Single-Hop Ingress Policy Example

This is an **illustration** for an Nginx gateway dedicated to hostname `api.example.test`. It must be integrated into actual TLS, routing, upstream, and network policies:

```nginx
# Only inside a server/location bound to a valid host.
location /v1/ {
    # Discard user-supplied values; set from trusted observation.
    proxy_set_header Forwarded "";
    proxy_set_header X-Forwarded-Proto "https";
    proxy_set_header X-Forwarded-Host "api.example.test";
    proxy_set_header X-Forwarded-Port "443";
    proxy_set_header X-Forwarded-For $remote_addr;

    # Custom convention to preserve raw path + query prior to rewrite.
    proxy_set_header X-Original-URI $request_uri;

    # Upstream route/rewrite depends on deployment.
    proxy_pass http://orders_backend;
}
```

The example fixes the hostname and scheme because the gateway serves a single allowlisted public origin. For multiple domains, configure explicit per-domain mappings. `$request_uri` can help retain the URI as received by Nginx, though **this alone does not guarantee byte-for-byte identity with what the client signed** if another proxy sits in front. Test it.

Multi-proxy chains require dedicated design: at a trusted hop, preserving an IP chain may require appending rather than overwriting, but only after separating client-supplied values from trusted hops. The snippet above illustrates an ingress that sanitizes metadata.

**Never place HMAC secrets in forwarding configurations, logs, or HTTP responses.** A gateway does not necessarily need the shared secret if it only relays metadata; in an edge-verification model, secret management requires its own design.

## 6. Deciding the HMAC Verification Point: Edge or Application?

There are two primary models.

### 6.1. Verify at the Edge Before Rewriting

```text
Client signs public request
  -> Gateway receives raw public URI/body
  -> Gateway checks HMAC + timestamp/nonce + key state
  -> Gateway verifies successfully, rewrites route
  -> Service receives gateway-attested identity/claims
  -> Service proceeds with authorization per trust contract
```

Advantage: the gateway still observes the public scheme, host, path, and query before transformation. Less need to recover the original URI at the service.

Added responsibility: the gateway needs secret/key access, an atomic replay store, key rotation handling, and trusted identity mapping. When passing identity to the service, the service must verify the gateway's identity (mTLS, private network, signed token/assertion, or equivalent); **never trust `X-Authenticated-Client` sent from the Internet**. The gateway must strip client-supplied identity headers before generating valid assertions.

### 6.2. Verify at the Service After Rewriting

```text
Client signs public request
  -> Gateway TLS termination + rewrite
  -> Gateway preserves canonical metadata over trusted channel
  -> Service reconstructs request per signing contract
  -> Service verifies HMAC + timestamp/nonce + key version
  -> Spring Security establishes principal then authorizes
```

Advantage: keys and authentication logic stay close to the API-owning service. Challenge: the service needs sufficient trusted data to reconstruct the exact **client canonical request**, especially the pre-rewrite raw path/query and post-transform body.

You cannot reconstruct every raw URI variant from `@PathVariable`, `@RequestParam`, or a `Forwarded` header carrying only `host/proto`. If the gateway cannot preserve the required signed data, change the signing contract or move verification before the data is modified.

### 6.3. Do Not Adopt a "Try Both Paths" Model

A verifier **must not** try HMAC sequentially against the public path, the internal path, and several "normalized" paths until one matches. That expands the accepted message set beyond the contract and obscures which request was actually authenticated.

Define a unique canonical input per contract version—for example, `HMAC-v1` signs the public URI while `HMAC-v2` signs a specific target; distinguish versions explicitly and control keys, versions, and nonces accordingly.

## 7. How Does a Canonical Request Contract Use Forwarded Headers?

There is no single universal HMAC canonical format mandatory for every API. Below is an **example contract** signing the public host and path:

```text
HMAC-v1
POST
/v1/orders?item=7
host:api.example.test
content-type:application/json
base64(SHA256(exact_body_bytes))
2026-11-28T03:00:00Z
n-42-01
```

Line endings, delimiters, header name/value normalization, query rules, encoding, and hash representation must be published in the specification and test vectors.

`Forwarded` does not have to appear in the list of **signed** headers: it may be **added after the client signs**. Instead, the service can use trusted metadata to derive `host` or the external target per contract. Both sides must still agree on:

| Decision | Example | Consequence if misaligned |
| --- | --- | --- |
| Which hostname is signed? | `api.example.test` rather than upstream host | HMAC fails after TLS termination |
| Is scheme signed? | `https` in canonical origin | Fails if service sees only `http` |
| How is port signed? | Omit default `443` or include explicitly | Two canonical strings differ |
| Is raw path signed? | `/v1/orders` | Gateway rewrites to `/internal/orders` |
| Canonical query? | Keep raw order or sort by fixed rule | Equivalent queries produce different signatures |
| Duplicate headers? | Reject or canonicalize per fixed rule | Signer and server interpret differently |
| Which body? | Exact bytes at verification point | Signature mismatches when gateway transforms |
| Which proxy metadata? | Only from authenticated ingress | Header spoofing, route confusion |

If the client signs `Host`, remember that HTTP/2 uses the `:authority` pseudo-header while HTTP/1.1 uses `Host`. Proxies translate between them; the signing contract should define a canonical authority rather than relying on a wire representation absent on the other hop.

**Checkpoint:** the verified request must execute on the **same logical target and tenant** authenticated by the canonical request. If public path metadata says `/tenant-a/orders` while the gateway actually routes to a tenant-b handler, reject or verify the route mapping. A valid signature does not grant access to another tenant.

## 8. Configuring Forwarded Headers in Spring Boot MVC

In Spring Boot running Servlet/Spring MVC, the property:

```yaml
server:
  forward-headers-strategy: framework
```

allows Spring Framework to process forwarding headers, typically via `ForwardedHeaderFilter`, so downstream components observe proxy-supplied scheme/host/port information. Other options are `native` (using server/container support where applicable) and `none` (disabling this forwarding handling).

**Enable only when the deployment already has a trusted ingress and header sanitization.** The property does not verify that `Forwarded` or `X-Forwarded-Host` actually came from a trusted proxy.

### 8.1. What Does `ForwardedHeaderFilter` Do?

`ForwardedHeaderFilter` wraps the request/response so Servlet APIs observe forwarding metadata when constructing URLs or redirects; in Spring Framework, the `removeOnly` option strips forwarding headers without applying them.

Illustrative configuration **only stripping untrusted headers** when the application chooses not to use forwarding metadata:

```java
@Bean
FilterRegistrationBean<ForwardedHeaderFilter> forwardedRemovalFilter() {
    ForwardedHeaderFilter filter = new ForwardedHeaderFilter();
    filter.setRemoveOnly(true);

    FilterRegistrationBean<ForwardedHeaderFilter> registration =
            new FilterRegistrationBean<>(filter);
    registration.setOrder(Ordered.HIGHEST_PRECEDENCE);
    return registration;
}
```

This snippet is **an alternative** to automatic forward-processing configuration. Do not register multiple filter mechanisms simultaneously without verifying order and behavior. `removeOnly` fits when the service has no basis to trust forwarding metadata; it cannot recover the public URI needed for HMACs that sign public URLs.

When using `framework` strategy, verify in integration tests what `getScheme()`, `getServerName()`, `getServerPort()`, and `getRequestURL()` actually return. **Never assume `getRequestURI()` is restored to the raw public path** after a rewrite: the `Forwarded` header does not carry that data.

### 8.2. Do Not Rely on the Filter to Verify Header Provenance

If an attacker can call the service directly and send:

```http
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.test
```

`ForwardedHeaderFilter` has no cryptographic proof that those values were set by the gateway. Network trust boundaries, edge stripping, and allowlists provide the primary defense.

Processing order matters for custom HMAC filters. If Spring Security computes the canonical target after a forwarding wrapper, the observed values may differ from the raw request. Decide whether the verifier uses framework-reconstructed URLs or separate ingress-supplied canonical metadata, then test the **exact runtime filter order**.

## 9. Equivalent Configuration in Spring WebFlux

Spring WebFlux uses `ServerWebExchange` and `ServerHttpRequest` instead of the Servlet API. Spring Framework provides `ForwardedHeaderTransformer` to inspect forwarding headers and update the request before it reaches WebFlux handlers.

Spring Boot also supports `server.forward-headers-strategy: framework` for WebFlux, though the underlying mechanism differs from Servlet. When configuring the transformer manually, avoid duplicate registration alongside Boot's auto-configured mechanism.

Example remove-only approach:

```java
@Bean
ForwardedHeaderTransformer forwardedHeaderTransformer() {
    ForwardedHeaderTransformer transformer =
            new ForwardedHeaderTransformer();
    transformer.setRemoveOnly(true);
    return transformer;
}
```

This is for cases where metadata is untrusted, **not** a way to recover public requests. When forwarding metadata is needed, enable processing only after ensuring the service receives headers written exclusively by trusted proxies.

In WebFlux, an HMAC verifier can read the URI via:

```java
URI observed = exchange.getRequest().getURI();
String rawPath = observed.getRawPath();
String rawQuery = observed.getRawQuery();
```

These values represent **the request observed by the exchange after configured transformations**, which is not necessarily the pre-rewrite public path. Verifying HMACs signed over public URIs requires accurate original metadata or edge verification.

If HMAC signs the body, maintain bounded reading of `Flux<DataBuffer>` and body replay for downstream per WebFlux mechanics; forwarded header processing **does not solve** body stream handling. Never call `block()` inside a security WebFilter.

## 10. Dangerous Combination: Routing, Host, and Tenant

Consider a system that derives the tenant from the hostname:

```text
tenant-a.api.example.test -> tenant A
tenant-b.api.example.test -> tenant B
```

If the application resolves the tenant solely from a client-supplied `X-Forwarded-Host`, an attacker can claim tenant B's host even when connecting to a different host. Similarly, signing path A while internal routing executes handler or resource B is a form of **target confusion**.

To prevent confusion:

- Mapping external host/path to tenant must live in trusted, verified ingress/service configuration, not rely on an arbitrary header value.
- The verifier must associate the authenticated credential with the appropriate client/tenant/authorities in server policy. A signed header proves the key holder signed that value; it **does not grant authority by itself**.
- Authorization continues checking action and resource ownership; e.g., a valid HMAC from client A still returns `403` when accessing an order belonging to tenant B.
- Hostname and scheme validation also protects features generating absolute links, redirects, or callback URLs; prevent generating links pointing to attacker-chosen hosts.

Be especially alert if a gateway routes multiple domains/routes to one service: allowlisting a single domain in dev can hide differences in production.

## 11. Forwarded Client IP Is Only Network Metadata

`Forwarded: for=...` and `X-Forwarded-For` are commonly used for call attribution, auditing, or rate limiting. They are not HMAC credentials. An IP address may belong to a NAT, load balancer, public proxy, or obfuscated identifier; across multiple hops, the list can include client-injected entries.

Never use a client IP from untrusted headers to bypass HMAC, grant authorities, or treat a request as authenticated. If rate limiting requires the client IP, use output from a **trust-aware proxy chain parser** with explicitly configured trusted proxy hops/addresses, alongside post-authentication quotas per credential ID.

A good practice is logging request/trace ID, trusted ingress ID, and authenticated client ID separately. Do not equate the service's `remoteAddr` (usually the proxy) with the end-client IP.

## 12. Handling Errors When Forwarding Metadata Is Inconsistent

| Scenario | Recommended behavior | Notes |
| --- | --- | --- |
| HMAC fails due to canonical host/path mismatch | `401` per authentication contract | Diagnose proxy config via internal logs; never expose canonical secrets |
| Forwarding headers arrive directly from untrusted source | Ignore or reject at ingress | Do not use to compute signed target |
| `Forwarded` and `X-Forwarded-*` conflict | Reject or apply a single documented precedence rule | Never probe multiple combinations to find a matching signature |
| Public host not in allowlist | Reject at edge/application, typically `400` or `421` per policy | Never use that host to select a tenant |
| Required original URI missing due to gateway deployment bug | Fail closed; classify as configuration/infrastructure error | Never fall back to signing internal URI to let it pass |
| Valid signature but client lacks permission | `403` | Authorization is independent of HMAC |
| Reused nonce / out-of-window timestamp | Reject authentication per contract, typically `401` | Must not reach controller |
| Nonce store/key store unavailable | Appropriate `5xx`, e.g., `503` | Fail closed, alert with request ID |

Never return the expected signature, raw shared secret, full canonical string containing sensitive data, or valid key ID lists. Logs should use reason codes such as `canonical_target_mismatch`, `untrusted_forwarded_header`, and `signature_mismatch` with a request ID, access-controlled and retention-bounded.

## 13. Testing Proxies/Gateways and Forwarding Headers

A unit test can verify parser/canonicalizer logic, yet it cannot prove a trusted proxy actually strips headers from the Internet. Add end-to-end tests running through a production-like gateway configuration.

### 13.1. Core Test Matrix

| Test case | Result to prove |
| --- | --- |
| No proxy, direct contract request | HMAC valid when canonical target matches |
| TLS terminated at edge then internal HTTP | Canonical scheme/host remain consistent |
| Gateway rewrites `/v1` to `/internal` | Server verifies public path if contract signs public path |
| Client spoofs `Forwarded: host=attacker.test` | Edge strips/overwrites; app ignores forged header |
| Client spoofs `X-Original-URI` | Cannot alter signed target or pick unauthorized tenant |
| Two trusted proxies | Picks right hop per contract, no wrong IP/host |
| `Forwarded` and `X-Forwarded-Host` conflict | Deterministic handling, independent of arbitrary order |
| IPv6, quoted values, duplicate headers | Parser handles syntax cleanly, rejects invalid input |
| Reordered query, `+` vs `%20`, `%2F` | Canonicalization matches test vectors |
| Host with port `443` / default port | Signer and verifier share the same rule |
| Unicode body, empty body, proxy alters Content-Encoding | Body digest reflects exact contract bytes |
| Wrong signature, revoked key | `401`; controller never runs |
| Valid HMAC but wrong authority/tenant | `403` or corresponding resource policy |
| Expired timestamp, replayed nonce | Blocked before controller |
| Two concurrent requests with same nonce across instances | At most one request accepted |
| Nonce store error, required forwarding metadata missing | Fail closed, no business execution |
| Key rotation with overlap | Only permitted key versions authenticate |
| Public health check | Not blocked by HMAC filter if explicitly public per policy |

### 13.2. Testing Canonicalization With Deterministic Vectors

Example for the same logical request:

```text
Client view:
  scheme = https
  host   = api.example.test
  target = /v1/orders?item=7

Gateway internal view:
  scheme = http
  host   = orders-service:8080
  target = /internal/orders?item=7

Trusted metadata:
  public proto = https
  public host  = api.example.test
  original target = /v1/orders?item=7

Expected canonical target (HMAC-v1):
  https://api.example.test/v1/orders?item=7
```

Tests must assert that a request signed over the expected canonical target authenticates, while modifying a single byte in the signed path, query, or body causes rejection. Next, send the same request through a real gateway to verify the metadata received by the server matches the vector. If the contract does not sign the scheme, do not add the scheme into the canonical string during implementation.

A direct test against the service supplying `X-Original-URI` does not prove that header is trustworthy; it tests only parsing logic. You must also verify that only the gateway can reach the service and that all client-supplied headers are sanitized.

### 13.3. Checking Authorization and Replay

Once the signature is valid and `keyId` is verified, Spring Security must populate the principal and server-policy authorities. Test `403` using a **genuinely valid HMAC** from an under-privileged client, not with a bogus signature. For anti-replay, use a fresh nonce for the valid call and replay the exact timestamp/nonce to prove only one request passes.

Do not conflate HTTP 401 from canonical mismatch with 403 from authorization; they have distinct causes and fixes.

## 14. Practice: Designing an HMAC Path Through Two Proxies

Given the architecture:

```text
Mobile/Backend client
    -> HTTPS public edge gateway
    -> Internal reverse proxy
    -> Spring Boot service /api/orders
```

Require the client to sign method, public path/query, `Host`, `Content-Type`, body digest, timestamp, and nonce; `keyId` selects the HMAC key by client/version. `POST /api/orders` requires authority `orders:create`. All proxies operate under a defined trust policy and the service accepts traffic only via the internal proxy.

Steps:

1. Choose the HMAC verification point: at the edge before rewrite, or at the service using canonical metadata preserved by trusted ingresses.
2. Document the `HMAC-v1` contract: field order, newlines, URI/encoding, header case/values, body hash, key ID, timestamp/nonce, and canonical host/port.
3. Configure ingress to strip client-declared `Forwarded`/`X-Forwarded-*` and write required fields based on authorized network/route sources.
4. Configure each proxy to preserve or append metadata under strict control, explicitly defining trusted hops and the raw public URI path if verifying at the service.
5. In Spring Boot, intentionally choose `none`, `native`, or `framework`; inspect the exact request values observed by the HMAC verifier.
6. Implement the HMAC verifier with secret/key versions, canonicalization, timestamp checks, atomic nonce store, and safe rejection responses; after authentication, authorize by authority/tenant.
7. Test header spoofing, path rewrites, query encoding, body transformations, IP chains, concurrent replays, key revocation, and missing proxy metadata.
8. Log request IDs and internal reason codes on signature mismatches for operations; never place secrets or expected signatures in responses or logs.

**Completion criteria:** The service consumes `Forwarded`/`X-Forwarded-*` metadata only from established trusted hops; canonical requests are verified under a single contract matching the actual processed resource; failed HMAC or replays never execute business logic; valid HMAC still passes through authorization; and proxies/gateways cannot be abused to spoof host, path, or tenant. Properly bounded, forwarding metadata lets the service understand the public request without breaking HMAC security boundaries.
