# Operations Checklist

> **Chapter:** Opaque Token Summary  
> **Lesson:** Operations Checklist  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Goal:** Standardize bringing OAuth 2.0 opaque access tokens to production and operating them safely throughout their lifecycle. The checklist covers Authorization Server, OAuth Client, Resource Server, introspection, scope, audience, expiration, revocation, caching, resilience, observability, incident response, deployment, and periodic checks.

An opaque access token is typically a reference to state managed by the Authorization Server. The Resource Server verifies the token through the introspection endpoint, then applies audience, scope, and domain authorization policies. This architecture centralizes token state but places the Authorization Server and network in the request verification path.

Good operations must maintain three properties simultaneously:

1. **Right trust:** the token is verified by the right issuer/AS, the right resource, and the right profile.
2. **Right freshness:** active, expiration, and revocation state are no older than the approved risk limit.
3. **Right failure behavior:** when verification is not possible, the system does not synthesize a principal or open access.

The checklist below is used to prepare for go-live, verify after changes, and conduct periodic reviews. Thresholds for latency, cache TTL, revoke lag, availability, and capacity must come from the system's SLO/threat model; there is no single default number that fits every environment.

## 1. Operational Principles

~~~mermaid
flowchart TD
    C[OAuth Client] -->|Client authentication and token request| AS[Authorization Server]
    AS -->|Opaque access token| C
    C -->|Bearer over TLS| RS[Resource Server]
    RS -->|Authenticated introspection request| AS
    AS -->|Active state and profile metadata| RS
    RS --> V{Profile, audience, expiry, scope valid?}
    V -->|No| D[Deny request]
    V -->|Yes| A[Domain authorization]
    A -->|Allowed| OK[Execute API operation]
    A -->|Denied| D
~~~

- Opaque tokens are not automatically more secure than JWTs. Security depends on token entropy, transport, storage, caller authentication, validation, and authorization.
- The Client treats every access token as an opaque credential; do not decode, log, or send tokens in URLs.
- The Resource Server trusts introspection responses only from the configured Authorization Server and authenticates its own caller identity.
- active=true is a necessary condition, not sufficient. The RS must also check audience, expiration, token profile, scope, and domain permissions.
- Do not fall back from opaque introspection to JWT validation or vice versa when the chosen path encounters an error.
- Do not turn timeouts/HTTP 5xx into active=false. That is an unverifiable state.
- Caches may only retain verified state within the approved freshness budget.
- A revoked token does not mean every replica immediately receives the new state; propagation and cache lag must be measured.
- Do not log raw tokens, bearer tokens, refresh tokens, client secrets, or raw introspection bodies.
- Every change to token profile, scope, audience, caller credentials, cache policy, and AS endpoints is a security-relevant change.

## 2. System Map and Accountable Owners

Before production, establish an inventory with an owner for each component:

| Component | Owner to Identify | Primary Responsibilities |
|---|---|---|
| Authorization Server | Identity/security platform | Issuer, token issuance, introspection, revocation, Client registry |
| Resource Server | API/service team | Bearer extraction, introspection, token validation, authorization |
| OAuth Client | Workload/application owner | Client credentials, token acquisition/caching, rotation |
| Database | Data/platform operations | Authorization state, backup, restore, replication, retention |
| Secret manager/KMS | Security/platform operations | Secret, certificate, encryption key lifecycle |
| Network/TLS | Platform/network team | Routing, DNS, egress, trust roots, mTLS |
| Observability | SRE/platform | Metrics, logs, traces, alerts, dashboards |
| Risk/policy owner | Product/security owner | Scope, audience, revoke budget, degraded behavior |
| Incident commander | On-call rotation | Triage, containment, communication, recovery |

### 2.1. Required Documentation

- [ ] Diagram of AS, Clients, RS, gateways, databases, caches, and network zones.
- [ ] List of issuer, introspection URI, revocation URI, and metadata endpoints.
- [ ] List of OAuth Clients, owners, grant types, resource audiences, and scopes.
- [ ] List of Resource Server callers permitted to introspect.
- [ ] Token profile version and AS–RS contract version.
- [ ] Data classification for claims/introspection metadata.
- [ ] SLOs, error budgets, revoke-lag budget, and dependency budgets.
- [ ] Runbooks, escalation paths, backup/restore, and rollback plans.
- [ ] ADR documenting why opaque tokens are used along with evaluated alternatives.

Do not store raw tokens in inventories, ADRs, tickets, or runbooks.

## 3. Authorization Server Readiness

The AS is the authority for token issuance and active state. If the AS is unavailable, the RS may be unable to verify new tokens or cache misses.

### 3.1. Issuer and Endpoints

- [ ] Issuer is a stable canonical URL and uses HTTPS in production.
- [ ] Issuer is not inferred from untrusted Host or forwarded headers.
- [ ] Token endpoint, introspection endpoint, and revocation endpoint have exact URLs.
- [ ] Discovery metadata, if enabled, publishes the right issuer and endpoint URLs.
- [ ] DNS, certificates, routing, and failover have been tested from each RS network zone.
- [ ] Management/health endpoints are exposed per a dedicated policy.
- [ ] Clients are not allowed to arbitrarily choose introspection URLs or issuers.

### 3.2. Introspection Endpoint

- [ ] Endpoint accepts requests only from approved workloads/clients.
- [ ] Caller authentication is mandatory and follows least privilege.
- [ ] Each RS's caller identity has its own owner and credential.
- [ ] Requests use HTTPS; verify certificate chain and hostname.
- [ ] Content type and request size are bounded.
- [ ] Rate limits/quotas protect against token probing and unique-token spray.
- [ ] Responses contain only metadata the RS actually needs.
- [ ] Unauthorized callers are distinguished from inactive tokens.
- [ ] Introspection responses are not written into access logs or APM body capture.

