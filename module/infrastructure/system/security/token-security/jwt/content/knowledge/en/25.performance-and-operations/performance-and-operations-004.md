# Length Limits, Request Rate Limits, and Verification Attempt Limits

A JWT can be validly signed yet still become a source of overload if the verifier must parse an oversized token, process deeply nested JSON, try multiple keys, call JWKS repeatedly, or perform too many cryptographic verifications per request. Conversely, limits that are too low or applied inconsistently across load balancers, gateways, and resource servers can cause valid tokens to be rejected, produce hard-to-diagnose failures, and yield inconsistent security behavior across layers.

This article belongs to the **Performance and Operations** chapter of the **Security - JSON Web Token (JWT)** module. The content applies to any JWT verification system, independent of programming language, runtime, and framework.

## 1. Objectives and Design Principles

After completing this lesson, the reader can:

1. Define size limits for HTTP requests, JWT compact serialization, individual segments, and decoded data.
2. Bound the complexity of headers, claims, JSON parsers, and nested tokens.
3. Design rate limits, concurrency limits, and work budgets for verification requests.
4. Cap candidate keys, signature verification attempts, and JWKS refreshes.
5. Prevent CPU, memory, I/O, and network exhaustion caused by malicious tokens or requests.
6. Coordinate limits across proxies, gateways, authorization servers, and resource servers.
7. Measure, load-test, and tune limits based on measured system capacity.

**Core principle:** limits must be enforced before performing resource-intensive work, must be consistent across the entire request path, and must derive from the token profile and measured system capacity. There is no universal byte count, requests-per-second, or timeout value applicable to every JWT deployment.

## 2. Why Does JWT Need Resource Limits?

JWTs are commonly sent on every API request. A single request can trigger multiple operations:

- Receiving and buffering HTTP headers.
- Parsing compact serialization and Base64url-decoding segments.
- Parsing JSON headers and claims.
- Looking up keys in JWKS/cache/database/KMS.
- Verifying signatures or decrypting JWEs.
- Validating claims, scopes, tenants, and authorization policies.
- Recording logs, metrics, traces, and audit events.

Attackers can exploit each step via oversized tokens, complex JSON, random key IDs, CPU-heavy algorithms, or high request rates. Even an invalid token can consume resources before rejection.

### 2.1. Three Types of Limits to Coordinate

| Limit Category | Controls | Examples |
| --- | --- | --- |
| **Size limit** | Size of inputs and intermediate data | Request headers, JWT bytes, decoded payload, JSON depth |
| **Rate limit** | Request count over a time window | Requests/second per IP, client, tenant, or route |
| **Work/attempt limit** | Maximum work per request | Candidate keys, tried signatures, JWKS refreshes, nested depth |

Rate limits do not replace size limits. Even one request per second can exhaust memory if each token is huge. Likewise, small tokens can still cause CPU exhaustion if the verifier tries many algorithms or keys.

## 3. Defining Processing Boundaries and Enforcement Order

Effective limits must sit at the right layer:

1. **Network/load balancer:** limits connections, total request headers, body, timeouts, and connection rates.
2. **HTTP server/API gateway:** limits header fields, header count, request rates, concurrency, and routes.
3. **JWT admission/parser:** limits total bytes, segment count, decoded size, JSON depth, and structure.
4. **Key resolver:** limits candidate keys, cache lookups, database queries, and JWKS refreshes.
5. **Crypto verifier/decryptor:** limits algorithms, key strengths, verification attempts, and processing time.
6. **Authorization/business layer:** limits permissions, tenants, queries, and side effects.

Do not wait until after parsing the entire payload to check size. Do not wait until after trying many keys to apply attempt limits. Cheap, safe checks should execute before expensive work.

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["Ingress size, timeout, connection limits"]
    B --> C["Rate and concurrency admission"]
    C --> D["JWT byte and segment limits"]
    D --> E["Bounded Base64url and JSON parsing"]
    E --> F["Trusted issuer and bounded key lookup"]
    F --> G["Allowlisted algorithm and bounded crypto work"]
    G --> H["Claims and token-profile validation"]
    H --> I["Authorization and business operation"]
    B --> X["Reject / shed load"]
    C --> X
    D --> X
    E --> X
    F --> X
    G --> X
    H --> X
~~~

