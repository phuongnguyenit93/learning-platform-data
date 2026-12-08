# Failover without losing security controls

Failover keeps APIs available when a gateway, load balancer, availability zone, region, or dependent service fails. However, shifting traffic to another node or network path can inadvertently alter which security controls are enforced. A standby gateway might lack the latest policies, another region might lag on token revocations, local rate limiters might reset full quotas, or traffic might hit the origin directly and bypass the WAF.

In API security, failover succeeds only when the system preserves its security invariants across both normal and failover modes. Availability must never be bought by bypassing authentication, authorization, tenant isolation, validation, rate limiting, or auditing. When a mandatory control cannot be upheld, the system must enter a constrained degraded mode or reject operations according to defined policy.

## 1. Understanding failover in API architecture

Failover is the process of shifting processing to a backup component when the active component no longer meets health, availability, or connectivity requirements. Switching may happen automatically via load balancers, DNS, service meshes, gateway clusters, or be triggered by operators.

Common failover scopes:

| Scope | Example | Security risks to control |
|---|---|---|
| Gateway instance | Switching from gateway A to gateway B | Policies, plugins, and configs must match across nodes |
| Availability zone | Shifting to another zone | Secrets, certificates, sessions, and rate limits must be available |
| Region | Shifting from primary region to standby region | Token revocation, tenant state, audits, and business data may lag |
| Upstream service | Switching to another provider or replica | Replacement endpoints must have appropriate trust, identity, and contracts |
| Control plane | Using cached config during config-service outage | Stale caches may omit new security rules |
| Data store | Failing over to replica databases or caches | Replica lag can produce stale permissions, state, or quotas |

Failover differs from ordinary load balancing. Load balancing distributes requests across eligible nodes; failover responds to outages or degradation and may change routing paths, data sources, or active policies. Both require ensuring every traffic-serving node is configured and verified against the same security baseline.

### 1.1. Distinguishing failover, fallback, and degraded mode

- **Failover:** shifting execution to a backup component.
- **Fallback:** using an alternate behavior or source when primary functionality is unavailable, such as serving time-bounded cached data.
- **Degraded mode:** continuing to provide a restricted subset of capabilities while specific dependencies or controls are unavailable.

These three mechanisms must be designed separately. Shifting to a backup gateway never implies skipping authentication. Using a cache never implies cached data is fresh enough for authorization decisions. Degraded mode must never broaden permissions or create unreconcilable side effects.

## 2. Defining security invariants preserved during failover

Before selecting traffic-switching mechanisms, identify the security conditions that must never change across processing paths.

Key invariants:

1. Every request is authenticated under the same trust model and equivalent credential checks.
2. Functional authorization and object/tenant authorization continue to execute.
3. Validation, size limits, and business-state checks are never bypassed.
4. Rate limits, quotas, and concurrency caps do not multiply beyond designed tolerances.
5. TLS, mTLS, certificate validation, and outbound allowlists remain active.
6. Secrets and signing keys are accessible only to workload identities with appropriate permissions.
7. Audit events are recorded with traceable request IDs, actors, tenants, actions, and outcomes.
8. Retries or regional shifts do not create duplicate side effects.
9. Traffic cannot bypass gateways/WAFs to reach origins against policy.
10. When a mandatory control cannot be verified, the system applies its defined fail-safe behavior.

A practical rule is maintaining a comparison table of invariants between primary and standby. If a control exists only on primary, standby is not ready to serve production traffic.

## 3. Failover models and trade-offs

| Deployment model | How it works | Pros | Considerations |
|---|---|---|---|
| Active-passive | One cluster handles live load; another stands by | Clear role and write boundaries | Standby may drift to stale configs or lack load testing |
| Active-active | Multiple clusters handle traffic concurrently | High fault tolerance and load distribution | Requires syncing policies, keys, quotas, revocations, and audits |
| Zone failover | Shift to another zone within the same region | Typically lower latency and smaller data divergence | Depends on inter-zone replication and networking |
| Regional failover | Shift to a different geographic region | Survives wide-area outages | Faces replica lag, legal differences, and data residency |
| Upstream failover | Switch to an alternate provider/endpoint | Preserves capability during dependency outages | Replacement providers must be vetted with compatible contracts |

