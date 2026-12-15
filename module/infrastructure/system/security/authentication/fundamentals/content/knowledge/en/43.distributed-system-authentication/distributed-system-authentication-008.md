# Identity Service Availability — Designing Fault-Tolerant Distributed Authentication

> **Chapter:** Authentication in Distributed Systems  
> **Topic:** Identity service availability  
> **Scope:** Security Authentication Fundamentals — designing identity services and authentication dependencies that remain reliable when a node, zone, data store, key service, or identity provider experiences failure; balancing availability with correctness and security of authentication decisions.

## Learning Objectives

After this lesson, you can:

1. Distinguish availability of new logins, token issuance, token validation, sessions, introspection, and authorization.
2. Define SLIs/SLOs for identity services based on outcomes users actually need.
3. Build a dependency map and identify failure domains of distributed authentication systems.
4. Design active-active, active-passive, load balancing, health checks, and failovers.
5. Compare local JWT validation against opaque token introspection when the identity provider is unavailable.
6. Design caches for JWKS, discovery metadata, tokens, and policies with appropriate TTLs.
7. Decide between fail-closed, degraded mode, or last-known-good based on resource risk.
8. Prevent retry storms using timeouts, backoff, jitter, circuit breakers, bulkheads, and load shedding.
9. Handle regional disasters, replication lag, key rotation, clock skew, and session continuity.
10. Build runbooks, observability, and test suites proving safe system recovery.

## 1. What is Identity Service Availability?

**Identity service availability** is a system's ability to deliver identity- and authentication-related functions when clients need them. It is not merely an endpoint returning HTTP 200; users or workloads must be able to complete operations with valid security outcomes within acceptable timeframes.

Functions typically in scope:

- Logins via password, passkey, or MFA;
- Client/service authentication and access token issuance;
- Token refreshes or authorization code exchanges;
- Access token verification at resource servers;
- Opaque token introspection;
- Resolving signing keys and issuer metadata;
- Creating, reading, extending, and revoking sessions;
- Checking account, credential, and policy status;
- Step-up authentication, recovery, and account linking.

These functions have different dependencies and availability characteristics. An identity provider may temporarily stop issuing tokens while resource servers continue verifying signed JWTs via cached public keys. Conversely, the token endpoint may be healthy while APIs fail requests due to policy service or session store errors.

### Availability Does Not Mean Accepting Every Request

A secure system must reject invalid credentials, expired tokens, or unauthorized principals. Policy-compliant rejections are not availability failures. SLIs must distinguish:

- Valid requests processed successfully;
- Invalid requests properly rejected;
- Valid requests failing due to dependencies or system faults;
- Requests timing out, overloaded, or receiving no response.

Measuring only HTTP 2xx ratios could make a system look healthy even while every legitimate login is being rejected.

## 2. Availability Layers in Authentication

Never lump all identity functions into a single metric. Measure flows with distinct impacts separately.

| Function | Availability Question |
| --- | --- |
| Login | Can users initiate and complete new authentications? |
| MFA/passkey | Can challenges be created, verified, and completed? |
| Token issuance | Can clients exchange grants for tokens? |
| Token refresh | Can valid sessions obtain fresh access tokens? |
| Token validation | Can resource servers verify existing tokens? |
| Introspection | Can resource servers retrieve opaque token status? |
| JWKS/discovery | Can clients/verifiers retrieve required metadata and public keys? |
| Session | Can sessions be read, updated, and revoked? |
| Authorization | Are policy decisions delivered on time? |
| Recovery | Can users recover accounts per assurance policy? |

### Separating the Control Plane and Request Path

Some operations occur less frequently yet carry wide impact:

- Administering issuers, client registrations, and trust configurations;
- Issuing/rotating signing keys;
- Updating JWKS, discovery metadata, and certificates;
- Modifying policies, tenant mappings, or signing algorithms;
- Managing replication and disaster recovery.

This is the control plane. Login requests, token exchanges, token validations, and session reads form the data/request path. Control plane unavailability might not immediately break all active requests, yet can stop the system from issuing new credentials, rotating keys, or recovering from incidents.

## 3. SLIs, SLOs, and Error Budgets

Availability must be measured by the completion of valid authentication flows.

### Service Level Indicator (SLI)

Useful SLIs include:

- Ratio of valid logins completed successfully;
- Ratio of successful token issuances for valid clients;
- Ratio of successful token refreshes;
- Ratio of token validations completed within latency budgets;
- Ratio of successful introspections;
- Ratio of successful session reads/writes/revocations;
- p50/p95/p99 latency per flow;
- Timeout and dependency failure rates;
- MFA/passkey ceremony completion rates;
- Ratio of timely authorization decisions.

Example SLI for login:

`````````text
login_success_availability =
  valid_login_transactions_completed
  / valid_login_transactions_attempted
`````````

Do not count login failures from wrong passwords, user cancellations, or invalid MFA proofs as outages. Classify by internal reason codes so metrics are never artificially inflated by discarding arbitrary failed requests.

### Service Level Objective (SLO)

An SLO is a target over a time window — for example, the success rate of valid token issuances or p99 latency. Targets must reflect application needs, identity criticality, and operational capability.

Illustrative examples:

| SLI | Illustrative SLO |
| --- | --- |
| Valid login | 99.9% completion over a monthly window |
| Local token validation | 99.99% decisions within latency budget |
| Token endpoint | p95 under 300 ms without dependency degradation |
| Session read | 99.95% success |
| Revocation propagation | Meets defined time limit for tokens/sessions requiring revocation |

These figures merely illustrate how targets are written, not universal standards. Real SLOs must account for regions, tenants, peak hours, dependencies, and risk levels.

### Error Budgets

An error budget is the allowable margin of error within an SLO. When the budget burns rapidly:

- Prioritize stability and reduce risky changes;
- Defer non-essential deployments;
- Investigate dependencies and capacity;
- Check for retry storms, cache misses, and failovers;
- Increase synthetic monitoring and canary coverage.

Never spend an error budget to relax signature checks, MFA, or policies. Availability goals never permit accepting unverified credentials.

## 4. Identity Service Dependency Map

Identity services typically rely on many systems. A single login endpoint may require a database, password hashing service, risk engine, MFA provider, key service, session store, and notification provider.

### Common Dependencies

| Dependency | Role | Impact When Unavailable |
| --- | --- | --- |
| Account/credential database | Read accounts, password hashes, factor metadata | New logins may fail |
| Session store | Create/read/revoke sessions | Session-backed apps may fail |
| Signing KMS/HSM | Sign tokens/assertions | Token issuance or signing halts |
| JWKS/discovery host | Serve public keys/issuer metadata | Verifier cache misses or fails to fetch new keys |
| Token introspection | Check opaque token status | APIs using opaque tokens cannot decide |
| MFA provider | Send/verify OTP or push | Flows requiring that factor are impacted |
| Risk engine | Risk scores/adaptive policies | May need risk-based degraded policies |
| DNS/TLS/PKI | Connect to and verify services | Requests may fail to reach dependencies |
| Clock/NTP | Verify `exp`/`nbf`/`iat`, certificates, and TOTP | Tokens/factors may be wrongly rejected |
| Policy/authorization service | Produce permission decisions | Requests needing dynamic policy are impacted |
| Message/notification service | Send recovery email/SMS | Recovery/notifications are delayed or halted |

### Diagramming Dependencies Before Designing HA

`````````mermaid
flowchart TD
    C["Web/mobile/service clients"] --> G["Gateway / load balancer"]
    G --> I["Identity API"]
    I --> DB["Account and credential DB"]
    I --> S["Session/token state store"]
    I --> K["KMS/HSM signing"]
    I --> R["Risk and MFA services"]
    I --> P["Policy service"]
    I --> N["Notification provider"]
    RS["Resource servers"] --> J["JWKS / discovery"]
    RS --> X["Token introspection"]
    I --> J
`````````

Every dependency needs an owner, timeout, retry policy, health signal, failure mode, and recovery plan. A system cannot be called highly available if an endpoint has multiple replicas yet all share a single database or single key service.

## 5. Failure Domains and Single Points of Failure

A failure domain is the scope of components that can be impacted together by a single failure.

Examples:

- A process or container;
- A node/host;
- A rack/availability zone;
- A region;
- A cloud account or control plane;
- A DNS provider;
- A CA or KMS tenant;
- A database cluster;
- A network path or external identity provider.

### Review Questions

- Do replicas run across independent hosts/zones?
- Does the load balancer share the same failure domain as the service?
- Do DNS and certificate renewals depend on a single vendor?
- Does the database have replicas in other zones/regions?
- Are signing keys usable in the backup region?
- Can the secret manager issue workload credentials after failover?
- Can the control plane recover if the primary region is completely lost?

Application-layer HA is insufficient if all instances sit in one zone, one subnet, or behind one dependency. Identify independent failure domains and test real failovers.

## 6. Active-Active and Active-Passive Architectures

### Active-Active

Multiple regions/zones serve traffic concurrently. Load balancers or global routing distribute requests across healthy instances.

Advantages:

- Utilizes capacity across multiple regions;
- Continues serving when one region is lost;
- Lowers latency for nearby clients;
- Well suited for stateless services and local token validation.

Challenges:

- Shared state requires appropriate consistency;
- Replay caches and one-time tokens must never be consumed twice;
- Session revocation must propagate;
- Key rotation and JWKS must stay synchronized;
- Clock skew and network partitions affect decisions;
- Split-brain can create two inconsistent state-issuing authorities.

