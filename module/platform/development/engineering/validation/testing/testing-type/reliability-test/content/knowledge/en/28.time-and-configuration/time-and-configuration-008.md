# Configuration Dependency or Identity Service Temporarily Unavailable

## Lesson Objectives

Applications commonly depend on a configuration service for operational parameters and an identity service for authentication, principal lookup, or authorization checks. When either dependency becomes temporarily unavailable, an application may fail to start, reject valid requests, rely on stale configuration too long, or misapply security policies.

The two dependencies serve different roles. The configuration service defines how the application operates; the identity service determines who is calling and what the caller is allowed to do. Accordingly, fallbacks must depend on data type, failure timing, state freshness, and business impact. Using a last-known-good configuration can be reasonable within bounds; automatically permitting access when identity or permissions cannot be verified usually introduces severe risk.

This lesson guides how to design and test for temporary unavailability of configuration or identity services, covering timeouts, retries, caching, staleness, token verification, recovery, and reliability evidence.

After this lesson, you will be able to:

- Distinguish the roles and failure modes of configuration dependencies vs. identity dependencies.
- Design bootstrap configs, versioned snapshots, and bounded last-known-good policies.
- Handle dynamic configuration updates atomically and reversibly.
- Distinguish authentication from authorization when the identity service fails.
- Evaluate when tokens can be verified locally using cached keys and when systems must fail closed.
- Design deadline-aware timeouts, retries, circuit breakers, bulkheads, and fallbacks.
- Test outages at startup, runtime, key rotation, token expiry, and config changes.
- Measure SLIs/SLOs, goodput, config freshness, and recovery time.

## 1. Identifying Dependencies and Blast Radius

Configuration and identity services are often shared across many applications. A small dependency outage can cascade if every instance retries simultaneously, restarts together, or loses request-processing capacity.

### 1.1. What Does the Configuration Service Provide?

A configuration service may supply:

- Dependency endpoints, hosts, ports, and routing targets.
- Timeouts, retries, pool sizes, rate limits, and circuit-breaker policies.
- Feature flags and rollout percentages.
- Business parameters such as order limits or processing rules.
- References to secrets, certificates, or key versions.
- Logging, telemetry, and sampling policies.
- Tenant, region, or environment configurations.

Not all configuration entries carry equal criticality. A UI display setting may tolerate brief staleness; an endpoint, access control, or encryption configuration may demand stricter handling.

### 1.2. What Does the Identity Service Provide?

An identity service may handle one or more functions:

- Authenticating users or workloads.
- Issuing access tokens, refresh tokens, or short-lived credentials.
- Serving metadata, discovery documents, and public signing keys.
- Introspecting opaque tokens or checking token status.
- Providing groups, roles, entitlements, or policies.
- Supporting sessions, logout, revocation, and credential rotation.
- Managing service identities and trust relationships.

An application may verify token signatures locally yet still need the identity service for policies or revocation status. Identify precisely which paths require network calls and which can rely on cached data.

### 1.3. Classifying Criticality

| Dependency/data | Question to answer | Handling when unavailable |
|---|---|---|
| Display or non-critical config | Does a stale value cause business errors? | May use an older snapshot within allowed limits |
| Routing and endpoints | Is the old endpoint still safe and working? | Use last-known-good if valid; otherwise halt dependent flow |
| Timeout/retry policies | Do default values protect the system? | Use tested safe bootstrap defaults |
| Security policies | Is the old policy still permitted? | Enforce freshness bounds; never widen permissions |
| Token signing keys | Are cached keys still within the trust window? | Verify per key rotation policy; never accept invalid signatures |
| Token introspection | Can token validity be confirmed? | Fail closed when valid policy proof is lacking |
| Roles/entitlements | Could old permissions have been revoked? | Limit cache duration and require fresh checks for sensitive actions |

### 1.4. Building a Dependency Map

For each application, document:

- Dependency endpoints, regions, and discovery mechanisms.
- Direct and indirect dependent features.
- Startup dependency vs. runtime dependency.
- Cacheable data, TTLs, and authoritative sources.
- Timeouts, retry budgets, and circuit breakers.
- Behavior when the dependency is unavailable.
- Owners, on-call contacts, and recovery runbooks.

