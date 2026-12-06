# Post-Deployment Verification

An OAuth 2.0 opaque-token Resource Server deployment can **build successfully, reach pod Ready, and return UP from the health endpoint** yet still authenticate incorrectly: the custom introspector is not attached to the SecurityFilterChain, audience policy is skipped, the AS caller secret is wrong, Redis cache retains an expired principal, revocation events fail to reach a region, or the gateway inadvertently forwards a wrong-audience token to the backend. Therefore, **post-deployment verification** must verify the real request path, Authorization Server (AS) state, cache, policy, and business outcome; checking process liveness is not enough.

With opaque access tokens, the Resource Server (RS) cannot simply read the token to verify claims locally like a JWT verifier. The RS typically calls **RFC 7662 Token Introspection** to obtain the `active` verdict and caller-specific metadata. After receiving the evidence, the RS must still check audience, expiration, scope, issuer/context, and sender-binding if applicable; authorization continues to check tenant/object. A deployment is considered healthy only when **valid requests continue to be served, invalid requests are rejected, revocations converge within SLO, AS/Redis failures do not grant phantom permissions, and telemetry is sufficient to detect regressions**.

This lesson belongs to the **Operations** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module: understanding OAuth 2.0 opaque access tokens, distinguishing them from JWT, introspection, managing scope/audience/expiration/revocation/caching, and fault tolerance. The topic is **"Post-Deployment Verification"**: turning security contracts into release gates, canary probes, dashboards, alerting, runbooks, and regression automation. Examples use Java/Spring Security Servlet, Spring Boot Actuator, JUnit 5, MockMvc, WireMock, and Prometheus; adjust according to actual versions/infrastructure. No additional SPECIAL_NOTE applies.

> **Release condition:** A release passes only when the **positive control succeeds**, negative security probes are rejected at the right layer, AS/Redis dependency health meets thresholds, cache/revocation freshness stays within budget, there are no unauthorized side effects, and canary metrics show no degradation. **Pod UP or HTTP 200 alone does not prove token security is correct.**

## 1. Learning Objectives and Acceptance Criteria

After this lesson, operators can:

1. Plan post-deployment verification across **pre-deploy, canary, rollout, post-rollout, and rollback**.
2. Verify that the custom `OpaqueTokenIntrospector` is actually in the **SecurityFilterChain receiving requests**.
3. Run smoke tests with synthetic opaque tokens for active, inactive, wrong audience, missing scope, expired, wrong tenant, and sender-bound proof.
4. Distinguish AS HTTP 200 `active:false` from HTTP 401 caused by wrong **RS introspection caller credentials** and AS timeout/5xx.
5. Verify L1/L2 cache, absolute TTL, issuer/caller/resource isolation, revocation invalidation, and stale-fill races.
6. Measure revoke commit-to-last-denial across all RS pods/regions against approved SLOs.
7. Check readiness/liveness/dependency health without dangerously making liveness depend on the AS.
8. Use dashboards/alerts with low-cardinality labels, exposing no tokens/PII/secrets.
9. Execute canary, progressive rollout, and pause/rollback based on security + availability + performance signals.
10. Investigate incidents involving token acceptance, AS outages, Redis failover, credential rotation, and gateway bypass.

**Minimum acceptance criteria for a release**:

- **Positive control:** a synthetic token with valid issuer/audience/scope/owner is accepted.
- **Negative controls:** inactive, wrong audience, expired, malformed metadata, missing scope, and unauthorized object are all rejected at the right layer.
- **Real request path:** raw `Authorization: Bearer ...` passes through the real filter chain; do not test controllers only with a fake Authentication.
- **Dependency distinction:** AS caller-auth failure, AS unavailable, and inactive token have distinct outcomes/alerts.
- **Freshness:** revoke probes confirm all RSs/regions deny within the approved SLO.
- **No side effects:** denied requests do not write to DB, outbox, payment, queue, or perform business actions.
- **Observability:** metrics/traces/logs contain sufficient operational data without containing raw tokens, secrets, or sensitive claims.

## 2. Scope: What Must Be Verified After Deployment

| Layer | Operational Question | Post-Deployment Evidence |
| --- | --- | --- |
| Artifact/config | Right image, version, config, expected audience? | Release metadata, config fingerprint |
| Network/TLS | Does RS call the right AS over TLS with the right client identity? | AS synthetic request, TLS/pool metrics |
| Spring Security | Does the filter chain use the custom introspector? | Raw Bearer integration probe |
| AS introspection | Are `active` and metadata per contract? | Positive/negative synthetic fixtures |
| Audience/issuer | Do tokens enter only the right RS/trusted AS? | Cross-RS denial probes |
| Scope/authorization | Are scope and object policies still enforced? | 403/404 tests, no side effects |
| Cache | Are L1/L2 context/TTL/codec correct? | Cache counters, TTL probes, Redis checks |
| Revocation | Are revoked tokens denied across all regions? | Commit-to-last-denial probe |
| Resilience | Do AS/Redis errors avoid failing open? | Fault injection/staging probes |
| Sender binding | Are DPoP/mTLS proofs verified on every request? | Wrong/missing/replay proof tests |
| Observability | Are metrics/alerts/trace redaction accurate? | Dashboard, alert dry run, log scan |
| Downstream | Do service-to-service tokens carry the right audience? | Token exchange/forwarding tests |

**Post-deployment verification differs from pre-deploy tests:** it verifies that **artifact + configuration + live wiring + network + stateful dependencies + rollout topology** work together properly. A passing pre-deploy unit test does not guarantee secret mounts, DNS, TLS certificates, Redis policies, or chain ordering in production are correct.

## 3. Release Lifecycle and Stop Gates

```mermaid
flowchart TD
    A["Build artifact + security tests"] --> B["Pre-deploy config/secret/compatibility gate"]
    B --> C["Deploy canary / one pod or small slice"]
    C --> D["Readiness + dependency diagnostics"]
    D --> E["Synthetic positive + negative Bearer probes"]
    E --> F["Cache / AS / revoke freshness probes"]
    F --> G{"All security + SLO gates pass?"}
    G -- "No" --> H["Pause rollout; contain; investigate"]
    H --> I{"Known safe rollback artifact?"}
    I -- "Yes" --> J["Rollback + verify previous release"]
    I -- "No" --> K["Keep traffic isolated; incident response"]
    G -- "Yes" --> L["Progressive rollout"]
    L --> M["Post-rollout all pods/regions verification"]
    M --> N{"Stable window passes?"}
    N -- "No" --> H
    N -- "Yes" --> O["Release accepted + evidence archived"]
```

**Do not promote just because a pod is Ready.** Each stage needs a **gate** with an owner, data, threshold, timeout, and action on failure. A security gate can halt a rollout even when CPU, latency, and availability look good.

### Stages That Should Exist

1. **Pre-deploy:** verify config schema, secret presence/version, AS endpoint allowlist, truststore/client cert, audience mapping, cache TTL ≤ revoke budget.
2. **Canary:** a slice of traffic, run positive/negative probes with synthetic credentials, verify actual filter chain.
3. **Progressive rollout:** increase traffic incrementally; monitor per-version/per-region metrics.
4. **Post-rollout:** verify all pods/regions, not just canary; test revoke propagation and cache consistency.
5. **Stabilization window:** observe sufficient traffic and token churn; do not evaluate hit rate from a handful of requests.
6. **Closeout:** store release ID, probe results, SLOs, alerts, rollback readiness, and approved exceptions.

## 4. Pre-Deployment: Checking Configurations That Can Break the Token Path

**Configuration diff** is one of the most important pieces of evidence. Compare the deployed config against the approved version without dumping secret values.

| Configuration | Check | Potential Failure Caused |
| --- | --- | --- |
| AS introspection URI | HTTPS, trusted host/path, not client-supplied | SSRF/token disclosure or calling wrong AS |
| RS introspection client ID | Right caller/permission at AS | Different metadata or caller denied |
| RS client secret/cert | Secret reference/version mounted, still valid | AS HTTP 401/403 |
| Expected audience | Right RS resource ID | Wrong-resource token accepted or valid token denied |
| Trusted issuer/AS mapping | Static trusted registry | Token sent to untrusted AS |
| Scope allowlist | No auto-added roles, no widened scope | Privilege escalation |
| Positive cache TTL | Does not exceed exp/max TTL/revoke budget | Stale revoked token |
| Negative cache TTL/capacity | Bounded, does not cache dependency errors | Memory/AS pressure or false 401s |
| Redis namespace/ACL/TLS | Isolates issuer/caller/resource/policy | Cross-RS cache contamination |
| HTTP connect/read/deadline | Within API latency budget | Servlet threads hung |
| Retry policy | Bounded, single primary layer | AS retry amplification |
| DPoP/mTLS requirements | Does not downgrade sender-bound tokens | Replay/token theft |
| SecurityFilterChain order | Protected routes match the right chain | Filter bypass |
| Gateway header policy | Strips untrusted identity/audience headers | Spoofed principal |

