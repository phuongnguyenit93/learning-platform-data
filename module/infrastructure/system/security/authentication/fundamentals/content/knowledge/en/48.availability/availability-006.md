# Dependency Outage

A **dependency outage** is a condition in which a service that an authentication flow depends on fails to deliver its committed functionality, latency, or availability. The failure may occur in the identity provider, account store, session store, MFA provider, token endpoint, KMS/HSM, DNS, network, email/SMS delivery systems, or internal services themselves. When a dependency goes down, users may fail to sign in, refresh tokens, complete MFA, recover accounts, or terminate sessions as expected.

Authentication availability is not just keeping the login page up. The system must preserve trust boundaries when a component fails: never grant unauthorized access for UX convenience, never lose the ability to revoke credentials, never trigger retry storms, and never let a localized failure cascade into a system-wide outage. Every flow needs explicit policies for timeouts, retries, fallbacks, caching, fail-open/fail-closed behavior, and recovery.

This lesson belongs to the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. The module helps learners understand identity authentication from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery, while modeling trust boundaries, preventing phishing, replay, and login abuse, and designing secure authentication flows. Within the **Availability** chapter, this lesson focuses on dependency outages and keeping authentication flows secure when dependent services fail.

## 1. Learning Objectives

After this lesson, learners can:

1. Draw dependency graphs for login, MFA, token issuance, token refresh, session validation, and account recovery.
2. Distinguish authentication dependency failures from application or resource API failures.
3. Identify critical, optional, synchronous, and asynchronous dependencies per flow.
4. Configure appropriate timeouts, retries, exponential backoff, jitter, circuit breakers, and bulkheads.
5. Decide when to use caching, offline verification, or degraded mode without crossing security boundaries.
6. Distinguish fail-closed, fail-open, and graceful degradation by action type.
7. Design fallbacks for MFA, identity providers, token endpoints, session stores, and KMS/HSM.
8. Define SLIs/SLOs, error budgets, RTOs, RPOs, and dependency availability targets.
9. Build incident response, failover, recovery, and post-outage reconciliation.
10. Test dependency failures, retry storms, stale caches, split-brain, key rotation, and service recovery.

## 2. What Is a Dependency Outage in Authentication?

An authentication flow typically traverses multiple components. Each component may appear healthy individually while the end-to-end flow fails if a critical dependency stops responding.

For example, a password-and-MFA login may require:
- Web/mobile client and DNS to locate the right endpoint.
- API gateway or load balancer to accept requests.
- Identity service to orchestrate authentication.
- Account database or credential store to look up password verifiers.
- Password hashing service/runtime to verify passwords.
- MFA provider or TOTP verification service.
- Session store to create sessions.
- KMS/HSM to use encryption/signing keys.
- Event pipeline to record critical audit events.
- Email/SMS/push provider if the flow sends challenges or notifications.

If a dependency is unavailable, the system must know which flows are impacted and which actions can safely continue.

### 2.1. Not All Dependencies Share the Same Criticality

| Dependency | Commonly Dependent Flows | Outage Impact |
| --- | --- | --- |
| Identity provider / federation | SSO, external login | New logins through that provider cannot complete. |
| Account/credential database | Password verification, account state | Credentials or account status cannot be verified. |
| MFA service/provider | OTP, push, SMS, challenges | Users cannot complete the corresponding factor. |
| Token endpoint | Authorization code exchange, refresh | Cannot issue or refresh tokens. |
| JWKS/metadata endpoint | JWT signature verification, OIDC discovery | Valid cached keys may verify; new keys may be unusable. |
| Session store | Create, read, revoke sessions | Current sessions may be unverifiable or new ones uncreatable. |
| KMS/HSM | Decrypt secrets, sign tokens/assertions | Cryptographic operations requiring keys fail. |
| DNS/network/TLS | Connectivity to dependencies | Multiple dependencies may lose connectivity simultaneously. |
| Email/SMS provider | Recovery, notifications, OTP delivery | Certain flows stall or fail to complete. |
| Audit/event pipeline | Auditing, detection, investigation | Evidence may be lost unless durably buffered. |
| Time service | Token expiry, TOTP, certificate validity | Clock skew causes mis-validation or inconsistent decisions. |

A dependency may be critical for one action and optional for another. For example, an email provider is unnecessary for normal passkey logins, yet essential for an email-link recovery flow. Never assign a single criticality label across the entire system; assess per use case.

### 2.2. Dependency Graph

Diagram illustrating dependencies across login and related flows:

~~~mermaid
flowchart TD
    C[Web / Mobile Client] --> DNS[DNS + Network + TLS]
    DNS --> GW[API Gateway]
    GW --> ID[Identity Service]
    ID --> DB[(Account + Credential Store)]
    ID --> MFA[MFA Provider]
    ID --> SESS[(Session Store)]
    ID --> KMS[KMS / HSM]
    ID --> IDP[External Identity Provider]
    ID --> EVT[Durable Audit Buffer]
    ID --> TOK[Token Service]
    TOK --> JWKS[Signing Key / JWKS]
    TOK --> API[Resource API]
    REC[Account Recovery] --> EMAIL[Email / SMS Provider]
    REC --> DB
    REC --> MFA
    SESS --> EVT
    TOK --> EVT
