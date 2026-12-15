# Recovery Objectives

In an identity authentication system, a **recovery objective** defines the level of service and data state an organization must restore after an incident within a committed timeframe. It answers two core questions: how soon must users be able to authenticate again, and how much recorded data or state change can the system afford to lose at most?

This is part of availability design for the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. Module scope spans credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery. Consequently, recovery must satisfy two conditions: legitimate users can resume access, and the system still verifies identities accurately, enforces policies, rejects revoked credentials, and preserves evidence needed for investigation.

A login service returning HTTP 200 is not necessarily recovered. If it mints tokens with untrusted keys, re-accepts old passwords after a password change, forgets MFA revocations, or skips risk checks, the service may be technically running while having lost security. Recovery objectives must therefore specify **which services are restored, which data must be consistent, which journeys must work, and which security controls must never be lowered**.

## 1. Why Authentication Needs Dedicated Recovery Objectives

Authentication sits at the start of many business journeys. Someone unable to sign in may be locked out of email, source code, HR systems, customer data, or operational tools. An Identity Provider (IdP) outage can disrupt many applications simultaneously, even when the applications themselves are healthy.

Conversely, recovering too hastily from stale data can trigger a security incident:

- Locked or disabled accounts reappear as active.
- Revoked passwords or certificates are accepted again.
- Removed MFA devices reappear after recovery.
- Revoked tokens or sessions remain accepted.
- Policies requiring MFA, device verification, or privilege limits revert to older configurations.
- Login events and credential changes are lost, leaving security teams unable to reconstruct timelines.
- Old token signing keys return to service despite suspected compromise.

Therefore, authentication recovery objectives must balance three requirements:

1. **Availability:** restore critical authentication journeys within acceptable time bounds.
2. **Integrity:** never resurrect revoked identities, credentials, sessions, or access rights.
3. **Verifiability:** retain sufficient logs, timestamps, policy versions, and evidence to confirm the post-recovery system operates properly.

Availability does not mean accepting every request. When signatures, revocation status, or identity assurance cannot be verified, controlled denial is generally safer than ungrounded access.

## 2. Key Concepts to Distinguish

### 2.1. Recovery Time Objective (RTO)

**RTO — Recovery Time Objective** is the maximum target duration an organization sets to restore a service or business capability to a defined operating level after an incident.

For authentication systems, RTO should not measure server boot time alone. Define verifiable completion criteria, such as:

- Regular users can complete sign-in via permitted methods.
- MFA is properly verified and never bypassed.
- Tokens are signed with valid keys and carry accurate issuer, audience, and expiry.
- Applications can verify tokens and check revocation status as designed.
- Latest credential and policy changes remain intact.
- Privileged administration and account recovery flows satisfy corresponding controls.

Organizations must agree on when the RTO clock starts: at actual loss of service, monitoring detection, or incident declaration. Whichever is chosen, document the definition so measurements remain comparable. Separate detection time, decision time, infrastructure recovery time, and business validation time.

Example: an employee login RTO of 30 minutes means that within 30 minutes of the agreed start mark, a defined success threshold of login requests is working again. If the API gateway health check turns green while MFA completion still fails, the business RTO has not been met.

### 2.2. Recovery Point Objective (RPO)

**RPO — Recovery Point Objective** is the maximum acceptable loss of data or state changes, typically expressed as the time interval between the most recent recoverable data point and the time of the incident.

RPO is more than backup minutes. For authentication, identify which event types may be lost and the consequences of losing them.

Examples:

- If a user successfully changes their password at 10:00 and the system restores to 09:55 data, the old password may be accepted again.
- If an admin revokes a certificate at 10:00 and the restored state ends at 09:55, the revoked certificate may be trusted again.
- If a session is revoked after a device is lost and the revocation fails to replicate, the session may remain usable.
- If a single-use recovery code fails to persist its consumed state, the code risks being used twice.

Accordingly, RPO must be defined by **data class and risk level**, never as a single number across the whole database.

An RPO of 0 generally demands synchronous durable writes or an equivalent design guaranteeing that confirmed changes survive a postulated failure domain. It does not automatically mean immunity to every disaster: two synchronous replicas in the same failure domain can still be destroyed together, and a malicious deletion can replicate instantly.

