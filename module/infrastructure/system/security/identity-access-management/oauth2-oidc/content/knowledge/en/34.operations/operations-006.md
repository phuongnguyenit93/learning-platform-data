# Caching Metadata, JWKS, and Introspection

OAuth 2.0 and OpenID Connect (OIDC) applications frequently read issuer metadata, fetch public keys from JWKS, and call introspection to check whether opaque access tokens remain active. Calling these endpoints on every request increases latency and creates direct runtime dependency on the Authorization Server (AS)/OpenID Provider (OP). Caching reduces network round trips, but caching incorrectly or holding stale entries too long can cause systems to accept revoked tokens, trust retired keys, or send tokens to the wrong endpoint.

Cache operations must balance three goals: availability, performance, and freshness of security-critical data. Metadata and JWKS change infrequently and can be cached using HTTP freshness/validators. Introspection reflects live token state, so its cache duration must align with revocation requirements and API risk levels. Every cache must be partitioned by issuer, resource/client, and verification context; never share entries across trust domains merely because they share a cache server.

## 1. Three Types of Data to Cache

| Data | Source | Purpose | Risk If Cached Incorrectly |
|---|---|---|---|
| Authorization Server Metadata / OIDC Discovery | Metadata endpoint of a trusted issuer | Locate authorization endpoint, token endpoint, JWKS URI, introspection endpoint, and capabilities. | Using outdated endpoints or endpoints altered unexpectedly. |
| JWKS | `jwks_uri` from verified metadata | Obtain public keys to verify JWT signatures. | Failing to recognize new keys, continuing to trust revoked keys, or using the wrong key set. |
| Introspection response | AS introspection endpoint | Check `active` status and attributes of opaque access tokens or tokens needing state checks. | Revoked tokens continue to be accepted while cached entries remain valid. |

These three data types have distinct lifecycles. Metadata describes issuer configuration; JWKS holds public keys; introspection describes the state of a specific token at check time. Do not apply a single global TTL to all three.

## 2. Trust Metadata Before Caching

OIDC Discovery and OAuth 2.0 Authorization Server Metadata provide issuer details and endpoint URLs. A client or Resource Server (RS) must start from a preconfigured issuer or one onboarded via a trusted process.

Procedure for fetching metadata:

1. Identify the issuer from trusted configuration, a governed tenant registry, or verified registration.
2. Fetch the metadata endpoint over HTTPS.
3. Verify the `issuer` field in metadata matches the expected issuer exactly.
4. Confirm needed endpoints and capabilities comply with policy.
5. Store metadata alongside the issuer, fetch timestamp, expiration time, and HTTP validators.
6. Use only the JWKS URI, token endpoint, or introspection endpoint taken from verified metadata.

Never extract an issuer or JWKS URL from an unverified JWT and automatically fetch it. Never use `jku`/`x5u` headers inside a token as an arbitrary key source. Doing so risks SSRF or trusting attacker-controlled metadata and keys.

Abbreviated metadata example:

~~~json
{
  "issuer": "https://identity.example.net",
  "authorization_endpoint": "https://identity.example.net/authorize",
  "token_endpoint": "https://identity.example.net/token",
  "jwks_uri": "https://identity.example.net/.well-known/jwks.json",
  "introspection_endpoint": "https://identity.example.net/introspect"
}
~~~

This is an illustrative example; production metadata may include many other fields and endpoint paths depend on the AS. When refreshing metadata, re-verify that `issuer` still matches and never automatically trust a new host merely because a prior response pointed to it.

## 3. Cache Freshness and HTTP Validators

Metadata and JWKS are typically served over HTTP. Servers may include `Cache-Control`, `Expires`, `ETag`, or `Last-Modified` to guide client caching and revalidation.

| Header | Usage |
|---|---|
| `Cache-Control: max-age` | Duration a response can be treated as fresh under HTTP caching rules. |
| `Expires` | Timestamp when the response becomes stale if no higher-precedence directive exists. |
| `ETag` | Validator sent by clients via `If-None-Match` when revalidating. |
| `Last-Modified` | Time-based validator used with `If-Modified-Since`. |
| `304 Not Modified` | Confirms the representation is unchanged; client keeps cached data and refreshes freshness per response. |

