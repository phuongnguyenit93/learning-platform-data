# Availability Test — Testing Authentication System Availability

## 1. What Is an Availability Test?

An **availability test** verifies whether a system can continue delivering authentication and session-management functions at its committed service level under normal conditions, high load, dependency failures, and post-incident recovery. For authentication systems, "service up" does not merely mean a server returning HTTP 200; users must actually be able to sign in, complete MFA, create or renew sessions, and access resources per granted permissions.

Example: the login page still loads, yet the identity database is down so passwords cannot be verified. If health checks only hit a web server health endpoint, the system may report healthy even though core functionality has stopped. Availability tests must execute synthetic sign-in journeys using test accounts, verify issued tokens/sessions, and terminate the session safely afterward.

In the **Availability** chapter of **SECURITY_AUTHENTICATION_FUNDAMENTALS**, availability testing connects credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery. Learners must know how to test both serviceability and security invariants: the system must recover without accepting revoked credentials, skipping MFA, resurrecting old sessions, or opening access when identity cannot be verified.

**Availability does not mean allowing access at all costs.** When credentials or revocation state cannot be verified, the system may need to deny sensitive actions to stay safe. Testing must verify that such degraded modes are properly scoped, surfaced clearly, and backed by recovery paths.

## 2. Why Authentication Systems Need Dedicated Availability Testing

Authentication is often a shared dependency across many products. A small fault in an IdP, database, cache, KMS, or MFA provider can impact multiple applications and tenants simultaneously.

Common causes of disruption:

- Identity database or session store running out of connections, overloading, or losing quorum.
- KMS/HSM becoming unavailable, preventing the server from signing, decrypting, or verifying certain credentials.
- Slowdowns in MFA providers, SMS gateways, email providers, or push services.
- Failures in DNS, certificate chains, OCSP/CRL, or clock synchronization.
- Cache/revocation service failures increasing load on authoritative sources.
- Misconfigured token signing key rotation or issuer settings.
- Password spraying/credential stuffing exhausting CPU and connections.
- Deployments or schema migrations breaking login, refresh, or recovery.
- Failover to a region with unsynchronized session/credential data.

Availability testing exposes single points of failure, defines behavior during dependency degradation, and measures recovery times. It also checks whether security controls like rate limiting, revocation, and MFA still work properly under load.

## 3. Availability vs. Reliability and Resilience

| Concept | Focus | Test Question |
| --- | --- | --- |
| **Availability** | Service is available for users to perform needed functions. | Can users sign in or refresh sessions within SLO? |
| **Reliability** | Service performs functions accurately and consistently over time. | Do logins yield accurate results without wrong sessions or lost data? |
| **Resilience** | Ability to withstand faults, degrade safely, and recover. | When an MFA provider or region fails, does the system continue under safe policy? |
| **Recoverability** | Ability to return to a trusted operating state after an incident. | Can credential/session state recover without resurrecting revoked data? |

A service with high uptime that occasionally accepts revoked sessions is unreliable. A service that rejects all logins when a secondary provider fails may be safe, yet have poor availability if an approved backup method exists. Measure business outcomes, correctness, and recovery times together.

## 4. System Boundaries and Dependency Maps

Before testing, map the full authentication journeys and dependencies:

~~~mermaid
flowchart TD
    U["Browser / Mobile / Workload"]
    EDGE["DNS / CDN / WAF / Load balancer"]
    GW["API gateway"]
    AUTH["Authentication service"]
    IDDB[("Identity database")]
    CACHE[("Session / revocation cache")]
    KMS["KMS / HSM"]
    MFA["MFA / Passkey / Certificate services"]
    TOKEN["Token / Session service"]
    RP["Relying party / Resource APIs"]
    AUDIT["Audit / SIEM / Notification"]
    U --> EDGE --> GW --> AUTH
    AUTH <--> IDDB
    AUTH <--> CACHE
    AUTH <--> KMS
    AUTH <--> MFA
    AUTH --> TOKEN --> RP
    AUTH --> AUDIT