### 2.3. Maximum Tolerable Downtime and Work Recovery Time

**Maximum Tolerable Downtime (MTD)** or **Maximum Allowable Outage (MAO)** describes the longest disruption a business can tolerate before consequences become unacceptable. RTO must stay below this limit and leave time for operational steps after technical recovery.

**Work Recovery Time (WRT)** is the time needed to clear backlogged work after the service comes back up, such as draining event queues, reconciling logins, finishing support requests, or checking pending transactions. In practice, a system may meet RTO while not yet operating normally if large backlogs remain.

### 2.4. How RTO/RPO Differ from SLO/SLA

| Concept | Core Question | Authentication Example |
|---|---|---|
| SLI | What is measured? | Login success ratio, MFA verification latency |
| SLO | What is the desired service level over a measurement window? | 99.9% of valid logins succeed per month |
| SLA | What is the commitment to customers or stakeholders? | Contractual support or credit commitments |
| RTO | After an incident, how fast must it recover? | Restore primary login within 30 minutes |
| RPO | What maximum data loss is acceptable? | Zero loss of confirmed credential revocation events |

SLOs measure ongoing operational quality over a time window; RTO/RPO guide post-incident recovery. A service with a strong steady-state SLO can still have a weak recovery plan.

## 3. Scoping Recovery Accurately

Do not treat the "authentication service" as a single monolith. Decompose it into the capabilities and journeys users or systems depend on.

| Capability | Typical Components | Recovery Conditions to Verify |
|---|---|---|
| Primary login | Auth portal, identity store, credential verifier | Valid accounts sign in via registered methods |
| MFA verification | TOTP, push, security hardware, passkeys | Challenges verify properly; no weaker unapproved bypasses |
| Certificate verification | PKI, CRL/OCSP, trust store | Certificate chains and revocation status can be checked |
| Token issuance | Token service, HSM/KMS, signing keys | Tokens signed with allowed keys and valid claims |
| Session validation | Session store, cookies, refresh tokens, revocation lists | Revoked sessions cannot continue being used |
| Identity federation | SAML, OIDC, OAuth, external IdPs | Issuer, audience, redirect URI, and signatures verify properly |
| Account recovery | Notification channels, additional verification, support systems | Legitimate owners regain access without unauthorized assurance downgrades |
| Privileged administration | Emergency accounts, approvals, logging | Emergency operations work under control and auditing |
| Logging and investigation | Security logs, credential change events, timestamps | Evidence is preserved, retrievable, and reconcilable |

For each capability, document:

- Which users or systems depend on it.
- Which journeys halt if it is lost.
- Required privilege levels and identity assurance.
- Direct and indirect dependencies.
- RTO, RPO, completion criteria, and validation owner.
- Permitted degraded modes, if any.
- Operations that must be paused during recovery.

Model both login flows and security-state mutation flows. For example, login may still work when the email service is down, whereas email-link account recovery cannot. Similarly, issued tokens may remain verifiable during an IdP outage, while minting new tokens or revoking sessions immediately is unavailable. These journeys require distinct objectives.

## 4. Building Objectives from Business Impact and Risk

An RTO/RPO number is meaningful only when tied to concrete consequences. Objectives can be established through the following process.

### Step 1: List Critical Journeys

Start with the journeys users and systems actually perform: employee login, customer login, admin access, service-to-service verification, token issuance, session revocation, and account recovery.

Do not assume all journeys share the same priority. Infrastructure admin logins can block recovery of other services. End-user logins directly affect business operations. Machine-to-machine authentication may be needed for systems to keep exchanging data.

### Step 2: Assess Impact Over Time

Determine what happens when a journey is disrupted for 5 minutes, 30 minutes, 4 hours, or a day. Consider:

- Revenue, operations, and user experience.
- Essential services or time-sensitive operations.
- Incident-handling ability of operations and security teams.
- Count of affected accounts, applications, and regions.
- Regulatory, contractual, and evidence-retention obligations.
- Availability of safe fallback methods.