Steps must fail closed when a token exceeds profile limits. Requests rejected at admission or parsing must not trigger business side effects.

## 4. HTTP Request Size Limits

JWTs typically reside in the HTTP `Authorization` header, a cookie, or another application-defined location. HTTP-layer limits can block requests before the JWT parser is invoked.

Sizes to manage:

- Total request headers size.
- Individual header field sizes, especially `Authorization` and `Cookie`.
- Number of header fields.
- Request body size if tokens are sent in the body per a specific protocol.
- URL/query size if any endpoint accepts tokens via URL.

HTTP/2 and HTTP/3 feature header compression, but application limits generally need to be measured on decompressed header values before processing. Do not treat header compression as protection against oversized headers.

### 4.1. Choosing Where to Enforce Limits

If a load balancer permits larger headers than the gateway, and the gateway permits larger headers than the backend, a request can traverse several layers before being rejected deeper inside. Conversely, if outer layers reject much earlier than backend policy, clients may observe inconsistent errors depending on the route.

Designs should:

- Define a centrally governed limit profile.
- Synchronize configuration across ingress, gateway, and services.
- Let outer layers reject early with limits compatible with inner layers.
- Reserve headroom for legitimate headers such as tracing, correlation, and cookies.
- Test realistically after TLS termination and through all proxies.

### 4.2. HTTP Statuses and Error Responses

You may use:

- **413 Content Too Large** when request content/body exceeds applicable limits.
- **431 Request Header Fields Too Large** when request headers or a header field is too large.
- **400 Bad Request** when the token/header violates endpoint format contracts.
- **429 Too Many Requests** when rate limits trigger.
- **503 Service Unavailable** when the system proactively sheds load due to temporary overload.

Do not expose internal limits, key store paths, or parser internals in responses. Clients should receive actionable errors and a correlation ID to assist investigation.

## 5. JWT Compact Serialization Size Limits

For compact JWS, a token has three segments separated by two dots. For compact JWE, a token has five segments separated by four dots. If an endpoint supports only one serialization format, verify the exact segment count before deep parsing.

Limits to define individually:

| Component | Why Limit It |
| --- | --- |
| Total token bytes | Block oversized input before copying, decoding, or parsing |
| Protected header segment | Headers should be small; restrict abnormal metadata and JSON |
| Payload segment | Large claims increase memory and parser cost |
| Signature segment | Bound by supported algorithms and key sizes |
| JWE encrypted-key/IV/tag | Prevent incorrectly sized segments or excess data |
| Decoded header/payload | Base64url text size differs from decoded byte size |

JWT compact serialization uses ASCII characters across Base64url segments and separators. Measure size in bytes at HTTP and token-parser boundaries rather than relying on Unicode character counts decoded elsewhere.

### 5.1. No Universal JWT Limit Exists

JWT/JOSE RFCs define structure and algorithms without specifying a single size limit for every deployment. Limits must consider:

- Required and genuinely needed custom claims.
- Number of roles/scopes/groups.
- Size of keys/certificates or header metadata.
- Limits of proxies, servers, SDKs, and clients.
- Parse/verify cost and memory budget.
- Compatibility with token-consuming systems.

For instance, an API may cap compact tokens at a few kilobytes, whereas a token profile carrying certificate chains or specialized data may differ. All figures must be measured and tested end-to-end.

### 5.2. Measure Before Decoding

Safe sequence:

1. Check total token bytes.
2. Check segment count and each segment's length.
3. Compute expected decoded size limit before allocating large buffers.
4. Base64url-decode using a bounded parser.
5. Check decoded byte size.
6. Only then parse JSON with depth/member limits.

Never decode an unbounded payload into memory only to check afterward that it was too large.

## 6. JSON and Claims Structural Limits

Even a small payload can contain structures that consume excessive resources or create parser discrepancies:

- Deeply nested JSON.
- Objects with huge numbers of members.
- Arrays with too many elements.
- Very long strings.
- Numbers with extreme representations or exceeding implementation types.
- Duplicate member names.
- Unicode escapes or invalid UTF-8 handled inconsistently across parsers.

Set limits on:

| Component | Recommended Policy |
| --- | --- |
| JSON nesting depth | Maximum supported depth |
| Object members | Max members per object or entire document |
| Array elements | Max element count |
| String length | Max claim string length per profile |
| Numeric claims | Accepted numeric range and data type |
| Duplicate names | Reject or enforce a single consistent rule |
| Total decoded bytes | Cap decoded payload/header bytes |