~~~

This diagram does not imply every login calls every dependency. A local passkey login may not need an external IdP; a JWT resource server may verify signatures via JWKS caches without calling the token endpoint. Draw graphs for actual flows, mark synchronous versus asynchronous edges, and identify the critical path.

### 2.3. Synchronous vs. Asynchronous Dependencies

- **Synchronous:** the request must wait for the dependency result before proceeding, such as password verifier lookups or MFA verification.
- **Asynchronous:** the system writes an event to a durable queue for later processing, such as analytics or certain notifications.
- **Conditionally synchronous:** needed only when triggered by policy/flow, such as step-up MFA or external federation.
- **Background reconciliation:** post-incident state processing, such as reconciling events, refreshing caches, or retrying notifications.

Pushing an operation onto a queue does not automatically make it optional. If an audit record is mandatory before a privileged action, the system must confirm a durable write before commit or use a reliable transaction/outbox mechanism.

## 3. Failure Modes and Blast Radius

Dependency outages take more forms than a completely dead server:

- **Unavailable:** connection refused, DNS failure, no healthy instances.
- **Slow / degraded:** high latency, timeouts, queue backlogs, or reduced throughput.
- **Partial failure:** a single region, tenant, account shard, or endpoint fails.
- **Incorrect response:** corrupt data, stale key metadata, inconsistent status, or malformed responses.
- **Overloaded:** the dependency is alive but cannot handle current load.
- **Network partition:** components cannot reach one another even though each side remains running.
- **Credential/configuration failure:** expired or mismatched client secrets, certificates, trust bundles, or permissions.
- **Capacity exhaustion:** depleted connection pools, thread pools, file descriptors, database connections, or quotas.
- **Dependency chain failure:** a failure in one service causes multiple upstream services to time out together.

A brief MFA outage can cause login failures; if clients retry aggressively, load rises further and slows recovery. A DNS failure can affect the IdP, KMS, and event broker simultaneously, leading operators to mistake a single root cause for multiple independent failures.

### 3.1. Failure Mode Matrix

| Failure Mode | Symptoms | Primary Risk |
| --- | --- | --- |
| Rising timeouts | p95/p99 latency spikes, pending requests | Threads/connections held; cascading retries. |
| DNS resolution failure | NXDOMAIN, SERVFAIL, resolver timeouts | Many dependencies lose connectivity together. |
| KMS unavailable | Sign/decrypt operations fail | Cannot sign tokens or decrypt shared secrets. |
| Session store partition | Some nodes cannot read sessions | Inconsistent logins, logouts, and revocations. |
| IdP outage | OIDC callbacks/token exchanges fail | SSO logins disrupted. |
| MFA delivery outage | Challenges fail to reach users | Users cannot complete factors. |
| Token endpoint outage | Refresh requests fail | Apps holding unexpired access tokens can still operate briefly. |
| JWKS rotation mismatch | Unknown key IDs or stale key caches | New tokens fail verification; untrusted tokens must still be rejected. |
| Audit queue full | Events cannot persist durably | Lost audit evidence or backpressure. |
| Clock skew | TOTP/token/certificate validity diverges | False rejections or skewed expiry enforcement. |

### 3.2. Blast Radius

Assess outages across:
- Number of affected users, tenants, regions, and clients.
- Which flows fail: new logins, refreshes, API access, logouts, recovery, or admin actions.
- Which privileges and data may be impacted.
- Whether dependencies are shared across multiple services.
- Which fallbacks are active and how long data may remain stale.
- Whether failures could spread to other systems via retries or failover.

Never conclude "authentication is down" from a single login endpoint. Measure login, token refresh, session validation, logout, MFA enrollment, and account recovery separately.

## 4. Classifying Dependencies on the Critical Path

For each use case, list required dependencies and conditions for continuing safely.

Examples:

| Use Case | Critical Dependencies | How Can It Degrade Safely? |
| --- | --- | --- |
| Password login | Account store, password verifier, policy engine, session/token issuer | Use caches only if freshness and revocation policies allow; never skip password verification. |
| Passkey login | WebAuthn verifier, credential store, challenge/state store, session issuer | Cannot skip challenge/origin/signature checks; may fall back to another registered factor. |
| MFA login | Factor verifier or provider, transaction state | Fall back only to a verified, policy-permitted alternative factor. |
| SSO login | Trusted IdP, callback validation, token exchange | Use another configured IdP or local credentials if the account supports them. |
| API access with JWT | Signature verification keys, issuer/audience/time checks, authorization data | Use valid JWKS caches; never skip signature/claim validation. |
| API access with opaque token | Introspection endpoint or token status cache | Short-lived cache per policy; deny if freshness is insufficient. |
| Refresh token | Authorization server/token endpoint, client binding | Keep unexpired access tokens; wait for safe retry or require re-login. |
| Logout/revocation | Session/token store and issuer revocation endpoint | Block local session immediately; remote revoke may stay pending and retry. |
| Account recovery | Recovery service, account store, verified delivery/factor | May let users initiate requests, but never complete without verification. |
| Admin credential change | Identity store, MFA/step-up, durable audit | Typically fail-closed if actor cannot be verified or mandatory audit cannot persist. |