From this assessment, establish MTD/MAO and set RTO below that limit. Factor in security verification and backlog clearance time.

### Step 3: Classify Data and Operations

For each data type, ask: what happens if the most recent change is lost? Losing display profile changes may be an annoyance; losing revocation state can reopen access. Two data classes cannot share the same RPO merely because they live in the same database.

### Step 4: Define Completion Criteria

Write testable criteria rather than vague descriptions like "service is up." Examples:

- Test account login success rate hits target over a sustained window.
- MFA is enforced per current policy.
- New tokens are signed and verified properly.
- Revoked tokens or sessions are rejected.
- No revoked credential passes the test suite.
- Critical event queues stay within acceptable thresholds.
- Security logs include complete timestamps, sources, and correlation IDs.

### Step 5: Verify Feasibility and Cost

RTO/RPO targets must align with architecture, staffing, vendors, and operating budgets. A multi-minute RTO may require warm/hot redundancy, automated routing, and on-call staff. An RPO of 0 for a data class may require synchronous replication and managing write latency. Choosing targets the architecture cannot meet turns them into paper expectations.

### Step 6: Approve and Review

Business owners accept disruption impact; service owners own technical design; security teams assess loss or rollback risks for security state; operations teams validate runbook executability. Update objectives whenever IdP vendors, token issuance, credential types, deployment regions, user scale, or legal requirements change.

## 5. Choosing RPO by Authentication Data Type

The suggestions below are design principles, not universal defaults. Specific objectives must follow the threat model, business impact, and technical capabilities.

| Data or State Class | Consequence if Restored Without Latest Updates | RPO Direction |
|---|---|---|
| Lockout, account disable state | Blocked accounts could become active again | RPO of 0 or guarantees that latest state applies before granting access |
| Password changes, password revocations | Old passwords could be accepted again | RPO of 0 for confirmed changes, or force credential resets on affected accounts before opening access |
| MFA/passkey/trusted device enrollment/removal | Old or weaker devices could be trusted again | Very low RPO; latest state must be reconciled before authentication |
| Certificate and key revocation | Revoked certificates or keys could be accepted | Requires synchronous or strongly consistent independent revocation checks |
| Session and refresh token revocation | Revoked sessions could keep living | RPO of 0 for high-impact revocation state, or short token lifetimes with reliable revocation |
| Authentication and authorization policies | MFA rules or privilege limits could roll back | RPO of 0 or block privilege grants until current policies are restored |
| Single-use recovery codes and used state | Codes could be reused | RPO of 0 on code consumption |
| Counters, nonces, and anti-replay state | Old challenges or messages could be replayed | Never restore expired nonces to usable state; generate fresh nonces and preserve consumption state |
| Non-sensitive identity profiles | Display details or minor attributes may be stale | Longer RPO acceptable if it does not affect authentication decisions |
| Audit logs and security events | Loss of investigative evidence, unable to reconcile | Near-0 target for critical events; use independent tamper-evident log stores |
| Telemetry and aggregate metrics | Missing analytics data | Longer RPO acceptable depending on purpose |

### 5.1. Revocation State Must Take Priority

A key design rule: **restoring older data must never resurrect revoked access.**

This can be enforced via one or more approaches:

- Store revocation events separately from the primary database.
- Record security changes in an append-only log or tamper-evident store.
- Use monotonically increasing credential or policy versions to detect rolled-back data.
- After recovery, reconcile lists of locked accounts, revoked credentials, disabled keys, and terminated sessions.
- If the latest revocation state cannot be proven, temporarily deny high-risk access grants until reconciliation finishes.

Another strategy binds tokens to timestamps of security changes. For example, an application can reject tokens issued before an account disable timestamp or before the current credential version. This works only if timestamps and versions are durably persisted, distributed to verification points, and immune to backup rollback.

### 5.2. Watch Anti-Replay State Carefully

One-time-code MFA, passkey challenges, and nonce-based authentication protocols track consumed state. A used challenge must not become replayable simply because the system restored an older snapshot.