Not every claim needs to allow arbitrary JSON types. For example, `iss`, `sub`, `jti`, `typ`, and `kid` typically require strings; `exp`, `iat`, and `nbf` require `NumericDate` per profile. Validate types and lengths against the schema/token profile after bounded parsing.

## 7. Limiting Claim Count and Individual Claim Size

JWT is not a store for entire user profiles or large business datasets. More claims make tokens larger, requests heavier, and expose data to more services.

Design guidelines:

- Include only claims needed for the specific audience and purpose.
- Use concise scopes/roles; avoid embedding entire permission graphs.
- Do not embed lists of thousands of resource IDs in access tokens.
- Govern custom claims by schema and owner.
- Avoid duplicating the same data across multiple claims.
- Use APIs or datastores to fetch large datasets rather than embedding them in tokens.
- Version claim schema changes.

If a token exceeds limits due to claim bloat, fix the token profile or data-retrieval pattern. Raising limits endlessly merely shifts cost onto every request and every service receiving the token.

## 8. Limiting JWE, Nested JWTs, and Decompression

JWE adds encrypted key, IV, ciphertext, and authentication tag. Token size can grow considerably over plaintext, especially with key wrapping or multiple recipients in JSON serialization.

If supporting JWE, bound:

- Total compact JWE bytes.
- Individual segment sizes.
- Recipient/key management operations per profile.
- Plaintext bytes after authenticated decryption.
- Nested JWT layer count and total decrypted size.
- Maximum decryption/key-unwrap operations.

### 8.1. Nested Token Depth

Do not parse recursively without bounds when one token wraps another. Set a maximum nesting depth per profile. If an endpoint accepts only a specific structure, reject deeper nesting.

### 8.2. Compression and Decompression Bombs

JWE may use the `zip` compression header parameter in certain profiles/implementations. Compression shrinks wire size, but decompressed data can be vastly larger.

Unless there is a clear requirement, avoid enabling compression. If supported:

- Permit only compression algorithms defined by the profile.
- Verify JWE integrity/authentication before decompressing plaintext.
- Cap decompressed bytes and expansion ratio.
- Limit decompressor CPU/time.
- Reject output exceeding thresholds before passing it to the JSON parser or business logic.

Never let a small wire token expand into a massive in-memory payload.

## 9. Rate Limiting JWT Verification Requests

Rate limiting bounds how many requests can enter a route or resource group over a time interval. With JWTs, separate pre-authentication and post-authentication rate limits.

### 9.1. Pre-Authentication Rate Limits

Before verifying a token, never trust `sub`, `client_id`, `tenant`, or `role` taken from an unverified JWT. Use network/ingress-layer signals instead:

- IP or network prefix, where architecture allows and NAT is accounted for.
- Connection identity authenticated at an earlier layer.
- Independent API key/client identifier if present alongside JWT.
- Route, method, and request type.
- Global service budget.

Never use unverified claims to grant higher quotas or bypass rate limits.

### 9.2. Post-Authentication Rate Limits

After verifying the JWT and profile, enforce quotas by:

- Verified issuer/client identity.
- `(iss, sub)` pair if per-user quotas are needed.
- Verified tenant mapped from trusted claims.
- Scope/operation class or API group.
- Business cost and sensitivity.

Never use `sub` alone as a global key when multiple issuers exist.

### 9.3. Multi-Layered Rate Limiting

A practical design may combine:

1. Global rate limit to protect the entire service.
2. Per-route limit to protect expensive endpoints.
3. Per-client/tenant limit for fair allocation.
4. Per-user limit for operations needing per-account control.
5. Verification-specific limit to protect crypto CPU and key resolvers.

Do not rely solely on IP rate limiting, since legitimate users share NATs while attackers distribute across IPs. Combine multiple dimensions and tune for your threat model.

## 10. Rate Limiting and Concurrency Limiting Algorithms

Common mechanisms:

| Mechanism | Characteristics | Best Fit |
| --- | --- | --- |
| Fixed window | Simple, counts per fixed interval | Easy quotas, tolerates boundary bursts |
| Sliding window | Smooths bursts across window boundaries | More accurate quota enforcement |
| Token bucket | Allows bounded bursts, maintains average rate | APIs with fluctuating traffic |
| Leaky bucket | Smooths output processing rate | Downstreams needing steady pace |
| Concurrency limit | Caps simultaneous in-flight requests | CPU/memory-heavy work |
| Work budget | Caps total estimated cost | Requests with heterogeneous costs |

