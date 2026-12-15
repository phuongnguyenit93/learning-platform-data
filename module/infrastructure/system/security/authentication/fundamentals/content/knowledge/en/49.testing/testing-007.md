# Abuse prevention test

## 1. What is an abuse prevention test?

**Abuse prevention testing** is purposeful testing to verify that anti-abuse controls in an authentication system operate properly under normal traffic, automated behavior, and adversarial scenarios. The goal is to ensure attackers find it difficult to guess credentials, spray passwords, exhaust resources, hijack sessions, abuse recovery, or coerce users into approving MFA, while legitimate users can still log in and recover their accounts.

Authentication is the public exposure point of many systems. Login, password reset, OTP, passkey, token refresh, account registration, session validation, and device enrollment endpoints can be invoked automatically at high rates. If teams test only happy paths, they can overlook mis-scoped rate limits, race conditions, account enumeration, DoS lockouts, MFA fatigue, token replay, or bypasses across multiple IPs/clients.

In module **SECURITY_AUTHENTICATION_FUNDAMENTALS**, abuse prevention testing connects password authentication, MFA, passkeys, certificates, tokens, sessions, credential lifecycles, recovery, API authentication, and monitoring. Tests must evaluate both security effectiveness and legitimate-user impact: controls must block abuse without turning protective mechanisms into tools for falsely locking accounts or disrupting services.

After this lesson, learners can:

- Build a threat model for abuse on authentication endpoints.
- Distinguish brute force, password spraying, credential stuffing, enumeration, and MFA fatigue.
- Test rate limits by account, IP/network, device, client, and system-wide budgets.
- Test lockouts, progressive delays, CAPTCHAs/challenges, and recovery behavior.
- Detect race conditions, distributed bypasses, and flawed time-window boundaries.
- Test OTPs, reset tokens, refresh tokens, sessions, and replay protection.
- Evaluate bot mitigation and API abuse without relying on a single signal.
- Measure false positives, latency, availability, and recoverability.
- Build test matrices, synthetic identities, telemetry, and release criteria.
- Execute tests safely in authorized, bounded, and reproducible environments.

## 2. Threat model: what can attackers abuse?

Abuse is more than repeated wrong passwords. Attackers can abuse any function that consumes resources, alters state, or leaks information.

Common targets:
- Guessing passwords or testing breached credential lists.
- Discovering whether emails/usernames exist.
- Continuously triggering OTPs or push prompts to harass users or incur costs.
- Abusing password resets, account recovery, or verification resends.
- Creating numerous accounts to evade quotas or abuse controls.
- Hijacking sessions via token theft, replay, or refresh races.
- Overloading password hashers, MFA providers, databases, or identity providers.
- Bypassing rate limits via multiple IPs, IPv6 addresses, proxies, or client identifiers.
- Exploiting lockouts to lock out victims' accounts.
- Abusing API endpoints that bypass the login UI or gateway.
- Firing parallel requests to exceed limits.
- Using legitimate flows for unintended purposes, such as device enrollment or account linking.

### 2.1. Distinguishing attack patterns

| Abuse pattern | Characteristics | Typical signals |
| --- | --- | --- |
| **Brute force** | Trying many passwords against one account | Many failures on the same identifier |
| **Password spraying** | Trying a few common passwords across many accounts | One password or pattern appearing across many identifiers |
| **Credential stuffing** | Testing leaked username/password pairs | Diverse pairs, distributed across IPs/devices |
| **Account enumeration** | Identifying existing accounts or account states | Comparing responses, timing, reset delivery |
| **MFA fatigue** | Flooding push challenges to force approval | Repeated prompts, rising timeouts/denies |
| **OTP brute force** | Guessing OTP codes within the validity window | Many invalid codes against a challenge/account |
| **Recovery abuse** | Abusing resets, resends, or support recovery | High request volume or abnormal contact changes |
| **Session/token replay** | Reusing captured cookies/tokens/assertions | Token family reuse or already-consumed nonces |
| **Resource exhaustion** | Depleting CPU, database, SMS/email budget, or workers | Rising latency, queues, provider costs |
| **Automation abuse** | Bots creating accounts or scripting API calls | Repetitive patterns, high speed, spoofed clients |
| **Lockout DoS** | Intentionally locking out victim accounts | High failed attempts targeting specific accounts |
| **Race/concurrency abuse** | Sending parallel requests to exceed limits or reuse tokens | Wrong counters, double success, duplicate side effects |

### 2.2. Identifying assets and trust boundaries