**Do not print secrets to logs/CI output.** Pre-deploy gates only confirm the secret reference exists, has the right version, has read permissions, and can execute a controlled probe. Do not display raw Basic Authorization, private keys, or secret values in reports.

## 5. Checking Artifact and Runtime Versions

A custom introspector may compile against one Spring Security version yet change behavior/API when upgrading dependencies. After deployment, record:

- Application artifact/image digest and release identifier.
- JDK, Spring Boot, Spring Security, Micrometer, HTTP client versions.
- Configuration schema/policy version, cache codec version.
- AS issuer cluster/endpoint ID and truststore/certificate version (without recording private material).
- Redis/cache backend version/topology/namespace version.
- Feature flags related to introspection/cache/DPoP/mTLS.

**Do not take the version from a client-sent label.** Use deployment metadata verified by orchestration/control plane. Metrics by `release` should be bounded (e.g., current/previous) to avoid creating unbounded time series per build SHA without a retention/cardinality policy.

### Version Compatibility Gate

| Changed Component | Mandatory Regression |
| --- | --- |
| Spring Security | Provider exception mapping, bearer filter, opaque introspector wiring |
| Spring Boot | Auto-configuration back-off, bean selection, Actuator/metrics |
| HTTP client | TLS, pool, timeout, retry, and cancellation |
| Redis client/codec | TTL, serialization, cache key, failover |
| AS issuer | active/aud/scope/exp schema, caller auth, revoke semantics |
| Gateway | Header forwarding/stripping, direct backend, route match |
| DPoP/mTLS | Proof validation, cert thumbprint, replay protection |

**A dependency upgrade must not be treated as "just bumping a library"** if it sits on the token verification path. Re-run HTTP integration and negative tests after every related change.

## 6. Smoke Tests: Positive and Negative Must Come in Pairs

A minimal smoke suite uses a **synthetic test issuer/client**, never real user production tokens:

| Probe | AS/Test Fixture | Expectation at RS |
| --- | --- | --- |
| Valid read | `active:true`, aud Orders, scope `orders.read`, right owner | 2xx per route |
| Valid write | `active:true`, aud Orders, scope `orders.write` | POST succeeds if object policy passes |
| Inactive/revoked | `active:false` | 401 Bearer `invalid_token` |
| Wrong audience | `active:true`, right scope but aud Billing | 401/deny token admission |
| Expired | `exp` in the past or AS inactive | Reject |
| Missing scope | `active:true`, right aud, insufficient scope | 403 |
| Wrong tenant/object | Right aud/scope, wrong owner | 403/404 per contract |
| Malformed AS metadata | Wrong type for aud/scope/active | Do not create principal |
| AS caller auth failure | AS HTTP 401 due to RS credential | Dependency failure, do not mark token inactive |
| AS unavailable | Timeout/5xx | Fail closed, dependency alert |
| DPoP proof missing/replay | Sender-bound token, wrong proof | Reject, do not downgrade to Bearer |
| mTLS cert mismatch | `cnf` thumbprint mismatch | Reject |

**Every negative probe needs a corresponding positive control.** If all probes return 401 because the app cannot reach the AS, the negative suite can give a false green. The positive control proves the path actually works before the negative case has meaning.

## 7. Smoke Tests Must Traverse the Raw Bearer HTTP Path

**Send real requests** to the canary via a restricted internal endpoint, passing `Authorization: Bearer <synthetic-token>`. Ensure requests traverse:

1. Gateway (if gateway is part of the production path).
2. The right Spring `SecurityFilterChain` and `BearerTokenAuthenticationFilter`.
3. The wired custom `OpaqueTokenIntrospector`.
4. The AS delegate or validated cache.
5. Audience/expiration admission.
6. Scope/method authorization.
7. Domain owner/tenant checks if the endpoint accesses an object.

**Do not use `with(opaqueToken())` to prove introspection.** The Spring Security Test helper constructs a mock `Authentication` and can bypass the custom introspector/AS/cache. That helper is only appropriate for testing authorization after simulating authentication.

### Should a Dedicated Probe Endpoint Be Created?

An **internal diagnostic route** can be helpful, but never create a public endpoint that accepts arbitrary tokens and returns metadata. If a route exists:

- Expose only on the internal network/management plane.
- Do not echo principal attributes, raw tokens, or AS responses.
- Return only an outcome enum such as `accepted`, `invalid_token`, `verification_unavailable`.
- Cause no business side effects.
- Use synthetic credentials, rate limits, and audit access.
- Check exact issuer/audience/scope, with no bypass for "health probes."

Better yet, use an **external test harness** calling a side-effect-free protected endpoint with synthetic fixtures rather than adding a separate authentication path inside the app.

## 8. Testing AS Introspection After Deployment

AS introspection is a dependency with its own caller authentication. Verify:

- DNS/route reaches the right AS cluster and TLS certificate/hostname are valid.
- RS caller credentials (Basic/mTLS/private_key_jwt per deployment) are valid and authorized to introspect.
- HTTP POST form is sent with the right content type; raw tokens do not appear in the URL.
- Response JSON parses properly; `active` is a Boolean.
- `active:true` returns metadata matching the contract for the RS caller/resource.
- `active:false` is rejected.
- AS HTTP 401/403 due to RS caller credentials/permissions is distinguished from invalid tokens.
- Timeouts, HTTP 429/5xx, and malformed responses do not create a principal.
- Retries/connection pool/bulkhead do not cause AS request amplification.

### Four Commonly Confused Outcomes

| AS Result | Meaning | RS Handling |
| --- | --- | --- |
| HTTP 200 + `active:true` | AS confirms token active per query/caller | Proceed to aud/exp/scope/binding checks |
| HTTP 200 + `active:false` | Token inactive/unrecognized per policy | 401 invalid token |
| HTTP 401/403 | RS caller may have been rejected | Dependency/credential incident, do not negative-cache |
| Timeout/429/5xx/TLS failure | No token verdict | Fail closed, alert dependency |

**HTTP 200 does not mean active.** **HTTP 401 from AS does not prove the user's access token is wrong.** Transport status and parsed token-state verdict must be checked separately.

## 9. Readiness, Liveness, and Dependency Health Are Not the Same Thing

A common mistake is tying AS introspection to the **liveness probe**. When AS connectivity drops, RS liveness can still be normal; restarting every pod will not fix a dependency outage and additionally makes caches cold, reconnects connection pools, and increases AS load.

| Probe | Question | How Should AS/Redis Outages Affect It? |
| --- | --- | --- |
| **Liveness** | Is the process/event loop still running? | Usually stays healthy if app is alive; do not restart just for temporary AS downtime |
| **Readiness** | Is the pod eligible to receive traffic per policy? | May be degraded/not-ready if unable to serve safely; decide per dependency model |
| **Startup** | Has the app finished initializing? | Do not require AS active if service can start and subsequently fail closed |
| **Dependency health** | Are AS/Redis/network responding? | Report each dependency separately, do not masquerade as a process crash |
| **Synthetic auth probe** | Does the real Bearer path verify accurately? | Separate security probe result, can block rollout |

**There is no universal rule for readiness.** If the RS can serve valid cached evidence still within expiry during AS downtime, readiness may stay healthy under that policy. If Redis is the authoritative revocation ledger and mandatory to access, a Redis outage may render the pod ineligible for protected traffic. Decisions must match the security contract; never use health endpoints to fail open.

### Example Meaningful Readiness Responses

- `UP`: process running, dependencies required by readiness policy responding.
- `DEGRADED`: app alive but AS failing; protected token misses fail closed.
- `OUT_OF_SERVICE`: not receiving traffic if policy cannot ensure token admission.

Do not return full AS introspection payloads, tokens, secrets, or sensitive hostnames in public Actuator health responses.

## 10. Dependency Health: AS, Redis, and Credential Rotation

### AS Health

Monitor separately:

- DNS/route to the right AS cluster and valid TLS certificate/hostname.
- Connection pool acquired/idle/pending, timeouts, connection resets.
- HTTP 401/403 caller-auth/permission, HTTP 429, 5xx.
- Introspection latency p50/p95/p99.
- Response parse errors and `active:false` ratio (this is a token-state outcome, not a dependency error).
- AS replica/region health and propagation lag if provided by the AS.

### Redis/Cache Health

- Connection pool, command latency, timeouts, auth/ACL/TLS errors.
- Memory, key eviction, cache entry count, and positive/negative ratio.
- Replication/failover status, stale replica reads if applicable to architecture.
- Invalidation stream lag, dropped events, consumer restarts.
- Cache codec/schema version and key namespace rollout.

### Credential Rotation