Rate limits and concurrency limits solve different problems. A system can receive requests at a moderate rate yet hold each request long enough for in-flight tasks to grow unboundedly. Conversely, fast requests can have high rates with low concurrency.

### 10.1. Token Bucket

A token bucket has a maximum capacity and refills over time. Each request consumes one or more tokens based on cost:

~~~text
bucket = min(capacity, bucket + elapsed_time * refill_rate)

if bucket >= request_cost:
    bucket = bucket - request_cost
    allow()
else:
    reject_with_429()
~~~

A signature-verification request may carry a different cost than a health check. Do not treat every request as equal unit cost when operations differ substantially in weight.

### 10.2. Concurrency and Bulkheads

Cap concurrent crypto verifications to match the CPU budget. Isolate pools or semaphores for:

- JWT signature verification.
- JWE decryption/key unwrapping.
- JWKS network refreshes.
- Database/key registry lookups.

Bulkheads prevent an overloaded task group from starving remaining workloads. When capacity is exhausted, reject or shed load fast rather than queueing unboundedly.

## 11. Limiting Signature Verification Attempts

A verifier must not try multiple keys, issuers, or algorithms until one happens to succeed. Iterating candidates increases CPU cost and risks key confusion.

Recommended policy:

- Select the issuer/key set from managed trust configuration.
- Allow only algorithms in the token profile's allowlist.
- Use key ID for exact lookup in the proper key set.
- Filter keys by compatible key type, curve, algorithm, `use`, and `key_ops`.
- Accept only a single candidate key.
- Cap JWKS refreshes when a key ID is missing.
- Never fall back to another issuer, key, or algorithm.

If a profile allows tokens without key IDs, define key selection via trusted metadata and cap candidate counts. If multiple indistinguishable candidates remain, reject the token rather than trying the whole key set.

### 11.1. Every Request Needs a Clear Verification Budget

For simple compact JWS profiles, the target is typically one candidate key and one signature verification. Profiles supporting multiple signatures or recipients must enforce explicit bounds and check them before executing each crypto operation.

Do not confuse request retries with internal verification attempts. A request retried across multiple layers can repeat the entire parse, key lookup, and verification cost; control retries across clients, gateways, and services.

## 12. Limiting Algorithms and Key Sizes

Algorithms and key sizes directly impact CPU, memory, and latency:

- RSA verification cost depends on modulus size and provider.
- ECDSA/EdDSA have different key/curve profiles and costs.
- HMAC is typically faster but requires protecting shared secrets and constant-time comparison.
- JWE key management and content decryption incur distinct costs.

Controls:

- Allowlist algorithms per issuer and token profile.
- Support only key sizes/curves meeting security policy.
- Never let tokens pick algorithms outside the allowlist.
- Reject incompatible key types/curves before invoking the crypto provider.
- Measure CPU/latency by algorithm and key size on production-like hardware.
- Avoid falling back to weak algorithms or trying multiple algorithms.

Never pick an algorithm purely because it won a microbenchmark. Security strength, interoperability, key lifecycle, and threat model remain primary criteria.

## 13. Limiting JWKS Refreshes and Key Lookups

A common attack sends many tokens with random key IDs to force verifiers into continuous JWKS fetches, database queries, or key service calls. If each unknown-key request triggers a network fetch, the attacker's cost is amplified system-wide.

Key resolver design:

- JWKS URIs must come from managed issuer/trust configuration.
- Never fetch URLs provided arbitrarily in JWT headers.
- Refresh only when lookup in the proper issuer/key set fails and policy allows.
- Use single-flight so concurrent requests wait on a single refresh.
- Apply cooldowns per issuer/key set, not per random key ID.
- Bound timeouts, response bytes, JWK count, and redirect count.
- Validate TLS, issuer metadata, JSON structure, and key metadata before updating caches.
- If refresh fails, never use arbitrary keys or try keys from another issuer.

### 13.1. Unknown Keys Must Not Trigger Fetch Storms