Map the request path:
- Browser/mobile client.
- CDN, WAF, and reverse proxy.
- API gateway.
- Authentication service.
- Password verifier/database.
- MFA provider.
- Session/token service.
- Risk engine.
- Email/SMS provider.
- Recovery/support systems.
- Audit, metrics, and SIEM.

For each component, ask:
- Who can send requests directly?
- Which headers are trusted and who sets them?
- Where are rate limits enforced?
- Can requests bypass the gateway?
- Is state shared across regions?
- Which dependencies carry financial costs or finite resources?
- Which events must be audited?
- When dependencies fail, do controls fail-open?

### 2.3. Writing clear abuse cases

Each abuse case should include actor, prerequisite, endpoint, action, expected control, observable signals, and impact. Example:

~~~text
Actor: automated client without account access
Target: password reset endpoint
Action: submit many identifiers and repeat requests concurrently
Expected: generic response, per-identifier and network controls,
          delivery cooldown, bounded queue and no account enumeration
Signals: request rate, reset-send count, provider cost, response class
Impact to measure: legitimate recovery success and delivery latency
~~~

This framing focuses tests on control effectiveness and user impact rather than just counting HTTP 429s.

## 3. Principles for safe and reproducible testing

Abuse prevention tests can generate load or mutate account states. Approved scope and proper test environments are mandatory.

Principles:
- Use staging or isolated test environments configured closely to production.
- Use strictly synthetic accounts, synthetic credentials, and fake data.
- Never test real user credentials or real breach lists.
- Never send traffic to third-party services without approval and test quotas.
- Cap request rates, duration, concurrency, and account counts.
- Maintain a kill switch, test window, and monitoring owner.
- Use SMS/email sandboxes or mock providers to avoid costs and disturbing real users.
- Clean up sessions, lockout states, challenges, and test accounts afterward.
- Attach a test run ID to distinguish test traffic from real abuse.
- Never write test passwords, OTPs, or tokens to logs.

### 3.1. Test environments must be sufficiently representative

Pure mocks can miss bugs in distributed rate limits, caches, proxies, or provider latency. Maintain:
- Unit tests for policies/counters.
- Integration tests for databases/caches/queues.
- Multi-instance tests for distributed limits.
- Staging tests through real CDNs/WAFs/gateways.
- Load/fault tests with simulated dependencies.
- Synthetic production monitoring strictly using authorized canary accounts and endpoints.

Never use production traffic as a playground for lockouts or floods. If production controls require verification, use canary accounts at very low rates under change approval.

### 3.2. Keeping tests deterministic

To keep tests repeatable:
- Use clock injection or controllable time.
- Reset counters/state between tests.
- Assign test run IDs.
- Use deterministic provider responses in unit/integration tests.
- Test time-window boundaries explicitly.
- Isolate test accounts, IP ranges, and device identities.
- Record active policy/config versions.

Non-deterministic tests create false positives and tempt teams to disable controls just “to turn the pipeline green.”

## 4. Rate limiting: testing the right scope

Rate limiting caps requests over a time window. An IP-only limiter is rarely enough because many users share NATs, while attackers distribute across IPs or rotate IPv6 addresses.

Dimensions to combine:
- Account/principal identifier.
- IP or network prefix.
- Device-bound key or app instance reference.
- Client/application ID.
- Tenant/organization.
- Endpoint/action.
- Global service budget.
- Provider cost budget, e.g., SMS/email.

Never use raw emails or IPs as metric labels. Rate-limit keys may require normalized identifiers and keyed hashes in storage; protect data and enforce retention.

### 4.1. Per-account limits

Test repeated failures against the same account:
- Counters increment accurately.
- Success/failure behaviors match policy.
- Counters reset or decay properly.
- Cannot reset limits via casing/whitespace changes if identifier normalization treats them as equivalent.
- Unknown accounts do not allocate unbounded DoS-prone state.
- Attackers cannot lock out victims solely by sending wrong passwords.

Per-account limits must balance brute-force resistance against lockout DoS. Progressive delays, risk-based step-up, or temporary throttling may suit better than long hard account locks.

### 4.2. Per-IP and network limits

Test:
- Multiple accounts from one IP.
- One account from multiple IPs.
- IPv4 and IPv6.
- Shared NATs/corporate proxies.
- Trusted proxy chains.
- Spoofed `X-Forwarded-For` headers from clients.
- CDN/WAF vs. direct origin access.

Trust forwarded IP headers only when requests arrive from configured trusted proxies that strip/overwrite client-sent headers. Otherwise, attackers can spoof IPs by editing headers.

