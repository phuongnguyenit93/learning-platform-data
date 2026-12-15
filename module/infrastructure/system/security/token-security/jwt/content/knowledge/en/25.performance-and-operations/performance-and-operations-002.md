# Token Size and Impact on Bandwidth and Infrastructure Limits

## 1. Why Is JWT Size an Operational Concern?

JWTs are typically sent repeatedly across requests so resource servers can verify identity and permissions. An access token of a few kilobytes may look small in isolation, but when sent thousands of times per second across multiple network layers and services, it becomes a significant portion of traffic, header buffers, and processing cost.

Oversized tokens can cause real operational failures:

- Requests rejected by CDNs, WAFs, reverse proxies, load balancers, API gateways, or web servers for exceeding header limits.
- A request that succeeds locally fails when traversing production ingress with tighter limits.
- Increased bandwidth because the same access token is resent on every API request.
- Multiple internal services forward the token, causing the same data to cross many hops.
- Cookies containing JWTs enlarge headers even on requests that do not need the token's contents.
- Large tokens increase the cost of Base64url decoding, JSON parsing, signature hashing, memory allocation, and logging.
- JWTs placed in URLs can exceed URI limits and leak tokens via logs, browser history, or referrers.
- Tokens bloat after adding numerous groups, roles, tenants, permissions, or custom claims.

The goal is not merely trimming a few bytes. The system must establish a **token size budget** compatible with every component along the path while retaining sufficient claims for verification and authorization.

This lesson belongs to the **Performance and Operations** chapter of the **Security - JSON Web Token (JWT)** module (`SECURITY_TOKEN_SECURITY_JWT`). The content applies to JWT/JOSE across all languages, runtimes, and architectures; it does not depend on Java or Spring Security.

## 2. How Is Compact JWT Structured and Where Does Size Come From?

### 2.1. JWS Compact Serialization

A JWS Compact token has three Base64url segments separated by two dots:

```text
BASE64URL(protected-header)
.
BASE64URL(payload)
.
BASE64URL(signature)
```

Token size depends on:

1. Protected header: algorithm name, `kid`, `typ`, `cty`, and JOSE parameters.
2. Payload: JSON claims, claim names, string values, arrays, objects, and metadata.
3. Signature: depends on algorithm and key size.
4. Separators and Base64url representation.

Character length formula for JWS Compact:

```text
JWS_length =
    header_segment_length
  + 1
  + payload_segment_length
  + 1
  + signature_segment_length
```

JWT Compact uses ASCII characters in Base64url and dots, so the Compact token's character count equals its byte count in UTF-8/ASCII. When measuring actual size, measure the serialized token string rather than estimating from pre-encoded JSON character counts.

### 2.2. Base64url Expands Data

Base64url encodes every 3-byte input group into 4 output characters. Omitting trailing padding per unpadded Base64url rules may vary the result by a few characters, but the expansion remains roughly one-third.

Approximate examples:

| Serialized Binary/JSON Data | Approximate Base64url Length |
| ---: | ---: |
| 300 bytes | 400 characters |
| 750 bytes | 1,000 characters |
| 1,500 bytes | 2,000 characters |
| 3,000 bytes | 4,000 characters |
| 6,000 bytes | 8,000 characters |

These are estimates for a single segment; a token also includes the header, signature, separators, and potentially other segments. Exact size must be measured on the library-generated token.

Base64url makes data safe for text-based protocols, but it is not compression. It almost always makes the string longer than the original data.

### 2.3. The Signature Can Account for a Significant Portion

Signature length depends on the algorithm:

- ECDSA JOSE uses fixed-length R || S format per curve; for instance, ES256 has a 64-byte binary signature before Base64url encoding.
- Ed25519 has a 64-byte signature.
- RSA signatures have length equal to the modulus size in bytes; a 2048-bit RSA key yields a 256-byte signature before encoding.
- HMAC output has fixed length per hash variant.

Consequently, shrinking the payload does not shorten the signature. If a token has a tiny payload but uses a large RSA signature, the signature still occupies a relatively substantial fixed size.

