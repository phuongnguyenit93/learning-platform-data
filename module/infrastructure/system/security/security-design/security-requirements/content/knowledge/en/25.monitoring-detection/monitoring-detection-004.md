# Alerting on brute force

## 1. Turning credential-guessing signals into detection requirements

A brute-force alert is an alert generated when observed data satisfies a rule regarding credential-guessing behavior or authentication-flow abuse. Alerts must tell responders what was observed, the affected scope, confidence level, and appropriate next steps.

In the **Monitoring and Detection** chapter, a requirement to "alert on multiple failed logins" is insufficient. You must specify:

- Which events count as one attempt, and which source has authority to record the result?
- Are counts tracked per account, attempted identifier, network source, tenant, or a combination?
- How are windows, thresholds, data conditions, and exceptions defined?
- How are alerts grouped, routed, acknowledged, and escalated?
- Could response measures disrupt legitimate users?
- What evidence proves there are no misses due to duplicate logs, late events, or silent sources?

This lesson uses a multi-tenant online learning platform as an example. Logins may pass through a gateway and authentication service, learners frequently share school networks, and administrators perform more sensitive operations. Thresholds and deadlines below are illustrative choices, not default standards or universal protocol limits.

## 2. Classifying behaviors and bounds on conclusions

### 2.1. There is more than one form of brute force

| Behavior category | General characteristics | Necessary observation angle |
|---|---|---|
| Targeted password guessing | Many attempts directed at one or a few identifiers | Per targeted identifier, not solely per IP |
| Password spraying | Few passwords tried across many identifiers | Spread across identifiers and activity cadence |
| Credential stuffing | Trying credential pairs obtained from other sources | May succeed immediately; counting failures alone is insufficient |
| Slow, distributed activity | Low volume per source or short window | Multi-source and multi-horizon correlation |
| Offline password cracking | Testing against credential data extracted from the system | Online login logs do not directly reveal offline guesses |