### 3.3. Availability and Capacity

- [ ] AS has replicas/HA aligned with the SLO.
- [ ] Introspection workload is capacity-planned separately from token issuance.
- [ ] Database connection pool and query latency are monitored.
- [ ] Autoscaling uses appropriate metrics, not solely CPU.
- [ ] Load tests include warm cache, cold cache, bursts, and unique-token spray.
- [ ] Overloaded AS returns controlled errors; no unbounded queuing.
- [ ] Circuit breakers/load shedding do not distort token semantics.
- [ ] DR region and dependency failover have been rehearsed.

Token issuance typically occurs during login/refresh; introspection can occur on many API requests. Do not use token endpoint QPS as a proxy for introspection capacity.

## 4. OAuth Client Registration and Lifecycle

Each Client is a security identity. Registration must clearly limit what it is allowed to do.

### 4.1. Registration

- [ ] Client ID is stable and contains no PII.
- [ ] Owner, business purpose, environment, and contact are recorded.
- [ ] Grant types include only those the Client genuinely needs.
- [ ] Allowed scopes are a minimal allowlist.
- [ ] Resource/audience is restricted to target APIs.
- [ ] Client authentication method fits the threat model.
- [ ] Exact-match Redirect URI and PKCE are enforced if it is an Authorization Code public Client.
- [ ] Clients are disabled when workloads retire or owners no longer confirm them.
- [ ] Do not share one Client ID/secret across all microservices.

### 4.2. Client Credentials

- [ ] Client secrets have high entropy and are generated by a secure random source.
- [ ] Secrets are stored in a secret manager or workload identity provider.
- [ ] AS stores only verifiers/hashes via an appropriate mechanism.
- [ ] Secrets do not reside in source code, images, ConfigMaps, command history, or CI output.
- [ ] Creation date, rotation deadline, and owner exist.
- [ ] Credential rotation procedure with bounded overlap exists if supported by the AS.
- [ ] Old credentials are revoked after rollout completes.
- [ ] Client authentication failures have metrics/alerts.

For workloads capable of using private_key_jwt or mTLS, evaluate those methods instead of shared client secrets. Do not treat a private network as proof of Client authentication.

### 4.3. Token Acquisition on the Client

- [ ] Client calls the token endpoint only over TLS.
- [ ] Client sends the right grant type and requested scopes.
- [ ] Client stores access tokens in memory/secure storage per threat model.
- [ ] Client uses expires_in or trusted response metadata to compute refresh timing.
- [ ] Refresh/acquisition has a safety margin and jitter.
- [ ] Concurrent refreshes are coalesced to prevent token endpoint storms.
- [ ] Retries are bounded and distinguish transient errors from invalid_client/invalid_scope.
- [ ] Tokens do not appear in URLs, logs, crash dumps, or analytics.
- [ ] Access tokens are sent only to granted resources/audiences.
- [ ] Refresh tokens, if issued by the grant, are sent only to the AS token endpoint.

## 5. Token Profile and Policy

The AS–RS contract must define which metadata is mandatory, which data types are accepted, and behavior when fields are missing.

### 5.1. Minimum Profile

| Field/Policy | Question to Answer |
|---|---|
| active | Does the AS confirm the token is still active? |
| iss/AS identity | Which authority issued the token? |
| aud | Which Resource Server/resource is the token intended for? |
| exp | When does the token expire? |
| scope | Which grants were issued to the token? |
| client_id | Which Client requested the token? |
| sub | Does the subject represent a user, workload, or principal? |
| token class | Access token or another credential type? |
| tenant/context | Is there additional tenant metadata that must be checked? |
| sender constraint | Is DPoP/mTLS proof required? |

RFC 7662 defines the introspection response and active flag; it does not require every AS to return every custom field for every profile. If the RS needs aud, exp, tenant, or token class, the AS–RS contract must specify it explicitly.

### 5.2. Profile Acceptance

- [ ] Token class is confirmed as access token.
- [ ] Missing active, mistyped active, or active=false is rejected.
- [ ] Missing/mistyped required audience is rejected.
- [ ] Wrong audience is rejected.
- [ ] Missing/mistyped required exp or expired token is rejected.
- [ ] Scope is parsed per contract; do not guess delimiters.
- [ ] Subject/client semantics are clear for each grant.
- [ ] Unknown critical metadata is not interpreted via permissive defaults.
- [ ] Issuer/resource/profile version are in trusted configuration.
- [ ] Token format is only a routing hint per the AS contract; Clients do not choose validators.

### 5.3. Scope

- [ ] Scopes have a naming convention and owners.
- [ ] Each scope is bound to specific actions/resources.
- [ ] Clients request only registered scopes.
- [ ] RS uses exact matching.
- [ ] AND/OR semantics of multiple scopes are documented.
- [ ] Read scope does not implicitly include write/admin.
- [ ] Do not use arbitrary prefix matching.
- [ ] Do not union authorities across multiple tokens or cached principals.
- [ ] Scope changes have backward compatibility and regression tests.

### 5.4. Audience/Resource

- [ ] Each API verifies the right expected audience/resource.
- [ ] Audience is not taken from caller-controlled request headers/queries.
- [ ] Tokens for payments-api cannot be used at orders-api.
- [ ] Broad-audience tokens are explicitly approved and have blast-radius analysis.
- [ ] Resource-specific tokens/scopes are preferred when appropriate.
- [ ] Cache is partitioned by AS, resource audience, and policy version.
- [ ] Audience changes are rolled out synchronously between AS/RS.

### 5.5. Expiration and Clock