For example, a burst of requests with thousands of distinct key IDs must not trigger thousands of JWKS fetches. Refreshes should coalesce per trusted issuer profile. Once a refresh succeeds, waiting requests can re-lookup inside the newly updated key set.

Negative caches can briefly remember nonexistent key IDs, but must bound TTL and cardinality so attackers cannot allocate unbounded entries. When the key set updates cleanly, related negative entries must be refreshed or expired per policy.

### 13.2. Bounding JWKS Responses

JWT requests are not the only inputs needing bounds. Upstream JWKS responses are also external data:

- Cap response body bytes.
- Cap number of JWKs.
- Cap `kid` length and individual key size.
- Reject malformed JSON, duplicate members, or profile-invalid key metadata.
- Bound DNS, connect, TLS, and response timeouts.
- Disallow redirects to hosts or networks outside trust policy.

An oversized JWKS can inflate memory, parse time, and key-selection cost for every subsequent request.

## 14. Timeouts, Retries, and Backoff

Retries improve reliability against transient network errors, but unbounded retries amplify load when a dependency degrades.

Distinguish cases:

- **Invalid signature:** do not retry verification; identical input and key will continue failing.
- **Missing key ID:** may refresh trusted JWKS once per cooldown and re-lookup.
- **JWKS timeout or network error:** bounded retries with exponential backoff and jitter, within the request's time budget.
- **Transient database/key-service error:** use circuit breakers and timeouts; never hold requests indefinitely.
- **Rate-limited request:** clients honor `Retry-After` if present alongside backoff.
- **Expired token or invalid claims:** do not retry as an infrastructure error.

Set individual timeouts per dependency and an overall deadline for the request. Total retry wait time must fit within the remaining request deadline.

### 14.1. Exponential Backoff with Jitter

Conceptual model:

~~~text
delay = min(max_delay, base_delay * 2^attempt)
wait = random(0, delay)
~~~

Jitter prevents clients from retrying simultaneously in lockstep after an outage. Retry counts must be bounded; once exhausted, return an appropriate transient error allowing the caller to retry later.

Do not automatically retry POST or non-idempotent business operations without an idempotency strategy. Retrying JWT verification and retrying business operations are distinct concerns.

## 15. Caching Keys, Cache Lifetimes, and Verification Results

Caching reduces key lookups and repeated work, but improperly scoped caching can cause verifiers to select wrong keys or keep trusting revoked keys.

### 15.1. Public Key Caching

Cache keys should include trust context, for example:

~~~text
environment + issuer_profile + jwks_set + kid
~~~

Never cache solely by key ID since two issuers can share the same string. Cache entries must retain enough metadata to validate algorithm, key type, key purpose, and update timestamp.

### 15.2. Cache Lifetime

- Respect the JWKS endpoint's cache policy within upper bounds set by the verifier.
- Enforce an upper bound so stale keys are not held indefinitely.
- Refresh when unknown keys appear per policy.
- Provide invalidation when issuers/keys are revoked or during incidents.
- Do not retain stale keys indefinitely just because the JWKS endpoint is down.
- If supporting bounded `stale-if-error`, explicitly define maximum duration and accepted risk.

### 15.3. Caching Verification Results

Caching verification results can reduce CPU usage but requires special care. If used:

- Cache keys must derive from a hash of the entire compact token or an appropriate collision-resistant identifier.
- Bind results to issuer profile, audience, algorithm policy, and validation context.
- Cache TTL must not exceed the token's remaining valid lifetime.
- Account for revocation, denylists, session versions, and policy changes.
- Never reuse a result verified for one audience on another audience.
- Never use caching to bypass sender-constraining proofs or request-specific checks like DPoP.

In many systems, caching public keys and JWKS suffices; verification-result caching should only be added when benchmarks prove clear benefit and policy invariants can be preserved.

## 16. Concurrency and Queue Limits

Rate limits control arrival rate; concurrency limits control in-flight work. When verifiers use worker pools or async task queues, cap:

- Queued requests waiting.
- Requests actively parsing/verifying.
- Concurrent crypto operations.
- In-flight JWKS fetches.
- Waiting database/key-service calls.
- Maximum queue wait time per request.

Do not use unbounded queues to absorb bursts. Long queues inflate latency, tie up memory, and cause requests to expire before processing. When queues fill, reject early or shed load gracefully.

### 16.1. Bulkheads and Prioritization

