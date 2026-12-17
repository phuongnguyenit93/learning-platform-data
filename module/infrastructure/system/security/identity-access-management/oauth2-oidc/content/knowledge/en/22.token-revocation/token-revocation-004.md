# Introspection Caching and Revocation Enforcement Latency

Token introspection allows a resource server to ask an authorization server whether an access token is still active. This check helps APIs learn the latest revocation state published by the authorization server, even when the access token is a JWT. However, calling introspection on every request can increase latency and load on the central service. Therefore, many systems cache introspection results.

Caching speeds up requests, but a stored `active=true` result can continue to be used after a token has been revoked. **The lifetime of the cached result becomes part of the effective revocation time.** Cache design must start from the revocation latency bound the system needs to meet.

## 1. What Question Does Introspection Answer?

Under the OAuth 2.0 Token Introspection model, the resource server sends a token to the authorization server's introspection endpoint. The endpoint returns information about the token's status and attributes; the `active` field indicates whether the token is currently considered active.

An illustrative response:

```json
{
  "active": true,
  "scope": "orders:read orders:update",
  "client_id": "web-client",
  "sub": "user-482",
  "aud": ["orders-api"],
  "iss": "https://issuer.example",
  "exp": 1796408100,
  "iat": 1796407500,
  "token_type": "Bearer"
}
```

Attributes other than `active` are optional depending on the response format and authorization server policy. The resource server must clearly understand the fields supplied by the issuer and verify audience and permissions appropriate to the accessed resource.

`active=true` does not mean the request is automatically authorized. The API must still verify that the token belongs to a trusted issuer, was issued for the right resource server, carries the required scopes or permissions, and satisfies endpoint policies. Introspection answers token status; authorization decisions still belong to the resource server.

The introspection endpoint must be protected. The authorization server should only allow authenticated resource servers that are authorized to query token state to use the endpoint. Exchanges must be protected with TLS; tokens should be sent in the request body per protocol, never placed in URLs. Never log plaintext tokens in logs, traces, or error messages.

## 2. Why Does Caching Delay Revocation Enforcement?

Suppose an API queries introspection at 10:00:00 and receives `active=true`. The API caches the result for 30 seconds. The token is revoked at 10:00:05. If the API continues using the cached result, it may still accept the token until 10:00:30, even though the authorization server has already updated the state.

```mermaid
sequenceDiagram
    participant RS as Resource server
    participant AS as Authorization server
    RS->>AS: Introspect token
    AS-->>RS: active=true
    Note over RS: Cache result until expires_at
    AS->>AS: Record token revocation
    Note over RS,AS: RS may still use cached active result
    RS->>RS: Cache expires or receives invalidation
    RS->>AS: Re-introspect on next request
    AS-->>RS: active=false
    RS->>RS: Reject request
```

The delay in the example is roughly 25 seconds after revocation. If the cache has a 30-second TTL, the remaining entry lifetime at the moment of revocation depends on when the entry was created. In the worst case, the token was just looked up and cached immediately before revocation, so the API can use the stale result for nearly the full TTL.

Three points in time must be distinguished:

- **Revocation time:** the authorization server records that the token is no longer active.
- **Cache expiration or invalidation time:** the resource server stops using the old introspection result.
- **Request rejection time:** the API enforces the new state on a subsequent request.

These three points in time may be separated. A request already permitted and executing before cache invalidation is usually not automatically aborted; if in-flight tasks need cancellation, the system needs a separate mechanism at the task execution layer.

With a fixed-TTL cache and no invalidation mechanism, the cache-induced delay is upper-bounded by the remaining TTL at revocation time. If the cache refreshes its TTL whenever a request hits the entry (sliding expiration), a continuously used token could retain `active=true` longer than intended, or even never expire under continuous traffic. Therefore, the expiration timestamp should be calculated once upon receiving the introspection response and never extended solely on cache hits.

## 3. Choosing TTL for Introspection Results

TTL determines how long an API can reuse an old result without querying the authorization server. Long TTLs reduce introspection calls and improve tolerance to brief outages, but extend the window during which revoked tokens are accepted. Short TTLs update state faster, but increase load and dependency on the central service.

For example, suppose a system sets a positive TTL of 20 seconds. A token is cached as active at 14:00:00 and revoked at 14:00:12. Without invalidation, the API can keep using the stale result for up to about 8 seconds. If the token is revoked right after the cache entry is created, the wait time can be nearly 20 seconds.

When setting TTL, consider at least:

- Maximum revocation delay acceptable to the business.
- Time the authorization server needs to propagate status updates across replicas.
- Time to transmit and process invalidation signals, if any.
- Clock skew and how the API handles expiration timestamps.
- Number of resource servers, instances, and cache distribution topology.
- Expected introspection load and fault tolerance of the authorization server.

If the introspection response includes `exp`, the cache must not hold an active result past the token's expiration time. Effective TTL can be computed as:

`Effective TTL = min(Configured TTL, exp - current time - clock skew)`

If the response lacks `exp`, use a bounded configured TTL based on the contract with the authorization server. Do not assume all issuers return the same set of claims.

TTL must be non-negative. If the token is already expired or remaining lifetime is less than the required tolerance, the API rejects the token instead of creating an active cache entry. Resource servers must also enforce expiration according to their own policies; caching does not replace other security checks.

## 4. Caching Active vs. Inactive States

Caching `active=true` and `active=false` results has different impacts.

| Cached Result | Benefit | Risk When TTL Is Too Long |
|---|---|---|
| `active=true` | Reduces introspection calls for tokens actively in use | Revoked tokens continue to be accepted |
| `active=false` | Avoids repeated lookups for invalid tokens | Newly activated tokens or state transitions may remain rejected for an extra period |

Positive caches typically need TTLs tightly coupled to revocation targets because they directly dictate how long a revoked token stays accepted. Negative caches can use short TTLs to prevent a token whose state changed from staying rejected for too long. Ordinary access tokens should have unique identifiers; once a token's state is marked inactive, issuing a new token should produce a new token string rather than reusing the same string.

Do not use a single long TTL for all outcomes. Positive TTL can be configured according to API risk level, with a shorter negative TTL to balance load and state freshness.

## 5. Designing a Secure Cache

### 5.1. Scoping Cache Keys Correctly

A cache entry must represent the exact token, issuer, and resource server context. If introspection results or authorization decisions depend on audience, resource server, or specific policies, do not share one entry across APIs with different permissions.

Cache keys can be constructed from:

`(issuer, resource_server_id, HMAC(cache_secret, token))`

Using an HMAC or digest instead of storing plaintext bearer tokens in cache keys reduces credential exposure risk when inspecting cache data or logs. The secret used to compute the HMAC must be managed and rotated according to operational policy. Cache entries should not store raw tokens unless strictly necessary.

### 5.2. Using Absolute Expiration Timestamps

Upon receiving an introspection response, the API computes `expires_at` once. A cache hit only reads the entry and checks this timestamp; it never extends the expiration timestamp.

Example:

```text
received_at = timestamp when introspection response is received
ttl = min(positive_ttl, remaining time until exp)
expires_at = received_at + ttl

cache.put(key, decision, expires_at)

On incoming request:
  if entry exists and now < expires_at:
      use cached decision
  else:
      call introspection and re-evaluate
```

In real implementations, time calculations must use an appropriate clock source and have a policy for handling clock skew. Do not allow an active cache entry to outlive `exp` simply because the API machine's clock lags behind the authorization server.

### 5.3. Separating Token State from Authorization Decisions

Some systems cache the entire "this request is allowed" decision rather than just token state. In that case, the entry also depends on scope, audience, resource, action, tenant, or policy version.

If a user's permissions change while the authorization decision cache is not refreshed, the API may keep allowing the old action even though the token is still active. Separate the token state cache from the permission decision cache, or include all context affecting the decision in the cache key and lifetime. Permission decision caches typically require invalidation when permissions or policies change.

## 6. Combining TTL with Active Invalidation

Using TTL alone forces the API to wait for entries to expire naturally. Latency can be shortened by sending an invalidation signal whenever the authorization server revokes a token, session, or grant.

A typical flow:

1. The authorization server updates the token status to inactive.
2. The system emits a revocation event containing required identifiers, such as `iss` and `jti`, or a session identifier.
3. Resource servers receive the event and delete matching entries from their caches.
4. The next request finds no active entry and must call introspection.
5. TTL remains a fallback bound if an event is delayed or lost.

Invalidation must account for distributed system characteristics: duplicate events, out-of-order delivery, paused consumers, newly started instances, and connection drops. Cache deletion operations should be idempotent. Consumers must be able to replay events after recovery and resynchronize state if gaps are detected.

If a cache is shared across multiple instances, invalidation can delete entries centrally. If each instance keeps an in-memory cache, the system must deliver events to every serving instance. Sending an event to only one node or consumer does not guarantee the remaining APIs stop using stale results.

