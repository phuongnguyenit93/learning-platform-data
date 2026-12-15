# Authentication System Availability

> **Chapter:** Availability  
> **Scope:** The **SECURITY_AUTHENTICATION_FUNDAMENTALS** module covers identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. This lesson explains how to design and operate an authentication system that provides continuous service, recovers from failures, and withstands abnormal load while preserving trust boundaries, verification policies, and access controls.

## 1. Learning Objectives

After this lesson, learners can:

1. Define availability for authentication in terms of user outcomes and security controls.
2. Establish SLIs, SLOs, and error budgets, and distinguish availability from correctness.
3. Map dependencies for login, MFA, federation, tokens, sessions, and recovery.
4. Design high availability, redundancy, failover, backup, and disaster recovery.
5. Choose fail-open, fail-closed, or degraded mode based on the type of security decision.
6. Apply timeouts, retries, circuit breakers, bulkheads, rate limiting, and load shedding.
7. Keep sessions, tokens, signing keys, certificates, and revocation state consistent across multiple nodes.
8. Handle outages of IdPs, MFA providers, KMS, databases, DNS, networks, and time services.
9. Implement health checks, metrics, alerting, and runbooks in Java/Spring.
10. Test failure modes using integration tests, fault injection, and game days.

## 2. What Is Authentication System Availability?

**Availability** is the ability of a system to deliver required functionality when invoked, within the committed time window and conditions. For authentication, this means legitimate users can verify their identity and receive a session/token according to policy, while invalid requests must still be rejected.

Availability should not be measured solely by whether a web server returns HTTP 200. A login endpoint might always return 200 while all users fail to sign in, or a system might issue tokens with the wrong audience during failover. Neither constitutes successful availability.

An authentication transaction may include:

1. The client connects to the gateway or application.
2. The identity provider verifies credentials.
3. An MFA/passkey/certificate challenge is processed if required by policy.
4. Account, risk, and authentication context are evaluated.
5. A session or token is created.
6. Signing keys, the session store, and the policy service are accessed.
7. The client receives the result and can use the session/token.

Availability must measure the end-to-end outcome of this flow while tracking each dependency to pinpoint root causes when transactions fail.

## 3. Availability Must Not Trade Off Correctness and Security

An authentication system must remain available, but it must never turn a dependency failure into unauthorized access.

Examples:

- If the MFA provider goes down, do not automatically disable MFA for admin accounts.
- If token signatures cannot be verified, do not accept tokens simply because the gateway is overloaded.
- If a session has been revoked but a node has not received the event yet, enforce a consistent policy on maximum acceptance time.
- If KMS cannot sign tokens, do not fall back to an unmanaged key or an old revoked key.
- If the risk engine fails, use only a fallback that has been evaluated for that specific action type.

Three properties must be considered together:

| Property | Question |
|---|---|
| Availability | Can legitimate users complete the required flow? |
| Correctness | Do authentication/session/token outcomes conform to protocol and state? |
| Security | Does the system preserve policy, trust boundaries, and authorization under failure? |

A good degraded mode preserves the remaining safe functions. It does not lower verification requirements without an approved risk decision.

## 4. Identifying Critical User Journeys

Not every endpoint in an identity platform carries the same criticality. Identify the journeys that users and workloads rely on:

| Journey | Key Components | Impact When Disrupted |
|---|---|---|
| Password login | Login API, verifier store, abuse control, session service | Users cannot create sessions |
| Passkey login | WebAuthn RP, challenge store, browser/authenticator, account store | Assertions cannot be verified |
| MFA | TOTP/push/SMS provider or authenticator app | Step-up cannot be completed |
| OIDC/SAML federation | Authorization server, metadata/JWKS, callback, state/nonce store | SSO fails |
| Token issuance/refresh | Authorization server, signing key, client registry, token store | API clients cannot obtain tokens |
| Session validation | Cookie, session store, revocation/version state | Valid requests are rejected or old sessions are accepted |
| Logout/revocation | Session service, event bus, cache invalidation | Revoked sessions are not invalidated system-wide |
| Account recovery | Recovery service, email/SMS, risk/approval | Users lose account recovery capability |
| Workload authentication | Service identity, CA, certificate, DNS, mesh | Service-to-service calls fail |

Set separate SLOs for each journey. A system can maintain existing sessions even while new logins are failing; conversely, token refresh may fail even while web login remains operational.

## 5. Dependency Map and Failure Domains

An authentication platform typically depends on:

- DNS and service discovery.
- Load balancers, ingress, and network.
- Identity provider or federation provider.
- User/account database.
- Password verifier or credential store.
- MFA provider and notification gateway.
- WebAuthn challenge/state store.
- Session store/cache.
- Token signing KMS/HSM and key distribution.
- Certificate authority and trust bundle.
- Policy/risk engine.
- Queue/event bus for revocation and provisioning.
- Time synchronization.
- Observability pipeline.

~~~mermaid
flowchart TD
    U["User / Workload"] --> G["Gateway / Load balancer"]
    G --> A["Authentication service"]
    A --> DB["Account and credential store"]
    A --> M["MFA / Passkey provider"]
    A --> I["Federation / IdP"]
    A --> P["Policy and risk service"]
    A --> K["KMS / HSM signing keys"]
    A --> S["Session / token store"]
    S --> Q["Revocation event bus"]
    A --> T["Time / DNS / service discovery"]
    A --> O["Metrics, logs and audit"]
~~~

For each dependency, document:

- Criticality for each journey.
- Failure modes: timeout, unavailable, stale data, partial response, or corrupted state.
- Timeout/retry budget.
- Permitted fallback.
- Owner and escalation path.
- Recovery objective.
- Whether it is a single point of failure.

Not every dependency failure needs to fail the entire platform. For example, a metrics backend failure does not necessarily block login if audit/security events are still written to a durable buffer according to policy. Conversely, an inability to verify credentials or access signing keys may force the transaction to halt.

## 6. SLI, SLO, and Error Budget

An **SLI (Service Level Indicator)** is a measurement of service quality. An **SLO (Service Level Objective)** is the target for an SLI over a time window. An **error budget** is the amount of errors or downtime permitted under the SLO.

Example SLI for login:

\[
\text{Login availability} =
\frac{\text{eligible valid login attempts completed correctly}}
{\text{eligible valid login attempts}}
\]

The denominator must be defined carefully:

- Exclude malformed or out-of-contract requests where appropriate.
- Do not exclude system errors merely to inflate the ratio.
- Distinguish user-entered invalid credentials from dependency failures.
- Do not count logins blocked by policy denials as availability failures if the system enforced the policy correctly.
- Track security rejections and infrastructure errors separately.

Illustrative SLO examples:

| Journey | SLI | Example SLO |
|---|---|---|
| Password/passkey login | Ratio of eligible transactions completed correctly | 99.9% per 30 days |
| Token issuance | Ratio of valid requests issued correct tokens | 99.95% per 30 days |
| Session validation | Ratio of lookups completed within latency budget | 99.9% per 30 days |
| Revocation | Time until nodes stop accepting revoked sessions | 99% within 30 seconds |
| MFA step-up | Ratio of valid challenges completed when provider is healthy | 99.9% per 30 days |

These numbers are examples only. Choose SLOs based on risk appetite, architecture, provider contracts, and outage impact. For revocation, set a latency target rather than just availability.

Error budgets help decide when to slow release velocity, prioritize reliability work, or change architecture. Never use an error budget to justify security failures.

## 7. Measuring Availability End-to-End

Measure across multiple layers:

1. **Synthetic journeys:** controlled test accounts and flows running through login, MFA, tokens, or sessions.
2. **Real-user monitoring:** aggregated measurement of actual latency and outcomes.
3. **Service metrics:** request rate, error rate, latency, and saturation.
4. **Dependency metrics:** database, Redis, KMS, IdP, DNS, and provider health.
5. **Security outcomes:** counts of tokens/sessions properly rejected by policy, revoke propagation, and challenge failures.

Synthetic checks must use dedicated test identities and credentials with minimal scope and no access to real user data. Do not generate thousands of test logins that pollute abuse detection or overload the MFA provider.

A single successful synthetic login also does not prove that every user segment is working. Track meaningful clients, regions, and authentication methods, while bounding label/cardinality.

## 8. High Availability and Redundancy

High availability typically combines:

- Multiple application instances without critical local-only state.
- Health-aware load balancing.
- Database replication and failover.
- Session store with replication/failover.
- Multiple zones or failure domains.
- Redundant KMS/HSM serving capability.
- IdP/provider redundancy aligned with trust policy.
- Redundant DNS and network paths.
- Replicated queues/event buses.
- Monitoring and alerting independent from the system being monitored.

Redundancy only helps if failure modes are independent. Two instances on the same node or in the same zone do not protect against node/zone failures. Two regions sharing a single KMS key service still have a single point of failure.

### Active-Active vs. Active-Passive