Do not merely write "app depends on config" or "app uses SSO." Map which request paths require network calls, which use snapshots, and which operations require fresh permission checks.

## 2. Distinguishing Startup Failures from Runtime Outages

A dependency can fail before the application boots or after it is already serving traffic. The two cases demand different policies.

### 2.1. Dependency Unavailable at Startup

An application may need configuration to locate databases, brokers, or identity providers. Without valid bootstrap config, the process cannot operate safely.

Questions:

- Does a minimal, safe bootstrap config exist?
- Does the latest snapshot match the right environment and version?
- Can the application start in a degraded or readiness-false state?
- Will the orchestrator trigger a restart loop while the dependency stays down?
- Will new instances retry in unison causing a thundering herd?

Do not report readiness healthy if the application lacks configuration needed to handle requests properly. Liveness and readiness must carry distinct semantics: external dependency failures can set readiness false while the process stays alive to recover automatically.

### 2.2. Dependency Lost at Runtime

The application already holds configuration and may hold caches, token keys, or policy snapshots. When the dependency drops, some requests can continue using existing data; requests needing fresh data must follow freshness policies.

Do not let every request call the dependency synchronously and block until timeout. Separate flows that can proceed with valid snapshots, flows requiring online verification, and flows that must fail safely.

### 2.3. Recovering After Outage

When the dependency returns, the application may need to:

- Reconnect with backoff and jitter.
- Refresh service discovery or DNS.
- Fetch the new config version and validate before applying.
- Refresh signing keys or metadata.
- Sync policies, roles, and entitlements.
- Handle timed-out requests or operations left in unknown states.
- Avoid simultaneous refreshes or re-logins creating traffic spikes.

An endpoint returning health OK does not prove the entire application is synchronized. Verify versions, freshness, key sets, and business journeys.

## 3. Bootstrap Configuration and Last-Known-Good

An application needs a minimal config set to locate the configuration service and critical dependencies. This set is usually delivered via build artifacts, environment variables, or a trusted bootstrap source.

### 3.1. Bootstrap Config

Bootstrap config should be small, stable, and hold only what is needed to reach the primary config source. Avoid embedding full business policies or sensitive access rules in unmanaged defaults.

Example fields:

- Config service discovery URI.
- Environment/region identity.
- TLS trust reference.
- Initial request timeout and retry budget.
- Path or ID of a signed config snapshot.
- Supported configuration schema version.

Bootstrap configs must be versioned, reviewed, and deployed through change control.

### 3.2. Last-Known-Good Snapshot

Last-known-good (LKG) is the most recent valid configuration snapshot that the application successfully loaded and activated. When the config service is temporarily unavailable, the application can continue using LKG if the snapshot remains within freshness limits and contains no revoked or expired settings.

Snapshots should include metadata:

- Environment, application, and tenant/region scope.
- Config version or revision.
- Publication timestamp and application receipt timestamp.
- Schema version.
- Checksum/signature and issuing source.
- Expiry or maximum staleness.
- Supported application version compatibility range.

Never use a staging snapshot in production or another tenant's snapshot. Verify scope and integrity before activation.

### 3.3. Staleness Limits

Each config group requires a maximum staleness limit. Examples:

- UI configs may tolerate longer staleness.
- Feature flags may use LKG briefly if rollback poses no business bugs.
- Endpoint or routing configs must verify old endpoints remain valid.
- Security policies, denylists, or key rotations may require tighter limits or fail-closed behavior.

If LKG exceeds its limit, the application must transition to its defined policy: block a flow, degrade functionality, hold readiness false, or require operator intervention. Never silently use stale snapshots indefinitely.

### 3.4. Safe Defaults

Defaults should only be used when verified safe for that specific function. For example, finite timeouts, bounded retries, and concurrency caps are usually safer than infinite timeouts or unbounded retries. Conversely, defaults for endpoints, authorization policies, or encryption modes must not be improvised arbitrarily.

Distinguish:

- Defaults enabling the process to initialize and emit observability.
- Defaults for non-sensitive business flows.
- Required configuration that must come from a trusted source.

If required configuration is missing, fail startup/readiness per policy rather than guessing values.

## 4. Safe Dynamic Configuration Updates

The config service may push updates while the application runs. Applying fields individually exposes the application to a half-old, half-new state.

