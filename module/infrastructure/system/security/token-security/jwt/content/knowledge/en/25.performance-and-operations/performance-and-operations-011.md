# Balancing Security, Latency, and Availability of the Verification Pipeline

## 1. JWT Verification Is a Pipeline, Not Just a Signature Check

When a resource server receives a JSON Web Token (JWT), it must execute several steps before deciding to accept a request:

1. Enforce size bounds and parse token structure.
2. Identify the token profile and permitted issuer policy.
3. Select the trusted key and permitted algorithm.
4. Verify the signature or decrypt according to the JOSE type.
5. Validate issuer, audience, timestamps, and required claims.
6. Check additional state such as revocation, session, replay, or delegation if required by policy.
7. Make the authorization decision for the concrete action and resource.

Each step carries different costs and failure characteristics. Parsing and signatures consume CPU; fetching JWKS, introspection, or replay stores introduce network latency; centralized state checks increase availability dependencies; caching lowers cost yet can let stale state linger longer.

Therefore, optimizing verification never means skipping security checks. The goal is **satisfying the threat model with predictable cost and latency while explicitly defining behavior when a dependency is unavailable**.

## 2. Three Dimensions to Balance

### 2.1. Security

Protection depends on answering:

- Is the token verified with a trusted algorithm and key?
- Are issuer, audience, timestamps, and token profile validated?
- Are revoked keys or tokens rejected within the required timeframe?
- Do replay, session state, or delegation require online checks?
- When state cannot be verified, does the system accidentally accept the token?

### 2.2. Latency

Latency comprises local processing plus dependency wait times:

- Parsing/validating structure and claims.
- Computing signatures/MACs or decrypting.
- Reading keys from caches or JWKS endpoints.
- Calling introspection, replay stores, session stores, or policy services.
- Waiting on retries, queues, connection pools, or circuit breakers.

Local cryptography costs CPU yet runs predictably in-process. Network calls consume little local CPU yet fluctuate in latency with load, DNS, TLS, routing, and regional conditions.

### 2.3. Availability

A resource server may depend on:

- Issuer/JWKS endpoints for public keys.
- Authorization servers for token introspection or token exchange.
- Replay stores to guarantee one-time use.
- Session/revocation stores for live status checks.
- Policy services for dynamic permission decisions.
- KMS/HSM or signing/decryption services in certain architectures.

Adding dependencies enables immediate revocation or fresh policy checks, while also introducing another potential failure point for requests.

## 3. Building a Latency Budget for the Pipeline

Never measure signature verification alone and treat it as full JWT verification latency. Measure each stage and total latency across percentiles.

A simple model:

~~~text
T_verify =
    T_parse
  + T_key_lookup
  + T_signature
  + T_claim_validation
  + T_state_checks
  + T_authorization
~~~

Where:

- `T_key_lookup` is mostly a fast cache lookup when keys are cached; on cache misses it can include a network round trip to JWKS.
- `T_state_checks` may include introspection, replay, session, or revocation lookups.
- Independent checks may run concurrently, provided zero side effects execute before all mandatory checks succeed.

Measure p50, p95, p99, and error rates per stage. Low averages can mask severe tail latency whenever JWKS endpoints or replay stores stall.

### 3.1. Cost Breakdown

| Component | Primary Cost Type | Controlled Cost Reduction |
| --- | --- | --- |
| Parse JWT/JSON | CPU and allocations | Bound size, use efficient parsers, avoid duplicate parsing |
| Signature verification | CPU | Pick profile-appropriate algorithms, benchmark on real hardware |
| JWK lookup | Memory/CPU | Cache per issuer and `kid` |
| JWKS refresh | Network and TLS | Refresh per TTL, single-flight, backoff |
| Claim validation | Low to moderate CPU | Explicit policy, avoid unneeded lookups |
| Introspection | Network and AS capacity | Use only when online state is needed; cache per policy |
| Replay/session lookup | Network and storage I/O | Atomic operations, partitioning, connection pooling |
| Policy evaluation | CPU or network | Version-bounded policy caching, streamline input data |

Never optimize one component by weakening another. For example, never skip audience validation to save CPU or skip verification when the key service slows down.

## 4. Local JWT Verification vs. Online Introspection

Both models exhibit distinct operational profiles:

| Criterion | Self-Contained JWT, Local Verification | Introspection |
| --- | --- | --- |
| Per-request network call | Typically none if keys cached and no state check required | Typically yes unless results are cached |
| Latency | Usually steadier | Depends on authorization server/network |
| Immediate revocation | Limited without denylist/state checks | Can reflect current server state |
| Availability | Less runtime coupling to issuer | Depends on introspection service |
| Issuer load | Lower as resource servers verify independently | Scales with introspection volume |
| Dynamic state | Requires supplementary mechanisms | Can be checked centrally |

Local JWT fits short-lived tokens with stable claims where the system tolerates the corresponding revocation window. Introspection fits scenarios needing live token state, opaque tokens, or centralized decisions.

Hybrid patterns work too: verify signatures and claims locally, then call introspection or central state checks only for high-risk token types, endpoints, or actions. Make hybrid rules explicit; never treat introspection as a substitute for signature/audience checks when profiles mandate them.

## 5. Caching Verification Keys and JWKS

Caching public keys is one of the highest-impact latency optimizations for asymmetrically signed JWTs. After fetching JWKS from a trusted endpoint, verifiers reuse cached keys across requests without per-request network calls.

### 5.1. Cache Per Issuer and kid

Key caches must bind to issuer/trust domain, not `kid` alone. Independent issuers can use identical `kid` strings with different keys.

Entries should bind:

- Trusted configured issuer.
- `kid`.
- Key type and public key parameters.
- Compatible algorithm/key usage.
- Fetch timestamp and cache expiration.
- Trust configuration state/version.

Never extract a JWKS URL from an incoming token and fetch it. Endpoints must come from trusted issuer configuration or metadata.

### 5.2. Refreshing on TTL Expiration

When caches expire, verifiers fetch fresh JWKS per policy. Enforce:

- Explicit TTL aligned with rotation schedules.
- Dedicated timeouts for JWKS fetches.
- Bounded retries and exponential backoff with jitter.
- Single-flight/request coalescing so simultaneous cache misses trigger one refresh.
- Concurrency caps on refreshes.
- Observability over refresh counts, errors, latency, and cache age.

Never let every request observing expiration simultaneously hammer JWKS. Synchronized expirations create request storms that overload issuers.

### 5.3. Unknown kid and Negative Caching

When a token carries an uncached `kid`, the verifier may refresh JWKS once to handle legitimate rotation. If the key remains absent, reject the token.

Attackers can send random `kid` values to force continuous refreshes. Mitigate via:

- Single-flight per issuer or key set.
- Refresh rate limits.
- Brief negative caching for nonexistent `kid` lookups.
- Refresh caps when the JWKS endpoint is failing.
- Header/token size bounds prior to lookups.

Negative caches must be brief and invalidatable upon reliable rotation signals; overly long negative caches delay recognizing valid newly published keys.

### 5.4. Stale Keys and JWKS Outages

If the JWKS endpoint temporarily fails, some systems allow serving last-known-good keys within a bounded stale window. That is an availability/security trade-off, not an automatic default.

Policy must answer:

- How long beyond expiry may cached keys still be used?
- How do known `kid` tokens behave vs. unknown `kid` tokens?
- Is an emergency denylist checked prior to using cached keys?
- How are compromised-key revocations pushed to every verifier?
- Once stale limits expire, are requests rejected or routed to an approved fallback?

Stale keys maintain availability during issuer outages, yet trusting a compromised key accepts forged tokens. Maintain an emergency revocation channel independent of JWKS refreshes.

## 6. Caching Token Verification Results

Some systems consider caching verification outcomes to avoid repeating checks for identical tokens. This cuts CPU usage yet demands strict bounds.

When caching, keys must include a token fingerprint plus verification context—issuer, audience/resource server, token profile, and policy version. Never use `jti` alone unless uniqueness is guaranteed across that exact scope.

Cache TTL must never exceed:

- Remaining lifetime until `exp`.
- Max token age or policy validity bounds.
- Dynamic-claims freshness windows.
- Acceptance window of cached revocation/introspection state if included.

Verification-result caches risk continuing to accept tokens after signing keys are revoked, tokens are denylisted, or permissions change. Invalidate on trust/key changes, and never co-cache dynamic authorization outcomes when policies demand fresh evaluation.

### 6.1. Separate Caches by Data Type

Never lump all state into one cache sharing a generic TTL:

| Data | Cacheable? | Stale Risk |
| --- | --- | --- |
| Public JWK | Yes, per TTL and rotation policy | Accepting revoked keys or missing new keys |
| Signature verification result | Bounded, scoped to context and policy version | Missing key revocation or policy changes |
| Introspection active result | Yes, per freshness bounds | Continuing to accept inactive tokens |
| Replay marker | Yes, must persist long enough without unintended loss | Allowing one-time credentials to replay |
| Authorization decision | Yes if policy version/freshness managed | Stale revoked permissions still honored |

Replay marker caches have opposite semantics from verification caches: markers track spent state and must endure across all instances within the guarantee scope; verification caches store recomputable data.

## 7. Token Lifetime as an Operational Lever

Short-lived access tokens reduce exposure windows if leaked and bound stale claim persistence. Yet overly short TTLs increase token-endpoint load, refresh traffic, and dependency failure exposure.

When picking TTLs, weigh:

- Sensitivity of resources/actions.
- Incident detection and response speed.
- Propagation delay for revocations/key rotations.
- Request frequency and refresh overhead.
- Offline client requirements.
- Clock skew between issuers and verifiers.
- Availability of sender-constrained tokens or online state checks.

Never lengthen tokens merely to hide authorization-server outages. Nor should you pick ultra-short TTLs without testing refresh load and offline client behavior.

## 8. Cost of Online State Checks

Introspection, denylists, session lookups, and replay stores enforce dynamic state that JWT signatures alone cannot express. However, each network call adds latency and failure modes.

### 8.1. Run State Checks Only Where Needed

Segment by risk:

- Low-sensitivity reads may rely on short-lived JWTs and local checks if the threat model permits.
- Critical state-mutating endpoints may mandate live session/revocation checks.
- One-time capabilities require atomic consumption.
- Financial transactions may require idempotency and dedicated state checks.
- Admin operations may demand freshness or re-authorization.

Segmentation must never let attackers downgrade to weaker paths. Policies bind server-side to each resource/action.

### 8.2. Caching Introspection

Caching `active` results cuts load and latency while creating a window where revoked tokens remain accepted. Derive TTL strictly from maximum acceptable revocation delay.

Never cache `active` indefinitely. Never share one token's introspection result across audiences/clients unless contracts allow it. Identify tokens safely without storing raw bearer tokens in cache keys or logs.

### 8.3. Replay and One-Time Use

For one-time credentials, check-and-consume must be atomic. Per-instance local caches fail when one-time guarantees span multiple instances or regions.

If the replay store is unreachable, fail closed or follow pre-approved fallback policies for that action. Never coerce `unknown` state into `unused` merely to preserve availability.

## 9. Timeouts, Retries, and Circuit Breakers

Slow dependencies back up request queues, tie up connections, and trigger cascading outages.

### 9.1. Per-Dependency Timeouts

Set explicit timeouts on:

- JWKS fetches.
- Introspection.
- Replay/session stores.
- Policy services.
- KMS/HSM if called on request paths.

Timeouts must fit inside total latency budgets. Never let one dependency hang requests indefinitely.

### 9.2. Bounded Retries

Retry only suitable transient errors, enforcing:

- Small, bounded retry counts.
- Exponential backoff and jitter.
- Total retry time bounded within request deadlines.
- Zero retries on invalid tokens, bad signatures, or wrong issuer/audience.
- No request storms against overloaded dependencies.

Retrying consume or refresh operations carries special semantics. When clients cannot tell whether a prior attempt committed, use idempotency/request IDs or query state before re-submitting.

### 9.3. Circuit Breakers and Bulkheads

Circuit breakers halt calls to failing dependencies to prevent wasted waits and retry cascades. Bulkheads partition resources per dependency so one slow downstream never starves threads/connections across the whole API.

An open circuit breaker does not mean the token passes. It solely indicates the dependency cannot be called; fail-open vs. fail-closed behavior must be governed by separate policy.

## 10. Fail-Closed vs. Fail-Open by Check Type

Never use a single global fail-open flag across JWT validation. Separate cryptographic errors, policy errors, and dependency errors.

| Situation | Safe Default Behavior |
| --- | --- |
| Invalid signature or disallowed algorithm | Fail-closed |
| Wrong issuer, audience, or token type | Fail-closed |
| Expired or not-yet-valid token | Fail-closed |
| No trusted key found for `kid` | Reject; never decode-only |
| Transient JWKS error with last-known-good key within stale policy | May continue per bounded policy unless key is denylisted |
| JWKS error with no valid trusted key | Fail-closed |
| Introspection unavailable | Follow freshness/risk policy; never assume active |
| Replay store unavailable for one-time operation | Typically fail-closed or halt operation |
| Policy service unavailable | Follow action policy; never auto-grant access |
| Logging/metrics unavailable | Do not alter verification verdicts; use bounded buffers |

