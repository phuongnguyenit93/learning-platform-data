# Break-Glass Logs

## 1. Objectives and Scope

In Privileged Access Management (PAM), **break-glass** is an emergency access mechanism used when normal administrative paths are unavailable or cannot support a recovery scenario. Examples include IdP outages, authentication misconfigurations locking administrators out, or failures of the temporary privilege-granting platform. Depending on the system, emergency paths may use backup accounts, local accounts, separately held credentials, or a pre-designed exception granting workflow.

This lesson focuses on **logs of break-glass usage**, from preparation, retrieving access means, logging in, and executing actions to closing sessions and post-incident review. The goal is to reconstruct the evidence chain:

> Which person used which privileged identity, for which incident, on which resource, doing what, with what outcome, and who verified termination of access?

After this lesson, learners will be able to:

- Identify events to collect across identity, custody, PAM, and target system layers.
- Design records with stable identifiers, unambiguous timestamps, and multi-source correlation capability.
- Detect emergency usage and observation gaps without mistaking missing logs for absence of activity.
- Protect logs, design fallback logging paths, and organize evidence-backed post-incident reviews.
- Practice reconstructing a break-glass session in a simulated environment.

Event names, data fields, alert thresholds, and durations in examples are **illustrative designs**, not mandatory schemas for a specific product or rules applicable to every organization.

## 2. Why Does Break-Glass Require a Separate Log Chain?

### 2.1. Exception Paths May Bypass Normal Observation Points

In normal administrative flows, PAM verifies the user, issues credentials, enforces privilege bounds, and records sessions. When break-glass goes directly to a target system, parts of this chain may be absent. Consequently, concluding “no session appears in PAM, therefore no privileged access occurred” is false when an out-of-band emergency path exists.

Break-glass does not automatically mean skipping authentication, ignoring all policies, or using shared passwords. Exact design depends on the platform. What must be known clearly is **which controls remain active, which controls are substituted, and which sources still observe activity**.

| Characteristic of Emergency Path | Risk to Evidence | Recording Requirement |
| --- | --- | --- |
| Bypasses PAM gateway | No PAM recording available | Collect authentication and action logs directly at target; mark recording unavailable |
| Uses identity accessible by multiple people | Account does not identify the human by itself | Store custody handoff chain, recipient, and session-linking evidence |
| IdP or management network disrupted | Cannot query familiar identity sources | Prepare fallback identifiers and verification methods beforehand |
| Ticketing or approval workflow down | Missing incident ID or decision in primary system | Record temporary emergency ID and decision via fallback channel, reconcile later |
| Central log collection disrupted | Events arrive late or are lost | Persist durably at source or fallback collector; disclose gaps |
| Very broad privileges | Single session can create extra access paths | Capture changes to roles, accounts, credentials, and audit configuration |

### 2.2. Three Types of Evidence Must Be Distinguished

**Intent evidence:** emergency request, allowed scope, decision maker, and justification. This is evidence of what was requested to be done.

**Access evidence:** successful or failed authentication, identity used, connection source, and session. This is evidence of who or which identity the system observed accessing.

**Action and outcome evidence:** APIs called, resources modified, privileges granted, before/after states, and execution results. This is evidence of what actually happened at the target.

An approved ticket does not prove actions stayed within scope. A successful login also does not prove which configuration was edited. Conversely, a denied request still requires retention because it may reveal attempts to abuse the emergency path.

## 3. Event Lifecycle to Collect

Do not start logging only when the emergency account logs in. Earlier changes to accounts, credentials, custodian lists, or monitoring settings may determine the root cause of an incident.

