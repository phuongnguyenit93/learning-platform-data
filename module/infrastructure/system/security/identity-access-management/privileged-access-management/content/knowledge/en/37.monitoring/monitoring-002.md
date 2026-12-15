# Session activity monitoring — Monitoring privileged session activity

## 1. Objectives and scope

In Privileged Access Management (PAM), **session activity monitoring** is the observation and analysis of a privileged access session from the moment an access request is enforced until the session ends or is revoked. The goal is to answer four questions:

1. Which person or workload is actually using the privilege?
2. Which resource are they accessing, through which path, and with what effective privileges?
3. Does the activity match the approved purpose, scope, and duration?
4. When anomalous signs appear, does the operations team have enough data to evaluate and respond promptly?

This lesson focuses on **in-session activity**: logging into the target, privilege context changes, administrative operations, resource access, file transfers, and session termination. The principles apply to SSH, RDP, database administration, cloud administration sessions, and certain API flows. Actual visibility depends on the protocol, access mechanism, and deployed telemetry sources.

After this lesson, learners can design a minimal event set, correlate sessions with identities and approvals, build context-aware detection rules, triage alerts, and verify monitoring completeness.

Monitoring is a detection and evidence-generation layer. It must work alongside account inventory, least privilege, JIT/JEA, vaulting, credential rotation, and access-path controls. A dangerous activity does not become safe merely because it was recorded.

## 2. Distinguishing session monitoring from related functions

| Function | Key question | Common output | Limitations to understand |
|---|---|---|---|
| Access control | Should access be allowed to start or continue? | Allow/deny decision, privileges, and duration | A right decision at session start does not prove all subsequent actions are valid |
| Session activity monitoring | What is happening inside the session, and does it need attention? | Events, session state, anomaly signals, alerts | Sees only what telemetry sources provide |
| Session video or stream recording | Can the captured interaction be replayed? | Video, terminal stream, protocol recording | Does not necessarily capture full impact on the target system |
| Audit logging | Which events did the system record for traceability? | Authentication logs, configuration changes, data operations | May arrive late or lack linkage to the PAM request |
| Command analysis | What risk significance does a command or sequence of actions carry? | Action classification, behavior patterns | Displayed command strings do not always reflect actual processes and outcomes |

An RDP session may have video recording without structured events on processes executed. An SSH session may have a terminal transcript while tasks executed over a non-interactive channel do not appear in that transcript. An administration tool may log submitted commands without recording their full impact on the target.

Therefore, **observability** must be described accurately rather than applying a generic "recording enabled" label to every session type.

## 3. Session model to monitor

### 3.1. Requesting identity differs from the target account used

Suppose engineer Linh requests permission to modify configuration on a database server:

- Requesting identity: `linh@example.test`.
- Request ID: `req-8042`.
- Change ID: `chg-731`.
- Approved resource: `db-prod-07`.
- Target privileged account: `db-maint`.
- Approved duration: 30 minutes.
- Purpose: adjust connection configuration.

If the server log only records "`db-maint` logged in", the investigation team cannot attribute responsibility to the right person. PAM must link the requesting identity, the access session, and the target account. If Linh uses `sudo`, switches accounts, or opens a subsequent connection, the linkage chain must also be preserved to the extent telemetry allows.

Shared technical accounts require especially tight linkage. That a person was issued a credential does not by itself prove every subsequent activity under that account was performed by that person.

### 3.2. Lifecycle of a session

A practical model can track these states:

```text
Approved request
      |
      v
Session initiation --> Connection failed
      |
      v
Active --> Observation lost / disconnected
      |                    |
      |                    v
      |              Verify state on target
      v
Ended or revoked
      |
      v
Reconcile logs and close session record
```

"PAM disconnected the session" and "all privileges on the target have expired" are two states that must be checked separately. Tokens, child sessions, background processes, or still-valid credentials may persist depending on the system.

Do not mark a session as completely revoked solely because the PAM interface no longer displays the connection.

### 3.3. Interactive sessions and machine activity

For human-performed sessions, the unit of monitoring is typically an administrative connection with clear start and end timestamps.

For service accounts or workloads, a "session" may need to be represented by:

- A credential issuance or lease.
- An authentication event to a resource.
- An active interval of a workload instance.
- A sequence of API requests sharing an identity or execution context.

Do not force all API activities into an interactive session video model. Define an appropriate observation unit so you can still trace from the workload to privileges, resources, and operations.

## 4. Session activity collection architecture