### 4.1. Validate Before Activating

Safe workflow:

1. Receive candidate config along with version/revision.
2. Verify source, signature/checksum, and environment scope.
3. Validate schema and compatibility.
4. Check cross-field invariants.
5. Validate required endpoints, ranges, timeouts, and policies.
6. Construct a new immutable config snapshot.
7. Atomically swap the active reference to the new snapshot.
8. Record the active version and activation outcome.

If validation fails, retain LKG and emit an alert. Never partially apply config where threads can observe inconsistent state.

### 4.2. Versions and Update Ordering

Use monotonic versions or revisions with clear comparison rules to prevent late-arriving older configs from activating. If a version lower than the active version arrives, ignore it or handle per contract.

When instances update asynchronously, the system may run multiple config versions concurrently. Measure and accept this within a defined rollout window; if versions are incompatible, use coordination or gated transitions.

### 4.3. Config Rollback

Config rollbacks should target a known, validated, and compatible revision. Do not manually restore old files or values without revision/audit trails.

A config rollback can also fail if database schemas or dependencies changed for the newer version. Verify compatibility with current code and state before activating.

### 4.4. Config Changing Mid-Request

A request should use one consistent snapshot throughout its lifecycle. Avoid reading timeout from config version A, retry count from version B, and endpoint from version C in the same operation. Attach config revision to request contexts and traces for investigation.

## 5. Authentication and Authorization When the Identity Service Is Unavailable

Authentication determines who the caller is; authorization determines what the caller may do. When the identity dependency fails, evaluate both steps separately.

### 5.1. Local Token Verification

For signed tokens like JWTs, a resource server can verify signatures using cached public keys while checking issuer, audience, expiry, not-before, and required claims. This reduces reliance on a network call per request.

However, local signature verification does not prove a token has not been revoked or that permissions have not changed. If the system requires online revocation/introspection checks, an identity outage can leave token status indeterminate.

### 5.2. JWKS and Key Rotation

When using JSON Web Key Sets (JWKS), resource servers can cache public keys per policy. When a token carries an unknown `kid`, the server may need to refresh JWKS. If the identity service is unavailable:

- Use cached keys only if they remain in trust policy and the token passes full verification.
- Never accept a token simply because new keys failed to load.
- Enforce timeouts and single-flight on refreshes so requests do not all fetch JWKS at once.
- Bound key cache duration per rotation/revocation policy.
- Distinguish unknown `kid` from connection errors or JWKS parse failures.

If a token is signed with a new key the resource server does not yet hold, safe behavior is rejecting verification until a trusted key is obtained. Never skip signature checks to maintain availability.

### 5.3. Opaque Tokens and Introspection

Opaque tokens do not contain enough claims for resource servers to self-verify signatures and contents. If an introspection endpoint is required to confirm whether a token is active, an identity service outage makes token state indeterminate.

Short-lived cached introspection results may be used if policy permits, accounting for revocations and permission updates. Once cache freshness expires or policy mandates online checks, never treat network errors as `active=true`.

### 5.4. Authorization Policies and Revoked Permissions

Roles, groups, and entitlements change when users are locked out or permissions are revoked. If an application holds stale policy snapshots too long, callers can retain privileges they already lost.

Define:

- Cache TTLs for roles/entitlements.
- Which permissions require online checks.
- Which actions are sensitive and demand high freshness.
- How to handle failures to fetch updated policies.
- How to audit uses of cached decisions.

For sensitive operations, if permissions cannot be verified per policy, fail closed or ask the caller to retry later. Never turn an identity outage into default access grants.

### 5.5. Service-to-Service Identity

Service workload identities or credentials also have expirations and rotations. When the identity provider is unavailable:

- Use current credentials only within permitted expiry and policy bounds.
- Never extend expired tokens by skipping validation.
- Never log credentials for debugging.
- Never fall back to another workload's credentials.
- Monitor remaining time to expiry to prevent multiple services from losing tokens together.

## 6. Fail Open, Fail Closed, and Degraded Mode

Decisions to fail open or closed must reflect request type and the impact of a wrong decision.