### Active-Passive

A primary region serves traffic; a standby region sits ready to take over upon failover.

Advantages:

- Simplifies write ownership;
- Easier to maintain one authoritative source for certain state;
- Suits workloads not requiring full active-active.

Challenges:

- Failover can be slow;
- Replicas may have replication lag;
- Standby regions may lack sufficient capacity;
- Unrehearsed runbooks can fail;
- Key, DNS, certificate, and secret access must work in the standby region.

### No Single Choice Fits Every Component

The Identity API can run active-active, the database can use primary/replicas, KMS can replicate keys per policy, and resource servers can perform local token validation. Design around the semantics of each piece of state and the risk of divergence.

## 7. Load Balancing and Health Checks

Load balancers route requests to eligible instances. Broken health checks can mistakenly drain all instances or keep sending traffic to broken nodes.

### Liveness vs. Readiness

- **Liveness:** is the process alive and able to keep running?
- **Readiness:** does the instance currently have minimum dependencies to serve this request type?

Do not tie liveness to every external dependency. If the database blips, continuously restarting every instance can turn a minor glitch into a severe outage. Readiness should reflect ability to serve specific requests; endpoints doing local token validation can be separated from endpoints needing the database.

### Keep Health Checks Lightweight

- Never perform real password logins every few seconds;
- Never mint tokens with real permissions just to probe;
- Never send OTPs or emails in synthetic health checks;
- Use dedicated probes, test accounts, and bounded resources;
- Check critical dependency readiness with short timeouts;
- Avoid health checks placing significant load on the identity provider.

### Canaries and Synthetic Transactions

Health endpoints may be green while login flows fail due to issuer config, redirect URIs, signing keys, or MFA. Run periodic synthetic transactions testing end-to-end flows with tightly scoped test identities, never real employee credentials.

## 8. Local JWT Validation vs. Opaque Token Introspection

This is a key architectural decision when the identity provider is temporarily unavailable.

### Local JWT Validation

Resource servers verify JWTs locally using previously obtained public keys:

- Signature;
- Issuer;
- Audience;
- Expiration and not-before;
- Algorithm allowlist;
- Scope/claims per profile;
- Token type and supplementary conditions.

If public keys are cached, resource servers can keep validating tokens while the token endpoint or identity API is down.

Advantages:

- No identity provider calls on every request;
- Low latency;
- Fewer runtime dependencies;
- Can keep serving during issuer outages.

Limitations:

- Hard to revoke instantaneously if verifiers only check JWTs locally;
- Issued tokens remain valid until `exp`;
- Policy/role updates may not take effect immediately;
- Uncached new keys prevent verifying newly signed tokens;
- Requires exact JWKS cache and key rotation management.

### Opaque Token + Introspection

Resource servers send tokens to the authorization server/introspection endpoint to obtain active status and metadata.

Advantages:

- Reflects centralized revocations/disabling;
- Tokens need not carry many embedded claims;
- Policies and statuses update near real-time.

Limitations:

- Introspection becomes a runtime dependency;
- Higher latency and load;
- Issuer outages may prevent APIs from making decisions;
- Caching introspection trades off availability against revocation freshness.

### Comparison

| Criterion | Local JWT | Opaque + Introspection |
| --- | --- | --- |
| Runtime dependency | Public key cache | Introspection service |
| Latency | Usually low | Extra network round trip |
| Revocation freshness | Limited if local-only | Can be near real-time |
| Issuer outage | Continues with valid cached keys/tokens | May be unable to verify on cache miss |
| Claim exposure | Claims reside inside token payload | Metadata returned via introspection |
| Cache strategy | JWKS and policy caches | Introspection result cache |

Neither option is universally superior. JWTs can serve some APIs while opaque tokens protect sensitive resources requiring rapid revocation.

## 9. JWKS, Discovery Metadata, and Key Caches

Resource servers typically need issuer metadata and public signing keys to verify tokens. Fetching JWKS on every request turns the identity provider into a hot dependency and spreads outages quickly.

### JWKS Caching

- Cache per trusted configured issuer;
- Use HTTPS and verify TLS;
- Respect cache headers within policy bounds;
- Store public keys by `kid` and allowed algorithm;
- Never trust arbitrary `jku`/`x5u` headers sent by tokens;
- Refresh when encountering an unknown `kid`, subject to rate limits;
- Keep a short negative cache for nonexistent `kid` values to prevent request floods;
- Monitor refresh failures, age, and key set versions.

### Unknown `kid`

Verifiers may perform a controlled JWKS refresh. If the key remains absent or the endpoint is unavailable, the token must be rejected or handled per defined policy; never skip signature verification.