- [ ] Access token lifetime fits risk and use case.
- [ ] RS checks expiration on every validation/cache hit.
- [ ] Clock synchronization/NTP is monitored.
- [ ] Clock skew/leeway is clearly defined and bounded.
- [ ] Cache entries do not exceed exp minus safety margin.
- [ ] Client refreshes earlier than expiry rather than waiting for the token to expire.
- [ ] Expiration boundary tests use fake clocks where possible.

## 6. Bearer Token Handling

An opaque access token remains a bearer credential without a sender constraint. Anyone holding the token can present it within its granted lifetime and scope.

- [ ] Tokens are transmitted only in the Authorization: Bearer header.
- [ ] Do not transmit tokens in query strings, URL paths, or referrers.
- [ ] TLS is mandatory from Client to Gateway/RS and RS to AS.
- [ ] Proxies/gateways do not log the Authorization header.
- [ ] Tokens are not placed into exception messages.
- [ ] Tokens do not appear in metrics labels, trace attributes, or support tickets.
- [ ] Browser storage/Cookie design has its own threat model.
- [ ] If automatically sent cookies are used, CSRF protection is designed appropriately.
- [ ] Token theft/replay threats are assessed.
- [ ] DPoP or certificate-bound access tokens are considered when bearer replay risk is high.

DPoP/mTLS proof must be checked on actual requests at the RS. Using mTLS for the RS to authenticate with the AS during introspection does not automatically make Client-side access tokens sender-constrained.

## 7. Introspection Contract and Resource Server Validation

The RS must not create an authenticated principal just because the AS endpoint returns HTTP 200. It must verify response contents per the profile.

### 7.1. Request Path

- [ ] RS calls the right trusted introspection endpoint.
- [ ] RS authenticates with its own credential.
- [ ] Token is sent intact in the request body per protocol.
- [ ] Do not send refresh tokens to Resource APIs.
- [ ] Do not allow external callers to control endpoints/credentials.
- [ ] Do not retry invalid tokens as transient errors.

### 7.2. Response Validation

- [ ] HTTP response is parsed per schema/profile.
- [ ] active must be boolean true.
- [ ] Required audience must match the RS.
- [ ] exp must be valid and unexpired.
- [ ] Token class/profile must be correct.
- [ ] Scopes are normalized per contract.
- [ ] Subject/client identity is namespaced by issuer when needed.
- [ ] Tenant, ownership, and business policy are checked at the domain layer.
- [ ] Sender proof is checked if the token is bound.
- [ ] Create the principal/authentication only after all validations pass.

### 7.3. Do Not Merge Failure Modes

| Failure | Meaning | Handling |
|---|---|---|
| HTTP 200, active=false | AS confirms token is inactive | Reject credential; typically 401 invalid_token |
| active=true, wrong audience | Token is not intended for RS | Reject credential |
| active=true, missing scope | Valid credential but insufficient permissions | 403 insufficient_scope |
| RS caller 401/403 at AS | RS-to-AS authentication/authorization failure | Dependency/security alert |
| Timeout, DNS, TLS, 429, AS 5xx | Unable to verify current state | Fail closed; dependency error per API contract |
| Malformed response/missing required field | Invalid contract or AS response | Reject; alert contract failure |

Timeout does not prove an inactive token. If API mapping uses 503 for dependency unavailable, keep semantics stable so Clients do not futilely refresh/re-login.

### 7.4. One Token Follows One Validation Path

- [ ] Classifier resides server-side.
- [ ] Unknown tokens are rejected.
- [ ] Invalid JWTs do not fall back to introspection.
- [ ] Unavailable opaque introspection does not fall back to JWT.
- [ ] JWKS failure does not convert tokens to opaque.
- [ ] No permissive default principal.
- [ ] Tests have call counters proving exactly one validator is invoked.

## 8. Authorization After Authentication

Introspection returns token information; the application must still decide whether the specific request is permitted to execute.

- [ ] Routes/methods have clear policies.
- [ ] Exact-match scope for operations.
- [ ] Client principals are not treated as end-users when using Client Credentials.
- [ ] Tenant membership is verified.
- [ ] Object ownership/relationships are verified at the domain layer.
- [ ] Queries/repositories have tenant filters, not just controller checks.
- [ ] Admin actions require dedicated permissions.
- [ ] Default deny for undeclared routes/methods.
- [ ] 401, 403, 404, and dependency errors have consistent semantics.
- [ ] Rejected requests produce no database writes, events, or downstream side effects.

## 9. Revocation Operations

Revocation is a state change at the AS; observable effectiveness at the RS also depends on caching, replication, and propagation.

### 9.1. Revoke Procedure

- [ ] Identify tokens/sessions/grants/clients to revoke.
- [ ] Revoke caller is authenticated and authorized.
- [ ] Revoke the exact token/authorization scope without accidentally deleting other grants.
- [ ] Write safe audit events containing no raw tokens.
- [ ] AS persistence commit succeeds.
- [ ] Invalidation events are emitted if the system uses events.
- [ ] RS caches are purged or wait out hard TTL per policy.
- [ ] Synthetic probes confirm the token is denied.
- [ ] Outcome and propagation time are recorded.

RFC 7009 allows the revocation endpoint to respond with success to prevent token probing; HTTP 200 is not the sole proof that every RS has stopped accepting the token.

### 9.2. Revocation Budget

Clearly define:

- When revocation begins being recorded.
- AS commit duration.
- Event propagation duration.
- Largest remaining cache hard TTL.
- Database/region replication lag.
- Time until every RS denies the token.
- Behavior when event delivery or cache purge fails.

Actual revocation lag must stay within the approved risk budget. If cache TTL is longer than the revoke requirement, the architecture does not meet requirements despite using opaque tokens.

### 9.3. Different Types of Revocation

- Token revoke: invalidates a specific token.
- Authorization/grant revoke: invalidates related permissions or grants.
- Client disable: prevents the Client from requesting new tokens and applies policy to existing tokens.
- User/session disable: affects authorizations bound to the identity/session.
- Client secret rotation: prevents old credentials from authenticating the Client.