| Situation | Reference handling | Reason |
|---|---|---|
| Public reads, valid stale display config | May use LKG/stale within bounds | Does not alter permissions or critical data |
| Write transactions needing fresh policy | Fail closed or controlled retry | Avoids applying wrong stale rules |
| JWT verification with trusted cached keys | May verify locally per policy | Avoids calling identity on every request |
| Opaque token needing introspection on failing endpoint | Fail closed or return transient error | Token state is indeterminate |
| Sensitive authorization with unreachable policy | Fail closed | Never grant privileges without proof |
| Non-critical feature flags | Use LKG within maximum staleness | Keeps behavior stable during config disruption |
| Invalid encryption/key reference config | Halt affected flow | Never guess or downgrade configs |

Degraded mode should preserve functions that can still operate safely and clearly reject functions needing the unavailable dependency. Returning controlled errors is usually better than hanging indefinitely or allowing unverified actions.

## 7. Timeouts, Retries, Circuit Breakers, and Bulkheads

When config or identity services fail, uncontrolled retries worsen the outage. Every call must carry a finite timeout bounded by the request's end-to-end deadline.

### 7.1. Timeout Budgets

Never set downstream timeouts larger than the request's remaining deadline. Reserve budget for fallback handling, telemetry, and response serialization. For startup, use a dedicated startup budget so processes do not hang forever.

### 7.2. Bounded Retries

- Retry only transient, recoverable errors.
- Use exponential backoff and jitter.
- Cap attempt counts and total retry duration.
- Do not retry validation errors, invalid credentials, or policy denials as if they were network glitches.
- Avoid stacked retries across layers causing exponential traffic amplification.
- Use single-flight for token/JWKS refreshes to coalesce identical requests.

### 7.3. Circuit Breakers

When a dependency fails continuously, a circuit breaker stops requests from waiting and routes to the defined fallback. Half-open probes must be limited to avoid bursts as the dependency recovers.

Circuit breakers do not replace correctness policies. When the identity service is unavailable, an open breaker never implies automatically allowing requests.

### 7.4. Bulkheads

Isolate resources for calls to config services, identity services, and business dependencies. If the identity provider slows down, thread or connection pools serving it must not exhaust all application request workers.

Use bounded queues, semaphores, dedicated pools, and concurrency limits. Monitor queued counts and rejected executions.

### 7.5. Jitter and Refresh Schedules

Never let all instances refresh configs, JWKS, or tokens at the exact same moment. Use jitter, staggered pre-expiry refreshes, and refresh coalescing. Post-outage, ramp up gradually to avoid reconnect storms.

## 8. Caching Configs, Keys, and Identity Decisions

Caching reduces network reliance but creates freshness challenges. Each data type needs dedicated TTLs and semantics.

### 8.1. Caching Configuration Snapshots

Cache immutable snapshots by revision. Each request grabs one snapshot and uses it throughout. Upon a new version, validate then swap atomically. If fetch fails, retain LKG within defined limits.

### 8.2. Caching Public Signing Keys

Cache JWKS by `kid` and key metadata. Validate issuer, algorithm allowlist, key usage, and validity. On unknown `kid`, trigger bounded refreshes. Never let tokens select weak algorithms or arbitrary keys just because the identity service is unreachable.

### 8.3. Caching Introspection/Authorization Results

Cache decisions with short TTLs scoped by subject, audience, scope/resource, and policy version. Never reuse an allow decision for a different resource. Deny decisions can also be cached briefly to shed load, though consider impact when permissions were just granted.

### 8.4. Invalidation and Revocation

When policies or keys are revoked, invalidation events can drop during outages. Combine versioning, TTLs, polling, and reconciliation to detect drift. For security-critical revocations, policy may mandate failing closed whenever freshness cannot be verified.

## 9. Reliability Testing for Configuration Dependencies

### 9.1. Startup Outage Scenario

1. Start the application in a test environment while the config service is unreachable.
2. Verify bootstrap config loads with the right environment.
3. Verify LKG has a valid signature/checksum and meets freshness bounds.
4. Verify the application starts only if required configs are present.
5. Check readiness reflects degraded state without reporting false healthy.
6. Restore the config service and verify refresh causes no restart loops.

### 9.2. Runtime Outage Scenario

- Slow down config fetches or cut connectivity while traffic runs.
- Verify in-flight requests observe one consistent snapshot.
- Verify LKG config never exceeds maximum staleness.
- Check timeouts, retries, and circuit breakers.
- Restore the service and verify the new version validates and activates atomically.

