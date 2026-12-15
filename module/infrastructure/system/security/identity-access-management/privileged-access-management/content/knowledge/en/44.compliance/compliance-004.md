# Command Audit Evidence — Privileged Command Audit Evidence

## 1. The Problem: Proving What Happened in a PAM Session

An engineer is granted JIT privileges to restart a payment service on a production server. Afterward, the PAM system holds a successful login record and a terminal video. However, auditors still need to know which command actually executed, who was accountable, whether the command fell within approved scope, and what outcome was observed.

**Command audit evidence** is the body of proof enabling reconstruction, reconciliation, and evaluation of command-based actions within a defined scope. The evidence set typically combines PAM records, authorization decisions, target host events, and integrity-protection data. It must bind actions to identity and context, rather than merely presenting a list of command strings.

Within the Privileged Access Management module, command evidence serves two related yet distinct needs:

- Auditing evaluates execution of controls such as least privilege, JIT/JEA, approvals, and session monitoring.
- Incident response determines action scope, abused accounts, affected assets, and gaps where conclusions cannot yet be drawn.

Having proof a command ran does not mean the command was authorized to run. An approved session also does not make every action inside that session automatically valid.

### Learning Objectives

After this lesson, learners can design an evidence set for a privileged operation; distinguish input data, authorization decisions, execution, and impact; link events between PAM and target hosts; and protect, export, and explain evidence without making claims beyond what the data supports.

## 2. Distinguishing Logs, Session Recordings, and Command Evidence

| Data Source | What Can Be Observed | Limitations to State |
|---|---|---|
| Shell history | Some command strings saved by the shell | Can be incomplete, modified, lacks reliable actor attribution or outcomes |
| Terminal input | Characters typed or pasted into the terminal | Typed input may not execute; includes editing keys, cancellations, or interactive apps |
| Terminal output or video | Terminal content displayed during the session | Does not independently prove full processes, non-interactive actions, or target changes |
| PAM authorization event | Decision allowing or denying access | Does not independently prove a command ran on the target host |
| Privilege elevation event | Request or use of an elevation mechanism | May log only the initial command like a shell, missing inner commands |
| Process execution event | Program execution per recording source capability | Does not necessarily include exit code, full output, or business outcome |
| Application/API audit event | Operation received/processed by app or service | Must understand app status semantics, effective privileges, and request IDs |
| Evidence package | Sources organized, linked, and protected for verification | Quality depends on sources, collection scope, and preservation practices |

Do not use shell history as the sole source of evidence for privileged operations. It can help orient an investigation, but does not replace a managed and verifiable collection path.

A good evidence package preserves both raw events and their interpretation. If the system normalizes `root` into an `effective_identity` field, reviewers still need traceability back to the source record to know where that value came from.

## 3. Six Questions to Answer for Every Action

### 3.1. Who Initiated and Who Executed?

Distinguish at least three identities:

1. **Initiating identity:** the person or workload requesting the operation.
2. **Session/connection identity:** the account used to connect to the asset.
3. **Effective identity:** the identity and privileges used by the process or API when acting.

For instance, employee `user-1042` logs into PAM, connects to the target host using a vault-managed admin account, and then runs a tool as `root`. Recording only `root` loses the initiating human identity.

With CI/CD, the person triggering the pipeline, the runner's workload identity, and the deployment account on the target may also differ. Do not attribute every action of a service account to a single person merely because they are listed as account owner.

### 3.2. What Was Done and on Which Object?

Describe the operation and asset: stable host ID, environment, executed binary, arguments sanitized per security policy, working directory, or API resource.

Display names can change. Hostnames and IP addresses can be reused. Whenever possible, retain asset identifiers from inventory or management platforms to avoid misattributing hosts.

### 3.3. When?

Record source occurrence time and collector receipt time. Preserve time zones or normalize to UTC while retaining traceability back to the original timestamp.