Do not rely on events as the sole mechanism without delivery and recovery guarantees. A finite TTL is an important safety net. If the revocation target is 15 seconds, configuring a 60-second TTL while hoping events always arrive within a few seconds fails to meet the limit when an event is dropped.

## 7. Behavior When Introspection or Cache Fails

On a cache miss, the API normally must call introspection. If the authorization server is unavailable, the API needs an explicit policy.

- **Fail-closed:** reject requests when token state cannot be confirmed. This protects better against revoked tokens but may disrupt legitimate requests.
- **Bounded fail-open:** temporarily use a cached active result within a predefined maximum stale window. This preserves availability but extends the token acceptance window.
- **Reject upon cache expiration:** stop using stale results after `expires_at`; wait for the authorization server to recover or return an appropriate error.

Never silently extend TTL whenever introspection fails. If the system permits using stale entries, there must be a separate maximum stale age limit, applied only to endpoints with an appropriate risk classification, and clearly recorded in telemetry. Operations such as modifying administrative permissions, payments, or exporting sensitive data usually require stricter policies.

Also avoid causing request storms when caches expire simultaneously. Request coalescing can let concurrent requests for the same token await a single introspection call; limit concurrency; enforce timeouts; and use circuit breakers and backoff. These mechanisms protect the authorization server, but must never turn timeouts into a default reason to accept unverified tokens.

## 8. Example Revocation Latency Budget Calculation

Suppose a system sets a goal: APIs must reject a revoked token within at most 20 seconds. The authorization server updates state across replicas within at most 2 seconds. The active cache has a maximum TTL of 12 seconds. The invalidation channel normally takes 1 second but can experience outages.

When invalidation works, APIs can evict caches upon receiving the event, so enforcement time typically consists of state update time plus event delivery time. When an invalidation event is lost, the fallback TTL determines the wait; the worst-case budget is roughly state update latency plus remaining TTL plus clock tolerance. With the numbers above, the system must verify that this sum stays within the 20-second target.

A conservative budgeting formula is:

`Maximum latency ≈ state update latency + max active TTL + enforcement latency + clock tolerance`

If invalidation is guaranteed within a bound and verified, the invalidation path can be evaluated separately. However, the SLA must specify how missed events are handled; do not use the average best-case latency as the security bound.

For example, if the target is 20 seconds, but the authorization server takes up to 5 seconds to update replicas and cache TTL is 20 seconds, the configuration fails to meet the target even before considering invalidation. Either reduce TTL, speed up state updates, or design guaranteed invalidation with an appropriate fallback path.

## 9. Testing and Observing Latency

Testing must verify both the status returned by introspection and the exact time each API actually rejects requests. Key scenarios include:

- Cache `active=true`, revoke the token immediately after, and measure how long the API keeps accepting it.
- Revoke the token right before cache expiration; verify the entry is not extended by cache hits.
- Cache `active=false`, then change state and measure when the API begins receiving the new state.
- Send concurrent requests when an entry expires; verify request coalescing prevents duplicate introspection calls.
- Simulate a slow or unavailable authorization server; verify timeouts, circuit breakers, and fail-open/fail-closed behavior per policy.
- Publish invalidation events to multiple instances; stop one consumer and restart it to verify state synchronization.
- Use a token with an imminent `exp`; verify the cache does not keep `active` past expiration.
- Check cache keys across different issuers and audiences to ensure results are never cross-applied.

Track cache hit/miss ratios, active entry age, stale entries served, p95/p99 introspection latency, endpoint error rates, invalidation counts, event publish-to-apply latency, and lagging consumer counts. A crucial metric is the time from when the authorization server records revocation until the first request is rejected at each resource server. Timestamps can be correlated via event IDs or protected token identifiers, avoiding logging bearer tokens.

## 10. Design Principles

- Caching introspection results is part of revocation policy; active TTL must derive from latency targets.
- Compute absolute expiration timestamps upon receiving responses; do not extend TTL on each cache hit.
- Cap active TTL by `exp` if the response supplies this claim.
- Negative and positive caches carry different risks; choose separate TTLs.
- Partition caches by issuer and resource server context; never store or log raw bearer tokens.
- Invalidation speeds up updates but still requires a fallback TTL and resynchronization procedure.
- When introspection fails, never extend caches indefinitely; choose fail-open or fail-closed based on risk and published limits.
- Measure end-to-end latency on every API, because success at the authorization server does not prove every resource server is enforcing revocation.

A sound design must demonstrate the maximum time a revoked token can still be accepted, what happens when invalidation fails, and how the system proves that bound using operational metrics.