Do not assume the operations above share identical semantics; the AS must define impact scope and tests.

## 10. Introspection Cache Operations

Caching reduces remote calls but reduces freshness. This is a security policy, not just a performance setting.

### 10.1. Cache Rules

- [ ] Cache only valid verified responses.
- [ ] Positive TTL has a hard upper bound.
- [ ] TTL does not exceed token exp minus safety margin.
- [ ] TTL does not exceed the approved revoke-lag budget.
- [ ] Cache hits do not reset the hard freshness deadline.
- [ ] Negative cache TTL is short and evaluated against token probing/issuance timing.
- [ ] Do not cache malformed responses or dependency failures as inactive.
- [ ] Cache entries have bounded size/eviction.
- [ ] Cold-cache and stampede behaviors are tested.

### 10.2. Cache Key

Cache keys must bind to the credential and trust context. A keyed HMAC fingerprint may be used:

~~~text
cacheKey = HMAC(
  cacheKeySecret,
  trustedIssuer + resourceServerClient
  + expectedAudience + profileVersion
  + policyVersion + rawAccessToken
)
~~~

- Do not use subject or client_id as the cache key.
- Do not use raw tokens as cache keys visible in logs/debug tools.
- Do not log the HMAC fingerprint or put it in metric labels.
- The secret used for cache-key HMAC has its own lifecycle.
- Separate cache namespaces across environments, issuers, RSs, and audiences.

### 10.3. TTL Calculation

~~~text
positiveTTL = min(
  configuredHardMaxTTL,
  tokenExpiration - now - safetyMargin,
  approvedRevocationLagBudget
)
~~~

If the profile requires exp but the field is missing/mistyped, do not create a positive cache entry. Use monotonic time/Ticker for elapsed TTL when supported by the implementation; use a trusted wall clock to check exp.

### 10.4. Cache Invalidation

- [ ] Revoke events are authenticated and replay-protected.
- [ ] Events have ordering/versioning or idempotent handling.
- [ ] Purge target tokens/authorizations across all necessary caches.
- [ ] Event loss has a recovery/reconciliation path.
- [ ] Multi-region cache invalidation is measured.
- [ ] Without event guarantees, hard TTL remains the upper bound of stale state.
- [ ] Cache outages do not result in fail-open.

### 10.5. Cache When AS Is Unavailable

Only use a cache entry if it remains within the approved freshness budget and policy permits degraded operation. Cache misses or entries past freshness when the AS is unavailable must fail closed. Do not extend TTLs to mask outages.

## 11. Resilience and Dependency Protection

### 11.1. Network/HTTP Client

- [ ] Connect timeout is configured.
- [ ] Response/read timeout is configured.
- [ ] Total deadline does not exceed the request budget.
- [ ] Connection pool and pending queue are bounded.
- [ ] TLS trust/hostname verification is enabled.
- [ ] DNS resolution/failover is tested.
- [ ] Cancellation propagates when the client request disconnects.
- [ ] Response size and parsing limits are set.

### 11.2. Retry

- [ ] Retry only for classified transient failures.
- [ ] Retry count is bounded.
- [ ] Backoff/jitter prevents synchronized retries.
- [ ] Retries do not exceed the API deadline.
- [ ] Do not retry active=false, invalid client, or insufficient scope.
- [ ] Retry budget is factored into AS capacity.
- [ ] Token endpoint retries do not cause a refresh storm.

### 11.3. Circuit Breaker and Bulkhead

- [ ] Introspection dependency has a bulkhead/concurrency limit.
- [ ] Circuit breaker has tested thresholds and half-open behavior.
- [ ] Load shedding protects the AS under overload.
- [ ] Do not use liveness to restart the entire fleet due to an AS outage.
- [ ] Readiness policies do not unintentionally mark all RSs unready.
- [ ] Open circuits must not be interpreted as invalid tokens.
- [ ] Without verified state, protected requests fail closed.

### 11.4. Timeout Budget

The total budget must stay within the request deadline:

~~~text
requestDeadline =
  gatewayBudget
  + introspectionBudget
  + domainAndDatabaseBudget
  + responseBudget
~~~

Actual allocation needs margin for queueing, TLS handshakes, retries, and tail latency. Do not add p50s to infer p99.

## 12. Database, Persistence, and Consistency

- [ ] Authorization state is persisted if required by the deployment.
- [ ] Registered Client records are versioned and audited.
- [ ] Database schema matches the AS version.
- [ ] Migrations run under a dedicated role.
- [ ] Runtime DB role follows least privilege.
- [ ] Connection pools, lock waits, and query latency have dashboards.
- [ ] Backups are encrypted and access-restricted.
- [ ] Restores are rehearsed.
- [ ] Replication lag is monitored.
- [ ] Cleanup does not delete needed active/revocation records.
- [ ] Retention aligns with audit/legal requirements.
- [ ] Restoring an old snapshot does not reactivate revoked tokens without reconciliation.

### 12.1. Restore and Revoked State

An important risk is restoring a database snapshot from before a revocation. If old active states are restored, revoked tokens may introspect as active again. The DR procedure needs to:
- Record snapshot timestamp and replication watermark.
- Reconcile revocation/tombstone events after the snapshot.
- Rotate/revoke token populations if state cannot be proven.
- Keep the system fail closed until validation state is trustworthy.
- Test restore scenarios in DR drills.

## 13. TLS, Workload Identity, and Sender Constraints

### 13.1. TLS

- [ ] Client→Gateway/RS uses TLS.
- [ ] RS→AS introspection uses TLS.
- [ ] Certificate chain/hostname is verified.
- [ ] Trust stores are updated under control.
- [ ] Certificate expiry alerts exist.
- [ ] Do not disable TLS verification to mitigate incidents.
- [ ] Internal traffic is not treated as trusted merely because of private IPs.