Isolate resources for workloads with distinct profiles. For example, JWKS refreshes should not starve normal API request workers. Health checks should not contend with large bursts of crypto verification.

Prioritization must derive from governed policy, never unverified roles or claims.

## 17. Admission and Verification Budget Pseudocode

General illustration:

~~~text
function handleProtectedRequest(request):
    if request.headerBytes > LIMITS.maxRequestHeaderBytes:
        reject(431)

    if not globalLimiter.allow(request.networkContext):
        reject(429)

    if not concurrencyGate.tryAcquire(request.route):
        reject(503)

    try:
        token = extractTokenFromConfiguredLocation(request)

        if byteLength(token) > LIMITS.maxCompactTokenBytes:
            reject(400)

        segments = splitCompactSerializationWithLimit(token)
        requireExpectedSegmentCount(segments, request.tokenProfile)
        requireSegmentLimits(segments, LIMITS)

        header = decodeAndParseHeaderWithLimits(segments.header)
        profile = resolveTrustedIssuerProfile(request, header)
        algorithm = requireAllowedAlgorithm(profile, header.alg)
        candidates = exactKeyLookup(profile, header.kid, algorithm)

        if candidates.isEmpty():
            refreshTrustedJwksAtMostOnce(profile)
            candidates = exactKeyLookup(profile, header.kid, algorithm)

        if candidates.count != 1:
            reject(401)

        if not cryptoBudget.tryConsume(estimatedCost(algorithm, candidates[0])):
            reject(503)

        if not verifySignature(token, candidates[0]):
            reject(401)

        claims = decodeAndParseClaimsWithLimits(segments.payload)
        validateClaimsAndTokenProfile(claims, profile)
        applyAuthenticatedRateLimit(profile, claims, request.route)
        authorizeAndExecute(request, claims)
    finally:
        concurrencyGate.release(request.route)
~~~

This pseudocode illustrates ordering and budgets, not a specific library API. Real implementations must ensure every rejection branch releases semaphores/resources, never reads unverified claims to grant privileges, and never executes business side effects prior to complete verification.

## 18. Example Limits Configuration

The example below illustrates consolidating policies into a versioned configuration. Numbers are starting baselines for testing; tune for your token profiles, HTTP stack, traffic, and system benchmarks.

~~~yaml
limits:
  http:
    max_request_header_bytes: 16384
    max_header_count: 64
    request_header_timeout_ms: 3000

  jwt:
    max_compact_token_bytes: 8192
    max_header_segment_bytes: 2048
    max_payload_segment_bytes: 6144
    max_signature_segment_bytes: 2048
    max_decoded_header_bytes: 1536
    max_decoded_payload_bytes: 4608
    max_json_depth: 16
    max_json_members: 128
    max_array_elements: 256
    max_nested_token_depth: 1

  verification:
    allowed_algorithms:
      - RS256
      - ES256
    max_candidate_keys: 1
    max_signature_verifications: 1
    max_jwe_decryptions: 1
    max_jwks_refresh_per_issuer_window: 1
    jwks_refresh_cooldown_seconds: 30
    crypto_deadline_ms: 100

  admission:
    global_requests_per_second: 500
    per_client_requests_per_second: 80
    max_inflight_verifications: 200
    max_queue_wait_ms: 20
~~~

Do not copy these values directly to production without load testing and compatibility checks. For instance, total request headers must leave headroom for legitimate headers; max token bytes must fit all issuers/clients; crypto deadlines must reflect real hardware and algorithms.

Keep policies versioned and deployed consistently at ingress, gateway, and verifiers. If different profiles require distinct limits, declare profiles explicitly rather than letting individual services invent ad-hoc thresholds.

## 19. Observing Performance and Limits

Monitor traffic, cost, and rejection outcomes:

**Size and parser**

- JWT size distribution per profile (p50, p95, p99, max).
- Rejections due to HTTP header, token bytes, segment, or JSON limits.
- Parse latency and decoded bytes.
- Share of tokens with oversized claims or abnormal schemas.

**Rate and concurrency**

- Request rate by route and client group.
- Active in-flight requests, queue depth, and queue wait.
- 429/503 rates and load-shedding counts.
- Retry and timeout rates.

**Key lookup and crypto**