For TOTP, systems typically prevent accepting the same code within the same time window per policy. For WebAuthn/passkeys, challenges must be freshly generated, bound to the transaction session, and strictly single-use. Authenticator signature counters can provide an anomaly signal in some scenarios, but should not be treated as the sole anti-replay mechanism across all passkeys; some synced authenticators may not provide useful monotonically increasing counters.

After recovery, do not resume in-flight challenges. Expire incomplete authentication transactions and ask users to start over.

## 6. Architectural Design to Meet Objectives

### 6.1. Redundancy Across Failure Domains

Redundancy must span real failure domains. Two servers in the same rack do not survive rack failure; two regions sharing a single admin account or root key do not survive admin privilege compromise; two replicas in the same region do not survive regional loss.

Depending on objectives, options include:

- **Active-active:** multiple regions serve traffic simultaneously. Can cut failover time, though consistency, routing, and write conflicts must be solved.
- **Active-passive:** standby region waits to take over. Simpler in some architectures, though detection, failover, and data verification times must be measured.
- **Warm standby:** standby runs partial capacity, scaling up or finishing sync before serving full traffic.
- **Backup and restore:** restore from backups. Suits certain disasters or slowly changing data, though RTO is usually longer.

No model is automatically best. Choose based on RTO/RPO, consistency needs, cost, on-call skill, and testability.

### 6.2. Data Replication and Consistency

Synchronous replication supports very low RPO at the cost of higher latency and inter-domain connectivity dependence. Asynchronous replication lowers primary transaction latency, though recent changes can be lost on regional switchover.

For critical security state, consider:

- Confirming revocations or credential changes only after durable persistence per policy.
- Using monotonically increasing versions or event journals to detect stale data.
- Distinguishing write failures from read failures; never automatically accept sensitive requests when anti-replay state cannot persist.
- Setting replication lag thresholds and alerting before RPO is breached.
- Resolving split-brain: two regions accepting independent writes can produce diverging identity states.
- Recording data provenance and last sync timestamps so runbooks pick informed recovery points.

### 6.3. Recoverable and Tamper-Resistant Backups

Backups have value only when restorable. For identity data and authentication configurations, maintain:

- Encrypted backups with access separated from day-to-day operational permissions.
- Immutable backups or protections against unauthorized deletion/modification.
- Copies in independent failure domains or administrative accounts.
- Version history of configurations and policies.
- Checks for integrity, decryptability, and readability.
- Periodic restore drills in isolated environments.

Protect backup encryption keys too. A complete backup that cannot be decrypted when the primary KMS/HSM fails does not meet RTO.

### 6.4. Signing Keys, HSM, and KMS

Token signing keys are especially sensitive. Restoring the wrong key can cause the system to issue untrusted tokens or prevent applications from verifying valid tokens.

Design must define:

- Which keys are active, which verify only older tokens, and which are revoked.
- Who is authorized to activate, export, back up, or restore keys.
- Key recovery procedures inside HSM/KMS and multi-party approvals where appropriate.
- How JWKS or public certificates distribute to verifiers.
- Key rotation overlap windows.
- Handling tokens issued prior to regional switchover.
- Response procedures if private key compromise is suspected.

Never simply copy private keys into config files for "easy recovery." Keys belong inside protected boundaries with access controls, auditing, and rehearsed recovery workflows. If a key is suspected compromised, prioritize revocation and rotation per incident plans; never restore an old key just to bring the service back faster.

### 6.5. Tokens and Sessions

Token recovery covers both issuance and verification:

- Issuer, audience, signing algorithm, and token lifetime must be accurate.
- Verifiers must hold proper public keys and reject weak or disallowed algorithms.
- Old tokens must not become valid again after recovery.
- Revoked refresh tokens must remain rejected.
- Session cookies require secure attributes and proper lifetime policies.
- Revocation lists or security versions must synchronize to verification points.
- If revocation status cannot be verified, apply risk-based restrictions rather than assuming all tokens remain valid.

Self-contained tokens can be verified without querying the session store on every request, making immediate revocation harder. Designs may use short lifetimes, revocation lists, account versions, or introspection as needed. Recovery objectives must account for revocation propagation lag, not just IdP restore time.

### 6.6. External Dependencies