### 13.2. Resource Server Caller Identity

- [ ] Each RS has its own identity.
- [ ] Credentials follow least privilege.
- [ ] Credential rotation has overlap and rollback.
- [ ] AS authorizes RSs by resource/profile.
- [ ] Caller auth failures have dedicated alerts.
- [ ] If using mTLS, verify client certificates and certificate lifecycle.

### 13.3. Sender-Constrained Access Tokens

If bearer replay risk is high, evaluate:
- mTLS-bound access tokens: RS verifies certificate binding per profile.
- DPoP: RS verifies proof signature, method, target URI, timestamp, and nonce/replay identifier per profile.

Proofs must be verified on every applicable request. Using mTLS solely for the RS to authenticate with the AS does not make Client-side access tokens sender-constrained.

## 14. Token Entropy, Storage, and Data Privacy

- [ ] Tokens are generated using a CSPRNG.
- [ ] Entropy is sufficient for the threat model and token lifetime.
- [ ] Do not use sequential IDs, timestamps, usernames, or unsuitable UUIDs as bearer secrets.
- [ ] Token lookup/storage scheme is reviewed against the breach model.
- [ ] Database access is restricted and audited.
- [ ] Encryption-at-rest and backup protection are enabled per policy.
- [ ] Tokens contain no PII or unnecessary internal metadata.
- [ ] Introspection responses return only metadata needed by the RS.
- [ ] Raw tokens do not appear in logs, traces, metrics, analytics, crash dumps, or tickets.
- [ ] APM/HTTP debug capture is configured to redact Authorization and request bodies.

Opaque tokens reduce claims readable directly from the token string; they do not automatically remove data from the AS database, introspection responses, or downstream systems.

## 15. Observability and Dashboards

### 15.1. Minimum Metrics

| Metric | Used to Track |
|---|---|
| token_issuance_requests_total | Token endpoint volume |
| token_issuance_failures_total | invalid_client/grant/scope |
| introspection_requests_total | Introspection volume |
| introspection_duration_seconds | p50/p95/p99 latency |
| introspection_outcomes_total | active/inactive/unavailable |
| introspection_caller_auth_failures_total | RS-to-AS credential errors |
| revocation_requests_total | Revoke activity |
| revocation_propagation_seconds | Time until RS deny |
| introspection_cache_hits_total | Cache hits |
| introspection_cache_misses_total | Cache misses |
| validation_unavailable_total | AS/network/DB unavailable |
| authorization_denials_total | Scope/audience/domain denials |
| oauth_client_secret_rotation_due | Credential lifecycle |

Use low-cardinality labels such as service, environment, outcome class, and approved client registration ID. Do not label tokens, subjects, emails, high-cardinality tenant IDs, or fingerprints.

### 15.2. Dashboards

- [ ] AS token endpoint QPS/errors/latency.
- [ ] AS introspection QPS/errors/latency.
- [ ] RS introspection latency by region/service.
- [ ] active=false and unavailable separated.
- [ ] RS caller authentication failures.
- [ ] Cache hit/miss/eviction/entry age.
- [ ] Revocation propagation distribution.
- [ ] 401 invalid_token and 403 insufficient_scope.
- [ ] DB connection pool, replication lag, and query latency.
- [ ] TLS/certificate expiry.
- [ ] Secret rotation status.
- [ ] AS saturation and circuit breaker state.

### 15.3. Logs and Traces

Safe attributes may include:
- request/correlation ID.
- service/route template.
- token validation path.
- validation outcome enum.
- AS dependency status class.
- configured expected resource audience.
- authorization denial reason enum.
- duration/cache result.

Do not log raw tokens, Authorization headers, client secrets, refresh tokens, authorization codes, or full introspection responses. Subject/tenant may only be logged if permitted by data policy and with appropriate masking/retention.

## 16. Capacity Planning and Performance

### 16.1. Estimating Introspection QPS

\[
Q_{AS} \approx \sum_{i=1}^{n} R_i \times (1-H_i) + Q_{retry}
\]

Where:
- \(R_i\): authenticated request rate at Resource Server i.
- \(H_i\): cache hit ratio of RS i.
- \(Q_{retry}\): additional calls due to retries, stampedes, and recovery.

The formula is only an estimate. Unique-token spray, cold starts, and simultaneous deploys can sharply reduce the hit ratio.

### 16.2. Load Scenarios

- [ ] Warm cache with baseline traffic.
- [ ] Cold cache after rolling restart.
- [ ] Token issuance burst.
- [ ] Introspection burst.
- [ ] Unique-token spray.
- [ ] Gradually increasing AS latency.
- [ ] AS 429/5xx/timeout.
- [ ] Database slowdown/outage.
- [ ] Cache outage/eviction.
- [ ] Multi-region failover.
- [ ] Secret/certificate rotation under traffic.
- [ ] Client retry/refresh storm.

### 16.3. Indicators to Measure

- API p50/p95/p99 and throughput.
- AS introspection p50/p95/p99 and QPS.
- Cache hit ratio and entry age.
- Pool wait, active connections, pending requests.
- RS threads/CPU/heap or reactive pending work.
- Error taxonomy and recovery time.
- Revocation lag distribution.
- AS database query/lock/replication metrics.

### 16.4. Fair Comparison with JWT

When evaluating token architectures, benchmark JWT and opaque under the same traffic, security policy, audience/scope checks, regions, cache states, and API workloads. Do not compare JWT with audience validation enabled against opaque that only checks active.

## 17. Multi-Region and Disaster Recovery

