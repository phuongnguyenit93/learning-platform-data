# Credential Stuffing Scenario

Credential stuffing is an attack in which adversaries attempt to log in using username-and-password pairs leaked from other services. They rely on users' habit of reusing passwords to locate accounts that still accept the same credentials. Traffic may originate from diverse IP addresses, devices, and networks, making detection based solely on a single IP source or a simple attempt threshold unreliable.

This case study models an e-commerce service with email-and-password login. The goal is to detect credential stuffing, limit account takeover, protect users, and preserve secure password verification. All figures, service names, and timelines here are hypothetical for learning purposes; they do not represent any real incident.

## Learning Objectives

After completing this scenario, learners will be able to:

- Distinguish credential stuffing from brute force and password spraying.
- Recognize anomalous signals across account, access source, device, and login session dimensions.
- Combine rate limiting, risk checks, MFA, and session controls to reduce takeover risk.
- Explain the role and limitations of password hashing when passwords are reused.
- Respond to an incident without disclosing additional account information or causing mass false-positive lockouts.
- Assess impact, monitor recovery, and derive verifiable long-term improvements.

## Hypothetical System Context

A hypothetical service named May Market has 1.2 million customer accounts. Users log in with email and password; certain sensitive actions require MFA or re-verification. The service runs across multiple regions with CDN/WAF, an API gateway, an authentication service, an account database, and a session management system.

Normal login flow:

1. The browser or app submits credentials over HTTPS.
2. Edge checks rate limits and available risk signals.
3. The authentication service normalizes the account identifier per its policy and looks up the verifier and account status.
4. The service verifies the password using the algorithm and parameters attached to the verifier.
5. Upon successful verification, the MFA/risk engine policy decides whether additional verification is needed.
6. The service issues a session or token; events are recorded with secret-redacted metadata.

Password verifiers are stored using dedicated password KDFs. In this hypothetical scenario, most newer accounts use Argon2id; an older cohort still uses bcrypt. Each verifier has a unique salt. Some environments use a pepper protected in KMS; logs record only the key version identifier, never the pepper value.

## Distinguishing Login Attack Patterns

Attack types can co-occur yet exhibit distinct traits:

| Type | Typical Behavior Pattern | Objective |
|---|---|---|
| Brute force | Trying many passwords against one account or a small group of accounts | Find the right password by guessing |
| Password spraying | Trying a few common passwords across many accounts | Evade per-account failed-attempt lockout thresholds |
| Credential stuffing | Trying username/password pairs likely leaked elsewhere across many accounts | Exploit passwords reused by users |

Credential stuffing typically has a high failure rate while still yielding some successful logins. A single successful login does not prove the user is legitimate: credentials may be reused, the device may be new, and the location may be unusual. Conversely, logging in from a new IP or new device does not automatically prove an attack.

## Incident Scenario

On a weekday morning, operations notices failed login attempts climbing rapidly while homepage traffic remains nearly normal. Login attempts arrive from numerous networks and geographic regions. Thousands of distinct accounts are probed within the same window; a small percentage log in successfully, followed by requests to view shipping addresses and change contact details.

Initial signals:

| Hypothetical Metric | 7-Day Baseline | During Incident |
|---|---:|---:|
| Login attempts/minute | 1,800 | 18,500 |
| Failure rate | 4.5% | 91% |
| Unique accounts probed per 10 minutes | 420 | 8,900 |
| Success rate | 95.5% | 9% |
| MFA challenges on risky logins | 2% | 27% |
| Accounts showing anomalous access signs | Stable | Rising rapidly |

These are example aggregate figures, not universal detection thresholds. A service experiencing peak season, a marketing campaign, or an app update can see legitimate fluctuations. Always compare against baselines segmented by hour, day of week, region, platform, and user cohort.

The response team forms a working hypothesis of credential stuffing because many accounts are targeted with a high failure rate, distributed sources, and subsequent sensitive actions after some successes. The team does not conclude from a single signal; they correlate authentication logs, session history, MFA events, and user signals.

## Detection Signals and Correlation

Effective detection combines multiple dimensions. One IP may serve many legitimate users, and an attacker may distribute traffic across many sources. Never lock accounts based on a single metric alone.

### At the Account Level

Monitor:

- Failed login counts across multiple time windows.
- Count of newly observed network sources, devices, or user agents.
- Account-level success/failure ratio relative to history.
- Unusual successful logins immediately following bursts of failures.
- Changes to email, phone number, address, payment method, or recovery details after a risky login.
- Unusual password reset requests, MFA additions, or MFA removals.
- Multiple new sessions or refresh tokens appearing in a short period.

Never put raw emails or usernames in metric labels. Use pseudonymous identifiers or access-controlled aggregate keys; avoid hashing usernames with an unkeyed algorithm since identifiers are easily reversed.

### At the Source and Network Level

Track login attempt rates, distinct accounts probed, failure ratios, distribution across ASNs/regions, and deviations from baseline. IP reputation signals can inform decisions, but should never be the sole evidence. Mobile networks, corporate NATs, legitimate VPNs, and privacy proxies cause many users to share sources.

### At the Device and Session Level

Registered device signals, secure cookies, app instances, prior session context, and client stability can be used. These signals must be evaluated for privacy, accuracy, and spoofability. User agents or fingerprints are not trustworthy identities.

After a successful login, inspect subsequent behavior: recovery detail changes, device additions, API token creation, bulk data exports, or high-risk operations. Never inspect only the login request while ignoring post-login actions.

### Example Secret-Redacted Event

An authentication event can record metadata under a unified schema:

```json
{
  "event": "auth.login",
  "timestamp": "2026-11-29T02:15:00Z",
  "account_ref": "acct-pseudo-7f2a",
  "source_group": "network-risk-medium",
  "device_ref": "device-pseudo-91c0",
  "client_type": "web",
  "outcome": "failure",
  "reason_class": "credential_mismatch",
  "kdf_profile": "argon2id-v3",
  "latency_bucket": "100-250ms",
  "mfa_required": false,
  "request_id": "req-pseudo-183a"
}
```

Never log passwords, request bodies, full verifiers, salts, peppers, session tokens, refresh tokens, or reset tokens. The `reason_class` field must use a safe bounded taxonomy containing no user-supplied content. For deeper investigation, use an access-controlled evidence store with appropriate retention.

## Incident Analysis Using Hypothetical Data

Within the first 20 minutes, analysts observe 8,900 unique accounts probed across many sources. Individual sources show low-to-moderate volume, yet system-wide targeted account counts are abnormally high. Some accounts record successful logins from unseen devices, immediately followed by requests to update contact information.

The team tests competing hypotheses:

| Hypothesis | Evidence to Check | Interpretation |
|---|---|---|
| Application bug causing login failures | New client release, uniform errors, identical reason codes | If aligned with a release timestamp, rule out system regressions before attributing an attack. |
| Authorized test campaign | Marketing schedule, test traffic, approved test accounts | Confirm owner and test account range; do not broadly exempt from monitoring. |
| Focused brute force | Many passwords tried against one account or a small set | Differs from testing many pairs across a huge set of accounts. |
| Password spraying | A few common passwords tried across many accounts | Check patterns against internal secret categories without writing passwords into reports. |
| Credential stuffing | Many credential pairs across many accounts, distributed sources, occasional successes, and anomalous post-login actions | Confidence rises when multiple independent signals align. |

After ruling out a registered test run and a minor regional client bug, remaining patterns match credential stuffing. The team opens a high-severity incident per internal procedure because evidence shows unauthorized access to some accounts.

## Phased Incident Response

### 1. Confirm and Establish Coordination

The incident commander defines initial scope and designates engineering, security, customer support, and communications leads. Record detection timestamp, alert source, hypotheses, confidence level, and decisions made.

Preserve required logs per evidence preservation procedures. Work on controlled copies with least-privilege access and audit trails. Never export password lists, full hashes, or tokens into spreadsheets for analysis.

### 2. Reduce Malicious Traffic

Apply layered controls tuned to observed signals:

- Enforce rate limits by account and source with short and long windows.
- Combine global, regional, device, and risk-tier limits.
- Add selective friction such as CAPTCHAs or step-up challenges on credible risk signals.
- Apply progressive delays or reasonable temporary login throttling.
- Block sources with strong abuse evidence while avoiding broad ASN or country blocks based solely on failure rates.
- Bound concurrency and enforce admission control so KDF work cannot exhaust CPU/RAM.
- Monitor false positives and provide a support path for affected users.

