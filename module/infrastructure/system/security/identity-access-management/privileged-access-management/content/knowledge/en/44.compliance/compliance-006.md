# Emergency Access Evidence — Break-Glass Evidence in PAM

## 1. Why Does Emergency Access Need a Separate Record?

When authentication systems, vaults, or standard provisioning workflows experience outages, operations teams may have to use an emergency access mechanism, commonly called emergency access or break-glass. These privileges can be very broad and the access path may differ from daily monitored paths. Therefore, successfully restoring service is insufficient to conclude that the usage was well governed.

Emergency access evidence is the body of proof enabling someone uninvolved in the incident response to reconstruct:

- Why the emergency path had to be used at that time.
- Who made the decision, who executed actions, and who monitored.
- Which privileges, accounts, and resources were actually used.
- Which actions occurred, with what outcomes and impacts.
- When usage ended, and how temporary privileges and access sessions were handled.
- Which gaps remain, who is accountable for remediation, and who reviewed the conclusion.

Within the PAM module, this record connects privileged account inventory, provisioning controls, vaulting, session monitoring, and incident response to accountability. This lesson aims to design a verifiable record, especially when part of the evidence collection infrastructure is also degraded.

A critical rule: never alter history to make a record appear complete. If a decision is recorded retroactively after the event, preserve both the time the decision reportedly occurred and the time the record was created, accompanied by a confirmation source.

## 2. Distinguishing Events, Evidence, and Conclusions

Three layers of information are frequently conflated:

| Layer | Example | Value and Limitations |
| --- | --- | --- |
| Source event | System recorded emergency account login at 02:16 | Proves the system logged that event; does not independently identify who held the credential |
| Preserved evidence | Log export with query scope, exporter, collection time, and hash | Helps verify export provenance, scope, and integrity changes |
| Review assessment | Actions aligned with incident response scope | A conclusion requiring links to specific evidence, evaluator, and applied criteria |

A ticket screenshot saying "approved" can help prove a decision was logged. It does not by itself prove the decision preceded privilege issuance. A successful login log proves an authentication event; it does not prove all post-login actions were valid.

The practical lesson is to write each conclusion in the form: assessment, supporting evidence, limitations, and accountable person. When links between layers are missing, maintain an undetermined state rather than speculating.

## 3. What Questions Must the Record Answer?

Design the record around verification questions, not merely around fields currently offered by PAM tools.

| Question | Commonly Used Evidence | Points to Reconcile |
| --- | --- | --- |
| Was there a genuine emergency? | Incident, alerts, record of normal access unavailability | Impact severity, timing, and why standard path was unusable |
| Did the operator belong to an authorized group? | Versioned authorization list, on-call schedule, identity check | Authority at usage time, not just current list |
| Did activation follow procedure? | Decision, approval, or runbook activation basis | Timestamp, authorized person, and scenario type |
| Which account and privileges were used? | Account ID, checkout record, role assignment, authentication | Stable ID, tenant or environment, and target resource |
| What was done? | Target audit, session recording, config changes | Actions, outcomes, changed objects, and unobserved parts |
| Was it monitored? | Alerts, SOC acknowledgement, observer logs | Sent, received, response times, and forwarding errors |
| Was usage safely terminated? | Session termination, temporary privilege revocation, credential handling, post-recovery checks | Distinguish standing accounts from privileges added during the incident |
| Was there an independent review? | Post-incident review report, exception handling decisions | Evaluator, evidence scope, and open items |

The table above is a design model for this lesson, not an automated compliance certification checklist. Organizations must define criteria, retention periods, and extra requirements per their system scope.

## 4. Preparing Evidence Before an Incident Occurs

### 4.1. Pre-Define Mechanisms and Owners

Each emergency access mechanism needs an identifier, owner, protected resources, personnel authorized to activate, method to retrieve credentials or authenticators, and usage conditions.

Retain versions of runbooks and applicable policies. Three months later, procedures may have changed; keeping only a link to the latest version makes it hard for reviewers to know which procedure governed the event.

Distinguish at least two models:

- Standing emergency accounts kept ready with privileges needed to restore administration.
- Emergency privileges granted or expanded temporarily for a window, with expiration or revocation mechanisms.

Ending a single usage does not mean disabling every emergency account. That could break recovery capability for the next incident. Records must specify exactly what was terminated, what was revoked, and which readiness configuration remains maintained by design.

### 4.2. Prepare Independent Logging Sources