A common monitoring flow consists of the following components:

```text
Identity + request + policy
              |
              v
     PAM gateway / broker --------> PAM session events
              |
              v
       Managed system ------------> Target audit / agent / telemetry
              |                                  |
              +---------------+------------------+
                              v
                  Collection and normalization
                              |
                              v
               Identity, session, entitlement correlation
                              |
                              v
               Detection --> Alerting --> Response
                              |
                              v
                   Controlled evidence retention
```

### 4.1. Observation at the gateway or broker

The gateway usually holds strong context on the access request: requester, approval, granted account, target destination, and expiration time.

A key check is whether the gateway actually observes activity inside the protocol or merely forwards the connection. If a stream is encrypted end-to-end and the gateway lacks an appropriate inspection mechanism, one cannot assume the gateway can read command contents.

An access path that bypasses the gateway can also create sessions completely outside this log source.

### 4.2. Observation at the target system

Operating system audits, security agents, database logs, or control plane audits can supplement with:

- Executed processes or administrative actions.
- Configuration and privilege changes.
- Accessed resources.
- Success or failure outcomes.
- Activities not passing through an interactive terminal.

Target sources may use different accounts or session IDs than the gateway. A linkage mechanism is needed, while acknowledging cases where data is insufficient to correlate with certainty.

### 4.3. Observation at the application and cloud layers

When administrators use graphical tools, APIs, or cloud consoles, application or control plane audits often provide better semantics than screen captures.

For instance, an event "added member to admin role" is more useful than a screenshot of a UI page. However, each service's audit has its own scope, latency, and configuration; it must be tested on the actual managed workflow.

### 4.4. Combining multiple sources without overclaiming

An inference chain might consist of:

1. PAM confirms Linh opened a session to `db-prod-07`.
2. The OS records a process running under account `db-maint`.
3. Database audit records a configuration change.
4. Events share a correlation ID or have a link proven via connection context.

Having only the same account name and close timestamps is a weaker link than a propagated and verified session ID. Cases where multiple people concurrently share an account must be marked ambiguous rather than attributed definitively to one person.

## 5. Minimal event set and data fields

### 5.1. Events to consider

| Event group | Examples | Monitoring purpose |
|---|---|---|
| Session initiation | Connection request, target auth success or failure | Confirm the session actually opened and reached the right target |
| Privilege context | Using admin account, privilege escalation, account switch | Track effective privileges during work |
| Administrative activity | Running tasks, modifying configuration, changing role membership | Compare actions against approved purpose |
| Resource movement | Opening connections to other systems, using out-of-scope resources | Detect activity expansion to unapproved targets |
| Data movement | File transfer, data export, clipboard use if observable | Assess risk of moving data out of allowed zones |
| Session control | Alerts, verification prompts, live monitoring, revocation | Record operational decisions |
| Termination | Logout, timeout, disconnect, forced termination | Reconcile lifecycle and remaining privileges |
| Collection health | Heartbeat loss, queue growth, delivery errors, delayed logs | Distinguish inactivity from data loss |

Some mechanisms like clipboard or file transfer are available only in specific protocols and configurations. Design documents must state "observed", "partially observed", or "not observed" for each capability.

### 5.2. Fields needed for correlation

A normalized event should consider these field groups:

- **Identifiers:** event ID, PAM session ID, target session or connection ID.
- **Actor:** requester or workload, target account, effective privilege.
- **Authorization:** request ID, approval ID, applicable policy, expiration.
- **Resource:** approved target, observed target, environment, criticality.
- **Activity:** action category, affected object, outcome, observation mode.
- **Time:** source occurrence time, ingestion time, timezone or UTC, clock skew if known.
- **Source and quality:** emitting system, schema version, data-loss indicators.
- **Evidence:** reference to protected logs or recordings, if available.

IP addresses and account names are useful context but should not be treated as unique identifiers. NAT, proxies, address reuse, or shared accounts can make them insufficient to distinguish actors.

### 5.3. Example of a data-minimized event

The example below is an illustrative schema, not a mandatory format for a specific product:

```json
{
  "schema_version": "1",
  "event_id": "evt-90218",
  "event_type": "privileged_action",
  "event_time": "2026-11-27T02:12:30Z",
  "ingest_time": "2026-11-27T02:12:33Z",
  "pam_session_id": "ps-8042-01",
  "target_session_id": "ts-611",
  "request_id": "req-8042",
  "change_id": "chg-731",
  "requester_id": "linh@example.test",
  "target_account": "db-maint",
  "effective_role": "database-maintenance",
  "approved_target": "db-prod-07",
  "observed_target": "db-prod-07",
  "action_category": "configuration_update",
  "object_type": "database_parameter",
  "result": "success",
  "source": "target-audit",
  "observation_mode": "structured_event",
  "correlation_confidence": "high",
  "sensitive_fields": "omitted",
  "evidence_ref": "evidence://pam/ps-8042-01/evt-90218"
}
```

The event shows that a configuration change was observed. It is not enough to conclude the change matches `chg-731`; approved parameters and values must be cross-checked at a source with appropriate access permissions.

Do not place passwords, private keys, tokens, or full sensitive output contents into events just to "have enough evidence". Evidence references must also be access-controlled and never become public links to raw recordings.

## 6. Linking activity to approved scope

### 6.1. Do not check only the username

Approval context should be sufficient to answer:

- Who is allowed to use the privilege, and via which authentication method?
- Which resource or resource set can be accessed?
- Which role or account can be used?
- Which task group is permitted?
- During what time window is the privilege valid?
- Are there device, location, or additional monitoring conditions?

A valid login session can still perform actions outside its intended purpose. If an approval only states "fix system" without a useful scope, monitoring struggles to distinguish normal maintenance from over-privileged actions.

### 6.2. Tracking privilege changes within a session

Someone may enter a session with low privileges and escalate during work. Observe context-switching events if the source supports them:

```text
Identity Linh
  -> request req-8042
  -> PAM session ps-8042-01
  -> target account db-maint
  -> escalate privilege or switch role
  -> admin action on db-prod-07
```

If only the initial account is recorded, alerts may misjudge the actual privilege used.

JEA or task-restriction mechanisms help narrow allowed actions. Monitoring still needs to check actual activity, execution outcomes, and paths that could bypass those restrictions.

### 6.3. Tracking subsequent connections

During a session to server A, an administrator may open a connection to B. If PAM records only the initial target A, activity on B may be missed.

Remediation includes appropriate network path controls, target telemetry collection, and child-session linkage when data exists. Do not treat the appearance of a second connection as a violation in every case: some maintenance tasks require multiple targets, yet that scope must be defined and verified.

### 6.4. JIT expiration and session duration

Define clear policy for when a JIT entitlement expires:

- Block new session creation.
- Revoke the privilege or lease.
- Require termination of existing sessions.
- Allow a controlled grace period for running tasks.

These behaviors depend on design. Monitoring should separately check grant expiration, connection status, and ongoing activity on the target.

## 7. Designing anomaly detection

### 7.1. Combining action, privilege, and context

A single signal is often insufficient to classify severity. Consider simultaneously:

- Resource sensitivity level.
- Privilege used and approved scope.
- Action type and actual outcome.
- Time, device, and access path.
- Sequence of activities before and after the signal.
- Confidence of identity linkage.
- Telemetry completeness.

For example, exporting a configuration file during a maintenance window may be normal. Exporting large data from a production system, through an unapproved target, and after privileges have expired requires a different evaluation.

### 7.2. Useful rule groups

| Signal | Context to add | Evaluation direction |
|---|---|---|
| Admin action outside request scope | Request content, approved task type, resource | Verify unauthorized privilege expansion vs. under-detailed request |
| Activity continuing after expiration | JIT policy, revocation status, source timestamp | Check actual privileges and sessions on the target |
| Changes to logging or monitoring mechanisms | Approved change, independent telemetry source | Assess potential loss of visibility |
| Adding accounts or granting elevated roles | Maintenance purpose, approver, recipient | Assess risk of creating persistent privileges |
| Accessing a target other than approved target | Valid target list, child connections, purpose | Distinguish multi-target tasks from unauthorized expansion |
| Multiple failures followed by success | Config errors, credential rotation, source address | Verify attack, credential misuse, or operational issue |
| Telemetry loss while session remains active | Collector health, target logs, pipeline lag | Investigate blind spots and reliability of conclusions |

Logging changes are notable signals, yet they can also belong to a legitimate maintenance request. Alerts must preserve evidence and context so handlers can decide.

### 7.3. Example detection logic

The pseudocode below illustrates a detection rule; it does not automatically terminate sessions:

```text
on receiving privileged_action:
    normalize timestamp and event source
    deduplicate by event_id within source scope

    if not confidently linked to a session:
        create an identity-reconciliation task
        do not attribute definitive responsibility to one person

    lookup approved scope of the session

    if observed_target is outside approved target set:
        emit alert "target_scope_mismatch"

    if action occurred after privilege expiration
       and no valid extension exists:
        emit alert "activity_after_expiry"

    if action type affects audit mechanisms:
        attach change ID and collector status
        emit alert scaled to resource criticality
```

Time comparisons must use occurrence time with a clock-skew handling policy. A log received after privilege expiration may describe an action that occurred earlier. Using `ingest_time` instead of `event_time` in all cases will generate false alerts.

### 7.4. Limitations of command-string-based rules

Do not merely search for keywords in a terminal and conclude impact:

- A command string could be text being viewed or typed in an editor.
- A tool may perform the same task via an API or graphical interface.
- Scripts, aliases, different shells, and non-interactive sessions alter displayed strings.
- A submitted command may fail or not produce the expected impact.
- An apparently harmless string may invoke a script that modifies the system.

Whenever possible, combine target actions, processes, modified objects, and outcomes. Clearly mark signals as "observed intent", "executed", or "confirmed impact".

### 7.5. Baselines and exceptions

Baselines should be built by role, resource, environment, and task type. Do not use one threshold for all accounts.

Exceptions need an owner, scope, and expiration date. An exception to reduce alerts during a maintenance window must not inadvertently turn off monitoring for all future sessions of an admin account.

Track both false positives and known missed cases. Fewer alerts do not by themselves prove better detection quality.

## 8. Live monitoring and alert handling

### 8.1. Minimal handling workflow

A useful alert should lead to clear actions:

1. Confirm the alert belongs to the right session, actor, and resource.
2. Check timestamps, event sources, and correlation quality.
3. Cross-check request, approval, change ID, and maintenance window.
4. Verify whether the action succeeded, failed, or was only partially observed.
5. Assess impact and whether the activity is still ongoing.
6. Choose a response according to authority and runbook.
7. Record the decision, handler, timestamp, and evidence references.

Live viewing of screens or terminals is a privileged permission. Monitors must be authorized, and every access to recordings or live observation must be audited.

### 8.2. Response tiers

| Response | When it may be appropriate | Conditions to verify |
|---|---|---|
| Enrich context and monitor | Weak signal, violation unconfirmed | Do not overlook other strong signals or telemetry loss |
| Contact for verification via approved channel | Need to distinguish maintenance from unauthorized use | Authenticate the right person; do not rely solely on info inside the suspect session |
| Increase monitoring or require step-up auth | Sensitive activity needing identity or purpose verification | Mechanism supports it and operational authority is defined |
| Revoke or terminate session | Confirmed violation, ongoing risk, or per emergency rules | Authority, operational impact, ability to revoke on target |
| Trigger incident response | Suspected credential exposure, privilege abuse, or harmful changes | Coordinate PAM, SOC, system owner, and incident lead |

Do not automatically terminate every session with a high risk score. Running tasks may involve critical services. Response policies must specify which cases are automated, emergency stop conditions, and how operational impact is handled.

Conversely, verification requirements must not become an excuse for delay when the runbook authorizes emergency response to clearly dangerous behavior.

### 8.3. After session termination

Terminating a session does not finish all work. Depending on the situation, verify:

- Target connection has closed.
- Temporary privileges, tokens, or leases were revoked as designed.
- Credentials requiring rotation have been processed.
- Child sessions and background processes have been evaluated.
- Newly created accounts, keys, or roles have been checked.
- Configuration and data changes have been reconciled by the system owner.
- Evidence and timeline have been preserved.

Credential rotation blocks some subsequent uses yet does not necessarily terminate existing tokens, connections, or processes. Check each state type rather than using one action as a substitute for all.

## 9. Protecting monitoring data and evidence

### 9.1. Purpose-driven collection

Session data may contain secrets, customer data, screen contents, or internal information. Collection design should specify:

- Which fields are genuinely needed for detection and investigation.
- Which contents must be stripped or masked before storage.
- Which sources risk accidentally capturing secrets.
- Who may view metadata, detailed contents, and raw recordings.
- Retention periods per the organization's defined requirements.

Masking a value in the playback UI does not mean raw data in storage has been removed. Check masking points and scope of application: events, transcripts, video, search indexes, exports, and backups.

Do not hash passwords or tokens as a default "safe hiding" way to store them in logs. A safer approach is usually not collecting secrets at all and using non-secret reference identifiers.

