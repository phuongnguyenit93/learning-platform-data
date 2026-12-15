# Session anomaly

## 1. From a valid session to behavior requiring re-evaluation

A session anomaly is an unusual indicator associated with an active session or a set of sessions belonging to the same subject. Examples include hard-to-explain context shifts, significantly skewed action rates, reuse of an invalidated refresh token, or continued access after session revocation.

A request carrying an accepted credential does not prove the entire session's activity is safe. Cookies or tokens can be stolen; accounts can be misused; or a buggy client can produce attack-like behavior.

In the **Logging and Auditing** chapter, the goal of "detecting anomalous sessions" must become concrete requirements:

- Which signals are recorded, from which sources, and with what trust level?
- How are events correlated by session, subject, tenant, or token family?
- What triggers only an alert, what requires additional authentication, and what requires revocation?
- Where must responses take effect, within how long, and for which operations?
- What evidence proves accurate detection, accurate enforcement, and zero credential exposure?

This lesson uses a multi-tenant online learning platform as an example. Learners may use computers and phones; instructors perform grading or sensitive data exports; the system uses browser sessions alongside OAuth flows if deployed. Rule IDs and thresholds below are illustrative choices, not mandatory benchmarks for every service.

## 2. Understanding signal limits and protection goals

### 2.1. An anomaly does not equal confirmed session hijacking

A user switching from Wi-Fi to cellular may change IP addresses. A VPN can make network-inferred locations jump rapidly. Browsers upgrade; multiple tabs generate closely spaced requests; learners validly log in across multiple devices.

Therefore, an anomaly is evidence to evaluate per policy, not an automatic conclusion that an individual is attacking. Response levels must weigh signal confidence, action sensitivity, and the impact of false blocking.