An authentication flow can depend on DNS, load balancing, system clocks, networks, HSM/KMS, MFA providers, email/SMS, federated IdPs, or risk evaluation services. Document which dependencies are mandatory and which have substitutes.

System clocks must stay synchronized because tokens, certificates, TOTP, and assertions expire. Clock drift can lock out valid users or widen acceptance windows for stale messages.

If an external IdP goes down, the system may need to wait for the vendor, fail over to a backup IdP, or maintain existing sessions only. Each choice carries distinct risks. Never switch automatically to an alternate provider without verifying issuer, keys, policies, linked identities, and redirect configurations.

## 7. Account Recovery as a Separate Objective

In authentication, "recovery" also refers to a user regaining access after losing a password, phone, or security key, or losing MFA factors. This is **account recovery**, distinct from disaster recovery of the service. Both may be triggered by the same incident, yet require separate objectives and controls.

Account recovery objectives must answer:

- How quickly must a legitimate user regain access?
- What evidence suffices to prove account ownership?
- Is post-recovery assurance equivalent to pre-incident assurance?
- Are waiting periods or extra approvals required?
- Which sessions, tokens, and authenticators must be revoked?
- Over which channels are the user and security team notified?
- Is the recovery action logged and investigable?

### 7.1. Maintaining Multiple Safe Recovery Methods

An account can register multiple passkeys, security keys, or independent MFA methods. Single-use recovery codes help users regain access after losing a device, provided they have strong entropy, secure storage, one-time display on creation, single-use enforcement, and attempt limits.

Email or SMS channels can help in some contexts, but should never be assumed equivalent in assurance to passkeys or security keys. Emails can be compromised; phone numbers can be SIM-swapped or recycled. Assess the risk of each method and never automatically downgrade privileged accounts to weaker channels just to meet recovery time targets.

### 7.2. Controlled Recovery Workflow

A sample workflow may include:

1. Accept the request and apply rate limits to curb guessing or spam.
2. Collect risk-appropriate evidence, such as a backup authenticator, recovery code, trusted device, or suitable identity proofing.
3. Evaluate anomaly signals: new devices, unusual locations, recent contact changes, or high-privilege accounts.
4. Require extra approvals or waiting periods for high-risk actions.
5. Revoke lost authenticators, active sessions, and refresh tokens as needed.
6. Enroll a new authentication method through a bound verification flow.
7. Send notifications over previously verified channels when possible.
8. Log requester, approver, evidence, timestamp, changes, and outcome.

Never rely on guessable security questions, public information, or a single support phone call as the sole proof for sensitive accounts. Support personnel sit inside the trust boundary and need anti-spoofing procedures, least privilege, policy-compliant call/ticket logging, and independent approvals for privileged actions.

### 7.3. Defining Post-Recovery Assurance

After recovery, not every action needs to unlock immediately. Temporary restrictions can apply to changing billing info, adding authenticators, creating API keys, or elevating privileges. Waiting periods must match risk and be clearly explained to users.

Crucially, recovery must never become a shortcut around MFA or identity proofing. If a new method provides lower assurance, enforce corresponding limits until stronger verification completes.

## 8. Safe Degraded Mode Before Full Recovery

Not every component recovers simultaneously. A degraded mode can maintain partial service while preserving trust boundaries.

Examples:

- Let applications keep verifying unexpired tokens with distributed public keys while the IdP temporarily cannot mint new tokens.
- Let users continue low-risk sessions briefly, requiring re-authentication before sensitive actions.
- Allow normal user logins while pausing privilege changes, new authenticator enrollment, or admin actions.
- Switch service authentication to pre-issued, controlled backup credentials.
- Pause account recovery if identity-proofing channels become untrustworthy.

Every mode requires activation triggers, user scope, permitted privileges, expiry, approver, and exit criteria. Never run degraded modes indefinitely.

Follow these principles:

- **Fail closed** when signatures, revocation state, identities, or policies cannot be verified for a sensitive action.
- **Degrade safely** when privileges and duration can be bounded while keeping sufficient verification grounds.
- **Fail open** only as an evaluated, tightly bounded exception with approval and auditing; never use it as a default path to availability.

### 8.1. Emergency (Break-Glass) Accounts