Avoid hard account lockouts triggered purely by failed logins. Attackers can intentionally lock out legitimate users. If an account needs restriction, use time-bound temporary limits, additional verification, and clear recovery paths.

### 3. Protect Risky Successful Logins

Evaluate successful logins using risk scores and post-login signals. Require MFA step-up, re-authentication before sensitive actions, or temporary holds on high-risk operations. Never treat MFA as an excuse to drop monitoring; MFA fatigue, phishing, or weak recovery flows can still be exploited.

If account compromise is confirmed:

- Revoke associated sessions and refresh tokens.
- Increment the account's security version or credential version to invalidate older tokens where architecture supports it.
- Require re-verification before changing email, phone number, or payment methods.
- Audit newly added devices, new tokens, and post-login actions.
- Preserve event history for impact investigation.

Revocation must be verified across all regions and session-consuming services. Clearing browser cookies alone does not ensure server-side token invalidation.

### 4. Targeted Password Resets

Do not force all 1.2 million accounts to reset simply because a login probe occurred. Scope cohorts using evidence: accounts with suspicious successful logins, anomalous post-login behavior, credential exposure indicators, or confirmed risk tiers.

The reset flow must:

- Use high-entropy random tokens stored as hashes and usable only once.
- Have a short lifetime bound to the specific account and reset purpose.
- Avoid disclosing account existence via content or timing.
- Never write tokens to logs, analytics, or uncontrolled referrer URLs.
- Revoke or invalidate reset tokens after use and handle existing sessions per policy.
- Notify users via verified contact channels; stay alert for recent email changes made during risky sessions.

If a broad reset is unavoidable due to severe compromise evidence, plan capacity, customer support, notifications, and inactive account handling. Never trigger a massive reset wave without load-testing email delivery, KDFs, queues, and recovery paths.

## What Role Does Password Hashing Play?

Credential stuffing exploits passwords users have reused elsewhere. If an email/password pair leaked from another website, an attacker can submit it directly to May Market without ever stealing May Market's verifier database. Therefore, strong password hashing cannot prevent attackers from testing valid credentials against the online endpoint.

Password hashing remains critical if the service's own verifier database is accessed without authorization. Unique salts make each verifier distinct even when users pick the same password; KDFs with computational and/or memory cost raise offline guessing expense; and a separately protected pepper can add defense-in-depth if the database leaks while the key remains safe.

Principles to uphold:

- Use a purpose-built password KDF, preferring Argon2id where environment and library support are strong; other choices must follow approved baselines.
- Generate a unique random salt per verifier using a CSPRNG.
- Store algorithm and parameter metadata in a versioned format to support verification and upgrades.
- Protect any pepper separately from the database; maintain key versioning, rotation, and recovery plans.
- Never store plaintext passwords, never use reversible encryption for password recovery, and never log secrets.
- Bound verifier size and parameters before calling the KDF to prevent resource exhaustion.
- Rehash only after successful password verification; never re-hash legacy verifier strings to simulate an algorithm switch.
- Maintain consistent input handling across UTF-8, Unicode, and long-password limits.

Never lower KDF parameters simply to absorb an attack spike. If the login endpoint saturates, prioritize admission control, rate limiting, bounded queues, controlled scaling, and shedding malicious traffic. Any parameter change must undergo security review and formal approval.

## Handling Verifiers Across Multiple Profiles

In this hypothetical scenario, some accounts still use bcrypt. The authentication service must verify according to each verifier's metadata and create new verifiers exclusively under the current profile. Never assume every record in the database has already moved to Argon2id.

After a successful bcrypt login, the service can rehash to Argon2id provided:

1. The bcrypt verification library and its input semantics have been audited.
2. The password verified successfully.
3. The old verifier genuinely requires an upgrade under policy.
4. The system has sufficient capacity to compute the new verifier.
5. The update is protected against races with resets or password changes.

Under concurrent updates, use compare-and-swap or versioning so rehashing cannot overwrite a newer change. Track verifier counts by profile, rehash success rate, conflicts, and remaining legacy accounts.

For bcrypt, verify the 72-byte limit and specific library behavior. Never silently truncate long passwords. When migrating across algorithms, ensure users can log in with the exact password string they chose and handle historical edge cases per defined policy.