~~~

The dependency map should identify:

- Components on the critical path of login, refresh, logout, and recovery.
- Dependencies that may time out or return partial failures.
- Components with caches/fallbacks and staleness bounds.
- Components holding authoritative security state.
- Failure domains: process, node, zone, region, provider, or network.
- Corresponding owners, on-call rotations, dashboards, and runbooks.

Do not test individual services in isolation only. Each service can look healthy while end-to-end flows fail due to DNS, TLS, network policies, token audiences, or inter-service permissions.

## 5. Identifying User Journeys to Test

Availability tests should represent journeys users actually rely on:

| Journey | Key Steps | What to Verify |
| --- | --- | --- |
| Password login | Submit identifier/password, verify, create session | Valid credentials accepted; errors do not leak accounts. |
| MFA login | Password/passkey, challenge, verify factor, create session | Challenge completes; never bypassed on provider failure. |
| Passkey login | WebAuthn challenge, assertion, verify, session | Challenge/RP ID/origin valid; verifier and credential registry available. |
| Certificate authentication | Client certificate, chain/status check, authorization | Trust chain and revocation status checked per policy. |
| Token refresh | Check refresh token, rotation, issue access token | Token family consistent; concurrency/reuse handled properly. |
| Logout/revoke | Revoke session/token, propagate state | All verifiers reject within propagation SLA. |
| Account recovery | Request, evidence, approval, replace credential | Recovery completes without violating policy assurance. |
| Federation/SSO | Redirect, callback, validate assertion/token | Issuer, audience, `state`, `nonce`, and signing keys handled properly. |
| Workload authentication | Client credentials, certificates, or signed requests | Service identities authenticate with proper scope. |

Prioritize journeys by criticality and impacted users. One application may treat passwordless login as critical; another may treat recovery as vital without running it continuously in synthetic monitoring.

## 6. SLIs, SLOs, and Error Budgets for Authentication

Availability cannot be judged by process uptime alone. Service Level Indicators (SLIs) must tie to user actions:

- **Successful authentication availability:** ratio of valid transactions completed successfully.
- **Authentication latency:** time from initiation to authentication outcome.
- **MFA completion latency:** time to complete challenges, separating user wait time from provider processing time.
- **Token refresh success:** ratio of valid refreshes processed properly.
- **Logout/revocation propagation:** time from revocation commit until verifiers reject.
- **Recovery availability:** ratio of valid recovery transactions completed per policy.
- **False rejections:** ratio of legitimate users denied due to system faults.
- **Security failure rate:** ratio of invalid requests properly blocked; do not count these as availability errors.

Illustrative SLO examples:

| SLI | Hypothetical Target |
| --- | --- |
| Valid login transactions completed | 99.9% within defined measurement window |
| P95 password/passkey verify processing | Below latency threshold under design load |
| Valid token refreshes | 99.9% when dependencies are healthy |
| Revoke propagation | P99 below security SLA bound |
| Critical dependency detection | Alert within minutes per runbook |

These numbers are examples only. Real targets must align with product needs, threat models, architecture, and operational capacity. Never lump user-entered wrong-password failures into system errors; classify outcomes properly.

## 7. Designing Health Checks and Synthetic Monitoring

Health checks should have multiple levels:

- **Liveness:** the process is running and not deadlocked.
- **Readiness:** the instance can serve traffic; mandatory dependencies are in suitable state.
- **Dependency health:** database, cache, KMS, IdP, or providers respond.
- **Synthetic journeys:** a test account executes login/refresh/logout along a user-like path.

Never make the liveness endpoint call every dependency; doing so can trigger cascading restarts when a dependency slows down. Readiness should distinguish mandatory from optional dependencies. Synthetic monitoring should run with dedicated minimal-scope accounts and non-sensitive data.

### Safe Synthetic Accounts