A timestamp with many decimal digits does not guarantee clock accuracy. You need to know the time source, observed skew, and events occurring during sync loss.

### 3.4. Under What Authority?

Link to request ID, change or incident ticket, approver, JIT duration, approved asset, role, and policy version at decision time.

Current policy is insufficient to explain a past decision. Retain the policy version or retrievable snapshot of past decisions.

### 3.5. What Outcome Was Observed?

Separate four milestones:

- `requested`: operation was requested.
- `authorized/denied`: control mechanism decided to allow or deny.
- `executed/completed`: observing source confirmed an execution stage.
- `effect_verified`: an independent check verified the expected impact.

Not every source provides all four milestones. An OS-level execution success event does not indicate the service is healthy. An accepted API request may launch an asynchronous job that has not yet finished.

### 3.6. Based on What Evidence?

Every conclusion needs a source event ID, artifact reference, or raw record location. If only a post-session summary typed by the operator exists, clearly label it as a statement or note rather than presenting it as automated observation.

## 4. Designing the Evidence Collection Pipeline

An illustrative architecture has the following relationships:

~~~mermaid
flowchart LR
    I[Identity and authentication] --> P[PAM and JIT decision]
    P --> S[Connection session and elevation]
    S --> T[Target execution events]
    P --> C[Collection and correlation]
    S --> C
    T --> C
    C --> E[Protected evidence store]
    E --> R[Review and package export]
~~~

The diagram illustrates logical relationships and does not imply PAM always sees every action on the target host. Direct access paths, infrastructure consoles, scheduled tasks, deployment agents, or management APIs can operate outside a terminal session.

Define collection boundaries:

| Layer | Evidence Examples | Verification Question |
|---|---|---|
| Identity | Subject ID, authentication outcome, auth factors used | Who did the system identify at that time? |
| Authorization | Request, decision, policy version, JIT/JEA scope | Which privilege was granted, for what purpose and window? |
| Session | Session ID, gateway, target account, open/close timestamps | Which connection was brokered and recorded? |
| Execution | Process events, elevation events, application audit | Which actions were observed by target sources? |
| Result | Exit observation, job state, service checks | To what extent was the outcome confirmed? |
| Preservation | Collector receipt, manifest, integrity checks, access logs | How were records retained and delivered? |

Separating target host admin permissions from permissions to modify or delete the evidence store reduces the risk of one person executing an action and erasing their own traces. Monitor administrative accounts for collectors, storage repositories, and evidence protection keys as well.

## 5. Data Model for a Command Action

The JSON snippet below is an **illustrative schema**, not the standard format of PAM, `sudo`, or a specific product. All values are dummy data. `null` fields represent unobserved information, not proof that an event did not occur.

~~~json
{
  "schema_version": "example-1",
  "event_id": "command-018",
  "action_id": "action-044",
  "event_type": "privileged_command_observation",
  "occurred_at": "2026-11-20T03:15:12.420Z",
  "received_at": "2026-11-20T03:15:13.080Z",
  "source": {
    "type": "endpoint_process_audit",
    "source_event_id": "host17:boot8:88210",
    "asset_id": "asset-prod-017",
    "collector_id": "collector-02"
  },
  "identity": {
    "initiating_subject_id": "user-1042",
    "connection_account_id": "account-admin-17",
    "effective_identity": "root",
    "attribution_method": "explicit_session_mapping"
  },
  "authorization": {
    "request_id": "req-730",
    "approval_id": "approval-510",
    "change_ticket_id": "CHG-824",
    "policy_version": "pam-prod-v17",
    "decision": "allow",
    "valid_from": "2026-11-20T03:00:00Z",
    "valid_until": "2026-11-20T03:30:00Z"
  },
  "execution": {
    "pam_session_id": "session-91",
    "host_session_id": "hostsession-408",
    "process_instance_id": "asset-prod-017:boot8:6120:03:15:12.420",
    "executable": "/usr/bin/systemctl",
    "arguments": ["restart", "settlement-demo.service"],
    "working_directory": "/srv/operations",
    "process_start_observed": true,
    "completion_observed": false,
    "exit_code": null
  },
  "evidence": {
    "raw_event_ref": "evidence://case-44/raw/endpoint-88210",
    "recording_ref": "evidence://case-44/session-91",
    "recording_offset_ms": 912420,
    "coverage": "process_start_only",
    "redaction_profile": "command-args-v3"
  }
}
~~~