Clients should honor valid server cache directives while enforcing a maximum TTL cap per operational policy. Never set an infinite TTL merely because an endpoint changes rarely. If a provider sends no validators, clients still need a bounded TTL and controlled refresh logic.

Example:

~~~http
GET /.well-known/openid-configuration HTTP/1.1
Host: identity.example.net
If-None-Match: "metadata-v17"
~~~

If metadata is unchanged:

~~~http
HTTP/1.1 304 Not Modified
ETag: "metadata-v17"
Cache-Control: public, max-age=300
~~~

A `304` carries no new body; the client keeps using the cached representation. Clients must never discard valid cached metadata simply because a `304` response contains no JSON body.

### Freshness Does Not Equal Trust

A freshly fetched response can still be untrustworthy if the issuer or metadata source was not verified. Conversely, a slightly stale response may remain valid within a policy-approved stale window. Trust comes from issuer/configuration governance and content verification; freshness only indicates whether a representation is current under cache rules.

## 4. Designing the Metadata Cache

A metadata cache entry should record:

- Configured issuer identifier.
- Verified metadata document.
- Source URL and last successful fetch timestamp.
- `ETag`/`Last-Modified` if present.
- `fresh-until` and policy-defined `stale-until` limits.
- Configuration version or generation for the issuer.
- Issuer state: active, suspended, or retired.

Cache keys must bind to the normalized issuer and environment. Never use a shared generic key such as `oidc-metadata` across tenants or environments.

Example:

~~~text
metadata_cache_key = (
  environment,
  trusted_issuer,
  configuration_version
)
~~~

When metadata becomes stale, clients can revalidate via `ETag`/`Last-Modified` or fetch a fresh representation. If metadata changes endpoints, re-verify the issuer and policy before updating the cache. High-governance tenants or sensitive issuers may require explicit approval before adopting endpoint changes.

Never overwrite valid cached metadata with error responses, JSON missing required fields, or documents whose `issuer` mismatches. Track fetch errors separately for observability and bounded retries.

## 5. Caching JWKS for JWT Verification

A JWKS is a JSON Web Key Set containing public keys published by an issuer. RSs use the matching public key to verify JWT access token signatures; OIDC clients use the matching key to verify ID tokens. JWKS is commonly cached to avoid network calls on every request.

Abbreviated JWKS example:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "signing-key-2026-02",
      "use": "sig",
      "alg": "RS256",
      "n": "<public-modulus>",
      "e": "AQAB"
    }
  ]
}
~~~

When verifying a JWT:

1. Identify the issuer from trusted configuration.
2. Look up the JWKS cache tied to that issuer.
3. Select the key by `kid` and check key type, `use`, `alg`, and policy.
4. Verify the signature using an allowlisted algorithm.
5. Validate `iss`, `aud`, `exp`, token type/profile, and required claims.

Never select a key solely by `kid` while ignoring `issuer`. `kid` is not globally unique; two distinct issuers can assign the same `kid` to completely different public keys.

### Namespacing Cache by Issuer

Cache keys should include at least the verified issuer and JWKS URI, optionally adding environment and configuration version:

~~~text
jwks_cache_key = (
  environment,
  trusted_issuer,
  verified_jwks_uri,
  configuration_version
)
~~~

Never key caches solely by `kid`. Never use issuer A's JWKS to verify a token from issuer B, even if `kid` and algorithm match.

## 6. Key Rotation and Overlap

The AS must rotate signing keys without breaking all clients and RSs. A standard rotation sequence:

1. Generate a new signing key.
2. Publish the new public key in the JWKS before signing tokens with it.
3. Keep both old and new public keys published during an overlap period.
4. Switch the AS to sign with the new private key.
5. Wait until tokens signed with the old key expire, accounting for designed lifetimes and clock skew.
6. Remove the old public key from the JWKS once no longer needed for valid tokens, unless retention is otherwise required.

Example:

~~~text
Time T0: JWKS = [K_old]
Time T1: JWKS = [K_old, K_new]
Time T2: AS starts signing with K_new
Time T3: Tokens signed with K_old have expired per policy
Time T4: JWKS = [K_new]
~~~

