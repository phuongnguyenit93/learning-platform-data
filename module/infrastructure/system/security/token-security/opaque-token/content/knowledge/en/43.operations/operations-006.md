# Authorization Server Runbook

**Chapter:** Operations  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

The Authorization Server (AS) is the central component that issues access tokens, manages token state, authenticates the Resource Server (RS) when the RS introspects, and handles revocation. With an **opaque access token**, the RS cannot read claims directly from the token string the way it can with a JWT; it depends on the AS **introspection endpoint** to receive the `active` decision and permitted metadata. Therefore, an AS incident can simultaneously affect **login/new token issuance**, **live API authentication**, **token revocation**, **client credential management**, and **tenant/issuer scoping**.

This runbook guides the operations team in detecting, classifying, isolating, mitigating, and recovering from AS incidents in production. It focuses on **safe operations**: when a token cannot be verified, the RS must not assume the token is valid; when the AS errors, RS caller errors must be separated from end-user token state; upon revocation, the time from revoke until all RSs reject the token must be measured against the published SLA.

**Scope:** OAuth 2.0 Authorization Server, opaque access tokens, token introspection per RFC 7662, revocation per RFC 7009, RS→AS authentication via client secret or mTLS, token store/database/cache, high availability, observability, incident response, and disaster recovery. This runbook does not replace internal processes for change approval, secret management, data classification, or incident notification.

> **Operating principle:** **Availability must never be traded for fail-open authentication.** If the AS cannot provide a trustworthy decision, only a previously verified positive introspection result that is still fresh per approved policy may be used; without that evidence, protected requests must be rejected per the dependency-error contract. Do not return `active:true` by default, do not disable TLS, do not try another issuer to find one that accepts the token, and do not log raw bearer/refresh tokens.

Hostnames, namespaces, service names, metric names, replica counts, durations, and commands in this article are **illustrative examples**. Replace them with approved values for your environment. Do not run mutating/recovery commands in production without confirming cluster, namespace, tenant, issuer, and change/incident authority.

## 1. Objectives and responsibility boundaries

This runbook is designed to quickly answer:

1. Is the AS currently able to issue tokens and introspect tokens?
2. Which RS/tenant/issuer is affected?
3. Does the fault lie in **RS→AS authentication**, **AS application**, **token store/database**, **replication**, **cache**, **network/TLS**, or **capacity**?
4. Is the token rejected because the AS returned `active:false` or due to an AS dependency failure?
5. Is revocation reflected across all RSs within the freshness SLA?
6. Are there signs of token/secret exposure, wrong issuer routing, or cross-tenant access?
7. Can recovery be achieved via failover/scaling/credential rotation without granting unauthorized access?

### Components in scope

| Component | Role | Typical operational owner |
|---|---|---|
| **Authorization Server application** | OAuth endpoints: authorization, token, introspection, revocation, and client administration per deployment. | IAM/Identity platform. |
| **Introspection endpoint** | Verifies opaque tokens, returns `active` and permitted metadata. | IAM + API platform. |
| **Token store** | Token state, expiration, revocation, grant/subject/client associations. | IAM + database team. |
| **AS cache** | Accelerates token lookup/policy lookup per consistency contract. | IAM/platform. |
| **RS clients** | Authenticates to the AS using credentials authorized for introspection. | Service owners + IAM. |
| **RS fleet/API Gateway** | Calls introspection, validates claims/scope/audience/tenant, and serves APIs. | API platform/service teams. |
| **Secrets/certificates/PKI** | Basic client secret, mTLS identity, TLS trust roots, key lifecycle. | Security/PKI/secrets team. |
| **Network/DNS/LB** | Routing, TLS termination, health checks, egress, rate limits. | SRE/network platform. |
| **Monitoring/audit** | Metrics, traces, logs, security events, and incident timeline. | SRE/SecOps/IAM. |

### Key boundaries

- **AS HTTP 401** at introspection may mean the RS caller credential is wrong; it does not by itself prove the user access token expired.
- **AS HTTP 200 `{"active":false}`** is an inactive token outcome; not a network failure.
- **AS timeout/429/5xx** does not indicate the token is inactive; the RS has no trustworthy decision yet.
- **RS HTTP 401** sent to an API Client may originate from `active:false`, missing Bearer, or error mapping; the AS outcome must be checked separately.
- **AS revocation endpoint** processes token revocation per the caller's authorization/credentials; it does not automatically guarantee every cache at the RS is invalidated instantaneously.

## 2. System diagram and trust boundaries

```mermaid
flowchart LR
    C["OAuth Client / BFF"] -->|"Bearer access token"| G["API Gateway"]
    G --> R["Resource Server"]
    R -->|"POST /introspect + RS credential"| I["AS Introspection API"]
    C -->|"Authorization / token grant"| T["AS Token Endpoint"]
    C -->|"POST /revoke"| V["AS Revocation Endpoint"]
    I --> S[("Token State Store")]
    T --> S
    V --> S
    S <--> D[("Primary Database / Replicas")]
    I --> A["Audit / Security Events"]
    T --> A
    V --> A
    M["Metrics / Logs / Traces"] --- I
    M --- S
    M --- R
```

### Trust boundaries to preserve

1. **Client→RS:** Client sends Bearer access token to the right API audience.
2. **RS→AS:** RS sends the token over TLS to the configured introspection endpoint, accompanied by RS caller authentication.
3. **AS→Token store:** AS reads token state from a data source with consistency meeting the revocation SLA.
4. **AS→RS:** AS returns only necessary metadata to an RS caller authorized for introspection.
5. **Client→Revocation endpoint:** Caller only revokes tokens per the grant/credential/authorization contract.
6. **AS→Audit:** Issuance, introspection, revocation, credential failures, and administrative changes are audited per policy.

**Never let the Client choose the introspection URL** via arbitrary queries/headers. An opaque token string is not evidence for the RS to try multiple ASs. The endpoint must come from trusted issuer/tenant configuration.

## 3. Preparation before an incident

A runbook is only useful when operational details are prepared in advance. Each production environment needs a **service inventory** maintained outside this article:

| Required information | Placeholder example | Must confirm |
|---|---|---|
| AS service/cluster | `authorization-server-prod` | Cluster, namespace, deployment. |
| Issuer identifier | `https://login.example.com/realms/main` | Exact issuer string and owner. |
| Introspection URL | `https://login.example.com/oauth2/introspect` | Trusted endpoint, TLS hostname. |
| Revocation URL | `https://login.example.com/oauth2/revoke` | Endpoint and caller authorization. |
| Token endpoint | `https://login.example.com/oauth2/token` | Enabled grant types. |
| Token store | `oauth-token-db` | Primary/replica topology, backup owner. |
| AS cache | `token-state-cache` | TTL, invalidation, failure behavior. |
| RS caller identities | `orders-rs, payments-rs` | Owner, scopes/permissions, secret/cert reference. |
| Rate limits | `per RS / tenant / endpoint` | Approved quotas and burst. |
| SLOs | `availability, p95/p99, revoke freshness` | Approved targets. |
| On-call contacts | `IAM, DB, network, SecOps` | Primary/secondary/escalation. |
| Recovery dependencies | `DNS, PKI, secrets, KMS` | Who can approve/use them. |

### Required access

- Read-only access to dashboards/logs/traces/AS admin health.
- Permission to view AS deployments, pod events, ingress/LB health, and database replica state.
- Permission to verify RS credential **metadata/version**, without displaying raw secrets.
- Permission to run synthetic checks using a **synthetic test client/token**.
- Permission to trigger incident/change processes.
- Permission to revoke tokens or disable clients only via the approval process.

**Do not store secrets, tokens, or private keys in runbooks, tickets, chat, terminal history, or dashboard annotations.** Use an approved secret manager/PKI console.

## 4. Severity and incident trigger criteria

Severity depends on **security impact, number of affected APIs/tenants/issuers, availability, and ability to verify tokens**, not just HTTP 5xx counts.

| Level | Symptoms | Handling direction |
|---|---|---|
| **SEV-1 Critical** | Suspected token/RS secret/private key compromise; fail-open; cross-issuer/cross-tenant acceptance; revocation bypassed beyond policy; AS/token store integrity loss. | Engage Security Incident Commander, isolate trust boundary, preserve evidence, revoke/rotate per approval. |
| **SEV-2 Major** | Region-wide AS unavailable; majority of protected APIs unable to authenticate; widespread token issuance/revocation failures; severe primary/replica consistency loss. | Incident commander + IAM/DB/network; controlled recovery, update stakeholders. |
| **SEV-3 Partial** | One issuer/tenant/RS group failing, p99/429/503 exceeding SLO, credential/cert nearing expiry without widespread outage. | Service owner + IAM handle per runbook, monitor blast radius. |
| **SEV-4 Low** | Minor capacity/latency warning, isolated synthetic error, dashboard gap with no security/availability impact. | Create work item, monitor trend and corrective action. |