- [ ] Issuer strategy remains stable during failover.
- [ ] RS knows trusted AS endpoints/regions.
- [ ] Database replication consistency is documented.
- [ ] Revocation propagation across regions is measured.
- [ ] Cache invalidation has clear region scope.
- [ ] DNS/failover TTL does not exceed the recovery objective.
- [ ] Backup/restore has a runbook.
- [ ] Snapshot rollback does not reactivate revoked tokens.
- [ ] Regional isolation/failure is rehearsed.
- [ ] When authorization state cannot be determined, the system fails closed.
- [ ] DR exercises verify token issuance, introspection, revocation, and API authorization after recovery.

Do not assume two regions share the same state just because they run the same database product. Replication mode, lag, and failover semantics must be verified.

## 18. Deployment and Change Management

### 18.1. AS Changes

- [ ] Contract/schema changes have versioning and compatibility plans.
- [ ] Token format/issuer/audience/scope changes are reviewed.
- [ ] Client registrations are migrated under control.
- [ ] DB migrations are backward-compatible within the rollout window.
- [ ] Introspection responses do not drop fields required by older RSs.
- [ ] Token generator/customizer changes have regression tests.
- [ ] Canaries and rollbacks have owners.

### 18.2. RS Changes

- [ ] Validator strictness is tested with positive/negative fixtures.
- [ ] Do not add fallback paths.
- [ ] Audience/scope changes have a route matrix.
- [ ] Timeout/cache settings are checked against SLO/revoke budgets.
- [ ] Mixed-version replicas are tested.
- [ ] Metrics/error mappings do not change unexpectedly.
- [ ] Rollback does not lower security policy beyond risk acceptance.

### 18.3. Release Gates

- [ ] Contract tests pass.
- [ ] Raw Bearer integration tests pass.
- [ ] Revocation/freshness tests pass.
- [ ] AS outage/timeout tests pass.
- [ ] No token/secret leak tests pass.
- [ ] Load/cold-cache tests pass.
- [ ] Mixed-version tests pass.
- [ ] Dashboards/alerts/runbooks ready.
- [ ] Security and service owners approve.
- [ ] Rollback/sunset conditions documented.

## 19. Error Semantics and Client Behavior

| API Outcome | Meaning | Client Behavior |
|---|---|---|
| 401 invalid_token | Token invalid/inactive/expired or profile rejected | May request a new token per policy; do not retry requests indefinitely |
| 403 insufficient_scope | Token active but missing grant | Do not refresh repeatedly; request appropriate grant/scope via approved flow |
| 403 domain denial | Scope present but tenant/object/business policy denies | Do not swap tokens to bypass |
| 503 dependency unavailable | RS lacks fresh verified state due to AS/network dependency | Retry with backoff per contract; do not assume token is definitely invalid |
| 429 rate limited | AS/RS quota exceeded | Respect Retry-After/backoff if provided |
| 5xx internal/dependency | Service error | Bounded retry, correlation ID, do not leak token |

Final status mapping depends on the API contract. It is mandatory to distinguish invalid tokens from the inability to validate and prevent Clients from causing a refresh storm during an AS outage.

## 20. Incident Response: Suspected Token Compromise

### 20.1. Containment

1. Identify token type, issuer, Client, resource audience, and suspected compromise time using safe metadata.
2. Do not ask the incident reporter to send raw tokens via ticket/chat.
3. Revoke the token or related authorization per AS capabilities.
4. If Client credentials are compromised, disable/rotate credentials and evaluate issued tokens.
5. Purge/invalidate positive caches or wait out hard TTL per policy.
6. Block abuse patterns/rate limit if replay is ongoing.
7. Keep the system fail closed if state cannot be verified.

### 20.2. Investigation

- [ ] Identify leak source: logs, traces, browser storage, CI, crash dumps, support tickets, or endpoints.
- [ ] Identify which resources saw token replay.
- [ ] Identify accessible scopes/audiences and data/actions.
- [ ] Inspect introspection/audit logs using safe request IDs.
- [ ] Determine actual cache/revocation lag.
- [ ] Determine whether client secrets leaked alongside the token.
- [ ] Preserve audit evidence per retention policy.
- [ ] Do not copy tokens into incident reports.

### 20.3. Recovery

- [ ] Credential/token populations rotated/revoked across the right scope.
- [ ] All RS replicas/regions received policy/cache invalidation.
- [ ] Synthetic probes confirm the token is denied.
- [ ] Clients issued new tokens via trusted flows.
- [ ] Secret source, log redaction, and access policies remediated.
- [ ] Regression tests/canaries added.
- [ ] Incident report records impact, root cause, revoke lag, and remediation without secrets.

## 21. Incident Response: AS Introspection Outage

### 21.1. Triage

Collect service/version/region, time window, introspection status classes, latency, circuit state, pool saturation, and DB health. Use correlation IDs and synthetic requests; do not extract raw bearer tokens from user requests.

### 21.2. Decision Table

| State | Action |
|---|---|
| AS slow but within deadline | Keep bounded concurrency; monitor tail latency |
| AS 429 | Respect quota/backoff; load shed if needed |
| AS 5xx/timeout | Fail closed for requests without fresh verified state |
| RS caller 401/403 | Check credentials/policy; do not rotate user tokens |
| DB unavailable | Restore AS persistence; do not return active=true by default |
| Cache entry within freshness | Use only if degraded policy is approved |
| Cache miss/expired TTL | Reject/dependency error per API contract |
| Recovery | Verify active/inactive/revoked state and revoke probes before opening full traffic |

### 21.3. Avoiding Outage Amplifiers

- Do not restart all RSs via liveness probes tied to the AS.
- Do not retry indefinitely.
- Do not increase cache TTL during an incident without risk approval.
- Do not fall back to a JWT validator.
- Do not map dependency outages to invalid_token for every request.
- Do not expose the introspection endpoint publicly for “quick debugging.”