- Create dedicated accounts for monitoring; never use employee accounts.
- Grant permissions strictly to test resources.
- Store secrets in a secret manager and rotate per policy.
- Never use real users' recovery codes or production credentials.
- Isolate test tenants/environments where possible.
- Tag synthetic traffic so it does not pollute fraud detection.
- Ensure tests never lock real accounts or notify real users.

Synthetic tests must exercise real login paths as needed without causing dangerous side effects. Log out and clean up sessions after every run.

## 8. Load Testing Password Authentication

Password verification intentionally consumes CPU/memory via slow password hashing. This is a security feature, yet can be abused to exhaust resources.

Testing must evaluate:

- Throughput and latency under normal, peak, and burst loads.
- CPU/memory usage verifying hashes with production parameters.
- Connection pools and queue depth.
- Impact of account lookups, rate limit stores, and dummy hash paths.
- Behavior when the database slows down or cache misses spike.
- Password resets/changes running concurrently with logins.
- Whether per-account/source/global throttling works accurately across scaled nodes.

Never lower password hash cost just to pass a load test if doing so weakens security. Instead, scale workers, bound concurrency, throttle requests, and provision adequate capacity. For nonexistent identifiers, dummy verification helps curb timing enumeration, yet its cost and rate limits must be bounded to prevent DoS.

## 9. Testing MFA and External Services

MFA can depend on push providers, SMS, email, TOTP verifiers, passkey authenticators, or attestation services. Each has distinct failure modes:

| Dependency | Failure Mode | Outcomes to Test |
| --- | --- | --- |
| Push provider | Timeouts, slow delivery, duplicates | Challenges expire properly; no auto-approve; bounded retries. |
| SMS gateway | Provider errors, throttling, SIM delivery delays | No unbounded code sends; appropriate recovery methods exist. |
| Email provider | Bounces, queue backlogs, domain issues | Recovery never marked complete before verification. |
| TOTP verifier | Clock skew, replay store unavailable | Old codes rejected; bounded time tolerance enforced. |
| Passkey verifier | Challenge store or credential registry failure | Never skip signature/RP ID/origin checks. |
| Attestation service | API unavailable or stale metadata | Explicit policy applied; never auto-elevate assurance. |

Never automatically fall back from passkeys to weak SMS/email on provider error. If policy allows an alternative method, enforce controlled step-up/recovery; otherwise deny temporarily and guide users.

## 10. Testing KMS/HSM and Signing Keys

KMS/HSM can sit on the critical path of token signing, decryption, or certificate authentication. Availability testing must check:

- Latency and throughput for sign/verify/encrypt/decrypt.
- Quotas, throttling, and connection/session limits.
- Key version rotation and key state transitions.
- Failover across HSM partitions/replicas per architecture.
- Public key/JWKS caching and behavior when the key service fails.
- Ability to verify older tokens during rotation windows.
- Key backup/restore workflows per custody policy.

Never cache private keys outside the HSM to "boost availability" unless the threat model permits. Public verification keys may be cached per TTL and key rotation policies. If new tokens cannot be signed, never mint fake tokens or use unapproved keys; pause affected login/refresh flows instead.

## 11. Testing Session Stores, Caches, and Revocation

Session stores typically govern active/revoked status, idle timeouts, refresh token families, and security epochs. Test:

- Read/write latency and connection exhaustion.
- Cache hits/misses, eviction, and stale data.
- Failover, replication lag, and consistency.
- Cross-region logout/revocation propagation.
- Concurrent refreshes and duplicate requests.
- Session expiry under clock skew.
- Store unavailability during login, refresh, or logout.
- Recovery after restarts and disaster recovery.

A critical rule: if current session/credential status cannot be checked, the system must never silently assume all sessions are active. Define behavior according to request sensitivity.

## 12. Testing Token Issuers, JWKS, and Federation

Token issuance/validation depends on signing keys, issuer metadata, JWKS, clocks, and client/resource server configs:

- JWKS endpoint timeouts or returning invalid key sets.
- Key rotation while older tokens remain unexpired.
- Expired or unrefreshable JWKS caches.
- Issuer/audience mismatches.
- Token expiry and clock skew.
- Introspection endpoint unavailability.
- OIDC discovery or federation metadata changes.
- SAML signing certificate rollovers.

Verifiers may cache verified public keys to reduce immediate dependence, provided freshness bounds and safe handling of unknown key IDs are enforced. Never accept tokens merely because JWKS fetch failed; use only trusted cached keys per policy and never skip signature, issuer, audience, or expiry checks.

## 13. Testing Rate Limiting and DoS Resistance

Authentication availability is often targeted by deliberate attacks:

- Password spraying across many accounts.
- Credential stuffing from many IPs.
- MFA push bombing.
- Login endpoint floods burning password hash CPU.
- Recovery/resend endpoints sending mass SMS/emails.
- Excessive token introspection calls.
- Synthetic load targeting the session store or KMS.

Tests must verify that rate limiting works in a distributed manner without causing DoS for legitimate users:

- Limits across account, source, subnet/ASN, device/client, and global levels.
- Capped progressive delays without tying up workers via sleep.
- Account lockouts cannot be easily triggered by attackers to lock victims out.
- Challenge/MFA requests enforce cooldowns and limits.
- Recovery and resend enforce quotas alongside anti-enumeration responses.
- WAF/gateway protects capacity without falsely blocking entire NATs/enterprise networks.

Never run load tests or floods against production without approval and impact bounds. Run load/DoS simulations in test environments or controlled game-day windows.

## 14. Fail-Open and Fail-Closed in Authentication

When a dependency fails, the decision to proceed or deny must follow security boundaries:

| Scenario | Reference Handling |
| --- | --- |
| Password verifier unreachable | Never accept passwords without verification; return temporary error. |
| Revocation store failure | Never assume credentials/sessions are active for sensitive actions. |
| MFA provider failure | Never silently bypass MFA; use policy-approved alternative methods or deny. |
| KMS cannot sign tokens | Never issue tokens using unapproved keys. |
| Fresh public key cache | May continue verifying signatures per defined cache policy. |
| Risk engine failure | Use pre-evaluated fallback policies; never default to dropping all controls. |
| Transient audit sink failure | Durable outbox/spool or deny actions requiring mandatory audit per policy. |
| Notification provider failure | Action may complete if notification is not a verification step; record and retry alerts. |

Fail-closed is not the answer for every dependency. For example, a notification delivery failure need not block login if the notice is not an authentication factor. Conversely, an MFA verifier failure can never count as MFA success.

## 15. Timeouts, Retries, Circuit Breakers, and Bulkheads

A slow dependency can tie up connections and threads, cascading failures to other features. Tests must verify:

- Per-dependency and per-action timeouts.
- Retries restricted to transient errors and retry-safe requests.
- Exponential backoff with jitter and attempt caps.
- No unbounded retries or retry storms.
- Circuit breakers open on persistent dependency failures, then half-open to test recovery.
- Bulkheads isolate pools/queues for login, refresh, recovery, and notifications.
- Overall deadline for each authentication transaction.
- Idempotency for side-effecting operations such as consuming challenges or rotating refresh tokens.

Never retry a signing or challenge-consumption request unless semantics support idempotency. Blind retries can fork token families, dispatch duplicate OTPs, or execute actions multiple times.

## 16. Degraded Mode and Graceful Degradation

Degraded mode is a state in which the system continues providing safe functions when a dependency degrades:

- Allow token verification via valid cached public keys if policy permits.
- Pause new credential enrollments if the attestation provider is unavailable.
- Allow existing sessions to read low-sensitivity resources within cache TTL, while requiring authoritative checks for sensitive actions.
- Pause password resets if recovery channels cannot be verified.
- Retain notification events in a durable queue when email/push providers fail.
- Restrict new logins if the identity database is unavailable.

Degraded modes must be pre-defined with time limits and telemetry. Never let a system drop automatically into a weaker mode without policy or alerts. When the dependency recovers, reconcile pending transactions, token families, and revocation events.