### JWKS Outages and Stale Keys

If the cache holds trusted public keys and tokens remain valid, local validation can proceed. However, honoring stale cached keys means verifiers might miss key revocations or compromises. For key compromise, emergency denylists/forced refreshes or alternative key-status mechanisms are required; never keep stale keys indefinitely merely to preserve availability.

### Discovery Metadata

OIDC discovery documents contain endpoint and capability metadata. Cache metadata to avoid per-request discovery lookups, yet changes to issuers/endpoints must be rolled out and verified. Never extract an issuer URL from an untrusted token or request to auto-fetch discovery.

## 10. Session Stores and State Consistency

If sessions are stored server-side, every request may need to read the session store. A store outage can break user sessions even while the identity provider remains healthy.

### Options

- Replicated distributed key-value store;
- Database session table;
- Stateless signed/encrypted session cookies;
- Short-lived local cache paired with an authoritative store.

### Trade-offs

| Model | Advantages | Risks |
| --- | --- | --- |
| Server-side session | Centralized revocation and updates | Store is a runtime dependency |
| Stateless cookie/token | No per-request session store reads | Hard to reflect immediate revocations and permission changes |
| Local session cache | Lower latency and load | Stale state, cache invalidation, and consistency |

### Consistency

Not all state can be eventually consistent:

- One-time authorization codes must be consumed once;
- Password reset/recovery tokens must never be used concurrently twice;
- Session revocations must propagate within defined SLAs;
- MFA enrollment and recovery state must avoid rollbacks;
- Last-used timestamps or telemetry may tolerate eventual consistency.

Classify state by correctness requirements before selecting databases/caches. Never trade away one-time semantics for throughput without risk analysis.

## 11. Fail-Closed, Fail-Open, and Degraded Mode

When dependencies are unavailable, the system must decide whether to proceed, reject, or offer limited functionality. This is a per-operation and per-resource decision, never a single global flag for the entire identity service.

### Fail-Closed

Do not execute the action if required credentials or permissions cannot be verified.

Appropriate when:

- Signatures/tokens cannot be verified;
- No trusted public key exists for a new `kid`;
- Recovery or credential enrollment cannot be verified;
- Sensitive actions require the latest policy;
- Authorization dependency returns no decision and no approved cache applies.

### Degraded Mode

Continue a subset of independently verifiable functionality within clear policy limits.

Examples:

- Resource servers continue validating JWTs via trusted cached public keys;
- Existing sessions continue accessing low-risk features briefly;
- Allow reading public data requiring no identity;
- Pause new logins, recovery, factor changes, and privileged operations;
- Use last-known-good policies within a short TTL for an approved set of actions.

### Fail-Open

Should only be considered in very specific cases with explicit risk acceptance and tight resource/action limits. Inability to verify a credential does not mean the credential is valid. Never turn an outage into an excuse to grant access by default.

### Illustrative Decision Matrix

| Scenario | Suggested Safe Behavior |
| --- | --- |
| New login, credential database unavailable | Temporarily reject logins; return service unavailable |
| Signed JWT, trusted public key cached | Continue local validation if token/policy remains valid |
| JWT unknown `kid`, JWKS unavailable | Reject that token; never skip signature checks |
| Opaque token, introspection cache fresh | Use cache within approved TTL/policy |
| Opaque token, cache miss and introspection unavailable | Never assume token active; reject or return dependency unavailable |
| High-risk transfer, policy service unavailable | Fail-closed |
| Public content requiring no identity | Continue without authentication |
| Existing low-risk session, policy cache within TTL | Degraded mode allowed per approved policy |
| MFA enrollment/recovery, factor service unavailable | Do not complete credential changes |

Return 503 when the system cannot decide due to a dependency outage; never masquerade dependency faults as bad tokens (401) or denied permissions (403).

## 12. Caching and Stale Decisions

Caching improves availability and reduces load, yet extends the life of stale data.

### Cacheable Data Types

- JWKS/public keys;
- OIDC discovery metadata;
- Introspection results;
- Account status;
- Authorization policies/role mappings;
- Session metadata;
- Tenant configurations;
- Risk decisions in certain flows.

### Risk-Based TTLs

TTLs should reflect:

- Remaining token validity;
- Revocation SLA;
- Resource sensitivity;
- Cache invalidation capabilities;
- Frequency of policy changes;
- Consequences of acting on stale data.

An authorization decision for reading low-sensitivity info can tolerate a TTL differently than a funds transfer or MFA change. Never use one uniform TTL across all cache types.

### Cache Invalidation

Invalidation can use events, version/epoch, pub-sub, push notifications, or polling. Handle lost events, offline consumers, and out-of-order messages. Caches need a max age to expire naturally even if invalidation fails.

### Last-Known-Good