## Monitoring Impact and Control Effectiveness

Incident dashboards should separate security signals from service health. Useful metrics include:

| Category | Metrics | Usage |
|---|---|---|
| Authentication volume | Login attempts, unique accounts, unique source groups | Detect shifts in scale and distribution. |
| Outcomes | Success rate, failure rate, MFA challenges, step-up success | Track outcome shifts and challenge effectiveness. |
| Risk | Suspicious successes, new devices, sensitive post-login actions | Focus on potentially compromised accounts. |
| Online protection | Rate-limit decisions, challenge rates, temporary restrictions | Confirm controls are firing and check for false positives. |
| KDF/service health | Verify latency p50/p95/p99, CPU, RAM, queue wait, timeouts | Ensure KDF load does not destabilize the service. |
| Sessions | Session revocation count, refresh rejections, token version mismatches | Verify session revocation takes effect. |
| Recovery | Reset requests, completions, delivery failures, support contacts | Measure how well users regain access. |
| Migration | Verifier profile counts, rehash success/failure/conflict | Monitor algorithm posture and legacy cohorts. |

Define denominators explicitly. For example, failure rate is failed authentications divided by total attempts within the same window and scope; do not divide failed accounts by total requests when one account makes multiple attempts. Affected-account rates must be calculated over unique accounts rather than raw event counts.

Never put account IDs, emails, IPs, or device IDs into high-cardinality metric labels. Use access-controlled logs for detailed forensics, while aggregate metrics keep bounded labels such as region, `client_type`, `outcome`, and `kdf_profile`.

## Illustrative Aggregate Detection Query

The following SQL illustrates aggregating secret-redacted events. Table and column names are hypothetical and must be adapted to your schema. The query never reads passwords or verifiers.

```sql
SELECT
    window_start,
    COUNT(*) AS login_attempts,
    COUNT(DISTINCT account_ref) AS unique_accounts,
    COUNT(DISTINCT source_group) AS source_groups,
    SUM(CASE WHEN outcome = 'failure' THEN 1 ELSE 0 END) AS failures,
    SUM(CASE WHEN outcome = 'success' THEN 1 ELSE 0 END) AS successes
FROM auth_event_5m
WHERE event_time >= :from_time
  AND event_time < :to_time
GROUP BY window_start
ORDER BY window_start;
```

To flag successes needing closer review, correlate login events with new-device signals, MFA status, account detail changes, and sensitive operations. Avoid writing queries that export passwords, hashes, or tokens. Linking to identifying records must follow access controls and investigative authorization.

## Example Risk Decision Rules

A system may compute risk scores from multiple signals, but illustrative formulas must never serve as production thresholds without calibration. Example signal groups:

- High rate of multiple accounts probed from a single source group.
- Account showing a failure streak followed by success from a new device.
- Success followed by unusual sensitive actions.
- MFA bypassed, failed, or verification method altered.
- Sources with verified malicious reputation.

Outcomes can map to low, medium, and high tiers. Low allows normal flow while logging; medium triggers a challenge or step-up; high can pause sensitive actions, demand stronger verification, or escalate for investigation. Every enforcement decision needs explainability, expiration, and an appeal/recovery mechanism.

Never sum scores in a way that lets a weak signal such as a new IP alone lock out an account. Test false-positive rates across traveling users, mobile carriers, enterprise NAT users, and legitimate VPN customers.

## Post-Mitigation Results

In this hypothetical example, the team deploys multi-dimensional rate limits, KDF admission control, risk-based challenges, and MFA step-up for suspicious sessions. They also pause sensitive actions after risky logins, revoke sessions on confirmed compromised accounts, and issue targeted cohort resets.

| Hypothetical Metric | Before Response | After 2 Hours | After 24 Hours |
|---|---:|---:|---:|
| Login attempts/minute | 18,500 | 6,200 | 2,100 |
| Failure rate | 91% | 84% | 8% |
| KDF verify p95 | 240 ms | 260 ms | 190 ms |
| Queue wait p95 | 310 ms | 85 ms | 25 ms |
| Confirmed compromised accounts | 34 | 34 | 34 |
| Suspicious sessions revoked | 0 | 29 | 34 |
| Accounts in targeted reset cohort | 0 | 34 | 34 |