| Stage | Illustrative Events | Content to Prove |
| --- | --- | --- |
| Preparation | EMERGENCY_IDENTITY_REGISTERED, CUSTODIAN_CHANGED | Which identities are emergency-scoped, who manages them, which config version |
| Mechanism change | CREDENTIAL_REPLACED, AUDIT_SETTING_CHANGED | Who changed authentication means or observability |
| Usage initiation | EMERGENCY_REQUESTED, EMERGENCY_DECISION_RECORDED | Incident, need, scope, decision maker, and timestamp |
| Handoff | CREDENTIAL_CHECKED_OUT, DEVICE_RELEASED | Who received access means, from whom, under which procedure |
| Access | AUTHENTICATION_ATTEMPTED, SESSION_STARTED | Technical identity, source, outcome, and observed session |
| Operations | PRIVILEGED_ACTION_COMPLETED, ROLE_ASSIGNED | Resource, action type, outcome, and modified privileges |
| Monitoring | ALERT_CREATED, ALERT_ACKNOWLEDGED | Whether alerts were generated, delivered, and acknowledged by responders |
| Termination | SESSION_ENDED, ACCESS_EXPIRY_VERIFIED | Session ended and temporary privileges verified expired |
| Control restoration | CREDENTIAL_RESECURED, TEMPORARY_GRANT_REMOVED | Access means re-secured, spawned privileges remediated |
| Post-incident review | EMERGENCY_REVIEW_COMPLETED | Evidence reconciled, gaps noted, and follow-up actions |

The names above are an illustrative taxonomy only. Some systems emit no checkout event because access means sit in an offline safe; some emit no logout when a browser closes abruptly. Designs must specify alternate sources and observation limits rather than fabricating success records to fill a table.

**Separate request, outcome, and verification.** “Sent session revocation request” differs from “verified session is no longer usable.” “Requested credential rotation” differs from “new credential works and old credential is invalid under platform mechanics.”

For time-bound JIT privileges, log the granted duration and expiration verification result. For emergency accounts designed with standing privileges, do not assume ending an incident means deleting the account or stripping all its rights. Post-incident review must reconcile against the approved model while removing any privileges outside that model.

## 4. Log Collection Architecture When Management Infrastructure Itself Is Failing

### 4.1. Use Multiple Observation Sources with Distinct Roles

A reference architecture:

~~~mermaid
flowchart LR
    C[Custody and emergency decisions] --> A[Audit evidence store]
    I[IdP or target authentication] --> Q[Collector and durable queue]
    T[Target system action audit] --> Q
    P[PAM or gateway if still operational] --> Q
    Q --> A
    Q --> D[Detection and correlation]
    D --> N[Alerting channel and on-call]
    N --> R[Incident record and post-review]
    A --> R
    H[Pipeline health monitoring] --> N
~~~

Not every source is always available. For instance, losing PAM while target auditing still runs is a different degraded state from losing both PAM and target auditing.

Each source should have a brief operational profile:

- Event types it can and cannot supply.
- Collector identity, first durable persistence point, and forwarding mechanism.
- Expected latency, buffer capacity, and near-full indicators.
- Permissions required to alter source configuration or delete data.
- Fallback plan when the source cannot emit logs, and accountable owner.

A SIEM alert only proves the detection mechanism saw some data. It does not replace raw records at the source. Conversely, having source records not yet delivered to detection means investigative capability may remain while real-time response capability degraded.

### 4.2. Avoid a Single Point of Failure for Both Access and Alerts

If an IdP outage forces administrators to use break-glass, yet the on-call mailbox and alert acknowledgment tool also authenticate solely through that same IdP, alerts may exist with nobody able to read them.

Assess dependencies of both access paths and notification paths: DNS, network, identity, collaboration platforms, authenticators, and power. Choose fallback channels matching the organization's failure modes; merely “having two channels” fails if both depend on the same broken service.

Fallback alerts should carry minimal information: alert ID, environment, technical identity, timestamp, and instructions to contact via designated channels. Never send credentials, tokens, or links granting direct access to session recordings.

### 4.3. When Collectors or SIEM Are Unavailable

A plan must be designed in advance rather than improvising by disabling auditing:

1. Continue writing at the source or a protected durable queue.
2. Record degraded state, detection time, and affected sources.
3. Use fallback communication channels to report break-glass usage and observability status.
4. Monitor buffer capacity, write errors, and unforwarded duration.
5. When collection recovers, resend using original identifiers and reconcile received data.
6. Include gaps, late-arriving data, and unrecoverable events in the post-incident review record.

Buffering helps only when data is truly persisted durably. An in-memory queue does not survive process or server crashes. Durability must be verified against the specific implementation and failure model.