NIST describes session monitoring as continuously evaluating session properties to detect potential fraud, potentially leading to re-authentication, session termination, or notifying appropriate handlers. NIST also notes that collecting and analyzing these properties carries privacy impacts requiring assessment. [NIST SP 800-63B-4: Session Monitoring](https://pages.nist.gov/800-63-4/sp800-63b.html)

### 2.2. Do not use contextual signals as authentication evidence

IP addresses, User-Agents, remembered devices, or locations can aid risk evaluation. They are not independent proof that the caller is the account owner. A familiar User-Agent does not permit skipping authentication or granting extra privileges.

OWASP distinguishes these attributes as risk signals rather than replacements for authentication. Designs must preserve a clear boundary between "context looks familiar" and "session accepted by authentication mechanisms." [OWASP: Adaptive or Risk Based Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#adaptive-or-risk-based-authentication)

Session monitoring also does not replace cookie controls, token protection, expiration, anti-fixation, and object-level authorization. A system detecting zero anomalies must not be considered to have proven all access is legitimate.

### 2.3. Choosing the right response target

Distinguish at least:

| Target | Meaning | Why separate |
|---|---|---|
| Application session | Access state at one service | Revoking here may not end sessions at the IdP or other services |
| Access token | Proof used to call resources within specific scope and lifetime | Stopping new token issuance may not invalidate already-issued tokens |
| Refresh token or token family | Grant and chain used to obtain new access tokens | Reuse detection must handle chain relationships per protocol |
| IdP session | Login state at the identity provider | May remain active after the application session ends |
| Account | Subject may hold multiple valid sessions | Locking the whole account is broader than revoking one suspect session |

Do not promise "log out everywhere" if only clearing a cookie in one browser or updating one session table at a single service.

## 3. Threat model and detection scope

| Risk ID | Scenario | Requirement direction |
|---|---|---|
| R-SA-01 | Session credential copied and used in another context | Monitor context shifts with confidence levels; respond by risk level |
| R-SA-02 | Rotated refresh token is reused | Detect at authoritative source and revoke affected scope per protocol |
| R-SA-03 | One session performs unusual data exports or bulk operations | Rules based on operation type, volume, and permitted scope |
| R-SA-04 | Revoked session still accepted by resource servers | Measure revocation effectiveness at all enforcement points, including caches and unexpired tokens |
| R-SA-05 | Spoofed logs, fake headers, or duplicate events inflate risk scores | Trusted event sources, context checks, and idempotency |
| R-SA-06 | IP changes, VPNs, or multiple valid devices cause false lockouts | Evidence-based response rules, benign-context testing, and recovery paths |
| R-SA-07 | Pipeline lag, event loss, or clock errors cause missed detections | Completeness, event age, clocks, and explicit degradation behavior |
| R-SA-08 | Session logs contain cookies, tokens, or overly detailed history | Safe references, minimization, and separately permissioned audit zones |
| R-SA-09 | Automated alerts become a disruption or MFA-spam vector | Trigger bounds, response scoping, and signal source verification |
| R-SA-10 | Old events or restores resurrect revoked sessions | State versioning, generations, and reconciliation before opening flows |

The model must document observable scope. Reused bearer tokens do not always produce signals distinguishable from multiple legitimate requests. Do not commit to detecting every session hijack solely from IP and User-Agent.

## 4. Specifying log and audit data for detection

### 4.1. Lifecycle event catalog

| Example event | Purpose | Minimum info to consider |
|---|---|---|
| `session.created` | Record session initialization | Verified subject, session ref, tenant, time, auth level |
| `session.activity` | Observe needed activities per profile | Session, action group, outcome, and approved context |
| `session.context_changed` | Identify notable shifts | Change type, source quality, and correlation scope |
| `refresh.reuse_detected` | Reflect outcome from token-verifying source | Token family or grant ref, generation, policy, and time |
| `session.risk_decided` | Explain evaluation conclusion | Signals, rule, version, confidence, and selected action |
| `session.challenge_required` | Track step-up requirements | Blocked operation scope, challenge ref, and expiry |
| `session.revocation_committed` | Mark authoritative state-change milestone | Target, state version, and revocation scope |
| `session.enforcement_applied` | Prove enforcement points updated | Service or instance, applied version, outcome, and time |
| `session.expired` or `session.closed` | Record termination and aid reconciliation | Finite reason, timestamp, and related state |

Logging every request in full detail is not strictly necessary. Operational profiles must balance detection goals, volume, privacy, and linkability. Mandatory lifecycle or response events must not be randomly dropped by sharing sampling settings with routine diagnostic traces.

### 4.2. Distinguishing references from credentials

`session_ref` in audits must be a non-authorizing reference. Do not log raw session cookies, access tokens, refresh tokens, confirmation codes, or Authorization headers for easy correlation.

Server-managed random references or approved correlation mechanisms may be used. If using derived values, specify linkability domain, key management if applicable, collision risk, and lifecycle. Do not call data anonymous simply because it omits real names.

Subject, tenant, and session relationships must come from verified sources. Client-declared session IDs or `sub` claims must not become authoritative keys to revoke someone else's session.

### 4.3. Illustrative event schema

```json
{
  "event_id": "event-test-301",
  "event_type": "session.context_changed",
  "occurred_at": "2026-11-27T03:00:00Z",
  "observed_at": "2026-11-27T03:00:02Z",
  "source": "session-service-test",
  "source_sequence": 184,
  "subject_ref": "learner-test-17",
  "tenant_ref": "tenant-test-a",
  "session_ref": "session-ref-test-42",
  "session_generation": 3,
  "signal_code": "NETWORK_CONTEXT_CHANGED",
  "signal_quality": "partial",
  "policy_version": "session-risk-v4",
  "correlation_id": "corr-test-08"
}
```

This is a synthetic fixture. `source_sequence` has meaning only within its defined ordering domain; do not arbitrarily compare sequences across independent sources. A `signal_quality = partial` value must not be silently treated as fully certain data.

`occurred_at` and `observed_at` separate occurrence time from receipt time. Define time sources, acceptable skew, and clock-skew handling; never use client timestamps as authoritative revocation ordering.

### 4.4. IP provenance and client attributes

If IPs traverse proxies, the system must know which proxies are trusted and which headers are processed per contract. Do not trust raw `X-Forwarded-For` from arbitrary sources and use it to lock sessions or construct geolocation evidence.

User-Agent and device labels can also be spoofed or validly change. Separate observed data from conclusions like "confirmed new device." A new string alone does not prove a different physical device.

## 5. Designing explainable detection rules

### 5.1. Every rule needs a contract

A rule must describe inputs, correlation keys, time windows, source and confidence, exclusion conditions, thresholds, actions, version, and test fixtures.

Do not merely write "detect impossible travel" or "AI risk scoring." Specify what happens when data is missing, events arrive late, or legitimate contexts occur.

| Signal group | Observable | Limits and handling to document |
|---|---|---|
| IP, network, or inferred location shift | Context change across activities | VPN, NAT, cellular networks, geolocation error; do not auto-conclude hijack |
| Implausible concurrent context | Activity in same session from different sources | Separate multiple valid sessions from one session; events may lag |
| Unusual volume or velocity | Spike in downloads, exports, sensitive operations | Legitimate work can also spike; needs cohort-appropriate baselines |
| Use after revocation | Request reaches enforcement point after cutoff and window | Check generation, clocks, and applied state |
| Refresh token reuse | Issuer receives token invalidated by rotation | Authoritative source must detect; do not infer solely from duplicate logs |

### 5.2. Do not turn impossible travel into simple distance division

Location-based rules must account for geolocation quality, margin of error, data age, and divergence between network location and user location. Two IPs resolving far apart in a short span may reflect VPNs or intermediary infrastructure.

If using velocity or distance conditions, state units, interval calculation, assumptions, and behavior when data is insufficient. Do not divide by zero time intervals or use late events to draw wrong ordering conclusions.

In the example, a single location change contributes only a signal for review; blocking sensitive operations requires combined policy and approved confidence. This does not override stronger rules such as revoked credentials.

### 5.3. Refresh token reuse and duplicate events are two different things

RFC 9700 describes rotation as a way to detect when an invalidated refresh token is reused. When a token is used by both a legitimate client and an attacker, the issuer cannot tell from reuse alone which side is the attacker and must respond by protecting the affected grant. [RFC 9700: Refresh token protection](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.14)

A `refresh.succeeded` log delivered twice via a queue is not proof a refresh token was redeemed twice. Deduplicate events and take signals from the authoritative token-state manager.

Multiple tabs or retries after lost responses must also be considered in client and protocol design. Do not arbitrarily add an unbounded grace window accepting old tokens just to reduce alerts. Any valid retry handling must be explicitly defined, bounded, and preserve the replay-detection properties of the chosen design.

### 5.4. Example rule specification

```yaml
rule_id: SA-REFRESH-REUSE-01
rule_version: 3
input_event: refresh.reuse_detected
correlation_scope:
  - tenant_ref
  - grant_ref
  - token_family_ref
preconditions:
  - issuer_event_is_authenticated
  - token_family_reference_is_authoritative
  - rotation_policy_is_known
  - event_is_not_a_duplicate
response_profile: revoke_affected_grant_and_require_new_authorization
```

This is an illustrative rule content example, not a complete deployment config. Detection and state changes at the issuer should not depend on SIEM processing a log entry later; the audit pipeline serves evidence and enforcement coordination.

Rules must define the scope of "affected grant." Do not auto-lock an entire account or tenant from one unverified reference event.

## 6. Choosing proportional and verifiable responses

### 6.1. Separating risk decisions from control actions

| Response | When appropriate in sample design | What must be verified |
|---|---|---|
| Record and continue monitoring | Weak signal or plausible benign explanation | Never label as absolutely safe; keep baseline auth and authz controls |
| Notify user or operations | Need activity confirmation or investigation | Right recipient, rate limits, and zero data leakage |
| Require step-up | Sensitive operation combined with sufficient risk | Blocks the specific action until extra auth conditions are met |
| Temporary restriction | Insufficient confidence to let an action group proceed | Scope, duration, recovery path, and access to safe functions |
| Revoke affected session or grant | Credential or session no longer acceptable per policy | Effectiveness at authoritative source and relevant resource servers |
| Broad account response | Substantiated basis and policy for multi-session risk | Never lock broadly from one spoofable attribute or untrusted event |

A logged decision does not mean the response occurred. Execution confirmation events or outcomes, plus subsequent request tests when appropriate, are required.

### 6.2. Example signal-and-response matrix

In the sample system, choices may include:

- Isolated network change with no extra indicators: log signal per profile; do not auto-revoke all sessions.
- Context shift combined with unusually large export: require step-up before exporting and create an investigation case per approved rule.
- Request using a revoked session: deny per session state; do not wait to recalculate risk scores.
- Refresh reuse identified by issuer per rotation: execute protective response on affected grant at authoritative source and emit audit.
- Missing evaluation data: mark quality or outcome indeterminate and apply degradation policy; do not default risk score to zero.

This illustrates how to specify, not a universal rule set. Projects must clearly define "large volume," observation windows, data sources, and operation sensitivity.

### 6.3. Step-up must alter ability to execute actions

When a session requires step-up, the system must specify which actions are blocked, which authentication proofs suffice, whom the challenge binds to, and how long it lasts. Merely showing a dialog while the API still permits exporting data fails the requirement.

Do not treat a token refresh or reusing an existing SSO session as automatically satisfying step-up if it does not supply the required proof. Challenge outcomes must bind to the exact subject, session or generation, and action scope.

A late step-up completion must not resurrect a session already revoked for another reason. If a new session is needed after authentication, follow the new-session flow—never flip `REVOKED` directly back to `ACTIVE` from a stale message.

### 6.4. Concurrent sessions are a product decision

A person may use multiple valid devices. OWASP notes that allowing concurrent sessions is a design decision, and mentions letting users view and terminate sessions remotely. Turn that decision into policy rather than treating every concurrent login as an incident. [OWASP: Simultaneous Session Logons](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#simultaneous-session-logons)

If limiting session counts, specify counting rules, which session is kept, scope (per account vs. application), and concurrent login behavior. Do not treat browser tab counts as physical devices or apply the same limits blindly to service workloads.

## 7. Architecture from events to enforcement

### 7.1. Control path and audit path

```mermaid
flowchart LR
    S[Authoritative session and auth source] --> L[(Session or grant state)]
    S --> O[Outbox or reliable audit emitter]
    O --> V[Verify source, schema, order, and dedup]
    V --> D[Evaluate rules and signal quality]
    D --> C[Versioned response decision]
    C --> E[Enforcement at source and resources]
    L --> E
    E --> A[Application outcome and audit]
    V --> W[Pipeline health alerts]
```

Real-time controls must sit on paths capable of blocking before side effects occur. A dashboard detecting issues minutes later does not replace rejecting an invalidated credential at verification sources.

The audit path traces what happened, which decision was chosen, and enforcement effectiveness. If state changes and event emission occur in two independent steps, mechanisms such as transactional outboxes are needed to prevent event loss between them.

### 7.2. Separating session state from evaluation state

A session may remain valid in lifetime yet be action-restricted pending step-up. A suspicious event may await investigation while the session is already revoked. Therefore, separate:

- Validity state: active, expired, revoked, or closed.
- Usage conditions: challenge required, action-restricted, or other constraints.
- Case or evaluation state: newly detected, under verification, resolved, or closed as benign.

Closing an investigation case does not extend a session. Expiring a temporary restriction does not undo an independent revocation decision. Every transition requires clear conditions and authoritative sources.

### 7.3. Duplicate, late, and stale-generation events

Consumers need event IDs, correlation keys, and versioning rules. Never use network arrival order or client timestamps as the sole decision ordering.

A session ref may receive a new generation after re-authentication. Events from an old generation must not wrongly revoke the new session or restore old state. If policy demands acting beyond one generation, that scope must be explicitly declared and authorized.

Revocation, notification, and case creation require idempotency. At-least-once delivery can produce duplicate messages; never turn each duplicate into another score increment, MFA push, or additional lock decision.

### 7.4. Pseudocode for processing audit signals

```text
function processSessionSignal(envelope):
    event = verifySourceAndApprovedSchema(envelope)
    if not event.accepted:
        recordBoundedPipelineFailure("UNTRUSTED_OR_INVALID_EVENT")
        return

    if eventAlreadyProcessed(event.eventId, event.source):
        return

    target = resolveAuthoritativeTarget(event.sessionRef, event.generation)
    if target is not applicable:
        recordSafeStaleEventOutcome(event)
        return

    context = loadApprovedRiskContext(target, event)
    assessment = evaluateVersionedRule(event, context, context.quality)
    decision = chooseScopedResponse(assessment, target)

    persistDecisionAndDeliveryIntentIdempotently(event, decision)
    dispatchToAuthorizedEnforcementPath(decision)
```

This is an architectural sketch, not a complete detector. Checking "already processed" must bind atomically with persisting the decision to withstand concurrent consumers; reading a flag and writing later does not ensure idempotency.

This pseudocode does not replace refresh rotation handling at the issuer. Detecting reused old tokens and transitioning protective state must follow protocol semantics and that system's transactional capabilities.

### 7.5. Revocation effectiveness across services

Deleting client cookies does not revoke copied cookies. Stopping refreshes does not guarantee every API immediately rejects already-issued access tokens. Know each resource server's mechanism: session lookup, introspection, revocation lists, privilege versions, or other approved time-bounded methods.

If self-contained tokens remain accepted offline until expiration, document that practical limitation in requirements. Do not claim "instant revocation" when the system lacks supporting mechanisms.

Similarly, ending an application session does not necessarily end an IdP session. Re-authentication flows must ensure required freshness conditions are met rather than accidentally restoring access via an assertion from a stale IdP session.

## 8. Requirements set with acceptance criteria

| ID | Sample requirement statement | Acceptance criteria and evidence |
|---|---|---|
| REQ-SA-01 | Mandatory lifecycle events, signals, and responses must have defined schemas, sources, owners, and scopes. | Reconcile inventory across session services, IdP, APIs, and revocation paths; new sources are not trusted by default. |
| REQ-SA-02 | Logs and audits must use non-authorizing references, containing no raw session cookies, access tokens, or refresh tokens. | Synthetic credential fixtures never appear in payloads, metadata, alerts, or error logs outside profile. |
| REQ-SA-03 | Each rule must define signals, windows, quality, exceptions, version, and corresponding response. | Positive cases, benign contexts, and missing data produce explainable outcomes rather than opaque scores. |
| REQ-SA-04 | Easily spoofed client signals or single IPs must not become authentication proof or grounds for broad lockouts outside policy. | Test spoofed headers, VPNs, network switches, and User-Agents; no improper grants or mis-scoped locks. |
| REQ-SA-05 | Refresh reuse must be identified at the token-managing source per protocol; duplicate logs never trigger reuse conclusions. | Test old tokens, duplicate messages, client retries, and concurrent rotations; evidence distinguishes each case. |
| REQ-SA-06 | Step-up or restriction decisions must block targeted operations at APIs before side effects and clear only with valid proof. | Test UI bypass, wrong-session challenge, expired challenge, or post-revocation completion; unmet conditions block tasks. |
| REQ-SA-07 | Revocations must have defined scope and enforcement thresholds across enforcement points; alerts or client cookie deletion alone are insufficient. | Replay old credentials across APIs, instances, and load paths within measurement window; record actual denials. |
| REQ-SA-08 | Consumers and response mechanisms must safely handle duplicate, late, out-of-order, and stale-generation events. | Replay events; no score inflation, notification spam, wrong revocations, or session resurrection. |
| REQ-SA-09 | Pipelines must track latency, completeness, and time quality; data loss must never report as risk-free. | Inject source loss, slow queues, and clock skew; degradation states and profile responses trigger. |
| REQ-SA-10 | Users and operators must have authorized, policy-compliant ways to view, verify, recover, or terminate sessions. | Test cross-user, cross-tenant, and notification paths; no unauthorized viewing or termination. |
| REQ-SA-11 | Contextual data, baselines, audits, and derived artifacts must have defined purposes, permissions, retention, and post-restore handling. | Inspect queries, exports, alerts, caches, and snapshots; no revival of revoked states or unbounded retention beyond policy. |
| REQ-SA-12 | Rules and response levels must be evaluated for both detection capability and false blocking before expanding enforcement. | Report includes dataset, scope, evaluation labels, coverage, and user impact; error reduction preserves core controls. |

"Alert generated" is insufficient to accept REQ-SA-07. "No alerts seen" is also insufficient to conclude sessions are normal if event sources are down.

## 9. Measuring latency and detection quality

### 9.1. Separating milestones so latency is not hidden

```text
t_event    = event timestamp at authoritative source
t_ingest   = timestamp when pipeline ingests the event
t_decision = timestamp when response decision is durably persisted
t_apply    = timestamp when enforcement point applies required version
```

Ingestion latency is `t_ingest - t_event`; evaluation latency is `t_decision - t_ingest`. Revocation effectiveness must be measured from authoritative state-change commit to when new decisions are blocked at enforcement points.

Do not measure only from when a worker starts processing if events queued for minutes. Do not use client timestamps as reference baselines without trust mechanisms and skew bounds.

### 9.2. Illustrative targets

Under documented reference load and environment, a project might choose:

- Lifecycle events ingested with p95 ≤ 5 seconds and p99 ≤ 15 seconds under defined measurement conditions.
- Qualifying alerts delivered to on-call channels within 60 seconds of committed decision.
- After revocation commit at `t0`, all in-profile enforcement points stop allowing new access decisions on the revoked session within 30 seconds.
- For export operations requiring step-up, conditions checked before export; running first and waiting for batch detection is unacceptable.

These thresholds are examples, not default tool guarantees. Record load, scale, dependencies, error rates, and observation points; outage cases need separate targets and behaviors.

A message receipt ACK does not prove credentials are blocked. Check applied versions and test requests at the actual boundary. If one enforcement point misses targets, report non-compliant scope rather than averaging to hide slow instances.

### 9.3. Evaluating false positives and false negatives

With reliably labeled cases, calculate the ratio of confirmed risk-related signals or detected known risk cases. However, lack of labels for undetected behavior limits production false-negative conclusions.

Report challenge rates, disrupted users, revocations judged unnecessary, recovery completion rates, and investigation latency. Do not optimize alert counts simply by disabling key sources or raising thresholds so high every signal is missed.

Baselines must fit workload cohorts and avoid learning from poisoned data. Sustained high export volume does not become legitimate merely because a model got used to it. Rules for expired credentials or revoked sessions must never be overridden by behavioral baselines.

## 10. Scenario-based and failure-condition test design

### 10.1. Using purposeful synthetic data

Fixtures must include sessions, generations, tenants, token families, and events with known ordering. Network and location contexts are simulated; credentials belong strictly to test environments. Do not use real employee travel histories or tokens as test data.

Include policy-risky cases, benign lookalike contexts, and missing-data cases. If a test suite only runs "change IP then revoke," it proves the system locks users out, not that the response is appropriate.

### 10.2. Test case matrix

| Test case | Setup or action | Expected outcome |
|---|---|---|
| TC-SA-01 | Learner switches from Wi-Fi to cellular, no other signals | Responds per weak-signal profile; does not auto-lock all sessions |
| TC-SA-02 | VPN causes inferred location to change rapidly | Rule checks data quality; does not conclude hijacking from distance alone |
| TC-SA-03 | Two valid devices use two sessions within allowed policy | Not confused with one cloned session; sessions counted per rule |
| TC-SA-04 | Same session shows anomalous context plus sensitive export | Combined rule decides; blocks before export if step-up required |
| TC-SA-05 | Old token received by issuer after rotation | Detected per protocol and acts on exact grant; audit contains no tokens |
| TC-SA-06 | One refresh-success event replayed multiple times | No false refresh reuse, score inflation, or duplicate alerts outside policy |
| TC-SA-07 | Two tabs race refresh or confirmation response lost | Behavior matches protocol and retry policy; no unbounded old-token window |
| TC-SA-08 | Late, out-of-order, or old-generation event | Never revives old state or wrongly revokes new session |
| TC-SA-09 | Client sends fake IP, User-Agent, and `session_ref` | Produces no authoritative evidence or impact on others' sessions |
| TC-SA-10 | Slow queue, silent source, or clock skew | Degradation state active, latency measured accurately, never silently reports safe |
| TC-SA-11 | Revocation while access tokens remain unexpired and APIs active | New decisions blocked within profile threshold; gaps explicitly reported |
| TC-SA-12 | Delete cookie in one browser while keeping test copy | Not treated as server revocation; test copy checked at enforcement points |
| TC-SA-13 | Bypass UI to call API when step-up required | Protected task stays blocked until valid proof provided |
| TC-SA-14 | Wrong-session, wrong-subject, expired, or post-revocation challenge | Never unlocks privileges or restores sessions outside conditions |
| TC-SA-15 | Identical events flooded to cause notification or MFA spam | Appropriate limits applied; no multiplied responses from duplicates or unverified sources |
| TC-SA-16 | Tenant A user views or terminates Tenant B session | No metadata leakage and no unauthorized side effects |
| TC-SA-17 | Restore snapshot predating revocation or policy change | Current state reconciled before opening access; old sessions not revived |
| TC-SA-18 | Fixtures with cookies, fake tokens, and sensitive data in error paths | Never appear in logs, alerts, tickets, exporters, or copies outside profile |
| TC-SA-19 | Close investigation case after session was revoked | Never flips session back to ACTIVE or drops auth conditions |
| TC-SA-20 | Rule engine or state store temporarily unavailable | Executes degradation policy; never bypasses core controls |

Cases must traverse actual enforcement points and audit paths in test environments. A unit test verifying `sendAlert()` was called does not prove alerts reached the right person or access was blocked.

### 10.3. Given–When–Then criteria

```gherkin
Scenario: Stale events do not alter a newer-generation session
  Given session session-ref-test-42 generation 3 has been revoked
    And the user re-authenticated validly to create generation 4
    And the system scopes the decision under test to the old generation only
  When the consumer re-receives a risk event for generation 3
  Then the consumer does not restore generation 3
    And does not revoke generation 4 outside decision scope
    And does not send duplicate notifications for the same event
    And the audit clearly records the stale-event handling outcome
```

Add separate cases for policies intentionally revoking broader than one generation. Broad scope must never be inferred from a `subject_ref` supplied by an untrusted source.

### 10.4. Measuring responses at endpoints

For revocations, test APIs, instances, downloads, and remaining token-verification mechanisms in the system. Record commit time, enforcement application time, and post-cutoff request results—not just session service state.

For step-up, test UI bypass, challenge reuse, concurrent requests, and unlocked action scope. For notifications, check recipients, content, frequency, delivery errors, and absence of sensitive links or credentials outside profile.

Reports must state load, configuration, source completeness, timing data, and limitations. Detection rates on one scenario set do not prove ability to detect every hijack pattern in production.

## 11. Privacy, rule operations, and investigation

### 11.1. Collect only context needed for defined purposes

IPs, device histories, inferred locations, and activity times can form sensitive behavioral profiles. Never collect GPS locations, deep fingerprints, or behavioral biometrics merely because they might raise detection scores.

For each attribute, document purpose, detail level, source, accuracy, authorized readers, retention, and receiving systems. Granularity may be reduced in general streams while an authorized security zone retains necessary data per approved decisions.

Pseudonymous identities remain linkable. Mapping tables, correlation keys, or subject baselines require commensurate protection rather than sitting next to broad-access dashboards assuming dropping emails suffices.

### 11.2. Lifecycle must cover all derived artifacts

An illustrative policy may separate detailed contextual data, baselines for detection windows, audit decisions, and case files. Each carries its own purpose-bound retention; never inherit infinite case retention merely because an event once touched an investigation.

Baseline retention must fit evaluation windows and defined needs. When data expires, detectors must recognize changed history quality rather than treating missing baselines as proof of normal activity.

Cleanup covers indexes, caches, exports, notifications, tickets, analytics stores, and relevant backups. Upon restore, reapply retention and current revocation state before opening usage.

### 11.3. Users viewing and terminating sessions

Session management pages must verify the exact subject or authorized delegate, protect metadata, and never use `session_ref` as a credential. A user must not change a request ID to view or close someone else's session.

Device, time, and network info may be shown at appropriate detail, noting when location is inferred. Never assert exact physical location if data does not support it.

"This was me" or "trust device" flows must not clear risk using the suspected compromised session itself without meeting verification conditions. Recovery actions must match the chosen assurance level.

Notifications should direct users to controlled official channels, never asking users to send cookies or auth codes to support staff. Avoid content leaking extra information on lock screens or shared mailboxes.

### 11.4. Tuning rules without breaking core controls

New rules may run in shadow/observation mode to measure impact before enabling automated responses. Maintain evaluation sets, owners, versions, rollout criteria, and rollback plans.

Reducing false positives never means accepting expired credentials or revoked sessions. You may adjust weak-signal combinations, limit notifications, or improve clients, while keeping authentication and authorization boundaries intact.

If using statistical or ML models, document version, input quality, usage scope, evaluation criteria, and failure fallback. Unexplainable scores never replace safe-action requirements.

### 11.5. Auditing defensive actions themselves

Cases must link source events, signal quality, rules, decisions, affected targets, and enforcement outcomes. If a detector requests revocation and enforcement fails, that failure must be visible with follow-up paths.

Never log "confirmed session hijack" when only an IP shift or uninvestigated automated decision occurred. Labels must separate observations, inferences, protective actions, and investigation conclusions.

Evidence containing sensitive data stays in controlled zones. Tickets usually need only minimal references and descriptions; never copy tokens or full activity histories just to prove an alert fired.

## 12. Traceability from risks to evidence

| Risk | Related requirements | Architectural decisions | Key evidence | Example owners |
|---|---|---|---|---|
| R-SA-01, R-SA-03 | REQ-SA-01, REQ-SA-03, REQ-SA-06 | Signal contracts, per-action responses, API-level step-up | TC-SA-01 to TC-SA-04, TC-SA-13, TC-SA-14 | Identity, application teams |
| R-SA-02 | REQ-SA-05 | Rotation detection at authoritative source, clear grant scope | TC-SA-05 to TC-SA-07 | OAuth or IdP team |
| R-SA-04 | REQ-SA-07 | Stateful revocation, versioning, resource server verification | TC-SA-11, TC-SA-12 | Platform, application teams |
| R-SA-05 | REQ-SA-04, REQ-SA-08 | Trusted sources, deduplication, generations | TC-SA-06, TC-SA-08, TC-SA-09 | Pipeline, infosec teams |
| R-SA-06, R-SA-09 | REQ-SA-10, REQ-SA-12 | Benign contexts, response limits, recovery paths | TC-SA-01 to TC-SA-03, TC-SA-15, TC-SA-16 | Product, security teams |
| R-SA-07 | REQ-SA-09 | Lag, completeness, and degradation policy monitoring | TC-SA-10, TC-SA-20 | Logging, operations teams |
| R-SA-08 | REQ-SA-02, REQ-SA-11 | Non-authorizing references, separate audit zone and retention | TC-SA-18, access and lifecycle checks | Data owners, privacy |
| R-SA-10 | REQ-SA-08, REQ-SA-11 | State reconciliation, generations, verified restores | TC-SA-08, TC-SA-17, TC-SA-19 | Identity, operations teams |

Changing IdPs, SDKs, token models, proxies, geolocation, concurrency policies, or caches can invalidate detector assumptions. When changing them, update related requirements and tests—do not just tweak a dashboard threshold.

Traceability also clarifies limits: the system may block revoked credentials yet still miss cases where an attacker uses the same network and mimics legitimate behavior. Residual risks must be documented and mitigated with appropriate defense layers.

## 13. Applied exercise

A learning platform locks the entire account whenever IP changes. Logs contain raw cookies for correlation, while refresh reuse is inferred only from log line counts. Queues may deliver duplicate events and lag by minutes. The system reports revocation success as soon as cookies are deleted, yet APIs continue accepting unexpired access tokens. Users have no session-viewing page or recovery path when wrongly blocked.

Create an improvement specification covering:

1. Identify at least six risks and separate weak signals, authoritative outcomes, and pipeline errors.
2. Build an event catalog with schemas, trusted sources, `session_ref`, token family, and needed generations.
3. Write two rules specifying inputs, quality, windows, exclusions, responses, and test fixtures.
4. Define when to observe, notify, step-up, restrict, or revoke, with corresponding scopes.
5. Write at least six requirements with IDs, failure behaviors, owners, and acceptance criteria.
6. Design measurements from event to decision and effectiveness across each API; state limits of offline-verified tokens.
7. Build test cases for VPNs, multiple devices, concurrent refreshes, out-of-order events, late step-up, and restores.
8. Propose a data lifecycle, false-alert reduction strategy, and recovery path that preserves core controls.

A complete design must connect trusted signals, explainable decisions, properly scoped responses, and enforcement evidence. When combined with privacy bounds and quality measurements, session anomaly detection becomes an implementable, testable, and maintainable logging and auditing requirement across the system lifecycle.