RSs must refresh JWKS when encountering an unknown `kid`, while rate-limiting refreshes to avoid request storms. If an RS caches JWKS too long, it may fail to recognize `K_new`. If `K_old` is removed too early, unexpired tokens signed by `K_old` will be rejected.

### When a Key Is Compromised

Normal rotation uses overlap; key compromise is a distinct emergency scenario. The AS may have to halt signing with the compromised key immediately, remove the public key, revoke affected tokens, or cut over to a new key right away. RSs need emergency refresh/invalidation or key/token denylists when required by policy.

Never grant an unbounded stale-key grace period when compromise signals exist. If safe verification cannot proceed because fresh key status is unreachable, deciding between fail-closed and brief continuation must follow incident policy, API sensitivity, and approved stale limits.

## 7. Handling Unknown `kid`

A JWT whose `kid` is missing from the JWKS cache may be a valid token signed by a newly rotated key—or a forged token crafted to force repeated JWKS fetches.

Handling sequence:

1. Confirm the token's declared issuer is in the allowlist.
2. Search only that issuer's JWKS cache.
3. If `kid` is absent, run at most one concurrent refresh for that issuer/JWKS cache (single-flight).
4. If the refresh succeeds, look up the key again and verify the signature.
5. If `kid` is still absent, reject the token.
6. Apply a short cooldown/negative cache for nonexistent `kid` values to curb repeated fetches.

Negative caches must have short TTLs and be namespaced by issuer, JWKS version, or cache generation. Never cache unknown-`kid` results too long, since a new key might have just been published. Never let every request bearing a random `kid` trigger an independent JWKS fetch.

Never try other keys in the JWKS merely because `kid` did not match. Never ignore `kid` when an issuer publishes multiple keys, and never accept a JWT if its signature fails against the policy-selected key.

## 8. HTTP Caching and JWKS Refreshes

JWKS endpoints can emit `Cache-Control`, `ETag`, and `Last-Modified` headers just like metadata. RSs should:

- Cache JWKS for a reasonable TTL aligned with headers and policy.
- Revalidate with `ETag`/`If-None-Match` upon staleness.
- Handle `304` by preserving the current key set and updating freshness.
- Update the cache only when JSON is valid and matches acceptable JWKS structure.
- Cap response size, key count, and fetch duration.
- Use timeouts and retries with backoff and jitter.
- Prevent thundering herds with single-flight and per-issuer refresh locks.
- Keep caches isolated per issuer and environment.

If a JWKS response errors or is malformed, never overwrite a healthy cache with an empty key set. Record fetch failures and follow the defined stale policy.

### Stale-While-Revalidate and Stale-If-Error

A system may allow serving stale cached JWKS for a bounded window during transient upstream errors. This raises availability but lengthens the window a removed key stays trusted. Policy must specify:

- Maximum allowed stale duration.
- Which APIs may rely on stale keys.
- Compromise or issuer-suspension signals that immediately override stale allowances.
- Whether sensitive actions require synchronous refreshes.
- How to fail closed once the stale window expires.

Stale policies must never disable emergency invalidation. If an issuer is compromised or a key is emergency-revoked, stale caches must not keep trusting that key simply to preserve availability.

## 9. Introspection per RFC 7662

Introspection lets an RS query the AS for token status and attributes. It is commonly used with opaque access tokens, and also whenever centralized token state enforcement is needed.

Illustrative request:

~~~http
POST /introspect HTTP/1.1
Host: identity.example.net
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <resource-server-authentication>

token=<opaque-access-token>
&token_type_hint=access_token
~~~

Illustrative active response:

~~~json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "orders-worker",
  "sub": "user-742",
  "aud": "orders-api",
  "iss": "https://identity.example.net",
  "exp": 1796400000
}
~~~

The RS must verify the response comes from a trusted introspection endpoint over TLS and enforce attributes per contract. Only when `active` is `true` and issuer, audience, timing, scopes, and policy checks pass may the request proceed. An `active` response does not automatically authorize every endpoint.

Introspection endpoints usually require RS/client authentication. Never expose introspection publicly to arbitrary external callers; otherwise attackers could probe credential states in bulk or overload the AS.

## 10. Caching Introspection Responses

