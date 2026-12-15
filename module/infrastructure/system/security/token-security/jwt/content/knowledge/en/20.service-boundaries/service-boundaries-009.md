# Propagation Latency of Keys, Permissions, and Revocation State Across Regions

## 1. Why can the same token be accepted in one region yet rejected in another?

In distributed or multi-region deployments, JWT verification components typically maintain local copies of data to reduce latency and preserve availability. That data can include JWKS, revoked key lists, session states, current user permissions, and authorization policies.

When data changes, updates do not necessarily appear simultaneously in every region. For example:

- The issuer publishes a new public key in the primary region, while verifiers in another region still hold an old JWKS cache.
- A signing key is leaked and removed from JWKS, yet some verifiers still have that public key cached.
- A user just had admin privileges revoked, yet self-contained access tokens still carry the old permission claims.
- A login session is revoked in one region while another region has not yet received the revocation event.
- An account is disabled, yet a local authorization cache still returns the previous state.

This is the **state propagation delay** problem. During the window while data is inconsistent, different regions may reach different decisions for the same credential or the same principal.

A JWT with a valid signature does not prove that the key, account, permission, or session is still permitted when the request arrives. Verifying a signature and checking current state are two distinct operations.

**Principle:** explicitly design which data is allowed to be stale, the maximum tolerable staleness, how updates propagate, and each region's behavior when the latest state cannot be determined.

## 2. Types of state that can lag across regions

Not all security data changes at the same rate or carries the same impact when updates arrive late.

| State | Example change | Consequence if another region has not updated |
| --- | --- | --- |
| **JWKS / public keys** | Adding a new key or removing an old key | New tokens may be rejected; tokens signed with a leaked key may still be accepted |
| **Key revocation** | Marking a signing key compromised | Verifiers without the update still accept tokens signed by that key |
| **User / account status** | Locking an account, deleting a user, changing risk status | Old tokens may still be accepted if only signature and `exp` are checked |
| **Permissions / roles** | Revoking admin role, changing tenant or scope | Self-contained tokens can keep carrying stale permissions |
| **Session / token revocation** | Logout, revoking refresh tokens or token families | Regions lacking the state may continue accepting credentials |
| **Policy / authorization rules** | Changing approval conditions or transaction limits | The same request may receive different decisions across regions |
| **Replay state** | Recording a used `jti` | Two regions may both accept the same assertion if the replay store is inconsistent |

Distinguish **cryptographic verification data** from **dynamic authorization data**. Public keys used for signature verification have their own lifecycle and distribution mechanisms. Access permissions, account status, and session revocation typically need to reflect business changes faster.

## 3. Propagation delay differs from token lifetime

JWT expiration bounds how long a token is accepted based on time claims. However, expiration does not automatically synchronize state across regions.

Suppose an access token has `exp` in 30 minutes. After 5 minutes, an administrator revokes the subject's permissions. If verifiers only check signature, `iss`, `aud`, and `exp`, the token can still be accepted for another 25 minutes even though permissions changed.

There are three different time intervals to account for:

1. **Token lifetime:** how long a token is permitted to live per `exp` and policy.
2. **Propagation delay:** how long it takes a change to reach all verifiers or regions.
3. **Cache staleness:** how long a component can keep using stale data after the source updated.

A safe bound must account for all three. For example, if a region caches permissions for 2 minutes and a revocation event takes 30 seconds to reach that region, a request may still see stale state over the combined window depending on how the system refreshes caches. Never look only at TTL while ignoring event delivery latency or retries.

### Bounded staleness

**Bounded staleness** is a commitment or target that stale data may only be used within a defined maximum interval. Instead of saying "regions will sync eventually," the system needs a concrete time budget for each state category.

Illustrative examples:

| Data | Target maximum staleness | Reason |
| --- | --- | --- |
| JWKS for scheduled rotation | Per controlled cache/rollout window | Allows pre-publishing new keys and overlap |
| Compromised key list | Very short, with emergency invalidation | Reduces window of accepting forged signatures |
| Low-risk read permissions | Potentially a few minutes if policy permits | Balances availability and freshness |
| Admin or payment permissions | Near-instant or online state check | High impact if stale permissions continue working |
| One-time assertion replay cache | Atomic consistency across acceptance scope | Prevents two regions from accepting the same assertion |

Concrete numbers must be derived from the threat model, SLOs, infrastructure capabilities, and business impact. No single TTL fits every system.

## 4. JWKS propagation and latency during key rotation

JWKS is the set of JWKs that verifiers use to locate the right public key. When an issuer adds or replaces keys, verifiers may receive the new version at different times due to caches, CDNs, proxies, and refresh schedules.

### Scheduled rotation requires pre-publishing

For normal rotation, the typical workflow is:

1. Generate a new key and publish the new public JWK alongside the old public JWK.
2. Wait for the new JWKS to propagate to critical regions and verifiers.
3. Switch the issuer to sign new tokens with the new private key.
4. Keep the old public key to verify tokens issued before cutover.
5. Remove the old public key only once old tokens have expired and no valid verification need remains.

If the issuer signs with the new key before regional verifiers receive the new JWKS, valid tokens may be rejected due to unknown `kid`.

### JWKS caches create predictable delay

Verifiers and proxies may use HTTP caching, such as `Cache-Control`, `ETag`, and conditional requests. Know:

- Effective cache lifetime at each hop.
- Whether any proxy/CDN overrides cache directives.
- Whether verifiers refresh upon seeing an unknown `kid`.
- Whether refreshes are rate-limited and coalesced across concurrent requests.
- Whether any region only loads JWKS at startup.
- Whether caches can be held longer than expected when the JWKS endpoint errors.

Upon encountering an unknown `kid`, a verifier can refresh JWKS from the trusted configured URI and retry once within limits. Never fetch keys from arbitrary URLs in tokens. Enforce rate limiting so attackers cannot send bursts of random `kid` values to force continuous JWKS calls.

### Removing an old key does not mean immediate revocation

When an old public key is deleted from JWKS, verifiers holding a cached copy may keep using it until their cache expires or is invalidated. Therefore, removing a JWK from an endpoint is a distribution change; it does not guarantee every region stops trusting the key simultaneously.

For scheduled rotation, overlap is designed to accept old tokens for a controlled window. For compromised keys, an emergency revocation path capable of overriding normal caches is required.

## 5. Revoking a compromised key requires a priority propagation path

If a private signing key is leaked, an attacker can forge new tokens with valid signatures under the corresponding public key. Continuing to accept that key merely to avoid disruption can allow attackers to spoof identities or permissions.

Emergency procedures require coordinating multiple components:

- Disable signing privileges and private key access in the issuing system.
- Issue a replacement key under emergency procedures.
- Place the compromised `kid` onto a deny list or revoked state checked by verifiers.
- Emit invalidation events to relevant regions, verifiers, gateways, and services.
- Force JWKS refreshes or update trust state over a trusted governance channel.
- Confirm each region has applied the revoked state before closing the incident.
- Assess tokens issued during the compromise window and revoke sessions or force re-authentication as needed.

### Why is merely removing the JWK not enough?

A verifier might still hold the public key in cache. If it only checks signatures against that cache without checking a denylist or fresh key status, forged tokens can still be accepted.

An emergency mechanism might look like:

~~~text
if token.kid in emergency_revoked_kids:
    reject_token
else:
    verify_signature_with_trusted_jwks
~~~

The revoked list must come from a trusted control plane with authentication, versioning, and explicit effective timestamps. Never let a token self-assert key status.

### Considering fail-closed during incidents

If a verifier cannot fetch the latest revocation state during an active incident, the system must follow a pre-defined policy. For admin, payment, or sensitive-data endpoints, credentials relying on the affected key may need rejection until state is verified. For lower-risk services, a bounded, pre-approved availability strategy can apply.

Do not automatically switch to fail-open simply because a region lost connectivity to the control plane. That can turn a synchronization failure into a window accepting revoked tokens.