### Immediately declare a Security Incident if

- A raw access/refresh token, RS client secret, mTLS private key, or AS signing/encryption key shows signs of exposure.
- An RS accepts requests while the AS is unavailable without permitted fresh evidence.
- A token from tenant/issuer A is accepted in context B.
- A revoked token continues to be accepted beyond the revoke freshness SLA.
- AS introspection returns sensitive metadata to an unauthorized RS.
- There are signs of unauthorized modification of the token store/audit or unauthorized administrator activity.

**Do not lower severity just because APIs still return 200.** An unauthorized 200 can be worse than an outage.

## 5. Roles and coordination principles

| Role | Responsibilities |
|---|---|
| **Incident Commander (IC)** | Determines severity, coordinates, approves recovery path, manages timeline and communications. |
| **IAM/AS on-call** | AS app/introspection/token endpoint/config/client registration. |
| **Database on-call** | Token store availability, locks/connection pool, replication/backup/restore. |
| **Network/Platform on-call** | DNS, ingress/LB, firewall, egress, TLS, pods/nodes. |
| **Security/SecOps** | Token/secret compromise, audit, containment, evidence, and notification. |
| **RS/API owner** | RS credentials/config, retries/cache, request impact, and application error mapping. |
| **Scribe/Communications** | Records timeline, decisions, impact, and status updates. |

### Coordination

1. A single coordinator maintains the incident timeline and decides severity.
2. Every change has an **owner, scope, expected effect, rollback**, and verifier.
3. Do not simultaneously change the AS endpoint, rotate RS credentials, fail over the database, and increase retries before knowing the root cause; changing multiple variables makes it impossible to determine effectiveness.
4. Record timestamps clearly in UTC and operational timezone; correlate redacted request/trace IDs.
5. Only close an incident after **security invariants** and recovery SLOs are verified, not merely after dashboards turn green.

## 6. Minimum dashboards and signals

### AS health

| Signal | Meaning | Suggested alert |
|---|---|---|
| Token endpoint availability/latency | Ability to issue new access tokens. | Error ratio or p95/p99 exceeds SLO. |
| Introspection endpoint availability/latency | Ability for RS to verify tokens. | 5xx/timeout rises, p99 exceeds budget. |
| Revocation endpoint success/failure | Whether callers can revoke tokens. | Failures or propagation delay increases. |
| AS process saturation | CPU, heap, GC, thread/worker pools. | Sustained saturation, queue buildup. |
| AS HTTP connection pool | Outbound active/idle/pending connections. | Pool starvation/downstream queue. |
| AS inbound connections | Accept queue, TLS handshakes, active requests. | Connection spikes / handshake errors. |

### Token store/database

- Query latency p50/p95/p99 by query class.
- Connection pool leased/idle/pending, wait time, and timeouts.
- Slow queries/locks/deadlocks/transaction aborts.
- Primary/replica lag and read-routing behavior.
- Token-state lookup errors, cache hit/miss/eviction.
- Revocation commit timestamp and propagation/invalidation delay.
- Backup/restore status and storage capacity.

### RS caller and tenant

- Introspection calls/s by **RS client alias** and AS cluster.
- HTTP status classes: 200 active/inactive, 400, 401, 403, 429, 5xx, timeout.
- `active:true` vs `active:false` counts (do not infer the reason for inactive).
- RS caller authentication failures (`invalid_client`/mTLS errors).
- Rate-limit decisions by bounded client/tenant alias.
- Per-issuer/tenant p95/p99 and error ratio.

### Metrics privacy

Do not put the following values into labels:

- Raw access/refresh tokens, correlatable token digests, Authorization headers.
- Client secrets/private keys/certificate private material.
- `sub`, email, username, user ID, or unbounded tenant IDs.
- Full introspection/revocation request bodies.

Use bounded-cardinality aliases such as `rs_client=orders-rs`, `issuer_cluster=eu-main`, `outcome=active|inactive|timeout|invalid_client`. If individual investigation is needed, use an audit store with separate access controls and retention.

## 7. Distinguishing important outcomes

| Class | Example | Operational interpretation | Action |
|---|---|---|---|
| **Token inactive** | AS HTTP 200 `{"active":false}`. | AS made an inactive decision. | RS rejects token; do not retry to seek active. |
| **Token active** | AS HTTP 200 `{"active":true,...}`. | AS confirms active at lookup time. | RS continues validating audience/scope/exp/tenant/proof. |
| **RS caller authentication failure** | AS HTTP 401/`invalid_client`. | RS credential or mTLS identity has an issue. | Alert IAM/RS owner; do not tell user token expired. |
| **RS caller unauthorized** | AS HTTP 403. | RS lacks introspection permission or policy. | Check registration/permission, fail closed. |
| **Rate limited** | AS HTTP 429. | Quota/burst exceeded. | Check traffic, retry-after, caller quotas. |
| **AS unavailable** | 502/503/504, timeout. | No trustworthy token decision. | Fail closed/dependency error; check AS/dependencies. |
| **Protocol error** | 200 malformed body/missing `active`. | Invalid contract/parser/config. | Fail closed, alert; do not default to inactive. |
| **Local authorization deny** | Active but missing scope/wrong audience/tenant/owner. | Token active but lacks permission for this API. | 403/401 per policy; do not re-introspect infinitely. |

### Note on API responses

Spring Security by default may map authentication errors to 401; a system may configure a different dependency error mapping (e.g., 503) so Clients do not refresh uselessly. **The HTTP status at the RS API is insufficient to classify an AS incident**. Always cross-check the RS→AS outcome and request ID, without logging the token.

## 8. Safe synthetic checks

Synthetic checks must verify flows without using production users/tokens:

1. **AS liveness:** process is alive; does not necessarily prove the token store works.
2. **AS readiness:** able to receive traffic; checks required dependencies per readiness policy.
3. **Introspection synthetic:** active test token issued solely for the health checker, dedicated RS caller with least privilege.
4. **Inactive synthetic:** revoked/unknown token fixture; checks `active:false`.
5. **Revocation synthetic:** issue test token, revoke, wait for propagation within budget, introspect again as inactive.
6. **RS caller auth synthetic:** verifies the right test credential/cert, never brute-forcing with production secrets.

### Do not use real user tokens as health checks

- Health checks must not create long-lived sessions/tokens or grant broad scopes.
- Do not record synthetic tokens in logs/metrics.
- Do not push production AS quota past limits.
- Separate AS readiness from the availability of an optional downstream dependency.
- Do not expose metadata/credentials/tenant state on public health endpoints.

### Example expected outcomes

```text
Synthetic active:
    HTTP 200 + JSON active=true + expected audience

Synthetic revoked:
    HTTP 200 + JSON active=false

Synthetic RS caller credential:
    AS accepts dedicated health-check RS identity

AS dependency unavailable:
    readiness fails or degraded state per deployment policy
    protected API does not fail open
```

## 9. General triage process in the first 10 minutes

**Step 1 — Confirm the symptom**

- Is the alert from the token endpoint, introspection, revocation, or RS API?
- When did it start? After a deploy, secret/certificate rotation, DB failover, policy change, or traffic spike?
- All tenants/issuers or only one route/RS client?
- Is a high percentage of valid user requests affected, or did invalid-token traffic increase?

**Step 2 — Check AS and dependencies**

- Readiness/liveness and pod restarts/OOM/GC.
- Ingress/LB/DNS/TLS handshake errors.
- Database primary/replica, connection pool, locks, lag.
- Cache cluster availability/invalidation.
- AS thread/worker/connection pool saturation.

**Step 3 — Classify AS responses**

- 200 active true/false.
- 401 invalid_client.
- 403 insufficient caller permission.
- 429 quota.
- 5xx/timeout.
- 200 malformed/missing active.

**Step 4 — Determine blast radius**

- Which issuer/tenant/RS client?
- Which APIs depend on introspection?
- Are new token issuance, live requests, revocation, or refresh affected?
- Is there a risk of cross-issuer/cross-tenant access or credential exposure?