These figures merely illustrate how to present progress. A declining failure rate does not automatically prove the incident is over; traffic may shift sources or pause temporarily. Continue monitoring affected accounts, sessions, recovery requests, and post-login behavior during heightened watch.

## Recovery and Incident Closure

Close an incident only when criteria defined by the organization are met with evidence. Typical exit conditions include:

- Anomalous traffic has returned near baseline for a sustained observation period.
- Abuse sources and patterns are contained with no sign of rotation to alternative login paths.
- Confirmed compromised accounts are secured, associated sessions revoked, and resets completed or tracked.
- Sensitive post-login actions have been audited within identifiable scope.
- Login SLOs, KDF latency, queues, and resource usage are back to steady state.
- Customer support has playbooks for affected users and false-positive appeals.
- Evidence, decisions, and action items are recorded with owners and deadlines.

After relaxing emergency controls, retain approved preventive safeguards. Never purge logs or evidence simply because dashboards look normal again. Conduct a post-incident review to pinpoint root causes, detection lags, missing controls, and needed changes.

## Root Cause Analysis and Lessons

In this hypothetical scenario, the immediate cause is users reusing passwords leaked from another service. Contributing factors may include:

- Prior reliance on IP-based rate limits while attack traffic was distributed.
- Challenges triggering only after repeated failures on a single account, failing to catch multi-account probing.
- Some accounts lacking MFA.
- Lack of correlation between login successes and sensitive post-login actions.
- Dashboards tracking attempt volume without unique account counts and source dispersion.
- Session revocation lacking cross-region verification.
- Incomplete inventory of legacy accounts and KDF profiles.

Password hashing does not cause credential stuffing; it protects stored verifiers if the database leaks. However, if password verification has input-handling bugs, stores plaintext, or leaks verifiers, an online incident can compound into offline risk. Separate the two threat models and maintain defenses for both.

Long-term improvements include MFA or passkeys for sensitive operations, multi-dimensional risk detection, centralized session control, secure password resets, strengthened account protections, and periodic testing. Users should also be encouraged to adopt unique passwords per service and password managers.

## Post-Incident Action Plan

| Action | Suggested Owner | Completion Evidence |
|---|---|---|
| Build dashboards tracking unique accounts and source dispersion | Security engineering | Reviewed dashboard and metric definitions |
| Add multi-dimensional rate limits and admission control | Platform/SRE | Load test results and verified production config |
| Add risk-based MFA for sensitive operations | Identity team | Test matrix and step-up completion rates |
| Standardize cross-region session revocation | Authentication team | Refresh token/session invalidation tests |
| Harden reset flow and notifications | Product/security | Tests for single-use tokens, TTL, anti-enumeration |
| Inventory legacy verifiers and KDF profiles | Credential platform | Profile inventory and migration plan |
| Audit log redaction | Security operations | Tests confirming zero secrets in logs/traces |
| Run credential stuffing tabletop exercise | Incident response | Exercise notes and closed action items |
| Educate users on unique passwords | Product/communications | Help center content and support guidance |

Every action item requires a deadline, priority, and verifier. Creating a ticket is not completion; verify deployment evidence.

## Defense Test Matrix

Tests must run in authorized environments using synthetic accounts and dummy passwords. Never use real leaked credential lists or real customer accounts in simulations.

| ID | Test Scenario | Expected Outcome |
|---|---|---|
| CS-01 | Multiple failed logins on one test account | Rate limit or delay applied per policy; account existence not disclosed. |
| CS-02 | Login attempts across many test accounts from one source | Anomalous rate and account count detected; does not rely solely on lockout. |
| CS-03 | Test traffic distributed across controlled sources | Global aggregate signals detect anomaly even if each source is below threshold. |
| CS-04 | Legitimate users logging in from shared NAT | No mass lockouts merely because multiple accounts share an IP. |
| CS-05 | Legitimate user changes device or travels | Risk engine may request step-up while providing verification and recovery paths. |
| CS-06 | Successful login from new device followed by email change | Sensitive action requires additional verification per policy. |
| CS-07 | Session flagged as compromised | Sessions and refresh tokens revoked across all relevant regions. |
| CS-08 | Account requiring password reset | Single-use, expiring, hashed reset token with zero leakage in logs. |
| CS-09 | Nonexistent user submits login | Messaging and behavior prevent easy enumeration; processing cost bounded. |
| CS-10 | KDF verify load spikes | Admission control, bounded queues, and timeouts protect resources. |
| CS-11 | Argon2id and bcrypt verifiers co-exist | Each verifier checked under its profile; new verifiers use only the target profile. |
| CS-12 | Rehash concurrent with password reset | Versioning/CAS prevents stale rehash from overwriting newer verifier. |
| CS-13 | Long and Unicode passwords | Input processed intact per policy; no unintended truncation or trimming. |
| CS-14 | Logs and traces on failed/successful logins | Zero passwords, full verifiers, salts, peppers, or tokens. |
| CS-15 | Challenge provider outage | Fallback behavior defined, risk-bounded, and monitored. |
| CS-16 | KMS outage in pepper-enabled environment | Verified and handled per runbook; never logs or falls back by exposing pepper. |
| CS-17 | New rule rollout causes false positives | Rollout tunable/haltable, users supported, and decisions recorded. |
| CS-18 | Load drops while new sources appear | Incident does not auto-close simply because one source or metric drops. |