If buffers fill up or the source cannot persist logs, an organization-approved operational decision must exist for that scenario: which severity of emergency may proceed, which witness sources apply, who assumes accountability, and which risks must be logged. No “always block” or “always allow” rule fits all systems. Never report “fully audited” in this state.

## 5. Linking Humans to Emergency Identities

### 5.1. Separate the Operator's Identity from the Access Account

Suppose the technical account is `emergency-admin-02`, and the operator is staff member `OPS-042`. Target authentication records may contain only `emergency-admin-02`. Linking to `OPS-042` requires additional evidence from handoff records, workstation used, on-call schedules, or independent verification channels.

| Component | Meaning |
| --- | --- |
| person_id | Operator identifier from human identity management source |
| principal_id | Stable identifier of the identity authenticated by the target system |
| principal_name | Display name or login name at event time |
| custodian_id | Person holding or handing off emergency access means |
| decision_maker_id | Person making decisions under the emergency procedure |
| attribution_basis | Source used to link person to session |
| attribution_state | Linkage state: reconciled, provisional, or unattributed |

Never populate `person_id` with the on-call engineer just because “it was probably them.” If only user self-reporting exists, record it as self-reported awaiting reconciliation. Evidence that a credential was handed to one person also does not prove every subsequent action on that account was performed by that person.

Prefer stable, scoped identifiers—for example `tenant_id` combined with `principal_id`. Login names can change; the same name string can appear in two different environments.

### 5.2. Use One ID per Activation; Do Not Force Every Source into One Correlation ID

One emergency activation may involve multiple logins, multiple resources, and multiple sessions. Distinguish:

- **emergency_use_id:** one activation of the emergency procedure.
- **incident_id:** related business or technical incident.
- **source_event_id:** event identifier emitted by each source.
- **session_id:** session on a specific system, which may not exist.
- **request_id or correlation_id:** request identifier provided by the source.

Not every source accepts `emergency_use_id`. When unavailable, create separate linkage records connecting identifiers alongside evidence sources and verifier. Never modify raw records to pretend a source emitted a field it actually did not.

Correlation by account, IP, and timestamp is only a linkage hypothesis. NAT, proxies, shared hosts, or clock skew can make separate actions look alike. Without trusted session identifiers, express linkage confidence rather than claiming exact attribution.

## 6. Illustrative Event Schema

Below is a synthetic event produced by a normalization layer. All values are illustrative data containing no real credentials.

~~~json
{
  "schema_version": "1.0",
  "event_id": "norm-000184",
  "event_type": "AUTHENTICATION_ATTEMPTED",
  "occurred_at": "2026-08-18T02:03:12.431Z",
  "observed_at": "2026-08-18T02:03:15.082Z",
  "source": {
    "system": "identity-audit",
    "scope_id": "lab-tenant-a",
    "source_event_id": "src-auth-68192"
  },
  "emergency_use_id": "BG-LAB-027",
  "incident_id": "INC-LAB-104",
  "principal": {
    "id": "emergency-object-02",
    "name": "emergency-admin-02",
    "classification": "EMERGENCY_ACCESS",
    "registry_version": "registry-18"
  },
  "person_attribution": {
    "person_id": "OPS-042",
    "state": "PROVISIONAL",
    "basis": "custody-record-C-117"
  },
  "target": {
    "environment": "lab",
    "resource_id": "lab-tenant-a"
  },
  "connection": {
    "source_ip": "192.0.2.24",
    "workstation_id": "PAW-LAB-03"
  },
  "authentication": {
    "outcome": "SUCCESS",
    "method_category": "HARDWARE_BACKED"
  },
  "session_id": null,
  "correlation": {
    "source_correlation_id": "auth-req-094",
    "link_basis": "custody-plus-source-context"
  },
  "mode": "EMERGENCY",
  "evidence_ref": "evidence://lab/source-auth/src-auth-68192"
}
~~~

Points to preserve clearly:

- `occurred_at` is event time per source; `observed_at` is time the collection system saw the event. Both use UTC in the example.
- `SUCCESS` refers to the observed authentication outcome; it does not mean the usage was approved or all actions succeeded.
- `person_attribution` in `PROVISIONAL` state shows human linkage has not yet been finally verified.
- `session_id` is `null` because the source did not supply one. Never synthesize a fake `session_id` and use it as proof of a target session.
- `principal.classification` comes from a versioned registry. The normalizer must record classification basis rather than trusting self-reported labels from the accessor.
- `evidence_ref` is an illustrative reference. Production systems must enforce read access controls and never turn it into a public URL or bearer token.
- Normalization-layer `event_id` differs from `source_event_id`. When resending the same source event, the system needs duplicate detection matching the source's scope.