The record above only supports concluding that a target source observed program execution and the system has a clear mapping to a PAM session. It does not yet prove the command completed or that the service operates properly.

If completion is observed later, append a result event with the same `action_id`, separate source, and timestamp. Avoid overwriting the original record to turn unknown info into known info without leaving history.

Design notes:

- `event_id` identifies the record; `action_id` links observations of the same action. Do not mix these two concepts.
- PIDs can be reused. When joining processes, add host, boot/session, and start time per source capability.
- `recording_offset_ms` is the offset within the session recording, not a substitute for the target host event clock.
- `approval_id` must lead to stored approval data; injecting a ticket ID into a log does not prove the ticket authorized the operation.
- Distinguish uncollected, not-applicable, and redacted fields. All three may appear as missing data, yet their meanings differ.

## 6. Command Semantics: Typed Strings Are Not the Whole Action

### 6.1. Shells Transform What Is Typed

Consider the illustrative command:

~~~bash
sudo sh -c 'systemctl restart settlement-demo.service && systemctl is-active settlement-demo.service'
~~~

Elevation mechanism logs may record running `sh` with arguments. Operations inside the shell require observation by appropriate supplementary logging capabilities. Do not infer from a `sudo sh` log that all subcommands were fully enumerated.

Shells also expand variables, wildcards, aliases, and redirections. The user's typed string and the argument list received by the program can therefore differ. A pipeline also comprises multiple components; the final shell status does not necessarily describe the outcome of each component.

Directory changes or variable assignments may be handled internally by the shell without spawning a separate executable. Hence, collecting process execution alone may not cover all shell behavior.

### 6.2. Legitimate Programs Can Launch Other Actions

Editors, interpreters, database clients, and file transfer tools can perform many operations within a single invocation. Initial program launch logs are insufficient to show which files were edited, which queries executed, or which data was transferred.

For scripts, seeing `/opt/ops/maintenance.sh` does not prove script contents at runtime. When risk demands, link events to artifact versions or digests from a trusted deployment system; specify when the digest was observed. Hashing a file post-incident does not prove the file held identical contents at execution time.

### 6.3. Background Tasks and Remote Operations Extend the Trail

A process can spawn background jobs that continue running after the terminal closes. A tool on host A can instruct host B or a cloud service to perform work. PAM session closure time therefore does not necessarily mark the end of all impacts.

Link remote request IDs, job IDs, or target service audit events. Without a link, record the gap; do not attribute every temporally nearby event to the same action.

### 6.4. Denials Are Evidence Too

A command denied by policy shows a request occurred and the control mechanism responded. It does not prove the command ran on the target.

Conversely, finding no execution event is insufficient to prove a command did not run if the logging source failed or did not cover that access path. Conclusions must rely on both events and collection health.

## 7. Choosing Logging Sources by Access Type

### 7.1. Interactive Administrative Sessions

Combine PAM records with target host events to separate human user, connection account, and effective identity. If shared accounts are used, maintain reliable session mapping, concurrent connection controls, and monitoring of access paths outside PAM.