## Tabletop Exercise

The team can drill using these questions:

1. Who serves as incident commander when login failure rates multiply?
2. What data suffices to distinguish credential stuffing from a client bug?
3. Who is authorized to enable emergency rate limits, and for how long?
4. How are falsely blocked legitimate users protected?
5. What conditions trigger MFA step-up or pause sensitive actions?
6. How do we verify sessions have been revoked across every region?
7. When are password resets required, and how is the cohort scoped?
8. If KDF latency climbs, which controls are adjusted first?
9. What evidence is preserved, and who has access to it?
10. Who signs off that the incident meets closure criteria?

Tabletop drills must yield concrete action items. If the team does not know where to fetch metrics, who approves actions, or how to verify session revocation, those are gaps to close before a real incident.

## Operational Checklist

- [ ] Baselines established over time for login attempts, failure rates, and unique accounts.
- [ ] Multi-dimensional detection active across account, source, device, and post-login behavior.
- [ ] Rate limits and admission control do not rely solely on IP.
- [ ] Lockouts cannot easily be abused to deny service to legitimate users.
- [ ] Risk-based MFA step-up protects accounts and sensitive actions.
- [ ] Session and refresh token revocation mechanisms verified.
- [ ] Password resets use secure, single-use tokens with TTLs and anti-enumeration.
- [ ] Password KDF uses an approved profile, unique salts, and protected pepper if configured.
- [ ] Verifier parser enforces allowlists and resource bounds.
- [ ] Rehashing runs only after successful verify and never overwrites concurrent changes.
- [ ] Logs and metrics contain no passwords, full hashes, salts, peppers, or tokens.
- [ ] Dashboards monitor KDF latency, CPU, RAM, queues, and login SLOs.
- [ ] Playbooks, owners, incident commander roles, and closure criteria defined.
- [ ] Test matrix and tabletop drills executed using synthetic data.
- [ ] Post-incident action items carry owners, deadlines, and closure evidence.

## Self-Check Questions

1. How does credential stuffing differ from password spraying in how credentials are used?
2. Why doesn't password hashing prevent attackers from testing valid credential pairs against the online endpoint?
3. How does password hashing help when the verifier database is exposed?
4. Why is IP-only rate limiting insufficient?
5. What post-login indicators can signal an account takeover?
6. Why should accounts not be hard-locked solely based on failed login attempts?
7. When should MFA step-up be required?
8. What must be done to confirm sessions and refresh tokens are revoked?
9. Why limit forced resets to risk-evidenced cohorts in many situations?
10. What conditions govern rehash-on-login, and how are race conditions handled?
11. Which fields must never be written to authentication logs?
12. Why monitor both KDF latency and queue wait time?
13. How do you distinguish attack traffic from an authorized test campaign?
14. What conditions permit closing an incident?
15. What long-term measures reduce recurrence risk?

Credential stuffing exploits users reusing passwords across multiple services. An authentication system must detect behavior across multiple dimensions, protect risky successful logins, control sessions, and provide secure recovery. Password hashing with unique salts, properly tuned KDF costs, and verifier upgrade processes protect stored credentials; rate limiting, MFA, and risk detection protect the online endpoint. Both layers must operate together to reduce takeover risk and maintain a reliable login experience.