Never skip signature verification or accept mismatched issuers/audiences to improve availability. Bounded stale cache usage may continue when valid and permitted, but failed verification steps must never degrade to plain decoding.

## 11. Protecting the Pipeline Against DoS

Attackers can exploit parsing, crypto, or dependency costs via floods of invalid tokens.

Defenses:

- Bound `Authorization` header/token sizes and serialization segment counts.
- Reject malformed JSON, excessive nesting, or claims exceeding profile bounds.
- Never fetch URLs specified inside tokens.
- Allowlist algorithms and key types before executing crypto operations.
- Rate-limit by IP, client/network, or safe unverified signals; never trust `sub`/roles prior to verification.
- Single-flight JWKS refreshes and cap unknown-kid refreshes.
- Cap concurrency/queues for introspection, replay stores, and KMS.
- Enforce timeouts and circuit breakers on dependencies.
- Track invalid-token, unknown-kid, refresh-failure, and cache-miss rates.

Never let random `kid` tokens trigger per-request JWKS calls. Never brute-force algorithms or every key across every issuer for one token.

## 12. Choosing Algorithms and Optimizing Crypto

Signature cost depends on algorithm, key size, library, CPU, hardware, and implementation. No universal performance ranking holds across all environments.

Considerations:

- RSA verification often suits multi-verifier setups since verifiers hold only public keys while issuers hold private keys; still benchmark your exact key sizes and libraries.
- ECDSA offers compact signatures in many profiles, though performance varies by curve, implementation, and hardware.
- EdDSA carries specific implementation and performance traits; adopt only when profiles, issuers, and all consumers support it.
- HMAC is often computationally cheap, yet every verifier holding the shared secret can mint MACs/tokens. Operational cost and blast radius must be weighed alongside speed.

Select algorithms from standards/profiles and threat models first; benchmark second. Never downgrade to weaker algorithms or share secrets broadly solely because one microbenchmark ran faster.

## 13. Measurement and Capacity Planning

Monitor at minimum:

| Metric | Meaning |
| --- | --- |
| JWT validation latency p50/p95/p99 | Overall and tail latency |
| Signature verification time | Local crypto cost |
| JWKS cache hit/miss | Key cache efficiency |
| JWKS refresh count/failure/latency | Key distribution health |
| Unknown `kid` rate | Abnormal rotation or probing |
| Introspection latency/error/active ratio | Authorization server load and health |
| Replay/session lookup latency/error | State check cost |
| Validation failures by reason | Distinguishes bad tokens from dependency faults |
| Stale key age | Age of cached keys |
| Queue/connection pool saturation | Dependency bottleneck risk |
| CPU/memory per verifier instance | Local processing capacity |
| Revocation propagation time | Enforcement delay for revocations |

Base capacity planning on real traffic, cache-miss ratios, distinct token counts, issuer counts, introspection rates, and one-time operations. Never simply multiply requests/second by signature time; network dependencies and cache stampedes often dominate tail latency.

## 14. Benchmarking and Load Testing

A benchmark plan should isolate workloads:

1. Valid tokens with cached keys.
2. Valid tokens across multiple issuers/kids.
3. Tokens carrying a new `kid` triggering JWKS refresh.
4. Invalid tokens requiring rejection.
5. Introspection cache hits and cache misses.
6. Replay checks against healthy vs. high-latency stores.
7. Concurrent load during cache expiration.
8. Slow dependencies, timeouts, failovers, and partitions.

Measure throughput, p50/p95/p99, CPU, memory, connection pools, error rates, and dependency call counts. Test both warm caches and cold starts.

Never benchmark with a single repeated token: it yields near-100% cache hits and misrepresents multi-user/multi-issuer traffic. Also test invalid tokens and unknown kids to verify DoS resilience.

## 15. Operating Key Rotation and Revocation

Planned rotations typically publish new public keys before the issuer starts signing with them, keeping old keys through an overlap window until old tokens expire per policy.

For key compromises, prioritize containment:

- Add affected issuer + `kid` to the emergency denylist/trust policy.
- Halt signing with the compromised private key.
- Push invalidation to verifiers.
- Confirm caches and stale-key paths cannot bypass the denylist.
- Measure elapsed time from command issuance until the final verifier rejects the key.