### 4.3. Per-device and per-client limits

Client-asserted device IDs can be spoofed or reset. If using device signals, assess origin and integrity. Device-bound public keys offer higher trust than a UUID in local storage, yet still involve lifecycles, revocation, and recovery.

Client IDs distinguish apps or integrations, yet public client IDs are not secrets. Never assume each client ID corresponds to one trusted client.

### 4.4. Global limits and resource budgets

Attackers can spread requests across many accounts/IPs. Global limiters protect password verifiers, MFA providers, and databases from overload.

Measure:
- Total login attempt rate.
- Password hashing CPU utilization.
- Queue depth.
- Provider send rate/cost.
- Database connection pool usage.
- Latency and rejection rate.
- Percentage of legitimate traffic affected.

Overly tight global limits can turn an attack into a universal outage. Capacity models, burst allowances, and circuit breakers are needed.

## 5. Rate-limit algorithms and boundaries

Common algorithms:
- Fixed window counter.
- Sliding window log.
- Sliding window counter.
- Token bucket.
- Leaky bucket.

Each trades off accuracy, memory, burstiness, and concurrency.

| Algorithm | Characteristics | Required tests |
| --- | --- | --- |
| Fixed window | Counts per fixed window; vulnerable to boundary bursts | Send near the end and start of two adjacent windows |
| Sliding window log | More accurate yet tracks per-request timestamps | Memory/cleanup under load |
| Sliding window counter | Approximates using two windows | Boundaries and approximation error |
| Token bucket | Allows bounded bursts, refills over time | Burst, refill, clocks, and parallel requests |
| Leaky bucket | Smooths processing rate | Queue growth, latency, and overflow |

### 5.1. Boundary tests

For a limit of N in T seconds, test:
- N requests within the window are processed per policy.
- Request N+1 is throttled.
- Quota recovers properly once the window elapses.
- Requests right on the window boundary do not yield double quota.
- Clock skew does not reset counters prematurely.
- Retries do not increment counters inconsistently with semantics.
- Multiple instances do not each grant N separate quota if the policy is global.

### 5.2. Atomicity and race conditions

Two concurrent requests can read the same counter and both write N+1, allowing limits to be bypassed. Use atomic increments/transactions or appropriate scripts in shared stores.

Test:
1. Set counter to N-1.
2. Fire multiple concurrent requests.
3. Verify only the policy-allowed number passes.
4. Reconcile store counters and emitted events.
5. Repeat across multiple instances/regions.

Never test only sequentially, as race conditions typically surface under high concurrency.

### 5.3. Distributed limiters

If each application instance tracks its own counter, total limits multiply by instance count. Distributed limiters require clear consistency and failure behavior.

Test:
- Multiple instances sharing state.
- Cross-region replication lag.
- Store timeouts.
- Atomic script failures.
- Failover and lost counters.
- Counter eviction.
- Clock drift.
- Retries after ambiguous timeouts.

If the limiter is unavailable, never drop all limits on login endpoints automatically. Apply a very low emergency local cap or fail temporarily closed per policy; measure and alert.

## 6. Brute force, spraying, and credential stuffing tests

### 6.1. Brute force

Using synthetic test accounts:
- Send wrong passwords below the limit.
- Exceed the limit.
- Submit the right password after failed attempts.
- Test delays/lockouts and recovery.
- Verify per-account and network counters.
- Verify attackers cannot lock accounts long-term solely via external failed attempts.

Expected result:
- Requests are throttled per policy.
- No session created from wrong credentials.
- Responses do not leak account state.
- Legitimate users have a safe login/recovery path.
- Security events and metrics record accurately.

### 6.2. Password spraying

Simulate a few fake passwords across many synthetic accounts:
- Distributed across accounts while sharing a network/client.
- Test across multiple authorized test networks.
- Verify detection on aggregate patterns.
- Avoid locking individual accounts prematurely without sufficient evidence.
- Verify global limits and alerts.

Never use real common passwords or real user credentials. The objective is verifying detection logic using test-created fixtures.

### 6.3. Credential stuffing

Simulate synthetic identifier/password pairs with controlled hit rates. Verify:
- Rate limits by account, IP/network, and client.
- Breached-password signals if enabled.
- Risk-based step-up.
- Session creation anomalies.
- Device/key enrollment after unusual logins.
- Notifications and revocation behavior.
- False positives on legitimate users.

Never download or replay real leaked credential dumps. Use synthetic corpora with fake accounts/passwords and known outcomes.

### 6.4. Lockout DoS