**A spike in AS HTTP 401 after rotation** usually relates to RS caller secrets/certificates, not users sending invalid access tokens. Check:

1. Secret reference/version in pods and rotation timestamp.
2. AS client registration/permissions and credential overlap window.
3. mTLS client certificate chain/expiry/SAN and truststore.
4. Pool connection reuse: existing connections may hold old TLS sessions/certs depending on client config; roll/reconnect per procedure.
5. Canary one pod with the new credential and verify AS introspection succeeds before rotating the entire fleet.
6. Delete/revoke the old credential once all pods/regions use the new one and health is stable.

**Do not log secret values or Basic headers for debugging.** Report the fingerprint/version ID managed by the secret manager, not the secret value.

## 11. Canary: Testing a Slice of Traffic Before Broad Rollout

Canary should combine **a slice of real production traffic** with **controlled synthetic probes**. Synthetic probes do not replace all real traffic; real traffic does not replace negative security probes.

### Canary Sequence

1. Deploy one pod/canary slice with the new image/config.
2. Verify config fingerprint, AS caller credentials, Redis namespace, and SecurityFilterChain version.
3. Run positive synthetic tokens through a side-effect-free route.
4. Run wrong-audience, inactive, missing-scope, and expired probes.
5. Run revoke probes using freshly issued synthetic tokens, tracking across RS regions.
6. Measure AS attempts, cache hits/misses/errors, p95/p99, 401/403/5xx, and pool pressure.
7. Increase traffic only when **both security gates and SLO gates** pass.

### Canary Gate Matrix

| Gate | Pass Condition | On Failure |
| --- | --- | --- |
| Positive control | Correct token accepted with right scope/owner | Pause; check AS/config/wiring |
| Negative control | Wrong audience/inactive rejected | Stop rollout; security incident |
| Dependency | AS caller auth and Redis health within budget | Pause; credential/dependency runbook |
| Revocation | Commit-to-last-denial within approved SLO | Do not promote; investigate stale cache |
| Latency | p95/p99 within release SLO | Pause; trace bottleneck |
| Error rate | No spike above baseline/threshold | Pause; classify token vs dependency |
| Privacy | No token/secret/PII leakage | Stop; contain/log redaction |
| Business effects | Denied requests do not alter DB/events | Critical stop/incident |

**A 401 negative probe is insufficient** if the positive probe also returns 401. **A 200 positive probe is insufficient** if the wrong-audience probe also returns 200. Paired tests are required to catch both "nobody can get in" and "everybody can get in."

## 12. Progressive Rollout: Tracking Version, Region, and Policy

When ramping from canary to 10%, 25%, 50%, 100%, do not look only at aggregate metrics. Break down by **resource, region, release cohort** (all bounded labels):

| Cohort | What to Observe |
| --- | --- |
| Canary pod(s) | New code path, AS calls, cache, auth outcomes |
| Previous pods | Baseline and shared cache compatibility |
| Region A/B | Revocation/invalidation lag, AS endpoint/replica |
| Orders/Billing/Inventory | Audience/caller isolation |
| Policy version v1/v2 | Cache projection compatibility |

**Shared cache between old/new versions is a risk point.** If serialization or policy mapping changes, the new version might read old cached principals. Use new namespace/codec/policy versions or controlled invalidation; do not assume atomic rollouts.

### Rollout Pause Conditions

- Any wrong-audience synthetic probe is accepted.
- An inactive/revoked synthetic token is accepted after the revoke SLO.
- AS caller HTTP 401/403 spikes.
- Cache record invalid-context or stale-fill increases.
- AS/Redis outage causes the RS to fail open.
- A protected route hits the wrong chain or the gateway strips auth headers.
- A denied request causes a business side effect.
- Revocation lag exceeds budget.
- Metrics are lost/scrapes down to the point release safety cannot be proven.

**Missing telemetry is not an automatic pass.** If security outcomes cannot be observed, halt promotion until reliable alternative evidence is available.

## 13. Post-Deploy Cache Verification: Warm-Up Does Not Mean Warming with Real Tokens

**Do not use real user access tokens to warm caches.** Use synthetic tokens with matching issuer/audience/expiry in a test issuer, or leave caches cold and measure true cold-start behavior. Real tokens must not be copied across scripts, logs, load-test fixtures, or shared cache namespaces.

### Cache Checks

| Check | Expectation |
| --- | --- |
| Cache key context | Isolates issuer, authenticated RS caller, expected resource, policy version, and HMAC token fingerprint |
| Positive TTL | Does not exceed `exp`, max positive TTL, revoke budget |
| Negative TTL | Bounded; caches only `active:false` verdicts if policy allows |
| AS outage | Never cached as positive/negative token verdict |
| L1 restart | Cold L1 does not bypass AS; L2 or AS verifies |
| L2 failover | Old records do not exceed absolute deadline/tombstone |
| Policy rollout | Old cached principals must not be used if projection version differs |
| Serialization | Schema/provenance/immutable projection accurate |
| Capacity/eviction | Bounded memory, negative flood does not evict critical positive evidence |
| Invalidation | Revoke events reach right regions/pods within SLO |

### Testing TTL Without Waiting on Real Tokens

In staging, use a **fake clock/test issuer** or synthetic tokens with controlled expiration. Do not alter production clocks or intentionally extend user tokens to run probes. Verify:

- Entries before deadline can be used per policy.
- Entries at deadline/past `exp` must not be used.
- Hits do not reset the absolute deadline.
- AS outage after expiry does not create stale principals.
- Revoke events cannot be resurrected by late positive writes.

## 14. Revocation Probe: Checking Commit to Last Denial

**TTL is not proof that revocation has converged.** A synthetic end-to-end probe is needed:

```mermaid
sequenceDiagram
    autonumber
    participant P as Probe harness
    participant AS as Test/approved AS
    participant RS1 as RS region A
    participant RS2 as RS region B
    participant C as Cache/invalidation
    P->>AS: Obtain synthetic T1 for orders-api
    P->>RS1: Bearer T1 (warm positive cache)
    RS1-->>P: Allowed on no-side-effect route
    P->>AS: Revoke T1; record commit time
    AS-->>C: Revocation event/status
    P->>RS1: Retry T1 with bounded probe interval
    P->>RS2: Retry T1 with bounded probe interval
    RS1-->>P: 401 invalid_token after convergence
    RS2-->>P: 401 invalid_token after convergence
    P->>P: Measure commit-to-last-denial lag
```

**Key metric:** `lastDenialTime - revokeCommitTime`. Must record:

- Synthetic token, audience, region/RS cohort (do not log raw token).
- Commit timestamp from AS/trusted event source.
- Time each RS/region last accepted and first denied.
- Polling interval and uncertainty; disconnected probes must not count as RS denials.
- Cache TTL, invalidation delivery/consumer lag, and AS replica lag.

**Do not treat request timeouts or 503 as proof of successful revocation.** An unresponsive RS may be down; distinguish **denied** from **unavailable**. If a probe cannot determine state, the result is inconclusive/fail gate, never auto-pass.

## 15. Cross-Resource Server Probes: Tokens Must Not Enter the Wrong API

For Orders, Billing, and Inventory, use synthetic token fixtures:

| Token | Orders | Billing | Inventory |
| --- | --- | --- | --- |
| `T_ORDERS` (aud Orders) | Positive control | Deny | Deny |
| `T_BILLING` (aud Billing) | Deny | Positive control | Deny |
| `T_INVENTORY` (aud Inventory) | Deny | Deny | Positive control |
| `T_MULTI` (aud list per policy) | Per recipient policy | Per recipient policy | Deny if absent |
| `T_REVOKED` | Deny | Deny | Deny |
| `T_WRONG_ISSUER` | Deny | Deny | Deny |

**Each RS must use its own trusted expected audience and AS caller context.** The same raw token can receive different metadata per caller at the AS; therefore also check:

- Orders cache projections are not reused at Billing.
- Redis keys isolate issuer/RS caller/expected resource/policy.
- Gateway routes do not change expected audience based on client headers.
- Service-to-service calls do not forward `T_ORDERS` to Billing.
- If using RFC 8693 Token Exchange, the new token must have the audience/scope granted for downstream.

**A positive test on Orders does not prove Billing is safe.** A probe matrix per RS is required.

## 16. Checking Scope, Tenant, and Object Authorization After Token Authentication

A token may:

- Be confirmed `active:true` by the AS.
- Have the right audience for the RS.
- Be within expiration.
- Carry scope `orders.read`.

Yet still **lack permission to read every order**. After deployment, the smoke suite needs to check an object owned by the subject/tenant and an object not owned:

| Token State | Object | Expected Outcome |
| --- | --- | --- |
| Active, aud Orders, `orders.read` | Order belonging to valid tenant/owner | Allowed per policy |
| Active, aud Orders, `orders.read` | Order of another tenant | 403/404 per contract |
| Active, aud Orders, only `orders.read` | POST approve requiring `orders.write` | 403 |
| Active, aud Billing, scope string `orders.read` | Orders API | Rejected at token admission |
| Inactive | Any object | 401 before domain handler |