| Model | Advantages | Risks / Considerations |
|---|---|---|
| Active-active | Load distribution, instance/zone fault tolerance, reduced failover time | Session synchronization, consistency, split-brain, and duplicate processing |
| Active-passive | Simpler state model in some systems | Failover time, standby drift, and untested capacity |
| Multi-region | Regional fault tolerance, supports disaster recovery | Replication lag, data residency, key distribution, and conflict resolution |

Do not choose active-active simply because it sounds more available. Identify which data requires strong consistency, which can tolerate eventual consistency, and what safe behavior is required when two regions lose connectivity.

## 9. Session Availability and Consistency

Session state can be stored:

- In each instance's memory.
- In a shared store such as Redis/database.
- In a distributed cache.
- In a signed self-contained token.
- As a combination of an opaque session handle and a token.

Local in-memory sessions are simple, but if an instance dies or the load balancer routes a request to another node, sessions may be lost. Sticky sessions reduce node switching but do not eliminate node failures.

A shared store allows nodes to read the same state, but introduces a dependency that requires HA. Consider:

- Replication mode and consistency.
- Failover behavior.
- TTL/expiry semantics.
- Eviction policy.
- Connection pools and timeouts.
- Session version/revocation markers.
- Ability to invalidate caches across all nodes.

### Failover Must Not Resurrect Revoked Sessions

A dangerous scenario occurs when a lagging replica has not received a revocation, gets promoted, and serves stale state. The design requires:

- Replication guarantees appropriate for security state.
- Durable revocation/version markers.
- Monotonic security versions or epochs per account/session.
- Post-failover reconciliation.
- Refusal to accept replicas stale beyond safe bounds.

If the latest revocation state cannot be proven, sensitive actions must fail closed or require re-verification according to policy.

## 10. Token Availability and Signing Keys

Token issuance depends on:

- Authorization server.
- Client registration/configuration.
- Signing keys and KMS/HSM.
- Key metadata/JWKS distribution.
- Clock and expiry validation.
- Refresh token store or rotation state.

Key controls include:

- Cache public verification keys with a TTL and refresh strategy.
- Distribute versioned JWKS with overlap during rotation.
- Maintain multiple signing keys per rotation policy; never use compromised keys.
- Ensure KMS/HSM redundancy and verify capacity.
- Monitor sign/decrypt latency and errors.
- Never issue tokens with unapproved backup keys.

### KMS/HSM Outage

If signing operations cannot be performed, the authorization server may be unable to issue new tokens. Resource servers can still verify existing tokens using cached public keys if the keys remain trusted and the tokens have not expired.

Do not use a local fallback private key just to maintain availability if that key has not been properly provisioned, controlled, and audited. If offline signing capability is required, design it upfront: key custody, validity, usage scope, revocation, and disaster procedures.

## 11. JWKS and Key Distribution Under Dependency Failures

Resource servers typically fetch public keys from a JWKS endpoint. When the endpoint temporarily fails:

- Continue using cached keys if the cache is still within policy freshness.
- Tokens using an unknown key ID must trigger a bounded key set refresh.
- Never accept unverified signatures.
- Never skip issuer/audience/expiry checks simply because JWKS is unavailable.
- Alert when key refresh failures persist or caches exceed freshness limits.

Caching too briefly increases runtime dependency on the IdP; caching indefinitely slows revocation of compromised keys. Define maximum stale age and emergency key distrust propagation.

## 12. MFA Provider Availability and Fallbacks

MFA may depend on an SMS gateway, email service, push provider, or external identity provider. Each method has distinct failure modes.

Principles:

- Never automatically downgrade from a phishing-resistant factor to SMS/email due to a provider timeout.
- Allow users to select an enrolled backup authenticator that satisfies the assurance policy.
- TOTP/passkeys may depend less on network delivery providers, though they still depend on devices, clocks, and verifier services.
- Backup codes must be generated, stored, and consumed per recovery policy.
- Push retries must be bounded to avoid notification storms.
- SMS/email fallbacks must be treated as options with distinct risk profiles, not equivalent to passkeys.

During an MFA provider outage, low-risk actions defined by policy may be permitted, but privileges for admins or sensitive transactions must never be broadened.

### Recovery Is Not an Emergency Bypass

Recovery flows must enforce appropriate identity proofing and assurance. Do not disable MFA merely because a user did not receive an SMS. Use another enrolled method, an independently verified support workflow, or bounded recovery codes.

## 13. Identity Provider and Federation Outage