Criticality is not merely "is it needed for the request to succeed?" Also ask: if the dependency disappears, can execution continue while preserving authentication assurance, authorization, and revocation semantics?

## 5. Fail-Closed, Fail-Open, and Graceful Degradation

### 5.1. Fail-Closed

When a required security condition cannot be verified, the system denies the action. Examples:
- Cannot verify password or passkey assertion.
- Cannot verify mandatory MFA.
- Cannot verify token signature.
- Cannot determine whether an account is disabled or credentials are revoked for a sensitive action.
- Cannot authenticate an administrator before changing a recovery factor.
- Cannot write mandatory audits for a privileged action if policy requires durable audit prior to commit.

Fail-closed may reduce availability, yet prevents dependency errors from turning into unintended access grants.

### 5.2. Fail-Open

The system proceeds even when a security dependency fails to respond. This may be acceptable for non-sensitive functions or secondary signals, but is dangerous for credential verification, mandatory MFA, authorization, or revocation.

Examples of unsafe fail-open behavior:
- MFA provider times out, so MFA is automatically skipped.
- KMS cannot sign tokens, so a hardcoded default key is used.
- Session store is unreadable, so all sessions are assumed active.
- Introspection times out, so opaque tokens are assumed active.
- Recovery email cannot be sent, so recovery proof is skipped.

If fail-open is ever considered, prove the action remains protected by an independent mechanism with equivalent assurance, narrow scope, short duration, and auditing.

### 5.3. Graceful Degradation

Graceful degradation preserves safe functionality when a dependency fails. Examples:
- If an external IdP fails, still allow logins with registered local passkeys/passwords if policy permits.
- If the token endpoint fails briefly, apps continue using already-issued unexpired access tokens without extending expiry.
- If the JWKS endpoint is unreachable, resource servers use cached keys within the defined freshness window.
- If one MFA channel is unavailable, permit another enrolled, policy-approved factor.
- If email notifications slow down, record audit events and queue notifications for retry without skipping recovery proofs.
- If the analytics pipeline fails, buffer or drop non-essential telemetry; privileged audits must still follow durability policy.

Graceful degradation requires explicit bounds: user classes, actions, duration, assurance, and permitted data. Never turn temporary modes into permanent policies.

### 5.4. Decision Matrix

| Action | Security Dependency Unavailable | Typical Appropriate Decision |
| --- | --- | --- |
| Password login when credential store fails | Cannot verify password | Fail-closed. |
| Login requiring MFA when primary provider fails | Cannot verify factor | Use enrolled alternative factor or deny. |
| API with verified unexpired JWT | Signature/claims still verifiable via valid cached key | Continue per cache policy and current authorization. |
| API with opaque token, introspection down | Unknown whether token is active or revoked | Very short cache if policy allows; otherwise fail-closed. |
| Refresh token endpoint down | Cannot issue new tokens | Keep unexpired access tokens; do not extend expiry. |
| Local logout when remote revoke fails | Cannot reach issuer | Block local session, record pending revoke, and retry safely. |
| Password reset/recovery proof unverifiable | Cannot prove account ownership | Fail-closed on completion. |
| Analytics pipeline down | Non-essential telemetry | Degrade or buffer. |
| Admin modifies MFA/recovery factor, audit store down | Mandatory audit unguaranteed | Usually fail-closed or require controlled break-glass procedure. |

## 6. Timeouts, Retries, and Exponential Backoff

Timeouts must be shorter than the total time budget a request may occupy on the critical path. If a login request has a 3-second budget, individual dependencies cannot have 5-second timeouts and still finish in 3 seconds.

### 6.1. Timeout Budgets

Specify:
- End-to-end request deadline.
- Connect timeout.
- Read/response timeout.
- Queue wait timeout.
- Remaining time for subsequent steps.
- Maximum retry count.

Propagate deadlines/cancellations to dependencies so already-timed-out requests stop holding connections or executing wasted work. Never use infinite timeouts on authentication requests.

### 6.2. Controlled Retries

Retries fit transient faults such as connection resets or `503`, subject to idempotency:
- Never retry local password hashing as a workaround for a database outage.
- Never blind-retry refresh tokens when rotation may already have committed server-side.
- Never retry recovery completion or credential changes if the request might have committed and lost its response, unless idempotency keys/transaction semantics exist.
- Never infinitely retry `401`/`403` or credential/configuration errors.
- Respect `Retry-After` if returned by the dependency.

### 6.3. Exponential Backoff and Jitter

Illustrative strategy:

~~~text
for attempt in 1..maxAttempts:
    result = callDependency(timeout = remainingDeadline)

    if result is success:
        return result

    if result is nonRetryable:
        failImmediately

    delay = min(maxDelay, baseDelay * 2^(attempt - 1))
    delay = randomBetween(0, delay)  // full jitter

    if now + delay >= requestDeadline:
        stopRetrying

    wait(delay)

return dependencyUnavailable
~~~

