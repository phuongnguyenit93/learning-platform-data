# Writing Operational Runbooks

A good operational runbook must help on-call engineers determine **what is broken, which security boundaries are affected, which actions are safe to recover, and what evidence confirms the service has returned to normal**. With opaque access tokens, the difficulty is that token errors, Authorization Server (AS) errors, Resource Server (RS) credential errors, stale caches, and authorization errors can all surface under similar HTTP status codes. The runbook must distinguish them before an operator alters policy or opens permissions.

This hands-on lesson builds a runbook for the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The module covers opaque access tokens in OAuth 2.0, comparisons with JWTs, introspection, scope, audience, expiry, revocation, caching, and resilience. The prompt for the **Hands-On Project** chapter is **“Writing Operational Runbooks”**: creating a guide usable during on-call shifts, drills, deployments, and incident response for an RS system using opaque tokens.

SPECIAL_NOTE applies: the preceding lesson 459 passed YAML and Markdown readback; the scope of work is this next assigned lesson.

> **Operational Principle:** Never open permissions to fix a dependency outage. Never treat an AS timeout as an inactive token. Never use stale positive entries outside the freshness budget. Never log or share bearer tokens. Every production change must have an owner, approval, rollback path, and post-change security invariant verification.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Build a service map, owner map, dependency map, and escalation path.
2. Define the security invariants that must hold across all operational states.
3. Read dashboards to distinguish invalid tokens, authorization denials, and dependency outages.
4. Triage incidents involving the AS, introspection, caller authentication, cache, revocation, audience, and scope.
5. Perform secret/certificate rotations following overlap and verification procedures.
6. Handle suspected token leakage without exposing further credentials.
7. Recover the system after failover, deployment regressions, or telemetry incidents.
8. Use PromQL, kubectl, and synthetic probes following safe guidelines.
9. Collect evidence, perform handoffs, and write timelines and post-incident actions.
10. Test runbooks using tabletop and game-day scenarios.

## 2. Runbook Scope and Assumptions

The runbook uses a reference architecture:

- One or more OAuth 2.0 Authorization Servers.
- One or more Spring Security Resource Servers using opaque-token introspection.
- An AS introspection endpoint compliant with RFC 7662.
- RS authenticating itself to the AS using configured client authentication.
- Possible L1 in-process cache and L2 distributed cache.
- APIs enforcing scope/authority, audience/resource, expiry, and domain authorization.
- Telemetry comprising metrics, logs, traces, security audits, and synthetic probes.
- Deployments across multiple pods/regions with a change/incident management process.

This is a template runbook. Before applying it, fill in your environment's actual service names, namespaces, dashboards, endpoints, owners, SLOs, and commands. **Do not guess endpoints, credentials, cache TTLs, or failover targets from examples.** Bracketed values are placeholders that must be confirmed by the service owner.

## 3. What the Runbook Must Never Do

| Do not do | Why it is dangerous | Correct action |
| --- | --- | --- |
| Disable introspection so the API keeps running | Loses token state checking | Restore the AS or use cached evidence still fresh per policy |
| Accept all tokens when the AS times out | Fail-open authentication | Fail closed when no valid evidence exists |
| Change expected audience for rejected tokens | Accidentally opens resource boundaries | Investigate resource mapping and token issuance |
| Add broad scopes to fix a 403 | Grants system-wide permissions | Identify least-privilege permission and client owner |
| Raise cache TTL without evaluating revoke budget | Extends the window for using revoked tokens | Compute freshness and assess risk before changing |
| Negative-cache AS timeouts as inactive | Turns an outage into a false token state | Separate dependency errors from inactive |
| Retry indefinitely | Causes a retry storm and further overloads the AS | Deadlines, bounded retries, backoff/jitter |
| Disable TLS validation to fix handshakes | Enables MITM | Fix trust chain, hostname, or certificate |
| Copy raw tokens into tickets/chat | Creates additional places where credentials leak | Use synthetic fixture IDs and event references |
| Delete logs/audits during an incident | Loses evidence | Preserve per incident retention process |

## 4. Service Map and Pre-Shift Information to Fill In

A runbook is useful only when on-call engineers know where to find the right service and responsible owner. Maintain this table in the organization's managed operational documentation:

| Item | Value to fill in | Owner |
| --- | --- | --- |
| Resource Server | [RS service name] | Service owner |
| Environment/region | [prod/staging, region] | Platform |
| Namespace/deployment | [namespace/deployment] | Platform |
| Expected issuer | [trusted issuer ID] | Identity |
| Expected audience/resource | [resource ID] | RS owner |
| Introspection endpoint alias | [approved endpoint reference] | Identity |
| RS client registration | [client registration reference] | Identity |
| Credential secret reference | [secret-manager reference] | Identity/platform |
| L1/L2 cache | [cache name, TTL policy] | RS/cache owner |
| Revocation freshness budget | [approved duration] | Security + service owner |
| AS availability/latency SLO | [SLO link] | Identity |
| RS auth SLO | [SLO link] | RS owner |
| Dashboard | [dashboard URL] | Observability |
| Synthetic probe | [probe name and fixture reference] | SRE/security |
| Audit store | [restricted audit location] | Security |
| On-call/escalation | [team/channel/pager reference] | Service owner |
| Change/incident record | [system URL] | Incident commander |

Do not write secret values, private keys, tokens, or credentials into the table. Store only references to the secret manager and access-controlled documentation.

## 5. Owners and Responsibilities

| Role | Incident responsibilities |
| --- | --- |
| Incident commander (IC) | Determines severity, coordinates, approves risky actions, posts status updates |
| RS on-call | Checks filter chain, application, cache client, authorization, and rollback |
| AS/Identity on-call | Checks introspection endpoint, token state, client registration, issuance, and revocation |
| Platform/SRE | Checks network, DNS, TLS, pods, nodes, connection pools, Redis, and regional failover |
| Security incident lead | Evaluates token leakage, overprivilege, abuse, and blast radius |
| Observability owner | Dashboards, alerts, trace/log pipelines, redaction, and evidence |
| Business/domain owner | Confirms side effects, transaction state, and business impact |

One person may wear multiple hats in smaller systems, but an incident must have one clear IC. On-call responders must not unilaterally alter AS policy or expand audience/scope without owner approval.

## 6. Security Invariants to Uphold

The following conditions serve as release/incident guardrails:

1. No request may be authorized simply because the AS failed to respond.
2. No principal may be created from a malformed or unauthenticated introspection response.
3. Tokens must be active, unexpired, and intended for the right issuer/resource per contract.
4. Scopes/authorities must be sufficient for the current operation; unknown/broad scopes never auto-grant permissions.
5. Tenant, object ownership, transaction limits, and workflow state must still be checked.
6. Positive caching must not exceed expiry, absolute TTL, or the revocation freshness budget.
7. Cache keys/projections must isolate issuer, RS caller context, resource, and policy version.
8. AS caller credential errors must be distinguished from invalid user tokens.
9. Bearer tokens, client secrets, proof material, and private keys must not appear in telemetry.
10. Denied requests must produce no DB, payment, outbox, or queue side effects.

If you cannot prove an invariant still holds, apply an approved degraded mode or fail closed. Do not invent ad-hoc exceptions during an incident.

## 7. SLIs/SLOs and Thresholds to Fill In

Do not set one universal threshold across all environments. Before going on call, fill in owner-approved values:

| SLI/SLO | Definition | Threshold |
| --- | --- | --- |
| AS introspection availability | Ratio of AS attempts with valid responses | [AS availability SLO] |
| AS latency | p95/p99 by resource/region | [latency budget] |
| RS auth resolution latency | Logical resolution by source L1/L2/AS | [RS auth budget] |
| Dependency error rate | Timeout/5xx/429/TLS/caller-auth | [error budget] |
| Revocation freshness | Revoke commit to last acceptance/first denial | [revocation budget] |
| Cache invalidation lag | Event publish to cache apply | [invalidation budget] |
| Wrong-audience acceptance | Synthetic negative accepted | **0** |
| Forbidden-scope acceptance | Synthetic negative accepted | **0** |
| Revoked-token acceptance | Synthetic negative accepted outside budget | **0** |
| Audit delivery | Mandatory audit events durably stored | [audit delivery SLO] |

Zero-target security invariants must not be converted into an error budget allowing failures. A single synthetic wrong-audience token being accepted is a security incident and a release gate failure, even at very low traffic.

## 8. Severity and Incident Triggering

| Severity | Symptoms | Action |
| --- | --- | --- |
| SEV-1 / Critical | Wrong-audience or forbidden-scope token accepted; revoked token continues to be accepted past budget; exploitable token/secret leak; authorization fail-open | Trigger incident immediately, IC + Security + Identity + RS |
| SEV-2 / High | Widespread AS unavailability; RS caller credential errors; multiple RS instances unable to verify tokens; revoke lag exceeds budget without confirmed acceptance | On-call response, escalate to AS/Platform |
| SEV-3 / Medium | Cache/telemetry degraded with safe fallback; elevated latency while security probes pass | Service owner investigates, monitors SLO |
| SEV-4 / Low | Single misconfigured client, requests correctly denied; isolated alert not impacting SLO | Ticket to client/owner, monitor |

If there is evidence of a token being wrongly accepted, escalate severity immediately even if latency/availability dashboards look green.

## 9. First 5 Minutes Procedure

1. **Acknowledge alert** and open an incident record; note the start time.
2. Identify the affected resource, region, pod cohort, release, and request path.
3. Open the token security, AS dependency, and synthetic probe dashboards.
4. Classify the failure: invalid token, authorization deny, AS caller error, dependency unavailable, stale cache, or policy regression.
5. Check synthetic positive/negative probes; do not use user tokens.
6. Page the right owners per the service map; designate an IC if severity is SEV-1/2.
7. Freeze unrelated changes; preserve evidence.
8. Select the corresponding runbook; do not tweak policy/scope/audience to experiment.

### Quick Triage Checklist

- [ ] Did any synthetic wrong-audience/wrong-scope/revoked probe pass erroneously?
- [ ] Did the AS return HTTP 200 active false or an HTTP error?
- [ ] Is RS caller authentication receiving 401/403?
- [ ] Are AS timeouts/5xx/429/TLS/DNS increasing?
- [ ] What are the L1/L2/AS cache sources and invalidation lag?
- [ ] Is the issue isolated to one region/pod/release or fleet-wide?
- [ ] Was there a deployment/config/secret rotation near the incident start time?
- [ ] Are there business side effects or token leakage?
- [ ] Who owns the next step and when is the next status update?

## 10. Incident Classification Decision Tree

```mermaid
flowchart TD
    A["Alert / auth failure spike"] --> B{"Synthetic security invariant failed?"}
    B -- "Yes" --> C["SEV-1: contain, preserve evidence"]
    B -- "No" --> D{"AS introspection reachable?"}
    D -- "No" --> E["Dependency outage runbook"]
    D -- "Yes" --> F{"AS HTTP 401/403?"}
    F -- "Yes" --> G["RS caller-auth runbook"]
    F -- "No" --> H{"AS returned active=false?"}
    H -- "Yes" --> I["Token lifecycle / client issue"]
    H -- "No" --> J{"Audience or scope denied?"}
    J -- "Yes" --> K["Resource/policy mapping runbook"]
    J -- "No" --> L{"Cache stale/error?"}
    L -- "Yes" --> M["Cache/revocation runbook"]
    L -- "No" --> N["Response schema / application regression"]
```

The decision tree only helps select an investigation path; it does not replace checking evidence. If multiple branches occur together, handle security invariants and blast radius first, then availability/performance.

## 11. Safe Observation Commands

The commands below illustrate read-only Kubernetes operations. Replace namespace/deployment with verified values from the service map:

```bash
kubectl get pods,deployments,services,endpoints \
  -n "$NAMESPACE" \
  -l app="$RS_APP"

kubectl rollout status deployment/"$RS_DEPLOYMENT" \
  -n "$NAMESPACE"

kubectl rollout history deployment/"$RS_DEPLOYMENT" \
  -n "$NAMESPACE"

kubectl logs deployment/"$RS_DEPLOYMENT" \
  -n "$NAMESPACE" \
  --since=15m \
  --all-pods=true
```

Notes:

- Search logs using route templates/reason enums; never search using raw tokens.
- Do not enable debug HTTP wire logging for the introspection client if it can print Authorization headers/bodies.
- Do not run commands dumping Kubernetes Secrets or the entire environment into an incident ticket.
- Do not paste outputs containing secrets, cookies, tokens, or PII into chat/tickets.
- Do not restart/scale/rollout undo just to “try”; those are changes requiring IC/service owner approval.

## 12. Basic PromQL for Triage

Metric names are illustrative contracts; verify actual names in Prometheus before running.