No failover model is automatically secure. Active-active can cause quotas to be tracked separately per region; active-passive can leave standby running old policies; regional failover can read stale membership data. Document trade-offs clearly in designs and runbooks.

## 4. Controlled failover architecture

A reference architecture:

~~~mermaid
flowchart TD
    C[API clients] --> E[DNS / global traffic manager]
    E --> W[WAF and edge policy]
    W --> G1[Primary gateway cluster]
    W --> G2[Standby gateway cluster]
    G1 --> S1[Application services]
    G2 --> S2[Application services]
    G1 --> P[Shared or replicated security policy]
    G2 --> P
    G1 --> A[Audit pipeline]
    G2 --> A
    S1 --> D[Data and business systems]
    S2 --> D
    H[Health and failover controller] --> E
    H --> G1
    H --> G2
~~~

In practice, policies may be distributed via a control plane, config repository, or policy service; audits may be buffered during link interruptions. Whatever implementation is chosen, maintain a managed policy source and a mechanism to verify nodes loaded the right version before serving traffic.

### 4.1. Separating data plane and control plane

The data plane handles live requests: routing, TLS termination, authentication, rate limiting, filtering, and forwarding. The control plane manages routes, certificates, policies, features, and data-plane configs.

When the control plane fails, the data plane can continue running the most recently verified configuration for a bounded period. However:

- Cached configs must carry a version, load timestamp, and validity TTL.
- Expired or revoked policies must trigger explicit behavior.
- Emergency changes like key revocations or disabling sensitive endpoints need a priority distribution channel.
- Never allow the data plane to revert to a permissive default policy when unreachable from the control plane.
- New nodes must not receive traffic until mandatory policies are loaded and verified.

If the validity of the current config cannot be confirmed, readiness checks must reflect that so the traffic manager withholds traffic from unready nodes.

## 5. Authentication must stay consistent across nodes

Failover must never alter credential semantics. A token valid on primary must be evaluated under identical issuer, audience, algorithms, lifetimes, and trust anchors on standby.

### 5.1. JWTs and signing keys

If gateways verify JWTs offline via JWKS or public keys, every node needs identical issuer/audience settings and allowed algorithm lists:

- Accept only configured algorithms; never infer algorithms from token headers.
- Verify signature, issuer, audience, expiration, and not-before.
- Validate key IDs and accept keys exclusively from trusted issuers.
- Synchronize key rotations so primary and standby both accept new keys during defined transition windows.
- Retire old keys once valid token windows expire and per revocation procedures.
- Never fetch JWKS URLs arbitrarily specified inside tokens.

Never distribute private signing keys to gateways that only need signature verification. Prefer public keys/JWKS for verification and keep private keys inside KMS/HSM or the authorized identity provider.

### 5.2. Token revocation and session state

Offline JWTs remain valid until expiration unless the system checks revocation or session versions. If primary receives a user-lock event while standby has not received it, failover may let old tokens keep working.

Options:

- Short-lived access tokens paired with centrally managed refresh tokens.
- Token introspection for actions requiring up-to-date state.
- Shared denylists or session versions with appropriate consistency guarantees.
- Revocation events broadcast and acknowledged across regions.
- Step-up or re-authentication for high-impact operations when session state is uncertain.

Never cache revocation status indefinitely. Define maximum acceptable lag and behavior when revocation sources are unavailable. For sensitive actions, if revocation status cannot be verified as required, reject or route to manual review.

### 5.3. Session cookies and sticky sessions

Sticky sessions reduce cross-node request hopping, yet should never be the sole security mechanism. If the node holding a session fails, failover must either verify the session via a shared store or require re-authentication per policy.

Never replicate session state in an unsigned or unencrypted custom cookie. Cookies must retain `Secure`, `HttpOnly`, and `SameSite` per client type; session IDs require sufficient entropy, post-authentication rotation, and revocation on logout or incidents.

## 6. Authorization and tenant isolation during regional shifts