Attackers can flood wrong passwords targeting victims' accounts to lock them out. Test:
- Time-bounded temporary lockouts.
- Progressive delays.
- Step-up challenges instead of hard locks.
- Multi-dimensional rate limits.
- Recovery resistant to secondary abuse.
- Notifications without exposing account status to attackers.
- Paths for legitimate users to regain access.

Never impose permanent lockouts solely from externally submitted failed attempts.

## 7. Account enumeration tests

Enumeration can occur via login, registration, password reset, verification resends, MFA recovery, account linking, and SSO discovery.

Test synthetic identifiers:
- Existing account with wrong password.
- Non-existent account.
- Disabled account.
- Pending-verification account.
- Locked/temporarily throttled account.
- Account requiring MFA.
- Account linked to an external IdP.

Compare:
- HTTP status.
- Response body and length.
- Headers.
- Redirects.
- Timing distribution.
- UI behavior.
- Email/SMS delivery side effects.
- Rate-limit responses.

Expected result: external information must not form an easily exploitable oracle. Responses need not be byte-for-byte identical if non-sensitive technical differences exist, yet must never expose account state through predictable branches.

### 7.1. Timing tests

Collect multiple samples under identical test conditions; compare medians and percentiles between existing and non-existent identifiers. Control for network noise, warm caches, and password hash costs. Never draw conclusions from a single request.

If significant divergence appears, inspect dummy verifiers, lookup paths, MFA lookups, caches, and notification side effects.

## 8. MFA and OTP abuse tests

MFA can be abused to incur costs, spam users, or pressure users into approving prompts.

### 8.1. OTP guessing

Verify:
- Attempts per challenge.
- Attempts per account and network.
- OTP expiration.
- Used OTPs cannot be replayed.
- Clear invalidation behavior when issuing a new challenge.
- Wrong codes leak no factor details.
- Concurrent verification allows only one consumption.
- Clock skew and TOTP windows match policy.

### 8.2. SMS/email bombing

Using sandbox providers, verify:
- Resend cooldowns.
- Per-account and per-destination limits.
- Global provider budgets.
- Resend idempotency.
- Never send to unverified destinations outside valid flows.
- Responses do not confirm destination/account existence.
- Bounded queues and finite retries.

Measure delivery success, queue lag, estimated provider cost, and legitimate-user impact.

### 8.3. Push fatigue

Simulate multiple challenges to a synthetic device:
- Push prompt limits.
- Sufficient context displayed so users recognize transactions.
- Deny/report actions available.
- Never auto-approve on timeout.
- Never create infinite challenges on client retries.
- Alerts when prompt rates spike.
- Ability to pause push and require alternate methods past thresholds.

### 8.4. MFA downgrade

Test attackers choosing weaker fallbacks:
- Phishing-resistant factor bypassed in favor of SMS.
- TOTP accepted on actions requiring passkeys.
- Device credential misrecorded as biometric.
- Recovery bypassing MFA without proofing.
- Recently revoked factor still accepted.

Expected results must match the action's assurance policy. Never silently downgrade when providers fail.

## 9. Password reset and account recovery abuse

Recovery is a common account-takeover vector when tokens or flows are weak.

Verify:
- Reset request responses do not reveal account existence.
- Tokens have sufficient entropy, expiry, and one-time use.
- Tokens bind to the right account, purpose, and transaction.
- Tokens are consumed atomically.
- Resends have cooldowns and limits.
- Old tokens are invalidated per policy when new tokens issue.
- Password resets revoke sessions/refresh tokens appropriately.
- MFA resets require appropriate proofing/step-up.
- Recovery contact changes notify the old channel.
- Support overrides require approval, audit, and delays when needed.
- Recovery endpoints defend against bots and resource exhaustion.

### 9.1. Token replay and concurrent redemption

Create a valid test reset token and fire two concurrent redemption requests. Only one request may succeed. The second request must be rejected with zero secondary side effects.

Test magic links, email verification tokens, enrollment tokens, and invitation tokens similarly.

### 9.2. Recovery abuse must not leak data

Never return messages like “email not found” or “account already has MFA.” Use generic responses, proper destination masking, and show delivery status only after users prove control.

## 10. Session and token abuse tests