## 6. Permissions and roles change while self-contained JWTs retain stale claims

A JWT access token is typically a snapshot of claims at issuance time. Example token:

~~~json
{
  "sub": "user-123",
  "tenant_id": "tenant-17",
  "roles": ["admin"],
  "scope": "users:read users:write",
  "exp": 1893459600
}
~~~

After the token is issued, the user may have their `admin` role removed or be moved to another tenant. The signed payload does not mutate automatically alongside the database. The signature remains valid until the token expires or an additional policy rejects it.

This is not strictly a replication bug; even if every region sees the same token, snapshot claims remain stale by design. To make permission changes take effect rapidly, combine tokens with dynamic authorization state.

### Common strategies

| Strategy | How it works | Trade-offs |
| --- | --- | --- |
| Short token lifetime | Stale permissions naturally expire with the token | Shrinks stale window but increases token issuance rate |
| Authorization lookup | Service looks up current permissions or status | Faster updates but adds network/cache dependencies |
| Token introspection | Resource Server asks AS whether token is still active | Centralizes state but increases latency and load |
| Subject/session version | Token carries version; service compares with current version | Detects stale tokens via a small lookup |
| Revocation/denylist | Marks token or session as revoked | Effective if state propagates fast enough |
| Sender-constrained token | Binds credential to key/certificate | Reduces theft risk; does not auto-update permissions |

### Authorization version or epoch

A system can store a subject's or session's authorization version. The token carries the version at issuance time:

~~~json
{
  "sub": "user-123",
  "authz_ver": 42,
  "exp": 1893459600
}
~~~

When permissions change, the system increments the current version to 43. Services compare the token's version with the current version. Tokens with version 42 are rejected if policy requires an exact match.

This approach works only if version data is read from a sufficiently fresh source. If each region caches old versions for too long, the propagation problem remains. Versions can be scoped to a subject, tenant, client, or policy domain depending on governance.

Avoid bumping versions for every minor change if it triggers overly broad invalidation. Define version scope and how in-flight tokens are handled.

## 7. Revoking tokens, sessions, and refresh tokens across regions

Several revocation types must be distinguished:

- **Access-token revocation:** the current token is no longer accepted.
- **Refresh-token revocation:** disallowing use of the refresh token to obtain new access tokens.
- **Token-family revocation:** invalidating the entire group of tokens linked to a session or refresh chain.
- **Session revocation:** terminating a login session or device session.
- **Account disablement:** disabling an identity or blocking all new sessions.
- **Key revocation:** ceasing trust in all tokens signed by a revoked key, unless policy explicitly defines exceptions.

RFC 7009 defines the OAuth token revocation endpoint; RFC 7662 defines token introspection for resource servers to query token state. These mechanisms do not dictate the system's replication topology. Organizations must still ensure revocation state reaches regions and is enforced within internal SLAs.

### Denylist by jti or token identifier

A denylist can store revoked token identifiers until the tokens expire. Record keys usually need to pair the issuer and token identifier to avoid cross-issuer collisions.

If the denylist is stored only in one region, requests arriving in another region may not see the update yet. Use replication, event invalidation, or centralized lookup for sensitive requests.

### Logout does not automatically make JWTs vanish

If a self-contained access token remains unexpired and verifiers do not check session/revocation state, a logout in one region does not automatically cause all regions to reject the token. Define what logout means:

- Clearing client-side cookies/tokens only.
- Revoking the refresh token.
- Revoking the entire token family.
- Revoking the session across all regions.
- Adding the access-token identifier to a denylist.
- Incrementing the session/authz version.

Each option has different latency and cost. A UI showing "logged out" does not prove every Resource Server has received the revocation state.

## 8. Propagating changes via events and invalidation

A common pattern is emitting events when keys, permissions, or sessions change. Consumers in each region receive events and update local caches.

Example:

~~~json
{
  "event_id": "evt-9c21",
  "event_type": "SigningKeyRevoked",
  "issuer": "https://identity.example",
  "kid": "signing-k1",
  "version": 108,
  "effective_at": "2026-11-16T12:00:00Z"
}
~~~

A permission-change event may carry the subject or authorization domain, new version, and effective timestamp. Never put private keys, access tokens, or unnecessary sensitive data into events.

### Requirements for event propagation

- **Authenticated producer:** consumers verify the event came from the control plane or an authorized producer.
- **Integrity:** events cannot be modified in transit or inside the broker.
- **Ordering/version:** consumers detect stale, duplicate, or out-of-order events.
- **Idempotency:** reprocessing the same event does not corrupt state.
- **Durability:** events are not lost when consumers are temporarily offline.
- **Retry and dead-letter:** processing failures have retry and alerting mechanisms.
- **Acknowledgement:** acknowledge completion only after state is durably persisted.
- **Reconciliation:** consumers periodically compare versions or snapshots against the source of truth.

Event invalidation reduces latency, yet should not be the sole guarantee of eventual correctness. A reconciliation mechanism is needed to detect missed events or cache drift.

### Versions handle out-of-order events

Suppose Region A receives version 12 and later receives event version 11 due to retries or network delays. The consumer must not overwrite newer state with older data. Apply events only if the version is newer than the stored version, or use sequences/transactions with equivalent rules.

## 9. Control plane and data plane

In multi-region systems, distinguish:

- **Control plane:** where changes to keys, policies, permissions, revocation state, and trust configs are governed and distributed.
- **Data plane:** where live requests arrive and tokens are verified, permissions checked, or business logic executed.

The control plane can publish a new state; the data plane in each region must confirm it has applied that state. Knowing the control plane committed a write does not mean every verifier has received the update.

A distribution status record might include:

| Field | Meaning |
| --- | --- |
| `state_version` | Latest state version |
| `published_at` | Timestamp when control plane published |
| `received_at` | Timestamp when region received data |
| `applied_at` | Timestamp when verifiers actually applied it |
| `source` | State issuing source |
| `effective_at` | Timestamp when policy takes effect |
| `checksum` | Snapshot consistency check if applicable |

For emergency changes, confirm `applied_at` in every region. A dashboard showing only that an event was published is insufficient to prove state is live on the data plane.

## 10. Multi-region: strong consistency or eventual consistency?

Multi-region systems typically balance latency, availability, and consistency. Not every data category requires the same model.

| Data | Potentially suitable model | Reason |
| --- | --- | --- |
| JWKS for scheduled rotation | Eventual consistency with overlap and bounded cache | New keys can be published before use |
| Emergency key revocation | Strong coordination or fast confirmed invalidation | Must rapidly halt acceptance of leaked keys |
| Low-risk read permissions | Bounded eventual consistency | Short lag can be tolerated per policy |
| Admin permissions, funds transfers | Online check or stronger consistency | High cost of stale authorization |
| One-time proof replay cache | Atomic shared state or partitioning routing same key to one place | Two regions must never accept the same proof |
| Audit events | Durable event stream and reconciliation | Decision history must not be lost |

Never claim an entire system is "strongly consistent" merely because one datastore has strong consistency. Caches at gateways, CDNs, service processes, and local replicas can still retain stale state.

### When regions are partitioned

If a region loses connectivity with the control plane or central state store, it cannot be certain whether new changes just occurred. Behavior must follow risk tiers:

- For sensitive decisions, reject or require online verification when state cannot be confirmed.
- For lower-risk operations, allow stale state within a defined time budget.
- When the stale budget is exceeded, transition to restricted mode instead of using caches indefinitely.
- Clearly record which regions are operating with stale state and alert operations.

Availability should never be maintained by silently ignoring revocations or authorization versions.

## 11. Designing latency budgets for each update type

Every state type needs an end-to-end budget, not just a cache TTL.

Example propagation budget for a permission change:

~~~text
change_committed
    -> event_published
    -> event_delivered_to_region
    -> consumer_applied
    -> local_cache_invalidated
    -> next_authorization_check_uses_new_state