When using last-known-good, store timestamp, version, and policy scope. Once past TTL, stop accepting indefinitely. Every use of a degraded decision must be audited with dedicated metrics.

## 13. Timeouts, Retries, and Exponential Backoff

A slow dependency can be nearly as dangerous as a down dependency. If requests hang too long, threads, connection pools, and workers are tied up; concurrent requests can exhaust resources across the entire identity service.

### Per-Hop Timeouts

- Set connect timeouts and response/read timeouts;
- Set an overall deadline for the full authentication transaction;
- Internal timeouts must be smaller than the caller's deadline;
- Propagate remaining deadlines across service-to-service calls;
- Never let retries exceed the deadline;
- Separate timeouts for KMS, databases, introspection, MFA, and policy services.

Avoid one long uniform timeout for every dependency. KMS signing operations and database queries have different latency profiles; base timeouts on measured percentiles and end-to-end budgets.

### Controlled Retries

Retries suit only transient errors and operations with safe semantics. Never retry endlessly when:

- Credentials are wrong or permissions are lacking;
- Requests are malformed;
- Tokens have expired;
- One-time codes are already consumed;
- Non-idempotent requests may already have caused side effects.

### Exponential Backoff and Jitter

Clients can increase wait times between retries while adding jitter so clients do not retry in lockstep:

`````````
delay = min(max_delay, base_delay * 2^attempt)
wait = random_between(0, delay)
`````````

This is an illustrative formula. Cap retry counts, total elapsed time, and retry budgets. If the server returns `Retry-After`, respect it within the client's own deadline.

### Retry Storms

When an identity provider slows down, thousands of services may retry simultaneously. Retries pile load onto an already overloaded dependency, slowing recovery. Use exponential backoff, jitter, retry budgets, circuit breakers, and load shedding to prevent amplification.

## 14. Circuit Breakers, Bulkheads, and Load Shedding

Resilience patterns limit the blast radius of dependency failures.

### Circuit Breakers

A circuit breaker has three states:

- **Closed:** requests flow normally; failures/latency are tracked;
- **Open:** temporarily halts calling the dependency after thresholds are crossed;
- **Half-open:** sends bounded probes to check if the dependency recovered.

Never use one global circuit breaker for the entire identity service when dependencies behave differently. An introspection outage need not trip local JWT validation.

### Bulkheads

Bulkheads isolate resources per dependency or request class:

- Separate connection pools for databases and introspection;
- Separate thread/worker pools for MFA and notifications;
- Concurrency caps for KMS operations;
- Quotas per tenant/client;
- Separate login, token refresh, and administrative APIs.

If the MFA provider slows down, bulkheads stop it from starving workers serving token validation or session reads.

### Load Shedding

Near overload, systems can reject lower-priority or over-quota requests early to preserve capacity for critical requests.

Examples:

- Cap client bursts;
- Prioritize refreshes/validations within deadlines;
- Pause heavy reporting/admin queries;
- Limit automated login retries;
- Reject requests lacking sensible deadlines.

Never skip signature verification or authorization to boost throughput. Load shedding rejects requests deliberately; it never lowers authentication standards.

## 15. Capacity Planning and Protecting Dependencies

Identity services experience spiky load: start of workday, morning peaks, post-deployments, synchronized token expirations, or post-outage surges.

### Spike Sources

- Simultaneous token TTL expirations;
- Many clients refreshing concurrently;
- Mobile apps waking after an outage;
- Browser retries after 401/503;
- Multi-region JWKS cache misses;
- MFA push/SMS resends;
- Login attacks or credential stuffing;
- Service restarts wiping local caches;
- Failovers shifting all traffic into one region.

### Controls

- Jitter when refreshing tokens ahead of expiry;
- Staggered rollouts and cache warmups;
- Concurrency caps and queue depth limits;
- Rate limiting per client/tenant/subject;
- Quotas for JWKS refreshes and introspection;
- Bounded autoscaling so databases/KMS are not overwhelmed;
- Capacity reserves for failovers;
- Load tests simulating synchronized token expiry waves.

### Preventing JWKS Thundering Herds

When caches expire, many verifiers may fetch JWKS simultaneously. Use single-flight/coalesced refreshes, TTL jitter, and per-issuer caching. If refreshes fail, apply bounded stale-key policies; never let every incoming request trigger its own fetch.

## 16. Databases, KMS, and Clocks in Failure Handling

### Databases

Identity databases typically store accounts, credential metadata, recovery state, sessions, or refresh tokens. Ensure:

- Tested replication and backups;
- Bounded connection pools;
- Appropriate queries/indexes;
- Fenced failovers preventing split-primary writes;
- Strong consistency for one-time state and revocations;
- Restore procedures checking latest state;
- Replication lag monitoring.