### 9.2. Privilege separation and access control

Separate permissions should be considered for:

- Operating sessions.
- Viewing status and metadata.
- Live monitoring.
- Playing back recordings.
- Exporting evidence.
- Modifying monitoring policies.
- Administering storage repositories.

Someone holding elevated privileges on a target system should not implicitly hold permission to delete or alter evidence of their own sessions.

Recording viewing rights should also follow least privilege, have a stated purpose, and be audited. Monitoring data must be encrypted in transit and at rest, with key management aligned to the operational model.

### 9.3. Integrity and traceability

For records requiring preservation, store event IDs, sources, ingestion timestamps, correlation IDs, and integrity check information. Tamper-resistant storage mechanisms or signatures must be designed alongside access control and key management.

A hash helps detect changes when a trusted reference value exists. It does not by itself prove data completeness, source honesty, or that no events were dropped before collection.

When exporting evidence, record who exported it, when, scope, case ID, and integrity checks. Avoid exporting raw recordings into uncontrolled communication channels.

## 10. Monitoring the monitoring system itself

### 10.1. No logs differs from no activity

An empty dashboard can result from:

- No active sessions.
- Stopped collector or agent.
- Network path failure.
- Disabled target auditing.
- Congested or out-of-space pipeline.
- Schema change causing parsers to drop events.
- Clock skew causing queries to miss data in the viewed range.

Therefore, independent health signals are required, such as heartbeats, ingestion lag, failed event counts, queues, and storage utilization.

### 10.2. Distinguishing quality states

Monitoring quality for each session can be represented by states such as:

- **Complete as designed:** required sources are active and reconciled.
- **Reduced observability:** a source is missing or lag exceeds threshold.
- **Undetermined:** insufficient data to assert session and activity match.
- **Lost observability:** a required source disconnected while the session could still continue.

"Complete as designed" still means sufficient relative to the committed source set and scope. It does not mean every possible action on the system is visible.

### 10.3. Policy when recording capability is lost

The organization must decide in advance how to handle unavailability of required recording or telemetry:

- Are new sessions allowed to open?
- May existing sessions continue?
- Is there a controlled emergency access mechanism?
- Who accepts the risk and for how long?
- Which alternative evidence sources are needed?
- How will reconciliation happen upon recovery?

Do not assume every system must share the same fail-open or fail-closed behavior. Decisions depend on resource criticality and operational requirements, yet must have an owner, scope, and decision trail.

If a gap of lost data cannot be recovered, the record must show that blind spot. Do not fabricate guessed events to make a timeline look continuous.

## 11. End-to-end practice scenario

### 11.1. Context

Linh is approved to access `db-prod-07` for 30 minutes to adjust a parameter per `chg-731`. PAM issues session `ps-8042-01` using account `db-maint`.

The simulated dataset has these events:

| UTC timestamp | Source | Event |
|---|---|---|
| 02:00:00 | PAM | Privilege window starts, expected end 02:30:00 |
| 02:02:10 | PAM gateway | Session to `db-prod-07` opened |
| 02:12:30 | Target audit | Parameter change succeeded |
| 02:18:00 | Target audit | Added an admin role to another account |
| 02:19:10 | Collector health | No heartbeat received from target audit source |
| 02:20:00 | PAM gateway | Session still connected |
| 02:24:00 | Central ingestion | Late arrival of an event with event time 02:17:40 |
| 02:30:00 | PAM | Privilege expired, revocation request issued |
| 02:31:00 | Target source | Records session or task still active |

Timestamps and resource names are for exercise purposes only.

### 11.2. Analysis

**Parameter change at 02:12:30:** actual parameters must be cross-checked against `chg-731`. Knowing the action succeeded is insufficient to conclude it matched the request.

**Role grant at 02:18:00:** may be outside the parameter-adjustment purpose. Check the recipient, role, actor, and whether additional approval exists. If data is insufficient for identity attribution, reflect correlation confidence.

**Heartbeat loss at 02:19:10:** open an observability-loss issue, check independent sources, and check session-continuation policy. Do not conclude Linh disabled auditing solely from the lost heartbeat.

**Late-arriving event at 02:24:00:** order the timeline by occurrence time 02:17:40 while keeping ingestion time to evaluate lag. Check for clock skew or duplicates.

**Activity at 02:31:00:** verify whether it is an open connection, background process, or new admin action. Cross-check expiration policy and actual revocation outcomes.

### 11.3. Expected handling record

The final record should state:

1. Appropriate, undetermined, and confirmed out-of-scope actions.
2. Identity linkage with evidence and confidence level.
3. Periods of reduced or lost observability.
4. Response decisions, authorized decision-maker, and timestamps.
5. Post-revocation verification of privileges, connections, and tasks.
6. Protected evidence references.

If it is not yet determined whether the role-granting behavior was valid, the appropriate status is "investigating"; do not automatically conclude "safe" simply because the session ended.

## 12. Testing the monitoring design

Execute tests in a test environment or authorized resources using synthetic accounts and data.

| Test case | Expected observable outcome |
|---|---|
| Open valid session, run approved task, log out | Links request, identity, target account, activity, and termination |
| Failed login followed by success | Retains outcomes for each attempt without conflating into one login |
| Escalate privilege in session | Shows new effective privilege when source supports it; otherwise documents gap |
| Perform simulated out-of-scope task | Alert includes request and scope for comparison |
| Open second connection to test target | Observes or clearly highlights blind spot for child sessions |
| Disconnect collector via approved test script | Triggers health alert and reduced-observability session state |
| Send delayed logs or duplicate events | Timeline follows time policy without duplicating actions |
| Let test privilege expire | Verifies outcomes at gateway, target privileges, and remaining tasks |
| Inject fake secret string into test flow | Verifies data minimization at checked storage and export locations |
| Open or export recording with under-privileged account | Access is blocked and audited as designed |

Do not use real secrets to test data masking. If a capability is not yet implemented, test results should state lack of coverage explicitly rather than marking compliant merely because another log source exists.

Test evidence should be tied to specific sessions so others can repeat tests and understand limitations.

## 13. Meaningful operational metrics

### 13.1. Session coverage

An illustrative measurement:

```text
Coverage =
  In-scope sessions with all required telemetry sources
  ----------------------------------------------------
  Total identified sessions within monitored scope
```

The denominator must come from an inventory or sufficiently independent reconciliation source. Counting only sessions that passed through PAM can miss bypass access and create an artificially high coverage impression.

Break down by protocol, environment, resource, and risk tier, because an aggregate ratio can easily hide critical resource groups lacking monitoring.

### 13.2. Quality and latency

Other metrics include:

- Rate of sessions confidently linked to requesting identities.
- Rate of events containing all required fields.
- Latency from event occurrence to ingestion and alert generation.
- Duration of reduced or lost observability.
- Time to verify, triage, and respond to alerts.
- Verified false-positive rate.
- Number of missed cases discovered through testing or investigation.
- Rate of revocation requests with confirmed outcomes on targets.

Use percentiles or latency distributions when appropriate; averages can mask long delays. Target thresholds must align with resources and organizational response capacity rather than copying one generic number for every environment.

## 14. Common mistakes

**Equating recording with full monitoring.** Describe each observable action type and the source used for verification.

**Recording only the admin account name.** A linkage chain from person or workload to request, session, privilege, and resource is required.

**Concluding from a single command string.** Distinguish displayed text, submitted operation, execution, and impact.

**Using ingestion time to decide all deadline violations.** Retain both event time and ingestion time along with a clock-skew handling policy.

**Treating missing logs as inactivity.** Health telemetry and explicit blind-spot marking are required.

**Assuming session end means all privileges are revoked.** Verify tokens, leases, child sessions, and target tasks by system type.

**Collecting full contents for investigative convenience.** Minimize data, separate viewing permissions, and verify where masking actually applies.

**Automating responses without a runbook.** Trigger conditions, authority, and operational impact assessment are needed.

**Broadly disabling rules to reduce noise.** Narrow, owned, time-bound exceptions along with miss-detection checks are needed.

## 15. Knowledge self-check

1. Why is the log "admin account logged in successfully" insufficient to identify the responsible person?
2. How do screen recordings and structured target audits complement each other?
3. What data is needed to evaluate whether an activity exceeded approved scope?
4. Does a log received after JIT expiration always prove the action happened after expiration?
5. When the gateway closes a connection yet a background process remains running, which states must be verified?
6. How do you distinguish inactivity from loss of observability?
7. Why does a recording's hash not by itself prove the record is complete?
8. When should a signal receive additional monitoring, and when can revocation be triggered per runbook?

A session monitoring design meets requirements when it can connect actions to actors and privilege scopes using sufficiently trustworthy data, detect significant deviations, point out blind spots, and support controlled responses. That quality must be proven through test sessions and real reconciliations.