### AS Introspection Rate by Resource

```promql
sum by (resource) (
  rate(oauth_introspection_as_http_attempts_total[5m])
)
```

### Dependency Error Rate

```promql
sum by (resource, error_class) (
  rate(oauth_introspection_dependency_errors_total[5m])
)
```

### AS Caller Authentication Failures

```promql
sum by (resource) (
  rate(oauth_introspection_as_http_attempts_total{
    outcome="caller_auth_error"
  }[5m])
)
```

### Logical Resolution p95

```promql
histogram_quantile(
  0.95,
  sum by (le, resource) (
    rate(oauth_introspection_resolution_duration_seconds_bucket[5m])
  )
)
```

### Cache Lookup Errors

```promql
sum by (tier, result) (
  rate(oauth_introspection_cache_lookups_total[5m])
)
```

Do not conclude “no errors” when a query returns no data. Check scrape health, sample counts, and deployment labels; low traffic may lack sufficient samples to compute percentiles.

## 13. Runbook A — AS Introspection Unavailable or Timeout

**Trigger when:** AS endpoint is unreachable, timeouts/5xx/429 increase, circuit breaker opens, or RS cannot obtain fresh verdicts.

### Diagnosis

1. Determine whether the issue affects one AS region or all regions.
2. Check DNS resolution, routes/network policies, TLS handshake, certificate chain, and hostname.
3. Check AS health/latency/queue/connection pools on the Identity dashboard.
4. Check RS outbound pool, connect/read timeouts, pending acquires, and retry amplification.
5. Compare L1/L2 hit ratios, expiry, and cache fallback.
6. Check synthetic active/revoked/wrong-audience probes; probe timeouts are inconclusive.

### Safe Actions

- Stop retry storms; use bounded retries, backoff/jitter, and request deadlines per approved configuration.
- If fresh positive cache entries exist, use them only within approved policy limits and risk tiers.
- Do not use stale positive entries past absolute TTL/revocation freshness budgets.
- Tokens without valid cached evidence must fail closed when the AS cannot verify.
- Pause or degrade sensitive operations if policy requires online verification.
- Fail over to a backup AS region only if the endpoint is already in trusted configuration, has a compatible issuer/resource contract, and passes TLS validation.

### Do Not Do

- Do not disable introspection.
- Do not return a default principal or set authenticated=true.
- Do not switch the AS endpoint to an unapproved host.
- Do not disable TLS hostname/certificate validation.
- Do not arbitrarily increase cache TTL.

### Recovery Criteria

- AS endpoint reachable from all RS regions.
- Caller authentication succeeds.
- p95/p99 back within SLO.
- Positive, inactive, wrong-audience, and revoked synthetic probes all return expected results.
- Retry/circuit states stable, no remaining queue/pool saturation.

## 14. Runbook B — AS Returns HTTP 401/403 for Introspection

**Trigger when:** `caller_auth_error` metric spikes, especially after secret/certificate rotation, client registration changes, or deployments.

### Diagnosis

1. Identify the RS client registration reference and AS environment.
2. Check which credential reference/version is mounted by workloads; do not read or print secret values.
3. Verify the configured client authentication method: client secret, private-key JWT, mTLS, or other contract method.
4. Check secret/certificate expiry, rotation overlap, and clock skew if assertions carry timestamps.
5. Check AS client registration, allowed authentication methods, and endpoint audience/URL.
6. Compare pod cohorts/releases: are only old pods or new pods failing?

### Actions

- If rotation went wrong, follow the owner-approved rollback/overlap procedure.
- Update the client registration or secret reference through the secret manager/change system.
- Restart/reload workloads only via deployment procedures.
- Verify all pods/regions after rotation.
- Run synthetic positive/negative introspection probes.

### Do Not Do

- Do not paste client secrets or Authorization Basic headers into terminals/chat.
- Do not create a new client registration with broad permissions to bypass the error.
- Do not turn AS HTTP 401/403 into active=false.
- Do not continuously retry with wrong credentials.

### Recovery Criteria

- AS caller-auth failures return to zero.
- AS introspection active/inactive responses are handled properly.
- Synthetic wrong-audience and revoked probes remain rejected.
- No old secrets remain in use outside the rotation overlap.

## 15. Runbook C — Rising Introspection Latency or Retry Amplification

**Trigger when:** p95/p99 AS latency breaches SLO, logical resolution is slow, AS attempts grow faster than logical resolutions, or outbound pools saturate.

### Diagnosis

1. Compare latency by region, resource, and pod cohort.
2. Separate L1/L2 hit latency from remote AS latency.
3. Calculate retry amplification: AS HTTP attempts divided by logical remote introspection calls.
4. Check DNS/TLS, connection pool pending acquires, max connections, and timeouts.
5. Check AS queues/CPU/DB/token store and rate-limit responses.
6. Check recent deploys for cache bypasses, cache namespace changes, or retry policy changes.

### Actions

- Keep retries bounded; do not retry caller authentication errors, malformed responses, or inactive tokens.
- Use exponential backoff and jitter; cap total request deadlines.
- Verify circuit breakers and bulkheads so a slow AS does not exhaust all request threads.
- If cached entries are still fresh, use per current policy; do not raise TTL to mask latency.
- If one region fails, route to an approved backup endpoint; monitor increased load on the receiving region.
- If the AS is overloaded, coordinate rate/load adjustments with the Identity owner; do not raise concurrency infinitely.

### Recovery Criteria

- Retry amplification returns to baseline.
- Pending connection acquires and in-flight calls within budget.
- p95/p99 logical resolution and AS latency meet SLO.
- Synthetic positive/negative probes pass across regions.

## 16. Runbook D — Cache Unavailable, Stale, or Invalidation Lag

**Trigger when:** L1/L2 errors increase, Redis is unavailable, cache invalidation consumer lag breaches budget, or revoked tokens are still accepted from cache.

### Diagnosis

1. Identify which tier is failing and which pods/regions are affected.
2. Check cache connectivity, TLS/auth, pools, memory, evictions, and cluster health.
3. Check cache namespace/key version: are issuer, introspection caller context, expected resource, and policy version all included?
4. Check positive entry absolute TTL, `exp`, `nbf`/time checks, and revocation freshness cap.
5. Check invalidation event publish/consume, duplicate/out-of-order delivery, and consumer lag.
6. Check whether late cache fills are writing old positive state after a revoke/tombstone.

### Actions