Backoff reduces retry frequency; jitter prevents clients from retrying simultaneously once a dependency recovers. Enforce overall retry budgets and cap retries across all layers. If the gateway, service, and SDK each retry three times, one request can trigger far more downstream calls than intended.

### 6.4. Retry Storms

Retry storms happen when many clients retry an overloaded dependency simultaneously, amplifying load and prolonging the outage. Countermeasures:
- Exponential backoff + jitter.
- Per-service/client retry budgets.
- Circuit breakers.
- Rate limiting and load shedding.
- Separate bulkheads/connection pools.
- Reduced fan-out on the request critical path.
- Never retrying non-recoverable errors.

## 7. Circuit Breakers, Bulkheads, and Load Shedding

### 7.1. Circuit Breakers

Circuit breakers stop repeatedly calling a failing dependency:
- **Closed:** requests pass through; failures/latency are tracked.
- **Open:** halt calls to the dependency and fail fast or apply a defined fallback.
- **Half-open:** permit limited probes to test whether the dependency has recovered.

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Failure threshold reached
    Open --> HalfOpen: Cooldown elapsed
    HalfOpen --> Closed: Probe succeeds
    HalfOpen --> Open: Probe fails
~~~

A circuit breaker is not a cache and does not invent fallbacks. When open, callers must execute a designed behavior: use valid cached data, fail over to another trusted provider, or return a controlled error. Never switch to bypassing authentication.

### 7.2. Bulkheads

Bulkheads isolate resources so one failing dependency does not exhaust all threads, connections, or workers:
- Dedicated connection pools for IdP, KMS, session store, and notifications.
- Bounded concurrent requests to MFA providers.
- Dedicated queues for email/SMS instead of sharing workers with login.
- Limits on background recovery tasks.
- Separate critical authentication paths from analytics/telemetry.

If an SMS provider hangs, SMS workers must not exhaust threads serving password verification.

### 7.3. Load Shedding

Under overload, systems can reject lower-priority requests early to protect core functionality:
- Rate limit login attempts by account/client/source/risk.
- Prioritize session validation or critical token operations per policy.
- Defer non-essential analytics and notifications.
- Return `429`/`503` with an appropriate `Retry-After`.
- Never scale resources unboundedly or keep accepting requests the service cannot handle.

Load shedding must be fair and not create bypasses for attackers. Never use a single IP as the sole criterion because of NATs/VPNs and botnets.

## 8. Caching and Offline Verification

Caching increases availability but introduces stale-data risk. Specify which data is cached, freshness windows, invalidation, provenance, and expiration behavior.

### 8.1. JWKS and JWT Verification

Resource servers can verify JWT access tokens offline with cached public keys. If the JWKS endpoint temporarily fails:
- Use cached keys fetched from a trusted issuer within the freshness window.
- Validate signature, issuer, audience, expiry, not-before, and token profile as usual.
- Accept only known key IDs and permitted algorithms.
- Never accept tokens merely because JWKS fetch failed.
- If a token uses a new uncached key, safe verification is impossible; return a temporary error or attempt a policy-bounded JWKS refresh.
- Once caches exceed `max-stale`, fail closed for resources/actions needing guaranteed trust freshness.

JWKS caches must handle key rotation. Too-short caches increase real-time IdP dependence; too-long caches delay recognition of revoked/rotated keys. Define TTL, `max-stale`, refresh-ahead, and unknown `kid` behavior.

### 8.2. Introspection and Opaque Tokens

Opaque access tokens usually require introspection or centralized state. During an introspection outage:
- Cache `active`/`inactive` results briefly per risk.
- Never convert timeouts into `active`.
- Cached `inactive` results may continue denying safely for a short window.
- Cached `active` results must have TTLs aligned with the revocation SLA.
- For sensitive APIs, fail closed when the latest state cannot be verified.

### 8.3. Account and Authorization Caches

Caching account status, roles, or memberships can let disabled accounts keep access or revoked permissions linger. Requirements:
- Shorter TTLs for sensitive privileges.
- Versions/epochs to invalidate caches.
- Event-driven invalidation with retries and reconciliation.
- Online re-checks for privileged actions.
- Never rely on stale account state indefinitely.

### 8.4. Caches Are Not the Source of Truth

A cache is a time-bounded copy. When cache and source of truth diverge, define which wins and for how long. Document `max-stale`, consistency models, and handling when freshness cannot be verified.

## 9. Availability per Authentication Dependency

### 9.1. External Identity Providers

When an external IdP suffers an outage:
- Do not initiate new logins via the broken provider if callbacks/tokens cannot be verified.
- Use local passkeys/passwords or a backup IdP only when pre-registered, securely linked, and permitted by policy.
- Cache discovery metadata/JWKS per standards and freshness policies; never use arbitrary client-supplied endpoints.
- Enforce transaction `state`/`nonce` lifetimes; never replay callbacks after outages.
- Never auto-create local accounts just because the provider errored.
- Clearly communicate disruption status and offer appropriate support channels.

Backup IdPs must be designed upfront: subject mapping, account linking, assurance, MFA policies, issuer trust, and account recovery. Never switch automatically to another IdP merely because it answers faster.

### 9.2. Account Databases and Credential Stores