Never choose a weak algorithm just to save a few hundred characters. Algorithms must be selected based on security policy and interoperability; size is an operational constraint considered among secure choices.

## 3. JWE and Nested JWT Have Different Overhead Than JWS

### 3.1. JWE Compact Serialization

JWE Compact has five segments:

```text
BASE64URL(protected-header)
.
BASE64URL(encrypted-key)
.
BASE64URL(iv)
.
BASE64URL(ciphertext)
.
BASE64URL(authentication-tag)
```

JWE size depends on:

- Protected header, including `alg`, `enc`, `kid`, `zip` if present, and metadata.
- Encrypted key: may be empty in certain modes like `dir`, or substantial with RSA-OAEP and key wrapping schemes.
- IV/nonce.
- Ciphertext.
- Authentication tag.

With AEAD such as AES-GCM, ciphertext is usually nearly the same length as plaintext; the tag is carried separately in the final segment. IV and tag add fixed overhead per profile. The encrypted key can enlarge the token considerably.

For block-cipher schemes with padding, ciphertext length also depends on padding. Do not apply a single size formula across all JWEs; measure with the exact `alg`, `enc`, key type, and implementation library.

### 3.2. Nested JWT Increases Size

If the issuer signs claims as a JWS and then encrypts the entire JWS with JWE, the outer token holds the inner JWS string as plaintext prior to encryption. The JWS already carries a header, payload, and signature; the JWE layer adds another header, encrypted key, IV, and tag.

Nested JWTs may be necessary to combine origin authentication and confidentiality, but avoid multi-layer nesting merely for convenience of reuse. Each layer adds size, processing steps, and operational complexity.

Only support nested structures per a defined profile. Do not allow tokens to request arbitrary nesting depth.

### 3.3. JSON Serialization Has Structural Overhead

JWS/JWE JSON Serialization includes field names, braces, commas, protected/unprotected headers, and recipient/signature entries. General Serialization can contain multiple recipients or signatures.

If a use case only needs one signature or one recipient, Compact Serialization is usually more compact. If JSON Serialization is required, measure the actual full JSON object and cap the number of entries per profile.

## 4. Where Are Tokens Transmitted?

### 4.1. Authorization Header

For bearer access tokens, the typical transport is:

```http
GET /api/invoices HTTP/1.1
Host: api.example
Authorization: Bearer eyJ...<token>...
Accept: application/json
```

The Authorization header is resent on every authenticated request. If an access token grows from 1 KB to 8 KB, each request grows by roughly 7 KB before other overhead.

Headers are subject to limits across many layers. A request may be rejected by:

- Edge CDN or WAF.
- Reverse proxy.
- Load balancer or ingress controller.
- API gateway.
- HTTP server.
- Authentication middleware.
- Service mesh sidecar.
- Downstream service.

Limits can apply to an individual header field or to the total header list. Some components also limit header count. The lowest limit along the entire path usually dictates whether a request passes.

### 4.2. Cookie

JWTs may be stored in cookies when appropriate for browser architecture and threat model. However, cookies introduce specific impacts:

- Browsers automatically attach cookies on requests matching domain/path and policy.
- A large JWT may be sent to many endpoints, including endpoints that do not need the token's contents.
- Other cookies, tracking cookies, and metadata share the same header budget.
- Browsers, proxies, and servers impose distinct limits on individual cookie size, total cookies, and total headers; these vary by implementation.
- If the server returns the token via `Set-Cookie`, the response header must also stay within return-path limits.

Do not assume a single cookie limit applies across all browsers. Test across all browsers and proxies within your support matrix.

When using cookies for session credentials, configure `Secure`, `HttpOnly`, `SameSite`, domain/path, and CSRF protection per the threat model. These attributes protect how cookies are sent and accessed; they do not make the JWT cookie smaller.

### 4.3. URL and Query String

Do not put bearer tokens in URLs or query strings to work around header limits. URLs can appear in:

- Browser history.
- Proxy and server access logs.
- Analytics.
- Monitoring/tracing.
- Referrers when browsers navigate.
- Cache keys and error-reporting systems.