- If the cache is optional and the AS is healthy, switch to remote introspection per load-tested fallback; monitor AS load.
- If the cache is required to enforce revoke policy or the AS is overloaded, fail closed when evidence is insufficient.
- Invalidate the specific namespace via approved mechanisms; avoid flushing the entire cluster without evaluating an AS thundering herd.
- Block late positive writes after tombstones/revocations via version/CAS or equivalent implemented mechanisms.
- Recover consumer lag and verify consistency across regions.

### Do Not Do

- Do not use stale-if-error indefinitely.
- Do not use `sub` or `client_id` as the sole cache key.
- Do not omit issuer/resource/caller context from cache keys to boost hit rates.
- Do not flush system-wide caches without a capacity plan and approval.

### Recovery Criteria

- Cache hits/misses/errors match baseline.
- Invalidation lag is below budget.
- Zero stale positive acceptances.
- AS fallback load does not exceed capacity.
- Synthetic revoked tokens are rejected across all regions.

## 17. Runbook E — Revoked Token Continues to Be Accepted

**Trigger when:** synthetic revoked tokens or credible evidence show requests are still accepted past the allowed window after revoke commit.

### Diagnosis

1. Retrieve the revoke commit timestamp from the authoritative AS/audit source.
2. Identify the last time the token was accepted and the corresponding region/pod/resource.
3. Classify the source: L1 hit, L2 hit, AS response, or local principal/session cache.
4. Check cache TTL/absolute deadlines, sliding refresh, replica lag, and invalidation lag.
5. Check for race conditions: an active introspection response started before revoke whose cache write finished after revoke.
6. Check token exchange/derived tokens, refresh grants, or related sessions per AS lifecycle.
7. Identify in-flight requests and side effects that have already occurred.

### Containment

- Trigger SEV-1, page Security, Identity, RS, and IC.
- Halt related issuance if a scope/client/grant could continue minting tokens.
- Revoke tokens/grants/sessions per AS capabilities and incident policy.
- Invalidate the exact cache namespace/tier using approved operations.
- If authoritative state cannot be verified, block sensitive operations or fail closed per policy.
- Check all regions/pods; never check just a single instance.

### Recovery Criteria

- Synthetic tokens are rejected in all regions within the freshness budget.
- No remaining late positive cache writes or stale principal reuse.
- Derived token lifecycle has been evaluated.
- Side-effect audit and incident impact assessment completed.
- Root cause and regression tests documented.

**A probe timeout is not evidence that the token was rejected.** Record an inconclusive status and continue investigating with other sources.

## 18. Runbook F — Spike in Wrong Audience or Wrong Issuer

**Trigger when:** `wrong_audience`/`wrong_issuer` spikes, tokens from one API are sent to another API, or synthetic negative probes are accepted.

### Diagnosis

1. Identify which expected issuer/resource the RS is using from trusted configuration.
2. Check token issuance requests, resource indicators/audience mappings, and client registrations.
3. Check gateway routing, service mesh, and downstream token forwarding.
4. Check the introspection response schema: is audience a string or array per the AS contract?
5. Check whether cache keys isolate expected resource/RS context.
6. Check token exchange flows: subject token, actor, target resource, and scope.

### Actions

- If tokens are being sent to the wrong resource, fix caller/downstream token acquisition.
- If the AS is issuing the wrong audience, stop the faulty issuance policy and coordinate with the Identity owner.
- If the RS expected audience was altered by a deployment, roll back config with approval.
- If cross-resource cache contamination occurred, disable the faulty cache namespace per approved plan and force trusted introspection/fail closed.
- For synthetic wrong-audience acceptance, halt rollout and open a security incident.

### Do Not Do

- Do not add another API's audience to the allowlist just to clear 401s.
- Do not accept a token just because its scopes look appropriate.
- Do not mutate `aud` on the principal after introspection.
- Do not use audience values from request headers/queries as expected audience.

## 19. Runbook G — Missing Scope, Unknown Scope, or Overprivilege

**Trigger when:** 403s spike after a policy release, unknown/broad scopes appear, or a client has permissions exceeding its use case.

### Diagnosis

1. Identify the operation/route template and required authority.
2. Check granted scopes in AS audit/test fixtures; do not dump raw tokens.
3. Check client allowlist, grant type, consent/subject entitlement, and resource mapping.
4. Check scope registry versions between AS and RS.
5. Verify authority converters have correct prefixes/mappings and do not create roles from unknown scopes.
6. Check whether method security, route matchers, and domain policies diverge.

### Actions for Missing Valid Scope

- Confirm with the business owner that the permission is genuinely needed.
- Grant a narrow scope to the right client/resource through the change process.
- Check consent/step-up if delegated flows require it.
- Run positive and negative tests before promoting.

### Actions for Overprivilege

- Halt broad scope issuance at the AS.
- Identify tokens issued during the exposure window.
- Revoke tokens/grants/sessions or wait for expiry per incident policy; changing the allowlist does not shrink already-issued tokens.
- Invalidate cached authority projections and check derived tokens.
- Add regression tests for wildcards, unknown scopes, and new routes.

### Do Not Do

- Do not grant `*`, `admin`, or `full_access` to fix a 403.
- Do not map unknown scopes to roles.
- Do not alter the semantics of existing scopes without versioning/migration.
- Do not use `authenticated()` in place of authority checks on routes requiring specific permissions.

## 20. Runbook H — Suspected Opaque Access Token Leakage

**Trigger when:** a bearer token appears in logs, traces, tickets, browser history, command output, proxy captures, or unauthorized external systems.

### Containment

1. Do not copy/paste or re-open the raw token to verify it.
2. Record the event ID, source system, timestamp, and token owner/client reference if available from safe audits.
3. Restrict access to logs/traces/indexes containing the credential.
4. Coordinate with the AS owner to revoke related tokens/grants/sessions.
5. If client credentials were also exposed, rotate client secrets/certificates separately per the rotation runbook; a single token leak does not automatically mean the client secret leaked.
6. Check which resources, operations, and time windows the token was used in.
7. Inspect access logs/audits/outboxes for sensitive actions; preserve evidence per policy.

### Recovery

- Verify the token is revoked/inactive via synthetic/approved probes, without placing the token into telemetry.
- Identify and delete/contain telemetry copies per the incident/privacy process.
- Add redaction at the source, proxy, tracing instrumentation, and exception paths.
- Run canary-secret scans and regression tests.
- Assess notification/compliance per organizational procedures.