If the credential database is unavailable:
- Passwords or account status cannot be reliably verified.
- Never use stale password hash caches as proof an account remains active unless policy permits.
- Fail over to synchronous/controlled replicas if consistency and freshness are guaranteed.
- Cap retries and connection pools to avoid overloading the database.
- Never allow login via a default account or bypass credential verification.

If the database is read-only yet readable consistently, some read-only flows may proceed; password changes, factor enrollments, recovery, and revocations may have to pause.

### 9.3. MFA Providers

If push/SMS providers fail:
- Allow enrolled TOTP/passkeys/security keys if policy accepts them.
- Never silently skip MFA.
- Never send unbounded new challenges.
- Enforce rate limits, resend cooldowns, and status messages.
- If the only factor is unavailable, halt the flow and route to verified account recovery.
- Never drop to weaker email links simply because the email provider is up, unless assurance policy permits.

Separate delivery provider outages from verifiers. For example, an SMS gateway outage does not break TOTP verifiers; local passkeys can remain functional.

### 9.4. Token Endpoints and Refresh Tokens

If the token endpoint suffers an outage:
- Unexpired access tokens may continue being used per audience/scope and resource server policy.
- Never extend `exp` or tamper with claims on the client.
- Never send refresh tokens to resource servers.
- Use backoff/jitter and single-flight to avoid concurrent refresh calls.
- Handle ambiguous timeouts per issuer contract, especially with refresh token rotation.
- Once access tokens expire, prompt retry later or re-login if safe refresh is impossible.

### 9.5. Session Stores

If the session store fails:
- Never assume an unfound session is active.
- Never fabricate sessions or fall back to default session IDs.
- Fail over to replicas/quorums per consistency policy.
- If session validation cannot complete, reject requests requiring authentication.
- On logout, block local sessions and record pending revocations if remote stores/IdPs are unreachable.
- When the store recovers, reconcile revocations, expiries, and rotations so old sessions are not resurrected.

### 9.6. KMS/HSM

If KMS/HSM fails:
- Never use hardcoded fallback keys or untrusted keys.
- Stop operations requiring decrypt/sign if no valid key operation exists.
- JWT verification may continue using cached public keys; minting new tokens may remain unavailable.
- Caching public keys differs from caching private keys; never export private signing keys just to boost availability.
- Use multi-region KMS/HSM or key replicas by design, with policy and auditing.
- Monitor quotas, throttling, latency, and certificate/key expiries.

### 9.7. Email/SMS and Account Recovery

If email/SMS providers suffer an outage:
- Allow initiating recovery requests with neutral messages if policy permits.
- Never mark recovery complete before proofs are verified.
- Queue notifications with TTLs, retry budgets, and idempotency.
- Offer alternative registered recovery factors of equivalent assurance.
- Never fall back to support overrides without independent verification.
- Monitor queue backlogs and alert when delivery is delayed.

### 9.8. Audit/Event Pipelines

If event pipelines are unavailable:
- Buffer events to a durable local store/outbox where possible.
- Separate events required before commit from deferrable telemetry.
- Never make the login path depend on SIEM analytics if events already persist durably in an audit buffer.
- For high-risk admin actions, factor resets, or recovery changes, enforce durable audits per policy before commit.
- Upon recovery, replay and deduplicate; document coverage gaps if any events were lost.

## 10. Controlled Degraded Mode

Degraded mode is a pre-designed operating state for dependency failures. Each mode requires:
- Triggers and activation conditions.
- Which dependency is failing.
- Applicable users/clients/tenants/actions.
- Alternative mechanisms and equivalent assurance.
- Maximum duration and auto-exit conditions.
- Audit events for activation/deactivation.
- An owner authorized to approve.
- Metrics tracking affected users and actions.

Examples:
- External IdP A outage: allow local passkey login for already-linked accounts under confirmed policy.
- Push provider outage: permit enrolled TOTP or security keys; never skip MFA.
- Token endpoint outage: continue API requests only with unexpired access tokens.
- Notification provider outage: queue notifications; never skip recovery proofs.
- Analytics outage: disable dashboard enrichment; keep durable audit events.

Never run degraded modes indefinitely. Set expiries/leases and require re-evaluation. Upon dependency recovery, return to normal mode and reconcile all state produced during degraded mode.

## 11. Circuit Breakers and Fallbacks Must Not Create Bypasses

Fallbacks must be evaluated for assurance and authorization. Examples:
- Passkeys can be a strong fallback if pre-enrolled and RP ID/origin/challenge checks remain intact.
- TOTP can serve as a fallback if enrolled and accepted by policy, though it is not equivalent to all levels of phishing resistance.
- Email recovery links are generally not equivalent to strong MFA.
- SMS OTP carries SIM-swap risks and should not automatically replace phishing-resistant factors.
- Admin break-glass accounts require separate protections, approvals, expiries, MFA, and independent auditing.

A fallback is valid only if designed, registered, tested, and policy-approved prior to the outage. Never invent new authentication methods during an incident without risk assessment.

## 12. Multi-Region, Failover, and Consistency