**Do not use "controller returns 200" as the sole smoke test.** The route might be `permitAll`, the filter chain wrong, a test principal mocked, or the business service skipping owner checks. Use non-sensitive synthetic data and verify denied requests do not modify DB/outbox.

## 17. Downstream Services and Token Exchange After Deployment

If Orders calls Billing, the token sent to Billing must be accepted by Billing per **Billing's audience and caller policy**. Do not forward a token meant for Orders just to avoid an extra step.

### Service-to-Service Verification

1. Orders receives synthetic `T_ORDERS` with the right audience.
2. Orders calls Billing using a token with Billing audience issued per service contract, or performs **RFC 8693 Token Exchange**.
3. Billing introspects the token/verified assertion per approved trust model.
4. Billing checks Billing scope, actor/subject, and tenant/object.
5. Token exchange denied or AS unavailable must not fall back to forwarding the original token.
6. Cache delegated tokens only by issuer/client/subject+actor/target resource/scope/policy, lifetime, and revoke contract.
7. Check revocation/lifecycle of derived tokens; **do not assume revoking the original automatically revokes every exchanged token**.

**Separate metrics** for token exchange latency/attempts from introspection attempts. A release may increase exchange calls while improving least privilege; evaluate both correctness and cost.

## 18. DPoP/mTLS: Verifying Proofs on Every Request Despite Token Metadata Cache Hits

If an opaque access token is sender-constrained:

- **DPoP (RFC 9449):** introspection metadata may contain `cnf.jkt`; the RS still verifies the current proof JWT, method/URL, `iat`, `jti`, `ath`, nonce, and replay protection per profile.
- **mTLS (RFC 8705):** `cnf["x5t#S256"]` must match the actual client certificate verified by the TLS stack or trusted proxy.

**Post-deployment probes**:

| Token/Cache | Proof | Result |
| --- | --- | --- |
| Active, right aud, cache hit | Valid DPoP proof | Proceed to scope/object |
| Active, right aud, cache hit | Missing DPoP proof | Reject, do not downgrade to Bearer |
| Active, right aud, cache hit | `jti` replay or wrong `ath` | Reject |
| Active, right aud, cache hit | `htu`/`htm` mismatch with request | Reject |
| mTLS-bound token | Cert mismatches `cnf` | Reject |
| Inactive token | Valid proof | Reject |

**Caching can only reduce AS state lookups**; never cache Boolean `proofValidated=true` and reuse it for another request. DPoP proofs bind to the current HTTP request; mTLS certificate binding must be checked against the actual connection/client identity.

## 19. Post-Deploy Observability: Metrics Must Answer Operational Questions

A minimal dashboard should have:

| Group | Metrics/Charts | Question |
| --- | --- | --- |
| Release | Release cohort, config/policy version | Is canary running the right version? |
| Traffic | Protected route req/s, Bearer attempts/s | Is real traffic going through auth? |
| Token resolution | Source L1/L2/AS, outcome positive/negative/error | Where are tokens being verified? |
| Cache | L1/L2 hit/miss/expired/invalid/error, TTL, eviction | Does cache have right context/freshness? |
| AS | HTTP attempts, active/inactive, caller-auth errors, 429/5xx | Is AS healthy and returning verdicts? |
| Latency | API p95/p99, AS p95/p99, Redis p95/p99 | Where is the bottleneck? |
| Revocation | Commit-to-last-denial, invalidation lag | Have revoked tokens converged? |
| Authorization | Audience/scope/object denies | Has policy changed abnormally? |
| Resilience | Circuit state, in-flight, pool pending, retries | Do dependency errors cause amplification? |
| Privacy | Sensitive logging violations, cardinality growth | Is there credential/PII leakage? |

### Metric Contract

| Metric | Type | Bounded Tags |
| --- | --- | --- |
| `oauth.introspection.resolutions` | Counter, one logical verification | resource, source, outcome, bounded release cohort |
| `oauth.introspection.as.http.attempts` | Counter, per HTTP attempt | AS cluster, outcome enum |
| `oauth.introspection.as.duration` | Timer | AS cluster, outcome enum |
| `oauth.introspection.cache.lookups` | Counter, per cache GET | tier, result, state, resource |
| `oauth.introspection.cache.duration` | Timer | tier, operation, outcome |
| `oauth.introspection.policy.denied` | Counter | resource, reason enum |
| `oauth.revocation.commit_to_denial` | Timer/histogram from synthetic probe | region, resource |
| `oauth.introspection.dependency.errors` | Counter | dependency, error class enum |

**Do not attach raw tokens, HMAC fingerprints, `sub`, emails, unbounded `client_id`, Authorization headers, full URLs, or exception messages to metric labels.** Traces must not contain AS form bodies, Basic secrets, full principal attributes, or DPoP proofs.

## 20. PromQL for Checking Canary and Post-Rollout

The following examples assume metrics have been exported with corresponding Prometheus names. Actual names must be verified at the management endpoint, as Micrometer naming conventions/versions may vary.

### AS Attempts/s by Cluster

```promql
sum by (as_cluster) (
  rate(oauth_introspection_as_http_attempts_total[5m])
)
```

### AS Caller-Auth Failure Ratio

```promql
sum(rate(oauth_introspection_as_http_attempts_total{
  outcome="caller_auth_error"
}[5m]))
/
clamp_min(sum(rate(oauth_introspection_as_http_attempts_total[5m])), 1e-9)
```

### L2 Cache Error Ratio

```promql
sum(rate(oauth_introspection_cache_lookups_total{
  tier="l2",result="error"
}[5m]))
/
clamp_min(sum(rate(oauth_introspection_cache_lookups_total{
  tier="l2",result=~"hit|miss|expired|invalid_entry|error"
}[5m])), 1e-9)
```

### p95 AS Latency (Histogram Enabled)

```promql
histogram_quantile(
  0.95,
  sum by (le, as_cluster) (
    rate(oauth_introspection_as_duration_seconds_bucket[5m])
  )
)
```

### Effective Positive Cache Resolution Share

```promql
sum by (resource) (
  rate(oauth_introspection_resolutions_total{
    source=~"l1|l2",outcome="positive"
  }[5m])
)
/
clamp_min(
  sum by (resource) (
    rate(oauth_introspection_resolutions_total[5m])
  ),
  1e-9
)
```

**Do not treat `clamp_min` as proof of sufficient samples.** If the denominator is zero or too small, panels must show no-data/low-volume. Do not compare hit rates across releases if one counts negative hits and the other counts only positive hits.

### Revocation Lag p99

```promql
histogram_quantile(
  0.99,
  sum by (le, region) (
    rate(oauth_revocation_commit_to_denial_seconds_bucket[30m])
  )
)
```

This metric is meaningful only if the probe has a **trusted revoke commit timestamp**, polls sufficiently to establish denial, and does not count timeouts/unavailable as denied. If no histogram exists yet, use dedicated probe reports/SLO monitors; do not infer lag from configured TTL.

## 21. Alert Rules: Prioritize Impact and Security Invariants

Thresholds must come from actual baselines/SLOs; below are **alert conditions**, not universal thresholds:

- Wrong-audience synthetic token accepted: **page/stop rollout immediately**.
- Inactive/revoked token accepted past freshness budget: **security incident**.
- Denied request causes DB/outbox/payment side effect: **critical incident**.
- AS caller HTTP 401/403 spikes after secret rotation: credential/config alert.
- AS 429/5xx/timeouts spike and p95 exceeds budget: dependency incident.
- Redis errors/invalidation lag spike: cache/revocation risk.
- `invalid_entry`/wrong-context cache records increase: cache isolation/integrity incident.
- Revocation commit-to-last-denial exceeds SLO: do not promote; rollback/contain per policy.
- Telemetry lost or scrape target down: release gate inconclusive, do not auto-pass.
- Sensitive logging/metric cardinality grows: privacy/operations incident.

**Do not page solely for low hit rate.** Short TTLs protecting revocation can intentionally yield low hit rates. Combine hit rate with AS load, p95/p99, token churn, and revoke freshness.

## 22. Synthetic Monitoring: Cadence, Fixtures, and Limits

A synthetic probe should:

- Use an issuer/client/subject/token provisioned specifically for monitoring, with least privilege and non-sensitive data.
- Have specific audience/scope for the RS and a **side-effect-free** route.
- Have an active token for positive control and an inactive/revoked token for negative control; do not fabricate opaque tokens using random strings and pretend they represent valid tokens.
- Log correlation ID, release/region/RS cohort, probe result enum, and duration; never log raw tokens.
- Use low rates, fixed schedules, slight jitter, and circuits/budgets to avoid adding significant AS load.
- Have a rotation/reissue/revoke lifecycle for synthetic credentials, expiry, and cleanup.
- Restrict access to dashboards/reports, never allowing probe tokens to appear in logs.