### Distinguishing Credentials

| Exposed data | Action |
| --- | --- |
| Single access token | Revoke token/grant/session per policy; investigate usage |
| Refresh token | Revoke token family/grant/session and assess reuse |
| RS client secret | Rotate secret, verify AS client registration and workload mounts |
| mTLS private key | Revoke/replace certificate/key pair per PKI process |
| DPoP private key | Revoke/bindings or credentials per sender-constraining design |
| Log/trace containing token | Contain telemetry copies, revoke affected tokens, and fix redaction |

Do not assume revoking the original token automatically revokes all exchanged/derived tokens. Check the actual AS lifecycle.

## 21. Runbook I — Secret or Certificate Rotation

**Trigger when:** approaching expiry, exposed, AS caller-auth failures rise, or a rotation change is scheduled.

### Before Rotation

- Confirm owner, change window, rollback owner, and secret-manager reference.
- Check whether the AS supports overlapping two credentials/certificates during transition.
- Verify client authentication method and certificate trust/hostname.
- Confirm which secret reference/version pods/regions are using without printing secret values.
- Prepare synthetic introspection probes and caller-auth alerts.

### Execution

1. Create the new credential via the secret manager/PKI process.
2. Update AS registration/trust first or in the exact overlap order confirmed by the owner.
3. Update workload references via the deployment pipeline.
4. Roll out by cohort/canary if the architecture supports it.
5. Verify AS caller-auth outcomes from every pod/region.
6. Run positive, inactive, wrong-audience, and revoked probes.
7. Retire/revoke the old credential only after the entire fleet is using the new credential and the overlap window closes.

### Rollback

- Use the old credential only if it has not been revoked/compromised and the IC/Identity owner approves.
- If the old credential was exposed, do not roll back to it; fix registration/secret distribution per the recovery plan.
- Do not relax scopes or create broad client registrations to bypass rotation.

### Recovery Criteria

- Caller-auth failures at zero.
- Entire fleet using the new credential version.
- Certificate chain/hostname/TLS validation passing.
- Old credential retired/revoked on schedule.
- Audit record includes change ID, actor, and timestamp, with no secret value.

## 22. Runbook J — AS Regional Failover

**Trigger when:** an AS region loses connectivity, latency spikes sharply, or the Identity owner requests traffic shifting.

### Pre-Failover Conditions

- Backup endpoint is already registered in trusted configuration.
- Issuer/resource semantics, token store replication, and revocation state are compatible.
- RS client authentication is accepted in the backup region.
- TLS certificate, hostname, and network path are verified.
- A capacity plan for increased load and a rollback route exist.

### Execution

1. IC/Identity owner confirms the failover target and scope.
2. Shift traffic via the approved routing mechanism.
3. Check caller-auth, HTTP outcomes, and latency from each RS region.
4. Run positive, inactive, wrong-audience, and revoked synthetic probes.
5. Verify revocation state is consistent after replication/failover.
6. Monitor rate limits, connection pools, AS queues, and cache fallback.

### Do Not Do

- Do not alter issuer trust or expected audience just so the new endpoint returns active.
- Do not use arbitrary unapproved AS hosts.
- Do not assume token state replicates synchronously without evidence.
- Do not fail open if the failover target is also unavailable.

### Recovery/Rollback

- Fail back only when primary is stable and the Identity owner confirms replication/state.
- Shift traffic by cohort, checking probes and latency at each step.
- Maintain an audit record of timestamps, routes, approvers, and results.

## 23. Runbook K — Deployment or Configuration Regression

**Trigger when:** errors begin immediately after a release, config change, dependency upgrade, or feature flag update.

### Diagnosis

1. Compare error rates/latency by release cohort and pod version.
2. Check the changelog: introspection URI, caller auth method, audience, authority converter, cache key/TTL, timeout/retry, TLS trust, and filter chain.
3. Check deployment rollout status and pod readiness.
4. Check whether a different introspector bean was wired into the SecurityFilterChain.
5. Check 401, 403, 5xx, and synthetic probe outcomes separately.

### Actions

- If the regression is clear, the IC/service owner approves rolling back to a known-good artifact/config version.
- Roll back by cohort; do not roll back compromised secrets or revoked certificates.
- After rollback, run probes via raw Bearer requests through the real filter chain.
- If the issue stems from policy/config, apply a reviewed change fix; never patch pods directly.

### Recovery Criteria

- Release cohort stable.
- Security negative probes pass.
- No unauthorized route/authority mappings.
- AS caller auth, cache, and latency back to baseline.

## 24. Runbook L — Clock Skew, Expiry, or Not-Before Anomalies

**Trigger when:** expired/not-yet-valid errors spike unusually, assertion authentication fails, or regions show diverging time results.

### Diagnosis

1. Compare system time/NTP synchronization across RS pods, nodes, and the AS.
2. Check clock skew between regions and container hosts.
3. Inspect token expiry/not-before metadata per AS contract using synthetic fixtures; do not dump tokens.
4. Verify timezones are used only at the display layer; timestamp logic should use UTC/epoch.
5. Check for any recent leeway/clock tolerance changes.

### Actions

- Restore time synchronization through the platform owner.
- Use policy-approved clock tolerance; do not arbitrarily increase leeway.
- Verify expiry enforcement still fails closed.
- Reissue synthetic tokens after clocks stabilize and test each region.

Do not extend token lifetimes or skip expiry/not-before checks to mask clock drift. Record the time offset and affected pod cohort.

## 25. Runbook M — AS Rate Limit or Traffic Spike

**Trigger when:** AS returns 429, introspection request rate surges suddenly, or retry amplification causes overload.

### Diagnosis

- Separate genuine traffic growth from cache bypasses, token churn, retry storms, or bots/abuse.
- Inspect L1/L2/AS sources, cache hit ratio, and logical resolution counts.
- Check recent deploys altering TTL, cache namespaces, audience context, or token acquisition frequency.
- Check whether a caller/client class or resource is skewed abnormally; use bounded labels only.
- Inspect AS quotas, connection pools, and rate-limit headers per contract.

### Actions

- Reduce retries and preserve deadlines/backoff/jitter.
- Use fresh cached evidence per security policy; do not widen the stale window.
- Coordinate with the AS owner on quotas/capacity and traffic shaping.
- Block abuse at the gateway/WAF per dedicated policy; do not block legitimate clients in ways that break token validation.
- Consider admission control for non-critical operations approved by the business owner.

### Do Not Do