Multi-region deployments improve availability yet introduce consistency challenges:
- Session stores may replicate asynchronously; a revocation in region A may lag reaching region B.
- Token family state may suffer concurrent writes across regions.
- KMS key replicas require identical trust policies and auditing.
- DNS failover may route clients to a region holding stale state.
- IdP callbacks/redirect URIs must be registered for failover endpoints.
- Clock skew across regions affects expiry, TOTP, and certificate validation.

### 12.1. Active-Active vs. Active-Passive

| Model | Advantages | Risks / Costs |
| --- | --- | --- |
| Active-active | Serves multiple regions, better single-region fault tolerance | Conflicts, replication lag, complex token/session consistency. |
| Active-passive | Clearer write ownership, easier control of certain state | Longer failover possible; standby must stay updated and tested. |
| Regional isolation | Limits blast radius by tenant/region | Mobile/roaming users need explicit routing/session strategies. |

Do not pick active-active merely for "HA." Refresh token rotation, recovery code consumption, and session revocation require atomicity or consistency guarantees so tokens cannot be used twice across regions.

### 12.2. Revocation Consistency

For session/token revocation:
- Define maximum revocation propagation delay.
- Use versions/epochs or reconcilable revocation events.
- Define how long a failover region may accept stale state.
- Admin/high-risk APIs may require online checks or fail closed when state is not fresh.
- After failover, reconcile revocations/rotations before taking full traffic.

Availability does not mean accepting revoked credentials indefinitely.

## 13. SLOs, SLIs, Error Budgets, RTOs, and RPOs

### 13.1. SLIs/SLOs

Do not apply one SLO across all authentication flows. Measure separately:
- Login success availability, excluding user-entered bad credentials.
- MFA challenge/verification availability by factor.
- Token endpoint success rate and latency.
- Session validation availability.
- Logout/revocation propagation latency.
- Account recovery completion availability.
- Audit event durability/ingestion latency.

An SLI must define numerator, denominator, exclusions, measurement window, and source. For instance, login availability should not count wrong passwords as outages, whereas credential database timeouts must count as dependency failures.

### 13.2. Error Budgets

Error budgets represent allowable failures within an SLO window. When a budget burns rapidly:
- Restrict releases touching the auth critical path.
- Prioritize reliability engineering.
- Reduce retry amplification and fan-out.
- Defer non-essential features.
- Review dependency providers and capacity.

Never use error budgets to justify skipping security checks. Availability SLOs and security policies are dual constraints that must both be satisfied.

### 13.3. RTO and RPO

- **RTO (Recovery Time Objective):** target time to restore service after an outage.
- **RPO (Recovery Point Objective):** maximum data loss measured in time acceptable during recovery.

For authentication, RPO is especially critical for:
- Password/credential changes.
- Factor enrollment/removal.
- Session/token revocation.
- Recovery code consumption.
- Refresh token rotation lineage.
- Audit records of privileged actions.

If restoring a database from an old snapshot resurrects revoked refresh tokens or used recovery codes, the system can reopen access. Use revocation ledgers or authoritative reconciliation after restores.

## 14. Monitoring and Alerting for Dependency Outages

Track both dependencies and their impact on authentication flows:
- Availability, p50/p95/p99 latency, and error rates per dependency.
- Connection pools, thread pools, queue depth, retry counts, and circuit breaker states.
- DNS resolution, TLS handshakes, certificate expiries, and clock drift.
- KMS/HSM quotas, throttling, sign/decrypt latency.
- IdP/JWKS/token endpoint failures and key cache age.
- MFA delivery delays, challenge failures, and resend counts.
- Session store read/write/revoke errors and replication lag.
- Refresh successes, `invalid_grant`, reuse detections, and token endpoint timeouts.
- Audit event drops, queue backlogs, and end-to-end durability.
- Fraction of affected logins/recoveries by region, client, tenant, and auth method.

Alerts should reflect actionable impact. For example, "MFA SMS provider latency elevated" is more useful than "login success dropped" when pinpointing the dependency. Alerts need owners, severities, runbooks, and clearing criteria. Avoid per-request alerts; aggregate by service, region, and time window.

## 15. Incident Response for Dependency Outages

A typical response workflow:

1. **Detect:** confirm SLIs/alerts and error scope.
2. **Triage:** identify affected dependencies, flows, regions, tenants, and user impact.
3. **Contain:** curb retries, open circuit breakers, shed load, or isolate failing dependencies.
4. **Choose mode:** apply pre-approved degraded mode without dropping security checks.
5. **Communicate:** report accurate scope, status, and guidance to users/operators.
6. **Recover:** fail over or restore the dependency per runbook.
7. **Reconcile:** reconcile token rotations, session revocations, recovery state, event buffers, and ambiguous transactions.
8. **Validate:** verify login, MFA, tokens, sessions, logout, recovery, and audits.
9. **Close:** exit degraded mode, close breakers safely, update status pages, and save timelines.
10. **Learn:** post-incident review, root cause, contributing factors, and action items.

### 15.1. Do Not Make Things Worse

During an incident:
- Do not raise retry counts just to "try harder."
- Do not disable MFA or signature validation to restore logins.
- Do not manually swap signing keys without understanding key trust/rotation.
- Do not fail over to database replicas that may lack revocation state without assessment.
- Do not purge queues/dead-letters before preserving evidence.
- Do not report remote logout/revoke succeeded if only local state was cleared.
- Do not turn off audits for privileged actions without an approved substitute.