For privilege-changing operations, add fields such as action, `target_resource_id`, `requested_role`, outcome, `provider_error_code`, and sanitized before/after config references. Do not lump all details into a hard-to-query message string.

### 6.1. Do Not Log Secrets in Audit Logs

Logs need to prove which credential or access means was used, without containing its secret value.

Do not log:

- Passwords, recovery codes, OTPs, private keys, or secret contents.
- Access tokens, refresh tokens, session cookies, and Authorization headers.
- URLs or query strings containing credentials.
- Full commands or request bodies when they contain secrets.
- Screenshots or recordings not yet assessed for data exposure risks.

You may log `credential_reference`, secret version, authenticator identifier, or handoff ID per policy. Do not hash passwords to use as “audit fingerprints”; hashes still create secret-guessing risks.

Input data must be serialized in structured formats and control characters handled upon display. User-entered emergency reasons must never inject fake log lines or cause log viewers to misinterpret them as separate events.

## 7. Detection and Alerting

### 7.1. Detect Every Usage Attempt and Classify

Emergency accounts are normally dormant, so any usage is a signal requiring review. Do not monitor only successful logins. Failed attempts, checking out access means without logging in, or altering monitoring settings can all be noteworthy.

| Signal | Illustrative Handling | What to Verify |
| --- | --- | --- |
| Any authentication attempt using an emergency identity | Generate alert or detection case per defined priority | Success/failure, source, operator, related incident |
| Account used outside known activation | High-priority investigation | Unsynchronized fallback process or unauthorized use |
| Multiple failed authentications | Correlate failure sequence and subsequent events | Mistyped valid means, account probing, or attack |
| New identity, role, or credential added | Tie to recovery scope and expiration | Whether persistent post-incident privileges were created |
| Audit, collector, retention, or alert rule altered | Notify appropriate monitoring group | Who changed, purpose, whether independent observation remains |
| No termination confirmation past expiration | Require checking target sessions and privileges | Session still active or merely missing termination event |
| Pipeline unhealthy during emergency use | Alert on observability degradation | Which source dropped, since when, whether data buffered |

Drills must still emit events and test alerting paths. An `exercise_id` can be attached and on-call staff instructed to handle per plan; do not disable logging globally to avoid noise.

Specifically, a user-declared mode of `DRILL` is insufficient to suppress alerts. Drill verification must reconcile against a trusted schedule matching time, identity, and scope.

### 7.2. Vendor-Neutral Detection Logic Example

The following pseudocode assumes events are normalized and a registry stores identity classification history:

~~~text
for each newly_observed_event:
    identity = find_identity_in_registry(
        scope_id = event.scope_id,
        principal_id = event.principal_id,
        at_time = event.occurred_at
    )

    if identity is classified as emergency
       and event is an authentication attempt:
        persist_detection(
            key = source_system + scope_id + source_event_id,
            outcome = event.authentication_outcome,
            source_reference = event.source_reference
        )
        enqueue_notification_for_reliable_delivery()

    if event changes emergency identity controls
       or changes the monitoring path:
        persist_control_change_detection()
        enqueue_notification_for_reliable_delivery()
~~~

This is illustrative logic, not an API or rule to paste directly into a SIEM. The registry requires change management and sufficiently fast synchronization. A newly created identity not yet in the registry can be missed by specialized rules, so general monitoring of account and privileged-permission changes remains essential.

When reading streams with late-arriving events, rely on ingestion mechanisms or stream checkpoints so data is not skipped simply because `occurred_at` is old. For time-windowed rules, apply suitable lookbacks, late-data detection, and stable deduplication. A short fixed window does not guarantee covering outages in the log collection system.

Never mark an event as processed before the detection result is durably saved. If saving the detection succeeds yet sending the notification fails, use retries or an independent notification queue; never require the source to re-emit logs just to send an alert.

