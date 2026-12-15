# Availability, Redundancy, and Handling MFA Service Disruptions

## 1. Why MFA Is Critical Infrastructure

When MFA fails, legitimate users can be locked out of the system, and the organization faces pressure to disable controls to restore work. Operational design must achieve two goals simultaneously: **the authentication service can continue or recover**, and **degradation does not turn into a security bypass path**. This is an architectural, process, and people problem, not just adding more servers.

Distinguish availability across the entire journey: the application requiring MFA, the Identity Provider (IdP), identity source, authenticator store, challenge issuance service, verifier, state database, TOTP time source, WebAuthn verifier, SMS/push providers, and the user's network. One component being up does not mean the end-to-end sign-in flow is working.

## 2. Dependency Layers and Failure Points

Map the dependency graph for each method:

- **TOTP:** protected secret data, system time, clock skew policy, anti-replay state, and login session. Does not depend on the carrier network when generating codes on the device, but still depends on the verification service.
- **SMS/voice:** challenge store + SMS gateway/carrier + delivery time + communication channel, which can fail regionally or suffer SIM swap. The method has limitations in phishing resistance.
- **Push:** challenge issuance service, push provider, user device, callback, session binding, rate limit, and MFA fatigue handling.
- **FIDO2/passkey:** browser/platform authenticator, RP ID/origin, challenge server, public key store, and signature verification. Do not assume WebAuthn is offline just because it does not use SMS.
- **SSO/federation:** upstream IdP, assurance level mapping, downstream session, token validation, JWKS/cache, and federation endpoints.

For each failure point, know its impact, tenant/user scope, monitoring, fallback capability, and stop conditions. Split-brain risk between two regions can be more severe than one region pausing temporarily: if replay state is not synchronized, the same challenge may be accepted twice.

## 3. HA Design and Consistency

You can use multiple replicas/stateless frontends, load balancers with health checks, database clusters, durable queues, multiple provider connections, and standby regions. However, **security state must be consistent**: challenge PENDING/CONSUMED/EXPIRED, secret rotation, factor revocation, session revocation, rate-limit counters, and emergency exceptions must not be decided independently by each replica.

Distinguish synchronous/asynchronous replication, RPO, and data-loss tolerance. If a region has not received a revocation event, failing over may allow a lost authenticator to become valid again. Design failover to block sensitive privileges or require checks against a stronger source of truth during windows where consistency is not guaranteed.

Copies of secrets/credentials must be encrypted, key-controlled, access-restricted, and tested for recoverability; multiple copies must not automatically mean multiple places can read plaintext secrets.

## 4. Fail Closed, Degrade Safely, and Exceptions

**Fail closed:** if MFA cannot be proven at the required level, do not grant a session or sensitive privilege. **Degrade safely:** if the SMS gateway fails, allow users to choose a registered passkey/TOTP accepted by policy, or guide them through a support workflow; do not unconditionally downgrade from strong MFA to password-only.

Classify applications by risk: privileged production access, sensitive data, standard office systems, and non-interactive services. For lower-sensitivity applications, existing sessions may be maintained within policy lifetime; this does not mean creating new unauthenticated-MFA sessions. Offline/cached assurance policies must have a TTL, subject/device binding, and revocation conditions.

Break-glass is a separate process with an owner, approval, logging, privilege limits, expiration, and post-incident review—not a universal "disable MFA" flag.

## 5. Redundancy Strategy Table

| Incident | Symptoms | Safe Recovery Option |
| --- | --- | --- |
| One verifier replica fails | Elevated 5xx on one node | Route to healthy replicas without losing consumed state |
| Challenge DB disconnected | Verification timeouts | Block new grants; restore or fail over to a consistent source |
| SMS provider 503 | Codes delayed/failing | Backoff, another registered channel if policy allows, do not drop MFA |
| Push provider outage | Callbacks not arriving | Clear notice, select another method with sufficient assurance |
| Clock drift | Mass TOTP failures | Check NTP/clock; do not arbitrarily widen the window |
| IdP/JWKS failure | Tokens cannot be verified | Use cached keys per policy or fail closed; do not skip signature checks |
| Cloud region failure | Multiple dependencies lost | Failover with tested replay/revoke/secret consistency |
| Secret store suspected exposed | Credentials at risk | Investigate, isolate, rotate/revoke in a planned sequence |