- Do not increase rate limits infinitely.
- Do not skip introspection or audience/scope checks.
- Do not cache all invalid/unknown tokens for long periods if doing so causes denial-of-service for legitimate users.
- Do not create metric labels by IP or arbitrary client-supplied strings.

## 26. Runbook N — AS Issuing Wrong Scopes/Resources

**Trigger when:** audit/monitoring detects granted scopes exceeding the client allowlist, tokens with wrong audiences, or client credentials granted user-level scopes.

### Containment

1. Trigger a security incident and identify the policy version/client/grant/resource.
2. Halt the faulty issuance rule/default scope.
3. Query AS audit/token inventory using trusted metadata; do not export opaque handles.
4. Identify tokens issued during the exposure window and derived/exchanged tokens.
5. Revoke tokens/grants/sessions per incident policy.
6. Invalidate cached authority projections and verify all RS instances.
7. Inspect executed operations and side effects.

### Recovery

- Fix the allowlist/intersection at the AS.
- RS rejects broad/unknown scopes and wrong audiences.
- Run issuance tests and raw Bearer integration tests.
- Review client credentials, delegated grants, consent, and resource indicators.
- Resume issuance only after Identity/Security owner approval.

**Changing the allowlist only prevents future issuance; it does not narrow tokens already issued.**

## 27. Runbook O — Telemetry or Audit Pipeline Unavailable

**Trigger when:** metrics scrape/export is down, trace collector is unavailable, log sink lags, or the audit outbox stops draining.

### Diagnosis

1. Identify the affected telemetry component and data class.
2. Check exporter/collector queues, backpressure, network, TLS/auth, and backend health.
3. Determine whether the application is blocking request threads during export.
4. Check audit outbox lag, durable storage, and delivery retries.
5. Check recent redaction/config changes.

### Actions

- Restore the exporter/collector per the platform runbook.
- Keep queues/retries bounded and prevent memory growth.
- If metrics/logs are temporarily lost, rely on application health, AS/RS probes, and approved read-only checks.
- If mandatory audit events cannot be persisted, handle business actions per explicit audit-failure policy; if policy requires evidence prior to mutation, block mutations.
- Do not disable authorization or security logging merely to boost throughput.

### Recovery Criteria

- Scrape/export restored, queues drain within budget.
- No lost/duplicated audit events per delivery contract.
- Redaction scan passes.
- Auth positive/negative probes pass; telemetry recovery does not alter authorization outcomes.

## 28. Runbook P — Synthetic Probe Failed or No Data

**Trigger when:** probe alerts fire, probe shows no-data, or a region has no samples.

### Classification

- **Fail:** probe received a deterministic response differing from the expected result.
- **Inconclusive:** probe timed out, hit a network error, or could not determine the RS outcome.
- **No data:** scheduler/exporter/scrape failed to deliver samples.
- **Pass:** positive/negative expectations matched.

### Actions

1. Check scheduler, fixture lifecycle, credential references, and probe runner health.
2. Verify the probe is calling the right environment/resource/region.
3. Never treat timeouts/no-data as token denials.
4. Re-run probes at a low rate after ruling out fixture errors.
5. If a security invariant failed, open an incident; if inconclusive, check dependencies via an independent channel.
6. Verify synthetic tokens are cleaned up/revoked after testing.

A dashboard with no samples must never show green as though security checks passed. Display explicit unknown or no-data states.

## 29. Runbook Q — Cache/AS Recovery After Outage

Once a dependency returns, do not push all requests into the AS at once:

1. Confirm AS capacity, token store, and cache tiers are healthy.
2. Keep retry/backoff and circuit half-open per policy.
3. Open traffic by cohort/region; watch AS attempts and queues.
4. Warm the cache gradually via controlled traffic/probes.
5. Check late invalidation events and tombstones before allowing positive cache fills.
6. Run revoke freshness probes; do not assume the cache is already synchronized.
7. Check error rates, p95/p99, pool saturation, and fail-closed outcomes.
8. Close the incident only when probes pass and SLOs remain stable across an observation window.

Do not run a bulk job introspecting every token to “warm the cache” without capacity approval and a token-state consistency plan.

## 30. Change Management and Rollback Checklist

Every change affecting token validation requires:

- Change ID, owner, approver, and maintenance window.
- Goal/hypothesis and expected security impact.
- Components: AS policy, client registration, RS config, cache schema, credentials, routing, telemetry.
- Pre-change dashboard snapshot and baseline probes.
- Canary scope/resource/client cohort.
- Positive and negative acceptance criteria.
- Rollback artifact/config and rollback trigger conditions.
- Secret/certificate overlap and rollback eligibility check.
- Post-change verification across all regions.

### Changes Requiring Security Review

- Expected issuer/audience/resource.
- Scope registry, client allowlist, default scopes, or consent.
- Introspection endpoint/caller authentication method.
- Cache key, positive TTL, invalidation, stale-if-error.
- Retry/circuit breaker/failover behavior.
- Authority converter, filter chain, route matcher, and method security.
- Token binding/proof validation.
- Log/trace redaction, audit retention, and access control.

### Rollback Does Not Equal Safe Recovery

Roll back only if the old artifact/config remains secure. Never roll back to compromised credentials, revoked certificates, or policies that were changed to stop overprivilege. In those cases, you need a forward-fix or containment plan.

## 31. Incident Communication and Status Updates

Updates must be brief, timestamped, and backed by evidence. Never post tokens, secrets, claims, or PII in public channels.

### Status Update Template

```text
[UTC timestamp] [SEV] [service/resource] [region]

Impact:
- User/API impact:
- Security invariant status:

Current evidence:
- AS outcome/latency:
- Cache source/freshness:
- Synthetic probe status:
- Affected release/region:

Actions:
- Completed:
- In progress:
- Next checkpoint:

Owners:
- Incident commander:
- AS/Identity:
- RS/Platform:
- Security:

Risks / unknowns:
- ...
```

### Handoff Template

- Incident ID and current severity.
- What is known and what is unknown.
- Security invariants checked and results.
- Affected regions/pods/clients/resources.
- Actions taken, approver, and timestamps.
- Which tokens/credentials were revoked/rotated by reference ID, without recording values.
- Next probes/metrics to watch.
- Owner and time of next checkpoint.

## 32. Evidence and Incident Timeline

Build the timeline from authoritative sources:

| Timestamp (UTC) | Event | Source | Evidence reference | Owner |
| --- | --- | --- | --- | --- |
| T0 | Alert fired | Monitoring | Alert ID | On-call |
| T1 | Incident declared | Incident system | Incident ID | IC |
| T2 | First failing probe | Synthetic runner | Probe run ID | SRE |
| T3 | AS/cache/RS diagnosis | Metrics/logs/audit | Query/run IDs | Component owner |
| T4 | Containment approved | Incident record | Approval ID | IC/Security |
| T5 | Change/revoke executed | AS/change audit | Change/event ID | Identity |
| T6 | Recovery probes pass | Synthetic runner | Probe run IDs | SRE |
| T7 | Incident resolved | Incident system | Resolution note | IC |

Preserve UTC timestamps, correlation IDs, and references to the evidence store. Do not place raw tokens, secrets, or payloads into the timeline.

## 33. Post-Incident Review

During the review, answer:

1. What were the actual trigger and user/security impact?
2. Which invariants held, and which were violated?
3. What were the actual detection, containment, recovery, and revoke freshness times?
4. Why did dashboards/alerts/runbooks not catch it earlier?
5. Did cache/AS failover/retries increase the blast radius?
6. Were any tokens, secrets, or PII written into telemetry?
7. Were there business side effects, cross-resource access, or cross-tenant access?
8. Which client registrations, scopes/audiences, deployments, or rotations were involved?
9. Which actions have owners, due dates, and acceptance tests?

Distinguish root cause, contributing factors, and detection gaps. Never just write “operator error”; runbooks, alerts, automation, and change control must also be evaluated.

## 34. Game Day: Controlled Drills

Rehearse in staging or an approved chaos environment using synthetic clients/tokens:

- AS timeout/5xx.
- Invalid AS caller credentials.
- Redis/L2 unavailable.
- Cache invalidation consumer lag.
- Revoked token held in positive cache.
- Wrong audience or unknown scope.
- Secret/certificate rotation.
- AS regional failover.
- Telemetry exporter down.
- Probe scheduler no-data.

Before each drill:

1. Designate a game-day commander and rollback owner.
2. Define the blast radius and stop conditions.
3. Use synthetic fixtures and side-effect-free routes.
4. Notify stakeholders and the change window.
5. Document expected signals, expected decisions, and recovery criteria.
6. Abort immediately if an actual security invariant is breached outside the drill scope.

After the drill, update the runbook based on steps that actually worked; remove placeholders confirmed by owners and link real dashboards/alerts in official operational documentation.

## 35. Matrix of 40 Runbook Test Scenarios

Every test must have a synthetic fixture, expected owner/action, expected decision, evidence reference, and side-effect assertion. Run in staging or an approved game-day environment.

| ID | Scenario | Required outcome |
| --- | --- | --- |
| **OPS-01** | AS introspection timeout | Fail closed when no fresh cached evidence exists |
| **OPS-02** | AS HTTP 5xx | Separate dependency error, not inactive token |
| **OPS-03** | AS HTTP 429 | Bounded backoff, no retry storm |
| **OPS-04** | AS HTTP 401 from wrong RS credentials | Caller-auth incident, do not negative-cache token |
| **OPS-05** | AS HTTP 403 | Check RS caller registration/permissions |
| **OPS-06** | TLS certificate expired | Fail closed, fix trust/rotation; do not disable validation |
| **OPS-07** | DNS/network partition to AS | Isolate impact, do not switch endpoints arbitrarily |
| **OPS-08** | AS region failover | Trusted endpoint, issuer/resource and revocation probes pass |
| **OPS-09** | Rising AS p95 | Separate cache latency, AS latency, and pool saturation |
| **OPS-10** | Rising retry amplification | Bounded retry/backoff/circuit breaker |
| **OPS-11** | L1 cache unavailable | Fall back per policy or fail closed |
| **OPS-12** | L2/Redis unavailable | Do not bypass security checks |
| **OPS-13** | Cache invalidation lag exceeds budget | Clear alert, owner, and containment |
| **OPS-14** | Late positive cache fill after revoke | Do not resurrect stale positive |
| **OPS-15** | Sliding TTL exceeds absolute TTL | Regression test fails |
| **OPS-16** | Revoked token accepted past budget | SEV-1, revoke/invalidate, probe all regions |
| **OPS-17** | Probe timeout during revoke test | Inconclusive, do not count as denial |
| **OPS-18** | Token expired | Deny; do not arbitrarily raise clock leeway |
| **OPS-19** | Clock skew between regions | Detect offset, restore NTP |
| **OPS-20** | Wrong audience | Reject; do not add audience to fix |
| **OPS-21** | Wrong issuer | Reject; trusted issuers only |
| **OPS-22** | Missing scope | 403/deny per contract |
| **OPS-23** | Unknown/broad scope | Do not create authority |
| **OPS-24** | AS grants overly broad scope | Halt issuance, identify old tokens, and revoke |
| **OPS-25** | Tenant/object policy deny | Zero side effects |
| **OPS-26** | Partial pod secret rotation | Caller-auth alert by cohort, controlled rollout/rollback |
| **OPS-27** | Old credential compromised | Do not roll back to old credential |
| **OPS-28** | Access token leaked in logs | Contain logs, revoke token, redaction fix |
| **OPS-29** | RS client secret leaked | Rotate secret and verify AS registration |
| **OPS-30** | Derived token still active after original revoked | Evaluate lifecycle separately and revoke per policy |
| **OPS-31** | Deployment swaps introspector bean | Raw Bearer integration test catches filter-chain regression |
| **OPS-32** | Rollback to old config | Only when old artifact/config remains secure |
| **OPS-33** | Telemetry exporter down | Auth does not fail open; export errors observable |
| **OPS-34** | Audit sink unavailable | Durable outbox or block mutations per audit policy |
| **OPS-35** | Trace captures Authorization header | Redaction test fails and incident triggered |
| **OPS-36** | Metric label contains token/subject/tenant | Cardinality/privacy test fails |
| **OPS-37** | Probe scheduler no-data | Unknown/no-data status, do not report green |
| **OPS-38** | Synthetic positive/negative probes | All expected outcomes match |
| **OPS-39** | Recovery after AS outage | Open traffic by cohort, avoid thundering herd |
| **OPS-40** | Incident handoff | Complete timeline, owner, evidence references, and next checkpoint |