If a database fails over to a lagging replica, consumed password reset tokens or revoked sessions could reappear. For one-time/revocation data, prevent state rollback; never auto-promote replicas without evaluating RPO and critical state.

### KMS/HSM

Signing key services can be critical dependencies for token issuance. Check:

- Key availability in backup regions;
- IAM policies for signer workloads;
- Quotas, concurrency, and latency;
- HSM cluster failover;
- Key version/alias mappings;
- Provider-compliant backup/recovery;
- Never export private keys merely to simplify failover.

If KMS is unavailable, verification can continue via public key caches, yet signing operations must never be faked or switched to unapproved keys.

### Clock Synchronization

Wrong clocks impact `exp`, `nbf`, `iat`, TOTP, certificate validity, assertion windows, and cache TTLs.

- Synchronize servers with trusted time sources;
- Monitor offsets and drift;
- Never accept wide clock skew to hide faults;
- Use monotonic clocks for durations/timeouts;
- Use UTC for audit timestamps;
- Handle leap/clock steps per platform;
- Alert when nodes exhibit large offset divergence.

Clock skew can cause one region to reject tokens another region accepts. Measure and alert before faults spread.

## 17. Regional Failover and Disaster Recovery

Regional disasters can knock out identity APIs, databases, key services, or network paths to dependencies. Disaster recovery must define which data must be restored, acceptable recovery times, and how trust is preserved without downgrades.

### RTO and RPO

- **RTO (Recovery Time Objective):** target maximum time to restore service;
- **RPO (Recovery Point Objective):** acceptable data/time loss window under recovery goals.

For example, losing a few minutes of telemetry may be tolerable; losing revocation state, one-time tokens, or account recovery state can create security vulnerabilities. Classify RPO per data domain rather than applying one figure across every table.

### Failover Plan

1. Detect regional failure via synthetic checks and dependency telemetry;
2. Identify the failure domain and remaining region capacity;
3. Prevent split-brain or unintended concurrent writes;
4. Shift traffic via global routing/load balancers;
5. Verify issuers, signing keys, JWKS, databases, and secret access;
6. Inspect session/revocation/one-time state;
7. Warm caches and ramp traffic gradually;
8. Monitor logins, token issuance, validation, and error rates;
9. Keep the failed region isolated until confirmed safe;
10. After recovery, reconcile state and fail back per plan.

### Failback

Never shift traffic back to the primary region automatically the moment health checks turn green. Verify replication, key state, revocation events, caches, and capacity. Failback is a production change that can trigger split-brain or cache stampedes if rushed.

### Drills

Rehearse DR plans for:

- Loss of an availability zone;
- Loss of the primary region;
- KMS/HSM unavailability;
- Database failover with replication lag;
- Unreachable JWKS endpoint;
- DNS or certificate issues;
- Secret manager outages;
- Restoring from backups.

## 18. Token and Session Continuity During Identity Provider Outages

An identity provider outage need not log out every signed-in user. Design around credential type and risk level.

### Existing JWTs

Resource servers can continue verifying JWTs via cached public keys if:

- Issuer/audience/algorithm match;
- Signature is valid;
- `exp`/`nbf` remain valid;
- The key remains trusted by policy;
- Authorization claims suffice for the action;
- The token does not appear on applicable denylists/revocation signals.

Without an immediate revocation channel, tokens may remain accepted until expiration. Token lifetimes, scopes, and risks must therefore be balanced.

### Opaque Tokens

When live introspection is required, outages may prevent resource servers from knowing whether tokens remain active. Cached introspection helps within TTL, though stale results can miss fresh revocations. For sensitive resources, fail closed once caches expire.

### Existing Sessions

Server-side sessions can continue if the session store remains available and policy allows. If the store fails, never promote unverified cookies to trusted sessions. Stateless session cookies require signatures/encryption and expiry; revocation depends on denylists/versions/TTLs.

### New Logins and Refreshes

During issuer outages:

- Pause new logins if credentials cannot be verified;
- Never issue tokens signed by unapproved keys;
- Handle refresh tokens per token endpoint availability;
- Never turn refresh failures into account lockouts;
- Never wipe local sessions merely because a dependency timed out;
- Allow clients to retry with backoff once service recovers.

## 19. Identity Service Outage Runbook

Runbooks must help operators separate infrastructure faults, key faults, configuration faults, and attacks.

### Triage

1. Identify which function is failing: login, token endpoint, validation, introspection, session, or authorization;
2. Scope the blast radius: tenant, client, region, route, and authentication method;
3. Check recent deployments, key rotations, and configuration changes;
4. Check DNS, TLS, clocks, databases, KMS, secret managers, and networking;
5. Compare synthetic checks against production traffic;
6. Inspect timeouts, connection pools, queue depths, retries, and circuit breakers;
7. Determine whether valid requests are falsely rejected or invalid requests are being accepted;
8. Activate pre-approved degraded modes if conditions warrant;
9. Communicate status and update ETAs when grounded in evidence.