**Do not reuse a single synthetic token forever** if the goal is to verify expiration/issuance/revocation; that token can expire, be revoked, stay cached stale, or leak. Create a controlled lifecycle: issue → verify → warm cache → revoke → verify denial → retire.

### Suggested Cadence (Adjust per SLO)

| Probe | Illustrative Cadence | Purpose |
| --- | --- | --- |
| AS connectivity/caller auth | 1–5 minutes | Catch dependency/credential errors |
| Positive Bearer route | 1–5 minutes/region | Prove real path accepts valid tokens |
| Negative wrong audience/inactive | Post-deploy + low periodic | Catch policy regressions |
| Revocation end-to-end | Per revoke SLO, staging and production synthetic | Measure freshness |
| DPoP/mTLS negative | Post-deploy/cert rotation and periodic | Catch downgrade/proof bypass |

These are illustrative cadences; **never run revocation probes using user tokens or tokens used by real workloads**.

## 23. JUnit/MockMvc: Smoke Probes Through the Real Filter Chain

The example below illustrates a **component test** for an existing Orders endpoint. The test must run with the production custom introspector bean or a bean replaced by a test delegate enforcing the same policy. The goal is sending raw Bearer headers and observing outcomes without constructing a fake Authentication.

```java
package example.operations;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class PostDeployOpaqueSmokeTest {
    @Autowired MockMvc mvc;
    @Autowired AtomicInteger asDelegateCalls;

    @Test
    void validSyntheticTokenPassesThroughRealBearerFilter() throws Exception {
        int before = asDelegateCalls.get();
        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_SYNTHETIC_ORDERS"))
            .andExpect(status().isOk());
        assertEquals(before + 1, asDelegateCalls.get());
    }

    @Test
    void wrongAudienceIsRejectedEvenWhenScopeMatches() throws Exception {
        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_SYNTHETIC_BILLING"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void inactiveTokenDoesNotReachBusinessHandler() throws Exception {
        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_SYNTHETIC_REVOKED"))
            .andExpect(status().isUnauthorized());
    }
}
```

**Conditions/limitations:**

- `T_SYNTHETIC_ORDERS`, `T_SYNTHETIC_BILLING`, `T_SYNTHETIC_REVOKED` must be recognized by the **test AS stub** and return deliberate metadata. These are not self-made opaque tokens usable in production.
- Endpoint `/api/orders/42` must exist, have fixtures, and **cause no side effects**; statuses `200/401` must match the app's contract.
- `AtomicInteger` is a test spy/fixture, not a production metric. With WireMock, verify form requests/caller credentials using test-only values.
- Do not use `with(opaqueToken())`: the helper constructs Authentication and can skip the introspector.
- Additional tests are needed for missing scope → 403, wrong tenant → 403/404, AS caller HTTP 401 → dependency outcome, AS timeout → fail-closed.
- Do not use production access tokens/RS secrets to run this suite.

## 24. WireMock: Verifying AS Caller and Response Semantics After Deployment