**Release gate:** OPS-01..08 (dependency/identity), OPS-11..17 (cache/revocation), OPS-20..25 (authorization correctness), OPS-26..30 (credential/leak/lifecycle), OPS-31..40 (change/telemetry/recovery). Any test accepting a wrong-audience, forbidden-scope, or revoked token past budget must block promotion and open an incident per severity.

## 36. Pre-Shift On-Call Checklist

- [ ] Know RS/AS owners, on-call, and escalation paths.
- [ ] Have dashboard links and synthetic probe runner references.
- [ ] Know expected issuer/audience/resource and scope registry owner.
- [ ] Know introspection endpoint alias and RS client registration reference.
- [ ] Know credential secret reference and expiry/rotation window; no need to view secret values.
- [ ] Know L1/L2 cache tiers, absolute TTL, and revocation freshness budget.
- [ ] Know AS/RS SLOs and error budgets.
- [ ] Know severity levels, IC, and incident record system.
- [ ] Have appropriate read-only access to metrics/logs/traces/audits.
- [ ] Know log/trace redaction policy and where to report suspected leaks.

## 37. Incident Closure Checklist

- [ ] Security invariants re-verified via synthetic positive/negative probes.
- [ ] Zero remaining wrong-audience/forbidden-scope/revoked-token acceptances.
- [ ] AS caller authentication and TLS working across all pods/regions.
- [ ] Cache freshness/invalidation lag within budget.
- [ ] AS retry/pool/circuit states stable.
- [ ] No unevaluated side effects remaining.
- [ ] Tokens/grants/sessions/credentials needing revocation/rotation processed per audit.
- [ ] Telemetry/audit pipeline recovered and free of credentials.
- [ ] Evidence/timeline/change approvals stored by reference.
- [ ] Owners, due dates, and regression tests assigned for every follow-up.
- [ ] Final status update and handoff completed.

## 38. Sub-Runbook Template to Complete per Environment

Each service should maintain a concrete operational sub-runbook following this template:

```text
Title:
Service / environment / region:
Owner / on-call:
Severity / alert:
Impact:
Security invariants:
Prerequisites / access:
Dashboard / queries:
Read-only diagnosis:
Decision tree:
Approved containment:
Actions requiring approval:
Actions prohibited:
Rollback / recovery:
Synthetic positive probe:
Synthetic negative probes:
Recovery criteria:
Evidence references:
Last tested / game-day date:
Runbook owner / review date:
```

A sub-runbook is marked ready only when placeholders are confirmed by owners, commands have been tested in an appropriate environment, and recovery criteria are observable.

## 39. Self-Check Questions

1. What questions must an opaque-token operational runbook answer?
2. Why does an AS HTTP 401 differ from introspection returning `active:false`?
3. Why must an AS timeout never be turned into an inactive token?
4. When the AS is unavailable, under what conditions is using cached positive evidence permitted?
5. Why must stale positive entries never be used indefinitely?
6. Which invariants must hold in every degraded mode?
7. Who is the incident commander and who approves security policy changes?
8. Why must you have a service map and secret references before going on call?
9. When does an AS error require SEV-1, and when is it SEV-2?
10. What must be done in the first five minutes of triage?
11. How do you distinguish a dependency outage, caller-auth failure, and invalid token?
12. What is retry amplification and how is it handled?
13. Why should connection concurrency not be raised indefinitely?
14. When the cache is unavailable, under what conditions is falling back to the AS allowed?
15. Why must cache keys separate issuer/resource/caller/policy contexts?
16. How do you detect late positive writes after revocation?
17. Which timestamps are needed to measure revocation freshness?
18. Why is a probe timeout inconclusive?
19. Why should you not add another API's audience to fix a 401?
20. When a valid scope is missing, who should the permission-granting process go through?
21. During overprivilege, why is changing the allowlist alone insufficient?
22. How does an access token leak differ from a client secret leak?
23. When must a token be revoked, and when must a client credential be rotated?
24. Why must you not roll back to a compromised credential?
25. What issuer/resource/replication properties must an AS regional failover verify?
26. Why must you test raw Bearer tokens through the real SecurityFilterChain after deployment?
27. How do liveness/readiness checks differ from synthetic auth probes?
28. When the audit sink is unavailable, which policy must mutation decisions rely on?
29. Why must no-data never be reported as green?
30. How should recovery after an outage avoid a thundering herd?
31. What fields must an incident update minimally contain?
32. What data should an evidence timeline reference, and what should it avoid?
33. What stop conditions does a game day need?
34. What conditions permit closing an incident?

## 40. Key Takeaways and References

**Runbooks must protect security invariants before optimizing availability.** Distinguish inactive tokens from AS caller/dependency failures; use cached evidence only within the freshness budget; preserve issuer, audience, scope, and domain authorization; revoke and rotate the right credential type; never log tokens/secrets; every change requires an owner, approval, rollback, and synthetic verification. An incident may only be closed when evidence shows the positive path works, negative paths remain rejected, and all regions have converged.

**Standards and technical references:**

- RFC 6749 — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 7662 — *OAuth 2.0 Token Introspection*: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 8693 — *OAuth 2.0 Token Exchange*: https://www.rfc-editor.org/rfc/rfc8693.html
- RFC 8707 — *Resource Indicators for OAuth 2.0*: https://www.rfc-editor.org/rfc/rfc8707.html
- RFC 9110 — *HTTP Semantics*: https://www.rfc-editor.org/rfc/rfc9110.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
- Spring Security — *Servlet OAuth 2.0 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *Authorization Architecture*: https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html
- Spring Boot — *Actuator Endpoints*: https://docs.spring.io/spring-boot/reference/actuator/endpoints.html
- Spring Boot — *Actuator Metrics*: https://docs.spring.io/spring-boot/reference/actuator/metrics.html
- Micrometer — *Meters and Registries*: https://docs.micrometer.io/micrometer/reference/concepts/registry.html
- Prometheus — *Query Functions*: https://prometheus.io/docs/prometheus/latest/querying/functions/
- OpenTelemetry — *Semantic Conventions for HTTP*: https://opentelemetry.io/docs/specs/semconv/http/
- OpenTelemetry — *Context Propagation*: https://opentelemetry.io/docs/concepts/context-propagation/
- Google SRE — *Incident Management Guide*: https://sre.google/workbook/incident-response/
- Google SRE — *Postmortem Culture*: https://sre.google/sre-book/postmortem-culture/
- NIST SP 800-61 Rev. 2 — *Computer Security Incident Handling Guide*: https://csrc.nist.gov/pubs/sp/800/61/r2/final