### 7.3. Distinguish Alert Generation, Delivery, and Human Acknowledgment

Record three distinct states:

1. Detection created: rule saw and recognized the event.
2. Notification delivered or confirmed by the notification system.
3. On-call responder acknowledged receipt and took action.

An HTTP 200 from a messaging service does not prove a human read it. The design needs acknowledgment deadlines and escalation paths if nobody takes ownership.

Notifications should include event ID, account identifier, environment, time, outcome, verified incident ID if available, and a link to an access-controlled case record. Place personal data and system details only into channels with appropriate permissions.

Do not automatically disable an emergency account solely because a rule saw one usage. Response actions must consider active service recovery, abuse verification confidence, and remaining access options. Automated response actions, if implemented, also require separate auditing and testing.

## 8. Log Quality: Time, Duplicates, and Gaps

### 8.1. Timestamps Sufficient to Reconstruct Events

Store timestamps in formats with explicit timezones; UTC is typically convenient for correlation. If a source uses local time or low precision, preserve that metadata during normalization.

Clock skew can make privilege granting appear to happen after the operation requiring it. Never silently alter source timestamps to make a timeline look “clean.” Corrected times or analytical notes may be added, while preserving original values and adjustment rationale.

Useful metrics include:

- Ingestion latency: `observed_at` minus `occurred_at`, when both clocks are sufficiently reliable.
- Detection latency: `detection_created_at` minus `observed_at`.
- Responder acknowledgment latency: `acknowledged_at` minus `notification_sent_at`.

Negative values or spikes may stem from clocks, timestamp semantics, or pipeline bugs. Do not exclude them from reports without investigation. Metrics on arrived data also fail to measure completely lost events.

### 8.2. Deduplication Must Preserve Real Repeated Behavior

An event may be resent after a reconnect. Deduplication keys must account for source identity and its scope; never assume `source_event_id` is globally unique across the entire organization.

Do not deduplicate solely by “account + action type + minute.” Two real logins within the same minute would be collapsed away. If a source lacks stable IDs, use a collision-evaluated strategy while retaining raw records and flagging confidence levels.

For alerts, multiple events may be grouped into one investigation case for on-call convenience. Grouping alerts must never discard the underlying events composing the case.

### 8.3. Missing Logs Must Be Treated as a Finding

Missing a logout event does not prove a session remains open, nor is it sufficient to assert the session closed. Checking active sessions, tokens, or connections per platform mechanics may be necessary.

Likewise, a collector sending heartbeats does not prove every source sends all event types. Observe source health, latency, forwarding errors, checkpoints, and record counts across reconciliation checks supported by the source.

If a source provides contiguous sequences within a defined scope, sequence gaps can be detected. Do not apply this check to an arbitrary numeric field not guaranteed by the vendor to be contiguous.

A gap record should log affected source, estimated time range, missing event types, known cause, recoverable data, and accountable owner. Investigative conclusions must retain boundaries imposed by the gap.

## 9. Protecting Evidence and Log Access Rights

Someone with broad rights on a target system may simultaneously be able to alter local auditing or delete local data. Therefore, ship log copies to an administrative domain with proper controls, and monitor permissions to alter rules, retention, or the evidence store separately.

Measures that can be combined:

- Encrypt in transit and at rest, managing keys within designed trust boundaries.
- Separate permissions to emit logs, read logs, manage retention, and delete data.
- Configure immutable storage or retention locks where supported by the platform and operationally evaluated by the organization.
- Monitor changes to audit configs, collectors, read permissions, and exports.
- Retain raw records alongside normalized data, parser versions, and back-references for verification.
- Reconcile batches of emitted vs. received data, logging errors rather than ignoring them.

A checksum helps compare contents against a trusted expected value. It does not by itself prove emitter identity, emission time, or that no events were deleted prior to checksum generation. If an attacker who edits a file can also edit the checksum manifest, tamper-detection capability drops sharply.

Digital signatures or immutable stores must also be understood within their protection boundaries: who holds keys, who changes policy, from what moment data is protected, and who holds exception rights. Never call logs “non-repudiable” merely because a hash field was added.

### 9.1. Evidence Package for One Activation

An evidence package can include:

| Component | Content |
| --- | --- |
| Manifest | `emergency_use_id`, artifact list, sources, collection time, checksums, and packager |
| Decisions | Incident, scope, decision maker, exceptions used, and rationale |
| Custody | Handoff/return logs for access means, involved persons, record IDs |
| Access and actions | Raw logs, normalized logs, session or recording references if any |
| Alerts | Creation, delivery, retry, acknowledgment, and escalation timestamps |
| Recovery | Access termination verification, handling of spawned privileges, re-securing access means |
| Gaps | Missing sources, timestamps, impact on conclusions, and remediation items |
| Post-review | Conclusions, reviewer, follow-up actions, and deadlines |

Exports themselves must be audited. If redacting data for lower-privileged viewers, create a redacted copy referencing the source; keep the original protected. Never alter the original to remove sensitive parts and still claim it is intact evidence.

Retention periods must be set by the organization per investigative needs, policies, and applicable obligations. No fixed day count can be deduced from the concept of break-glass alone. When an incident requires evidence preservation, coordinate standard retention against preservation holds per organizational procedure.

## 10. End-to-End Scenario: Recovering Admin Access During an IdP Outage

A lab environment loses its normal administrative login path. Operations uses an emergency account to restore identity-connection settings.

| UTC Time | Sequence of Events | Evidence to Preserve |
| --- | --- | --- |
| 02:00 | Confirm loss of normal admin path | Incident ID, failure checks, and recorder |
| 02:01 | Record break-glass decision per procedure | BG-LAB-027, recovery scope, operator, and decision maker |
| 02:02 | Hand off emergency access means | Custody record, giver/recipient, asset ID |
| 02:03 | Successful login at target | Raw auth log, principal_id, connection source |
| 02:03 | Detection generated, primary channel failed | Detection ID, send error, retries, and fallback channel notice |
| 02:04 | On-call confirms acknowledgment | Recipient, time, and first action |
| 02:05 | Config changed to restore normal path | Operation audit, resource, outcome, and config state |
| 02:07 | Normal admin path working again | Check results and corresponding auth logs |
| 02:08 | End emergency usage | Session/privilege check results, status of access means |
| 02:12 | Collector flushes buffered data | Checkpoints, replayed records, deduplication outcome, and gaps if any |
| 03:00 | Independent post-incident review | Timeline, scope reconciliation, gap assessment, and follow-up fixes |

In this scenario, some operation logs reach the central store after the session ended. When building the timeline, separate **action time** from **collection time**. Never conclude on-call was notified only after 02:12 if the authentication alert already arrived via another path at 02:03.

If only “config update API called” exists while the outcome is unclear, the case must remain unverified. Target outcome auditing or an appropriately authorized config read-back is needed to conclude the change took effect.

If creating an extra admin account outside recovery scope appears during the session, post-incident review must clarify need, decision, duration, and handling of that privilege. Never assume every action inside a session with a valid ticket is implicitly valid.

## 11. Operational and Post-Incident Review Procedure

### Before Needed

Register emergency identities with stable IDs; document owners and access paths. Verify log sources, detection rules, alert channels, and evidence store permissions. Prepare ways to record decisions, custody, and incident IDs when primary tools are down.

Drills must test observability alongside login capability. An account that logs in successfully yet triggers no alerts due to an outdated registry or broken rule is still a finding requiring remediation.

### During Use

Record the activation ID and incident as early as possible per procedure. Use designated identities and operating environments, keeping work scope clear. If approvals are missing or primary logging tools fail, accurately document the exception and fallback decision; never create a backdated approval to make records look complete.

On-call staff monitor alerts and log collection health. If recordings are absent because traffic bypassed the gateway, document that explicitly and collect evidence from alternate sources. Operator notes support investigation but must never be presented as independent system logs.

### After Recovery

Verify session and privilege states on targets within platform capabilities. Handle credentials, devices, and temporary privileges according to access-means type and designed procedures. Non-secret means rotated differently require proper custody, inventory, or replacement controls; never apply one “rotate everything” command blindly across all cases.

Reconcile actual changes against decided scope, inspect new privileges, and check audit settings. Preserve data before normal retention expires. Reviewers should be independent enough from operators to catch gaps rather than rubber-stamping self-written reports.