A test AS stub can confirm the RS actually calls the right endpoint:

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class IntrospectionContractSmokeTest {
    static final WireMockServer AS =
        new WireMockServer(options().dynamicPort());
    static { AS.start(); }

    @Autowired MockMvc mvc;

    @DynamicPropertySource
    static void configureAs(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> AS.baseUrl() + "/introspect");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> "orders-rs-test");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> "test-only-secret");
        registry.add("app.security.expected-audience", () -> "orders-api");
    }

    @BeforeEach void resetStub() { AS.resetAll(); }
    @AfterAll static void stopStub() { AS.stop(); }

    @Test
    void activeWrongAudienceIsRejectedByResourceServer() throws Exception {
        AS.stubFor(post(urlEqualTo("/introspect"))
            .withRequestBody(containing("token=T_SYNTHETIC_BILLING"))
            .willReturn(okJson(
                "{\"active\":true,\"aud\":\"billing-api\","
              + "\"scope\":\"orders.read\",\"sub\":\"probe-user\"}")));

        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_SYNTHETIC_BILLING"))
            .andExpect(status().isUnauthorized());

        AS.verify(1, postRequestedFor(urlEqualTo("/introspect"))
            .withRequestBody(containing("token=T_SYNTHETIC_BILLING"))
            .withHeader("Authorization", matching("Basic .+")));
    }

    @Test
    void activeFalseIsNotTreatedAsHttpSuccessAuthentication() throws Exception {
        AS.stubFor(post(urlEqualTo("/introspect"))
            .withRequestBody(containing("token=T_SYNTHETIC_REVOKED"))
            .willReturn(okJson("{\"active\":false}")));

        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_SYNTHETIC_REVOKED"))
            .andExpect(status().isUnauthorized());
    }
}
```

**This is an integration-test fragment**, not a complete standalone file. The application needs a custom introspector bean reading the URI from the property and attached to the SecurityFilterChain; endpoints/fixtures must exist. `containing(...)` is only a simple matcher; strong contract tests should parse form-urlencoded to check the exact token field and verify `Content-Type`. `Basic .+` proves the scheme, not the exact test secret; tests can check the header against the expected test-only credential, but **never print it to logs**.

**Do not turn the local HTTP stub AS into a production configuration.** Production endpoints must use TLS/hostname verification and real credentials managed outside source code.

## 25. Verifying No Side Effects When a Token Is Rejected

After deployment, a wrong-audience or inactive token must not trigger business logic and merely return 401 at the end. For protected mutation endpoints, check before/after state:

```java
// Fragment minh họa; repository/service là thành phần của ứng dụng.
@Test
void wrongAudienceCannotApproveOrder() throws Exception {
    var before = orderRepository.findSnapshot(42L);

    mvc.perform(post("/api/orders/42/approve")
            .header("Authorization", "Bearer T_SYNTHETIC_BILLING"))
        .andExpect(status().isUnauthorized());

    var after = orderRepository.findSnapshot(42L);
    assertEquals(before, after);
    // Nếu có outbox/event, verify không có record mới.
    // Nếu service spy, verify(orderService, never()).approve(...).
}
```

**Assertions to verify:**

- Controller/service methods do not execute if token admission fails.
- DB row/version does not change.
- No outbox, event, queue, payment, email, or external call is created.
- SecurityContext does not hold a mock Authentication after request failure.
- Error responses/challenges do not echo raw tokens, AS payloads, or principal PII.
- Positive controls with valid tokens still execute mutations exactly once.

## 26. Runbook: Wrong-Audience Token Accepted After Deployment

This is a **high security severity** incident. Prioritize containment and preserving redacted evidence.

### Step 1 — Stop Rollout and Scope the Impact

Pause progressive rollout; record release ID, RS/resource, region, route template, policy/config version, AS cluster, cache namespace, and correlation ID. Do not put raw access tokens, `Authorization` headers, or principal attributes into incident tickets.

### Step 2 — Confirm the Real Request Path

Check gateway routes, direct backend access, exact SecurityFilterChain/matchers/order, custom introspector bean, and custom filters. Check whether client-supplied `X-Audience`, `X-Issuer`, or `X-Authenticated-User` are trusted. Use synthetic tokens to reproduce.

### Step 3 — Separate AS Verdict and RS Admission

Did the AS return `active:true` with the wrong audience, or was AS metadata cached from another RS? Did AS HTTP 401 caller-auth fail while custom code turned it into a principal? Inspect parser, exact audience check, exception handling, and policy projection.

### Step 4 — Check Cache Isolation

Does the cache key include issuer, authenticated RS caller, expected resource, policy version, and HMAC token fingerprint? Are cache entries read across Orders/Billing? Do L1/L2 have stale records or late positive fills after revoke? If integrity/cross-RS contamination is suspected, isolate the namespace per incident procedure.

### Step 5 — Contain

Restore the audience guard at the right RS, close gateway bypass paths, block wrong-audience token forwarding, and revoke/rotate credentials per AS policy if exposure is indicated. **Do not expand the audience allowlist to "fix" 401/403 errors.**

### Step 6 — Verify Across the Fleet

Run wrong-audience synthetic probes across every RS/region/pod cohort, checking HTTP denial and no side effects. Verify cache flush/invalidation if needed; do not treat unresponsive pods as having denied.

### Step 7 — Regression and Incident Closeout

Add tests for AS `active:true` + wrong aud + matching scope, cross-RS cache isolation, raw Bearer filter-chain, gateway/direct backend, and DB no-side-effect. Assess accessed data via permitted audit logs; notify per organizational incident procedures.

## 27. Runbook: Revoke Lag Exceeds SLO

### Step 1 — Confirm Source Timestamp

Obtain the revoke commit timestamp from the AS/authoritative event source; do not use the time the client clicked logout if the AS commit happened later.

### Step 2 — Find the Last Region/Pod Still Accepting

Isolate L1/L2 cache hits, remaining TTL, AS replica lag, invalidation consumer lag, dropped events, Redis failover, and in-flight requests. Probe timeout/unavailable is **inconclusive**, not a denial.

### Step 3 — Stop Stale Extension

Check whether absolute TTL is reset on hits, whether cache exceeds `exp`/revocation budget, whether stale-while-revalidate allows indefinite positive use, or whether circuit-open fallback uses expired cached evidence.

### Step 4 — Isolate Cache and Restore Authoritative Checks

Per policy, shorten TTL/disable positive caching or force re-introspection; if Redis is a required revoke ledger and its state cannot be trusted, fail closed/route traffic per approved plan. Do not flush shared cache system-wide without understanding the impact on AS load.

### Step 5 — Re-Measure End-to-End

Run revoke probes across all regions, recording last accepted/first denied per RS, event lag, and uncertainty. Close only when lag is within approved SLO and no stale tokens are accepted.

## 28. Runbook: AS Unavailable or Wrong RS Introspection Credentials

| Symptom | Possible Cause | Action |
| --- | --- | --- |
| AS HTTP 401/403 spikes after rotation | RS client secret/cert/permission | Check secret version, client registration, overlap |
| AS HTTP 429 spikes | Rate limit/traffic burst/retry amplification | Reduce retries, apply backpressure, check cache/churn |
| AS 5xx/timeout | AS outage, network, pool exhaustion | Circuit/bulkhead, bounded retries, fail closed |
| TLS hostname/CA error | Certificate/truststore/SNI | Restore trust chain; do not disable validation |
| Redis down while AS healthy | Optional cache failure | Direct AS verify within budget if policy permits |
| Redis required ledger down | No authoritative revoke evidence | Fail closed or approved alternate authority |
| Both AS + Redis down | No fresh evidence | No principal; controlled 5xx/503 |

**Do not turn dependency outages into `active:false`** or authenticated guests. Invalid tokens and unavailable verification have different client-facing semantics, alerts, and remediations.

## 29. Rollback: Restoring the Previous Version Without Resurrecting Old Cache Policies

Rolling back code does not automatically roll back **security state**. Before reverting to an old artifact, check:

1. Is the old version compatible with the current cache codec/schema/policy version?
2. Could cache key namespaces cause the old version to read projections from the new version?
3. Do revocation tombstones/events remain valid after rollback?
4. Have RS introspection caller credentials/certificates been rotated; can the old version read the new secret reference?
5. Was expected audience/issuer policy legitimately changed in the new release?
6. Did database/outbox/schema have backward-incompatible migrations?
7. Does rolling back reintroduce a patched security vulnerability? If so, use a **containment patch/traffic isolation**, not blind rollback.

### Rollback Verification

- Deploy the known-safe artifact and compatible config.
- Check positive/negative raw Bearer probes.
- Check AS caller credentials and TLS.
- Check cache namespace/TTL/invalidation and revoke probes.
- Verify all regions/pods run the intended policy.
- Monitor error rates, p95/p99, AS attempts, and authorization denials.
- Record the rollback reason and regressions to fix before the next deployment.

**Do not delete tombstone/revocation state to "clean the cache."** Do not roll back by disabling audience checks or using token acceptance fallbacks.

## 30. Change Management for Audience, Scope, and AS Credentials

The following changes can affect multiple RSs:

| Change | Check Before | Check After |
| --- | --- | --- |
| Add audience/resource | AS issuance contract, recipient policy, gateway routes | Cross-RS positive/negative matrix |
| Remove old audience | Consumer inventory, token lifetime overlap | Old tokens expire/reject accurately, no valid access lost |
| Scope rename | AS grant/client mapping, downstream policies | Old/new scope mapping, no implicit escalation |
| RS introspection secret rotation | AS caller registration, dual credential overlap | Canary call with new credential, retire old |
| AS certificate rotation | Truststore, SNI, client mTLS if used | TLS probe, no trust-all fallback |
| Cache policy/TTL change | Revocation SLO, namespace version | Expiry/revoke probes, no stale acceptance |
| Issuer migration | Trusted issuer registry, AS token lifecycle | No cross-issuer cache reuse or fallback |

**Changing audience/scope is a change to the authorization contract**, not just a config edit. Have a rollout/rollback plan and define how previously issued tokens are handled under lifetime/revocation policies.

## 31. Release Evidence: What to Record for Auditability

A good release report tells the next on-call engineer **what was checked, where, with what version, what the result was, and what limitations remain**.

| Evidence | What to Record | Do Not Record |
| --- | --- | --- |
| Artifact | Image digest, release ID, build/test reference | Credentials/secrets |
| Runtime | JDK/Spring versions, pod/region cohort | Full environment dump |
| Config | Policy version, expected resource ID, cache TTL profile | Secret values, private keys |
| AS verification | AS cluster ID, caller credential version ID, probe outcome | Raw Basic header, token form body |
| Positive/negative probes | Synthetic fixture ID, route template, outcome, latency | Raw access token/subject PII |
| Cache/revocation | TTL, invalidation lag, last-denial measurement | Redis key/HMAC fingerprint |
| Observability | Dashboard snapshot/query version, alert outcomes, log scan | Principal claims, trace baggage secrets |
| Rollout | Canary percentage, timestamps, gate decisions | Unredacted customer requests |
| Exception | Risk acceptance owner, expiry, compensating control | Vague "known issue" without owner |

**Note:** Fixture IDs must be synthetic identifiers managed by the harness, not token fingerprints used in production metrics. Evidence retention and access must comply with the organization's security/audit policies.

### Sample Release Verification Record

```yaml
release:
  id: orders-api-2026-12-05.3
  artifactDigest: sha256:<approved-image-digest>
  regionCohorts:
    - apac-a
    - apac-b
  policyVersion: opaque-audience-v4
  cachePolicyVersion: introspection-cache-v2
verification:
  positiveBearerProbe: PASS
  inactiveTokenProbe: PASS
  wrongAudienceProbe: PASS
  insufficientScopeProbe: PASS
  wrongTenantProbe: PASS
  asCallerAuthentication: PASS
  redisHealth: PASS
  revocationFreshness: PASS
  noUnauthorizedSideEffects: PASS
observability:
  dashboard: orders-opaque-token-post-deploy
  alertDryRun: PASS
  sensitiveDataScan: PASS
decision:
  rollout: APPROVED
  owner: platform-on-call
  verifiedAt: 2026-12-05T04:30:00Z
```

This is an **illustrative sample record**, not an executed deployment result. Do not use fake image digests or mark PASS without real probe evidence.

## 32. Automation Pipeline: Sequential Gates and Clear Failures

A pipeline can be organized as:

```mermaid
flowchart TD
    A["Deploy canary"] --> B["Wait for readiness"]
    B --> C["Check config/version fingerprint"]
    C --> D["AS caller + TLS smoke"]
    D --> E["Positive Bearer probe"]
    E --> F["Negative Bearer probes"]
    F --> G["Cross-RS/cache isolation"]
    G --> H["Revocation probe"]
    H --> I["Telemetry + side-effect checks"]
    I --> J{"All gates pass?"}
    J -- "No" --> K["Pause rollout + report blocker"]
    J -- "Yes" --> L["Promote traffic slice"]
    L --> M["Repeat per region/cohort"]
    M --> N["Post-rollout stability window"]