If an upstream IdP becomes unavailable:

- New logins via that IdP may fail.
- Existing RP sessions may continue within lifetime and risk policy limits.
- Already-issued tokens may continue to be verified by resource servers if signatures/keys/expiry are valid.
- Token refresh or step-up may fail.
- Metadata/JWKS caches may support operations within an approved stale window.

Do not extend sessions or tokens indefinitely to mask an outage. Never accept tokens from a different issuer as a fallback unless the trust relationship has been configured and tested.

For multi-IdP applications, fallback providers must be bound to explicit identity mapping. Never automatically link accounts by matching email addresses when switching IdPs in an emergency.

## 14. DNS, Service Discovery, Network, and Certificates

Authentication depends on connectivity to databases, IdPs, KMS, MFA providers, and internal services. DNS/network/certificate outages can break authentication flows even when the application itself is healthy.

Controls:

- Redundant DNS resolvers and managed zones.
- Timeouts aligned with request budgets.
- Bounded connection pools.
- TLS certificate rotation with overlap and monitoring.
- Securely distributed trust bundles.
- Service discovery caches with explicit stale windows.
- Egress allowlists and redundant network routes.
- Never disable TLS validation when certificates or DNS fail.

Expired certificates can cause widespread mTLS failures. Monitor certificate expiry, renewal success, CA health, and propagation ahead of expiration dates.

## 15. Time Synchronization

Time affects:

- JWT `exp`/`nbf`/`iat` validation.
- TOTP time steps.
- Certificate validity.
- Challenge expiry.
- Session idle/absolute timeouts.
- Replay windows and signed request timestamps.
- Audit event ordering.

Clock drift between nodes can cause tokens to be treated as not-yet-valid or already expired, TOTP checks to fail continuously, and certificate validation to break.

Controls:

- Synchronize against trusted time sources.
- Monitor clock offset/drift.
- Bound clock skew in policy.
- Never increase leeway indefinitely to hide NTP outages.
- Use monotonic clocks for in-process duration measurement.
- Use synchronized wall clocks for timestamps/protocols requiring absolute time.

Never trust client clocks to determine session expiry or token validity.

## 16. Databases, Caches, and Credential Stores

Account databases and credential stores typically sit on the critical path:

- Account status/lock state.
- Password verifiers.
- Passkey public keys and credential metadata.
- TOTP verifiers/seed encryption metadata.
- Recovery grant state.
- Client registrations.
- Refresh token families.
- Session version/revocation state.

Availability design:

- Replication and backups with tested restores.
- Appropriate connection pools, query timeouts, and indexes.
- Circuit breakers for slow dependencies.
- Read replicas used only for data that tolerates staleness.
- Consistency for credential/revocation state aligned with risk.
- Never fall back to old backups that reactivate disabled accounts or revoked credentials.

Not all data can be read stale. Profile display may tolerate eventual consistency; account disabled status, revoked credentials, or consumed recovery grants typically require checking the latest state per policy.

## 17. Fail-Open, Fail-Closed, and Degraded Mode

This is a per-control decision, not a single system-wide setting.

| Failing Component | Common Safe Behavior | Rationale |
|---|---|---|
| Password verifier store | Fail closed for login | Credentials cannot be verified |
| Token signature validation | Fail closed | Validity cannot be proven |
| Authorization policy for admin actions | Fail closed | Cannot verify whether permissions are granted |
| Out-of-sync revocation state | Bound by freshness; fail closed for sensitive actions | Avoid accepting revoked sessions |
| MFA provider | Use enrolled backup factor; no silent downgrade | Preserve assurance |
| Risk engine | Fallback per approved risk tier | Avoid dropping all risk controls |
| Metrics backend | May buffer/drop noncritical metrics per policy | Metrics are not authorization evidence |
| Audit sink | Durable buffer or fail closed for sensitive operations | Avoid losing evidence |
| Avatar/profile service | Degraded response | Does not affect authentication |
| DNS/JWKS | Cache within stale window for trusted keys; still reject unknown keys | Balance availability and key trust |

### Degraded Mode Examples

- Allow existing sessions to continue within policy lifetime while new IdP logins fail.
- Allow users to use an enrolled passkey instead of an outaged SMS provider.
- Suspend sensitive admin operations while keeping non-sensitive read functionality.
- Use cached public keys to verify existing tokens within the approved stale window.
- Queue notifications for later delivery, without treating notification failure as proof of MFA completion.

Degraded modes must be designed and rehearsed in advance. Never create manual bypasses during an outage without approval, scope, and audit.