The gateway can enforce broad scopes, but object authorization must typically execute in application/domain services. Gateway failover must never become a way to bypass deeper checks.

Principles:

- Principal, action, object, and context policies must match between primary and standby.
- Tenant context must derive from verified credentials or memberships.
- Never trust `X-Tenant-ID` or internal headers sent directly by clients.
- Receiving services must authenticate the gateway source via mTLS or workload identity.
- Tenant/object filters must be enforced in the appropriate service or repository.
- Policy caches must be scoped by tenant and version; never serve one tenant's cache to another.

### 6.1. Never trust internal headers without source verification

Gateways often attach headers like `X-Authenticated-User`, `X-Tenant-ID`, or `X-Forwarded-For`. If origins are directly reachable from the Internet or untrusted networks, attackers can supply those headers themselves to spoof principals or tenants.

Protections:

1. Origins accept traffic exclusively from authorized gateways or service identities.
2. Gateways strip client-supplied identity headers before generating fresh ones.
3. Gateway-to-origin connections use mTLS or an equivalent workload identity mechanism.
4. Applications verify the calling gateway and the format/origin of security context.
5. For sensitive actions, applications still verify permissions and object scope against trusted data.

Failing over to another gateway must preserve the exact same header-stripping and overwriting behavior. Never leave a standby node missing a plugin or rule that lets clients forge context.

### 6.2. Replication lag in memberships and ownership

In multi-region setups, memberships, ownership, assignments, or user lock states may replicate asynchronously. Failing over to a region with stale data may allow a revoked user to keep operating.

Identify data requiring strong consistency:

- Administrative role and permission changes.
- Tenant membership or API key revocations.
- Ownership, assignment, or sharing permission changes.
- Account lock states or security restrictions.
- Approvals and financial transaction states.

When data freshness cannot be guaranteed, restrict actions relying on that data or require verification against a higher-consistency source. Never assume replication has caught up merely because standby nodes report healthy.

## 7. Rate limits, quotas, and abuse controls during failover

A common flaw is rate limiters storing counters in each gateway's local memory. When primary allows 100 requests/minute and standby also allows 100 requests/minute, failover or active-active setups can double the effective limit. Attackers can deliberately trigger failures to gain extra budget.

### 7.1. Choosing how to preserve quotas

| Implementation | Behavior during failover | Notes |
|---|---|---|
| Centralized counter | Gateways share one bucket | Requires HA, atomic updates, and latency handling |
| Replicated counter | Buckets sync across regions | Can overshoot when replication lags |
| Regional budget allocation | Each region receives a slice of quota | Total budget stays bounded if allocated properly |
| Local fallback budget | Nodes use a capped emergency budget | Requires TTL, caps, and metrics; never reset infinitely |
| Fail closed | Reject when quota cannot be verified | Fits high-risk or high-cost actions |

For hard quotas, account for consistency and overshoot. When using local fallbacks, grant a small time-bounded budget tied to tenant/action with a system-wide cap. Never reset full quotas every time a gateway restarts.

### 7.2. Preserving rate-limit dimensions

Rate limits may key on:

- Tenant and plan.
- User or API client.
- Endpoint/action and cost units.
- IP or network signals as a supplemental layer.
- Global capacity and upstream providers.

Failover must never drop these dimensions or collapse all traffic into one shared bucket. IPs must come from trusted proxies; never trust client-supplied `X-Forwarded-For`. Rate-limit keys should not store raw emails or personal data directly.

### 7.3. Abuse controls and challenges

Signals such as credential stuffing, enumeration, scraping, request velocity, and challenge state must be shared or re-evaluated per policy. If primary challenged a session, standby must not skip it merely due to missing local state. Challenge tokens must bind to principal, tenant, action, expiry, and single-use state; state stores must prevent replay across nodes/regions as required.

If risk services are unavailable, choose action-specific fallbacks. Public reads may proceed under emergency rate limits; refunds, credential changes, or privilege grants may require failing closed or manual review.

## 8. WAF, routing, and protecting the origin

Edge failover can introduce new routes to the origin. Misconfigured DNS or load balancers can let traffic bypass WAF, bot protection, request size limits, or TLS policies.