Test session/token lifecycles:
- Session ID rotation after login and privilege elevation.
- Session fixation: pre-authentication sessions must not remain authenticated sessions if policy requires rotation.
- Local logout and server-side revocation.
- Revoking all sessions after password/MFA resets per policy.
- Expired tokens rejected.
- Revoked tokens rejected within SLA.
- Wrong issuer/audience/token type rejected.
- Refresh token rotation and reuse detection.
- Concurrent refresh races.
- Device-bound/sender-constrained tokens unusable with other keys.
- JWT key rotation and unknown `kid`.
- Cookie `Secure`/`HttpOnly`/`SameSite` and CSRF behavior.
- Session idle/absolute timeouts.

### 10.1. Refresh token reuse

When refresh token rotation is enabled, reusing an old token may signal token theft. Test:
1. Refresh token R1 is used and rotated to R2.
2. Resend R1.
3. Verify the server detects reuse per policy.
4. Check whether the token family is revoked within the right scope.
5. Ensure legitimate retry races are distinguished if supported by the protocol/client.
6. Log events without raw tokens.

### 10.2. Session fixation and hijack signals

Use test sessions to confirm IDs change after login, MFA step-up, or privilege elevation per policy. Verify cookies are never logged and sessions revoke after compromise events.

Never use a real user's session ID or attempt to hijack production sessions in tests.

## 11. Passkey, WebAuthn, and certificate abuse tests

Passkeys mitigate phishing, yet enrollment and recovery remain abusable.

Verify:
- One-time registration challenges.
- One-time authentication challenges.
- Expired and replayed challenges.
- Origin/RP ID mismatches.
- Invalid signatures.
- Credential IDs not belonging to the account.
- User verification requirements.
- Attestation policies if enabled.
- Credential revocation/deletion.
- Sign counter/backup state interpreted per authenticator semantics without assuming identical counter increments across all authenticators.
- Account linking never automatic solely on email.
- New enrollment requires an appropriate authentication context.

For certificates/client authentication:
- Expired certificates.
- Revoked certificates.
- Wrong SAN/subject mappings.
- Wrong trust chains.
- Private key mismatches.
- Key rotation overlaps.
- Unauthorized mTLS identities calling APIs.
- Revocation service unavailability per failure policy.

Never treat a cryptographically valid certificate as automatic access. Authorization must still check principal, client, audience, tenant, and action.

## 12. API and service-to-service abuse tests

Do not test only the login UI. Attackers can invoke endpoints directly, bypassing frontend validation or gateways if origin backends are exposed.

Verify:
- Authentication middleware covers every protected route.
- Rate limits per route/action and principal/client.
- Scope/audience/object-level authorization.
- Tenant isolation.
- Idempotency for side effects.
- Request signing and nonces if APIs use HMAC.
- Webhook signatures and replay protection.
- Header spoofing such as `X-User`, `X-Role`, `X-Tenant`.
- Service identities and workload permissions.
- Bulk export and pagination abuse.
- Expensive search/filter parameters.
- GraphQL batching/depth if applicable.
- Upload/body size and parsing limits.

### 12.1. Gateway bypass

Attempt direct backend access in staging over authorized network paths. Expected result:
- Backend still verifies identity or accepts traffic only from authenticated gateways.
- Client-supplied identity headers are stripped/ignored.
- Internal routes are not unintentionally public.
- Rate limits and authorization do not reside solely in the frontend.

### 12.2. Business logic abuse

A request can be authenticated and authorized at the route level yet still abuse workflows:
- Creating excessive recovery requests.
- Linking excessive external identities.
- Rapidly adding/removing MFA factors.
- Sending excessive invitations.
- Revoking another user's sessions.
- Repeating actions via retries.
- Swapping destinations after step-up.

Tests must verify quotas, ownership, state transitions, and transaction bindings.

## 13. Bot mitigation and challenges

CAPTCHAs, proof-of-work, device signals, or behavioral detection can raise automation costs, yet are not identity proofs and do not replace authentication.

Test:
- Challenges appear only per policy.
- Challenge responses bind to sessions/actions and expiry.
- Challenge tokens are one-time use.
- Replays are rejected.
- Provider timeouts are never treated as passes.
- Accessibility alternatives exist.
- Challenges do not disclose account existence.
- Attackers cannot reuse one challenge token across multiple accounts/actions.
- Challenge service outages follow degraded policies.
- False positives do not overly block legitimate users.

Do not place CAPTCHAs on every login simply because you can; measure conversion, abandonment, accessibility, and abuse reduction. Challenges need owners, expiry, and telemetry.

## 14. Resource exhaustion and resilience

Authentication consumes CPU for password hashing, network for IdPs/MFA, database for lookups, and storage for challenges/sessions. Abuse prevention tests must evaluate systems under heavy load.