## 17. Multi-Zone and Multi-Region Failover

Availability tests must exercise failure domains:

| Incident | What to Verify |
| --- | --- |
| One process/node dies | Load balancer removes node; sessions are neither lost nor wrongly recreated. |
| One availability zone fails | Traffic shifts to healthy zones; dependencies maintain quorum. |
| One region loses connectivity | Failover follows policy; never read stale revocation state to accept sessions. |
| Primary database failover | Committed transactions survive; token/session state does not roll back. |
| Event bus disruption | Outbox retains events; consumers catch up after recovery. |
| KMS/HSM partition failure | Key operations fail over per design; keys never exported against policy. |
| DNS/provider outage | Detected and handled properly; never fall back to untrusted endpoints. |

Failover requires RTO/RPO and consistency contracts. A process-healthy replica that lags in data can be unsafe for revocation/session validation. Testing must cover both data recovery and security state.

## 18. Testing Recovery and Disaster Recovery

Recovery tests verify that the system restores from data or service loss without resurrecting revoked credentials:

- Restore the identity database and credential registry.
- Restore the session store per policy; consider forcing re-login instead of restoring old sessions.
- Restore KMS/HSM keys per quorum and custody.
- Restore issuer signing keys/JWKS and certificate trust.
- Replay outboxes/event logs past the snapshot point.
- Merge tombstones, security epochs, revocations, and deprovisioning.
- Verify account/tenant/credential mappings.
- Verify refresh token families and consumed recovery code state.
- Execute synthetic login, MFA, passkey, logout, and revocation after restore.

Backups may hold pre-incident state. Never restore straight to production without reconciling events newer than the snapshot. When session/credential state cannot be proven, revoking or re-enrolling per policy is safer than accepting stale data.

## 19. Availability Testing for Account Recovery

Recovery often depends on email/SMS, helpdesks, identity proofing, risk engines, and credential services. Test:

- Recovery requests can be accepted and tracked when a provider is slow.
- OTP/recovery tokens enforce TTL, purpose binding, and one-time consumption.
- Consumed challenges cannot be reused after retries or failover.
- Helpdesk workflows enforce approvals and auditing.
- Newly added recovery channels are not automatically trusted immediately.
- Backup methods are available to users when one channel fails.
- Recovery never downgrades assurance or bypasses account suspension.
- Notifications and events re-send idempotently after provider outages.

Never make recovery "always succeed" by skipping verification when email/SMS providers fail. Hold transactions pending, direct users to verified alternative channels, or require procedural support verification.

## 20. Load, Soak, and Stress Testing

Three load-test types answer different questions:

- **Load test:** does the system handle expected and defined peak traffic?
- **Stress test:** what happens past capacity; does the system degrade cleanly or collapse in a cascade?
- **Soak test:** does sustained load reveal memory leaks, queue buildup, connection leaks, or token/session state drift?

Scenarios should reflect realistic mixes: new logins, token refreshes, MFA challenges, passkey verification, introspection, logouts, recovery, and API calls—not just millions of identical hits on one endpoint.

Measure:

- Throughput by transaction type.
- P50/P95/P99 latency and timeouts.
- Error rates classified by root cause.
- CPU, memory, connection pools, and queue depth.
- Database/KMS/MFA provider utilization.
- Cache hit ratios and stale/revocation propagation.
- Retry rates, circuit breaker states, and thread saturation.
- False rejections/lockouts of legitimate users.

## 21. Controlled Chaos Testing

Chaos testing injects deliberate faults to test resilience assumptions. Run only within approved environments and scopes:

- Kill an application node.
- Inject latency or packet loss to the session store.
- Pause revocation event consumers.
- Time out the KMS sandbox.
- Simulate MFA provider errors or duplicate callbacks.
- Induce replica lag.
- Restart workers mid-flight during refresh rotation or recovery transactions.
- Take down a zone and recover it.