## 22. Daily, Weekly, and Monthly Operations

### 22.1. Daily Checks

- [ ] AS/RS error rates and latencies within SLO.
- [ ] Introspection caller authentication failures not abnormal.
- [ ] Cache hit/miss/entry age within baseline.
- [ ] Revocation synthetic probes pass.
- [ ] No token/secret canaries in logs/traces.
- [ ] Databases/connection pools not saturated.
- [ ] No unplanned impending certificate/secret expirations.
- [ ] Alerts have owners and are not muted outside change windows.

### 22.2. Weekly Checks

- [ ] Review top Client registrations by usage/failures.
- [ ] Review scope/audience changes.
- [ ] Review token issuance/introspection QPS trends.
- [ ] Review 401/403/503 taxonomy.
- [ ] Inspect sample audit trails and redaction.
- [ ] Inspect cache/revoke lag distribution.
- [ ] Review pending credential rotations.
- [ ] Review unusual token spray/client auth failures.

### 22.3. Monthly Checks

- [ ] Re-certify Client owners and purposes.
- [ ] Disable stale registrations.
- [ ] Review scopes for least privilege.
- [ ] Review token lifetimes and revoke budgets.
- [ ] Test secret/certificate rotation.
- [ ] Test database backup/restore or review DR evidence.
- [ ] Review AS capacity and growth forecasts.
- [ ] Review multi-region consistency.
- [ ] Re-run threat model upon resource/grant changes.
- [ ] Review incidents, near misses, and regression coverage.

### 22.4. Quarterly Exercises

- [ ] AS outage/region failover.
- [ ] Client secret compromise drill.
- [ ] Token leakage/revocation drill.
- [ ] Restore snapshot containing revocation tombstones.
- [ ] Unique-token spray/load test.
- [ ] Security review of scope/audience/client inventory.
- [ ] Certificate trust rotation.
- [ ] Validate runbooks and escalation contacts.

## 23. Go-Live Checklist

### 23.1. Identity and Trust

- [ ] Issuer is canonical and trusted.
- [ ] AS/RS/Client identities are separated.
- [ ] Introspection caller authentication and authorization.
- [ ] TLS/hostname verification.
- [ ] Token entropy/storage reviewed.
- [ ] Unknown/malformed tokens rejected.
- [ ] No fallback between validation paths.

### 23.2. Token Policy

- [ ] Token class/profile explicit.
- [ ] Audience mandatory per resource.
- [ ] Expiration mandatory per profile.
- [ ] Scope allowlist/least privilege.
- [ ] Tenant/object authorization.
- [ ] Sender constraints if required by threat model.
- [ ] Token lifetime and refresh cadence reviewed.

### 23.3. Revocation/Cache

- [ ] Revoke-lag budget approved by risk owner.
- [ ] Positive cache hard TTL is bounded.
- [ ] Cache hits do not extend hard TTL.
- [ ] Cache keys do not rely on subject/client ID.
- [ ] Invalidation/reconciliation tested.
- [ ] AS outage after TTL fails closed.
- [ ] Synthetic revoke probes pass across all regions.

### 23.4. Reliability/Operations

- [ ] AS capacity/HA meets target.
- [ ] Timeouts/retries/bulkheads/circuits configured.
- [ ] DB persistence/backup/restore verified.
- [ ] Metrics/dashboards/alerts ready.
- [ ] Logs/traces redact tokens/secrets.
- [ ] Incident/runbook/on-call owners clear.
- [ ] Load, cold-cache, outage, and DR tests pass.
- [ ] Rollback and release gates approved.

**Go/no-go:** Do not open production traffic if any mandatory security invariant is missing, if the revoke budget is not met, if AS callers are not authenticated, or if behavior when AS is unavailable has not been proven.

## 24. Operational SLOs and Thresholds

Do not copy sample numbers from another environment. Derive SLOs from request criticality, AS topology, and business risk.

| SLO/Threshold | How to Determine |
|---|---|
| AS availability | Dependency SLO and business criticality |
| Introspection p95/p99 | API latency budget minus domain/DB/gateway budget |
| Revocation lag | Risk of continued access after revoke |
| Positive cache TTL | Minimum of exp margin and revoke budget |
| AS QPS capacity | Aggregate RS miss rate + retries/bursts |
| Recovery time | RTO and degraded-mode policy |
| Secret rotation interval | Credential risk, platform capability, compliance |
| Clock skew | Runtime clock discipline and exp safety margin |
| Log retention | Audit needs and data minimization policy |

Each threshold has an owner, source/baseline, alert threshold, action, and review date. An SLO without a runbook or owner will be hard to manage when breached.

## 25. Operational Review Report Template

The following template may be used in internal reviews; fill in safe metadata, never include raw tokens:

~~~text
Service / Resource Server:
Environment / Region:
AS issuer:
Token profile version:
AS-Client / RS caller registration:
Expected audience:
Required scopes:
Access-token lifetime policy:
Approved revocation-lag budget:
Positive cache hard TTL:
Introspection timeout / retry budget:
AS availability / capacity evidence:
Last revocation probe:
Last AS outage exercise:
Secret / certificate rotation status:
Log and trace redaction status:
Open risks / exceptions:
Risk owner:
On-call owner:
Review date:
Go / No-go:
~~~

## 26. Operational Anti-Patterns to Detect