## 18. Timeouts, Retries, and Deadline Propagation

Timeouts prevent a slow dependency from exhausting all threads/connections. Every request needs an overall deadline and sub-budgets per dependency.

Example:

~~~text
Overall login deadline: 3 seconds
  account lookup: 300 ms
  password verification: bounded CPU budget
  risk check: 400 ms
  MFA provider: 1.2 seconds
  session creation: 300 ms
  response reserve: 300 ms
~~~

This is an example only. Password hashing must be costly enough to resist offline cracking, yet also have concurrency limits to prevent CPU exhaustion. Do not set timeouts so low that legitimate users routinely fail.

Retries:

- Retry only recoverable transient errors.
- Use exponential backoff and jitter.
- Cap retry counts and total deadline.
- Never retry credential rejections.
- Never retry POST side effects without an idempotency contract.
- Propagate deadlines down to dependencies instead of letting each layer wait independently.

Retry storms can worsen outages. When a dependency is overloaded, reduce retries and return a recoverable error per contract.

## 19. Circuit Breakers and Bulkheads

A **circuit breaker** temporarily halts calls to a persistently failing dependency to avoid exhausting resources and give the dependency time to recover.

Typical states include:

- Closed: requests are allowed through.
- Open: requests fail fast.
- Half-open: allows a limited number of probes to test recovery.

A **bulkhead** isolates resources so that a failure in one dependency does not consume all threads/connections of other flows.

Examples:

- Dedicated pool for the MFA provider.
- Dedicated pool for KMS.
- Bounded concurrency for password verification.
- Separate queue for email/recovery notifications.
- Dedicated thread/connection budget for the session store.

A circuit breaker must never turn into an allow decision. When the breaker is open, requests depending on that service must receive a degraded result or fail according to policy.

## 20. Rate Limiting, Load Shedding, and DDoS

Authentication endpoints are common targets of abuse:

- Password spraying/brute force.
- Credential stuffing.
- MFA push bombing.
- OTP request flooding.
- Account enumeration.
- Recovery abuse.
- Token endpoint flooding.
- Session validation amplification.

Controls:

- Rate limit by account, client, IP/network aggregate, and appropriate device/risk context.
- Bound concurrency and queue depth.
- Adaptive challenges or progressive delays.
- CAPTCHA/challenges only as a supporting layer, never a replacement for authentication.
- Protect the KDF CPU budget and prevent unbounded parallel password verification.
- Rate limit OTP/push delivery per recipient/account/time window.
- Priority load shedding for health/critical control planes.
- Use edge protection/WAF/DDoS mitigation.

Do not rate limit solely by IP, because NATs, proxies, and mobile carriers share addresses. Never permanently lock out accounts just because an attacker deliberately submits wrong passwords to cause denial of service.

## 21. Queues and Asynchronous Side Effects

Some operations do not need to complete synchronously within the login request:

- Sending new-login notifications.
- Sending alert emails.
- Analytics and noncritical telemetry.
- Downstream provisioning.
- Reconciliation and cleanup.

Moving appropriate side effects to a queue reduces latency and isolates provider failures. However, required security decision steps must never be pushed to the background while returning success before completion.

Examples:

- Notification emails may be queued after the session has been created according to policy.
- Login success must never be returned before mandatory MFA is verified.
- Expired session cleanup may be queued.
- Revocation cannot be considered complete if resource servers still accept old sessions past the SLA.

Queues require durable delivery, bounded retries, dead-letter handling, idempotent consumers, and backlog monitoring.

## 22. Health Checks and Readiness

Health endpoints should distinguish:

- Liveness: can the process continue running?
- Readiness: does the instance have the required dependencies to serve traffic for a specific journey?
- Startup: have initialization/keys/configuration completed?
- Dependency health: are critical dependencies responding?

Do not include optional dependencies in liveness checks. If the metrics backend temporarily fails and liveness fails, the orchestrator may mass-restart instances, worsening the outage.

Readiness must reflect the ability to serve requests according to policy. An instance without a valid signing key may not be ready for token issuance, yet may still serve health endpoints or non-signing functions.

Never expose secret/configuration details in health responses.

## 23. Disaster Recovery, Backups, RTO, and RPO

**RTO (Recovery Time Objective)** is the target time to restore service. **RPO (Recovery Point Objective)** is the acceptable amount of data loss measured in time.

Data requiring a DR plan:

- Account and credential metadata.
- Password verifiers and encrypted TOTP secrets.
- Passkey public keys/credential records.
- Session/revocation state.
- Refresh token families and client registrations.
- Signing key/KMS/HSM key metadata.
- Certificate authorities and trust bundles.
- Recovery configurations and policies.
- Audit evidence.

Backups must be encrypted, access-controlled, and restore-tested. Old backups must never resurrect disabled accounts, revoked credentials, or invalidated token families. An independent security epoch/revocation journal may be required to reconcile after restore.

Example DR plan:

1. Detect primary region outage.
2. Assess trust state and replica integrity.
3. Promote database/session store per runbook.
4. Restore KMS/HSM access and trust bundles.
5. Verify DNS, certificates, IdP connectivity, and clocks.
6. Reconcile revocation/security versions.
7. Run synthetic login/MFA/token/session journeys.
8. Gradually open traffic and monitor the error budget.

Do not fail over traffic based solely on process health. Verify state, signing capability, and security policy at the standby site.

## 24. Non-Disruptive Certificate and Key Rotation

Rotation is a security operation required periodically and upon compromise. Without an overlap plan, rotation can break all logins/tokens/service calls.

A procedure:

1. Generate the new key/certificate in KMS/CA.
2. Distribute the new public key/trust bundle or certificate chain.
3. Configure verifiers to accept both old and new keys during a controlled overlap window.
4. Switch the issuer to sign with the new key.
5. Confirm all consumers have received the new metadata.
6. Stop accepting the old key per policy.
7. Safely revoke/delete the old key.
8. Monitor signature/certificate errors and maintain a rollback plan.

If the old key is compromised, do not use a normal overlap to keep trusting it. Emergency rotation requires rapid revocation and accepting availability impact per risk decision.

## 25. Clocks, Entropy, and Cryptographic Dependencies

Authentication requires entropy for:

- Session IDs.
- OAuth state/nonce.
- WebAuthn challenges.
- Recovery tokens.
- API keys.
- CSRF tokens.

If the CSPRNG or entropy source is unavailable, do not substitute timestamps, counters, or weak PRNGs to maintain availability. Generating weak credentials is more dangerous than returning a temporary error.

Cryptographic providers, HSMs, and KMS require capacity, health monitoring, failover, and key custody plans. Never generate an unmanaged local key when the HSM fails.

## 26. Java/Spring: Timeouts and Resilience for Dependencies

WebClient example setting timeouts for a dependency call:

~~~java
@Bean
WebClient identityProviderClient(WebClient.Builder builder) {
    HttpClient httpClient = HttpClient.create()
        .responseTimeout(Duration.ofSeconds(2))
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 500);

    return builder
        .clientConnector(new ReactorClientHttpConnector(httpClient))
        .baseUrl("https://idp.internal")
        .build();
}
~~~

This example only illustrates connect and response timeouts. You must also configure overall deadlines, pool limits, TLS trust, mTLS if needed, retry policies, and per-dependency telemetry. Never retry authentication or certificate validation failures.

### Bulkhead and Circuit Breaker

~~~java
@Service
class MfaGateway {
    private final WebClient client;

    MfaGateway(WebClient client) {
        this.client = client;
    }

    Mono<MfaResult> verify(MfaRequest request) {
        return client.post()
            .uri("/v1/challenges/verify")
            .bodyValue(request)
            .retrieve()
            .bodyToMono(MfaResult.class)
            .timeout(Duration.ofSeconds(2));
    }
}
~~~

In production, apply resilience operators/libraries such as Resilience4j according to an evaluated policy: concurrency limits, circuit breakers, and retries for appropriate transient errors. When the breaker opens, return MFA provider unavailable; never treat the challenge as succeeded.

## 27. Java/Spring: Capability-Based Readiness

An application may provide multiple capabilities. Readiness for token issuance must check the signing dependency, whereas a general health endpoint might only check the process.

~~~java
@Component
class SigningCapabilityHealthIndicator implements HealthIndicator {
    private final SigningKeyProvider keys;

    SigningCapabilityHealthIndicator(SigningKeyProvider keys) {
        this.keys = keys;
    }

    @Override
    public Health health() {
        if (keys.canSignWithActiveKey()) {
            return Health.up().build();
        }
        return Health.down()
            .withDetail("capability", "token-signing")
            .build();
    }
}
~~~

This is a skeleton example. Never expose detailed health endpoints to public networks. Orchestrator/readiness policies must specify which capabilities are required before receiving traffic for each route.

## 28. Metrics and Alerting for Authentication Availability

Useful metrics:

| Metric | Meaning |
|---|---|
| `auth_login_attempts_total` | Login attempts by normalized outcome |
| `auth_login_duration_seconds` | Login transaction latency |
| `auth_dependency_requests_total` | Dependency requests by outcome |
| `auth_dependency_duration_seconds` | Dependency latency |
| `auth_session_store_errors_total` | Session store errors |
| `auth_token_sign_errors_total` | Token signing errors |
| `auth_mfa_provider_errors_total` | MFA provider errors |
| `auth_revocation_propagation_seconds` | Time from revocation to enforcement |
| `auth_queue_backlog` | Pending async work |
| `auth_circuit_breaker_state` | Breaker state per dependency |

Never put usernames, session IDs, tokens, emails, or raw URLs in metric labels. Use bounded enums such as `dependency`, `method`, `result`, `environment`, and `region`.

### Example Prometheus Query

~~~promql
sum(rate(auth_login_attempts_total{result="success"}[5m]))
/
clamp_min(sum(rate(auth_login_attempts_total{result=~"success|system_error"}[5m])), 1)
~~~

The denominator in this example includes only `success` and `system_error` to illustrate availability over eligible transactions; adjust according to real instrumentation and do not mix in credential rejections.

### Example Alerts

- Login `system_error` ratio exceeds SLO for 5 minutes.
- p99 login latency exceeds deadline.
- KMS signing errors increasing.
- MFA provider timeouts increasing.
- Session store errors or saturation increasing.
- Revocation propagation exceeds threshold.
- Certificates nearing expiry without successful renewal.
- Audit/revocation queue backlog growing.
- Clock offset exceeds threshold.

Every alert needs an owner, severity, runbook, and closing condition.

## 29. Chaos Engineering and Failure Testing

Availability cannot be proven solely with unit tests or green dashboards. Controlled dependency failure drills are required:

- Kill an application instance.
- Shut down a zone or network path.
- Inject Redis/database latency.
- Cause KMS timeouts.
- Make the MFA provider return 5xx.
- Break the DNS resolver or serve stale records.
- Introduce clock skew in a test environment.
- Block the event bus to test revocation propagation.
- Make the audit sink unavailable.
- Rotate certificates/keys under live traffic.
- Spike login traffic to test rate limits and password hashing concurrency.

Chaos tests must have bounded blast radius, rollback, monitoring, and an owner. Never run experiments in production without approval and safety guardrails.

## 30. Availability Test Matrix

| Test | Expected Result |
|---|---|
| One authentication instance dies | Load balancer shifts traffic to healthy instances |
| One zone loses connectivity | Journeys continue within designed capacity and policy |
| Account database timeout | Unverifiable logins fail closed |
| Session store failover | Revoked sessions are not resurrected |
| Stale Redis replica promoted | Security version/revocation reconciled before serving sensitive traffic |
| KMS signing unavailable | No tokens issued with unapproved keys |
| Public JWKS key cached, endpoint temporarily down | Trusted keys verified within stale window |
| Token with unknown key ID while JWKS is down | Rejected; signature validation is not skipped |
| MFA provider timeout | No automatic factor downgrade; use enrolled backup method if policy allows |
| Passkey challenge store unavailable | Assertions without verified challenges are rejected |
| IdP outage | Existing sessions continue per policy; new logins/refreshes handled per contract |
| DNS resolver failure | Use backup resolver/valid cache; TLS identity checks are not skipped |
| Certificate expired | Connections are rejected and alerts are raised |
| Clock drift | Alert raised; token/TOTP policies are not loosened indefinitely |
| Audit sink unavailable | Durable buffer or fail closed depending on sensitivity |
| Metrics backend unavailable | Authentication continues if audit/security evidence is preserved per policy |
| Retry storm | Backoff, jitter, circuit breakers, and load shedding limit amplification |
| MFA push flood | Rate limits and notification quotas take effect |
| Password spraying | Abuse controls limit load without arbitrarily locking out mass victims |
| Session revoke event delayed | Propagation SLO alerts; sensitive actions check freshness |
| Queue backlog growing | Alerts, backpressure, and dead-letter handling operate |
| Failover to standby region | Keys, policies, revocations, and account state verified before opening traffic |
| Old backup restored | Revoked accounts/credentials do not become active again |
| Certificate rotation under traffic | Overlap causes no outage; old keys retired per policy |
| Local profile in production | Blocked by deployment guard |
| Synthetic login | Completes per policy using test identity without triggering abuse alerts |