### Recovery

- Restore dependencies in dependency-graph order;
- Avoid opening all circuit breakers simultaneously;
- Ramp traffic gradually;
- Warm JWKS/discovery/session caches deliberately;
- Verify token issuance and signatures;
- Verify revocation/one-time state;
- Monitor retry backlogs and token refresh storms;
- Close the incident only once synthetic transactions and production SLIs stabilize.

### Post-Incident

- Document timeline, impact, and customer effect;
- Identify root cause and contributing factors;
- Audit security decisions made during the degraded window;
- Inspect tokens/sessions issued or accepted during the outage;
- Revoke credentials if compromise is suspected;
- Update SLOs, runbooks, capacity, and test suites.

## 20. Threat Model and Acceptance Test Suite

### Threat Model

| Risk | How It Happens | Control |
| --- | --- | --- |
| **Single point of failure** | Single DB/KMS/DNS/provider halts all auth | Failure-domain mapping, redundancy, DR |
| **Retry storm** | Clients retry concurrently when issuer slows | Backoff, jitter, retry budgets, circuit breakers |
| **Thundering herd** | Cache expiry triggers all nodes to fetch JWKS | Single-flight, TTL jitter, bounded refresh |
| **Stale revocation** | Old cache keeps accepting revoked tokens | Risk-based TTLs, invalidation, denylists/short lifetimes |
| **Unknown `kid` bypass** | Verifier skips signature when key fails to load | Fail closed on unknown keys |
| **Split-brain** | Two regions concurrently write one-time/revoke state | Fencing, single-writer, or consistency protocols |
| **Replication rollback** | Stale replica resurrects revoked tokens/sessions | Data-class RPOs, reconciliation |
| **KMS outage** | Cannot sign new tokens | Multi-zone/region key availability, local verification |
| **Clock drift** | Nodes disagree on token acceptance/rejection | NTP monitoring, bounded skew |
| **Fail-open abuse** | Outage exploited to bypass auth | Bounded degraded policies, auditing, fail-closed high-risk |
| **Cache poisoning** | Metadata/JWKS from untrusted issuers | Issuer allowlists, HTTPS, no arbitrary `jku` |
| **Session store outage** | Session lookups fail | HA store, controlled degraded modes |
| **Refresh storm** | Tokens expire simultaneously | Refresh jitter, staggering, client retry budgets |
| **Regional overload** | Failover traffic exceeds capacity | Capacity reserves, gradual ramps, load shedding |
| **Health-check loop** | Dependency fault restarts all pods | Separate liveness/readiness, probe budgets |
| **Secret manager outage** | Workloads cannot fetch secrets | Bounded runtime caches, workload identities, DR |
| **Policy stale** | Old permissions remain accepted | Versioned policies, short TTLs for sensitive actions |
| **Revocation lag** | Tokens/sessions remain usable in other regions | Propagation SLIs, event reconciliation |

### Test Suite

| Case | How to Test | Expected Result |
| --- | --- | --- |
| Login healthy | Synthetic valid login | Completes within SLO |
| Invalid credential | Wrong password | Properly rejected, never miscounted as outage |
| Token issuance | Valid client requests token | Token issued and validated for exact issuer/audience |
| Local JWT validation | Disable token endpoint, keep JWKS cache | Valid unexpired tokens continue verifying per policy |
| Unknown `kid` | Token with unknown `kid` | Bounded JWKS refresh; never skips signature |
| JWKS outage | Block JWKS endpoint | Use trusted cached keys within TTL; unknown keys rejected |
| JWKS refresh flood | Send many unknown-`kid` tokens | Single-flight/rate limiting prevents request storm |
| Introspection healthy | Active opaque token | API receives valid result |
| Introspection outage | Block introspection past cache expiry | Fail-closed or approved degraded policy |
| Revoked opaque token | Revoke then call API | Rejected within SLA |
| Session store outage | Make session store unavailable | No fake sessions created; errors properly classified |
| Session cache stale | Revoke session while node holds cache | Revocation propagates within SLA |
| Database failover | Promote replica to primary | No rollback of one-time/revoke state beyond RPO |
| KMS outage | Block signing API | No tokens issued with unauthorized keys; cached validation continues if appropriate |
| KMS failover | Switch to backup region | Signing continues using approved keys |
| Clock skew | Skew node clocks | Alerts fire and bounded validation behavior holds |
| One-time code race | Two regions consume same code | At most one request succeeds |
| Active-active failover | Shut down one zone | Traffic shifts and SLIs remain within target |
| Active-passive failover | Shut down primary region | Backup region promotes within RTO |
| Split-brain | Simulate inter-region partition | No two uncoordinated writers |
| Retry storm | Inject dependency latency | Retry budgets/backoff cap load |
| Circuit breaker | Push dependency past failure threshold | Circuit opens and probes half-open within limits |
| Bulkhead | Slow down MFA provider | Token validation workers remain unstarved |
| Load shedding | Induce overload | Priority requests served; auth policies preserved |
| Refresh herd | Align tokens near expiry | Jitter/staggering spreads refreshes |
| Health probe | Make database temporarily unavailable | Liveness does not restart entire service |
| Recovery outage | Disable notification provider | Recovery does not complete without evidence |
| Degraded low-risk | Disable policy service for allowlisted actions | Only last-known-good within TTL and audited |
| Degraded high-risk | Disable policy service for sensitive actions | Fail-closed |
| Regional failback | Restore primary region | State reconciled before shifting traffic |
| Backup restore | Restore identity DB from backup | Check revocations, keys, and one-time state before opening traffic |
| SLO alert | Spike valid-login failures | Alert fires on SLI without misclassifying invalid credentials |
| Audit completeness | Run outage/degraded scenarios | Request ID, dependency reason, and decision mode recorded |