Official `sudo` documentation distinguishes event logging from I/O logging; logging output does not automatically generate an event per subcommand. The `log_subcmds` capability has platform and implementation constraints, so verify support and behavior in your deployed version before relying on it. See [sudoers documentation in the official source repository](https://github.com/sudo-project/sudo/blob/main/docs/sudoers.man.in).

The design lesson here is to verify **what a source actually records**, rather than assuming an option named "session logging" covers every action. Do not copy an I/O logging configuration into production before evaluating sensitive data, storage load, and failure modes.

### 7.2. APIs and Cloud Administration

A CLI may only be a client. The audit target of interest lies at the API: which principal called, which role/session was used, which action/resource was requested, whether the request was accepted, and whether the job completed.

Correlate CLI or runner logs with service audit logs via request ID, workload identity, and resource. Do not pass secrets or tokens on the command line for traceability convenience; use platform credential mechanisms and retain credential/lease identifiers instead of secret values.

### 7.3. Automation and Service Accounts

An evidence package for an automated run should connect:

~~~text
Pipeline run / job schedule
    -> workload identity
    -> privilege or credential lease
    -> job / deployment step
    -> action on asset
    -> outcome observation
~~~

A commit ID identifies referenced source code, but does not by itself prove the executed artifact was built from that commit. When higher assurance is needed, link to build artifacts, provisioning origins, and pipeline artifact verification data.

### 7.4. Devices or Protocols with Limited Audit Capability

Some environments only offer session transcripts or coarse configuration logs. Clearly document granularity and missing parts, then supplement with suitable evidence such as configuration diffs, centralized management logs, or target state confirmation.

Do not fabricate command data to make a schema "fully populated". A `not_observed` value with a reason is more useful than speculation presented as fact.

## 8. Correlating Events Without Misattributing Users

Prioritize linkage keys with clear provenance:

1. Correlation/session ID propagated and verified across layers.
2. Mapping logged by a connector or broker between the PAM session and target login session.
3. System-managed certificate, session token, or credential lease identifiers.
4. Attribute sets such as asset, account, source address, and time, when direct keys are absent.

The fourth tier is weaker and may only produce candidates for investigation. A NAT gateway source IP can represent many people. A single `root` account and close timestamps are insufficient to separate two concurrent sessions.

Store `correlation_method` and link confidence. Internal labels like `explicit`, `derived`, and `ambiguous` can be used; define them in your procedure. Do not treat a correlation score as proof of identity.

### Conflict Example

- Person A opens PAM session `S1` to host H at 10:00.
- Person B opens PAM session `S2` to the same host H at 10:01.
- Both use the same target account.
- A log at 10:02 contains only hostname and target account.

There is insufficient basis to assert whether A or B ran the command. Host session ID, connection details, process ancestry, or corresponding recorder data are needed. If still indistinguishable, the record must state `attribution=ambiguous` and describe controls to add.

Never ask an operator to "pick one person" to complete a report. This is a control gap requiring remediation, not a missing cell to fill by intuition.

## 9. Time, Ordering, and Completeness

### 9.1. Two Timestamps Answer Two Questions

`occurred_at` describes when the source believes the event happened. `received_at` describes when the collector received the event. Differences between them can stem from network delay, buffering, or clock skew; do not assume it is purely transport latency.

Retain sequence numbers, boot IDs, relative offsets, or time-sync telemetry when provided by the source. They assist gap detection and ordering, though you must understand each source's lifecycle, resets, and event-drop behavior.

### 9.2. Avoid Inferring Causality from Timestamps Alone

If host A's clock is three minutes slow while PAM uses accurate time, a command may appear to occur before the session opened. Before concluding a JIT window violation, verify clock status and uncertainty.

When unresolved, report the possible time interval and uncertainty source. Never silently alter raw timestamps to make a timeline look reasonable.

### 9.3. Completeness Requires a Denominator

Reporting "12,000 commands collected" fails to show coverage scope without knowing how many assets and access paths required recording.

Useful metrics, when independent measurement sources exist, include:

| Metric | Interpretation | Pitfalls to Avoid |
|---|---|---|
| Assets with healthy audit sources / assets required to log | Deployment coverage within scope | Dropping disconnected assets from the denominator |
| Sessions with valid recordings / sessions required to record | Session recording coverage | Counting successfully opened sessions as having recordings |
| Privileged events attributed to an identity / observed privileged events | Attribution quality within observed set | Calling this the ratio of all actual commands |
| Retrievable evidence packages / packages attempted to retrieve | Availability when needed | Checking only that the index exists |
| Telemetry outage gaps and recovery time | Continuity of the collection pipeline | Equating no logs with no activity |

If the observed event set is also the sole denominator, metrics cannot measure completely lost actions. Add independent asset inventories, connector inventories, session counts, and health events.

When a collector or recorder fails, blocking versus fail-open behavior must be governed by organizational risk, availability, and emergency mechanisms. Evidence must preserve logging errors, exception decisions, approvers, and recovery activities; do not mask errors behind a generic success state.

## 10. Protecting Integrity and Verifying Provenance

### 10.1. Protecting from Source to Store

Secure transport channels, authenticate collectors, restrict ingest permissions, and monitor configuration changes. Target host sources can be altered by highly privileged users, so shipping logs early to an independent administrative domain is typically valuable.

However, remote shipping cannot recover an event never generated by the source. Immutable storage likewise does not guarantee input data is complete or accurately attributed.

### 10.2. Hashes Play a Specific Role

Hashes help check whether an artifact changed relative to a retained reference value. Hashes do not by themselves prove who created an artifact, when it was created, or whether its content reflects reality.

If whoever alters a file can also alter the manifest holding the hash, hash comparison fails to deliver the desired assurance. Protect manifests, signing keys if used, timestamps, and storage paths according to the organization's trust model.

For signatures, verify the signer, key usage authority, appropriate trust chain, key status, and required time data. Do not call a file "non-repudiable" merely because it has a checksum.

### 10.3. Recording Intake and Handoff

Handoff records should capture the person or system acting, time, reason, artifact ID, transformations applied, and integrity check outcomes. When producing extracts or redacted copies, preserve links to sources and transformation rules.

If someone downloads logs, decompresses, converts encoding, and filters before sending, document those steps. A transformed copy must not be presented as an untouched raw original.

### 10.4. Retention Periods and Readability

Retention periods must be determined per applicable requirements, data classification, investigative needs, and internal policy; this lesson sets no universal day count for every organization.

Beyond preserving bytes, preserve decryption capability, legacy schema readers, artifact search, verification, and recording playback. Files that remain intact after keys are destroyed or players become incompatible still render evidence unusable.

Case-driven preservation holds must be managed per organizational process, including effects on regular purge schedules and hold-release authority.

## 11. Minimizing Data Exposure Within Evidence Itself

Command lines, inputs, and outputs can contain passwords, tokens, customer data, or private keys. Evidence stores can therefore become concentrations of sensitive data.

Design collection according to need:

- Prefer secret-usage mechanisms that keep secret values out of command arguments.
- Retain credential IDs, lease IDs, or secret versions when sufficient for traceability.
- Explicitly choose which data to collect, redact at source, mask during normalization, or redact only on export.
- Restrict who can view recordings; log viewing, downloading, and exporting of evidence.
- Do not collect full environment variables or inputs merely to populate extra report fields.

Masking only in the UI leaves secrets inside raw logs, search indexes, backups, or export packages. Inspect every layer touched by the redaction policy.

If omitted or redacted at source, certain data cannot be recovered for investigation. Document that limitation, retain the redaction profile version, and evaluate whether enough data remains to identify the action.

Do not assume hashing a short password is safe anonymization. Values from small guessable spaces are vulnerable to brute-force matching. In many cases, store a reference ID to a managed secret rather than hashing the secret directly.

Exports to auditors can be redacted copies while raw originals stay in restricted areas per policy. When doing so, identify both copies, transformation rules, and who holds authority to request cross-checking.

## 12. Packaging Re-Verifiable Records

The structure below illustrates an export package only; these are not files required to be created during the current exercise:

~~~text
case-CHG-824/
  scope-and-method.txt
  authorization-snapshot.json
  session-index.json
  command-events.ndjson
  raw-source-index.json
  collection-health.json
  artifacts-manifest.json
  review-and-transfer-log.json
~~~

If recordings or raw logs are large, the index must point to an access-controlled repository with valid access paths and a delivery plan for verifiers. An expired URL prevents the record from remaining re-verifiable.

### Required Contents in the Package

**Scope and method:** assets, environments, time window, time zones, operation types, source systems, query versions, and filters. Record export time because late-arriving data may occur.

**Authorization data:** requests, approvals, privilege scope, JIT/JEA windows, policy versions, and exceptions.

**Action data:** command records, source event IDs, identity mappings, sessions, processes, or target requests.

**Outcome data:** exit observations, job states, and impact confirmations if available; do not collapse outcome levels into a single `success` flag.

**Quality data:** disconnected sources, truncated events, redacted fields, clock skew, ambiguous links, and unresolved gaps.

**Preservation data:** artifact list, actual integrity algorithms and values, signing info if used, access permissions, and handoff history.

You can use the following manifest model; this is a template, and values in curly braces must be populated by the export system from real data:

~~~yaml
manifest_schema: example-1
package_id: "{package-id}"
scope:
  asset_ids: ["{asset-id}"]
  from_utc: "{start-time}"
  until_utc: "{end-time}"
  interval: "start-inclusive,end-exclusive"
export:
  generated_at: "{export-time}"
  query_version: "{query-version}"
  exporter_identity: "{exporter-id}"
  redaction_profile: "{profile-version}"
artifacts:
  - artifact_id: "{artifact-id}"
    relative_path: "command-events.ndjson"
    media_type: "application/x-ndjson"
    byte_length: "{actual-byte-length}"
    integrity:
      algorithm: "SHA-256"
      digest_hex: "{computed-digest}"
limitations:
  - "{known-gap-or-none-observed-with-scope}"
~~~

Never treat a template manifest containing placeholders as real evidence. Digest values must be computed over the exact bytes of delivered artifacts, and the manifest itself requires appropriate protection.

## 13. End-to-End Example: Auditing a Service Restart

Suppose request `req-730` permits `user-1042` to restart specifically `settlement-demo.service` on `asset-prod-017` from 03:00 to 03:30 UTC. Configuration edits and operations on other assets are outside request scope.

| UTC Milestone | Observation | Source to Retain | Appropriate Conclusion |
|---|---|---|---|
| 02:55 | Request approved | Request system and PAM decision | Authorization recorded with scope and duration |
| 03:00 | JIT grant becomes active | PAM or target privilege system | Privilege activated per source observation |
| 03:02 | Session `session-91` opened | PAM + target mapping | Session linked to user and asset |
| 03:15 | Restart command run observed | Target execution audit | Execution action recorded |
| 03:15 | Command exited with code 0 | Process outcome source | Tool returned success status per its convention |
| 03:16 | Service status checked | Service tool or telemetry | Service state confirmed at check time |
| 03:20 | Out-of-scope action requested and denied | Corresponding control mechanism | Blocked attempt observed; cannot call it an applied change |
| 03:30 | JIT privilege revoked | Privilege system and PAM | Revocation evidence exists across observed layers |

Evaluation goes one step further: was the restart command on the right asset and service, within the time window, did policy actually enforce restrictions or merely record justification, and did check results meet operational criteria?

Exit code 0 from the restart tool does not independently prove payment transactions succeed. If the change goal is restoring transaction processing, appropriate service/business-level telemetry or checks are needed.

Likewise, a denied attempt only proves the control blocked along the observed path. Do not infer that no alternative path exists to execute the same action.

### Writing the Conclusion

An appropriate conclusion might read:

> Within data collected from PAM and the stated asset's audit source, a direct link exists between requester, administrative session, and restart command. The outcome source recorded the tool exiting with code 0; a check at 03:16 recorded the service active. The record contains no end-to-end transaction verification.

The final sentence helps readers understand evidence boundaries and prevents using the record for a claim broader than observed scope.

## 14. Workflow for Inspecting Command Evidence in an Audit Period

### Step 1 — Define the Target Population

Lock the period, assets, access types, and control criteria. Pull the baseline set from asset inventories, session ledgers, authorization systems, and in-scope management paths.

Do not pick only sessions with clean recordings. Doing so easily drops the exact failure cases needing examination.

### Step 2 — Reconcile Coverage and Source Health

Check which assets have logging sources, when sources were healthy, and whether log drops, recording drops, or clock anomalies occurred. Record missing windows before interpreting actions.

### Step 3 — Sample by Objective and Risk

Examples: highest-privilege sessions, break-glass, configuration changes, vendor sessions, automation, and out-of-hours sessions. When sampling, record method, baseline population, sample size, and selection criteria; do not claim full-population inspection.

### Step 4 — Reconstruct the Chain per Sample

Link person/workload, approval, session, action, and outcome. Distinguish explicit keys from inferences; check conflicts when concurrent sessions or shared accounts exist.

### Step 5 — Verify Retrievability and Protection

Attempt retrieving raw logs or recordings, reading artifacts, verifying integrity, and checking export permissions. A line in SIEM does not guarantee the corresponding recording file remains retrievable.

### Step 6 — Document Findings and Remediation

Separate finding types:

- Missing data due to collection or preservation failures.
- Insufficient linkage to attribute actions.
- Action occurred outside authorized scope.
- Grant existed but enforcement failed to restrict properly.
- Evidence within scope with no exceptions observed in the sample.

Each finding needs source, impact level, remediation owner, and closure verification criteria. A closed ticket does not replace verifying the collection pipeline is healthy again.

## 15. During an Incident: Using and Preserving Evidence

When privileged account abuse is suspected, preserve relevant data per procedure, document sources, and minimize state-destroying actions. System containment must coordinate with evidence preservation; any transformations made during collection should be logged.

An appropriate analysis sequence:

1. Identify initial accounts, sessions, assets, and timeframe.
2. Check which sources remain healthy and which show signs of tampering.
3. Collect relevant artifacts with metadata, not just dashboard screenshots.
4. Trace actions to child processes, remote hosts, APIs, or background jobs when linkage keys exist.
5. Separate observed facts, inferences, and unknowns in the timeline.
6. Expand scope based on new evidence; keep query and export history.
7. Track viewing, transfer, and analysis of copies.

If audit-stop events or collector config changes appear, preserve those exact events and seek independent sources for cross-checking. Never "fix logs to fill gaps" or inject speculation into source log streams.

Log every converted timestamp, redacted argument, or decrypted artifact. This enables others to reproduce the analysis.

## 16. Exercise with Dummy Data

No privileged commands need to be executed for this exercise. Use the following observation set:

~~~text
E01 03:00 PAM       req-R1 allow user-U1 asset-H1 until=03:30
E02 03:02 PAM       session-S1 open user-U1 account-A1 asset-H1
E03 03:02 CONNECTOR session-S1 maps-to hostsession-HS8
E04 03:05 ENDPOINT  hostsession-HS8 command=C1 process-start observed
E05 03:05 ENDPOINT  command=C1 process-exit code=0
E06 03:06 SERVICE   asset-H1 check=service-active result=true
E07 03:10 COLLECTOR source=H1 endpoint-audit unavailable
E08 03:12 PAM       session-S1 terminal-output artifact=REC1
E09 03:20 COLLECTOR source=H1 endpoint-audit restored
E10 03:30 PAM       req-R1 access-expired
~~~

In this dummy set, `C1` represents the service restart command permitted by the request. Summary records omit fields for readability; real records require fuller source and scope fields.

### Tasks

- Reconstruct the evidence chain for `C1`.
- Determine which conclusions can be drawn from `E04`, `E05`, and `E06`.
- Explain why `E08` cannot independently compensate for the entire endpoint audit outage.
- Identify additional evidence needed to prove effective privileges on the target were revoked after `E10`.
- Draft a conclusion statement citing the gap from 03:10 to 03:20.

### Analysis Hints

`E02` and `E03` form an explicit link between user, PAM session, and host session. `E04` shows observed execution start; `E05` gives process exit outcome; `E06` adds service state at a later point. These three data types support different assertion levels.

`E08` only indicates a terminal output artifact was recorded. Whether it is complete, verifiable, or covers non-terminal actions is unknown. Therefore, it cannot be concluded that all actions on H1 during the audit outage were observed.

`E10` reflects PAM status. Confirming target privileges ceased requires evidence matching the grant mechanism: membership/role change events, lease/token state, revocation operations, and relevant permission checks. Also check whether already-open sessions or processes retained privileges.

An appropriate conclusion is:

> Command C1 links to user-U1 via session mapping, has observed execution, and exited with code 0; service active status was confirmed at 03:06. Endpoint audit was unavailable from 03:10 to 03:20, so this dataset is insufficient to confirm all activity on H1 during that window.

## 17. Common Mistakes and Fixes

| Mistake | Why It Weakens the Record | Fix |
|---|---|---|
| "We have video so we know every command" | Screen recordings miss non-interactive channels or background tasks | State recorder scope and supplement with target sources |
| Logging only `root` | Loses initiating human or workload | Retain identity, session, and target account mappings |
| Using close timestamps as definitive keys | Clock skew and concurrent sessions exist | Prioritize explicit keys; flag ambiguous links |
| Calling an allow log "executed" | Decision and execution are two stages | Separate event types and observation sources |
| Calling exit code 0 "business success" | Program exit status has narrow scope | Add impact checks aligned with the objective |
| Calling a hash "proof of authenticity" | Hashes only compare against a trusted reference | Protect manifests and provenance; verify under the right model |
| Keeping only filtered copies | Prevents re-verifying interpretation | Retain sources and transformation rules per policy |
| Logging tokens for identification | Creates another credential exposure site | Use reference IDs or lease/session IDs |
| Treating missing logs as no activity | Could be source outage or out-of-coverage path | Reconcile health, inventory, and access paths |
| Setting one generic retention day count across all environments | Ignores specific requirements and data classifications | Build retention, disposal, and hold schedules per applicable scope |

## 18. Pre-Handoff Design Self-Check

A command audit evidence design can be explained with specific answers to the following:

1. Which link connects a command back to its initiating human or workload?
2. Are connection account, effective identity, and initiating identity distinguished?
3. Are authorization decisions and point-in-time policy versions retained?
4. Which source observes execution, which observes completion, and which confirms impact?
5. Are concurrent sessions, reused process IDs, and remote operations identified?
6. Are lost, delayed, truncated, or clock-skewed sources known?
7. Are raw records and recordings retrievable, readable, and integrity-verifiable?
8. Who can edit, delete, view, or export evidence, and where are those actions logged?
9. How are secrets and personal data handled across sources, indexes, backups, and exports?
10. Do conclusions state scope, method, and limitations instead of claiming absolute coverage?

The value of command evidence lies in re-verifying a contextualized action chain. When a link is unobserved, clearly documenting it and the required supplementary conditions makes audits and incident response far more reliable.

## 19. References

- [NIST SP 800-53 Rev. 5 — official publication page](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): reference for the Audit and Accountability family and controls on privileged function usage. The publication specifies AU-3 for audit record content; AC-6(9) relates to logging execution of privileged functions. When applying, select the right version and organizational control scope; a command evidence record does not by itself certify compliance with an entire framework.
- [sudoers — documentation in the official sudo source repository](https://github.com/sudo-project/sudo/blob/main/docs/sudoers.man.in): reference for event logging, I/O logging, and subcommand logging limitations. Upstream branches may change; implementations must consult documentation accompanying the deployed version.