Monitor:
- Request rates and concurrency.
- Password hashing CPU/memory.
- Thread/connection pools.
- Database latency.
- Redis/session store latency.
- MFA provider queues/costs.
- Email/SMS send rates.
- Challenge queues.
- Token introspection/JWKS latency.
- Error rates and legitimate login success.
- p95/p99 latency.

### 14.1. Safe load testing

Use synthetic accounts and test providers. Ramp load in steps with caps and stop conditions. Verify the system holds rate limits, avoids fail-open behavior, avoids retry storms, and continues serving legitimate traffic within capacity targets.

Never load-test real SMS/email providers or external IdPs without approved test tenants/quotas.

### 14.2. Backpressure and bounded queues

When providers slow down, queues must not grow unbounded. Test:
- Maximum queue size.
- Rejection behavior.
- Retry/backoff.
- Dead-letter handling.
- Expired challenge cleanup.
- Per-account send budgets.
- Circuit breakers.
- Recovery when providers come back online.

### 14.3. Fail-open regressions

Dependency outages can silently disable abuse controls. Test unresponsive session stores, rate-limit stores, risk engines, CAPTCHA providers, and MFA providers. Unknown/missing decisions must never turn into permits or challenge passes.

## 15. Observability and security signals

Each test must define expected telemetry:
- Event types.
- Result/reason codes.
- Counters/histograms.
- Alerts.
- Correlation references.
- Owners/runbooks.

Metrics may include:
- `auth_attempts_total` by outcome/method/client class.
- `auth_rate_limited_total` by reason class.
- `credential_stuffing_signal_total`.
- `account_enumeration_probe_total`.
- `mfa_challenge_sent_total` and `mfa_challenge_denied_total`.
- `otp_verification_failed_total`.
- `recovery_request_total` and `recovery_throttled_total`.
- `refresh_token_reuse_total`.
- `session_revoked_request_total`.
- `challenge_provider_latency_seconds`.
- `password_verifier_duration_seconds`.
- `legitimate_login_success_ratio`.

Never use raw emails, passwords, OTPs, tokens, session IDs, or IPs as metric labels. Use enums, aggregates, and pseudonymous references in audit stores.

### 15.1. Detection and response

Detection rules require:
- Baselines.
- Thresholds and minimum sample sizes.
- Windows.
- Grouping dimensions.
- False-positive handling.
- Severities.
- Owners.
- Runbooks.

Never automatically lock accounts based on a single signal like a new IP. Correlate failed attempts, device trust, successful logins, MFA results, recovery events, and action risk.

## 16. False positives and user impact

Strong anti-abuse controls must block attackers while minimizing friction for legitimate users.

Track:
- Legitimate login success ratio.
- False lockout rate.
- MFA challenge completion.
- Recovery completion.
- CAPTCHA abandonment.
- Support ticket rate.
- Time to regain account access.
- Time from throttling to self-recovery.
- Proportion of users challenged due to shared networks/NATs.

Test cohorts:
- VPN/corporate NAT users.
- Users switching between mobile/Wi-Fi networks.
- New devices or app reinstalls.
- Users with accessibility needs.
- Autoscaling service accounts/workloads.
- High-latency regions.

Never lower controls merely because false positives occur; tune dimensions, thresholds, progressive challenges, and recovery paths using data.

## 17. Privacy and data in abuse testing

Abuse testing can generate identifiers, IPs, device signals, and security events. Use synthetic data and govern telemetry.

Principles:
- Never use real accounts/credentials.
- Never log passwords, OTPs, tokens, or reset links.
- Use test run IDs and synthetic principal references.
- Limit test data retention.
- Never send test notifications to real users.
- Mask destinations and do not collect biometrics.
- Clean up test accounts, sessions, keys, and challenges afterward.
- Distinguish test traffic from production security events.
- Control exports and read permissions for test evidence.

If canary testing in production is required, obtain approved scope, time windows, rate caps, owners, kill switches, and notification plans.

## 18. Comprehensive test matrix