Some organizations need emergency accounts to recover the IdP or admin systems when primary login fails. These accounts must be prepared upfront with least-privilege scope, credentials stored in an independently controlled vault, and appropriate approval/monitoring controls.

After each use:

- Verify the reason and actor.
- Reconcile account logs against system changes.
- Rotate credentials if required by policy.
- Revoke temporary sessions and credentials.
- Confirm the account returns to normal protection.

Break-glass accounts should not be shared accounts lacking operator attribution, nor fully dependent on the very IdP being recovered.

## 9. Example Set of Objectives

Suppose an organization runs an IdP for employees, internal apps, and machine-to-machine services. The table below illustrates how to state objectives; real figures must be validated through business impact analysis and drills.

| Journey | Illustrative RTO | Illustrative RPO | Completion Criteria |
|---|---|---|---|
| Employee login | 30 minutes | 0 for confirmed credential and policy changes | Login and MFA work per current policy |
| Privileged admin login | 15 minutes | 0 for lock, revocation, and authorization state | Strong-factor login; approval and auditing active |
| Existing token verification | 10 minutes | No loss of lock and revocation state | Valid tokens verify; revoked tokens rejected |
| New token issuance | 30 minutes | 0 for signing key status and issuance policy | Valid keys, accurate claims, old keys handled per plan |
| Session revocation | 5 minutes | 0 for critical revocation events | Verifiers receive revocation status within bounds |
| User account recovery | 4 hours | 0 for consumed recovery codes and revoked authenticators | Users verified and enroll new factors safely |
| Critical security logs | Per investigation targets | Near 0 | Critical events retrievable and reconcilable |

Suppose the primary region fails at 10:00. The standby region has identity data synced up to 09:59:58, yet an account revocation event at 09:59:59 never reached standby. If the system relies solely on the data replica, that account could reopen. A safe design detects unsynced revocation state, queries an independent revocation source, or holds related access grants until reconciliation finishes.

In this example, meeting login RTO does not mean letting every account sign in immediately. Completion criteria also include preserving the latest security state. When the revocation list cannot yet be verified, the system may restore partially, restrict certain journeys, and proceed once sufficient evidence arrives.

### 9.1. Example Configuration Representation

The configuration below illustrates storing objectives alongside acceptance criteria. It is not a drop-in deployment config; field names, values, and thresholds must be standardized for real systems.

~~~yaml
service: workforce-authentication
objectives:
  primary_login:
    rto: 30m
    rpo:
      credential_changes: 0s
      authentication_policy: 0s
    completion:
      - valid_user_can_complete_mfa
      - current_policy_is_enforced
      - revoked_credentials_are_rejected

  privileged_login:
    rto: 15m
    rpo:
      account_disable_state: 0s
      role_and_permission_changes: 0s
    completion:
      - strong_authentication_is_available
      - privileged_actions_are_audited

  session_revocation:
    rto: 5m
    rpo:
      revocation_events: 0s
    completion:
      - revoked_sessions_are_rejected_by_all_required_verifiers

  account_recovery:
    rto: 4h
    assurance:
      - identity_evidence_is_checked
      - lost_authenticators_are_revoked
      - new_authenticator_is_bound_to_verified_account
    completion:
      - user_is_not_downgraded_below_approved_assurance
      - recovery_event_is_auditable
~~~

An RPO of 0 in this example is a design requirement for critical security mutations. Implementation teams must prove how that requirement is met via durable storage, replication, reconciliation, or access-blocking controls. Writing the number in YAML does not create consistency on its own.

## 10. Incident Recovery Workflow

A solid runbook guides operations through orderly recovery without skipping security controls. The workflow can be organized into the following phases.

### Phase 1: Detection and Containment

- Confirm scope: one region, one component, entire IdP, or an external vendor.
- Distinguish availability faults from intrusion or data tampering indicators.
- Record impact start time and incident declaration time per the RTO definition.
- Block uncontrolled admin writes or changes if split-brain is a risk.
- Preserve relevant logs, snapshots, and evidence.

If attacker write access is suspected, do not immediately replicate the current state to a clean region. First identify a trustworthy recovery point and verify integrity.