- Key cache hits/misses.
- JWKS refresh counts, latency, failures, and response sizes.
- Candidate key counts and unknown-key rates.
- Signature verification counts/latency by algorithm.
- JWE decryption/key-unwrap counts/latency.
- CPU time, memory, and crypto worker saturation.

Never use raw JWTs, access tokens, arbitrary key IDs, subjects, or IPs as high-cardinality metric labels. Use token profile, algorithm, reason code, and normalized route groups. Detailed logs must be bounded, access-controlled, and credential-free.

## 20. Load Testing and Limit Testing

Testing must prove both that legitimate requests succeed and that over-limit requests are blocked before consuming significant resources.

### 20.1. Size Boundary Tests

- Token immediately below the limit.
- Token exactly at the limit.
- Token one byte over the limit.
- Header or payload segment exceeding its individual limit.
- Base64url segment decoding to a size over the limit.
- JSON depth, member count, array count, and string length at boundaries.
- JWE plaintext after decryption or decompression exceeding limits.

Document boundary semantics clearly: limits usually allow values equal to the threshold and reject strictly greater values, and must behave consistently across all layers.

### 20.2. Rate and Concurrency Tests

- Normal traffic, short bursts, and sustained overload.
- Multiple clients behind shared NAT.
- A single client exceeding quota.
- Attackers distributing requests across many sources.
- Slow crypto verification inflating in-flight counts.
- Simultaneous queue saturation and timeouts.
- Rate limiter or distributed store failures.

Measure throughput, p95/p99 latency, CPU, memory, queue depth, and rejection rates. Verify the service recovers cleanly after bursts without retaining stale queues.

### 20.3. Verification-Attempt Tests

- Valid key ID yields exactly one candidate.
- Unknown key triggers at most the configured JWKS refresh count.
- Multiple matching keys cause rejection rather than sequential trial.
- Disallowed algorithm is rejected prior to crypto.
- JWE exceeding recipient or nesting depth limits is rejected.
- Invalid signature triggers no verification retry.
- Single request never exceeds its crypto work budget.

### 20.4. Negative Side-Effect Tests

Confirm requests rejected for size/rate/verification limits do not create orders, mutate records, send emails, or execute business actions. Check logs and downstream calls for any side effect occurring prior to rejection.

## 21. Rolling Out and Changing Limits Safely

Overly tight limits can cause outages; overly loose limits fail to protect the system. Roll out policy changes observably:

1. Collect baselines for token size, request rates, and verification latency.
2. Identify legitimate clients/profiles with the largest values and understand why.
3. Test the new policy in staging with production-like proxies and gateways.
4. Run shadow measurement or warnings when requests approach thresholds prior to enforcement where architecture permits.
5. Roll out via small groups/canary.
6. Monitor rejection rates, latency, support errors, and dependency load.
7. Maintain rollback to the previous policy version if compatibility issues emerge.
8. Notify issuers/clients when limits affect API contracts.

Never automatically raise limits after every wave of rejections. First determine whether it reflects genuine legitimate client need or an attack/claim bloat.

## 22. Handling System Overload

When verifiers or dependencies are overloaded:

- Reject new requests early once admission capacity is exhausted.
- Keep queues bounded with tight deadlines.
- Apply circuit breakers to JWKS/database/KMS during prolonged dependency errors.
- Coalesce concurrent refreshes per issuer.
- Avoid retry storms and avoid calling dependencies on every failing request.
- Prioritize keeping critical endpoints operational per operations policy.
- Return `429` when caller quota is exceeded; return `503` when the service cannot accept additional work.
- Alert on saturation and error budgets, not CPU alone.

### 22.1. Rate Limiters Dependent on Datastores

If a distributed rate-limit store fails, apply a predefined fallback policy. High-risk endpoints may fail closed; lower-sensitivity endpoints may briefly fall back to conservative local limits. Never default to fail-open across all routes, as that turns a limiter outage into an open door for DoS.

Fallbacks must be time-bounded, metered, and alerted. Upon datastore recovery, avoid resynchronizing state in ways that cause bursts or deadlocks.

## 23. Anti-Patterns to Avoid