### 8.1. Origins must never expose bypass paths

- Firewalls/security groups permit only approved gateway/load-balancer sources.
- Origins have no public ingress when architecture mandates gateway-only access.
- Use mTLS or workload identity between edge and origin.
- Standby gateways must be included in the origin's allowlist.
- Audit IPv4, IPv6, secondary hostnames, and management ports to prevent bypass paths.
- Never point DNS failover directly at application nodes lacking equivalent edge controls.

### 8.2. Synchronizing WAF and API policies

Primary and standby require identical baselines for:

- Request size, header size, and body parsing.
- Allowed HTTP methods, path normalization, and content types.
- IP/network policies and bot controls.
- Rate limits, bursts, and connection caps.
- API schemas or anomaly detection rules.
- Denylists, allowlists, and emergency blocks.

A WAF does not replace application authorization. Requests passing the WAF still require authentication, functional permissions, object authorization, and validation.

### 8.3. Path normalization and routing

Gateway and origin must interpret paths identically. If primary normalizes paths differently from standby, a route blocked on primary might map to a sensitive endpoint on standby. Check:

- Encoded slashes, dot segments, and repeated slashes.
- Framework case sensitivity.
- Trailing slashes and path parameters.
- Header overrides or method overrides.
- Duplicate HTTP headers.
- HTTP/2-to-HTTP/1 translation.

Never rely solely on raw path string rules if backend routers interpret paths differently. Run contract tests through both gateway and origin to verify final routing and matching policies.

## 9. TLS, mTLS, and certificates during failover

Standby gateways need equivalent certificates, private-key access, trust stores, and TLS configurations. Never deploy expired certificates, mismatched hostnames, or disable peer verification to restore traffic quickly.

Required controls:

- Certificates matching the standby endpoint's exact hostnames/SANs.
- Private keys managed in KMS/HSM or proper secret stores.
- Rotation and overlap windows so primary and standby do not diverge unintentionally.
- Synchronized trust stores and CA bundles.
- mTLS for gateway-to-origin and service-to-service where required.
- Never allow downgrading to HTTP simply because an HTTPS endpoint fails.
- Monitor expiration and handshake failures per node/region.

If failover shifts traffic to a different hostname, clients must verify the new hostname's certificate. Never instruct clients to ignore certificate warnings or enable trust-all HTTP clients.

## 10. Health checks and traffic eligibility

Health checks decide which nodes receive traffic. Checking only TCP ports or process liveness lets traffic managers route requests to nodes lacking policies, missing keys, or disconnected from mandatory dependencies.

Distinguish:

- **Liveness:** process is running and not deadlocked.
- **Readiness:** node is ready to serve requests meeting all mandatory conditions.
- **Dependency health:** status of databases, policy stores, identity providers, or upstreams.

Gateway/API readiness can verify:

- Route and policy versions are loaded and verified.
- TLS certificates are valid and key material is accessible.
- Authentication/JWKS/introspection dependencies are healthy.
- Rate limiter and quota stores are available or fallbacks are properly active.
- Origin connectivity and service identities work.
- Audit pipelines or buffers can accept events.

Not every auxiliary dependency must mark a node unready when safe designed fallbacks exist. However, dependencies essential to security invariants must be enforced strictly. Health endpoints must never expose secrets, tokens, internal topology, or sensitive details to public callers.

### 10.1. Avoiding health-check storms

When a dependency fails, all gateways probing or reconnecting simultaneously can worsen dependency overload. Use appropriate intervals, timeouts, jitter, and circuit breakers. Health checks should be lightweight and create no business side effects.

### 10.2. Never fail over on a single transient error

A single timeout may stem from momentary network jitter. Rapidly switching regions causes flapping, drops caches, amplifies retries, and scatters requests across nodes. Use thresholds, evaluation windows, hysteresis, and cooldowns to trigger failover. For security incidents, maintain a separate audited emergency override procedure.

## 11. Retries, idempotency, and state consistency