Every experiment needs a hypothesis, blast radius, stop condition, rollback, and owner. Never run chaos/DoS in production just to "see what happens." Production game days require strict scoping by tenant, test accounts, load, and time window, with an immediate kill switch.

## 22. Preserving Security Invariants During Availability Testing

Availability tests must never compromise authentication invariants:

- Inactive credentials are never accepted.
- Consumed challenges/nonces cannot be reused.
- Mandatory MFA is never bypassed on provider failure.
- Tokens with invalid issuer, audience, signature, or expiry are never accepted.
- Revoked sessions never resurrect after cache refreshes, failover, or restores.
- Authorization and tenant boundaries remain enforced.
- Suspended/deprovisioned accounts never reopen due to stale replicas.
- Rate limits never disable globally when a store fails.
- Secrets never appear in logs or test reports.
- Synthetic accounts hold no privileges beyond the test environment.

A test PASSES only if both availability targets and security invariants hold. If the system keeps returning 200 while accepting revoked tokens, that is a critical failure, not an availability win.

## 23. Pseudocode: Synthetic Authentication Journey

Pseudocode illustrating a synthetic check with a dedicated account and explicit cleanup:

~~~text
runSyntheticAuthCheck():
    account = loadDedicatedSyntheticAccountFromSecretManager()
    require account.environment == monitoringEnvironment
    require account.scope == minimalTestScope

    startedAt = trustedClockNow()
    transaction = beginLogin(account.identifier)

    passwordResult = submitTestCredential(
        transaction,
        account.testCredential
    )
    require passwordResult.accepted

    if transaction.requiresMfa:
        mfaResult = completeSyntheticMfaThroughApprovedTestAdapter(
            transaction
        )
        require mfaResult.verified

    session = requireSessionCreated(transaction)
    require session.principal == account.principalReference
    require session.assurance >= configuredTestAssurance

    response = callTestResourceWithSession(session)
    require response.status == expectedStatus

    revokeSession(session.id)
    require verifierRejects(session.id)

    emitSyntheticMetric(
        duration = trustedClockNow() - startedAt,
        outcome = "success"
    )
~~~

In production implementations:

- Synthetic adapters operate strictly in test environments or dedicated accounts.
- Never log credentials/tokens/session cookies in metrics or logs.
- MFA tests must emulate vendor-supported test modes rather than bypassing production verifiers.
- Enforce timeouts and cleanup if a test aborts mid-flow.
- Separate synthetic traffic from fraud/risk analytics using server-verified markers.
- If revocation/cleanup fails, raise an alert and purge the session per runbook.

## 24. Real-World Scenario: MFA Provider Disrupted

An enterprise app requires MFA for all logins. The push provider suffers a 20-minute outage. The login page and password verifier remain healthy, yet users receive no push notifications to finish logging in.

### Unsafe Approaches

- Automatically disabling MFA so users log in with passwords alone.
- Accepting timed-out challenges as verified.
- Sending infinite push/SMS retries.
- Falling back to weaker email OTP without policy approval.
- Reporting health checks green solely because the password endpoint returns 200.

### Controlled Response

1. Synthetic journeys detect MFA completion failures and alert the right owner.
2. Circuit breakers cap calls to the failing provider.
3. Login transactions stay pending or exit with temporary errors per TTL.
4. Users may choose a backup passkey/security key if enrolled and policy-permitted.
5. Never create an authenticated session while a mandatory factor remains incomplete.
6. Notifications/helpdesk provide guidance rather than substituting for MFA proof.
7. Upon provider recovery, confirm old callbacks/challenges expired and cannot be replayed.
8. Measure recovery time, impacted logins, and false rejections.

## 25. Reporting Results and Pass/Fail Criteria

Every availability test report should capture:

- Objective, scope, environment, and run window.
- Application version, configuration, and dependency versions.
- Workload profile, concurrency, and test data.
- Target SLIs/SLOs and pass/fail thresholds.
- Failure injection/hypotheses, if applicable.
- Latency, throughput, error rate, and resource utilization results.
- Verified security invariants.
- Observed failures, impact, false positives, and test limitations.
- Evidence references, dashboards, and redacted trace IDs.
- Owners, remediation items, and deadlines.