Never rely on JWKS TTL alone for emergency revocation. JWKS refreshes and emergency revocation are separate operational mechanisms.

## 16. Decision Examples for Three Endpoint Classes

| Endpoint | Reference Verification Path | Trade-offs |
| --- | --- | --- |
| Controlled public catalog read | Local JWT verify, audience/scope/expiry, key cache | Low latency; tolerates valid token window per policy |
| Personal account data view | Local verify, required session/revocation check, resource authorization | Adds lookup latency to shrink revoked token/session window |
| One-time funds transfer confirmation | Full verify, live authorization, atomic consume/idempotency, transaction state | Higher latency required to prevent replays and duplicate side effects |

These examples reflect threat models. An API reading medical or sensitive records may require state checks as strict as transactional endpoints; never classify solely by HTTP method.

## 17. Operations Checklist

- [ ] Latency budgets defined for each verification step.
- [ ] p50/p95/p99 and error rates measured separately per dependency.
- [ ] Algorithms and issuers restricted via allowlists.
- [ ] JWKS endpoints sourced from trusted configuration.
- [ ] Key caches scoped to issuer + `kid` with TTL and refresh policies.
- [ ] Unknown `kid` never triggers unbounded refreshes.
- [ ] Single-flight, timeouts, backoff, and jitter protect JWKS refreshes.
- [ ] Stale key policies are bounded and overridden by emergency denylists.
- [ ] Never degrade to decode-only during key-service outages.
- [ ] Verification/introspection caches enforce explicit TTLs, context, and invalidation.
- [ ] Replay markers persisted across the full contract consistency scope.
- [ ] Fail-open/closed behavior defined per action/dependency.
- [ ] Retries never repeat side effects or trigger request storms.
- [ ] Rate limits, input size limits, and concurrency limits enforced.
- [ ] Load tests cover cold cache, warm cache, unknown `kid`, and dependency outages.
- [ ] Key/token revocation propagation times measured.

## 18. Self-Check Scenario

An API handles 8,000 requests/second. JWTs use RS256. Public keys are cached per instance with a 15-minute JWKS TTL. The API also calls introspection on every request. When the authorization server slows down, p99 surges and connection pools saturate. Operations proposes skipping signature verification and merely decoding claims when introspection times out.

**Question 1:** Is this proposal acceptable?

**Answer:** No. Decoding does not verify signatures. An introspection timeout does not make a token trustworthy. The system must preserve mandatory checks and follow defined policies when dependencies fail.

**Question 2:** How can latency be reduced while preserving verification?

**Answer:** Evaluate verifying signatures locally via key caches and invoking introspection only for tokens/actions needing live state, if allowed by the threat model and freshness requirements. Introspection results may be cached with a bounded TTL, provided the extended revocation window is quantified.

**Question 3:** If the JWKS endpoint temporarily fails, must the API immediately reject all tokens?

**Answer:** Not necessarily if the API holds last-known-good keys within stale policy bounds and those keys are not on an emergency denylist. However, if no valid trusted key exists or a key is revoked, tokens must be rejected. Never skip verification.

**Question 4:** Which metrics verify that optimization worked?

**Answer:** Compare overall and per-stage p95/p99, signature time, introspection latency/errors, JWKS cache hits/misses, connection saturation, throughput, and revocation propagation time. Latency gains must be evaluated alongside error rates and stale/revocation windows.

## 19. Takeaways

The JWT verification pipeline spans parsing, key lookup, cryptographic verification, claim/profile validation, and optionally online checks such as introspection, replay, or session state. Local crypto and network dependencies carry different cost profiles; caching trims latency yet introduces stale-state risk.

Measure every stage, cache public keys by issuer and `kid`, bound refreshes, configure timeouts/retries/circuit breakers, and classify fail-open vs. fail-closed per check type. Never drop signature, issuer, audience, or time checks to preserve availability. Whenever serving stale keys or cached state, enforce tight bounds, invalidation, and emergency revocation.

**A well-engineered verification system preserves mandatory security invariants while making cost, latency, and dependency-failure behavior measurable and predictable.**

## Reference Documents

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS signature verification.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS and key distribution.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): JOSE algorithms.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): claims and token lifetimes.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): online token status checking.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): policies for algorithms, issuers, audiences, and token profiles.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof-of-possession and replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth 2.0 security practices.