Long URLs can also exceed URI limits, triggering `414 URI Too Long`. RFC 6750 recommends against passing bearer tokens via query parameters under normal circumstances due to security risks.

### 4.4. gRPC, WebSocket, and Service-to-Service

Tokens in gRPC are typically carried in metadata, which follows header mechanics and is bound by client/server/proxy limits. WebSocket handshakes also use HTTP headers prior to connection upgrade.

In service-to-service architectures, if a gateway forwards the raw user access token across multiple services, token size multiplies by the number of hops and downstream requests. Determine which services genuinely require user identity, which audience is appropriate, and whether token exchange/delegation should issue narrower credentials.

Do not replace a JWT with a self-asserted tenant/user header lacking authentication and trust binding. Byte reduction must preserve security boundaries.

## 5. Bandwidth Impact of Repeated Token Transmission

### 5.1. Estimation Formula

If each request carries a token of size T bytes, at R requests per second, traversing H internal hops, the transmitted token data is approximately:

```text
token_bytes_per_second = T * R * H

token_bandwidth_bits_per_second =
    T * R * H * 8
```

This formula only counts the retransmitted token itself, excluding the header name, HTTP delimiters, TLS records, TCP/IP, HTTP metadata, and other headers. With HTTP/2 or HTTP/3, framing and header compression may alter actual bytes on the wire.

### 5.2. Example

Suppose an access token is 2 KB and clients send 5,000 requests/second:

```text
2,000 bytes * 5,000 requests/second
= 10,000,000 bytes/second
≈ 10 MB/s
≈ 80 Mbps
```

If each request also forwards the full token through two internal services, the token payload is transmitted again across those hops. Actual cost depends on fan-out and inter-service call patterns.

An 8 KB token at the same traffic volume produces roughly four times as much token data. Across thousands of clients or multiple service clusters, the difference can be substantial.

### 5.3. Internal Fan-Out

One request to an API gateway may call billing, profile, reporting, and audit. If all services receive the same token, one external request triggers multiple internal token transmissions.

Map the flow to identify:

- Across how many hops is the token sent?
- Which services need subject, tenant, or delegation context?
- Do some services only need their own service identity?
- Can downstream calls use tokens with narrower audience and scope?
- Can required information be passed via an authenticated context rather than sending the entire token?

Token exchange can issue a new downstream token with narrower audience and scope. The new token is not necessarily smaller, but it avoids sending overly broad credentials to services that do not need them. If only internal context is needed, use an authenticated transport mechanism that prevents callers from spoofing context.

## 6. Does HTTP Header Compression Solve Large Tokens?

HTTP/2 uses HPACK and HTTP/3 uses QPACK to compress header representations. Repeated header names and some values can be encoded more efficiently. However, do not rely on header compression to ignore JWT size budgets.

Reasons:

- Authorization is sensitive data; implementations should use never-indexed/sensitive flags to avoid inserting the value into the dynamic table.
- Bearer tokens typically have high entropy due to Base64url payloads and signatures; token contents do not compress well.
- Proxies or services may decompress headers before enforcing header-list limits.
- Header-list limits are typically evaluated on decoded representations or per implementation rules; wire bytes cannot be the sole budget.
- A request may traverse HTTP/1.1 on one hop and HTTP/2 or HTTP/3 on another.
- Header compression does not remove the token from memory, logs, or endpoint requests.

Mark `Authorization` as sensitive/never-indexed as supported by your stack and keep tokens out of the dynamic table. This is a header-compression defense; it does not replace TLS, size limits, or token protection.

Do not enable custom compression on JWTs to save bandwidth without analyzing side-channel risks and compatibility. JWE `zip` is a separate feature that can introduce decompression bomb risks and is not a default fix for large tokens.

## 7. Infrastructure Limits to Verify

### 7.1. Total Headers vs. Individual Header Fields

Distinguish between:

- Per-field length limit for `Authorization`.
- Total request headers size limit.
- Maximum header field count.
- Cookie header limit.
- Header list limit in HTTP/2 or HTTP/3.
- Specific gateway, WAF, or service mesh limits.