### 15.2. Post-Outage Recovery

Once dependencies return:
- Ramp traffic gradually, watching error rates and saturation.
- Confirm circuit breakers transition properly through half-open/closed.
- Drain queues at bounded rates to avoid traffic spikes.
- Replay and deduplicate events.
- Reconcile token/session/recovery state against sources of truth.
- Refresh caches safely and verify key rotations.
- Confirm pending retries do not trigger duplicate side effects.
- Exit degraded mode and emit an audit event for the state transition.
- Check users/accounts temporarily locked or requiring re-authentication.

## 16. Practice Exercise: Dependency Outage at StudyHub

**Context:** StudyHub operates web and mobile apps, an Identity Service, Account DB, Session Store, Token Service, MFA Service, External IdP, KMS/HSM, and an Audit Pipeline. JWT access tokens live for 10 minutes; refresh token rotation is enabled. Certain admin accounts mandate MFA. The Course API verifies JWTs with a JWKS cache; certain admin APIs use introspection to check live token/session status.

In a simulated incident:
- The External IdP is slow and intermittently timing out.
- The MFA push provider fails to deliver challenges on time.
- The token endpoint sees elevated 5xx errors.
- The Session Store experiences replication lag between two regions.
- Audit pipeline backlogs are growing.
- KMS/HSM remains operational but exhibits high latency.

### 16.1. Design Tasks

Determine:
1. Which dependencies sit on the critical path of each login flow.
2. Whether local passkey users are impacted by the External IdP.
3. Whether users with unexpired access tokens can keep calling the Course API.
4. How the Course API using JWKS caches handles an unresponsive JWKS endpoint.
5. How admin APIs using introspection behave when the Token Service times out.
6. Which alternative MFA factors are permitted when the push provider fails.
7. How refresh token timeouts create rotation ambiguity.
8. How Session Store replication lag impacts cross-region logout/revocation.
9. Which audit events must persist durably before an admin modifies a recovery factor.
10. Under high KMS latency, which requests should time out/circuit-break and which may wait.
11. Which degraded modes are activated, with what owners and expiries.
12. Which RTOs/RPOs and SLOs must be measured during the incident.

### 16.2. Degraded Mode Decision Table

Complete a table similar to:

| Failing Dependency | Affected Flow | Permitted Fallback | Actions That Must Be Denied | Max Degraded Window |
| --- | --- | --- | --- | --- |
| External IdP | SSO login | Registered local passkeys if policy permits | Never skip callback/issuer/signature validation | Per IdP recovery policy |
| Push MFA | MFA challenge | Enrolled TOTP/security keys | Never bypass mandatory MFA | Per risk policy |
| Token endpoint | Refresh | Use unexpired access tokens | Never extend expiry or replay ambiguous refresh tokens | Until access token expiry |
| Session Store | Session validation/revoke | Replica/cache within freshness bounds | Never treat unknown sessions as active | Per revocation SLA |
| KMS/HSM | Sign/decrypt | Valid public-key verification cache | Never use default keys or skip signing | Per key operation policy |
| Audit pipeline | Audit/telemetry | Durable outbox for critical events | Never commit privileged actions if mandatory audit is not durable | Per audit SLO |

### 16.3. Acceptance Test Suite

| Case | Expected Outcome |
| --- | --- |
| External IdP timeout | SSO flow halts safely; local auth works only if configured. |
| MFA push provider outage | Enrolled alternative factors work per policy; MFA never skipped. |
| Token endpoint 503 | Retries use backoff/jitter; unexpired access tokens follow policy. |
| Refresh timeout after possible server rotation | Client does not blind-retry the old refresh token. |
| JWKS endpoint outage with fresh key cache | JWTs verify normally using trusted keys. |
| JWT with unknown `kid` during JWKS outage | Token rejected; appropriate temporary error returned. |
| JWKS cache past `max-stale` | Actions needing trust freshness fail closed. |
| Introspection outage | Never assume opaque tokens active; cache/fail-closed per policy. |
| Session Store single-region partition | No fake sessions minted; revocation propagation lag alerted. |
| Logout when remote revoke unavailable | Local session blocked; pending remote revoke recorded. |
| KMS throttling | Circuit breakers/timeouts protect runtime; no hardcoded fallback keys. |
| Audit queue full | Critical events buffered or privileged actions blocked per policy. |
| Analytics pipeline outage | Login path does not depend on non-essential analytics. |
| Retry storm | Backoff, jitter, retry budgets, and load shedding curb amplification. |
| Dependency recovery | Traffic ramps gradually; queue replay avoids spikes. |
| Old snapshot restored | Revoked/consumed tokens, sessions, and recovery codes do not resurrect. |
| Degraded mode expires | Auto-exits or requires re-approval; state transition audited. |
| Admin action during outage | Actor verified and durable audit per policy; otherwise denied. |
| Multi-region token rotation | One refresh token is not accepted concurrently across regions contrary to policy. |
| Clock skew | Token/TOTP/certificate validation uses trusted time and detects drift. |