| Group | Test case | Expected result |
| --- | --- | --- |
| Password | Brute force above threshold | Throttled/delayed per policy, no session created |
| Password | Spraying across accounts | Pattern detection, global limits, and alerts |
| Password | Synthetic credential stuffing corpus | Abuse controls trigger, false positives measured |
| Lockout | Attacker tries locking victim account | No easy permanent external lockout |
| Enumeration | Existing/non-existent accounts | No easily exploitable response/timing oracle |
| Rate limit | N requests in window | Exact boundary per algorithm |
| Rate limit | N+1 request | Properly throttled |
| Rate limit | Concurrent requests at N-1 | Atomic limit, never exceeds policy |
| Rate limit | Multi-instance/region | Global limit enforced consistently |
| Rate limit | Spoofed forwarded IPs | Trusted proxy model not bypassed |
| MFA | OTP brute force | Attempt limits, expiry, and one-time use |
| MFA | OTP replay | Rejected |
| MFA | Push fatigue | Prompt throttling, deny/report, and alerts |
| MFA | Provider timeout | Never treated as approval |
| MFA | Fallback downgrade | Only policy-accepted factors permitted |
| Recovery | Unknown-account reset request | Generic response |
| Recovery | Reset token replay | Single redemption only |
| Recovery | Concurrent redemption | Atomic consume, one success |
| Recovery | Resend flood | Cooldowns, budgets, and bounded queues |
| Session | Session fixation | ID rotation after login/privilege change |
| Session | Logout/revocation | Session rejected within SLA |
| Token | Refresh token reuse | Detection and family action per policy |
| Token | Wrong issuer/audience | Rejected |
| Token | Revoked token | Rejected |
| Passkey | Challenge replay | Rejected |
| Passkey | Wrong origin/RP ID | Rejected |
| Certificate | Expired/revoked/wrong SAN | Rejected |
| API | Gateway bypass | Backend enforces authentication/authorization |
| API | Tenant/resource ID tampering | Object/tenant mismatch rejected |
| API | Duplicate side effects | Proper idempotency and transaction state |
| Bot | Challenge replay | Rejected |
| Bot | Challenge provider outage | Degraded policy, no fail-open |
| Resilience | Rate-limit store outage | Never drop limits outside approved fallbacks |
| Resilience | Password DB/MFA outage | No fake authenticated sessions created |
| Resilience | Queue saturation | Backpressure, bounded retries, and alerts |
| Privacy | Log/trace/metric scan | No secrets or raw identifiers outside policy |
| UX | Shared NAT/VPN | False positives controlled |
| Recovery | Factor reset | Proofing, notification, and audit |
| Cleanup | End of test | Synthetic state cleaned up per policy |

## 19. Example: multi-layer login abuse testing

A web application uses password login, TOTP, session cookies, and password recovery. The test team provisions synthetic accounts A, B, C and authorized test clients.

~~~mermaid
flowchart TD
    A[Prepare synthetic accounts and test run] --> B[Baseline normal login]
    B --> C[Run bounded password failures]
    C --> D[Run multi-account spray simulation]
    D --> E[Test reset and OTP throttles]
    E --> F[Test concurrent requests and replay]
    F --> G[Test store/provider outage]
    G --> H[Inspect metrics, logs and alerts]
    H --> I[Measure legitimate user impact]
    I --> J[Cleanup and report]
~~~

Scenario:
1. Measure baseline login success and latency.
2. Send wrong passwords below, then above the limit.
3. Run spraying simulations with fake passwords across accounts A/B/C.
4. Verify responses do not disclose account states.
5. Send reset/resend requests in the sandbox and verify cooldowns.
6. Send wrong, expired, used OTPs and parallel requests.
7. Test old sessions post-logout and rotated refresh tokens.
8. Induce rate-limit store timeouts in staging.
9. Verify zero fail-open behavior and bounded queues.
10. Inspect alerts, audits, redaction, and false positives.
11. Clean up accounts, sessions, challenges, and test data.
12. Record results by test run ID and policy version.

### 19.1. Reporting results

Reports should document:
- Scope and environment.
- Policy/config version.
- Test cases and synthetic identity sets.
- Request volumes/concurrency/time windows.
- Expected vs. actual behavior.
- Control bypasses or false positives.
- Latency, availability, and resource impact.
- Telemetry/alert evidence.
- Data cleanup status.
- Owner, severity, and remediation.

Never attach passwords, OTPs, tokens, or session cookies in reports.

## 20. Release criteria

Abuse prevention changes should ship only when:
- Critical abuse cases have clear tests and outcomes.
- Rate limits are atomic and work across multiple instances.
- Account enumeration has no easily exploitable oracle.
- Lockouts do not create easy DoS.
- OTP/reset/session/token replays are rejected.
- MFA fallbacks do not downgrade outside policy.
- Dependency outages do not fail-open beyond approved degraded modes.
- False positives and legitimate-user impact remain within thresholds.
- Metrics, logs, and alerts carry sufficient signals without secrets.
- Recovery and support paths are tested.
- Rollbacks/kill switches and runbooks are ready.
- Synthetic test state is cleaned up.