### 9.3. Invalid or Incompatible Config Scenario

- Send a candidate missing required fields.
- Send a schema version unsupported by the application.
- Send invalid endpoints or out-of-range values.
- Send an older revision arriving after a newer revision.
- Send config belonging to a different environment.

Expected outcome: candidate is rejected, LKG stays active, clear metrics/logs emit, and no partial configuration is applied.

### 9.4. Recovery and Rollout Scenario

Verify instances receive revisions in order, tolerate brief mixed-version windows without breaking invariants, and measure config convergence time, stale instance counts, and behavior when one instance fails to fetch config.

## 10. Reliability Testing for Identity Dependencies

### 10.1. Identity Service Outage

Simulate timeouts or network partitions to the identity service. Send request classes:

- Requests with valid JWTs and cached public keys.
- Requests with JWTs carrying an unknown `kid`.
- Requests with expired tokens.
- Requests using opaque tokens requiring introspection.
- Requests performing actions needing fresh authorization policies.
- Public requests requiring no authentication.

Verify each class follows its policy. Never apply a single blanket "identity unavailable" outcome to all requests.

### 10.2. JWKS Refresh Failure

1. Cache a valid public key set.
2. Make the identity/JWKS endpoint unavailable.
3. Send tokens signed by cached keys.
4. Send tokens with a new uncached `kid`.
5. Send expired tokens or tokens with wrong issuer/audience.
6. Restore the JWKS endpoint and verify refresh.

Verify: cached keys work only within trust/freshness policy; unverified new keys are rejected; invalid or expired tokens remain rejected.

### 10.3. Token Introspection Timeout

Slow down or block the introspection endpoint. Verify:

- Requests do not block indefinitely.
- Timeouts are never treated as `active=true`.
- Cached introspection results are used only within approved TTLs.
- Sensitive actions deny when proof is insufficient.
- Requests not requiring introspection keep working per policy.

### 10.4. Stale Authorization Policies

Change roles or revoke permissions in the identity service, then sever connectivity before the application receives invalidations. Measure policy staleness duration and verify sensitive operations are not permitted beyond allowed bounds.

### 10.5. Token Expiry and Clock Skew

Test tokens near `exp`, `nbf`, and with simulated clock skew within defined limits. Verify clock skew allowance is small, configurable, and does not let expired tokens stay accepted too long.

Never extend expiry merely because the identity service is unavailable. If new tokens must be issued, use an authorized mechanism with valid authentication proof.

## 11. Consolidated Scenario Matrix

| Scenario | Fault | Outcomes to verify |
|---|---|---|
| Config service unreachable at startup | DNS/connect timeout | Scope-matched bootstrap/LKG; readiness does not report false healthy |
| Config service slow at runtime | Latency injection | Finite deadlines; requests do not hold unbounded resources |
| Config response invalid | Missing fields/bad schema | Candidate rejected; LKG stays active |
| Config revision out of order | Old revision arrives late | Active version not accidentally rolled back |
| Config outage exceeds freshness limit | Hold dependency unavailable | App enters degraded/blocked mode per policy |
| Identity endpoint unavailable | Network partition | Distinguishes local JWT verification from online introspection |
| Unknown signing key | Uncached `kid`, JWKS down | Unverifiable tokens not accepted |
| Key rotation | Old and new keys coexist | Refresh/overlap follows trust policy |
| Token revocation | Introspection unavailable | Never assumes token stays active without proof |
| Authorization change | Role revoked while cache stale | Stale permissions stay within allowed window |
| Identity recovery | Endpoint returns | Jittered refresh, policy/key convergence, no traffic burst |
| Shared dependency overload | Multiple apps retry simultaneously | Circuit breakers, bulkheads, and retry budgets bound load |

## 12. Measuring SLIs/SLOs and Evidence

Do not measure only the uptime of the config or identity service. Measure application behavior and decision accuracy.

### 12.1. Configuration Metrics

- Config fetch success/error rate.
- Config fetch latency and timeout rate.
- Active config revision by instance.
- Config age/staleness and instances exceeding freshness limits.
- Candidate validation/activation failures.
- Config convergence time post-recovery.
- Requests served with LKG and duration spent on LKG.