Test both availability and security outcomes. A test where login continues working by accepting invalid token signatures is a failed test.

## 31. Scenario Analysis

### Scenario A: MFA Provider Outage

A user succeeds with password login but does not receive push approvals due to a provider error.

**Analysis:** Do not disable MFA for all accounts. Allow users to use an enrolled passkey or TOTP if policy permits; admin/high-risk actions still require factors with sufficient assurance. Monitor provider health and communicate status clearly.

### Scenario B: KMS Outage During Token Issuance

The authorization server cannot call KMS to sign new access tokens.

**Analysis:** Stop new issuance or switch to a pre-provisioned, approved backup signer. Resource servers can continue verifying existing tokens with trusted public keys. Never use self-generated local private keys.

### Scenario C: Session Store Failover Resurrects Old Sessions

The primary store received a revocation, but the promoted replica lacked the revocation marker.

**Analysis:** Design consistency for security state, account/session epochs, and reconciliation. Never serve sensitive actions from a stale replica without verifying revocation state.

### Scenario D: DNS Outage

The authentication service cannot resolve the IdP or KMS endpoint.

**Analysis:** Redundant resolvers, caches with stale windows, and pre-configured service discovery. Still verify TLS peer identity; do not route to arbitrary endpoints or disable certificate validation.

### Scenario E: Retry Storm Worsens System Collapse

The MFA provider is slow. Every application node retries continuously, overloading connection pools and the provider.

**Analysis:** Deadline propagation, exponential backoff, jitter, bounded concurrency, circuit breakers, and queue limits. When the breaker opens, return a degraded result per policy rather than retrying indefinitely.

### Scenario F: Audit Backend Unavailable

The secret store still works, but the audit collector stops receiving events.

**Analysis:** Use a durable buffer or reject sensitive operations per policy. Never silently continue reading secrets without evidence; monitor backlog and replay events upon recovery.

## 32. Design and Operations Process

Before deploying an authentication platform to production, verify:

1. Which critical journeys require separate SLOs?
2. Which requests belong in each availability SLI denominator?
3. Are the dependency map and failure domains complete?
4. Which components are single points of failure?
5. What level of consistency do session, revocation, account, and credential state require?
6. Do KMS/HSM, CA, and JWKS have redundancy/rotation plans?
7. Do MFA/IdP outages have enrolled backup methods and clear policies?
8. Have fail-open/fail-closed choices been decided per control?
9. Are timeouts, deadlines, retry budgets, and concurrency limits configured?
10. Do circuit breakers/bulkheads preserve security decisions?
11. Do rate limiting and load shedding protect password KDF/MFA/recovery?
12. Do DNS, certificates, and clocks have monitoring/fallbacks?
13. Do backups/restores have RTO/RPO targets and periodic tests?
14. Can failover resurrect revoked credentials/sessions?
15. Do health/readiness checks accurately reflect instance capabilities?
16. Do metrics, auditing, and alerting keep working when primary dependencies fail?
17. Are there chaos tests for databases, Redis, KMS, IdP, MFA, DNS, queues, and regions?
18. Do runbooks have owners, escalations, rollbacks, and communication plans?

## 33. Key Takeaways

- **Availability means completing transactions according to policy.** HTTP 200 or process UP is not enough.
- **Never trade security for uptime.** Do not bypass MFA, signature validation, or authorization when dependencies fail.
- **Measure each critical journey and dependency.** Login, token issuance, session validation, revocation, and recovery have distinct failure modes.
- **Sessions and revocations need deliberate consistency.** Failover must not resurrect revoked sessions.
- **KMS/JWKS/MFA/IdP require pre-designed fallbacks.** Caches and backups are used only within approved freshness/assurance policies.
- **Fail-open vs. fail-closed depends on control and risk.** Metrics may degrade; credential verification and sensitive authorization typically must fail closed.
- **Timeouts, retries, circuit breakers, and bulkheads prevent cascading failures.** Unbudgeted retries can create larger outages.
- **Rate limiting and load shedding protect authentication from abuse.** Bound concurrency for password hashing and MFA.
- **DR must preserve security state.** Restores must not resurrect revoked accounts, credentials, or sessions.
- **Chaos tests must verify both availability and correctness.** A system that still accepts logins while accepting invalid proofs fails.

An available authentication system is one that continues serving valid journeys within committed bounds, recovers safely when dependencies fail, and upholds all security decisions. Good availability engineering starts with clear failure domains and SLOs, then combines redundancy, consistency, bounded fallbacks, overload protection, and recovery drills.