**Step 5 — Select the specific playbook**

Do not take wide-blast-radius actions (disabling clients, rotating all credentials, flushing all caches, promoting a database replica) without evidence and approval per process.

## 10. Playbook A — Introspection endpoint unavailable

### Symptoms

- RS receives timeouts, connection resets, or 502/503/504 when calling `/introspect`.
- Synthetic introspection fails in one or more regions.
- Protected APIs return dependency errors/401 due to error mapping.
- AS pods restart, fail readiness, or exhaust worker/thread pools or inbound queues.
- The token endpoint may still work while introspection specifically fails.

### Isolation

1. **Endpoint:** AS health/readiness, ingress/LB route, and TLS certificate.
2. **Application:** pod restarts, OOM, CPU throttling, GC pauses, thread pool/worker saturation.
3. **Database:** token lookup latency, connection pool, locks, failover/replica status.
4. **Cache:** cache cluster down, stale data, miss storm, or connection pool exhausted.
5. **Network:** DNS, firewall, egress, proxy, TLS handshake/hostname mismatch.
6. **Traffic:** RPS, token churn, retry amplification, client/tenant burst.

### Ordered actions

1. Open an incident per severity and identify affected issuers/tenants/RSs.
2. Compare the health of token endpoint, introspection, and revocation; do not assume all three failed together.
3. Check AS service/ingress events and resource saturation.
4. Check token store read path, cache health, and connection pools.
5. If recently deployed, inspect version, config diff, endpoint routing, and dependency changes.
6. If only one region is failing, verify the trusted regional route/replica before failing over.
7. Only rollback/restart/scale per the change process, making one change at a time with an owner/rollback.
8. Run synthetic active + inactive after AS recovers; verify RS receives the expected results.

**Do not:** do not map timeouts to `active:false`; do not enable fail-open; do not disable TLS; do not try another issuer; do not increase retries across all RSs simultaneously.

### Closure criteria

- Both synthetic active and inactive introspection return expected results.
- RS caller auth works; AS 401/403s are no longer abnormal.
- AS p95/p99, 429/5xx, and pool pending return within SLO.
- Revocation propagation and cache freshness are verified.
- No request is permitted without verified active evidence.

## 11. Playbook B — High introspection latency or p99

| Layer | Checks | Remediation |
|---|---|---|
| RS pool | leased/available/pending, lease wait. | Connection pool lifecycle/limits, response leaks, noisy neighbor. |
| Network/TLS | RTT, connect, handshake, resets. | DNS/LB/route/certificate, keep-alive, network saturation. |
| AS app | CPU, GC, worker queue, request duration. | Capacity, slow code path, thread/worker sizing. |
| Token store | Lookup p95/p99, slow queries, locks. | Query plan/index/connection pool; coordinate with DB owner. |
| AS cache | Hit/miss, eviction, invalidation, stale. | Check consistency; do not extend TTL past revoke SLA. |
| Replication | Lag between primary and read replicas. | Route reads per consistency contract; do not skip revocation checks. |
| Rate limit | 429 by RS/client/tenant. | Identify caller burst, quota, and retry-after behavior. |

**Actions:** determine whether latency starts in RS pool wait or AS processing; compare p50/p95/p99; check introspection calls per logical request; look for stacked retries; check unique token rate/cache miss bursts; check DB query/replica lag; scale per load tests/DB capacity; isolate noisy tenants with approved quotas/bulkheads; re-measure p95/p99, AS QPS, and revoke-to-deny freshness.

The AS returning `active:false` can be fast and is a valid outcome. AS timeout/503 can be slow and **produces no token decision**. Dashboards must separate active/inactive, caller-auth failures, 429/5xx/timeouts, and local authorization denials. Do not inflate inactive counts during an AS outage by changing error mapping.

## 12. Playbook C — AS HTTP 401 / invalid_client from Resource Server

### Distinguishing credentials

```text
Client -> RS:
    Authorization: Bearer <opaque access token>

RS -> AS:
    Authorization: Basic <RS introspection client credential>
    OR mTLS client certificate

AS HTTP 401 invalid_client:
    RS -> AS identity is rejected
    It does NOT prove the user's access token is expired.
```

### Handling procedure

1. Confirm the correct AS hostname/issuer and introspection endpoint.
2. Identify the RS client alias from audit/metrics; do not look up secrets by printing raw config.
3. Check secret manager version/rotation timestamp and RS deployment rollout state.
4. Check AS client registration: enabled, authentication method, and introspection permission per implementation.
5. For Basic: check client ID/secret pair and encoding per RFC 6749 Section 2.3.1 and the AS contract.
6. For mTLS: check certificate validity, SAN/subject mapping, trust chain, EKU, revocation/OCSP policy, and registered fingerprint.
7. Correlate error start time with secret/cert rollout and RS pod versions.
8. Restore credentials per rotation/rollback procedure; do not paste secrets into incident chat.
9. Run synthetic introspection with the affected RS identity.
10. Verify other RSs are not mistakenly using the wrong credential/identity.

**Do not:** do not switch to an RS client with broader permissions; do not disable caller authentication; do not forward the Client Bearer as the RS credential; do not retry the same wrong secret/cert; do not blindly map AS 401 to user `invalid_token`.

### Closure criteria

- AS accepts the right RS identity with least-privilege permissions.
- Synthetic active/inactive are handled properly.
- New RS credential version is fully rolled out; old credential retired as planned.
- No secret/private key exposed in logs or tickets.

## 13. Playbook D — AS HTTP 403 / RS lacks introspection permission

Possible causes: RS client has not been granted permission to call introspection; RS assigned the wrong audience/resource/tenant; AS policy changed; multi-tenant RS used another tenant's credential; or mTLS identity was recognized but lacks permission.

**How to handle:** retrieve the RS client alias and endpoint from redacted telemetry; verify the RS identity via AS admin/audit view; check specific introspection policy/permissions; cross-check tenant/issuer/registration; rollback policy per approval or grant least privilege to the right owner; run negative tests so other RSs cannot introspect beyond their permissions; audit policy changes and confirm no metadata was leaked.

**403 is a caller authorization error**, not proof of an inactive token. The RS still fails closed for protected requests.

## 14. Playbook E — AS HTTP 429 / rate limit

### Triage

1. Determine quota scope: per RS identity, endpoint, tenant, IP, or global.
2. Compare offered RPS, actual AS attempts, retry multiplier, and cache hit ratio.
3. Check if one logical request is retried at multiple layers: Gateway + RS + HTTP client.
4. Determine whether an invalid-token flood/token guessing is consuming AS quota.
5. Check for bursts after deployment/rolling restarts when local caches are simultaneously cold.
6. Compare `Retry-After` against RS total deadline and retry policy.

### Actions

- Eliminate duplicate retries; ensure only one retry owner for introspection.
- Enable/tune backpressure, bounded concurrency, and per-RS/tenant quotas.
- Classify `active:false` as terminal; do not retry.
- Follow `Retry-After` semantics properly; stop if the wait time exceeds the remaining deadline.
- Scale AS/token store only when capacity has been measured and DB has headroom.
- Separate invalid-token abuse from legitimate valid-token workloads.
- Do not raise quotas unboundedly or disable rate limits long-term.

### Closure criteria

- AS attempts/logical call return within budget.
- 429s drop without fail-open.
- Valid clients have fair access; one RS/tenant does not monopolize the quota.
- Inactive tokens are still rejected and the AS is not hit by a retry flood.

## 15. Playbook F — Token store/database slow or unavailable

### Symptoms

- AS processes are healthy but introspection p95/p99 is high.
- Database connection pool pending/timeouts, slow queries, locks/deadlocks.
- Token issuance, introspection, and revocation are all affected or only one operation is.
- Replica lag rises; revocation commits have not appeared on read replicas.

### Actions

1. Confirm database primary/replica health, pool saturation, storage, locks, and query plans.
2. Distinguish connection exhaustion from slow queries or replication lag.
3. If a schema/index/query was recently deployed, check the change and rollback plan.
4. Route introspection reads to replicas only if **consistency guarantees** meet the revocation freshness SLA.
5. If primary failover is needed, let the DB owner/IC execute per DB runbook; verify RPO/RTO and write fencing before promoting.
6. After failover, verify recently revoked tokens are not resurrected from an old replica.
7. Check idempotency/transaction state of revocation and refresh-token rotation.
8. Run synthetic token issue → introspect active → revoke → introspect inactive.