### 12.2. Identity Metrics

- Authentication successes/failures by error type.
- Authorization allows/denies and dependency unavailable counts.
- JWKS fetch success, cache age, and unknown `kid` rate.
- Introspection latency/errors/timeouts.
- Token verification failures by issuer/audience/expiry/signature.
- Policy cache age and revocation propagation time.
- Requests failed closed or degraded due to identity outage.

Never put raw tokens, secrets, private keys, or credentials in logs or metric labels.

### 12.3. Business and Reliability Metrics

- Goodput of logical operations completing accurately and on time.
- p95/p99 latency of identity/config-dependent flows.
- Rate of requests failing due to unavailable dependencies.
- Requests properly denied by policy and misdecisions (if auditable).
- Queues/backlogs and resource saturation.
- Time from dependency recovery until application convergence.

### 12.4. Evidence to Preserve

- Run ID, test scenario, commit/config revisions, and application version.
- Environment, region, and identity provider/config endpoints used.
- Fault type, start/end timestamps, and target scope.
- Config snapshot revision, age, validation, and activation results.
- Key IDs/metadata needed to reproduce (never private keys or raw tokens).
- Scrubbed metrics, logs, traces, and audit events.
- Results by request class and pass/fail criteria.
- Recovery times, convergence, and deviations.

## 13. Example Flow When Configuration Service Is Temporarily Unavailable

```mermaid
flowchart TD
    A[Application needs config] --> B{Config service reachable?}
    B -->|Yes| C[Fetch candidate revision]
    C --> D{Validate scope, schema, integrity?}
    D -->|Pass| E[Activate immutable snapshot]
    D -->|Fail| F[Keep last-known-good and alert]
    B -->|No| G{LKG exists and within freshness limit?}
    G -->|Yes| H[Use LKG under its policy]
    G -->|No| I[Degraded or not ready]
    E --> J[Serve with active revision]
    H --> J
    F --> J
```

This flow applies only when LKG is permitted for the configuration in question. If the config governs trust, authorization, or revoked keys, policy may require halting the flow rather than continuing on an old snapshot.

## 14. Example Authentication Flow When Identity Service Is Unavailable

```mermaid
flowchart TD
    A[Request with access token] --> B{Token format?}
    B -->|Signed JWT| C[Verify signature and claims locally]
    C --> D{Known trusted key and valid claims?}
    D -->|No| X[Deny request]
    D -->|Yes| E{Online revocation/policy check required?}
    E -->|No| F[Apply local authorization policy]
    E -->|Yes| G{Identity endpoint reachable?}
    G -->|Yes| H[Introspect or fetch policy]
    G -->|No| I{Approved fresh cached decision?}
    I -->|Yes| F
    I -->|No| X
    B -->|Opaque token| G
    H --> J{Active and authorized?}
    J -->|Yes| F
    J -->|No| X
    F --> K[Allow only if policy permits]
```

This diagram illustrates conceptual branching. Final rules must follow the system's protocol, issuer, token type, and security policy. Never skip signature, issuer, audience, expiry, or authorization checks just to preserve availability.

## 15. Resilience Policy Configuration Template

```yaml
dependency_resilience:
  configuration_service:
    connect_timeout_ms: 300
    request_timeout_ms: 800
    retry:
      max_attempts: 3
      backoff: exponential
      jitter: true
    circuit_breaker:
      enabled: true
      half_open_probe_limit: 1
    last_known_good:
      enabled: true
      max_age_seconds: 900
      require_integrity_check: true
      require_environment_match: true
    activation:
      validate_before_swap: true
      atomic_snapshot: true
  identity_service:
    connect_timeout_ms: 250
    request_timeout_ms: 700
    retry:
      max_attempts: 2
      backoff: exponential
      jitter: true
    jwks:
      cache_enabled: true
      refresh_single_flight: true
      reject_unknown_kid_when_refresh_fails: true
    introspection:
      cache_ttl_seconds: 30
      fail_closed_when_no_valid_result: true
    authorization:
      max_policy_staleness_seconds: 60
      sensitive_actions_require_fresh_policy: true
```