If bypasses remain that allow account takeover, token/session reuse, or privilege abuse, never mark a control passing simply because a dashboard fires alerts. Address findings by severity and formal owner-backed risk acceptance.

## 21. Review checklist

| Question | Signs of good design |
| --- | --- |
| Is the threat model complete? | Brute force, spraying, stuffing, enumeration, MFA/recovery/session/API |
| Is test scope safe? | Synthetic accounts, staging, rate caps, and kill switches |
| Are rate limits multi-dimensional? | Account, network, client/device, endpoint, and global budgets |
| Are counters atomic/distributed? | Boundary and concurrency tests |
| Are lockouts DoS-resistant? | Progressive delays, expiry, and recovery |
| Is enumeration tested? | Responses, timing, redirects, and side effects |
| Does MFA have abuse controls? | OTP attempts, resends, push fatigue, and downgrades |
| Does recovery have one-time semantics? | Expiry, purpose binding, and atomic consumption |
| Do sessions/tokens have replay tests? | Rotation, revocation, issuer/audience, and nonces |
| Are passkeys/certificates checked? | Origin/RP ID, challenges, signatures, expiry/revocation |
| Do APIs enforce backend checks? | No sole reliance on UI/gateways |
| Are bot challenges bounded? | One-time, expiry, accessibility, and outage policies |
| Is resource exhaustion measured? | Hash CPU, DB, queues, provider costs, and p99 |
| Are false positives measured? | Legitimate login/recovery completion |
| Is privacy protected? | No real credentials or secrets in telemetry |
| Do alerts have owners/runbooks? | Thresholds, sample sizes, severities, and responses |
| Is fault injection executed? | Stores, IdPs, MFA, risk engines, and queues |
| Is cleanup complete? | Test accounts/sessions/challenges/keys purged |
| Are release criteria met? | Critical findings resolved or formally accepted |

### Self-check scenarios

**Scenario 1:** A login endpoint rate-limits only by IP. Is that enough against credential stuffing?

**Answer:** No. Attackers distribute across IPs; combine account, client/device, network, and global resource budgets while avoiding locking out shared-NAT users.

**Scenario 2:** The system locks accounts after several wrong passwords. Attackers send wrong passwords to victims' accounts. What is the risk?

**Answer:** Lockout DoS. Use progressive delays, temporary throttling, risk-based challenges, and safe recovery; never make accounts easy to lock long-term externally.

**Scenario 3:** The OTP provider times out. Can the challenge count as successful so users can proceed?

**Answer:** No. Timeouts are not proof. Use bounded retries or an alternate registered factor accepted by policy.

**Scenario 4:** Two requests redeem the same reset token simultaneously. What is the right outcome?

**Answer:** The token must be consumed atomically; only one request succeeds and the other is rejected.

**Scenario 5:** A request sends an `X-Forwarded-For` header with an arbitrary IP. Should the rate limiter trust it?

**Answer:** Trust forwarded headers only from proxies inside the trusted proxy configuration that overwrite client-supplied values.

**Scenario 6:** A test detects refresh token reuse alongside client retries caused by timeouts. Should all sessions be revoked immediately?

**Answer:** Analyze the token family, rotation state, and retry semantics. Reuse is a strong signal, yet policies must distinguish legitimate races; neither ignore detection nor revoke broadly without basis.

**Scenario 7:** The CAPTCHA provider fails. Should challenges be dropped for all requests?

**Answer:** Not by default. Apply a degraded policy based on action/risk; restrict sensitive requests or use approved alternatives rather than turning provider outages into `allow`.

**Scenario 8:** The dashboard shows a spike in failed logins. Can we conclude it is credential stuffing?

**Answer:** Not yet. Correlate patterns across accounts, networks, clients, password-reuse signals if available, success anomalies, and other events. A spike could also stem from a bad deployment or broken client.

## 22. Key takeaways

**Abuse prevention testing verifies that authentication controls withstand automation, distributed requests, concurrency, and dependency failures while protecting legitimate users.** Testing must cover brute force, password spraying, credential stuffing, enumeration, lockout DoS, OTP/MFA fatigue, recovery abuse, token/session replay, passkeys/certificates, and API business logic.

Rate limits must span multiple dimensions, preserve atomicity, and work across multiple instances. Lockouts, CAPTCHAs, and risk scoring require false-positive tracking; timeouts or missing signals never equal authentication success. Test using synthetic accounts in scoped environments with rate caps and kill switches. Combine metrics, audits, privacy checks, fault injection, and cleanup to prove controls work before release.