| Anti-pattern | Consequence | Control |
|---|---|---|
| active=true equals allow | Wrong audience/scope still passes | Validate full token profile |
| Timeout becomes active=false | Wrong taxonomy, refresh storm | Separate dependency outcome |
| Fail-open when AS is down | Principal without verified state | Fail closed |
| Cache by sub | Authority bleed between tokens | HMAC token + trust context |
| Sliding TTL | Stale active state extended | Hard TTL |
| Cache longer than revoke budget | Slow revocation | Risk-based TTL |
| One RS secret for entire fleet | Large blast radius | Per-workload identity |
| Public introspection | Token probing | Caller auth/rate limit |
| Logging raw tokens | Credential disclosure | Redaction/canary |
| AS token QPS used in place of introspection QPS | Undersized capacity | Load model based on RS misses |
| Liveness depends on AS | Restart storm | Separate process/dependency health |
| Restoring old snapshot without reconciling revokes | Revoked tokens can reactivate | Tombstone/revoke reconciliation |
| Client chooses validator | Token confusion | Server-side classifier |
| Prefix scope matching | Privilege escalation | Exact scope |
| Unknown route authenticated-only | Authorization gap | Default deny |

## 27. Self-Check Questions

1. How do opaque access tokens differ operationally from JWT local validation?
2. Why is active=true not sufficient to authorize a request?
3. Which metadata does RFC 7662 require the AS to return, and what must a profile specify?
4. Why must the introspection endpoint authenticate the RS caller?
5. Why does token issuance QPS not represent introspection QPS?
6. How does an invalid token differ from validation unavailable?
7. When can the RS use positive cache during an AS outage?
8. Why does a sliding TTL violate the revoke budget?
9. How can caching by subject cause authority bleed?
10. Why does a cache key need trust context/resource audience?
11. Does revocation endpoint HTTP 200 prove every RS has denied the token?
12. Which types of revocation must be distinguished?
13. Why is a Client Credentials subject not necessarily an end-user?
14. Which two distinct questions do audience and scope solve?
15. Why is domain authorization still required after introspection?
16. Where must DPoP/mTLS proofs be verified?
17. How does RS→AS mTLS differ from a certificate-bound access token?
18. What risk can restoring an old database snapshot pose for revoked tokens?
19. Why should all RSs not be restarted during an AS outage?
20. Which metrics help distinguish an AS outage from invalid tokens?
21. How does unique-token spray affect cache hit ratio and AS capacity?
22. Why should an HMAC token fingerprint not be logged?
23. When is disabling the Client needed instead of revoking a single token?
24. What evidence is needed before go-live?
25. How do daily, weekly, and monthly operations differ?

## 28. Practice Exercises

### 28.1. Exercise 1 — Complete a Go-Live Review

Choose an API with opaque tokens. Complete the checklist in section 23, specifying evidence for each checkbox. Items lacking evidence must be recorded as blockers/owners/dates.

### 28.2. Exercise 2 — Measure Revocation Lag

Create a synthetic token and probe periodically from at least two RS replicas/regions. Revoke at the AS and measure when each RS begins denying. Compare worst-case against the approved budget; repeat with warm cache, cold cache, and event bus unavailable.

### 28.3. Exercise 3 — Rehearse an AS Outage

Inject timeouts, DNS failures, TLS failures, 429, and 5xx. Check still-fresh cache, cache misses, circuit breaker, API status mapping, Client retry behavior, and recovery. Prove there is no fail-open/fallback.

### 28.4. Exercise 4 — Detect Telemetry Leaks

Use a synthetic marker token with no real permissions. Send it through the token endpoint, introspection, and API flows. Scan logs/traces/APM/exporters to prove the marker does not appear; add regression tests.

### 28.5. Exercise 5 — DR Restore

Create a snapshot before a revoke event, revoke the token after the snapshot, then restore in a test environment. Inspect AS/RS behavior and design tombstone reconciliation/credential rotation so the token cannot reactivate outside policy.

### 28.6. Exercise 6 — Capacity and Unique-Token Spray

Generate a traffic profile with many repeated tokens and a profile with all new tokens. Measure AS QPS, cache hits, pool waits, p99, CPU/heap, and rate-limit behavior. Propose quotas/load shedding.

### 28.7. Exercise 7 — Client Credential Rotation

Simulate an expiring RS caller secret. Execute overlap, rolling deployment, verify all replicas, revoke the old secret, and confirm zero authentication failures. Do not log secrets in test output.

## 29. Conclusion and References

Operating opaque access tokens means operating a trust relationship among the OAuth Client, Authorization Server, and Resource Server. A token is accepted only when the AS confirms active, the RS verifies the right audience/expiration/profile, scopes match, and domain policy permits. Revocation and caching must be governed by freshness budgets; resilience must distinguish invalid tokens from the inability to validate; telemetry must provide sufficient evidence without leaking credentials.

A production-ready system requires owners, contracts, SLOs, caller authentication, least privilege, persistent authorization state, cache hard TTLs, revoke probes, fail-closed behavior, safe telemetry, capacity tests, DR exercises, and runbooks. The checklist must be run before go-live, after every security-relevant change, and on an operational schedule. **Opaque tokens do not eliminate operational responsibility; they centralize token state and turn introspection into a dependency that must be managed as a critical service.**

### References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles, grants, scopes and token endpoint.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer credential transport and error semantics.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint behavior.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection request, active state and response metadata.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource targeting and audience restriction.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): workload authentication and sender-constrained tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof and replay prevention.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth security practices.
- [Spring Security — Servlet Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): opaque token introspection.
- [Spring Authorization Server Reference](https://docs.spring.io/spring-authorization-server/reference/): AS endpoints, Client registration and token configuration.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege and deny by default.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret storage and rotation.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): sensitive data minimization and safe logging.
- [OWASP API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): API authorization and object-level risks.

**Scope Note:** This is a comprehensive operations checklist for OAuth 2.0 opaque access tokens. Thresholds for SLO, TTL, revoke lag, timeouts, capacity, and retention must be determined according to the real system. RFC 7662 does not mandate every custom metadata field; the AS–RS profile must define required fields and data types.