If all evidence sources depend on the same IdP, vault, and network currently failing, the organization can lose both administrative paths and observability simultaneously.

Before an incident, identify:

1. Audit sources on target systems.
2. Login or authentication sources.
3. Grant, checkout, or emergency media usage sources.
4. Alert destinations and on-call responders.
5. Fallback recording methods when ticketing or SIEM is unreachable.
6. How fallback records synchronize after system recovery.

Independence does not mean every source is guaranteed complete. Document which sources exist, who has access, expected latency, and how long data remains exportable.

### 4.3. Validate Through Drills

Drills must test both access paths and evidence pipelines. A test login that succeeds yet fails to emit an alert or exportable audit still leaves a gap.

Clearly tag events as drills. Retain scope, authorizer, results, and discovered defects to avoid confusing tests with real incidents.

In guidance specific to Microsoft Entra, Microsoft recommends monitoring sign-in and audit activity of emergency access accounts, generating alerts, and reviewing post-use. This is a product-specific implementation example, not a universal config mandate for all PAM systems. [Microsoft Learn — Manage emergency access accounts](https://learn.microsoft.com/en-us/entra/identity/role-based-access-control/security-emergency-access).

## 5. Collecting Evidence During Activation and Use

### 5.1. Assign a Reference ID as Soon as Possible

Each usage should carry a unified event ID, such as `EA-DEMO-014`. This ID links the incident, emergency ticket, checkout record, access session, alerts, and review record.

Not every system supports tagging IDs inside logs. When unsupported, maintain a correlation table with real identifiers:

~~~text
Emergency event: EA-DEMO-014
Incident: INC-DEMO-872
Human operator: person-042
Emergency account: account-bg-02
Target: tenant-lab-a / directory
Sign-in event: signin-2381
Administrative operation: operation-774
Session: not available — direct emergency path
~~~

Values in this example are simulated. Stable account IDs or object IDs are usually more useful than display names because names can change. In multi-tenant systems, an account name alone is insufficient to identify the exact object.

### 5.2. Record Cause and Activation Basis

"P1, urgent" is too vague a justification. A solid record states:

- Which service lost manageability and actual impact.
- Where the standard provisioning path failed or why it could not handle the situation.
- Intended recovery actions and resource scope.
- Decision-maker, runbook basis, and expected usage duration.
- How observers or authorized personnel were contacted.

Do not ask responders to repeat disruptive actions solely to generate extra logs proving the incident. Evidence can be alerts, existing error outputs, or direct notes with clearly stated limitations.

### 5.3. Approvals and Post-Incident Reviews Must Carry Accurate Labels

Different scenarios can occur depending on organizationally authorized workflows:

| Scenario | How to Record |
| --- | --- |
| Prior approval | Decision time, approver, scope, and record reference |
| Activation pre-authorized per runbook | Runbook version, satisfied conditions, activator, and notification |
| Prior approval unreachable, defined exception mechanism used | Exception conditions, contact attempts, decision-maker, and review deadline |
| No valid authorization basis | Record discrepancy or suspected unauthorized use and escalate |

An approval created afterward must never be relabeled "prior approval". Reviewers can accept or reject an exception, yet cannot alter the historical sequence of events that occurred.

Records must separate the call timestamp, ticket creation timestamp, and timestamp when involved parties confirmed call contents. If the call time relies solely on verbal recall, explicitly state so.

### 5.4. Attributing Accountability When Using Shared Accounts

Logs of shared break-glass accounts typically show only the technical account. Attributing activity to an individual requires extra evidence such as:

- Recipient of the authenticator or device custody record.
- Person who checked out the credential from the vault or opened backup storage.
- Admin workstation and session identity on that workstation.
- Observer or independent confirmation.
- Handoff timestamp if operators rotated.

An IP address does not independently prove a specific person, especially when multiple people share a jump host or traverse NAT. On-call schedules prove who was assigned, not who actually executed actions.

If multiple people concurrently use the same account without separable activity, state the attribution limitation explicitly. Never pick one name to fill an empty field.

### 5.5. Recording Actions and Outcomes

Depending on the system, evidence may be session recordings, API audits, command histories, policy changes, or database audits. Combine target sources with PAM sources whenever available.

An action record should clarify:

~~~text
02:18:11Z — operator person-042, account account-bg-02
Target: tenant-lab-a / policy policy-17
Action: disable newly deployed policy policy-17
Result: success
Reason: restore normal administrative sign-in
Evidence: audit event operation-774; configuration versions v18 -> v19
~~~

This is a structural illustration, not a vendor schema.

Never put passwords, tokens, private keys, or recovery codes into records. For commands that might contain secrets, pre-design capture and raw-copy protection. Review copies can be redacted; preserve the link between original and processed copy rather than silently modifying the original.

## 6. Ending Usage: Evidence Closing the Privileged Window

An "incident resolved" status usually reflects only service recovery. The emergency access record also needs confirmation that the privileged aspect was properly closed.

Actions must be chosen according to actual access mechanics:

| Subject | Appropriate Closure Evidence |
| --- | --- |
| Interactive session | Session end, logout, or session termination action with outcome |
| Temporarily added privileges | Revocation or expiration event, subsequent effective privilege check |
| Disclosed credential | Decision to rotate, reissue, or handle per policy, and execution outcome |
| Active tokens or sessions | Supported revocation actions, effective scope, and portions not immediately invalidated |
| Backup authenticators | Return or re-sealing log and receiving custodian |
| Standing emergency accounts | Readiness config check, media custody check, and no unscheduled active sessions |
| Emergency target changes | Diff, change record, recovery verification, and keep-or-rollback decision |

Changing a password does not automatically prove all tokens or sessions were invalidated. Revocation capabilities depend on target systems, token types, and application authentication design. Records must reflect actions actually performed and what was verified.

If an item cannot be completed, record the owner, deadline, residual risk, and authorized decision-maker for interim measures. Never mark "revoked" merely because a revocation ticket was created.

After rotating credentials or media, verify the emergency mechanism remains usable via an authorized test procedure. Closing current usage and maintaining recovery readiness are twin goals that must both be evaluated.

## 7. Time Normalization and Event Correlation

### 7.1. Preserve Both Event Time and Collection Time

A log may occur at 02:16 yet reach SIEM only at 02:27. Those two milestones answer two different questions.

Records should preserve:

- Event time recorded by the source system.
- Time zone or UTC offset within the record.
- SIEM ingestion time if applicable.
- Export or copy time by the collector.
- Known clock skew details along with measurement basis.

Never append a `Z` suffix to an unconverted local-time timestamp. For example, `09:16:00+07:00` and `02:16:00Z` represent the same instant, whereas `09:16:00Z` is a different instant.

If a source clock is behind, preserve the raw source value and add a separate normalized-time column. Never edit raw logs. When skew is only estimated, express the uncertainty interval rather than asserting artificial millisecond precision.

### 7.2. Choose Wide-Enough Windows and Document Scope

Querying only the exact login minute can miss prior preparation, failed logins, privilege changes, or sessions persisting after the incident was declared recovered.

Record query start and end times, inclusive/exclusive boundary handling, account filters, tenants, resources, and sources. When checking late-arriving data, log the supplemental query and its relation to the prior export.

Explain the meaning of three outcomes:

- No events found within the stated query scope.
- Source confirmed data covers the scope with zero matching events.
- Insufficient data to conclude because the source was interrupted or past retention.

These three outcomes are not equivalent.

## 8. Packaging and Preserving Evidence

### 8.1. Separate Originals, Analysis, and Reports

A logical structure for the record could be:

~~~text
EA-DEMO-014/
  manifest.yml
  source/
    authentication-export.json
    target-audit-export.json
    custody-record.pdf
  derived/
    normalized-timeline.csv
    redacted-review-copy.pdf
  review/
    assessment.md
    action-items.csv
~~~

This is an illustrative model in the lesson, not a mandate to create these files while reading.

A system export is itself a collection artifact: it does not inherently contain all source logs. Therefore, alongside content, retain tool, filters, pagination, row limits, and export errors if any.

Reports reference artifacts by ID or access-controlled stable paths. Avoid relying solely on links to live dashboard views with mutable filters or expiring links.

### 8.2. Hashes and Their Limits

SHA-256 hashes help detect whether an artifact changed relative to a recorded value. They do not independently prove an artifact is authentic, complete, or created prior to the incident.

If someone can modify both the file and the manifest holding the hash without leaving traces, matching hashes do not sufficiently guarantee historical integrity. Version-controlled storage, separated write permissions, access logs, immutable storage, or signed attestations aligned with design may be required.

Example checking an authorized collected artifact using PowerShell:

~~~powershell
$artifactPath = 'C:\Evidence-Lab\EA-DEMO-014\source\target-audit-export.json'
$artifactHash = Get-FileHash -LiteralPath $artifactPath -Algorithm SHA256
$artifactHash | Select-Object Algorithm, Hash, Path
~~~

The command merely hashes the existing file. Upon handoff, the recipient recomputes and compares against a protected reference value. Do not interpret matching hashes as concluding "all emergency activities were compliant".

### 8.3. Tracking Collection and Handoff

Chain-of-custody should record who pulled data from where, when, how, transferred to whom, and what transformations occurred.

For each artifact, you can record:

~~~yaml
artifactId: ev-014-03
eventId: EA-DEMO-014
sourceSystem: tenant-lab-a-audit
sourceKind: administrative-audit
eventWindow:
  startInclusive: "2030-05-16T02:00:00Z"
  endExclusive: "2030-05-16T03:00:00Z"
collection:
  collectedAt: "2030-05-16T03:10:00Z"
  collectorId: person-091
  method: approved-audit-export
  queryRef: query-014-b
  exportComplete: true
  paginationVerified: true
integrity:
  algorithm: SHA-256
  digest: "<64-char-hex-value-from-actual-file>"
classification: restricted-security
storageRef: evidence-store/EA-DEMO-014/ev-014-03
~~~

Dates and identifiers here are simulated. The `digest` field is a placeholder, not a valid hash. Mark `exportComplete` or `paginationVerified` only after actual verification; if the tool cannot determine completeness, log that limitation.

### 8.4. Storage, Access, and Destruction

Emergency access records may contain identities, network addresses, sensitive configs, and data visible during sessions. Only personnel with need-to-know should view relevant portions; report viewing rights do not inherently include rights to download full session recordings.

Policies must specify retention periods, owners, backup scope, authorized copy exporters, and handling of investigative preservation holds. Do not arbitrarily set one universal retention period for every organization or assume default SIEM retention satisfies all obligations.

When retention expires and no hold remains, destruction must follow applicable procedures, including related copies within managed scope. Destruction records may retain artifact identifiers and disposition decisions without retaining content authorized for deletion.

## 9. When PAM, SIEM, or Ticketing Is Disrupted

Emergency access is designed for failures of normal paths, so evidence collection capabilities in degraded mode must be prepared beforehand.

### 9.1. PAM Proxy Down

If runbooks permit a direct access path, PAM session recording may not exist. Document this as a direct path and explain why. Never fabricate a fake session ID to make the record resemble a standard case.

Alternative sources include target audits, OS logs, admin workstation records, and human observers. Each source has limits. Observer notes rarely capture all background APIs or automated operations.

If no source logged action details, acknowledge the gap. Successful service restoration does not compensate for missing operation history.

### 9.2. SIEM Not Receiving Logs

Separate centralized collection failures from target systems failing to log. Data may still exist at the source and be exportable after recovery.

Record the outage window, buffering capacity, how long source data remains available, and who is accountable for collection. Post-recovery, reconcile late-arriving data, record counts, and alert triggers. Do not attach a late-generated alert and conclude alerting operated in a timely manner.

### 9.3. Ticketing Unreachable

Use pre-approved fallback forms or log via an alternative communication channel per runbook. Retain author, recipient, timestamp, and decision content.

When re-entering into ticketing, preserve the fallback ID and original creation timestamp. The new ticket creation timestamp must be the actual re-entry time. Re-entry is a sourced supplemental record, not proof the ticket existed earlier.

### 9.4. Suspected Evidence Tampering

If a privileged account is suspected of deleting or altering audit logs, escalate per incident response procedures. Preserve remaining independent copies, state confidence levels, and avoid concluding solely from a source potentially under attacker control.

Do not delete conflicting artifacts. Discrepancies between two sources may indicate clock errors, correlation bugs, or behavior worth investigating.

## 10. Example: Restoring a Locked-Out Admin Path

Simulated scenario: a policy change locked the admin team out of normal sign-in. A standing emergency account was pre-designed to restore administration. The PAM proxy is unavailable, yet the target system continues logging audits.

### 10.1. Timeline Reconstructed from Evidence

| UTC Time | Event | Evidence | Initial Assessment |
| --- | --- | --- | --- |
| 02:10 | Alert for admin sign-in loss | ev-014-01, source alert | Confirmed impact; root cause unknown |
| 02:12 | Incident commander decides to invoke emergency runbook | ev-014-02, fallback channel log | Decision preceded media retrieval |
| 02:14 | person-042 receives media for account-bg-02 | ev-014-04, custody record | Links human to account |
| 02:16 | Emergency sign-in succeeds | ev-014-05, sign-in event | Does not independently prove subsequent changes |
| 02:18 | Disables new policy policy-17 | ev-014-03, operation-774 | Reconcile diff and allowed scope |
| 02:22 | Verifies normal sign-in works again | ev-014-06, test result | Proves functional recovery was tested |
| 02:24 | User logs out | ev-014-07, corresponding session or audit | Assess other active sessions/tokens |
| 02:27 | SOC receives emergency sign-in alert | ev-014-08, receipt time | Alert arrived late compared to 02:16 |
| 02:35 | Returns media; completes applicable closure steps | ev-014-09, custody and checklist | Verify each step has an outcome |
| 03:10 | Exports audit for preservation | manifest and collection receipt | This is collection time, not action time |

SOC receiving the alert at 02:27 must be logged as latency. If internal criteria require earlier receipt, this is a discrepancy needing remediation even though operations restored service successfully.

### 10.2. Two Conclusions Can Both Be True

Operational conclusion: the administrative path was restored and the executed change aligned with incident objectives, based on `operation-774`, config diff, and testing.

Evidence conclusion: no session recording exists due to direct emergency path; target audit shows the stated change, yet does not fully substitute for session observation. Alert arrived late, requiring opening remediation and retesting.

An honest record can be fully complete regarding known facts while still carrying unresolved control exceptions. Never force every outcome to PASS just to close an incident.

## 11. Usage Report Template

The template below is an illustrative structure for designing records, not a mandatory PAM schema or certification standard.

~~~yaml
event:
  id: EA-DEMO-014
  kind: actual-emergency
  incidentRef: INC-DEMO-872
  environment: lab
  policyVersion: EA-POLICY-v3
  runbookVersion: EA-RUNBOOK-v7

activation:
  reason: normal-admin-sign-in-unavailable
  authorizationMode: prior-decision
  decisionRef: ev-014-02
  operatorId: person-042
  emergencyAccountId: account-bg-02
  custodyRef: ev-014-04
  targetScope:
    - tenant-lab-a/policy-17
  startedAt: "2030-05-16T02:16:00Z"

observation:
  accessPath: direct-emergency
  recordingAvailability: unavailable
  recordingGapReason: pam-proxy-unavailable
  targetAuditRef: ev-014-03
  alertReceiptRef: ev-014-08

closure:
  interactiveUseEndedAt: "2030-05-16T02:24:00Z"
  closureEvidenceRefs:
    - ev-014-07
    - ev-014-09
  temporaryRoleRemoval:
    applicability: not-applicable
    reason: no-additional-temporary-role-was-granted
  standingEmergencyReadiness:
    state: verified
    evidenceRef: ev-014-09
  residualAccessAssessmentRef: assessment-014-access

review:
  reviewerId: person-091
  outcome: findings-open
  findings:
    - alert-delivery-delay
    - session-recording-unavailable-on-direct-path
  assessmentRef: assessment-014
  remediationRef: action-014
~~~

Key points to read accurately:

- `actual-emergency` distinguishes from drills or suspected unauthorized use.
- `authorizationMode` describes how the decision occurred, not replacing decision evidence.
- `not-applicable` requires a reason. Do not use it to mask forgetting to revoke granted privileges.
- `evidenceRef` must point to an actual artifact in the manifest accessible per permissions.
- `verified` is a cited check outcome, not a promise.
- `findings-open` keeps remaining findings explicit, even when no active emergency session remains.

## 12. Post-Incident Review

The reviewer should be independent from the direct operator as far as organizational model permits. If roles cannot be separated, log the conflict and arrange suitable supplemental verification.

The review process should move from actual usage to evidence, then compare against criteria:

1. Confirm every emergency account usage in the window has an event ID or investigation.
2. Reconcile the operator against the effective authorized list.
3. Check the sequence of decision, media receipt, login, and actions.
4. Compare actual actions against objectives, scope, and permitted changes.
5. Check evidence sources, gaps, and time consistency.
6. Confirm closure of privileges or sessions per actual object type.
7. Record separate conclusions for usage appropriateness and evidence adequacy.
8. Assign owners, deadlines, and closure verification evidence for each finding.

Finding no ticket for an emergency log must be investigated, not dropped from the inspection sample. Conversely, a closed ticket lacking corresponding logs also requires clarification: activation may have been canceled, login failed, query scope mismatched, or data missing.

Reviews must include failed, denied, or canceled attempts within defined scope. Inspecting only successful sessions can miss credential probing, misuse, or emergency mechanism defects.

## 13. Relating to Control Requirements

You can map control questions to evidence, while keeping evaluation criteria separate from outcomes.

| Objective | Relevant Evidence | Possible Recorded Outcomes |
| --- | --- | --- |
| Only authorized persons activate | Authorization list, decision, and custody | Sufficient basis, discrepancy present, or undetermined |
| Privileged activity is traceable | Sign-in, target audit, timeline, and limits | Complete coverage per criteria or specific gaps |
| Privileges and sessions handled post-use | Revocation events, session end, and effective checks | Confirmed per object or open items remain |
| Evidence preserved | Manifest, hash, storage permissions, handoff logs | Designed properties verifiable |
| Usage reviewed | Independent report, findings, and remediation | Review complete; findings closed or open |

NIST SP 800-53 provides a control catalog for organizations to select and tailor by context. The lesson's mapping table is a record design suggestion, not automated proof of equivalence to another baseline or standard. NIST also notes that framework mappings do not inherently imply equivalence. [NIST — SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final).

Do not infer that having WORM, hashes, or tickets meets every audit requirement. Each mechanism only supports certain properties and depends on configuration, scope, administrative permissions, and actual execution.

## 14. Common Record Mistakes

| Mistake | Consequence | Appropriate Handling |
| --- | --- | --- |
| Attaching only login screenshots | Hides actions and closure | Add target audit, scope, and closure evidence |
| Creating ticket afterward yet recording as prior approval | Distorts historical sequence | Preserve real times; record sourced supplemental entry |
| Using display name as sole ID | Confuses accounts or tenants | Keep stable IDs and environment |
| Keeping logs only in SIEM | Data may be lost upon retention expiry | Export and preserve per defined policy |
| Hashing files only at review period end | Fails to prove pre-hash changes | Record collection time, custody, and limits |
| Equating logout with all privileges ended | May miss sessions, tokens, or added rights | Inspect each privilege type and session |
| Writing only "no logs" | Unclear whether no events or missing data | Document coverage, query, and source health |
| Redacting directly on the original copy | Loses re-verifiability | Create derived copy and log redaction |
| Closing findings when only assigned | Lacks remediation evidence | Keep open until verification results arrive |
| Habitually disabling emergency accounts | May break recovery path | Apply proper account model and runbook |
| Dropping unticketed access from sample | Misses events needing investigation | Reconcile logs-to-records and records-to-logs |

## 15. Exercise: Building an Evidence Packet

Use simulated data; never pull real secrets or real session recordings for exercises.

Scenario: an engineer uses an emergency account on a shared admin workstation. Login log shows `10:03:00+07:00`; call to the person in charge is recounted as 10:01; ticket was created at 10:12; SIEM received the event at 10:18. The target system logged a config change at `03:05:00Z`. No session recording exists because the proxy was down. Credential was changed post-handling, yet no confirmation exists regarding remaining active sessions/tokens.

Create a record showing:

1. Timeline preserving source timestamps with a normalized UTC column.
2. Distinction among recounted call, call log if any, and retroactively created ticket.
3. Additional evidence needed to attribute activity to the specific engineer on the shared workstation.
4. Change scope, recovery outcome, and cross-checkable sources.
5. Session recording gap alongside conclusion limitations.
6. Actions needed to confirm no unintended access remains after credential change.
7. Manifest and handoff record for the simulated artifacts.
8. Review conclusion clearly stating what was proven, what remains unproven, and open findings.

The practice record succeeds when another person can trace every conclusion to evidence, understand event ordering, and see limitations without questioning the responder.

## 16. Principles to Remember

Emergency access evidence is the chain linking cause, authority, identity, privileges, actions, and closure. No single artifact replaces that chain.

Design logging sources before incidents, collect within actual incident constraints, and reconcile post-recovery. Retain originals, collection provenance, timestamps, and handoff steps; protect sensitive data via access control and appropriately processed review copies.

When evidence is missing, document exactly where it is missing and which conclusion it affects. A report accurately stating limitations and assigning remediation is far more valuable than one marked complete yet unverifiable.