### 16.4. Self-Assessment Questions

1. Why can a dependency outage reduce security rather than just availability?
2. How does fail-closed differ from graceful degradation?
3. When can a JWT resource server continue operating despite an IdP outage?
4. Why must an opaque token introspection timeout never default to `active`?
5. What problem does refresh token rotation create when a response is lost?
6. How do circuit breakers differ from retries and caches?
7. How do retry storms form and how does jitter help?
8. Why does session revocation require cross-region consistency?
9. Why should MFA never be automatically dropped when the primary provider fails?
10. How can a KMS/HSM outage affect signing versus verification differently?
11. Which audit events must be durable before executing admin actions?
12. How do RTO and RPO shape credential lifecycles?
13. After restoring a backup, which states must be reconciled to avoid resurrecting tokens?
14. How do you test degraded modes without weakening production controls?

**Completion Criteria:** Learners can construct flow-specific dependency graphs, classify criticality and failure modes, choose proper timeouts/retries/circuit breakers/caches/fallbacks, explain fail-open/fail-closed, define SLOs/RTOs/RPOs, and design reconciled recovery so systems neither grant unauthorized access nor resurrect revoked credentials.

## 17. Common Design Mistakes

- **One overly long timeout for all dependencies:** hanging requests exhaust resources.
- **Unbounded retries:** create retry storms and amplify outages.
- **Every layer retrying:** one request multiplies unexpectedly downstream.
- **Fail-open for MFA or token validation:** dependency outages turn into authentication bypasses.
- **Indefinite caching:** disabled accounts or revoked tokens remain accepted.
- **JWKS caches without `max-stale`:** old keys stay trusted far too long.
- **Introspection timeouts defaulting to active:** granting access without verifying state.
- **Circuit breakers without fallback policies:** breaker opens yet callers behave unsafely.
- **Unapproved weaker factor fallbacks:** lowering assurance during incidents.
- **Missing single-flight refresh:** concurrent requests reuse old refresh tokens.
- **Failover to stale replicas:** revoked tokens/sessions resurrect.
- **Skipping post-restore reconciliation:** used recovery codes or revoked tokens return.
- **Hardcoded KMS fallback keys:** creating unmanaged trust roots.
- **Shared pools for notifications and login:** one slow provider starves authentication.
- **Not measuring revocation propagation:** logout succeeds on one node while others accept the token.
- **Audits tied to online SIEM:** analytics outages lose privileged-action evidence.
- **Non-expiring degraded modes:** temporary relaxations become permanent weaknesses.
- **Skipping partial failure tests:** testing only total outages while ignoring timeouts, lag, and split-brain.

## 18. Operations and Reliability Improvement

After every outage, review:
- Does the dependency graph match the actual critical path?
- Were timeout budgets appropriate?
- Did retry amplification add load?
- Did circuit breakers open and close properly?
- Were cache freshness and revocation SLAs met?
- Did degraded mode preserve assurance?
- Were there any event losses or audit gaps?
- Were RTO/RPO met?
- Did failover introduce state conflicts?
- Did runbooks have sufficient detail and owners?
- Did users receive accurate notifications?
- Are there action items to shrink blast radius or dependency count?

Prioritize removing unnecessary dependencies from the critical path, reducing fan-out, isolating workloads, using tested provider redundancy, and automating reconciliation. Adding a backup provider also adds credentials, trust relationships, contracts, quotas, and failure modes; evaluate holistically rather than merely counting providers.

## 19. References and Further Reading

- **Google SRE Workbook / Site Reliability Engineering:** SLIs, SLOs, error budgets, incident response, and graceful degradation.
- **AWS Well-Architected Reliability Pillar:** fault isolation, retry with backoff, health checks, and recovery.
- **Microsoft Azure Well-Architected Reliability:** availability zones, circuit breakers, retries, and failover.
- **OWASP Authentication Cheat Sheet:** authentication controls and credential handling.
- **OWASP OAuth 2.0 Cheat Sheet:** token handling, validation, and refresh token protection.
- **RFC 6749 — OAuth 2.0 Authorization Framework:** token endpoints and refresh grants.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revocation semantics.
- **RFC 7662 — OAuth 2.0 Token Introspection:** checking token status.
- **OpenID Connect Core:** discovery, JWKS, and identity provider flows.
- **NIST SP 800-34 — Contingency Planning Guide:** contingency, recovery planning, and testing.
- **Cloud KMS/HSM provider reliability documentation:** regional availability, key replication, quotas, and disaster recovery.

In real implementations, inspect the semantics of your specific framework, IdP, KMS, and cloud provider. Fallbacks, cache TTLs, timeouts, and SLOs must derive from your threat model, measured data, and product policies; examples in this lesson are design starting points, not production configs to apply blindly.

**Conclusion:** Dependency outages are simultaneously an availability and a security challenge. Resilient authentication systems know which dependencies sit on the critical path, enforce bounded timeouts/retries, isolate faults, bound caches by freshness, degrade strictly under approved policies, and preserve credential revocation. Upon recovery, reconcile sessions, tokens, recovery state, and audit events before declaring the system back to normal.