Clients, gateways, or service meshes may retry requests on timeouts or connection resets. A request committed on primary may fail to return its response before traffic shifts to standby. If standby re-executes the side effect, the system may create duplicate payments, refunds, orders, or emails.

### 11.1. Retry only when safe

- Never blindly retry write operations.
- Use stable idempotency keys per logical operation.
- Bind keys to principal/tenant and action type.
- Store idempotency outcomes where both primary and standby can query them.
- Reject reuse of the same key with a different payload.
- Enforce retry budgets, exponential backoff, and jitter.
- Honor deadlines and `Retry-After`.

A `GET` request can be retried if semantics and rate policies allow. A `POST` money transfer may be retried only when the API/provider supports idempotency or provides an operation-lookup mechanism to determine status before resending.

### 11.2. Handling indeterminate outcomes

If the gateway drops the connection after the application committed yet before the client received the response, the client does not know whether the operation succeeded. Never infer failure solely from a timeout.

Design an operation resource:

1. Generate a unique operation ID.
2. Persist the request and idempotency key prior to side effects.
3. Execute state changes via transactions/state machines.
4. Allow authorized clients to poll operation status.
5. Use outbox/inbox or deduplication for events.
6. Reconcile with external providers when external status is unclear.

### 11.3. Data consistency during regional failover

Regional failover may read replicas lacking the latest writes. Classify data:

- Eventually consistent data, such as certain metrics or reports.
- High-consistency data, such as balances, payment states, role revocations, or idempotency records.
- Data reconstructible from event logs or providers.

Never allow replica lag to roll back payment state or permit a completed operation to execute again. For critical data, use appropriate replication/consensus or block writes until safe state is confirmed.

## 12. Fail-open vs. fail-closed per control

Fail-open permits requests when a control is unavailable; fail-closed rejects or pauses them. Do not choose a single blanket strategy for the entire system.

| Failed control | Potentially suitable behavior | Rationale |
|---|---|---|
| Authentication verifier | Reject or require re-authentication | Cannot verify identity |
| Revocation check | Reject sensitive actions; short-lived tokens per policy for low-risk reads | Avoids accepting revoked credentials |
| Object authorization data | Reject operations on unverified objects | Prevents cross-user/tenant access |
| Rate limit store | Bounded small fallback budget or reject | Prevents quotas multiplying per node |
| WAF/policy engine | Run last verified policy within TTL or drain node from traffic | Avoids falling back to permissive defaults |
| Audit pipeline | Durable bounded buffer; pause actions requiring mandatory audit | Preserves evidence and forensics |
| Non-critical analytics | Temporarily skip | Does not directly affect security invariants |
| Payment provider | Hold in pending state; never assume success | Prevents financial discrepancies |

Decisions must account for impact, compliance requirements, and recoverability. If audit buffers fill up or mandatory events cannot be recorded, trigger degraded mode or reject sensitive actions.

## 13. Auditing and observability across failover

When requests shift nodes or regions, operators must still trace the full journey. Use stable request/correlation IDs and record node, region, gateway version, policy version, and failover events.

Security audit events should capture:

- Actor or service identity.
- Tenant and safe object reference per data policy.
- Action/endpoint template.
- Authentication and authorization outcomes as reason codes.
- Node, region, route, and policy version.
- Timestamp, request ID, trace ID, and operation ID.
- Side-effect outcome or pending status.
- Failover/degraded-mode reason if applicable.

Never log access tokens, API keys, session cookies, or sensitive payloads. If the audit pipeline is temporarily unreachable, buffers must be protected, capacity-bounded, and support deduplicated retries. Never treat ordinary logs as an immutable audit substitute when business compliance demands stricter audit controls.

### 13.1. Metrics to monitor

- Traffic distribution across gateways, zones, and regions.
- Failover counts, duration, and flapping.
- Policy/config version mismatches across nodes.
- Authentication/authorization denials per node.
- Rate-limit decisions and local fallback budget consumption.
- TLS handshake errors and certificate expirations.
- Revocation propagation lag.
- Readiness failures and dependency health.
- Retry counts, idempotency conflicts, and duplicate events.
- Audit buffer depth, delivery lag, and dropped events.
- Upstream timeouts, circuit breaker states, and error rates.