Do not consider falling back to SMS acceptable redundancy if admin accounts require phishing-resistant assurance.

## 6. RTO, RPO, SLO, and Resilience

Set targets by path and impact: verify API uptime, authentication success rate, p95/p99 latency, challenge expiration, provider delivery rate, fallback rate, user lockout rate, and number of sessions with unsatisfied assurance. Security SLOs must not be "traded" for uptime: zero unauthorized grants is a critical gate.

RTO is the time the organization accepts to restore functionality; RPO is the amount of data loss tolerable during recovery. For revocation or consumed state data, a large RPO can cause security risk; values must be approved by the risk owner, rather than applying a single generic threshold across every system.

Test during peak load, provider 429 throttling, network partitions, clock skew, and concurrent team recovery actions. A three-replica cluster can still be a single point of failure if all replicas share the same database or the same SMS provider.

## 7. Sandbox Recovery Drills

Create a test tenant, accounts, dummy authenticators, and fresh challenges; take a snapshot of the policy version and test database. Drill:

1. Baseline valid MFA verification, proving audit and session binding.
2. Disconnect one replica; reroute without losing challenge state.
3. Send 20 concurrent requests using one OTP during failover; prove only one consumed attempt succeeds.
4. Revoke a factor then simulate an unsynchronized standby region; prove the revoked factor cannot be used.
5. Have the provider return timeout/503; verify the UI responds and does not grant a session.
6. Recover the provider; late callbacks do not resurrect expired challenges.
7. Verify dashboards, alerts, runbooks, decision authority, and recovery time.

Do not perform fault injection directly against production providers or tenants without authorization and a stop plan.

## 8. Incident Response Runbook

**Detection:** identify symptoms, affected tenant/region/method scope, impact level, and sensitive resources. **Containment:** block actions that introduce further risk, protect sessions and secrets, and establish the authoritative state source. **Mitigation:** route traffic or use an approved fallback method with sufficient assurance; do not grant blanket exceptions. **Recovery:** verify revoked/consumed state, clocks, policy, token issuer, and remaining notifications. **Post-incident review:** identify design flaws and improve capacity, tests, alerts, and ownership.

Decision criteria to record: who is authorized to trigger failover; enabling conditions; when to roll back; whether all exceptions expire; and who reviews sessions granted during the outage. When break-glass is activated, privileges, TTL, and auditing must be enforced, not merely documented.

## 9. Evidence and Acceptance Testing

| ID | Test Case | Expected Result |
| --- | --- | --- |
| H01 | One replica fails | Verification continues; same challenge does not double-grant |
| H02 | DB disconnected | Unverified sessions are not granted |
| H03 | Provider sends duplicate callback after recovery | Idempotent; does not create a new grant |
| H04 | Revoke factor before failover | New region does not accept old factor |
| H05 | Existing session when policy increases | Does not bypass step-up via cache |
| H06 | Outage of all weak channels | Approved fallback notice/flow exists; no bypass |
| H07 | Break-glass in lab | Has approval, TTL, scope, and audit |
| H08 | Recovery completed | Alerts clear, queues drain per policy, no audit loss |

Record the timeline against synchronized clocks, correlation IDs, policy versions, challenge states, and secret-scrubbed logs. Do not include OTPs, TOTP seeds, tokens, or recovery codes in reports.

## 10. Exercises

1. Draw a dependency graph for MFA using TOTP, passkey, SMS, and SSO; identify at least five common failure points.
2. Choose a challenge DB failover mechanism and explain how to preserve consumed/revoked state.
3. Compare three options during a provider outage: sufficient-assurance fallback, pausing new grants, and controlled break-glass.
4. Design an SLO dashboard combining availability and security, noting the mistake of measuring only HTTP 200.
5. Write an outage and recovery test case with evidence showing no improper sessions are granted.

**Conclusion:** an available MFA service is a system with reliable authentication and recovery paths—not a system that always allows login regardless of authenticator state.