Testing must cover failure injection, load testing, multi-region scenarios, and security validation. A health endpoint returning 200 does not prove full availability across login/token/session flows.

## 21. Identity Service Availability Design Checklist

- **Service boundaries:** Are SLIs separated for login, token issuance, validation, introspection, sessions, and authorization?
- **SLOs:** Do availability/latency targets reflect valid requests and error budgets?
- **Dependency map:** Do databases, KMS, JWKS, MFA, policy, DNS, TLS, and clocks have owners and failure modes?
- **Failure domains:** Are replicas isolated across hosts/zones/regions and dependencies?
- **HA model:** Is active-active/active-passive chosen according to state semantics?
- **Health checks:** Are liveness, readiness, and synthetic transactions properly separated?
- **Token model:** Is local JWT vs. introspection selected around revocation freshness and outage behavior?
- **JWKS:** Are caching, unknown-`kid` refresh, stale keys, and key compromise covered by policy?
- **Sessions/state:** Do one-time codes, revocations, and recovery state have appropriate consistency?
- **Degraded mode:** Are fail-closed/last-known-good rules defined by action risk?
- **Retries:** Are timeouts, deadlines, backoff, jitter, and retry budgets configured?
- **Resilience:** Do circuit breakers, bulkheads, and load shedding preserve auth without bypasses?
- **Capacity:** Are reserves planned for token expiry herds, failovers, and cache warmups?
- **DR:** Are per-data-class RTO/RPO, runbooks, and failback defined?
- **Clocks:** Are time sync, drift monitoring, and bounded skew in place?
- **Observability:** Are SLIs, dependency latencies, cache age, revocation propagation, and degraded decisions tracked?
- **Incident response:** Are triage, recovery, auditing, and post-incident reviews established?
- **Testing:** Are zone/region/KMS/DB/JWKS outages, retry storms, and split-brain rehearsed?

### Self-Check Questions

1. Why does login availability differ from token validation availability?
2. During an identity provider outage, why can resource servers still validate signed JWTs?
3. What are the trade-offs between local JWT validation and opaque token introspection?
4. Stale JWKS caches improve availability, yet what risks do they introduce?
5. Why must tokens with an unknown `kid` never be accepted when JWKS is unavailable?
6. When should last-known-good policies be used versus failing closed?
7. Why do session revocations and one-time tokens require stronger consistency than telemetry?
8. How do retry storms and thundering herds differ?
9. How do liveness and readiness probes differ in purpose?
10. How does the RPO of revocation state differ from the RPO of metrics?
11. Why should failback never trigger automatically merely because primary region health checks turn green?
12. How do you prove a system recovers without lowering authentication standards?

## Conclusion

**Identity service availability must be designed per flow and per security decision, not merely by replica counts or HTTP endpoint status.** Dependency maps, failure-domain isolation, SLOs/SLIs, HA, caching, and disaster recovery enable systems to keep serving operations that can be safely verified. Local JWT validation can maintain operations during issuer outages when cached public keys remain trusted; introspection and session stores require dedicated policies for cache misses and revocation freshness. When dependencies fail, degraded modes apply only to risk-assessed actions, while credential verification and sensitive operations must fail closed when evidence is insufficient. Timeouts, retry budgets, jitter, circuit breakers, bulkheads, capacity reserves, and failover drills prevent a slow dependency from escalating into a full outage. Only when SLIs reflect valid flows, revocation/one-time state retains proper semantics, and runbooks are rehearsed can an identity service be both available and trustworthy.