**Consistency warning:** a replica may serve fast yet not see recent revokes. Do not use a stale read replica for introspection just for better p99. If consistency does not meet the SLA, route to primary/consistent reads or fail closed by design.

**Do not:** do not delete token rows to reduce DB load; do not restore an old snapshot without assessing state loss; do not promote a lagging replica bypassing RPO; do not disable revocation lookups.

## 16. Playbook G — Cache outage, stale cache, or delayed revocation propagation

| Incident | Impact | Action |
|---|---|---|
| AS cache unavailable | AS must read DB more; latency/DB load increases. | Backpressure/scale DB, fail closed when unable to verify. |
| Stale positive cache | Revoked tokens may remain active. | Invalidate/fix freshness, assess security impact. |
| Stale negative cache | Valid tokens may be rejected. | Verify issuance replication, reduce/clear scoped entries via change. |
| Lost invalidation event | AS nodes hold stale data. | Replay events or invalidate exact namespace per approved procedure. |
| Cache stampede | Many lookups for the same key on expiry. | Single-flight/jittered refresh/admission controls within freshness budget. |

### Revoke-to-deny procedure

1. Confirm the revocation request was authorized and the AS committed the revoked state.
2. Record the commit timestamp from audit/source of truth.
3. Check AS cache, replica propagation, and invalidation events.
4. Run synthetic introspection against each AS region/replica path.
5. Run RS probes for each cluster/tenant with caching.
6. Measure when all RSs reject the token.
7. Compare revoke-to-deny with SLA; if exceeded, assess security incident and blast radius.
8. Invalidate cache by **approved** token/issuer/tenant namespace without dumping raw tokens into commands or logs.

### Positive cache policy

- TTL must not exceed `exp`, AS cache directives, and revoke freshness budget.
- `Cache-Control: no-store` must be honored per contract.
- Do not cache AS 401/403/429/503/timeouts as `active:false`.
- Do not use connection TTL as token cache TTL.
- Do not let stale active entries outlive an AS policy/tenant disable event.

If invalidation is unreliable, reduce/disable positive introspection caching via an approved rollout while verifying AS capacity before broad application. Do not arbitrarily raise TTL to avoid AS overload. If the AS cannot handle uncached load, a capacity/backpressure plan is needed; **never accept unverified tokens**.

## 17. Playbook H — TLS certificate expired or untrusted

### Distinguishing the two TLS directions

| Direction | Certificate verified | Common failures |
|---|---|---|
| **RS→AS server TLS** | RS verifies AS server certificate/hostname/CA. | AS cert expired, SAN mismatch, missing intermediate, outdated truststore. |
| **RS→AS client mTLS** | AS verifies RS client certificate/chain/identity. | RS cert expired, wrong SAN/EKU, CA not trusted, registration mismatch. |
| **Client→Gateway/RS TLS** | Client verifies public API certificate; if mTLS, gateway verifies client cert. | Does not directly prove RS→AS mTLS is valid. |

### Procedure

1. Determine whether the error is on the server certificate or the RS client certificate.
2. Check hostname/SAN, issuer/CA chain, validity window, EKU, truststore version, and clock skew.
3. Check the cert rotation timeline across RS pods, AS ingress/LB, and secret/cert manager.
4. Verify the exact cert fingerprint/alias from the PKI console; do not export private keys into tickets.
5. If the AS server cert changed, update the trust chain per PKI procedure and roll out the truststore.
6. If the RS client cert changed, register the new certificate at the AS, roll out the client TLS context, and **drain pooled connections already handshaked with the old cert**.
7. Run synthetic introspection from each RS cluster/tenant.
8. Monitor handshake failures, client identity, and connection churn.

**Do not:** do not disable hostname verification, trust all certificates, or switch to HTTP; do not copy private keys into pod manifests/logs; do not use another RS's certificate to fix the error; do not assume old pooled mTLS connections use the new certificate.

## 18. Playbook I — RS client secret or mTLS credential expiring/compromised

### Before rotating

1. Identify the exact RS client alias, issuer, AS endpoint, and consumers.
2. Check credential type: Basic secret, private-key JWT, mTLS certificate, or other method.
3. Determine whether dual-credential/overlap window is supported.
4. Confirm the new secret/cert is provisioned through an approved secret manager/PKI.
5. Prepare rollout, rollback, and monitoring; do not paste credentials into tickets.

### Rotation with overlap (if AS supports)

```text
Phase 1:
    Register new RS credential at AS
    Keep old credential valid during bounded overlap

Phase 2:
    Publish new credential/certificate reference
    Roll RS instances gradually
    Verify each instance uses the new identity

Phase 3:
    Observe introspection success and old-credential usage
    Confirm all RS instances migrated

Phase 4:
    Revoke/remove old credential
    Verify old credential now fails
    Close rotation change
```

**Not every AS allows two simultaneous client secrets.** If overlap is unavailable, use the rotation method supported by the vendor/AS contract; avoid auth gaps caused by disabling caller authentication.

### If a credential is compromised

- Declare a Security Incident; identify exposure window and access logs.
- Revoke/disable the exposed credential per approval and replace it with a new credential.
- Check all abnormal introspection requests by client identity/IP/issuer/tenant.
- Check whether the attacker read token/subject/scope metadata via introspection.
- Consider revoking related tokens if the token store/grants were affected; **do not reflexively revoke all user tokens** before determining blast radius.
- Inspect RS configs/CI logs/secret manager audits to find the leak source.
- Preserve evidence and execute notifications per owner.

### Post-rotation verification

1. Synthetic active/inactive from each RS identity.
2. Old credential/cert is rejected as expected.
3. New credential has proper least privilege; do not use a broader client.
4. Old pools/TLS sessions drained as needed.
5. No pod/worker remains on the old credential version.
6. No AS HTTP 401 spike after rollout.

## 19. Playbook J — Access token or refresh token compromised

This is a **security incident**, not merely a performance issue.

| Type | Risk | Containment direction |
|---|---|---|
| **Opaque access token** | Token holder can call APIs within scope/audience/expiry and sender-binding constraints. | Revoke token/grant per AS capability; check RS/cache propagation. |
| **Refresh token** | Can obtain new access tokens and extend access; rotation/reuse detection helps detect. | Revoke refresh-token family/grant/session per policy; check reuse. |
| **RS introspection credential** | Holder can introspect tokens within RS permission scope. | Disable/rotate RS identity; inspect metadata disclosure and AS audit. |
| **AS signing/encryption/private key** | Wide impact depending on key purpose/protocol. | Activate key-compromise plan; rotate/revoke trust with PKI/IAM specialists. |

### Response procedure

1. **Declare security incident**, assign IC/SecOps/IAM.
2. Record token/credential type, issuer, client, tenant, scope, audience, time, and leak location.
3. **Do not paste the token into the incident channel**; use redacted event IDs/audit correlations.
4. Revoke the exact token/grant/family/client credential per AS capability and approved authority.
5. Confirm revoke commit and **revoke-to-deny across AS, cache, RS, and Gateway**.
6. If a refresh token is exposed, check rotation/reuse events and revoke the appropriate family/session.
7. Check API access logs by subject/client/tenant/audience/time window per data-access policy.
8. Identify accessed data/actions; preserve evidence.
9. Rotate credentials/keys if also affected; update trust stores/pools per plan.
10. Fulfill notifications and legal/privacy/regulatory obligations via owner.

If the token is bound to DPoP or mTLS, proof can reduce usability of a stolen token from another device; **it must not be treated as a substitute for revocation**. Verify proof validation and certificate/key compromise separately. If the private key leaked alongside the token, sender constraint no longer provides sufficient protection.

### Closure criteria

- Affected tokens/grants/credentials have been revoked/rotated.
- All RS clusters reject the token within SLA.
- No positive cache entries remain past freshness.
- Logs/audits/evidence are preserved per retention and access controls.
- Root cause/exposure path and remediation owner are identified.

## 20. Playbook K — Cross-issuer or cross-tenant acceptance

### Symptoms

- A token from issuer/tenant A is accepted by an API belonging to B.
- RS selects the introspection endpoint from an untrusted header/request.
- Cache key omits issuer/tenant/audience/RS identity.
- Tenant A's AS introspection caller receives tenant B's token metadata.
- A failover AS endpoint for another issuer returns `active:true` for the same opaque string.

Treat by default as a **SEV-1 Security Incident** until proven there was no unauthorized access.

### Containment actions