Calling introspection on every API request adds heavy AS load and latency. RSs may cache responses, provided TTLs match the system's maximum acceptable revocation delay.

Example:

~~~text
Request -> RS
           |
           v
     Introspection cache
       |           |
     HIT          MISS/EXPIRED
       |           |
       v           v
   Use cached    Call AS introspection
   attributes       |
                    v
               Validate response
                    |
                    v
               Cache briefly
~~~

Cache keys should never store raw tokens in readable form in cache stores, logs, or dashboards. Use a keyed hash/HMAC of the token as part of the cache key. Bind cache entries to issuer, RS/client context, and token type so one token string cannot be misinterpreted across trust domains.

Example:

~~~text
introspection_cache_key = (
  trusted_issuer,
  resource_server_id,
  token_type,
  HMAC(cache_key_secret, token)
)
~~~

Cache responses only up to policy bounds. For positive responses, expiration must never exceed remaining token `exp` and must respect revocation requirements. Negative responses can be cached briefly to reduce retries, without staying cached so long that a newly activated valid token stays blocked excessively.

## 11. Introspection TTL and Revocation Latency

When the AS revokes a token, introspection flips from `active=true` to `active=false`. If an RS caches positive responses, revoked tokens remain accepted until the cache entry expires or is invalidated.

Example:

| Positive Cache TTL | Operational Trade-Off |
|---|---|
| 0 seconds | Calls AS on every request; high freshness, higher latency and network dependency. |
| 5 seconds | Revocation propagation may lag up to roughly TTL plus sync/transmission delay, depending on setup. |
| 60 seconds | Stronger load reduction, but wider acceptance window for revoked tokens. |
| 10 minutes | Likely unsuitable for sensitive APIs requiring rapid revocation. |

These numbers illustrate trade-offs, not universal recommendations. Real TTLs must derive from revocation SLAs, token lifetimes, business risk, and active invalidation capabilities.

One way to bound TTL:

~~~text
positive_cache_ttl =
  min(configured_max_ttl,
      token_expiry - now,
      revocation_latency_budget)
~~~

If near-real-time revocation is mandatory, long positive introspection caches alone are insufficient. Use very short TTLs, event-driven invalidation, denylists/token versioning, or another online state mechanism.

## 12. `active=false` and Negative Caching

An `active=false` response means the AS does not consider the token active in that introspection context. The RS must reject the token. Brief negative caching can curb repeated introspection calls for invalid tokens.

However:

- Do not cache `active=false` too long if the provider supports reactivation or tokens can become valid after a transient state.
- Never cache network errors or timeouts as `active=false`.
- Distinguish explicit `active=false` responses from introspection endpoint unavailability.
- Never allow response parsing errors to degrade into `active=true`.
- Never log raw tokens when recording negative results.

When the AS is unreachable, the RS must apply an explicit availability/security policy. Sensitive APIs typically fail closed when token status cannot be verified; some systems permit using still-fresh positive caches for very brief windows. Never turn timeouts into access grants.

## 13. Combining Local JWT Validation and Introspection

JWT access tokens can be verified locally via signatures and claims without calling the AS on every request. That reduces latency and preserves continuity during brief AS outages, though self-contained tokens typically remain accepted until `exp` unless the RS checks supplementary state.

Introspection fits when:

- Access tokens are opaque.
- Knowing whether a token was revoked/disabled is required.
- Grant or client status must be enforced closer to real time.
- Centralized policy token checks are needed.

Approaches can be combined:

| Approach | Advantages | Limitations |
|---|---|---|
| Local JWT validation | Fast, minimal AS runtime dependency. | Revocation may lag until `exp` unless another invalidation mechanism exists. |
| Per-request introspection | Near-real-time token state. | Higher load, latency, and AS dependency. |
| JWT + selective online status | Balances performance and revocation control. | Requires synchronized cache/state architecture. |

Do not introspect a JWT simply to replace all signature/audience validation if the response omits or the RS skips validating required attributes. Define token profiles and authorization decision sources explicitly.

## 14. Caching in Multi-Issuer and Multi-Tenant Systems

In multi-issuer architectures, partition caches by issuer. Identical `kid`, `client_id`, `sub`, or tenant claims can exist under different issuers with unrelated meanings.