MITRE ATT&CK T1110 distinguishes password guessing, password cracking, password spraying, and credential stuffing. This classification helps define rule-set coverage rather than applying a single per-IP threshold to every behavior type. [MITRE ATT&CK: Brute Force, T1110](https://attack.mitre.org/techniques/T1110/)

### 2.2. Alerts are evidence-based assessments, not automatic conclusions

Ten failures might result from a forgotten password, a buggy old client retrying, or unauthorized activity. A wave of learners logging in at the start of class can produce high volume from the same NAT.

Notifications must state "credential-attempt pattern observed exceeding rule" rather than asserting an IP is an attacker or an account is definitely compromised. Response levels must weigh source quality, context, and false-block impact.

Do not record attempted passwords, OTPs, or hashes of attempted passwords in telemetry just to prove attempts used the same secret. With minimized data, a system can recognize a spraying-like pattern without needing to confirm every detail of the technique.

### 2.3. Detection and prevention are separate requirements

Rate limiting, anti-automation, and authentication protections act directly on attempts. Alerts support visibility, investigation, and coordinated response. An alert arriving minutes later does not replace credential-guessing limits on the authentication path.

NIST SP 800-63B-4 sets rate-limiting requirements based on authenticator type and deployment context. When designing, distinguish those protective limits from operational alert thresholds; do not treat an illustrative threshold in this lesson as a mandatory authentication policy for every service. [NIST SP 800-63B-4: Rate Limiting](https://pages.nist.gov/800-63-4/sp800-63b.html)

Detector failures must not disable core authentication controls. Conversely, traffic already blocked by a rate limiter remains an abuse signal that may need separate observation.

## 3. Threat model and derived requirements

| Risk ID | Scenario | Requirement direction |
|---|---|---|
| R-BF-01 | Counting only by IP misses multiple sources targeting one identifier | Target-based rules and multi-source correlation |
| R-BF-02 | Counting only by account misses attempts across many identifiers | Spread-based rules and justified source or cluster grouping |
| R-BF-03 | Success after a failure streak resets counters and hides signs | Retain detection history within window; separate protective counters from detection evidence |
| R-BF-04 | Gateway and auth service log the same attempt as two events | Authoritative outcome source and per-attempt idempotency |
| R-BF-05 | Late events, sampling, or lost sources cause undercounting | Completeness, time quality, late handling, and degraded states |
| R-BF-06 | Client-asserted IP or tenant headers corrupt correlation | Trusted proxy chains and server-determined auth scope |
| R-BF-07 | NAT, legitimate testing, or buggy clients cause alert storms | Baselines, legitimate-case grouping, alert aggregation, and bounded exceptions |
| R-BF-08 | Account or IP locking responses get abused to cause disruption | Scope, TTL, response conditions, and safe recovery paths |
| R-BF-09 | Alerts, dashboards, or tickets leak identifiers and credentials | Protected references, tenant-scoped read access, and minimized content |
| R-BF-10 | Rules or notification channels halt while dashboards stay green | Synthetic tests, pipeline health, ACKs, and escalation |

Each risk must link to requirements, architectural decisions, and test cases. Do not treat a SIEM product name or a failure-count chart as proof these risks are covered.

## 4. Authentication event contract

### 4.1. Defining a qualifying attempt

In the sample system, an attempt carries an identifier generated by a trusted authentication component. The final outcome of the selected stage is counted only once for the corresponding rule.

| Event type | Meaning | Usage |
|---|---|---|
| `authn.primary_rejected` | Primary credential check rejected per defined category | Input for primary credential-attempt rules |
| `authn.primary_accepted` | Primary credential stage passed | Not assumed to be a full login if MFA remains |
| `authn.completed` | Authentication flow completed per profile | Correlate success after suspicious activity |
| `authn.mfa_rejected` | MFA step rejected | Separate rule by stage and challenge |
| `authn.rate_limited` | Attempt blocked by rate control | Separate abuse signal; not automatically counted as an executed password check failure |
| `authn.dependency_error` | Outcome undetermined due to technical error | Authentication health; do not merge into wrong-password counts |

An HTTP `401` is insufficient to decide it was a failed password attempt. It could involve an expired token, missing credentials, or another mechanism. A `403` is also not automatically brute force; it can be a post-authentication authorization failure.

### 4.2. Illustrative schema

```json
{
  "event_id": "event-test-401",
  "attempt_id": "attempt-test-088",
  "event_type": "authn.primary_rejected",
  "source_id": "auth-service-test",
  "occurred_at": "2026-11-27T03:00:00Z",
  "observed_at": "2026-11-27T03:00:02Z",
  "auth_realm": "learning-realm-test",
  "tenant_scope": "tenant-test-a",
  "candidate_ref": "candidate-ref-test-17",
  "network_source_ref": "network-ref-test-09",
  "factor_stage": "primary_secret",
  "reason_group": "CREDENTIAL_REJECTED",
  "schema_version": "auth-signal-v3",
  "correlation_id": "corr-test-004"
}
```

This is a synthetic fixture. `candidate_ref` is a protected reference to the attempted identifier; it does not assert the account exists or the caller is authenticated. When tenant cannot be resolved, use the known realm scope per design rather than trusting an arbitrary client-supplied tenant.

Attempt identifiers need a uniqueness domain and stage-binding rules. An event redelivered via a queue is not a new attempt; a genuinely new request caused by a client retry can be a new attempt per contract. Never let clients reuse an ID to force the detector to drop distinct attempts.

### 4.3. Identifiers and networks require trusted sources

Identifier normalization must match how the authentication system recognizes accounts. Do not arbitrarily change casing or fold Unicode so two distinct identifiers collapse into one target.

If derived references are used, require an approved mechanism, linkage scope, key management if applicable, and retention. Rotating references while a window is active can split counts; plan transitions or report limitations.

Network sources must come from a verified proxy chain. Never use raw `X-Forwarded-For` from the Internet as grounds to block others. An IP is a network attribute, not a definitive user or device identity.

### 4.4. Do not lose mandatory data through sampling or misfiltering

Sources and pipelines must preserve events required by rules at defined completeness. Never apply diagnostic trace sampling to authentication counts while keeping absolute thresholds as if data were complete.

When the same attempt is logged by proxy, application, and auth service, select the authoritative source or link accurately. Copies used for investigation must not inflate counts.

Technical and rate-limiting events must exist for their own purposes. Separating them from credential counts does not mean ignoring system health or blocked traffic.

## 5. Specifying rules, windows, and thresholds

### 5.1. Locking down window semantics

For example, a rule uses a sliding window over trusted event time:

```text
W(t) = qualifying attempts with t - window < occurred_at <= t
```

Explicitly state which key ensures single-counting, when evaluations run, how long late events are accepted, and how clock skew is handled. In this example, an event at exact `t - window` is excluded, while an event at `t` is included.

A system using only fixed buckets may yield different results from a sliding window at boundaries. Do not claim two designs are equivalent without evaluating detection impact.

### 5.2. Three illustrative complementary rules

| Rule ID | Evaluation key | Example condition | Public case conclusion |
|---|---|---|---|
| BF-TARGET-01 | Realm and candidate_ref | At least 10 distinct primary_rejected attempts within 5 minutes | Multiple attempts directed at the same identifier |
| BF-SOURCE-02 | Realm and network_source_ref | At least 50 rejections across at least 20 candidate_refs within 5 minutes | Multi-identifier attempt pattern from the same observed source |
| BF-DISTRIBUTED-03 | Realm and candidate_ref | At least 20 rejections from at least 5 network_source_refs within 15 minutes | Distributed pattern directed at the same identifier |

Thresholds are solely for learning how to write specifications. They must be calibrated to traffic, protections, and actual impact. Never apply 10 or 50 blindly across environments.

BF-SOURCE-02 does not prove password spraying because the detector does not collect passwords to know whether attempts shared a secret. Nor does having multiple identifiers prove credential stuffing. Case labels must reflect the true inference level.

### 5.3. Multiple windows and supplemental context

Evaluate short windows for bursts and longer windows for slow activity, each with separate thresholds and baselines. Do not simply stretch a 5-minute threshold to 24 hours, as legitimate traffic and signal meaning change.

OWASP notes that per-IP blocking alone is insufficient for distributed credential stuffing and that responses must consider multiple dimensions across both short and long horizons. This underpins requiring complementary rule sets rather than treating one per-IP threshold as full defense. [OWASP: Credential Stuffing Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html#ip-mitigation-and-intelligence)

Failure ratios can be considered if denominators and minimum sample counts are defined. Denominators must share stage and scope; never mix infrastructure errors or blocked requests into checked-credential counts.

An `authn.completed` after a failure streak can raise investigation urgency, but does not prove account compromise. Protective counters may reset per auth policy; detection history must not be silently wiped just because one success occurred.

## 6. From rules to lifecycle-managed alerts

### 6.1. Versioned rule specification

```yaml
rule_id: BF-TARGET-01
rule_version: 3
source_profile: trusted-auth-result-v3
eligible_event: authn.primary_rejected
eligible_stage: primary_secret
group_by:
  - auth_realm
  - candidate_ref
deduplicate_by:
  - source_id
  - auth_realm
  - attempt_id
  - factor_stage
window:
  mode: sliding_event_time
  duration: 5m
  interval: open_left_closed_right
  allowed_lateness: 30s
condition:
  distinct_attempts_greater_than_or_equal: 10
response_profile: notify_and_assess
```

This is a specification example in this lesson, not a configuration for a specific engine. Parameters must map to real behavior: late events within 30 seconds can update windows per policy, while overly late events must be flagged and handled separately without silently vanishing.

If the same attempt key exhibits conflicting outcomes, that indicates a contract or source bug requiring investigation. Do not overwrite prior payloads just to keep counts convenient.

### 6.2. Do not create a new alert on every evaluation pass

An episode may progress through observing, detected, routed, acknowledged, handling, and closed states. Delivery status and investigation status can be managed separately; finishing delivery does not mean someone is handling it.

Alert grouping keys should bind to rule, realm, entity or evaluated group, and episode per policy. Never include each evaluation tick's timestamp in the key, generating hundreds of alerts for one burst.

When thresholds remain exceeded, update episode evidence and counters. When risk-elevating events occur—such as a completed login following a notable streak on a privileged account—provide an escalation path even during regular notification cooldowns.

Cooldowns only throttle repeat sends; they must not stop event collection or detection. Closing criteria require healthy data and a defined cool-off interval; a silent source is not proof that activity stopped.

### 6.3. Alert content must answer investigation questions

```json
{
  "alert_id": "alert-test-004",
  "rule_id": "BF-TARGET-01",
  "rule_version": 3,
  "episode_ref": "episode-test-09",
  "auth_realm": "learning-realm-test",
  "tenant_scope": "tenant-test-a",
  "candidate_ref": "candidate-ref-test-17",
  "window_start_exclusive": "2026-11-27T03:00:00Z",
  "window_end_inclusive": "2026-11-27T03:05:00Z",
  "distinct_attempts": 12,
  "distinct_network_sources": 4,
  "severity": "medium",
  "confidence": "pattern_observed",
  "data_quality": "complete_under_profile",
  "evidence_ref": "evidence-test-014",
  "owner_queue": "security-operations-test"
}
```

Severity and confidence are not the same quantity. A signal may affect a privileged account while source data remains incomplete. Alerts must express both potential impact and evidence bounds.

`evidence_ref` must point to authorized data, not a public URL or unrestricted read access to all logs. Evidence should preserve time scope, rule version, filter conditions, and references sufficient for re-verification within the defined lifecycle. A query always running against live current data may fail to reproduce an earlier alert's results.

### 6.4. Pipeline and consistency

```mermaid
flowchart LR
    A[Authoritative auth outcome source] --> I[Source and schema checks]
    I --> D[Deduplicate and classify events]
    D --> W[Windows and multi-dimensional correlation]
    W --> R[Versioned rules]
    R --> C[Episodes and evidence]
    C --> O[Notification outbox]
    O --> N[On-call channel and case management]
    N --> K[ACK, escalation, and handling outcomes]
    I --> H[Data health]
    W --> H
```

Persisting alerts and delivery intent needs an appropriate consistency mechanism, such as an outbox. Persisting an alert and immediately calling an external channel without handling failures between steps can leave an episode existing with nobody notified.

Consumers must tolerate duplicate events and concurrent instances when updating counters or episodes. Pseudocode and tests must prove no double-counting or unintended notification duplication occurs; never rely on an assumption that queues are always exactly-once.

### 6.5. Resource limits must not silently erase coverage

Externally driven candidate or source counts can grow very large. Require state limits, TTLs, quotas, and backpressure per profile, while tracking drops or accuracy reductions.

If approximate distinct counting is used to save resources, publish error bounds and near-threshold impacts. High-consequence actions should not rely on approximate numbers without verification conditions or safe thresholds.

Never turn individual `candidate_ref` or IP values into unbounded operational metric labels. Detailed investigative data belongs in an authorized store; health metrics use bounded labels.

## 7. Triage, response, and minimizing disruption

### 7.1. Alerts do not automatically authorize account locking

A response profile must state who or what component may act, scope, conditions, duration, outcome verification, and recovery steps. Options may include heightened observation, anti-automation challenges, scoped temporary limits, step-up auth, or investigating related successful sessions.

OWASP warns that account lockout mechanisms can be abused for denial of service by locking other people's accounts. Therefore, alert thresholds and lock thresholds must not be mechanically equated. [OWASP: Account Lockout](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#account-lockout)

In the example, BF-TARGET-01 opens a case and requires assessment rather than locking permanently by default. Stronger automated responses need separate policy alongside false-block testing and proper recovery mechanisms.

### 7.2. NAT and legitimate context must be assessed

A school network can have many simultaneous logins with some mistyped entries. Do not conclude one IP is one person, nor exempt that entire network from controls merely because NAT is known to exist.

Analyze spread, failure ratios under proper denominators, timing, normal traffic, and other approved signals. Baselines must not override expired-credential rules or bypass core authentication protections.

Exceptions for testing or legitimate systems require an owner, specific scope, expiration, and audit. Never create an organization-wide whitelist that stops visibility from that source.

### 7.3. Routing and escalation paths

Each alert type needs an owner queue, priority, minimum content, ACK wait time, and escalation path on missing ACK or changing evidence.

Delivery-system ACK or HTTP success from a webhook does not mean a human has taken ownership. Distinguish channel received, case created, human acknowledged, and handling concluded.

If the primary channel fails, use an authorized fallback path; do not blast personal data to a broader group just to ensure delivery. Delivery failures must also be detectable outside the failing channel itself where required.

### 7.4. Clients and user notifications

Never return internal detector info—such as remaining attempt counters, existing account names, or blocked source lists—to unauthorized callers. Public authentication messages must uphold the system's account-enumeration protections.

If notifying an account owner, control both content and contact channel. Never automatically email an address just typed by a caller without confirming it belongs to the intended recipient.

Challenges or recovery flows must not ask users to send passwords, OTPs, or cookies to support teams. Responses must also curb notification storms so credential-guessing waves do not spam legitimate users.

## 8. Requirement set with acceptance criteria

| ID | Sample requirement statement | Acceptance criteria and evidence |
|---|---|---|
| REQ-BF-01 | Event sources, outcome types, and qualifying attempt definitions must align with authentication mechanisms. | Fixtures include wrong credentials, MFA, rate limits, expired tokens, and technical errors; only the right category counts. |
| REQ-BF-02 | Counters must deduplicate by authoritative attempt, tolerate concurrent consumers, and detect conflicting outcomes. | Replays, duplicate events with different IDs, and genuinely new requests yield accurate results without double-counting or dropping distinct tries. |
| REQ-BF-03 | Rule sets must cover target, source, and distributed correlation matching the threat model. | Run targeted, broad, and multi-source patterns; explicitly report uncovered gaps instead of having only per-IP rules. |
| REQ-BF-04 | Each rule must define window, comparison operators, thresholds, late events, quality, and version. | Test N-1, N, N+1, window boundaries, and clock skew; results match contract. |
| REQ-BF-05 | Episodes must group repeat notifications while still updating evidence and escalating on new conditions. | Sustained thresholds, cooldowns, and success after suspicious streaks; no alert storms or missed escalations. |
| REQ-BF-06 | Alerts must include scope, evidence, impact, confidence, and owner; investigative data accesses are authorized. | Reconstruct results from versions and evidence; test unauthorized accounts or tenants. |
| REQ-BF-07 | Detection-to-delivery, ACK, and escalation must have measurable milestones and channel-failure behavior. | Simulate webhook errors, missed ACKs, and unstaffed queues; statuses are not falsely marked handled. |
| REQ-BF-08 | Automated reactions must have conditions, scope, TTL, and recovery paths; no broad locks from weak or spoofed signals. | Test NAT, spoofed headers, untrusted sources, and legitimate patterns; no out-of-policy impact. |
| REQ-BF-09 | Sampling, lost sources, queue lag, or state limits must visibly alter data quality states. | Block sources, inject lag, and hit quotas; never report zero risk simply due to missing data. |
| REQ-BF-10 | Credentials, request payloads, and unnecessary raw identifiers must not appear in events, alerts, tickets, or metrics outside profile. | Fixtures with passwords, OTPs, tokens, and emails; inspect entire data path, not just dashboards. |
| REQ-BF-11 | Exceptions, suppressions, and rule changes require authorization, scope, expiry, and audit; rollbacks do not disable core protections. | Add whitelists, edit thresholds, expire, and roll back; data and mandatory rules do not silently vanish. |
| REQ-BF-12 | Detection quality must be assessed using labeled data, legitimate scenarios, coverage, and user impact. | Report detections, false alerts, investigations, and limits; do not use raw alert counts alone as success criteria. |
| REQ-BF-13 | Restores must preserve or accurately reconstruct episode state, dedup, versions, and reaction history per active policy. | Restore snapshot and replay; do not multiply alerts, revive expired exceptions, or extend blocks improperly. |

## 9. Measuring latency, data health, and quality

### 9.1. Defining detection milestones

```text
t_first     = first attempt of the pattern under consideration
t_threshold = time when the event set satisfies the rule threshold
t_ingest    = when the final evidence needed for evaluation is received
t_detect    = when the alert decision is durably persisted
t_deliver   = when the intake channel acknowledges receipt per contract
t_ack       = when the accountable person or team acknowledges
```

Post-threshold detection latency differs from time since the first attempt. Measure data-delivery and processing segments separately; do not measure solely from worker start while ignoring queue wait time.

Without trusted source times or sufficient data, measurement status must state its limitations. Never set latency to zero on missing timestamps or shift milestones to make numbers look better.

### 9.2. Illustrative targets

On the documented reference environment and load, a project might set:

- Qualifying alerts decided within at most 30 seconds of `t_threshold` when source latency stays within defined bounds.
- On-call channel receives alerts within at most 60 seconds of committed decision.
- Escalation triggers if unacknowledged within 5 minutes for queues staffed with corresponding on-call coverage.
- Mandatory sources stopping or lagging past thresholds are detected via separate health mechanisms without waiting for a brute-force alert.

These are examples for writing measurable requirements, not default tool guarantees. Specify load, evaluation cadence, sources, late events, and outage conditions; measure across both normal and degraded scenarios.

### 9.3. Do not confuse silence with safety

Absence of events may mean zero attempts, broken sources, blocked collectors, rejected new schemas, or lost read permissions. Distinguish zero-with-evidence from unknown-due-to-missing-data.

Coverage should list active endpoints, realms, stages, tenants, and mandatory sources. Distinct-count accuracy degradation, quota state drops, or mid-window reference rotations must all be visible.

### 9.4. Evaluating quality without exaggeration

On labeled datasets, measure the rate of known risk patterns detected and the proportion of alerts confirmed actionable. In production, undetected cases usually lack labels, bounding conclusions about false negatives.

Track repeat alerts, triage times, users wrongly challenged or blocked, recovery rates, and investigation outcomes. Fewer alerts do not prove improvement if sources stopped or suppression became overly broad.

Credential stuffing can succeed without producing a large failure streak. That coverage requires appropriate authentication or session signals; do not claim failure-counting rules cover all account takeover.

## 10. Designing tests around rules and delivery paths

### 10.1. Fixtures must carry independent expected counts

Test datasets need controlled attempt IDs, sources, realms, candidates, network sources, and timestamps. Explicitly create distinct outcome types, duplicate events, late events, skewed clocks, and legitimate traffic to know exact expected counts.

Never use counts output by the detector itself as the sole expected value. If the detector drops the same event type in both counting and reporting, results may self-match while still being wrong.

All tests must use authorized test accounts and endpoints, or replay synthetic events into a test pipeline. Never blast requests at live production systems just to prove a rule fires.

### 10.2. Test case matrix

| Test case | Setup or action | Expected outcome |
|---|---|---|
| TC-BF-01 | BF-TARGET-01 has 9 qualifying attempts in window | Below threshold 10; no episode created by this rule |
| TC-BF-02 | Add 10th distinct attempt | Alert created with proper key, time, version, and evidence |
| TC-BF-03 | Continue adding attempts in the same episode | Updates evidence; no new alert sent on every run outside policy |
| TC-BF-04 | Events on exact open-start and closed-end window bounds | Counted per defined interval without off-by-one errors at threshold |
| TC-BF-05 | Replay same event or re-logged attempt per contract | Does not inflate distinct attempts; content conflicts detected separately |
| TC-BF-06 | Client generates genuinely new requests even with identical credentials | Counted per attempt definition; not dropped because client kept an old ID |
| TC-BF-07 | MFA errors, expired tokens, dependency errors, and rate limits | Not merged into primary_rejected; separate signals still observed |
| TC-BF-08 | One source attempts multiple candidates crossing BF-SOURCE-02 | Spread pattern detected; does not assert same password or credential stuffing with certainty |
| TC-BF-09 | Multiple sources attempt one candidate, each below individual threshold | Target-based or distributed rule works within scope |
| TC-BF-10 | Slow pattern spanning multiple windows | Evaluated under chosen long rule; coverage not claimed if no such rule exists |
| TC-BF-11 | Late events within and outside allowed lateness | Updated or flagged per policy; neither silently lost nor multiplying episodes |
| TC-BF-12 | Source with future timestamps, clock skew, or missing time | Does not corrupt windows uncontrolled; data quality reflected |
| TC-BF-13 | Multiple legitimate users behind shared NAT with some failures | Rule keeps defined semantics; responses do not lock broadly against policy; false alerts assessed |
| TC-BF-14 | IP, tenant, or candidate headers sent by untrusted sources | Never turned into authoritative events or impacts on others |
| TC-BF-15 | `authn.completed` after suspicious streak | Retains detection evidence; escalates if policy requires; does not conclude certain compromise |
| TC-BF-16 | Cooldown active while risk level rises | Does not spam routine notices; escalation still triggers under conditions |
| TC-BF-17 | Webhook error, lost ACK, or unstaffed queue | Controlled retry, clear status, and escalation; not marked handled |
| TC-BF-18 | Source stopped, events sampled, or state dropped due to quota | Degraded status and health alert; zero data not reported as safe |
| TC-BF-19 | Whitelist or suppression expires | Exception terminates at exact cutoff; stops hiding out-of-scope signals |
| TC-BF-20 | Restore and replay events and outbox | No false episodes or policy-violating repeat notices; handles uncertain prior delivery outcomes |
| TC-BF-21 | Tenant A user opens tenant B evidence or case APIs | Cannot read, edit, or acknowledge alerts outside authorization |
| TC-BF-22 | Fixtures containing passwords, OTPs, tokens, and emails in error paths | Not leaked into logs, alerts, tickets, metric labels, or fallback channels outside profile |

### 10.3. Given–When–Then criteria

```gherkin
Scenario: Duplicate events do not reach brute-force alert threshold
  Given rule BF-TARGET-01 requires at least 10 distinct attempts in 5 minutes
    And 9 qualifying attempts for the same candidate exist in the test realm
  When the outcome event of the 9th attempt is redelivered multiple times
  Then distinct attempt count remains 9
    And this rule has not created a threshold-exceeding episode
  When a new 10th qualifying attempt is ingested
  Then an episode is created under the defined grouping key
    And evidence contains the exact rule version and window scope
```

Tests must run through the consumers and state stores used in test environments, including concurrent consumers. A mock asserting `count >= 10` does not prove idempotency or window semantics.

### 10.4. End-to-end and health alert testing

Use synthetic signals with test labels to verify sources, pipelines, rules, episodes, intake channels, ACKs, and escalations. Ensure safeguards prevent triggering real blocks or external alerts outside test scope.

One passing synthetic test does not prove every realm is covered. Test schedules must examine the source catalog and cover critical paths, especially after routing, schema, or delivery-credential changes.

If the primary alert channel is down, a health alert sent solely over that broken channel does not meet independence targets. Require an appropriate path or check so accountable people know something failed.

### 10.5. Limits of test conclusions

Reports must state fixtures, load, sources, rules, versions, data states, and observed endpoints. Do not extrapolate full attack detection from all three illustrative rules firing alerts.

Sub-threshold abuse, credentials valid on the first try, or out-of-scope auth methods may go undetected by these rules. State those as limitations linked to other appropriate control layers or requirements.

## 11. Rule operations and protecting alert data

### 11.1. Evidence-based rollout and tuning

A new rule can run in observation mode before enabling strong reactions, with explicit scope, duration, and evaluation criteria. Know how many duplicate alerts arise, which legitimate cases are affected, and whether on-call can handle the volume.

Changing thresholds, windows, sources, or candidate logic changes semantics. Record versions, owners, rationale, and test results. If correlation keys change, plan for existing episodes and state rather than recounting all data as a brand-new wave.

Rollbacks must return the system to an acceptable state without disabling rate limiting, auditing, or core authentication. Do not delete case history just to make dashboards look quieter after a bad release.

### 11.2. Scoped suppressions and exceptions

Distinguish at least three operations: excluding an ineligible source from counting, continuing detection while grouping notifications, and exempting a defined reaction. These have different impacts and should not collapse into one `ignore` flag.

Exceptions need owners, conditions, realm or object scopes, expirations, and audits. Health metrics and affected signal volumes must remain visible without leaking sensitive data.

Do not let someone authorized only to handle cases edit system-wide rules or add permanent IP whitelists. Privilege separation must be enforced at APIs and admin tools, not only in the UI.

### 11.3. Data lifecycle and detector memory

Window state retention must cover evaluation spans, late events, and supported replay. Too short a TTL loses attempts prematurely; indefinite retention increases privacy risks and costs.

Case evidence, source events, candidate references, network data, and reaction logs may have different retentions per approved purpose. Do not keep full credential payloads just for long-term investigation.

If source data has been purged, cases must reflect reconstruction limits. Do not continue claiming full re-verification is possible from an old count lacking supporting evidence.

Logs, exports, email alerts, tickets, backups, and fallback channels all fall under the lifecycle. Pseudonymous references can still link activity and must be protected; they do not automatically become public data.

### 11.4. Recovery and authentication system changes

Restores can reintroduce closed episodes, expired exceptions, old dedup state, or outboxes with unknown delivery status. Reconcile against current state, time, and known delivery results before resuming sending.

If a notification provider lacks idempotency and prior send status is unknown, procedures must manage that situation; never claim exactly-once delivery without real mechanisms. Regardless, never create a new business episode merely because a notification retried.

Changing IdPs, MFA mechanisms, event definitions, or proxies can alter the meaning of `authn.primary_rejected` and network sources. Re-verify rules, counts, and coverage before relying on the new pipeline.

### 11.5. Responder runbooks

Runbooks should guide verifying data health, time scope, rule type, targeted entity, observed networks, applied reactions, and related successful activity if any.

Do not mark "account compromised" solely for crossing a threshold. Conclusions must distinguish patterns worth investigating, buggy clients, forgotten credentials, authorized test activity, and incidents with supplemental evidence.

If executing a response, verify the exact target and scope, false-block impacts, TTL, and recovery paths. Record decisions, rationale, executor, and actual outcomes—not merely ticket-closed statuses.

## 12. Requirement traceability from risk to evidence

| Risk | Related requirements | Architectural decisions | Key evidence | Example owners |
|---|---|---|---|---|
| R-BF-01, R-BF-02 | REQ-BF-03, REQ-BF-04 | Target-based, source-based, and multi-window rules | TC-BF-08 to TC-BF-10 | Detection, identity teams |
| R-BF-03 | REQ-BF-03, REQ-BF-05 | Detection history separate from protective counters; context escalation | TC-BF-15, TC-BF-16 | Identity, security teams |
| R-BF-04 | REQ-BF-01, REQ-BF-02 | Authoritative outcome source, attempt IDs, and idempotent consumers | TC-BF-05 to TC-BF-07 | Application, pipeline teams |
| R-BF-05 | REQ-BF-04, REQ-BF-09 | Windows, allowed lateness, data quality, and health signals | TC-BF-04, TC-BF-11, TC-BF-12, TC-BF-18 | Logging, operations teams |
| R-BF-06 | REQ-BF-01, REQ-BF-08 | Realm context, tenant, and trusted proxy chain | TC-BF-14 | Platform, identity teams |
| R-BF-07 | REQ-BF-05, REQ-BF-11, REQ-BF-12 | Episodes, time-limited suppressions, and valid-context evaluation | TC-BF-03, TC-BF-13, TC-BF-19 | Detection, product teams |
| R-BF-08 | REQ-BF-08 | Scoped, TTL-bound response profiles with recovery paths | TC-BF-13, TC-BF-14; response outcome checks | Security, business teams |
| R-BF-09 | REQ-BF-06, REQ-BF-10 | Authorized evidence, protected references, and minimal content | TC-BF-21, TC-BF-22 | Data owners, privacy |
| R-BF-10 | REQ-BF-07, REQ-BF-09, REQ-BF-13 | Outbox, ACK, escalation, synthetic tests, and restore reconciliation | TC-BF-17, TC-BF-18, TC-BF-20 | Operations, platform teams |

Every requirement needs scope, an owner, and verification status. When changing rules or source data, update detection goals, operational criteria, and test cases—not only threshold numbers.

A passing result must show which patterns are detected, how complete data was, who received alerts, and what actions applied. Unverified items or things outside the threat model must be explicitly stated.

## 13. Applied exercise

A learning platform alerts whenever one IP receives 10 `401` responses within 5 minutes. Both the gateway and auth service push logs, causing the same attempt to be counted twice. The rule lacks a distinct attempt ID, network source comes straight from client headers, and every alert immediately locks the account for 24 hours. Delivery relies on a single webhook without ACK tracking. When the webhook fails, the dashboard stays green. A successful login wipes all detection history.

Build an improved specification:

1. Distinguish credential attempts, token errors, MFA, rate limits, and technical errors; select the authoritative source.
2. Design the schema, `candidate_ref`, attempt ID, network source, and realm or tenant scope.
3. Write at least three complementary rules specifying windows, thresholds, comparison operators, late events, and conclusion limits.
4. Design episodes, cooldowns, closing criteria, escalation, and ACK–escalation channels.
5. Write at least six numbered requirements with IDs, owners, failure behaviors, and acceptance criteria.
6. Choose scoped responses with TTLs and recovery, explaining how to prevent NAT issues or lockout abuse.
7. Design tests for N-1, N, N+1, window boundaries, duplicate events, multiple sources, success events, and lost-data sources.
8. Propose lifecycles for evidence, exceptions, restores, and measuring false alerts alongside missing coverage.

A complete design must connect trusted events, clear rule semantics, accountable alert handlers, and properly scoped responses. Paired with measurements, evidence, and privacy boundaries, brute-force alerting becomes a concrete, measurable, and verifiable monitoring and detection requirement.