An `Authorization` header that fits its individual field limit can still push total headers over the limit when combined with `Cookie`, `User-Agent`, tracing headers, and other metadata.

### 7.2. Status Codes You May Encounter

| HTTP Code | Common Meaning | Related Scenario |
| --- | --- | --- |
| 400 Bad Request | Invalid request | Gateways may return this for malformed headers or tokens |
| 413 Content Too Large | Request content exceeds limit | Usually relates to request body; some gateways use it per custom policy |
| 414 URI Too Long | URI exceeds limit | Can occur when credentials are mistakenly placed in the URL |
| 431 Request Header Fields Too Large | Header field or total headers too large | Standard status when request headers exceed limits |

Not all proxies return the same error code. Some close the connection or return proprietary codes. Document actual behavior at each layer and normalize errors at the gateway where appropriate.

### 7.3. Request Path

A production request may pass through:

```mermaid
flowchart LR
    C[Browser / Mobile Client] --> CDN
    CDN --> WAF
    WAF --> LB[Load Balancer]
    LB --> G[API Gateway / Ingress]
    G --> M[Service Mesh]
    M --> A[Application Service]
    A --> D[Downstream Service]
```

Each component can have different limits. Checking only at the application service is too late if the WAF or ingress has already rejected the request.

Tabulate limits hop by hop and identify the effective limit as the lowest applicable limit for the request. When modifying configuration, verify both inbound requests and outbound responses, as large `Set-Cookie` or response headers can also hit limits.

### 7.4. Different Protocols and Environments

Test at least the real paths in use:

- HTTP/1.1.
- HTTP/2.
- HTTP/3 if supported.
- gRPC metadata.
- WebSocket handshake.
- Mobile networks through CDN/WAF.
- Browsers through reverse proxies.
- Service-to-service via service mesh.
- Batch/workers if credentials are passed in messages.

Do not assume a localhost test represents every protocol or the full production path.

## 8. Designing a Token Size Budget

### 8.1. Setting Budgets for Issued Tokens

The issuer should measure token size after serialization. You can define:

- Target size for typical tokens.
- Hard maximum limit.
- Warning threshold when tokens grow abnormally.
- Separate limits per token type/profile.
- Separate limits for JWS Compact, JWE, or nested JWTs if they coexist.

For example, a standard access token may have a smaller budget than a service-exchange token or one carrying specialized metadata. Do not raise a single high threshold for all tokens just to accommodate one rare case.

If a token exceeds budget at the issuer, reject issuance or revise the claim structure per policy. Do not silently truncate important claims, as that can alter authorization semantics.

### 8.2. Budgets at Verifiers and Gateways

Verifiers must have limits matching or exceeding the agreed valid issuance size, while remaining within infrastructure limits.

- Check token byte length before Base64url decoding and JSON parsing.
- Check segment count and segment lengths.
- Do not let a gateway accept a larger token only for downstream services to reject it.
- Reserve headroom for other headers.
- Reject explicitly; never truncate tokens.
- Synchronize configuration across environments and service versions.

Do not lower limits below currently valid issued tokens without a migration plan. When reducing limits, measure tokens in circulation and wait for old tokens to expire or follow a transition procedure.

### 8.3. Illustrative Policy Example

```yaml
jwt_transport:
  max_compact_token_bytes: 8192
  target_access_token_bytes: 2048
  max_authorization_field_bytes: 12288
  max_request_header_list_bytes: 32768
  reject_oversized_token_before_decode: true
  log_token_value: false
  measure_serialized_size_at_issuer: true
  warn_when_token_exceeds_target: true
```

These numbers are solely examples illustrating policy representation, not standard limits for JWT, HTTP, or browsers. Production values must be derived from actual limits of CDNs, WAFs, proxies, gateways, servers, clients, and downstream services.

The Authorization field limit must include the `Bearer ` prefix and associated header bytes as measured by the implementation. The total header list must leave room for `Cookie` and other headers.

## 9. Reducing JWT Size Through Sound Claims Design