~~~

Total time may consist of:

~~~text
propagationDelay =
    publishDelay
    + brokerDeliveryDelay
    + consumerProcessingDelay
    + cacheInvalidationDelay
    + requestVisibilityDelay
~~~

If the system uses polling instead of events, add the polling interval and retry time. If a service maintains a secondary cache, include that cache's TTL or invalidation delay as well.

### Illustrative budget example

Suppose a permission change must take effect within at most 60 seconds:

| Component | Example budget |
| --- | ---: |
| Commit state and publish event | 5 seconds |
| Broker delivery to regions | 10 seconds |
| Consumer application and invalidation | 10 seconds |
| Secondary cache expiry or refresh | 20 seconds |
| Buffer and verification | 15 seconds |
| **Total** | **60 seconds** |

If any component exceeds its budget, the system must alert and enter appropriate restricted behavior. These numbers merely illustrate budget allocation; measure actual latency and set SLOs aligned with risk.

## 12. Observing propagation and detecting stale regions

Latency cannot be managed if the system does not measure it. Monitor both control plane and data plane state.

### Metrics to collect

- Time from state commit to event publication.
- Time for events to reach each region.
- Time for consumers to apply updates and invalidate caches.
- Latest version at the control plane vs. active version in each region.
- Age of JWKS cache and timestamp of last successful refresh.
- Number of requests rejected due to unknown `kid`.
- Number of tokens rejected due to revoked `kid`, revoked `jti`, or authz version mismatch.
- Rate of divergent authorization decisions across regions.
- Number of times verifiers failed to reach the control plane or introspection endpoint.
- Number of regions exceeding their stale budget.

Never write raw access tokens, private keys, or assertions into metrics/logs. Normalized issuer, `kid`, state version, region, decision reason, and timestamps may be recorded per data protection policy.

### Distinguishing event delivered from state applied

A message broker reporting an event delivered does not prove the consumer successfully updated its cache. Track at least:

1. Event published.
2. Event received by consumer.
3. State durably persisted.
4. Cache invalidated or replaced.
5. New requests actually using the new version.

These are distinct milestones and should have corresponding telemetry.

## 13. Testing propagation latency and failures

Testing must not only verify the happy path under normal conditions. Simulate regions receiving late updates, losing events, or holding stale caches.

| Test scenario | Expected result |
| --- | --- |
| New JWKS published while one region holds stale cache | Tokens using new key issued only after pre-publish window or bounded verifier refresh |
| Unknown `kid` appears simultaneously across many requests | Refreshes are coalesced/rate-limited; no JWKS request storm |
| Old public key removed from JWKS while verifier cache unexpired | Normal rotation still verifies old tokens during overlap; compromise incidents enforce revoked-`kid` state |
| Revoke event delivered twice | Consumer handles idempotently without corrupting state |
| Older-version event arrives after newer version | Consumer ignores stale event |
| A region loses broker connectivity | Alerts on stale state; replays events or reconciles when connectivity returns |
| Admin privileges revoked | Sensitive decisions stop relying on old role beyond stale budget |
| Logout in Region A, request arrives in Region B | Behavior matches published revocation SLA; never assume logout auto-syncs |
| Introspection endpoint unavailable | Enforces risk-tier failure policy; never auto-trusts unchecked tokens |
| Two regions receive the same one-time assertion concurrently | Only one region succeeds in recording replay state |
| Clock skew between regions | `exp`, `nbf`, `iat` evaluated under agreed clock policy with monitoring |

Fault injection can be used to delay, reorder, duplicate, or drop events. The goal is confirming the system detects stale state and responds properly, not just testing the happy path.