Never report "100% availability" from a single passing synthetic check. Reports must specify measurement windows, sample sizes, coverage, and untested dependencies.

## 26. Availability Test Design Checklist

- [ ] Draw dependency maps and identify critical paths for login, MFA, passkeys, refresh, logout, and recovery.
- [ ] Define SLIs/SLOs by valid transactions, latency, and revocation propagation.
- [ ] Separate user errors, credential errors, policy denials, and system errors.
- [ ] Maintain separate liveness, readiness, dependency health, and synthetic journeys.
- [ ] Use dedicated synthetic accounts/tenants with minimal scope and secret manager custody.
- [ ] Test password hash capacity, MFA providers, KMS/HSM, session stores, JWKS, and federation.
- [ ] Test rate limiting, spraying/stuffing, MFA fatigue, and resource exhaustion in controlled environments.
- [ ] Define fail-open/fail-closed behavior per dependency and action.
- [ ] Implement timeouts, retries, jitter, circuit breakers, bulkheads, and idempotency.
- [ ] Ensure degraded modes never bypass MFA, signatures, revocation, or authorization.
- [ ] Test cache TTLs, event lag, multi-zone/region failover.
- [ ] Test recovery/restores, RPO/RTO, tombstones, and security epochs.
- [ ] Run load, stress, soak, and chaos tests with blast radius/stop conditions.
- [ ] Preserve security invariants across all fault injections.
- [ ] Never log passwords, OTPs, tokens, cookies, or private keys.
- [ ] Measure false rejections, lockouts, duplicate transactions, and session drift.
- [ ] Maintain clear runbooks, on-call rotations, dashboards, alerts, and owners.
- [ ] Report sample sizes, test windows, limitations, and remediation plans.

## 27. Self-Check Questions

**Question 1.** Why does a health check returning HTTP 200 fail to prove an authentication system is available?

**Hint:** The process may be alive while the identity database, KMS, or MFA provider on the critical path is failing; synthetic journeys are required.

**Question 2.** If an MFA provider times out, should the system automatically skip MFA?

**Hint:** No. Use only a policy-approved alternative method; otherwise keep pending or deny temporarily.

**Question 3.** Why must revocation propagation be tested when measuring availability?

**Hint:** Failover/caches can let revoked sessions keep being accepted; availability must preserve security invariants.

**Question 4.** What requires attention when load-testing a password verifier?

**Hint:** Hashing is intentionally costly; measure CPU/memory, queues, rate limits, and capacity without weakening security parameters.

**Question 5.** When should a notification provider failure not block login?

**Hint:** When the notification is strictly a post-event alert rather than an authentication factor or mandatory approval step. Events must be retained/retried.

**Question 6.** What bounds are required for production chaos testing?

**Hint:** Approved scope, blast radius, test accounts/tenants, stop conditions, rollback, and an accountable owner.

**Question 7.** Why must restore tests verify revoked credentials/sessions?

**Hint:** Old snapshots can resurrect active states; revocation logs, tombstones, and security epochs must be reconciled.

## 28. Takeaways

**Availability testing for authentication must measure whether legitimate users can complete login, MFA, passkey, refresh, logout, and recovery journeys within SLO while preserving security invariants during dependency failures.** Testing must cover identity databases, session stores, caches, KMS/HSM, MFA providers, token issuers, federation, DNS/TLS, and failure domains, combining synthetic journeys, load/stress/soak testing, fault injection, and restore drills. Timeouts, retries, circuit breakers, degraded modes, and failovers must be designed per action. Systems must never bypass MFA, accept revoked credentials, or resurrect stale sessions just to maintain uptime. A test succeeds only when the service recovers under control, security state remains accurate, and outcomes are verified with SLIs/SLOs and auditable evidence.