### 9.1. Keep Only Necessary Claims

Every claim enlarges the payload, the Base64url segment, and the data resent on requests. Keep only the information needed to verify the token and make authorization decisions at the resource server.

An access token might only need fields such as:

```json
{
  "iss": "https://identity.example",
  "sub": "user-42",
  "aud": "orders-api",
  "iat": 1794859200,
  "exp": 1794860100,
  "jti": "at-7d91c2",
  "scope": "order:read order:create"
}
```

This is solely a minimal example for a specific profile; required claims depend on protocol and policy. Do not strip `iss`, `aud`, lifetime claims, or required claims just to shrink size.

### 9.2. Avoid Embedding Frequently Changing Data

Avoid placing in access tokens:

- Complete user profiles.
- Lists of thousands of groups or permissions.
- Lists of resource IDs accessible to the user.
- UI settings or preferences.
- Transaction history.
- Personal data unnecessary for authorization.
- Duplicates of data already available from another API.

Data that changes after issuance leaves stale claims in the token until expiration. For large or rapidly changing data, use an API/policy service or permission-checked reference.

### 9.3. Reduce Duplication in Claims

Several size-reduction practices help without obscuring semantics:

- Avoid repeating the same information under multiple claim aliases.
- Do not include both a detailed role list and an expanded derived permission list if the verifier only needs one.
- Use a structured scope string rather than deeply nested objects when the profile permits.
- Narrow `aud` to the exact service meant to receive the token.
- Avoid repeating client or tenant metadata across multiple structures unnecessarily.

Do not abbreviate claim names to cryptic letters just to save a few bytes if it harms maintainability or risks collisions. If using compact custom claims, maintain a clear schema and versioning.

### 9.4. Do Not Use JWT as a Database or Session Profile

JWTs suit carrying moderately sized claims with a bounded lifecycle. If a token holds every permission, group, tenant, and profile attribute, the system is using the token as a data replica.

Move large data to:

- Permission-checked lookup APIs.
- Policy/authorization services.
- Server-side sessions.
- Reference or opaque tokens with introspection.
- Token exchange to issue narrowly scoped credentials per service.

These alternatives involve trade-offs in latency, availability, and server-side state. The goal is choosing the right data-transport model, not mechanically converting every system to opaque tokens.

## 10. Choosing Between JWT and Opaque/Reference Tokens

| Criterion | Self-Contained JWT | Opaque/Reference Token |
| --- | --- | --- |
| Per-request size | Depends on claims, signature/encryption; can be large | Usually a shorter random reference string |
| Verification | Can verify offline with keys | Usually requires introspection or lookup |
| Immediate revocation | Requires denylist/version/introspection or short TTL | Centralized state lookup available |
| Network dependency at verify | Can be lower | Usually higher with online introspection |
| Information inside token | Claims readable if JWS; JWE can encrypt | Contains no self-describing claims |
| Caching and availability | Easy local verification once keys are cached | Requires lookup caching/fallback design |
| Best fit | Moderate claims, multiple verifiers, distributed verification | Small token needed, centralized state/revocation, large or volatile claims |

Opaque tokens are not automatically more secure. They reduce size and hide contents, but the introspection endpoint becomes critical for latency, availability, authorization, and security.

An architecture may use JWTs for certain access tokens and opaque tokens for flows needing centralized revocation. The choice must reflect concrete requirements.

## 11. Optimizing Inter-Service Token Passing

In microservices, avoid forwarding a single broad-audience token through every service.

Principles:

- Forward tokens only to services specified in `aud`.
- Use token exchange or delegation when a downstream audience token is needed.
- Narrow scopes to the downstream task.
- Never forward refresh tokens to resource servers.
- Do not put bearer tokens into message queues or event payloads if the consumer does not genuinely need them.
- If a message needs identity context, use service identity, a short-lived delegation token, or an authenticated message bound to context per policy.
- Never create an unauthenticated custom `X-User-ID` or `X-Tenant-ID` header and treat it as a JWT replacement.
- Measure total bytes across all hops, not just edge request size.