1. Stop the route/feature capable of choosing an untrusted AS; do not shut down the entire AS if precise isolation is possible.
2. Isolate the affected tenant/issuer/RS client per the incident commander.
3. Block cross-host egress and preserve AS request/audit evidence.
4. Verify issuer/tenant/audience mappings from the trusted registry.
5. Check cache namespaces, single-flight keys, token store tenant predicates, and client registrations.
6. Check logs/audits to see if raw tokens were sent to the wrong AS; do not copy tokens outside the system.
7. Revoke affected tokens/credentials when warranted by evidence.
8. Patch routing/cache isolation; deploy negative tests before reopening traffic.
9. Review prior requests that may have accessed the wrong tenant's data.

### Mandatory tests before recovery

- Token A only goes to AS A; **0 calls** to unrelated AS B.
- AS A `active:true` cannot authorize RS B when audience/tenant mismatches.
- A's cache entry cannot be read in B's namespace.
- RS credential A cannot introspect beyond permissions at AS B.
- Client-supplied Gateway headers cannot alter issuer/tenant context.

**Do not test real tokens across multiple ASs to find the right endpoint.** Use only synthetic tokens and the approved route registry.

## 21. Playbook L — Token issuance/refresh failing while introspection is healthy

### Symptoms

- Clients receive token endpoint 400/401/429/5xx.
- Refresh grant returns `invalid_grant` or rotation conflicts.
- Existing access tokens still introspect active; previously issued API sessions keep working.
- AS introspection health check passes while user login/refresh fails.

### Triage and actions

1. Separate the token endpoint from introspection/revocation endpoints in dashboards.
2. Check grant type/client registration/redirect URI/PKCE/client authentication per OAuth flow.
3. Check user authentication/consent/identity provider dependencies if required by the flow.
4. Check refresh-token rotation/reuse detection and concurrent refresh requests.
5. Check DB writes/transactions/locks and client secret/certificate rotations.
6. Scope errors by client/tenant/flow; do not generalize from one endpoint to all.
7. On `invalid_grant`, check whether the refresh token expired/revoked/rotated/reused; do not retry endlessly with the same token.
8. If AS capacity/database write path is slow, address queues/pools/DB with the owner.
9. Check Client single-flight/atomic refresh rotation to prevent multiple requests from using an old refresh token simultaneously.

**Do not ask the RS to refresh tokens on behalf of the Client.** RS introspection only verifies the presented token; the OAuth Client/BFF manages refresh grants per flow.

## 22. Playbook M — AS deploy/maintenance causing failures

### Before maintenance

- Confirm change window, owner, impact scope, and rollback.
- Check schema/database migration compatibility between old/new AS versions.
- Check rolling deployment capacity; remaining healthy replicas must handle peak introspection.
- Check connection draining, readiness/liveness, LB deregistration, and keep-alive idle policy.
- Check secrets/certificates, issuer metadata, and endpoint URLs.
- Assess cache invalidation and token-state consistency.
- Prepare synthetic active/inactive/revocation tests.

### During rollout

1. Roll out partially by canary/region.
2. Monitor introspection p95/p99, 4xx/5xx, DB latency, connection pool, AS 429.
3. Verify old/new versions read/write token state compatibly.
4. Verify revocation event/schema/cache behavior across the rollout.
5. Halt rollout if active/inactive semantics or revocation propagation are wrong.
6. Do not scale down old replicas before in-flight requests/connection draining finish.

### After rollout

- Synthetic token issue→introspect active→revoke→introspect inactive.
- Check all issuers/tenants and RS caller identities.
- Verify old connection pools reconnect safely; do not follow redirects to unknown hosts.
- Verify new logs/metrics do not leak PII/credentials.
- Record version, config hash, and results in the change record.

## 23. Playbook N — Disaster recovery and regional failover

### Before failover

**Do not promote a database replica or switch traffic merely because the health endpoint is green.** Determine:

- Approved RPO/RTO.
- Replication lag at the time of incident.
- Which token issuance/revocation writes might be lost.
- Whether AS signing/encryption keys or client credentials are available in the DR region.
- Whether issuer identifier, discovery/metadata, introspection URL, and DNS TTL remain accurate.
- Whether cache state and revocation events will be replayed/invalidated.
- Whether RS truststores/client certificates trust the DR endpoint.

### Failover checklist

1. Incident commander/DB owner approves failover.
2. Fence the old primary/region to prevent split-brain writes.
3. Verify the promoted replica has acceptable data consistency/RPO.
4. Start the AS in dependency and readiness order.
5. Verify keys/certificates/client registrations/issuer config at DR.
6. Switch traffic via trusted routing/DNS/LB changes.
7. Run synthetic active/inactive/revocation from all RS regions.
8. Verify revoked tokens do not become active again due to missing replica writes.
9. Check rate limits/capacity of the new region and connection pools after DNS changes.
10. Monitor revoke-to-deny and token issuance/refresh during stabilization.

### Failback

Failback is also a change carrying consistency risk. Synchronize data/key/credential state, fence writes properly, and test issuer/routing and revocation before switching back. **Do not fail back merely because the old region is healthy** without proving token-state convergence.

## 24. Reference runbook commands/checks

The following commands are illustrative only for Kubernetes/Linux environments. Replace namespaces/labels with approved values. Use **read-only commands first**, and do not print environment variables/secrets.

### Check pods and events

```bash
kubectl -n "$AS_NAMESPACE" get pods -l app=authorization-server
kubectl -n "$AS_NAMESPACE" get events --sort-by=.lastTimestamp
kubectl -n "$AS_NAMESPACE" describe deployment authorization-server
```

### Check credential-free health endpoint

```bash
curl --fail --silent --show-error \
  --connect-timeout 2 --max-time 5 \
  "https://$AS_HEALTH_HOST/health/ready"
```

The health endpoint must be designed not to disclose configs/secrets. Do not use a public URL outside the trusted inventory.

### Check filtered logs

```bash
kubectl -n "$AS_NAMESPACE" logs deployment/authorization-server \
  --since=10m --all-pods=true
```

The command above may return sensitive logs if the application logs improperly. Run only through tools with redaction/access control; do not copy raw output containing tokens/secrets into tickets.

### Check internal metric endpoint

```bash
curl --fail --silent --show-error \
  --connect-timeout 2 --max-time 5 \
  "https://$AS_METRICS_HOST/actuator/prometheus"
```

Execute only from an authorized network; metric endpoints must not be public. Do not use command-line flags containing secrets.

### Synthetic introspection

Use an **approved synthetic checker** configured with an RS test credential and token fixture in the secret manager. The checker must send a form POST to the right endpoint/issuer, authenticate the RS caller with the right method (Basic/mTLS), record redacted status/outcome/latency and request ID, not print the token/Basic header/form body/full principal, and support active/inactive tokens separately.

**Do not put real tokens into shell commands**, do not run `curl -u client:secret ... token=...` in terminal history, and do not use a user-supplied endpoint.

## 25. Production change rules during an incident

Each change needs a short record:

| Field | Content |
|---|---|
| Incident/change ID | Incident/change identifier. |
| Owner/approver | Executor and approver. |
| Target | Specific AS/issuer/tenant/RS client/region. |
| Current state | Redacted metrics/log evidence. |
| Proposed action | One clear change. |
| Expected result | Expected metric/behavior. |
| Risk/blast radius | Who/which endpoints might be impacted. |
| Rollback | Conditions and steps to revert. |
| Validation | Synthetic active/inactive, revoke, caller auth, SLO. |

### Actions requiring appropriate approval

- Disabling/enabling AS clients or introspection permissions.
- Rotating/revoking client secrets, mTLS certs, signing/encryption keys.
- Changing issuer/introspection endpoints, DNS, ingress/LB.
- Promoting a database replica/restoring a backup.
- Flushing token/positive/negative caches broadly.
- Changing rate limits, retry policies, cache TTLs, or failing over regions.
- Revoking tokens/grants/sessions broadly.

Do not turn this runbook into automatic permission to run destructive commands; **owners and approvals depend on the organization's incident/change policy**.



## 26. Playbook O — Revocation endpoint failing or revocation ineffective

### Distinguishing the three steps

```text
1. Revocation request is authenticated and authorized.
2. AS commits token/grant revocation in its source of truth.
3. Introspection/RS/cache paths observe the revoked state.
```

A successful HTTP response from the revocation endpoint only proves the endpoint processed the request per contract; **it does not by itself prove every RS has rejected the token**.