Suggested namespaces:

~~~text
metadata:   (environment, issuer, config_version)
jwks:       (environment, issuer, jwks_uri, config_version)
introspect: (environment, issuer, resource_server, token_type, token_fingerprint)
~~~

Never use a bare token fingerprint as a key if a cache store is shared across issuers without namespacing. Never share positive introspection responses between two RSs with differing policies, audiences, or permissions.

With a shared issuer serving multiple tenants, introspection responses may include tenant context. Cache entries must bind to the exact token and resource server policy; never reuse one tenant's response to authorize another tenant's request unless token/policy guarantees isolation.

If an issuer or tenant is suspended, invalidate metadata/JWKS/introspection entries at the matching scope. Do not flush a shared issuer's entire cache when one tenant offboards if that disrupts other tenants; invalidate memberships, grants, and tokens by tenant policy instead.

## 15. Preventing Cache Stampedes and Request Storms

When cached entries expire, concurrent requests can simultaneously hit metadata, JWKS, or introspection endpoints. That creates a thundering herd that overloads the AS precisely during key rotations or outages.

Controls:

- Single-flight: allow one refresh per cache key while concurrent callers wait.
- TTL jitter: stagger expiration times across instances.
- Exponential backoff with jitter on upstream errors.
- Bounded timeouts and connection pools.
- Circuit breakers to halt repeated retries when the AS is unhealthy.
- Short negative caches for unknown `kid` or inactive tokens per policy.
- Caps on refreshes triggered by unrecognized `kid` values.
- Proactive background prefetch/refresh ahead of expiration for critical issuers.
- Limits on the number of onboarded issuers and metadata endpoints.

Never allow each token carrying a random `kid` to initiate a separate JWKS fetch. Never let one misconfigured tenant degrade traffic for all other issuers.

## 16. When Metadata, JWKS, or Introspection Endpoints Are Unavailable

Each cache tier requires an explicit outage policy:

| Scenario | Handling |
|---|---|
| Metadata expired, endpoint temporarily failing | Serve verified cached metadata within a bounded stale window if policy permits; never auto-discover alternative issuers. |
| JWKS expired, token uses cached key | May use stale key within policy bounds if no incident/compromise signal exists; record stale usage. |
| JWT carries new `kid`, JWKS unreachable | Cannot verify signature; reject the token rather than trying other keys. |
| Introspection times out, positive cache still fresh | May use cached entry within approved revocation budget. |
| Introspection times out, cache miss or expired | Do not treat token as active; fail closed or enter approved degraded mode. |
| Introspection returns `active=false` | Reject token and optionally cache negative result briefly. |
| Issuer marked compromised/suspended | Override stale allowances; block per incident policy and invalidate related caches. |

Availability policies must be documented as runbooks, assigned owners, and tested. Never fail open merely to cut `5xx` counts. If degraded mode is permitted for low-risk APIs, restrict endpoints, scopes, duration, and auditing.

## 17. Protecting Caches and Sensitive Data

Metadata and JWKS are typically public, yet their integrity and provenance remain critical. Introspection responses may contain subjects, scopes, clients, tenants, and token states—sensitive data requiring protection.

Controls needed:

- Restrict cache server access to authorized workloads only.
- Protect write integrity; never let external clients write metadata/JWKS/introspection entries.
- Enforce TLS between RS and AS, and between workloads and cache servers where required.
- Encrypt sensitive cached data at rest per policy.
- Never store raw access tokens in readable cache keys, logs, metric labels, or traces.
- Never log full introspection response bodies.
- Cap entry retention and purge expired entries on TTL expiration.
- Partition read/write permissions by issuer or service when sharing caches.
- Monitor anomalous access and cache mutations bypassing legitimate refreshes.

Cache poisoning can trick an RS into trusting fake endpoints or keys. Accept data only from verified origins, validate structure before updating, and guard caches against unauthorized writes.

## 18. Observability and Alerting

Cache monitoring detects outages, misconfigurations, and attacks. Useful metrics:

| Category | Suggested Metrics | Purpose |
|---|---|---|
| Metadata | Hit ratio, refresh latency, `304` rate, age of last success | Detect stale metadata or discovery outages. |
| JWKS | Cache hits, unknown `kid` count, refresh count, key count, age | Detect rotations, `kid` floods, or anomalous issuers. |
| Introspection | Request rate, latency, active/inactive ratio, timeout/error rate | Measure AS load and token status distribution. |
| Revocation | Time from revocation to RS denial | Measure actual revocation SLA compliance. |
| Outage | Stale usage, circuit breaker state, fail-closed counts | Track when systems run in degraded mode. |
| Multi-issuer | Metrics by normalized issuer/tenant | Spot one issuer or tenant causing cascading faults. |

Never put raw tokens, full subjects, or sensitive tenant names into metric labels. Use internal issuer IDs or controlled tags to avoid high cardinality and data leaks.

Alert when:

- JWKS refreshes fail persistently or unknown `kid` spikes.
- Issuer metadata changes endpoints outside maintenance windows.
- Introspection timeouts exceed thresholds.
- `active=false` rates jump anomalously.
- Revocation latency breaches SLA.
- Cache staleness exceeds allowed limits.
- Unusual discovery/refresh bursts originate from one source.

## 19. Reference Cache Policy Examples

The following table illustrates design discussions, not mandatory standard defaults:

| Cache | Target Freshness | Revalidation / Invalidation | Security Bounds |
|---|---|---|---|
| OIDC/AS metadata | Minutes to hours depending on provider and endpoint change cadence. | `ETag`/`Last-Modified`; refresh on expiry. | Issuer equality, endpoint allowlist, bounded stale window. |
| JWKS | Aligned with issuer `Cache-Control` and rotation policy. | Refresh on expiry or unknown `kid`; single-flight. | Namespaced by issuer, emergency invalidation on key compromise. |
| Introspection `active=true` | Short, sized to revocation latency budget. | TTL expiration, revocation events, or token state changes. | TTL never exceeds remaining `exp`; key includes issuer/RS/token fingerprint. |
| Introspection `active=false` | Brief to curb repeats. | TTL expiration or policy state updates. | Never cache timeouts as inactive; avoid long TTLs causing false denials. |

Measure live traffic and revocation SLAs to tune TTLs. Never copy development TTLs into production without assessing impact.

## 20. Incident Troubleshooting Runbooks

### JWKS Refresh Failing

1. Identify the failing internal issuer/JWKS URI.
2. Check DNS, TLS certificates, network egress, and provider status.
3. Inspect cache age, `ETag`, and timestamp of last successful refresh.
4. Check whether incoming tokens use cached keys or new `kid` values.
5. Apply approved stale policy; reject tokens with unverifiable new `kid` values.
6. Check for key compromise or issuer suspension signals.
7. Once the provider recovers, trigger a controlled refresh and verify the key set.
8. Log the incident and measure exposure duration.

### Spike in Unknown `kid`

1. Check the issuer and unknown-`kid` rate by request source.
2. Verify whether a planned rotation was announced.
3. Stop refresh storms using single-flight, cooldowns, and rate limits.
4. Never try every key or fetch JWKS from token-supplied URLs.
5. If a new key is legitimate, update JWKS from the trusted issuer.
6. If encountering forged/flood traffic, reject requests and enforce abuse controls.

### Revoked Token Still Accepted

1. Measure the interval between the revocation event and the last accepted request.
2. Inspect positive introspection TTL, cache keys, and invalidation events.
3. Verify whether the RS mistakenly reused a cache entry from another issuer/resource.
4. Invalidate relevant entries if the token fingerprint can be identified.
5. Shorten TTLs or enable online status checks per revocation SLA.
6. Check whether local JWT validation skips revocation checks.
7. Record root cause and add policy/cache regression tests.