Dashboards should compare primary and standby side by side. If 401/403, 429, or success rates shift anomalously after failover, investigate whether policies were dropped or quotas reset.

## 14. Safe failover runbook

Runbooks must specify both technical steps and security conditions before, during, and after traffic shifts.

### 14.1. Before failover

1. Identify incident scope and affected nodes/regions.
2. Verify standby runs the approved image, patches, policies, and config versions.
3. Verify certificates, trust stores, and workload identities.
4. Check authentication, revocation, tenant data, and quota dependencies.
5. Confirm WAF, routes, origin allowlists, and security groups.
6. Verify audit pipelines/buffers and traceability.
7. Identify in-flight or pending operations.
8. Select failover mode and degraded-mode levels per action group.

### 14.2. During failover

1. Shift traffic incrementally or by percentage where supported.
2. Never open direct-origin access to bypass the gateway.
3. Watch readiness and policy versions on receiving nodes.
4. Verify authentication, authorization, and rate limits with controlled test requests.
5. Preserve idempotency keys and operation IDs.
6. Monitor retries, duplicates, and indeterminate transactions.
7. Trigger fail-closed/manual review for actions that cannot be verified safely.
8. Log timestamps, operators, and decisions in audit trails.

### 14.3. After failover

1. Verify all traffic-serving nodes run identical expected policies/configs.
2. Reconcile quotas, revocations, sessions, and high-consistency state.
3. Reconcile financial operations and asynchronous events.
4. Confirm zero lost or duplicate audit events.
5. Confirm origins still accept traffic exclusively from valid gateways.
6. Monitor metrics and error rates during stabilization.
7. Fail back only after primary is patched, synchronized, and tested.
8. Document root cause and update tests/runbooks.

Failback is also a risky state transition. Never automatically revert to primary just because health checks turn green if policies, data replication, or certificates remain unverified.

## 15. Example: failing over between two gateway clusters

Suppose an API runs a primary cluster in Region A and standby in Region B behind a global traffic manager. Gateways verify JWTs, enforce WAF/rate limits, and forward requests to application services.

| Control | Region A | Region B readiness requirement before traffic |
|---|---|---|
| JWT issuer/audience | Policy version 12 | Identical policy or approved compatible version |
| JWKS/public keys | Key set K1/K2 | Has K1/K2 and identical rotation rules |
| Revocation | Live event stream | Lag within threshold; sensitive actions use secondary verification |
| Tenant policy | Policy version 45 | Version 45 loaded and verified |
| Rate limit | Distributed bucket | Shared bucket or allocated regional budget |
| WAF | Ruleset 31 | Identical ruleset and emergency blocks |
| TLS/mTLS | Certificate set C7 | Valid certificates, trust chains, and matching SANs |
| Audit | Pipeline A | Pipeline B or tested durable buffer |
| Idempotency | Shared store | Able to query shared operations/keys |

If Region B lacks the latest revocation state or cannot reach the idempotency store, low-risk reads may proceed under policy while blocking refunds, role changes, or transfers. Once mandatory dependencies recover, re-enable action groups gradually per runbook.

## 16. Failover testing and chaos engineering

Failover must be tested periodically in controlled environments. An architecture diagram or green health check does not prove standby shares the same security posture.

| Test category | Method | Expected result |
|---|---|---|
| Gateway loss | Terminate primary gateway | Traffic shifts to standby with equivalent policies |
| Policy drift | Leave standby on stale config | Readiness rejects or alerts; no traffic served outside policy |
| Token revocation | Revoke user then fail over immediately | Token rejected per consistency requirements |
| Key rotation | Rotate JWKS/signing keys during node shift | Valid keys accepted; retired keys dropped on schedule |
| Tenant isolation | Send forged tenant header through standby | Cannot spoof tenant or access cross-tenant data |
| Rate limits | Generate load on primary then fail over to standby | Quotas do not reset or multiply beyond tolerance |
| WAF bypass | Attempt direct origin access | Origin rejects unauthorized sources |
| TLS/mTLS | Present expired or wrong-SAN certs | Handshake rejected |
| Retry/replay | Timeout post-commit then retry via standby | No duplicate side effects created |
| Replica lag | Delay permission/state replication | High-consistency actions restricted |
| Audit outage | Sever audit pipeline | Buffer/fail-safe operates per policy; no silent drops |
| Upstream failover | Switch to backup provider | Endpoint, credentials, schema, and response validation remain intact |
| Health check | Break a mandatory security dependency | Node is never falsely marked ready |
| Failback | Restore primary with stale config/data | Traffic does not return before sync and verification |