Per RFC 7009, the revocation endpoint typically returns HTTP 200 for a valid request even if the submitted token no longer exists/is invalid, to avoid disclosing token state to the caller. Therefore, **do not use HTTP 200 alone to conclude the token was found or all caches were invalidated**; check audit/commit per AS implementation and verify with synthetic introspection in a test realm.

### Symptoms

- Callers receive 400/401/403/429/5xx from `/revoke`.
- Revocation endpoint returns success but introspection remains active.
- Some AS replicas/RS clusters still treat the token as active.
- Refresh tokens still issue new access tokens after the session/grant was expected to be revoked.

### Triage

1. Verify caller authentication/authorization and token hint per RFC 7009/AS contract.
2. Check AS audit: request received, caller, grant/token reference, and commit outcome.
3. Check token store transaction and source of truth.
4. Check refresh-token family/grant/session semantics; revoking one token may differ from revoking a grant/family.
5. Check event/invalidation pipeline, AS cache, replica lag, and RS cache.
6. Run synthetic introspection against each AS region/replica path and RS probe; do not send production tokens into chat or shell.

### Actions

- If caller auth failed: fix RS/Client credentials separately, do not loosen revoke permissions.
- If DB commit failed: coordinate with DB/IAM; do not report revocation complete before commit.
- If invalidation events were lost: replay/invalidate via an audited mechanism with exact scope.
- If RS cache exceeds SLA: trigger cache remediation and assess security incident.
- If a refresh token family is compromised: revoke the family/session per policy, check reuse detection, and check access tokens issued from the family.

### Closure criteria

- Revoke commit has an audit record.
- Introspection returns inactive per contract.
- All RS clusters/cache paths reject within SLA.
- Refresh grants no longer issue tokens outside policy.
- No token is resurrected after failover/restore.

## 27. Playbook P — Client registration, scope, or audience misconfigured

### Symptoms and triage

- AS issues tokens but RS rejects due to missing scope/audience.
- Client receives scopes beyond policy or tokens are issued for an unintended resource.
- Introspection metadata changed after a registration/policy deployment.
- An RS introspection caller sees more claims than necessary.

Identify client registration and policy version from audit/change history; check grant types, allowed scopes, resource indicators/audience, tenant mapping, and consent; check RS caller permissions independently from OAuth Client permissions; compare policy/config across replicas/regions.

### Actions

- Fix client/resource policy per least privilege and change approval.
- If wrong scopes/audiences were issued, assess tokens/grants issued during the exposure window.
- Revoke related tokens/grants per risk and AS capability.
- Verify RS still validates audience/scope/tenant in local authorization.
- Run negative tests: disallowed scopes cannot be requested; audience A cannot be used at API B.

**Do not fix scope errors by granting broader scopes to all Clients.** That is privilege expansion, not restoring proper configuration.

## 28. Playbook Q — Abnormal AS administrative access or audit integrity

### Symptoms

- Client registrations, redirect URIs, allowed scopes, or introspection permissions changed without a clear owner.
- Unusual admin logins, role elevations, or new API keys/certificates.
- Audit gaps, timestamp discontinuities, or deleted logs.
- Many tokens issued/revoked outside normal patterns.

### Actions

1. Declare a Security Incident and preserve audit/database/admin logs per evidence policy.
2. Identify the admin identity, source network/device/session, and change events.
3. Isolate the suspected admin session/credential per approval.
4. Check changes to clients, redirect URIs, grants, scopes, tenant mappings, RS permissions, and keys.
5. Roll back unauthorized configurations via an audited change; do not delete evidence.
6. Identify tokens/grants issued under altered configs; revoke per blast radius.
7. Inspect introspection access logs to determine metadata disclosure.
8. Conduct forensics/notifications via SecOps/legal/privacy owners.

**Do not use "reset all clients" or truncate audit tables to clean up the system.** Preserve evidence and isolate.

## 29. Key, certificate, and client authentication management

| Material | Where used | Rotation considerations |
|---|---|---|
| **RS client secret** | RS authenticates to AS via Basic or equivalent method. | Update RS secret source, verify new credential, retire old. |
| **RS mTLS client certificate/private key** | RS→AS TLS client authentication. | Register new cert, replace TLS context, drain old pooled connections. |
| **AS TLS server certificate/private key** | RS verifies AS endpoint. | Roll trust/cert per hostname/CA, avoid outage during propagation. |
| **AS signing key** | Relevant only if AS signs artifacts/tokens/protocol objects in the deployment. | Key rollover/verification overlap per protocol; do not assume opaque tokens are self-signed. |
| **AS encryption/KMS key** | Encrypts token store/client secrets or data at rest per implementation. | Rotation must preserve ability to decrypt existing data and backups. |
| **private_key_jwt key** | Client/RS authentication if AS supports this profile. | Update JWKS/client registration and overlap per contract. |

### Principles

- Every key has an owner, purpose, scope, expiry, version, storage, and audit.
- Do not reuse the same private key across multiple trust domains without approved justification.
- Verify certificate chains/hostnames/EKU, system time, and revocation policies.
- Rotations need canaries, bounded overlap, and verification that old credentials are retired.
- Do not store private keys in source control, Docker images, runbooks, or logs.
- Backup/DR must protect key material per KMS/HSM policy; do not restore keys arbitrarily.

## 30. Managing token lifetime, refresh, and session revocation

The AS operations team must distinguish:

- **Access token expiry:** when the token expires per `exp`/AS state.
- **Access token revocation:** AS marks the token inactive before expiry.
- **Refresh token rotation:** old refresh token is replaced by a new token per grant policy.
- **Grant/session revocation:** may affect multiple related access/refresh tokens.
- **Client disable:** prevents a client from continuing to use grants/tokens per implementation; do not assume all access tokens immediately become inactive if the AS does not check client state on the introspection path.
- **User/tenant disable:** requires clear policy so introspection/authorization reflect the change.

### When broad revocation is needed

1. Identify user, client, tenant, grant, scope, audience, and exposure window.
2. Choose token-level, grant/family-level, client-level, or tenant-level action per policy.
3. Estimate blast radius and revocation/invalidation load.
4. Execute through an approved, audited admin/API flow.
5. Check introspection and RS cache propagation.
6. Verify Clients cannot refresh new tokens from the revoked grant/session.
7. Verify unrelated tenants/clients are not inadvertently affected.

**Do not run mass revocation just to reduce AS database load or resolve a 401 spike.** It is a major user-impacting change requiring security/business approval.

## 31. Post-incident recovery: acceptance criteria

Do not close an incident merely because the health endpoint returns 200. Both **availability** and **security correctness** must be proven:

| Check | Required result |
|---|---|
| AS liveness/readiness | Healthy across expected replicas/regions. |
| Token endpoint | Synthetic authorized flow works per policy. |
| Introspection active | Synthetic active token returns Boolean `true` and accurate metadata. |
| Introspection inactive | Synthetic revoked/unknown returns Boolean `false` per contract. |
| RS caller authentication | Correct Basic/mTLS/private-key identity and least privilege. |
| Revocation endpoint | Synthetic revoke is committed and audited. |
| Revoke-to-deny | All RS/cache paths reject within freshness SLA. |
| Token store | Primary/replica consistency, locks/pool/lag normal. |
| Cache | TTL/no-store/invalidation accurate; no stale positives past policy. |
| Multi-tenant | No cross-issuer/cross-tenant; accurate audience and RS permissions. |
| Resilience | Timeouts/503/429 create no dummy principals; fail closed. |
| Capacity | p95/p99, QPS, pools, queues, CPU/DB below SLO. |
| Privacy/audit | No token/secret leakage; logs/audits complete and access-controlled. |

### Canary before opening full traffic

1. Select one RS synthetic identity and test tenant.
2. Send active/inactive probes through the recovered region/route.
3. Check AS QPS, DB query latency, and replica lag.
4. Open partial traffic; monitor error ratio/p95/p99.
5. Verify revoke-to-deny and negative cases.
6. Expand gradually per approval; keep rollback path ready.

## 32. Incident communication and timeline template

```text
Incident ID:
Severity:
Start time (UTC):
Affected issuer / region / RS aliases:
Affected operations: token / introspection / revocation
Observed AS outcomes: 401 / 403 / 429 / 5xx / timeout
User/API impact:
Security impact assessment:
Current mitigation:
Actions in progress + owners:
Next update time:
Data/credential exposure: yes / no / under investigation
```

### Timeline entry