Numbers are illustrative only. Timeouts, TTLs, freshness limits, and retry budgets must reflect SLOs, token lifetimes, key rotation policies, sensitivity levels, and dependency capacity. Never copy samples into production without verification by security/service owners.

## 16. Recovery Workflow After Dependency Returns

### 16.1. Configuration Service

1. Verify endpoint, TLS, authentication, and service health.
2. Enable reconnects with backoff/jitter; limit concurrent refresh requests.
3. Fetch current revision and validate scope, schema, and integrity.
4. Compare with active LKG and determine whether changes are breaking.
5. Atomically activate the new snapshot.
6. Monitor converged instances and remaining stale instances.
7. Verify requests use the right revision without config mixing.
8. Archive audit logs and convergence results.

### 16.2. Identity Service

1. Verify discovery, TLS, issuer, and required endpoints.
2. Refresh JWKS via single-flight and verify key metadata.
3. Test new tokens, expired tokens, and revoked tokens per test policy.
4. Sync policies/roles/entitlements by version.
5. Confirm old cached decisions expire or get invalidated.
6. Verify workload credential rotations and remaining token lifetimes.
7. Observe auth latency, error rate, and request backlogs.
8. Ensure no flow retained overly broad permissions from temporary fallbacks.

### 16.3. Closing the Incident

Mark dependency recovery complete only once the application converges, critical requests succeed, data/policies are accurate, and telemetry returns to baseline. Record which paths relied on LKG or cached identity decisions during the outage window for auditing.

## 17. Common Mistakes

- **Using stale config indefinitely:** risks keeping outdated endpoints or policies active.
- **Applying config field-by-field:** requests observe half-old, half-new combinations.
- **Permissive defaults:** turns a config outage into an unintended security bypass.
- **Unbounded retries:** multiple applications pile extra load onto struggling config/identity services.
- **Startup restart loops:** orchestrators spawn endless restarts while the dependency stays down.
- **Equating local JWT verification with revocation checks:** a valid signature does not prove permissions were not revoked.
- **Accepting tokens when JWKS fetch fails:** processes unverified tokens without trusted keys.
- **Treating introspection timeouts as active:** network failures do not prove token validity.
- **Keeping authorization caches too long:** revoked permissions continue working.
- **Failing open on sensitive operations:** grants access without sufficient proof.
- **Failing to separate public and protected endpoints:** an identity outage breaks unauthenticated functionality too.
- **Simultaneous post-recovery refreshes:** triggers reconnect storms that extend the outage.
- **Checking only health endpoints:** misses unverified versions, keys, policies, or business journeys.
- **Logging tokens/secrets:** raises credential exposure risk during incident triage.

## 18. Completion Checklist

- [ ] Built dependency maps for configuration and identity services.
- [ ] Distinguished startup failures, runtime outages, and recovery.
- [ ] Bootstrap config is minimal, versioned, and sufficient to locate trusted dependencies.
- [ ] LKG enforces environment scope, integrity, version, and maximum staleness.
- [ ] Dynamic configs validate prior to activation and swap atomically.
- [ ] Requests use a single consistent config snapshot.
- [ ] Separated authentication from authorization.
- [ ] JWT verification checks signature, issuer, audience, expiry, and required claims.
- [ ] JWKS refresh uses caching, single-flight, and safe handling for unknown keys.
- [ ] Introspection timeouts are never interpreted as active tokens.
- [ ] Authorization caches have TTLs and freshness policies; sensitive actions require appropriate freshness.
- [ ] Timeouts, retries, circuit breakers, and bulkheads are bounded.
- [ ] Startup/readiness avoid restart loops and false healthy reports.
- [ ] Tested outages, latency, invalid configs, key rotation, token expiry, and revocation.
- [ ] Measured config age, policy age, auth latency, goodput, and convergence time.
- [ ] Post-recovery verified synced configs/keys/policies and zero unintended permission widening.
- [ ] Evidence stored securely without raw tokens or secrets.

When a configuration or identity service is temporarily unavailable, applications must know which data can be reused, which data is too stale, and which actions must halt to protect correctness or security. Minimal bootstrap configs, bounded last-known-good snapshots, standards-compliant token verification, controlled timeouts/retries, and post-recovery convergence checks minimize outage impact without turning fallbacks into security vulnerabilities or cascading failures.