## 14. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Removing key from JWKS alone for emergency revocation | Verifiers with old caches keep accepting tokens | Maintain revoked-`kid` state and priority invalidation |
| Using one TTL for all cache types | Sensitive permissions stay stale too long or caches are wasted | Set stale budgets per data type and risk tier |
| Assuming event publication means all regions updated | Some consumers may not have received or applied it | Track applied version per region |
| Lacking version/sequence on events | Late old events overwrite newer state | Use versions and reject older updates |
| Using local caches for multi-region replay protection | Same assertion accepted in two regions | Use atomic shared replay state or deterministic partitioning |
| Relying on self-contained access tokens for instant permission changes | Stale permission claims remain valid until `exp` | Introspection, authz version, denylist, or dynamic lookup |
| Logout only clears client-side cookies | Copied tokens remain usable | Revoke sessions/tokens per policy |
| Failing open when control plane disconnects | Revoked tokens/keys/permissions keep being accepted | Failure policies per risk tier and stale budget |
| Ignoring clock drift across regions | `exp`/`nbf` mismatches cause false accepts or rejects | Time synchronization and bounded clock skew |
| Measuring only broker delivery latency | Unknown if caches applied or requests see new state | Measure through applied state and decision path |
| Failing to test partitions and event reordering | Bugs appear only during real outages | Fault injection and reconciliation tests |

## 15. Safe propagation design checklist

**For keys and JWKS**

- Define cache TTL, trusted JWKS source, and refresh schedule per region.
- Pre-publish new public keys before the issuer starts signing with them.
- Retain old public keys during overlap covering maximum token lifetime and clock skew.
- Maintain a dedicated revoked-`kid` mechanism for key compromises.
- Support emergency refresh/invalidation and confirm applied state in every region.
- Rate-limit unknown-`kid` refreshes and never fetch keys from token-controlled URLs.

**For permissions, accounts, and sessions**

- Identify which claims are snapshots and which require dynamic lookup.
- Set stale budgets per action risk level.
- Use authorization versions, introspection, denylists, or lookups when fast revocation is needed.
- Distinguish access token, refresh token, token family, session, and account revocation.
- Ensure logout and account disablement have clear semantics across all regions.
- Never let tokens with sensitive permissions live longer than necessary.

**For events and multi-region**

- Authenticate producers, protect integrity, and restrict publish permissions.
- Use event IDs, versions/sequences, and idempotent consumers.
- Ensure event durability, retries, and dead-letter handling.
- Maintain reconciliation to detect lost events or cache drift.
- Track published, received, applied, and cache-invalidated timestamps.
- Define behavior when partitioned or stale budgets are exceeded.

**For operations**

- Set propagation SLOs per state category.
- Alert on region/version lag and stale age.
- Test delays, duplicates, reordering, lost events, and concurrent requests.
- Choose fail-open/fail-closed based on risk and the decision being protected.
- Never log tokens or secret keys into logs/metrics.
- Maintain runbooks for key compromise, mass revocation, and authorization policy changes.

**Takeaway:** In multi-region systems, a valid signature and an unexpired token do not guarantee that keys, permissions, or sessions remain accepted everywhere. JWKS caches, event delivery, authorization caches, and replication create varying staleness windows. Set risk-based stale budgets, track applied versions per region, use emergency invalidation for compromised keys, and check dynamic authorization state for sensitive actions. Eventual consistency may suit scheduled rotation or low-risk permissions; key revocation, admin privileges, and replay protection require stronger mechanisms and explicit behavior upon disconnect.

### Reference standards

- **RFC 7517 — JSON Web Key (JWK):** JWK, JWKS, and key attributes.
- **RFC 7519 — JSON Web Token (JWT):** time claims, issuer, audience, and token identifiers.
- **RFC 8725 — JSON Web Token Best Current Practices:** JWT verification, algorithms, and trusted keys.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking access tokens and refresh tokens.
- **RFC 7662 — OAuth 2.0 Token Introspection:** querying token status from the Authorization Server.
- **RFC 9111 — HTTP Caching:** cache directives, freshness, and revalidation applied to HTTP JWKS distribution.
- **RFC 8693 — OAuth 2.0 Token Exchange:** issuing tokens by audience, actor, and delegation across services.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** recommendations for reducing token risks and protecting authorization flows.