### 16.1. Negative-path testing

Beyond verifying valid requests succeed, verify invalid requests remain blocked across all paths:

- Anonymous calls to authenticated endpoints.
- Users lacking functional permission calling sensitive actions.
- Same-tenant users lacking object permissions.
- Revoked tokens or wrong audiences.
- Requests exceeding quotas or sending oversized batches.
- Origins receiving client-forged identity headers.
- Requests with path-encoding discrepancies between gateway and application.

Run identical test suites against primary and standby, traversing gateways, load balancers, and backup network paths. Never test solely against the application service when production traffic crosses multiple layers.

## 17. Common mistakes

- **Standby checks only process liveness:** nodes without loaded policies still receive traffic.
- **Failover drops authorization:** backup gateways validate tokens without enforcing equivalent permissions.
- **Trusting client headers:** origins accept unverified tenant/user headers.
- **Publicly exposed origins:** attackers bypass WAF and gateway via direct calls.
- **Local rate limits reset:** each node grants fresh full quotas on failover.
- **Delayed revocations:** revoked tokens remain accepted in another region.
- **Infinite config caching:** stale policies keep running during control-plane outages.
- **Disabling TLS verification:** restoring traffic over insecure connections.
- **Retrying everything:** creating duplicate payments, refunds, or messages.
- **Shallow health checks:** probing only ports without verifying security dependencies.
- **Global fail-open:** dependency failure permits all operations.
- **Undifferentiated fail-closed:** halting low-risk operations needlessly.
- **Lost audits during regional shifts:** inability to investigate who performed an action.
- **Premature failback:** primary returns with stale data or configs.
- **Skipping periodic drills:** standby drift goes unnoticed until a real incident.

## 18. Pre-release checklist

- [ ] Failover diagrams exist for gateways, edge, zones, regions, and upstream dependencies.
- [ ] Security invariants are defined for primary, standby, and degraded modes.
- [ ] Standby runs approved images, patches, routes, WAF rules, and policy versions.
- [ ] Authentication, issuer/audience, JWKS, and key rotation are consistent.
- [ ] Token revocation/session state defines consistency requirements and propagation lag caps.
- [ ] Function, object, and tenant authorization continue enforcing inside the application.
- [ ] Client-sent identity/tenant headers are stripped or overwritten; origins authenticate gateways.
- [ ] Origins accept traffic solely from permitted gateways/load balancers.
- [ ] Rate limits, quotas, and concurrency never reset or multiply across nodes/regions.
- [ ] TLS/mTLS, certificates, trust stores, and hostname verification are preserved.
- [ ] Health checks separate liveness/readiness and verify mandatory security dependencies.
- [ ] Fail-open/fail-closed policies are chosen separately for authentication, authorization, quotas, audits, and business flows.
- [ ] Retries enforce budgets, backoff, deadlines, and idempotency for side effects.
- [ ] Replica lag cannot roll back permissions, payments, or idempotency state.
- [ ] Audits/traces retain request ID, actor, tenant, region, and policy version.
- [ ] Runbooks cover before, during, and after failover plus failback procedures.
- [ ] Tests cover gateway loss, policy drift, revocation, quotas, WAF bypass, TLS, replay, and audit outages.
- [ ] Alerts detect policy or security behavior divergence between primary and standby.

Failover preserves control when every node and backup path enforces the exact same security invariants, or proactively restricts capabilities when they cannot be verified. Sound designs account for policy/config drift, token revocation, distributed quotas, tenant state, retries, auditing, and origin access paths—while testing both failover and failback before real incidents occur.