```text
2026-12-05T03:20:00Z
  Signal: introspection p99 above SLO in region eu-main
  Evidence: trace group, dashboard link, redacted request IDs

2026-12-05T03:27:00Z
  Finding: token-store replica lag increased
  Decision: route consistent introspection reads per approved DB plan
  Owner: IAM + DB on-call

2026-12-05T03:40:00Z
  Validation: active/inactive synthetic pass; revoke-to-deny within SLA
```

Timeline examples are dummy data. Link to evidence with ACL/retention; do not attach tokens or raw HTTP bodies.

## 33. Post-incident: postmortem and corrective actions

A blameless postmortem must answer:

1. What happened? Timeline and blast radius.
2. Why did alerts detect early/late? Were SLOs/error budgets accurate?
3. Why were token issuance/introspection/revocation affected individually or together?
4. What failed in RS caller credentials, token store, replicas, cache, or network?
5. Was there retry amplification, pool exhaustion, cache stampede, or noisy-neighbor?
6. Was there fail-open, stale positive, cross-tenant acceptance, or credential leakage?
7. Did actual revocation propagation meet the SLA?
8. Which runbook/dashboard/synthetic checks were missing or misleading?
9. Which changes need owners, due dates, and tests/monitoring proving completion?

### Action items should be measurable

| Too vague | Verifiable action |
|---|---|
| “Improve monitoring.” | Add introspection p95/p99 histogram by AS alias and alert on 429/503/timeout. |
| “Fix caching.” | Add tests for no-store, exp cap, revoke-to-deny, and cache namespace isolation. |
| “Make AS faster.” | Profile token-state queries, deploy benchmarked index change with rollback. |
| “Rotate secrets better.” | Automated expiry alert + canary rotation + old-credential rejection test. |
| “Improve failover.” | DR exercise proving no split-brain and revoked tokens do not become active again. |
## 34. Incident and quick-action matrix

This matrix helps on-call choose a playbook; **it does not replace evidence investigation**. HTTP statuses must be cross-checked with AS outcome, issuer, RS identity, and dependency health.

| ID | Alert / symptom | Likely cause | Playbook | Safety condition |
|---|---|---|---|---|
| **O01** | Region-wide introspection timeouts. | AS, DB, network, or pool saturation. | 10, 11, 15. | Fail closed; do not create principal. |
| **O02** | Token endpoint failing while introspection healthy. | Grant/client/IdP/DB write path. | 21. | Do not alter RS validation. |
| **O03** | Revocation endpoint failing. | Caller auth, DB commit, or endpoint outage. | 26. | Do not report revoke complete before commit. |
| **O04** | AS returns 401 invalid_client. | Wrong RS Basic secret/mTLS identity. | 12, 18. | Do not treat user token as expired. |
| **O05** | AS returns 403. | RS lacks introspection permission. | 13. | Do not arbitrarily grant broader permissions. |
| **O06** | AS returns 429. | Quota, burst, retry amplification. | 14. | Bounded retry; honor Retry-After. |
| **O07** | AS returns 503/504. | AS/dependency unavailable. | 10, 11. | Fail closed, no fake negative-caching. |
| **O08** | Sudden spike in active false. | Token expiry/revoke, wrong issuer, token guessing. | 7, 9, 20. | Do not retry active:false. |
| **O09** | Introspection p99 increases. | DB/replica, pool, cache miss, AS saturation. | 11, 15, 16. | Do not extend TTL past revoke SLA. |
| **O10** | Replica lag increases. | DB replication/backpressure. | 15, 23. | Do not read stale state if violating SLA. |
| **O11** | Revoked token still active. | Cache/invalidation/replica issue. | 16, 26. | SEV-1 if exceeding security SLA. |
| **O12** | Valid token marked inactive after issuance. | Replica lag, negative cache, wrong AS. | 16, 20. | Do not flip inactive to active by default. |
| **O13** | TLS handshake failures. | Cert expiry/CA/SAN/truststore. | 17. | Do not disable TLS validation. |
| **O14** | mTLS RS identity rejected. | Cert/registration/EKU mismatch. | 17, 18. | Do not use another RS's cert. |
| **O15** | Basic credential rotation causes 401. | Partial rollout/old secret. | 18. | Do not paste secrets into logs. |
| **O16** | Refresh grant invalid_grant rises. | Rotation/reuse/expiry/revoke. | 21, 30. | Do not infinitely retry old refresh tokens. |
| **O17** | Abnormal client registration changes. | Admin compromise/misconfiguration. | 27, 28. | Preserve audit; do not delete evidence. |
| **O18** | Token scope too broad. | Client policy/config error. | 27. | Revoke affected grants per risk. |
| **O19** | Wrong token audience. | Resource indicator/client mapping. | 27. | RS still checks exact audience. |
| **O20** | Token A accepted in tenant B. | Routing/cache/authorization isolation bug. | 20. | SEV-1; isolate affected path. |
| **O21** | AS region failover. | Regional outage/DR exercise. | 23. | Check RPO, issuer, revoke consistency. |
| **O22** | AS deploy causes 5xx. | Schema/config/connection draining. | 22. | Halt rollout if security semantics changed. |
| **O23** | AS admin audit gap. | Logging/storage/admin compromise. | 28, 33. | Preserve evidence. |
| **O24** | Access token compromised. | Logs/browser/client storage. | 19. | Revoke and verify across all RSs. |
| **O25** | Refresh token compromised/reused. | Client compromise/rotation race. | 19, 21. | Revoke family/session per policy. |
| **O26** | RS introspection secret compromised. | CI/log/config leak. | 18, 19. | Rotate RS identity, inspect introspection audit. |
| **O27** | AS key/private key compromised. | KMS/HSM/PKI compromise. | 19, 29. | Security/PKI incident. |
| **O28** | Cache outage. | Redis/AS cache failure. | 16. | No stale-positive bypass. |
| **O29** | Token lookup DB pool full. | Query latency/connection leak. | 15. | Bounded backpressure. |
| **O30** | AS cache stampede. | Cold start/TTL synchronization. | 11, 16. | Single-flight/admission within policy. |
| **O31** | Cross-issuer egress. | Untrusted issuer routing/fallback. | 20. | Block host; inspect token exposure. |
| **O32** | Revocation request 200 but RS not denying yet. | Cache/replica propagation. | 16, 26. | Measure revoke-to-deny, do not infer from HTTP 200. |
| **O33** | Invalid-token flood. | Credential stuffing/token guessing. | 14, 16. | Rate limit; no retry on inactive. |
| **O34** | AS worker/thread pool exhausted. | Slow dependency/queueing. | 10, 11. | Bulkhead/backpressure, no fail-open. |
| **O35** | AS DB restore/failover. | DR/data loss. | 15, 23. | Verify revoked tokens are not resurrected. |
| **O36** | Introspection response missing active. | AS schema/version regression. | 7, 10. | Protocol error, fail closed. |
| **O37** | Metadata returns excess PII. | Claim release/RS permission regression. | 28, 33. | Minimize response, preserve audit. |
| **O38** | AS 302 redirect. | Proxy/endpoint misconfiguration. | 10, 20. | Do not forward tokens to unknown hosts. |
| **O39** | RS API returns 401 during AS outage. | Wrong error mapping. | 7, 10, 11. | Separate dependency error from inactive. |
| **O40** | AS healthy but one RS failing. | RS config/credential/network/cache. | 12, 13, 17. | Scope incident to exact RS/tenant. |

## 35. Quick decision tree for on-call

```mermaid
flowchart TD
    A["Protected APIs fail or slow"] --> B{"AS introspection request observed?"}
    B -->|"No"| C["Check RS filter, cache, URI and routing"]
    B -->|"Yes"| D{"AS HTTP result"}
    D -->|"200 active=false"| E["Token inactive; no retry; check issuer/token mix"]
    D -->|"200 active=true"| F["Check aud/scope/exp/tenant/local policy"]
    D -->|"401 invalid_client"| G["RS caller Basic/mTLS credential"]
    D -->|"403"| H["RS introspection permission / client registration"]
    D -->|"429"| I["Quota, burst, retry amplification"]
    D -->|"5xx/timeout"| J["AS app, network, DB, cache, capacity"]
    J --> K{"Replica/cache consistency issue?"}
    K -->|"Yes"| L["Revoke freshness incident; fail closed"]
    K -->|"No"| M["Capacity/availability recovery"]
    E --> N["Verify no cross-issuer or stale cache"]
    F --> O["Validate authorization policy"]
```

### How to use

