# Alerting on authentication anomalies

## 1. What problem must authentication anomaly alerting solve?

An **authentication anomaly** is an authentication activity pattern that differs from expected conditions or behavior and may require investigation. It can relate to credential guessing attacks, account takeover, MFA abuse, changes in usage environment, or authentication system failures.

An **alert** is a detection result routed to a person or system responsible for handling it, accompanied by sufficient evidence and context. Having login logs does not equal having alerts; a dashboard counting failures also does not prove anyone will receive and handle a dangerous situation.

For example, an administrative account has multiple failed authentications from several sources, followed by a successful login in a previously unconfirmed context. The system must correlate the events, assess confidence, and raise a properly scoped alert rather than concluding solely from a new IP address.

This lesson belongs to the Monitoring and Detection chapter of the security requirements module. The focus is turning risks into implementable and verifiable requirements: what data is needed, which windows rules run on, what alerts contain, when they must be routed, and which responses are permitted.

All thresholds, windows, and timing targets below are examples for a hypothetical platform, not safe defaults for every system.

## 2. Distinguishing anomalies, attacks, and authentication errors

### 2.1. A failure does not mean the same thing in every case

| Situation | Meaning to preserve | Mistake to avoid |
|---|---|---|
| Invalid credential | Request failed verification under the contract | Treating every mistyped password as an attack |
| Policy denial | Access/authentication condition was denied by decision | Lumping with infrastructure errors or reporting success |
| Identity provider timeout | No trustworthy verification result obtained | Counting as wrong password and auto-locking the user |
| MFA challenge generated | Flow is at an intermediate step | Counting as a completed login |
| MFA rejected/expired | An outcome at the MFA step per catalog | Concluding with certainty that the password was leaked or user compromised |
| Refresh/session renewal | Protocol session-maintenance activity | Counting every refresh as a new interactive login |
| Valid login from another network | Context has changed | Assuming a new IP equals an attacker |

[OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#logging-and-monitoring) emphasizes logging and monitoring authentication functionality. To implement this properly, services must standardize event semantics before using them as alert conditions.

### 2.2. Detection is an evidence-based assessment

An anomaly may be statistically valid yet non-malicious: a user traveling for work, a class logging in together after break, or an entire company sharing a proxy. Conversely, an attacker may act slowly and distributedly to avoid creating an obvious traffic spike.

Alerts must express what was observed, what is suspected, and data limitations. Do not turn an uncalibrated risk score into an assertion that "the account is definitely compromised."

## 3. Threat model and detection use cases

### 3.1. Patterns to distinguish

| Pattern | Signals to evaluate | Evidence limitations |
|---|---|---|
| Targeted credential guessing | Multiple attempts against one identity or small group | Attempted passwords are unknown unless collecting data that should not be collected |
| Password spraying | Few attempts per identity spread across many identities | A per-account threshold may fail to catch it |
| Credential stuffing | Multiple credential pairs tried in a campaign | Auth logs alone usually cannot prove which breach credentials came from |
| MFA request flooding | Multiple challenges, denies/timeouts, or approvals after an anomalous sequence | Must separate new challenges from delivery retries of the same challenge |
| Success after suspicious failure streak | Successful login linked to history or risk context | Could be a legitimate user mistyping then entering correctly |
| Unusual location/device | Context or baseline deviation | IP, geo, and device labels may be missing, inaccurate, or spoofed |

[MITRE ATT&CK T1110.003](https://attack.mitre.org/techniques/T1110/003/) describes password spraying across multiple accounts, while [T1110.004](https://attack.mitre.org/techniques/T1110/004/) describes credential stuffing using credentials obtained elsewhere. Technique names help frame hypotheses, not create proof that every failure cluster belongs to that exact technique.

For MFA, [MITRE ATT&CK T1621](https://attack.mitre.org/techniques/T1621/) describes abusing the generation of multiple authentication requests. Rules must observe appropriate steps and outcomes, not merely total HTTP requests to an MFA endpoint.

### 3.2. Risks of inadequately specifying alerts

| ID | Design flaw | Consequence |
|---|---|---|
| R1 | Counting only by IP or a very short window | Misses distributed or slow activity |
| R2 | Wrong outcomes, duplicate events, or mis-joined identities | False alerts, misattribution, or misses |
| R3 | Missing data interpreted as no anomalies | Silent loss of detection capability |
| R4 | Context-inappropriate thresholds or baselines | Too many alerts or alerts arriving too late |
| R5 | Alerts exist but are misrouted or suppressed indefinitely | No timely response |
| R6 | Auto-locking/blocking based on weak signals | Attackers cause denial of service to legitimate users |
| R7 | Collecting secrets or leaking sensitive data in alerts | Creates additional leakage paths for credentials and personal data |
| R8 | Unverified changes to rules/baselines | Detection degrades or is unintentionally disabled |

## 4. Input data must have semantics and trusted sources

### 4.1. Normalize events before writing rules

An illustrative schema for a final authentication outcome:

```json
{
  "eventId": "auth-event-demo-341",
  "schemaVersion": 1,
  "authenticationAttemptId": "auth-attempt-demo-71",
  "eventType": "AUTHENTICATION_COMPLETED",
  "flowType": "INTERACTIVE_SIGN_IN",
  "stage": "FINAL",
  "occurredAt": "2026-01-12T09:15:00.123Z",
  "observedAt": "2026-01-12T09:15:00.520Z",
  "issuerRef": "identity-provider-demo",
  "tenantRef": "tenant-demo-a",
  "principalResolution": "UNCONFIRMED",
  "claimedIdentityRef": "claim-demo-18",
  "subjectRef": null,
  "sourceNetworkRef": "source-demo-9",
  "deviceContextState": "UNKNOWN",
  "outcome": "FAILURE",
  "reasonClass": "INVALID_CREDENTIAL",
  "requestId": "request-demo-901"
}
```

This is a custom schema for the example. References are generated/resolved per policy; they are not raw usernames, passwords, tokens, or cookies.

`claimedIdentityRef` identifies the identifier asserted in the request; it does not prove a real account exists. `subjectRef` is populated only when an authoritative source has sufficiently resolved it under the contract. Rules and investigation UIs must preserve that distinction.

### 4.2. Key fields for detection

| Group | What must be specified |
|---|---|
| Identity | Tenant/realm/issuer, subject type, resolution status, and normalization rules |
| Attempt | What constitutes one logical attempt, which ID links steps, and what the final outcome is |
| Outcome | Success, credential failure, policy denial, dependency error, or unknown |
| Factor | Password/passkey/MFA/recovery by type, without raw secrets/proofs |
| Source | Verified source network at ingress, device/context with trust level |
| Time | Event time, observed time, latency, and clock quality |
| Linkage | Request, challenge, session/workflow references unusable as credentials |
| Quality | Missing sources, unknown fields, duplicates, schema versions, or conflicting events |

Identity normalization must follow the source contract. Do not blindly lowercase all usernames or use current emails to merge the entire history of different accounts.

If grouping by claimed identity to detect a campaign, appropriate data reduction and consistent scope are needed. Do not collect attempted passwords or password hashes just to prove multiple targets were tried with the same value.

### 4.3. Verifying source and context

Do not trust raw `X-Forwarded-For` headers, device IDs, tenants, or risk flags sent by clients. Define the trusted proxy chain, login sources, and producer authorization to emit events.

IPs or device labels can be grouping signals, not cryptographic identities. Many users may share NAT/proxies; one user may switch networks or devices.

[NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html) treats indicators such as anomalous location/IP as risk signals whose effectiveness and impact must be evaluated. They do not replace an authentication factor or automatically alter transaction assurance levels.

## 5. Counting accurately: attempts, stages, duplicates, and time windows

### 5.1. Do not count raw log lines as login attempts

One attempt may emit events at the gateway, identity provider, password step, MFA, and application. Transport retries may deliver the same event multiple times.

Two separate rules are needed:

- Deduplicate transport events using Event ID and appropriate source scope.
- Count logical attempts using `authenticationAttemptId`, stage, and authoritative outcome per catalog.

Do not deduplicate all requests in the same trace into one attempt if the user genuinely retried multiple times. Nor count one MFA challenge with multiple delivery retries as multiple new challenges.

If two records for the same attempt have conflicting outcomes without a valid rule version/transition, handle it as a data quality issue. Do not arbitrarily count both failure and success as two independent authentications.

### 5.2. Windows need precise definitions

For example, a rule uses a 10-minute sliding event-time window evaluated every 15 seconds. At time T, the evaluated interval is `(T - 10 minutes, T]`: an event on the exact lower bound is excluded, and an event at exact T is included.

Other choices may also fit, but the specification must state sliding/tumbling, clock, boundaries, cadence, and late-data handling. Do not merely write "many times in a short period."

A late-event tolerance, such as 60 seconds, requires a rule on updating evidence/alerts. Events later than that bound may still need investigation or reconciliation; do not treat them as never having happened.

### 5.3. Windows and state must cover all relevant instances

If each instance only counts locally, attempts against the same account across multiple nodes may never cross the threshold. Requirements must state the aggregation domain: service, realm, tenant, issuer, or authorized source group.

Cross-tenant correlation may help identify a campaign, but it must not expose one tenant's data to operators of another tenant. Scoped processing and appropriate evidence projection are required.

## 6. Sample rules: from anomaly patterns to measurable conditions

### 6.1. Starter rule set for the hypothetical system

| Rule | Illustrative condition | Evidence and notes |
|---|---|---|
| AUTH-A01 | At least 12 failed credential attempts for the same entity within 10 minutes, from at least 3 resolved sources | Exclude dependency errors and duplicates; state whether entity is a known subject or claimed identity |
| AUTH-A02 | One source group has at least 80 failures across at least 25 distinct claimed identities within 10 minutes | Multi-account campaign signal; check NAT/proxy and cohort context |
| AUTH-A03 | Success following a suspicious failure streak, accompanied by a new context assessed as sufficiently trusted | Raises investigation priority; does not by itself prove takeover |
| AUTH-A04 | At least 6 new MFA challenges in 5 minutes, with at least 4 denied/expired | Count logical challenges; separate provider retries from user-initiated flows |
| AUTH-A05 | Location/device differing from baseline with supplemental signals | Confidence, missing data, VPN/proxy, and baseline govern usage |
| AUTH-H01 | Source or rule not operating per contract | Detection health alert, not classified as a credential attack |

All numbers are hypothetical to illustrate specification style, not recommendations for deployment as-is. Rules must be evaluated alongside actual system volume, account types, and authentication paths.

### 6.2. Across multiple entities and time horizons

AUTH-A01 focuses on one entity; AUTH-A02 focuses on multiple entities. Longer windows or appropriate correlation are needed if the threat model includes slow/distributed activity below short-window thresholds.

[OWASP Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html) discusses multiple signals, defense layers, and metrics. A single per-IP threshold does not represent all automated activity or every campaign.

Do not add untrusted sources into a metric that looks precise. If the source network cannot be resolved, the rule must record that status rather than generating three random values to satisfy the "3 sources" condition.

### 6.3. Pseudocode for one evaluation pass

```text
evaluateAuthenticationWindow(rule, scope, evaluationTime):
    events = readNormalizedEvents(scope, rule.eventTimeWindow)
    events = deduplicateTransportEvents(events)
    attempts = resolveAuthoritativeAttemptOutcomes(events)

    evidence = aggregateApprovedFeatures(attempts, rule)
    quality = assessCoverageAndDataQuality(scope, events)

    if rule.conditionMatches(evidence):
        updateOrOpenIncident(
            correlationKey = rule + scope + approvedEntityReference,
            evidence = evidence,
            quality = quality,
            ruleVersion = rule.version
        )

    reportDetectionHealthSeparately(quality)
```

The pseudocode does not mean missing coverage always drops every alert that already has sufficient evidence. It means missing-data levels must be surfaced and never turned into a "no anomalies" conclusion.

## 7. Baselines, thresholds, and false alerts

### 7.1. Baselines require context

A group of students may log in together at the start of a class; service accounts may follow machine schedules; administrators have different behavior sets than regular accounts. Cohorts must be separated before concluding an abnormal spike.

Factors to consider include subject type, realm, method, active hours, seasonality, legitimate campaigns, shared networks, and product changes. Do not use a low-data account to build a seemingly certain personal baseline.

If no history exists, an explicit cold-start mode is required. `UNKNOWN` does not automatically mean "risky new device" or "safe known device."

### 7.2. Geolocation does not prove human movement

"Impossible travel" is meaningful only when time, location, activity type, and actor data are sufficiently reliable. Two distant IPs may result from VPNs, proxies, mobile networks, service endpoints, or concurrent sessions.

Do not turn a distance/time division into an automatic lock command. Record geolocation source, reliability, freshness, and supporting signals. Location or device context does not replace credential, MFA, or authorization checks.

### 7.3. Protecting baselines and the tuning process

Baselines can be skewed if trained during an active attack or aggregated too broadly. Require an owner, data window, version, quality checks, and update rules.

Tuning should be based on analyzed cases, not merely lowering alert sensitivity to quiet dashboards. Allowlists need scope, rationale, expiration, and review mechanisms; never permanently exempt all events from an IP or service account.

## 8. Alerts must carry enough evidence for recipients to act

### 8.1. Contents of an alert

An alert should specify the rule/version, hypothesis, scope, window, entity, observed data, source quality, priority, and appropriate next steps. Do not merely send "unusual login" and force the on-call engineer to investigate from scratch.

Example:

```json
{
  "alertId": "alert-demo-501",
  "ruleId": "AUTH-A01",
  "ruleVersion": 4,
  "hypothesis": "POSSIBLE_DISTRIBUTED_CREDENTIAL_GUESSING",
  "tenantRef": "tenant-demo-a",
  "realmRef": "realm-demo-a",
  "entity": {
    "kind": "CLAIMED_IDENTITY",
    "reference": "claim-demo-18"
  },
  "window": {
    "startExclusive": "2026-01-12T10:00:00Z",
    "endInclusive": "2026-01-12T10:10:00Z"
  },
  "evidenceSummary": {
    "distinctFailedAttempts": 12,
    "distinctSourceGroups": 3
  },
  "dataQuality": "PARTIAL_SOURCE_COVERAGE",
  "severity": "MEDIUM",
  "status": "OPEN",
  "playbookRef": "auth-anomaly-triage-demo-2",
  "evidenceSetRef": "evidence-set-demo-708"
}
```

This is synthetic data. A claimed identity has not become a confirmed account; a hypothesis is not yet a compromise conclusion. Missing coverage is represented directly in the alert rather than hidden.

Counts must trace back to evidence under authorization. If an algorithm uses approximate distinct counting, document its error bounds and near-threshold handling; do not present estimates as exact error-free counts.

### 8.2. Distinguishing severity and confidence

Severity reflects handling priority/impact; confidence reflects how solid the hypothesis is given the data. Privileged accounts may increase potential impact, but they do not turn an unreliable geolocation signal into solid evidence.

If using a risk score or model, document its features/version, semantics, and limits. Do not call a score of 0.9 a 90% probability of compromise unless there is corresponding calibration basis.

Alerts should record an explainable reason, such as "12 credential failure attempts, 3 sources, 10-minute window," rather than only a bare score without evidence.

### 8.3. Protecting information in alert channels

Do not include passwords, OTPs, tokens, cookies, raw authorization headers, or hashes of attempted credentials in alerts. Email/chat/pager content should contain only the minimum and link to authenticated, authorized evidence.

Do not send details to an email address entered by the login requester. User notifications, if any, must go through established trusted channels and separate policy to avoid turning alerts into enumeration or harassment vectors.

Investigation consoles, evidence APIs, exports, and archives must enforce scope checks. An operator for tenant A must not view tenant B's identity lists or detailed sources simply because a campaign was correlated at an administrative layer.

## 9. Lifecycle, deduplication, suppression, and alert delivery

### 9.1. A sliding window should not create a new incident on every evaluation

When a rule evaluates every 15 seconds, the same failure streak may match repeatedly. Incidents need correlation keys and a lifecycle separate from Event ID.

A key can be based on rule family, tenant/realm, and entity within allowed scope. Merge/split rules must specify how to handle rule versions, multi-entity campaigns, and quiet intervals; do not default to using every window end timestamp as the key, causing continuous alert cloning.

The same incident can be updated with new evidence, escalated in severity, or transitioned in status. Event replay must not generate multiple unnecessary incidents or responses.

### 9.2. Suppression must not erase evidence

Repeated notifications can be throttled, but separate that from dropping events or stopping evaluation. Incidents must still retain new evidence/counters per policy.

For example, a 15-minute notification throttle window must state scope, expiration time, reopen conditions, and exceptions for severity increases. Never extend suppression indefinitely on each new event without bounds or an accountable person.

An allowlisted source can still be recorded, health-checked, and evaluated under other appropriate rules. Do not let a maintenance allowlist exempt all logins from that source from monitoring.

### 9.3. Delivery status differs from handling status

```mermaid
flowchart LR
    E[Qualified evidence] --> I[Incident persisted]
    I --> Q[Notification job]
    Q --> P[Designated intake channel]
    P --> H[Handler acknowledges]
    H --> T[Analysis and authorized action]
    T --> C[Close or continue monitoring]
```

Acceptance by a notification channel does not prove an on-call responder has seen it. Track statuses such as queued, accepted/delivered per contract, human acknowledgment, triage, and resolution where workflow requires.

Require an owner per rule/scope, shift handoff mechanisms, escalation on missing acknowledgment, and fallback paths on channel failure. "Called the alert delivery API" is not enough to mark someone accountable.

Persisting incidents and notification jobs may require an appropriate journal/outbox to prevent creating a case while losing the notification. Notification retries must be idempotent per contract, not creating a new incident per retry.

## 10. Responses require authorization, scope, and impact control

### 10.1. Alerts do not automatically grant authority to modify accounts

| Evidence/impact level | Illustrative response to evaluate |
|---|---|
| New context with low confidence | Enrich evidence, observe, route for review per profile |
| Failure streak or MFA anomaly with adequate evidence | Investigate, scoped restriction, or step-up auth if policy permits |
| Sufficient evidence of abused session/credential | Revoke or block affected scope via authorized workflow |
| Detection source/engine failure | Health alert and apply specified degraded mode; do not infer account takeover |

This table is not a mandatory formula. Each action requires conditions, authority, limits, and execution evidence.

Do not automatically lock all accounts after a few failures caused by any external caller. Attackers can weaponize that mechanism for denial of service. Blocking a shared IP can also impact many legitimate users.

### 10.2. Separating prevention from asynchronous detection

Rate limits, credential checks, MFA, and authorization are boundary controls. Alerts may appear after the action, so never describe an alert as having blocked a login merely because a case was opened.

If a risk engine participates directly in login decisions, it needs its own timing, availability, and fail-behavior contracts. If an engine only monitors asynchronously, do not silently turn a pipeline failure into an allow-all or deny-all command for every user.

Even if detection stops working, the system must not skip signature verification, credential checks, mandatory MFA, or authorization checks. Low-risk signals also do not replace required authentication conditions.

### 10.3. Measuring outcomes and recovery capability

Sending a revocation command does not prove the session is invalidated at every verifier. Scope, deadlines, and measurements at actual access paths are needed.

Automated actions require idempotency, blast-radius limits, auditing, and false-block handling. For decisions that can cause lockouts, protected support/recovery paths are required so legitimate principals are not stranded outside the system.

## 11. Data loss, pipeline failures, and detection observability

### 11.1. No alerts does not mean safe

Lost source events, parser errors, clock skew, queue lag, or disabled rules can all result in zero alerts. Health signals for each stage and an inventory of expected sources are required.

Metrics to track include unparseable event rate, unclassified outcomes, silent sources, latency, unavailable state stores, unexecuted rules, notification delivery errors, and unacknowledged incidents.

One missing source does not necessarily invalidate every conclusion from remaining evidence, but it must bound what can be claimed. Do not turn missing data into a zero denominator and report a "low failure rate."

### 11.2. Latency must have a clear starting point

An illustrative target:

> Under design load and when data satisfies the contract, incidents must be persisted and delivered to the accountable channel within at most 60 seconds from when the engine observes sufficient evidence for the rule condition to hold.

This milestone differs from the time of the first failure. A rule requiring 12 attempts cannot match on the first attempt. It also does not cover latency from source to engine; ingestion latency requires separate targets and alerts.

Measure separately: event-to-ingest, condition-met-to-incident, incident-to-channel, and channel-to-human acknowledgment. If the target starts from the final event that satisfied the condition, the budget must cover data delivery and corresponding clock quality.

A p99 figure does not prove every incident stays within bounds. If there is a hard maximum deadline or overdue rule, specify it separately.

### 11.3. Defending against floods into the detector itself

Attackers may generate many fake identities/sources, inflating state cardinality and case counts. Resource limits, prioritization, backpressure, and risk-based evidence retention are needed.

Do not enforce limits by silently dropping all events for a tenant under attack. Degraded modes must have indicators, scope, and owners; if only aggregated data is retained, state clearly how detailed investigation is constrained.

Health alerts should have paths not wholly dependent on the failing component itself. Synthetic events can test the path from ingestion to notification within permitted environments and scopes, without using real credentials or causing unauthorized impacts.

## 12. Measuring detection effectiveness and rule governance

### 12.1. Precision and recall need meaningful denominators

For alerts analyzed and labeled under clear criteria:

```text
Precision = TP / (TP + FP)
```

TP are alerts confirmed to match the hypothesis within the evaluation scope; FP are alerts not matching under those criteria. Unanalyzed cases must not be automatically marked FP or excluded to claim system-wide effectiveness.

On scenario sets with ground truth, one can measure:

```text
Recall = TP / (TP + FN)
```

FN are in-scope scenarios requiring detection that were missed. Production recall cannot be estimated solely from observed alerts, because unobserved attacks may remain unknown.

For instance, 75% precision across 200 reviewed cases does not prove 75% of all logins are attacks; simulated recall also does not guarantee catching every campaign outside the test set.

### 12.2. Additional metrics

Track use-case coverage, detection/delivery latency, data sources, case-handling rate, false-positive burden, and response impact. A rule that catches many anomalies but causes excessive lockouts can be harmful.

When a real incident occurs, reconcile detection against the timeline and gaps: missing rule, missing data, wrong threshold, suppressed case, or alerted without human response.

### 12.3. Rules and baselines are versioned assets

Each rule needs an owner, hypothesis, data sources, conditions, thresholds, scope, severity, evidence, playbook, and review schedule. Changes to parsers, outcome enums, or identity mappings must trigger compatibility checks.

Shadow runs or authorized data replay can precede enabling automated reactions. Rule rollbacks must also preserve history, avoiding erasing traces that a period used different logic.

Changing thresholds, allowlists, or suppressions requires rationale and scope. Monitored accounts must not be able to disable relevant rules without proper controls.

## 13. Sample verifiable security requirements

| ID | Requirement | Risk and evidence |
|---|---|---|
| AAUTH-01 | Maintain a use case catalog by risk, data sources, entities, and detection scope | R1, R8; threat-to-rule map and coverage inventory |
| AAUTH-02 | Events distinguish attempt, stage, outcome, issuer/realm, and verified vs. unverified identity | R2; schema and reconciliation across password/MFA/SSO/refresh steps |
| AAUTH-03 | Source context is verified; client inputs do not become authoritative actors, trusted sources, or risk verdicts | R2, R7; spoofed proxy/header/device/tenant and source producer tests |
| AAUTH-04 | Rules specify windows, boundaries, cadence, event-time/late-data, and deduplication across required aggregation domains | R1, R2; replay, multi-node, window boundaries, and late events |
| AAUTH-05 | Thresholds/baselines account for context, cold start, and NAT/VPN/shared networks | R4, R6; legitimate scenarios, cohorts, and baseline versions |
| AAUTH-06 | Alerts include hypothesis, evidence, rule/version, scope, and data quality without overclaiming compromise | R2, R4; traceable evidence and missing-data cases |
| AAUTH-07 | Correlation/suppression reduces repeat notifications without dropping evidence or blocking critical escalations | R5; sliding windows, severity escalation, suppression expiry, and replay |
| AAUTH-08 | Incidents/notifications have durability, owners, delivery/ack milestones, and measurable fallback paths | R5; lost ack, notification failure, and shift handoff |
| AAUTH-09 | Reactions run only under authorized, scoped, bounded, audited policy; avoid mass lockouts from weak signals | R6; synthetic anomalies, shared IPs, and account scopes |
| AAUTH-10 | Missing data or detector failures emit health alerts and degraded behavior without defaulting to safe conclusions | R3; lost sources/parsers/state stores and synthetic probes |
| AAUTH-11 | Inputs, alerts, evidence, exports, and retention exclude secrets and prevent cross-tenant access | R7; canaries, IAM, and notification channels |
| AAUTH-12 | Effectiveness is measured on labeled/ground-truth sets with regression tests when rules/schemas change | R4, R8; scenario suites, tuning records, and rollback tests |

Example rule specification:

```yaml
id: AAUTH-DEMO-01
hypothesis: Possible distributed credential guessing against one identity
scope:
  - tenant
  - realm
  - approvedIdentityReference
eligibleEvents:
  flowType: INTERACTIVE_SIGN_IN
  stage: FINAL
  outcome: FAILURE
  reasonClass: INVALID_CREDENTIAL
window:
  type: SLIDING_EVENT_TIME
  durationSeconds: 600
  interval: START_EXCLUSIVE_END_INCLUSIVE
  evaluationCadenceSeconds: 15
  allowedLatenessSeconds: 60
condition:
  distinctFailedAttemptsAtLeast: 12
  distinctTrustedSourceGroupsAtLeast: 3
lateDataBehavior: Update evidence under the incident lifecycle policy
qualityBehavior: Preserve coverage limitations and report source health
reaction: TRIAGE_ONLY
owner: identity-security
```

This sample is not a deployable engine configuration. It illustrates sufficient information so implementers and verifiers do not have to guess. Rules for data beyond lateness, closing/reopening incidents, and versioning still belong in the relevant catalog/lifecycle.

## 14. Property-based testing matrix

These are test design criteria, not QA results of a specific implementation. Use synthetic identities, credentials, and events in an authorized environment.

| Scenario | Expected outcome |
|---|---|
| A few mistypes followed by valid entry in normal context | No automatic takeover conclusion; behavior follows selected rule/baseline |
| Rule has exact threshold or one attempt/source below threshold | Matches exact condition, no off-by-one boundary error |
| Events on exact lower/upper window bounds | Evaluated per published interval convention |
| Same event redelivered or multiple stages of the same attempt | Not miscounted as multiple login attempts |
| Same trace containing multiple genuinely distinct attempts | Legitimate attempts not deduplicated away |
| MFA provider retry delivering the same challenge | Does not inflate new challenge counts |
| Password passes but MFA incomplete | Not treated as final success |
| Identity provider timeout or service account refresh failure | Not miscounted as interactive password login failure |
| Client spoofs forwarded IP, device, tenant, or risk flag | Does not alter trusted rule context |
| Multiple users behind NAT/proxy or simultaneous class login | Alerting and reactions consider context; no mechanical mass lockout |
| One entity tried across multiple nodes/sources | Aggregation domain detects per contract, not per-instance only |
| Multi-identity campaign where each identity is below short threshold | Verify multi-entity rule coverage and remaining limits |
| Slow, distributed activity or activity outside short windows | Measure detection per use case; do not claim nonexistent coverage |
| Success after failure streak or new context | Proper evidence/priority; no automatic certainty of compromise |
| Inaccurate geolocation, VPN, clock skew, or unknown device | Quality represented; missing signals not treated as strong evidence |
| Late, out-of-order, or conflicting-outcome events | Follow late-data/quality policy; no case cloning or hiding issues |
| Rule matches consecutively across multiple sliding windows | Updates incident via correlation; no new case on every tick |
| Severity increases during suppression | Escalation per policy still triggers; evidence preserved |
| Channel failure, lost acknowledgment, or unstaffed queue | Retries/escalation have clear status and owner |
| Missing sources, parser errors, unavailable state store | Health alerts trigger; absence of alerts not treated as safe |
| Alert containing canary passwords/tokens or cross-tenant data | Blocked from unauthorized channels/evidence/exports per policy |
| Automated reaction with shared sources or externally asserted identity | Does not cause lockouts/blocks beyond granted limits |
| Rule/baseline/identity mapping change and rollback | Regression tests, lineage, and compatibility/historical data assessment |

Evidence must cover normalized inputs, features/counts, rule decisions, incidents, notification delivery, and actual reactions if any. Asserting that a query returns one row does not prove the alert reached an accountable person.

Latency test cases must specify when conditions are met, source latency, cadence, and channel status. Recall test cases require ground truth in simulation; non-attack cases need sufficient legitimate context to assess false-alert burden.

## 15. Common specification mistakes

- **"Many failed logins means an attack."** Outcomes were not normalized, nor infrastructure errors and user context considered.
- **"Per-IP thresholds are enough."** Ignores distributed attempts, NAT/proxies, and targeted entities.
- **"Knowing which passwords were tried makes detection easier."** Creates unnecessary collection of secrets or artifacts enabling credential guessing.
- **"One log line equals one attempt."** Double-counts stages, retries, or multiple layers of one transaction.
- **"New IP/impossible travel suffices for locking."** Equates context signals with proof of account takeover.
- **"Suppression means stop logging and stop evaluating."** Loses evidence and escalations.
- **"Webhook sent means someone is handling it."** Fails to check delivery, handoff, and acknowledgment.
- **"No alerts proves the system is normal."** Ignores data sources and detection health.
- **"Good simulated recall catches all attacks."** Overgeneralizes beyond ground truth and evaluation scope.

A strong authentication anomaly alerting requirement connects threat hypotheses, trusted data, temporal logic, evidence, and accountable handlers. Alerts must be fast enough and explainable enough to support response while protecting privacy, bounding uncertainty, and avoiding becoming a disruption tool against legitimate users.