A service needing only actor and tenant for auditing may not need the user's full access token. You can pass minimal signed context or transmit over an authenticated service-to-service channel with explicit rules on origin and scope.

## 12. Measuring Size and Performance Impact

### 12.1. Measuring Serialized Tokens

At the issuer, measure the actual token produced by the library:

```text
token = serializeJwt(claims, signingKey)

tokenBytes = byteLengthAscii(token)

if tokenBytes > configuredHardMaximum:
    rejectIssuance()

recordMetric(
    name = "jwt.serialized_size_bytes",
    value = tokenBytes,
    labels = {
        token_profile: "access",
        issuer: "identity-service",
        algorithm: "ES256"
    }
)
```

Do not log tokens into metrics or logs. Record only byte counts and bounded-cardinality labels such as profile, issuer, or algorithm.

### 12.2. Measuring at Verifiers and Gateways

Metrics to track:

- Token size distribution: p50, p90, p95, p99, and maximum.
- `Authorization` field size and total request headers size.
- Rate of requests rejected for oversized headers.
- Rates of 400, 413, 414, and 431 per hop.
- Count of reset requests or gateway upstream errors.
- Time spent parsing, verifying, and validating claims.
- CPU and memory impact as token size grows.
- Request bandwidth per endpoint, client, and service hop.
- Rate of tokens exceeding target budget at the issuer.

Avoid using tokens, `sub`, or user IDs as metric labels, as that causes high cardinality and leaks information. Use a request ID in restricted-access traces when investigating.

### 12.3. Measuring End-to-End

A token may pass ingress limits while still straining downstream hops. Therefore, benchmarks must measure the full path:

1. Client sends requests with the smallest valid token size.
2. Repeat with tokens at target size.
3. Repeat near the hard maximum.
4. Route through the full CDN/WAF/proxy/gateway/service mesh.
5. Record bytes, latency, throughput, CPU, memory, and errors.
6. Repeat with realistic internal fan-out.
7. Compare HTTP/1.1, HTTP/2, HTTP/3, or gRPC as supported.

Do not benchmark solely the verify function in an isolated process. A library may verify quickly while proxies still reject the request before it ever reaches the library.

## 13. Testing Size Limits and Compatibility

### 13.1. Boundary Tests

For a maximum limit of N bytes, test:

| Input Size | Expected Result |
| --- | --- |
| N - 1 bytes | Accepted if token is valid and other limits pass |
| N bytes | Accepted if policy defines limit as inclusive |
| N + 1 bytes | Rejected prior to expensive decode/parse |
| Authorization field within limit, total headers exceed | Rejected per total-header limit |
| Token valid locally, exceeds proxy limit | Test catches failure at the exact hop |
| Total cookies too large | Client/proxy/server handles per documented limits |
| URL with token or overly long query | Rejected, and verify token is not leaked in logs |

Measure in bytes, not Unicode character counts of pre-encoded JSON claims. For Compact JWTs, the token is ASCII so character count matches byte count.

### 13.2. Transport Matrix Testing

- HTTP/1.1 through reverse proxy.
- HTTP/2 through ingress or gateway.
- HTTP/3 if applicable.
- Browser sending Cookies.
- Mobile client sending Authorization.
- gRPC metadata.
- WebSocket handshake.
- Service-to-service with forwarding or token exchange.
- Response with large `Set-Cookie` if the flow uses cookies.

### 13.3. Performance Testing

Use tokens across multiple sizes and concurrency levels. Compare:

- Throughput in requests/second.
- p50/p95/p99 latency.
- CPU time for parsing and verification.
- Memory allocation and garbage collection where applicable.
- Request bytes and network throughput.
- Number of requests rejected at proxy/gateway.
- Number of times tokens are forwarded across services.

Generate test tokens with synthetic keys and dummy claims; never use production tokens or real personal data in benchmarks.

## 14. Error Handling and Logging

When a token exceeds limits:

- Reject before Base64url decoding or JSON parsing whenever possible.
- Never truncate a token and continue verification.
- Never silently drop some claims to fit a token within limits.
- Never retry a request with a truncated or stale token.
- Return an error appropriate to the rejecting layer; `431` may fit oversized request headers.
- Do not expose stack traces, token segments, or parser internals to clients.
- Do not write raw tokens to access logs, debug logs, traces, or error reports.
- Log request ID, hop, violated limit, and observed byte count.

If the issuer creates a token exceeding the hard maximum, record the root cause at the issuer and fix claims/schema. Do not force clients to trim token strings or alter payloads.

## 15. Example Policy and Size Control Workflow

An operational workflow can include:

```text
1. Define token profiles:
   - API access token
   - service-to-service token
   - ID Token
   - JWE or nested JWT if applicable

2. Set target and hard maximum for each profile.

3. Measure serialized tokens at the issuer:
   - token bytes
   - header bytes
   - payload bytes
   - signature/encrypted-key/tag overhead

4. Compare against effective limits of:
   - CDN/WAF
   - reverse proxy/load balancer
   - API gateway/ingress
   - HTTP server/service mesh
   - downstream services

5. Reserve headroom for Cookies and other headers.

6. Test boundaries and the transport matrix.

7. Track percentiles and alert when token size grows.

8. When over budget:
   - review claims
   - drop redundant data
   - use reference/introspection if appropriate
   - issue narrow audience/scope tokens for downstream
   - never weaken cryptographic algorithms just to save bytes
```

When evolving claim schemas, maintain backward compatibility while old tokens remain valid. Verifiers may need to accept both old and new schema versions during a migration window without relaxing authorization checks.

## 16. Token Size and Infrastructure Limits Checklist

- [ ] Token size measured after serialization, not estimated from JSON claims.
- [ ] Accounted for Base64url expansion, header, signature, encrypted key, IV, and tag.
- [ ] Distinguished JWS, JWE, nested JWT, and JSON Serialization.
- [ ] Target size and hard maximum defined for each token profile.
- [ ] Issuer refuses to issue tokens exceeding the hard maximum.
- [ ] Verifier checks length prior to decode/parse.
- [ ] Explicit limits set for `Authorization` field and total request headers.
- [ ] Verified limits of CDN, WAF, proxy, load balancer, ingress, gateway, and services.
- [ ] Cookies have a separate budget and large JWTs are not sent to endpoints that do not need them.
- [ ] Bearer tokens are never sent in URLs/query strings.
- [ ] Tested gRPC metadata, WebSocket, and all used HTTP versions.
- [ ] Not relying on HPACK/QPACK to bypass token size limits.
- [ ] `Authorization` marked sensitive/never-indexed where supported by the stack.
- [ ] Claims minimized; no embedded profiles, ACLs, or large business datasets.
- [ ] Considered opaque/reference tokens or introspection where appropriate.
- [ ] Downstream receives only tokens with the required audience and scope.
- [ ] Tracking p50/p95/p99/max metrics for token size and header size.
- [ ] Boundary tests for N-1, N, N+1 and end-to-end tests across all hops in place.
- [ ] Logs/traces contain no raw JWTs or sensitive claims.
- [ ] Migration plan prepared when tightening limits or changing claim schemas.

**Conclusion:** JWT size directly affects header budgets, bandwidth, cross-service transmissions, memory, and parse/verify costs. JWS grows due to Base64url, claims, and signatures; JWE adds encrypted keys, IVs, ciphertext, and authentication tags; nested JWTs compound each layer's overhead. Measure serialized tokens, enforce targets and hard maximums at the issuer, align limits across every proxy/gateway/server, minimize claims, and test end-to-end. HTTP header compression can trim framing overhead but does not replace budgets, especially for sensitive Authorization headers. When claims are large or change frequently, evaluate reference tokens/introspection and token exchange according to your system's trade-offs.

### Standards References

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516)
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7541 — HPACK: Header Compression for HTTP/2](https://www.rfc-editor.org/rfc/rfc7541)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 9204 — QPACK: Field Compression for HTTP/3](https://www.rfc-editor.org/rfc/rfc9204)
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265)
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