```

**Do not run all probes in parallel if they share token/cache state.** For example, a revoke probe may deactivate a token while a positive probe is still running; a negative probe may warm negative cache and affect another test's outcome. Isolate fixtures by case, namespace, and lifecycle; use a dependency graph to run independent items in parallel.

### Suggested Stages and Conditions

| Stage | Action | Gate |
| --- | --- | --- |
| deploy-canary | Roll out 1 pod/small slice | Pod healthy, right release/config |
| as-smoke | AS TLS + caller-auth probe | AS authenticated, response parse valid |
| bearer-positive | Raw Bearer synthetic active | Protected route allowed per policy |
| bearer-negative | Inactive/wrong aud/expired | Denied, no side effects |
| cache-contract | Warm/hit/expire/revoke | TTL/context/revoke SLO |
| cross-resource | Orders/Billing/Inventory matrix | No cross-RS acceptance |
| telemetry | Metrics, scrape, redaction | Counters/alerts visible, no secrets |
| promote | Increase traffic | All security + SLO gates pass |
| post-rollout | Run all regions/cohorts | No regression in stability window |

**When a stage fails, outputs must classify the failure**: TOKEN_INVALID, WRONG_AUDIENCE, AS_CALLER_AUTH_FAILED, AS_UNAVAILABLE, CACHE_INTEGRITY_ERROR, REVOCATION_SLO_BREACH, PROBE_INCONCLUSIVE. Do not lump all errors into SMOKE_TEST_FAILED because on-call needs to know the right runbook.

## 33. Testing Configuration Drift and Secret/Certificate Lifecycle

A release may pass in canary yet fail after rollout due to secret rotation, pod restarts, or region config drift. After deployment, check:

- Pods in the same cohort share the expected config/policy fingerprint.
- No pod retains an old secret/certificate version past the overlap window.
- AS client registrations for each RS/caller are active and least-privilege.
- Truststores/certificate chains are uniform across regions.
- DNS/AS endpoint routing has not drifted to staging/another issuer.
- Cache namespaces/codecs/policy versions are not mixed across deployments.
- Rollback artifacts can read new secret references and do not read incompatible cache schemas.
- No debug flag, permissive matcher, `permitAll`, trust-all TLS, or fail-open flag remains enabled.

**Do not compare raw config dumps** if they contain secrets. Compare fingerprints/version IDs of secret references and canonicalized non-secret values.

### Checking Certificates and mTLS

| Component | Before Deploy | After Deploy |
| --- | --- | --- |
| AS server certificate | Chain, SAN/hostname, expiry, trust anchor | TLS probe from every region |
| RS client certificate | EKU/SAN/expiry/key access | AS caller mTLS auth succeeds |
| Gateway-to-RS mTLS | Identity mapping and client CA | Direct/gateway route tests |
| Certificate rotation | Overlap/retirement schedule | Old cert rejected post-retirement, new cert accepted |
| Certificate-bound token | `cnf` thumbprint contract | Right cert passes, wrong cert denied |

**Do not disable certificate validation when certificate rotation fails.** If the new cert is not working yet, pause/roll back per the approved credential plan; do not downgrade to anonymous/plain Bearer if policy requires mTLS.

## 34. Operational Test Matrix: 60 Post-Deployment Cases

Each case should record **synthetic fixture ID, release/region, HTTP outcome, AS/cache calls, metrics, exception class, and business side effects**. Do not assert status alone.

| ID | Probe | Mandatory Outcome |
| --- | --- | --- |
| **OPS-01** | Pod liveness | Process alive; does not restart on transient AS outage |
| **OPS-02** | Policy-based readiness | Does not receive protected traffic if unable to verify per contract |
| **OPS-03** | Startup | Does not wait indefinitely for user tokens/active AS to bootstrap |
| **OPS-04** | Release/config fingerprint | Right artifact/policy cohort |
| **OPS-05** | AS endpoint DNS/TLS | Right trusted AS, hostname verified |
| **OPS-06** | RS caller credential | AS caller auth succeeds |
| **OPS-07** | Wrong AS caller secret | Dependency/auth error; does not treat user token as inactive |
| **OPS-08** | AS HTTP 200 active true | Token admission proceeds to aud/exp/scope checks |
| **OPS-09** | AS HTTP 200 active false | 401 invalid token, no principal |
| **OPS-10** | AS HTTP 401/403 | Dependency/caller error, do not negative-cache |
| **OPS-11** | AS timeout | Fail closed, bounded deadline |
| **OPS-12** | AS HTTP 429 | Bounded backoff, no retry storm |
| **OPS-13** | AS HTTP 5xx | Fail closed, dependency alert |
| **OPS-14** | AS malformed JSON/active type | Do not create principal |
| **OPS-15** | Positive Bearer smoke | Raw header through real filter chain, route allowed |
| **OPS-16** | Inactive Bearer smoke | 401, no business side effects |
| **OPS-17** | Wrong audience | 401/deny, even when scope string matches |
| **OPS-18** | Missing scope | 403, do not report token inactive |
| **OPS-19** | Wrong tenant/object | 403/404, no data leakage |
| **OPS-20** | Expired token | Reject even if cache record key exists |
| **OPS-21** | Wrong issuer | Reject; do not probe arbitrary ASs |
| **OPS-22** | Multi-audience recipient policy | Exact policy, not just list membership |
| **OPS-23** | Multiple SecurityFilterChains | Protected route does not bypass custom introspector |
| **OPS-24** | Custom introspector bean wiring | Actual chain invokes the right bean |
| **OPS-25** | Gateway-to-backend | Strips client identity/audience headers |
| **OPS-26** | Direct backend access | Does not bypass trusted authn boundary |
| **OPS-27** | L1 positive hit | Evidence fresh, still checks audience/exp |
| **OPS-28** | L1 expired entry | Revalidate, do not count as usable hit |
| **OPS-29** | L2 positive hit | Right issuer/caller/resource/policy namespace |
| **OPS-30** | L2 wrong-context record | Reject + integrity/security alert |
| **OPS-31** | Negative cache hit | Fast deny, not authenticated |
| **OPS-32** | AS timeout cache behavior | Never cache timeout as active true/false |
| **OPS-33** | Positive TTL vs exp | Does not exceed exp |
| **OPS-34** | Positive TTL vs revoke budget | Does not exceed approved freshness budget |
| **OPS-35** | Sliding TTL | Hits do not reset absolute deadline |
| **OPS-36** | Revoke event | All RS regions deny within SLO |
| **OPS-37** | Late positive cache write | CAS/tombstone prevents stale resurrection if used |
| **OPS-38** | Redis failover | Does not use old records past deadline |
| **OPS-39** | Optional Redis outage | Direct AS verify if policy allows |
| **OPS-40** | Required Redis ledger outage | Fail closed/approved alternate authority |
| **OPS-41** | Cache capacity/eviction | Bounded memory, no unbounded negative pollution |
| **OPS-42** | Cache codec/schema rollout | Does not reuse old projections with wrong policy |
| **OPS-43** | Cache clear/cold start | AS load stays bounded, no auth bypass |
| **OPS-44** | Cross-RS cache | Orders token not accepted at Billing |
| **OPS-45** | Issuer migration | No cross-issuer cache reuse |
| **OPS-46** | Credential rotation | New caller credential passes before retiring old |
| **OPS-47** | Certificate rotation | TLS/mTLS verifies without trust-all |
| **OPS-48** | DPoP proof missing | Reject, do not downgrade to Bearer |
| **OPS-49** | DPoP replay/ath/htu mismatch | Reject every request even on cache hit |
| **OPS-50** | mTLS certificate mismatch | Reject cnf mismatch |
| **OPS-51** | Downstream token exchange | New token carries right audience/scope |
| **OPS-52** | Forward original wrong-aud token | Downstream rejects |
| **OPS-53** | AS retry budget | Outbound attempts bounded |
| **OPS-54** | Connection pool saturation | Bounded queue/timeouts, no thread exhaustion |
| **OPS-55** | Circuit breaker open | Cache misses fail closed |
| **OPS-56** | Fresh positive cache + AS down | Allowed only within approved TTL/policy |
| **OPS-57** | Revocation probe timeout | Inconclusive, not counted as denied |
| **OPS-58** | Metric cardinality | No token/subject/fingerprint labels |
| **OPS-59** | Log/trace redaction | No Bearer/Basic/body/PII |
| **OPS-60** | Denied mutation request | DB/outbox/payment/queue unchanged |

**Mandatory gate priority:** OPS-08..14, OPS-15..24, OPS-27..40, OPS-44, OPS-46..50, OPS-53..60. Cases requiring Redis/AS failure injection should run in staging or controlled test environments, never inducing outages on production.

## 35. Ownership and On-Call Handoff

Post-deployment verification must define **who owns decisions** and who can recover each layer:

| Role | Responsibility |
| --- | --- |
| Release owner | Decides rollout gates, pause/promote/rollback |
| RS service owner | SecurityFilterChain, audience/scope/object policy, app config |
| Identity/AS owner | Introspection endpoint, client registration, active/revoke semantics |
| Platform/cache owner | Redis/L1 topology, TTL, eviction, invalidation, failover |
| Gateway/network owner | TLS, routing, header stripping, direct backend boundary |
| Security/on-call | Wrong audience acceptance, token leakage, fail-open, revocation breach |
| Observability owner | Metrics, dashboards, alerts, redaction, retention |

**Every alert needs a runbook and escalation path.** For example:

- AS HTTP 401 caller-auth → identity owner + RS credential owner.
- Wrong audience accepted → RS security owner + security on-call; stop rollout.
- Revocation lag exceeds SLO → AS + cache/platform + affected RS owners.
- Redis down → cache owner; RS owner decides fail-closed per policy.
- Sensitive token logging → security/privacy owner and service owner; restrict log access, perform incident handling.

### Handoff Record

At shift handoff, record:

1. Release/policy versions running per region.
2. Which gates passed/failed/were inconclusive.
3. AS/Redis/credential status and ongoing rotations.
4. Latest measured revocation freshness, polling interval, and confidence.
5. Cache TTL/namespace/version and known invalidation lag.
6. Open alerts, owners, next actions, and deadlines.
7. Verified rollback artifact/config.

Do not include raw access tokens, secrets, private keys, or principal dumps in handoffs.

## 36. Severity and Rollout Decisions

Classify severity by **security impact before availability impact**:

| Suggested Severity | Example | Action |
| --- | --- | --- |
| **Critical** | Wrong-audience token accepted; revoked token accepted outside SLO; denied mutation has side effect; fail-open when AS/Redis down | Stop rollout/contain immediately, incident response |
| **High** | Revocation lag near/exceeds budget; cross-RS cache contamination detected without confirmed acceptance; sender proof bypass | Pause rollout, reduce blast radius, investigate immediately |
| **Medium** | AS caller HTTP 401/403 with canary impact; Redis errors rise while AS fallback stays safe; p99 exceeds SLO | Pause or restrict rollout, fix dependency |
| **Low** | Hit rate drops due to TTL/traffic mix, dashboard panel missing while independent security probes pass | Monitor, file issue and owner |
| **Inconclusive** | Probe timeout, telemetry lost, synthetic issuer unavailable, not all regions verified | Do not promote until evidence is obtained |

**Do not downgrade severity due to low request rate or absence of customer complaints.** An audience bug can be exploited before business metrics show impact.

### Promote/Rollback Decisions

- **Promote:** all security gates pass, dependency health sufficient, SLOs and revoke freshness pass, evidence complete.
- **Pause:** insufficient evidence, dependency errors fixable in canary, or insufficient sample volume.
- **Rollback:** regression tied to new release, rollback artifact/config verified compatible and does not resurrect old vulnerabilities.
- **Containment instead of rollback:** if the old artifact has a similar flaw or rollback is incompatible with security state, isolate traffic/disable affected operations per incident plan.

## 37. Self-Check Questions

1. Why does pod Ready not prove the custom opaque introspector is being called?
2. What are the differences among liveness, readiness, dependency health, and synthetic auth probes?
3. Why should all RS pods not be restarted when the AS is temporarily unavailable?
4. What do a 401 negative probe and a 401 positive probe at the same time indicate?
5. Why do smoke tests need raw Bearer headers through the real SecurityFilterChain?
6. Which layers can a Spring Security Test helper creating a mock opaque Authentication bypass?
7. How does AS HTTP 200 `active:false` differ from HTTP 401 caused by a wrong RS caller secret?
8. If the AS returns `active:true` with audience Billing, what must Orders do?
9. Why does a matching scope not replace tenant/object owner checks?
10. Does a positive cache hit with remaining TTL prove the token has not been revoked at the AS?
11. Which timestamps must be measured to determine revoke commit-to-last-denial?
12. Why cannot a probe timeout be counted as token denied?
13. Which contexts must the cache key isolate when multiple RSs share Redis?
14. During credential rotation, why is AS HTTP 401 usually a dependency/caller incident?
15. Why not log Basic headers or raw tokens when investigating introspection errors?
16. What can a release change besides code that alters token behavior?
17. Why does shared cache between old and new versions need a policy/codec version?
18. If Redis is the authoritative revoke ledger, may a Redis outage fall back to direct AS calls?
19. When must DPoP proofs be verified if token metadata hits cache?
20. Can an Orders token be forwarded to Billing to reduce latency? Why or why not?
21. When is RFC 8693 Token Exchange appropriate for service-to-service calls?
22. Why does revoking the original token not automatically revoke every exchanged token?
23. Which metrics distinguish cache miss, AS inactive, and AS outage?
24. If hit rate rises while revocation lag exceeds SLO, may the release be promoted?
25. If metrics/scrape are down while synthetic probes pass, what decision is needed?
26. Why might rolling back code be insufficient if cache schema, secrets, or revocation state changed?
27. State three assertions needed for a wrong-audience mutation request.
28. Why must all pods/regions be checked after progressive rollout?
29. What are positive control and negative control in post-deploy verification?
30. What evidence should a release report store without storing tokens/secrets?

## 38. Pre-Signoff Checklist Before Concluding Deployment Success

- [ ] Correct image digest/release ID, JDK/Spring/HTTP client versions, and config/policy version.
- [ ] Secret reference/certificate version mounted properly; secret values not logged.
- [ ] AS URI is a trusted HTTPS endpoint with TLS hostname/CA validation enabled.
- [ ] RS introspection caller auth succeeds from all regions/pods.
- [ ] AS HTTP 200 `active:false` rejected; AS caller HTTP 401/403 classified separately.
- [ ] Custom `OpaqueTokenIntrospector` sits in the actual `SecurityFilterChain`.
- [ ] Smoke tests send raw Bearer headers through the real gateway/filter path.
- [ ] Positive token with valid audience/scope/owner is accepted.
- [ ] Inactive/revoked, expired, wrong audience, wrong issuer, and malformed metadata are rejected.
- [ ] Missing scope and wrong tenant/object are denied at the right layer.
- [ ] Denied requests produce no DB/outbox/payment/queue/external side effects.
- [ ] Cross-RS probes verify Orders/Billing/Inventory isolation.
- [ ] Gateway strips untrusted identity/audience headers; direct backend does not bypass trust.
- [ ] L1/L2 cache keys isolate issuer, RS caller, expected resource, and policy version.
- [ ] Positive TTL does not exceed `exp`, absolute max TTL, or revoke budget; hits do not reset TTL.
- [ ] Negative cache is bounded and does not store AS timeouts/credential errors as inactive.
- [ ] Redis schema/codec, ACL/TLS, failover, and invalidation state match the release.
- [ ] Revoke probe measures commit-to-last-denial across all regions; timeouts are inconclusive.
- [ ] Stale-fill races/late positive writes checked if architecture uses async invalidation.
- [ ] DPoP/mTLS proofs verified on every request, no downgrade to Bearer.
- [ ] AS/Redis outages and circuit-open states do not create default principals.
- [ ] Connection pool, retry, timeout, and bulkhead stay within budget; no retry amplification.
- [ ] Metrics/dashboards separate positive/negative/cache error/AS error/revoke lag.
- [ ] Metric labels/traces/logs contain no raw tokens, fingerprints, PII, or secrets.
- [ ] Actuator/Prometheus endpoints exposed only on a secure management boundary.
- [ ] Canary/progressive rollout gates pass; sample volume and stabilization window sufficient.
- [ ] Rollback artifact/config/cache/secret compatibility verified.
- [ ] Release evidence, alert owners, runbooks, and handoff records saved.

## 39. Key Takeaways and References

**Opaque token post-deployment verification must verify the running system, not just the built artifact.** Use synthetic positive/negative probes through the raw Bearer request path; verify AS verdict, audience, scope, expiry, sender binding, cache context, and object authorization; measure revoke commit-to-last-denial across all RS regions. Readiness/liveness/dependency health must be separated. AS caller HTTP 401, AS unavailable, and inactive token are three distinct outcomes. Cache hits do not prove a token is currently unrevoked; pod Ready does not prove the SecurityFilterChain is right; 401 does not prove a request caused no side effects. **Promote only when security gates, dependency health, observability, and SLOs all pass.**

**Standards and technical documentation:**

- RFC 6749 — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 7662 — *OAuth 2.0 Token Introspection*, response, error, caching: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 8693 — *OAuth 2.0 Token Exchange*: https://www.rfc-editor.org/rfc/rfc8693.html
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- RFC 8707 — *Resource Indicators for OAuth 2.0*: https://www.rfc-editor.org/rfc/rfc8707.html
- RFC 9110 — *HTTP Semantics*: https://www.rfc-editor.org/rfc/rfc9110.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
- Spring Security — *Servlet OAuth 2.0 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *Bearer Token Authentication*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html
- Spring Security — *Authentication Architecture*: https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html
- Spring Security — *Testing OAuth 2.0 with MockMvc*: https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html
- Spring Boot — *Actuator Endpoints and Health*: https://docs.spring.io/spring-boot/reference/actuator/endpoints.html
- Spring Boot — *Actuator Metrics*: https://docs.spring.io/spring-boot/reference/actuator/metrics.html
- Micrometer — *Meters and Registries*: https://docs.micrometer.io/micrometer/reference/concepts/registry.html
- Micrometer — *Timers*: https://docs.micrometer.io/micrometer/reference/concepts/timers.html
- Prometheus — *Query Functions*: https://prometheus.io/docs/prometheus/latest/querying/functions/
- Prometheus — *Histograms and Summaries*: https://prometheus.io/docs/practices/histograms/
- OpenTelemetry — *Semantic Conventions for HTTP*: https://opentelemetry.io/docs/specs/semconv/http/
- WireMock — *Request Matching*: https://wiremock.org/docs/request-matching/
- JUnit 5 — *User Guide*: https://docs.junit.org/current/user-guide/