| Anti-Pattern | Consequence | Mitigation |
| --- | --- | --- |
| Unbounded total token bytes | Memory/CPU scales with attacker input | Reject before decoding when profile limits are exceeded |
| Limiting HTTP body only, ignoring headers | Authorization/Cookie headers can grow arbitrarily | Limit total headers and individual fields |
| Parsing/decoding before size checks | Allocates memory before rejection | Pre-check byte length and decoded-size bounds |
| Embedding full profile/permissions in JWT | Large tokens and creeping claim bloat | Data minimization and strict claim schemas |
| Rate limiting solely by IP | NAT false positives and distributed bypass | Combine global, route, client, and authenticated identity |
| Using unverified `sub` as quota key | Attackers pick arbitrary quota identities | Use only network context prior to verification |
| Trying every key/algorithm until one passes | CPU exhaustion and key confusion | Allowlist, exact lookup, single candidate |
| Unknown `kid` fetches JWKS every request | Network/CPU exhaustion | Single-flight, cooldown, and negative caching |
| Unlimited retries on dependency errors | Retry storms and growing queues | Deadlines, backoff, jitter, and max attempts |
| Unbounded queues | Memory growth and runaway latency | Bounded queues, concurrency gates, and load shedding |
| Cache keyed by `kid` alone | Cross-issuer collisions | Namespace caches by trusted issuer/key set |
| Caching keys or verify results too long | Key revocations/policy changes fail to take effect | Upper TTL bounds and invalidation policies |
| Raising limits to accommodate bloated tokens | Spreads cost across every request | Fix issuer claims and profiles |
| Logging full JWTs on error | Credential leakage and log amplification | Log reason code, request ID, and safe metadata |

## 24. Limits and Operations Checklist

**Size**

- [ ] Limits enforced on total request headers and individual header fields.
- [ ] Limit enforced on total compact JWT bytes.
- [ ] Limits enforced on individual segments and decoded headers/payloads.
- [ ] JSON parser enforces depth, member, array, and string limits.
- [ ] Limits set on JWE plaintext, decompression, and nesting depth if supported.
- [ ] Limits synchronized across ingress, gateway, and resource servers.

**Rate and Concurrency**

- [ ] Global and per-route rate limits active.
- [ ] Per-client/tenant limits enforced after identity verification.
- [ ] Pre-auth limits never trust claims from unverified JWTs.
- [ ] Concurrency gate, bounded queue, and load-shedding policy active.
- [ ] Rate limiter has fallback policy and metrics when datastore fails.

**Verification Attempts**

- [ ] Algorithms restricted to an allowlist.
- [ ] Key lookup scoped to trusted issuer/key set.
- [ ] Candidate key count bounded and ambiguity rejected.
- [ ] No sequential trial across all keys or algorithms.
- [ ] JWKS refresh enforces single-flight, cooldown, timeout, and response-size limits.
- [ ] Retries enforce deadline, backoff, jitter, and maximum attempts.
- [ ] JWE recipient/decrypt and nested processing have a work budget.

**Caching and Observability**

- [ ] Cache keys include issuer/profile/key-set context.
- [ ] Cache lifetimes have an upper bound and revocation/invalidation strategy.
- [ ] Metrics track size, rate, concurrency, key lookup, crypto latency, and reject reasons.
- [ ] No logging of JWTs, secrets, or using raw tokens/subjects as metric labels.
- [ ] Alerts configured for unknown-kid floods, JWKS refresh spikes, and saturation.

**Testing and Change Management**

- [ ] Tests cover just below, at, and above every size boundary.
- [ ] Burst, sustained load, distributed traffic, and queue-full tests executed.
- [ ] Tests cover candidate key count, refresh count, and crypto budgets.
- [ ] Rejected requests produce zero business side effects.
- [ ] Canary, rollback, and versioning established for limit policies.

## 25. Reference Standards

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS structure and signature verification.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): JWE, authenticated decryption, and processing steps.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS and key selection metadata.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): JOSE algorithms and parameter requirements.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims and serialization.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): algorithm allowlists, validation, and preventing token confusion.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP statuses, request semantics, and Content Too Large.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): 429 Too Many Requests and 431 Request Header Fields Too Large.
- [OWASP API4:2023 — Unrestricted Resource Consumption](https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/): API resource limits, requests, and processing costs.
- [OWASP Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html): resource controls and DoS mitigation.

**Key takeaway:** size limits block oversized inputs; rate limits control arrival speed; concurrency and verification budgets cap in-flight work per request. Enforce limits before expensive operations, bind key lookups to trust configurations, cap JWKS refreshes/retries, measure end-to-end, and test both boundaries and overload conditions.