### Phase 2: Selecting Strategy and Recovery Point

- Decide between failover to standby or restore from backup.
- Check last sync timestamp and lag against RPO.
- Inspect independent revocation state, policy versions, and recent credential changes.
- Determine which signing keys remain permitted and which must be revoked.
- Determine which journeys can reopen and which must stay paused.

Never choose a snapshot solely because it is the newest. The newest snapshot may contain corrupted data or unauthorized configuration changes.

### Phase 3: Dependency-Ordered Recovery

Exact order varies by architecture, but typically confirms foundations such as DNS, networking, system time, HSM/KMS, data stores, identity services, and token verifiers. Key and policy restoration must follow approved procedures before reopening token issuance, login, and credential-change flows.

Dependent services must receive accurate issuer configs, public keys, endpoints, and revocation state. Avoid leaving some regions verifying with stale JWKS while another region switches to a new key without a transition plan.

### Phase 4: Reconciling Security State

Before opening full traffic, verify:

- Locked or disabled accounts.
- Revoked passwords, certificates, passkeys, and authenticators.
- Revoked sessions, refresh tokens, and API keys.
- MFA policies, privileges, and access conditions.
- Active signing keys and revoked keys.
- Consumed recovery codes.
- Pending authentication challenges; expire any challenge whose state cannot be proven.
- Event logs and deltas between primary and standby regions.

If a critical state group cannot be reconciled, limit service reopening accordingly. For example, token verification may open for selected apps while admin privilege grants stay locked.

### Phase 5: End-to-End Journey Validation

Use test accounts representing user groups and privilege tiers. Test both allow and deny cases:

- Valid accounts sign in via expected methods.
- Users must complete MFA when required by policy.
- Old passwords are rejected after password changes.
- Removed or revoked authenticators are rejected.
- Tokens with wrong issuer, audience, signature, or expiry are rejected.
- Revoked sessions cannot continue access.
- Unprivileged users cannot access privileged resources.
- Account recovery flows require proper evidence and log completely.
- Security events reach the logging system.

Infrastructure health checks are only part of validation. Test the entire journey from user entry point to where applications decide to permit or deny.

### Phase 6: Controlled Traffic Ramp and Monitoring

Open traffic by cohort or region if architecture permits. Track success rates, signature verification errors, MFA latency, revocation sync lag, anomalous logins, and system load.

Keep high-risk operations restricted until responsible owners verify state. Record when each journey recovers to measure per-journey RTO instead of a single system-wide timestamp.

### Phase 7: Post-Recovery Reconciliation

- Drain event queues and pending requests under idempotency rules.
- Identify changes potentially lost within the RPO window.
- Inspect tokens or sessions that may have been accepted during disruption.
- Notify affected users and require factor re-enrollment where needed.
- Reconcile logs across regions and dependent systems.
- Record actual RTO/RPO, unmet criteria, and remediation items.

## 11. Measuring and Testing Objectives

RTO/RPO attainment cannot be claimed from architecture docs alone. Measure them in drills and real incidents.

### 11.1. Metrics to Track

| Group | Example Metrics | Purpose |
|---|---|---|
| Login | Valid login success rate, p95/p99 latency | Detect primary journey degradation |
| MFA | Completion rate, provider errors, response time | Separate IdP errors from second-factor failures |
| Tokens | Issuance/verification rates, signature errors, issuer/audience errors | Confirm issuance and verification paths |
| Revocation | Revocation event propagation lag, un-updated verifiers | Monitor risk of stale sessions continuing |
| Replication | Replication lag, write errors, last sync timestamp | Evaluate actual RPO |
| Recovery | Time from impact to end-to-end journey working | Evaluate actual RTO |
| Keys | HSM/KMS status, signing errors, key access errors | Confirm usable valid keys |
| Auditing | Log latency, missing events, timestamp skew | Preserve investigative capability |

Do not measure averages alone. Tail distributions like p95/p99 and error rates segmented by region, vendor, MFA method, or user group expose issues that averages hide.

### 11.2. Scenario-Based Drills

Test at least these scenarios:

- Loss of an authentication server.
- Loss of a region or cross-region connectivity.
- Identity store unavailable.
- HSM/KMS or key access path failure.
- Unresponsive MFA or email provider.
- DNS or system clock drift.
- Replica lag exceeding RPO.
- Backup restore after unauthorized deletion or tampering.
- Compromised signing key detection and rotation.
- Revocation event failing to replicate to standby.
- Widespread MFA device loss among users.

In every drill, record timestamps, decisions, actions, errors, test results, and per-journey recovery times. Also test denial conditions to ensure the system did not become "easier to log into" after recovery.

### 11.3. Criteria for a Passing Drill

A drill passes only when:

- Target journeys recover within defined RTO.
- Critical data stays within RPO.
- Current revocation state and policies remain intact.
- Keys and tokens verify strictly per rules.
- No unapproved MFA bypasses or assurance downgrades appear.
- Required logs and evidence are preserved.
- Operations staff can execute runbooks using prepared permissions and docs.
- Remaining dependencies and limitations are tracked as owned action items.

## 12. Common Mistakes

**Setting RTO only for servers.** Running servers do not prove login, MFA, token issuance, and session revocation work. Measure end-to-end business journeys.

**Using one RPO for all data.** Display profiles, audit logs, revocation state, and signing keys carry different consequences on data loss. Classify by risk.

**Checking only whether backups exist.** Backups can be corrupt, lack decryption keys, or mismatch software versions. Test restores and verify results.

**Assuming synchronous replication solves every risk.** Synchronous replication also replicates errors or malicious actions. You still need immutable copies, access controls, and trustworthy restore points.

**Restoring old snapshots without reconciling revocations.** This can reopen blocked accounts, credentials, or sessions. Latest security state must be reconciled before granting access.

**Overlooking signing keys and HSM/KMS.** Having identity data without valid keys cannot safely mint tokens. Key recovery requires separate drills.

**Using fail-open to boost availability.** Allowing access when signatures, identities, or policies cannot be verified turns an availability incident into a breach.

**Conflating account recovery with disaster recovery.** Account recovery verifies a user and preserves assurance; service recovery restores infrastructure and data. Both need dedicated objectives and workflows.

**Ignoring external dependencies.** An IdP may be healthy while DNS, HSM, MFA providers, or system clocks fail. Dependency maps must cover the entire request path.

**Skipping attack-scenario drills.** Testing only server crashes misses data deletion, key leaks, policy tampering, or lost revocation state.

## 13. Design Checklist

Before approving recovery objectives for an authentication system, confirm:

- [ ] Journeys for login, MFA, tokens, sessions, identity linking, and account recovery are inventoried.
- [ ] Every journey has a clear owner, criticality, and completion criteria.
- [ ] RTO has standardized start marks, end marks, and measurement methods.
- [ ] RPO is assigned by data class and security operation.
- [ ] Account locks, credential revocations, session revocations, and policies cannot unintentionally roll back.
- [ ] Signing keys, HSM/KMS, JWKS, and key rotation have recovery plans.
- [ ] DNS, networking, system time, MFA, and external IdPs appear in the dependency map.
- [ ] Immutable backups (or equivalents), independent access controls, and decryptability tests exist.
- [ ] Degraded modes define scope, duration, privileges, and exit criteria.
- [ ] Break-glass accounts are controlled and do not depend wholly on the service being recovered.
- [ ] Account recovery workflows preserve identity assurance and log completely.
- [ ] Runbooks include revocation reconciliation and test both allow and deny cases.
- [ ] Drills have measured actual RTO/RPO and produced owned remediation items.

## 14. Conclusion

Recovery objectives for authentication must specify recovery times, acceptable data points, and safety conditions for reopening each journey. RTO states how soon the system must resume; RPO states which changes may be lost; acceptance criteria prove recovery did not weaken identity verification, policies, revocation state, or auditability.

Good design starts with business journeys, classifies data by security impact, protects keys and revocation state, and validates through drills. When an authentication decision cannot yet be proven trustworthy, the system must restrict privileges or temporarily deny sensitive actions. Recovery is complete only when legitimate users can resume work and the system still knows accurately who is permitted access, with which credentials, and under which policies.