- Start from a redacted request/trace.
- Determine whether the request reached the AS; if not, check RS cache/routing/filter first.
- If it did, classify by **AS HTTP response and body contract**.
- Do not use RS HTTP status alone to conclude the token expired.
- If fail-open/cross-tenant/credential leakage is detected, immediately escalate to a Security Incident.

## 36. Incident opening and closing checklist

### Opening an incident

- [ ] Incident Commander and severity have been determined.
- [ ] Affected issuers/regions/tenants/RS aliases have been scoped.
- [ ] Token endpoint, introspection, and revocation have been checked separately.
- [ ] AS outcomes have been classified: active/inactive/invalid_client/403/429/5xx/timeout/protocol.
- [ ] Evidence links have ACLs, redaction, and UTC timestamps.
- [ ] Database/cache/network/IAM owners have been engaged if needed.
- [ ] Preliminary assessment of token/secret exposure and cross-tenant risk has been completed.

### Closing an incident

- [ ] AS replicas/readiness are stable.
- [ ] Synthetic active and inactive both pass.
- [ ] RS caller authentication and permissions are accurate.
- [ ] Token store/replica consistency has been verified.
- [ ] Revocation propagation meets freshness SLA.
- [ ] No stale positive cache remains past policy.
- [ ] No retry storm/429/503/pool saturation remains.
- [ ] Issuer/tenant/audience isolation has been verified.
- [ ] No unresolved fail-open or raw token/secret leakage exists.
- [ ] Security/business stakeholders have received updates per policy.
- [ ] Postmortem/action owners and due dates are recorded.

## 37. Operational anti-patterns to avoid

| Anti-pattern | Risk | Alternative |
|---|---|---|
| AS outage → RS fail open. | Accepting unverified tokens. | Fail closed; only fresh verified cache if approved. |
| AS 401 → tell user access token expired. | Client refresh storm, hides RS credential failure. | Classify invalid_client separately. |
| Retry AS active:false. | Increased load and token fishing. | Terminal decision, reject token. |
| Cache timeout/503 as inactive. | Prolonged false denials. | Separate dependency error, do not negative-cache. |
| Cache positive indefinitely. | Revoked/expired tokens remain usable. | TTL/revoke SLA/exp bound. |
| Try multiple ASs when token is inactive. | Cross-issuer token leakage. | Trusted issuer routing. |
| Use one broad RS credential for all APIs. | Large blast radius, metadata disclosure. | Least privilege per RS/tenant. |
| Disable TLS verification to fix handshake. | MITM and token/secret theft. | Fix certificate/trust chain. |
| Rotate secrets without a rollout plan. | Partial outage and hard rollback. | Bounded overlap/canary/old credential retirement. |
| Revoke all tokens due to a 401 alert. | Widespread outage, user impact. | Scope token/grant/client blast radius. |
| Promote DB replica without checking lag. | Revoked tokens may resurrect. | RPO/fencing/consistency verification. |
| Flush entire cache without measuring capacity. | Cache stampede/AS overload. | Scoped invalidation and capacity plan. |
| Log raw tokens to debug. | Credential disclosure. | Redacted Request ID/audit correlation. |
| Close incident when health endpoint returns 200. | Revocation or RS caller auth still broken. | Complete acceptance criteria. |
| Only test happy path active=true. | Misses inactive, 401, 429, outages, and cross-tenant. | Synthetic active/inactive + failure tests. |

## 38. Periodic operational checklist

### Daily / per shift

- Check AS readiness, introspection latency/error ratio, and token endpoint availability.
- Check database pool/replica lag, cache hit/miss, and invalidation health.
- Check 401 invalid_client, 403, 429, 5xx, and timeouts by RS alias.
- Check certificate/secret expiry alerts.
- Confirm most recent synthetic active/inactive and revocation checks.
- Check audit pipeline and log redaction.

### Weekly

- Review top RS callers/tenants by QPS, 429, and introspection p99.
- Review unique-token churn, retry attempts/logical call, and cache freshness.
- Check service inventory, on-call contacts, and endpoint/issuer registry.
- Review admin/client registration changes and unusual token issuance/revocation.
- Check backup/replication health, disk capacity, and database slow queries.

### Monthly / before major releases

- Drill revoke-to-deny across all regions/RS classes.
- Drill RS secret/mTLS certificate rotation.
- Verify restore/DR plan and no-resurrection of revoked tokens.
- Load test introspection endpoint, pools, token store, and rate limits.
- Review client permissions, scopes, audiences, and least privilege.
- Review retention/access controls for audit/logs/traces.
- Verify runbook links, synthetic checker credentials, and rollback contacts.

## 39. Review questions

**1. Why does AS HTTP 401 at introspection not automatically mean the user's access token expired?**  
Because the AS may be rejecting **RS caller authentication** (invalid_client), such as a wrong Basic secret or untrusted mTLS identity. This is an RS→AS error, not an active:false token decision.

**2. How does AS HTTP 200 with active:false differ from a timeout?**  
active:false is a valid token decision per RFC 7662. Timeout means the RS did not receive a trustworthy decision; it must fail closed and classify as a dependency error.

**3. When the revocation endpoint returns success, what else must be verified?**  
That revocation committed in the source of truth, caches/replicas were updated, and all RSs/Gateways reject the token within the revoke freshness SLA.

**4. Should you retry when the AS returns active:false?**  
No. This is a terminal outcome. Retrying to find another AS that returns active can cause token fishing and cross-issuer disclosure.

**5. Why not use a lower-latency replica for all introspection?**  
A replica may not yet reflect recent revocations. Read routing must meet the consistency/freshness SLA; otherwise, use consistent reads or fail closed by design.

**6. During an AS cache outage, can all tokens be accepted to reduce database load?**  
No. Only previously verified positive cache entries that are still fresh per policy may be used. Without evidence, do not create a principal.

**7. Why does an RS client secret differ from an access token?**  
The RS secret authenticates the RS to the AS so it is permitted to call introspection. The Bearer access token is the Client's credential to call the API. The two types are not interchangeable.

**8. When an RS's mTLS certificate is rotated, why must pooled connections be drained?**  
TLS identity is established during the handshake. Existing connections remain bound to the old certificate; replacing the cert file does not turn already-open connections into the new identity.

**9. When is SEV-1 required?**  
When token/secret/key compromise, fail-open, cross-tenant/issuer acceptance, metadata disclosure, or revoked tokens still accepted past SLA is suspected.

**10. Why not flush all caches when one token is revoked?**  
A full flush can cause a cache stampede, increase AS/DB load, and impact unrelated tenants. Invalidate the exact token/issuer/tenant namespace per approved procedure.

**11. Is an AS health endpoint returning 200 enough to close an incident?**  
No. Synthetic active/inactive, RS caller authentication, revocation propagation, database/cache consistency, and SLOs are required.

**12. Should all tokens be revoked upon seeing an RS invalid_client?**  
No. Fix the RS caller identity first; revoke tokens only if there is evidence of token/grant compromise and scoped by blast radius.

**13. Why preserve audits when admin compromise is suspected?**  
Audits are evidence to identify client/policy/token changes, actors, time windows, and blast radius. Deleting logs destroys investigative capability.

**14. Can regional failover cause a revoked token to become active again?**  
Yes, if a replica/backup is missing revocation writes or stale caches are restored. RPO, fencing, consistency, and revoke-to-deny must be verified after failover.

**15. When may a stale positive cache be used during an AS outage?**  
Only when policy/AS contract permits it, the entry remains within freshness/expiry bounds, and the security owner has approved the tradeoff. By default do not use stale positives; fail closed without evidence.

**Core takeaway:** An AS runbook for opaque tokens must keep three outcomes distinct: **AS confirms token active/inactive**, **AS rejects the Resource Server caller**, and **AS cannot make a decision due to dependency/capacity failure**. Proper operations means recovering endpoints, token store, caches, credentials, and routing **while preserving issuer/tenant isolation, audience/scope, expiry, and revocation freshness**. Every incident must be handled with redacted evidence, owned/approved changes, and active/inactive/revoke-to-deny acceptance tests before closing.

## 40. Official references

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [Spring Security — OAuth 2.0 Resource Server Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security — Resource Server Multitenancy](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/multitenancy.html)
- [Kubernetes — Probes (Liveness, Readiness and Startup)](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/)
- [Kubernetes — Deployments and Rolling Updates](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [OpenTelemetry — Distributed Tracing](https://opentelemetry.io/docs/concepts/signals/traces/)