Post-review conclusions should separate three questions:

1. Did break-glass usage fit the situation and procedure?
2. Did actions stay within recovery scope and were spawned privileges handled?
3. How sufficient is the evidence, and what remains inconclusive?

Closing a technical incident does not automatically complete these three items. Service recovery may be done while log reconciliation or handling an observability gap remains ongoing.

## 12. Practice Exercise in a Simulated Environment

### 12.1. Exercise Setup

Create a synthetic data set for one activation `BG-LAB-027`, containing emergency request, custody record, two authentications, one config change operation, one temporary privilege grant, and termination evidence. Use only lab accounts and synthetic data; never put real credentials into the data set.

Include these scenarios:

| Scenario Injected into Data | Outcome to Observe |
| --- | --- |
| One failed auth before success | Both retained, detection record holds full outcomes |
| One source event resent twice | Same behavior not duplicated, source evidence still traceable |
| Two real auths within the same minute | Not collapsed by an overly broad deduplication key |
| Action logs arrive late after collector recovery | Timeline uses source time accurately, detection does not drop late data |
| No `session_id` at source | System keeps `null` and describes alternate linkage basis |
| No gateway recording | Case discloses this observability gap, does not report recorded |
| Primary alert channel fails delivery | Retries, fallback path, and human acknowledgment evidence exist |
| Temporary privilege lacks expiration verification | Case keeps open follow-up item, does not close as complete at planned time |

### 12.2. Deliverables to Produce

Learners create a timeline with two columns for source time and ingestion time; a table linking `person_id`, `principal_id`, `emergency_use_id`, and `source_event_id`; an alert record showing delivery and acknowledgment states; and finally an evidence manifest and gap description.

For each conclusion in the report, specify which artifact supports it. For example, “OPS-042 received the access means” rests on the custody record; “account emergency-admin-02 logged in” rests on authentication audits. Linking the two conclusions requires further basis and may remain provisional.

### 12.3. Exercise Completion Criteria

The exercise passes when real repeated events are not lost, resends and late arrivals are handled, no secrets are logged, missing source data is not fabricated, and cases are not closed while temporary privileges remain unverified.

Reports must clearly distinguish observed events, human declarations, and investigator inferences. A finding stating “inconclusive due to missing target logs from 02:05 to 02:06” is far more valuable than an unsupported confident assertion.

## 13. Common Mistakes and Design Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Searching only account names containing `breakglass` | Misses renamed or differently named identities | Use registry with stable IDs, scope, and change history |
| Logging only successful logins | Loses trace of access attempts and failure context | Collect failures, denials, and mechanism changes |
| Keeping only PAM audits | Blind to direct access paths | Add identity and target system audits |
| Trusting user-entered `incident_id` | Valid ID can be attached to out-of-scope behavior | Keep declared source and reconcile against decision records |
| Disabling rules during drills | Cannot verify detection pipeline | Keep detection active, attach verified drill schedule |
| Treating sent email as handled | Nobody takes ownership when channel or on-call fails | Track acknowledgment and escalation |
| Deduplicating by account + minute | Drops closely spaced real actions | Use scoped event IDs and preserve raw records |
| Treating expiration as revoked | Tokens, sessions, or other rights may persist | Verify per specific mechanism and log outcome |
| Filling missing fields for completeness | Turns inference into fake evidence | Retain `null`, unverified status, and gap records |
| Adding a hash and calling logs immutable | Does not protect against altering source or manifest | Design trust boundaries, admin roles, and verification |
| Deleting temp data right after incident closure | Loses evidence needed for post-review | Classify artifacts, preserve per procedure, control deletions |

## 14. References and Application Notes

Microsoft recommends monitoring sign-in and audit activity of emergency access accounts, generating notifications when used, preserving logs, and reviewing after use. This is a concrete implementation example of the observability and post-review principles discussed in this lesson. See [Manage emergency access accounts in Microsoft Entra ID](https://learn.microsoft.com/en-us/entra/identity/role-based-access-control/security-emergency-access).

Normalized schemas, event names, fallback architectures, detection logic, and exercises above are illustrative proposals of this lesson. When applying them to a platform, map them to actual log sources, read permissions, session mechanics, and preservation capabilities provided by that platform.