## 21. Common Implementation Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Caching metadata without issuer binding | Wrong endpoints used across trust domains. | Namespace by issuer and environment. |
| Trusting metadata from unverified issuers | SSRF or attacker-controlled endpoints/keys. | Issuer allowlist, HTTPS, and exact issuer equality. |
| Caching JWKS solely by `kid` | Wrong key selected between two issuers. | Include issuer, JWKS URI, and `kid` in cache keys. |
| Overly long JWKS TTL | Misses new keys or keeps trusting removed keys. | Honor HTTP freshness, cap TTLs, and support emergency invalidation. |
| Removing old key right when publishing new key | Valid unexpired tokens signed by old key fail. | Size overlap to token lifetimes and clock skew. |
| Calling JWKS on every unknown `kid` | Request storm or DoS against AS. | Single-flight, cooldown, rate limit, and short negative cache. |
| Overwriting healthy JWKS with error responses | All JWTs fail or verify incorrectly. | Validate response before atomic cache swap. |
| Caching positive introspection too long | Revoked tokens remain accepted. | Cap TTL by revocation budget and remaining `exp`. |
| Caching timeouts as `active=false` | Causes false denials and masks outages. | Separate inactive states from network errors. |
| Keying introspection cache by raw token | Credential leaks and context confusion. | Use HMAC fingerprint plus issuer/RS/token type. |
| Sharing caches across issuers/tenants | Cross-contamination of token states, scopes, or memberships. | Namespace and isolate policies. |
| Failing open when AS errors | Unverified tokens gain access. | Fail closed or use strictly approved bounded degraded mode. |
| Not measuring revocation latency | Unaware whether live TTLs breach SLA. | Measure from revocation event to first RS rejection. |
| Logging tokens or introspection bodies | Exposes credentials and identity attributes. | Redact and restrict audit fields. |

## 22. Operational Checklist

Before promoting caching to production, confirm:

- Issuers are allowlisted and metadata `issuer` equality is strictly verified.
- Metadata/JWKS are fetched exclusively from endpoints bound to trusted issuers.
- HTTP `Cache-Control`, `ETag`, `Last-Modified`, and `304` are handled properly.
- TTLs are bounded and stale policies are documented.
- JWKS caches are namespaced by issuer/JWKS URI/environment.
- Key rotation includes overlap; emergency key removal has a separate invalidation path.
- Unknown `kid` never triggers fetch storms; single-flight and cooldowns are active.
- JWKS responses are validated before replacing cached key sets.
- Introspection endpoints authenticate callers and run over TLS.
- Introspection cache keys hide raw tokens and include issuer/RS context.
- Positive TTLs never exceed remaining `exp` or revocation latency budgets.
- Negative responses are separated from timeouts and outages.
- Cache invalidation handles token/grant revocation and tenant offboarding.
- Multi-issuer caches never share metadata, keys, or token state improperly.
- Fail-open vs. fail-closed behavior aligns with API risk and runbooks.
- Metrics track hit ratios, cache age, refresh failures, unknown `kid`, and revocation latency.
- Alerts, incident owners, and recovery workflows are established.
- Logs, traces, and metrics exclude tokens and secrets.
- Rotation, unknown-`kid` floods, issuer outages, stale caches, and revocations have been tested.

## 23. Principles to Remember

1. Metadata describes issuers and endpoints; JWKS supplies public keys; introspection provides token state. All three require separate TTLs and policies.
2. Cache metadata/JWKS only from trusted issuers after verifying exact issuer equality.
3. Use HTTP freshness and validators like `Cache-Control`, `ETag`, `Last-Modified`, and `304` to curb load while revalidating safely.
4. Namespace JWKS caches by issuer; `kid` is not globally unique.
5. Key rotation requires publishing new keys before signing and maintaining sufficient overlap; key compromise requires emergency invalidation.
6. Unknown `kid` values must trigger bounded refreshes rather than one JWKS request per unknown token.
7. Positive introspection caching increases revocation latency; size TTLs to revocation SLAs and remaining `exp`.
8. A timeout neither means `active=false` nor warrants treating a token as `active=true`.
9. Introspection cache keys should use HMAC-protected token fingerprints bound to issuer, RS, and token type.
10. Use stale caches strictly within policy limits; compromise or issuer suspension immediately revokes stale allowances.

Caching keeps OAuth/OIDC fast and resilient under high traffic, yet caches sit squarely inside the trust boundary. Metadata must originate from verified issuers, JWKS must track key lifecycles accurately, and introspection caches must respect revocation SLAs. Design freshness, invalidation, outage behavior, and observability upfront so performance never compromises verification and authorization decisions.
