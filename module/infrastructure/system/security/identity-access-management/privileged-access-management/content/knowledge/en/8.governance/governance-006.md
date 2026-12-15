# Command logging policy

A **command logging policy** defines which administrative commands or operations must be logged, which fields must be captured, where they are stored, who may access them, and how incomplete evidence must be handled.

In Privileged Access Management (PAM), command logs connect the requester with the execution identity, target resource, authorization decision, and actual action. They support audits, incident investigations, and detecting out-of-task privilege usage across administrative accounts, service accounts, and sensitive infrastructure.

This policy belongs to **Governance** because enabling a logging toggle alone does not establish coverage, data protection requirements, operational accountability, or risk acceptance when logs are missing. It must also coordinate with least privilege, JIT/JEA, vaults, credential rotation, and session monitoring.

## 1. Objectives and boundaries of command logging

A useful evidence chain must answer:

- Who or which workload requested the action, and under which source identity.
- Which identity executed on the target system.
- Which action was requested, approved, or denied.
- Whether the action started, how it finished, and whether its impact was verified.
- Which resource, timestamp, session, and work request were involved.
- Which authorization policy and logging policy applied.

Command logging does not replace authorization mechanisms. A logged dangerous command can still cause damage if privileges are overly broad. Conversely, denied commands also hold evidentiary value even if they spawn no process or alter no resource.

Distinguish **intent**, **decision**, **execution**, and **business outcome**. A user typing a string does not prove the system executed it; a program’s successful exit code does not prove the service is healthy or business data is accurate.

## 2. Defining scope and capture sources

### 2.1. Covering multiple administrative paths

Scope should include the interfaces actually used: interactive shells, privilege elevation commands, PowerShell or JEA endpoints, database administration tools, automated jobs, pipelines, and administrative API operations.

Not every action has a command-line string. An API operation may require an operation name, principal, resource, request ID, and outcome instead of an executable name. Graphical interfaces require corresponding audit sources; video recordings do not automatically turn into complete command lists.

Policy must address direct paths outside the PAM gateway. If logging covers only gateway sessions while other unobserved administrative paths remain permitted, reports must reflect those coverage limits.

### 2.2. Knowing what each source sees

| Evidence source | Typically useful information | Limitations to state |
| --- | --- | --- |
| Gateway or session recorder | User, session, connection, and data captured from the session stream | May lack visibility into full target impact or non-gateway paths |
| Shell history | Some commands entered by the user | Can be edited, miss commands, miss other sessions, and lack outcomes; should not be sole evidence |
| OS process auditing | Process creation, executable, arguments, and context per configuration | Does not inherently cover shell builtins, in-process actions, or API calls |
| PowerShell transcripts or logs | Activity per enabled log type and configuration | Should not assume one log type captures every command, datum, and session |
| Privilege elevation logs | Privilege usage or command launch events per mechanism | Allowing an elevated shell may spawn subsequent actions needing additional capture |
| API or resource audits | Operation, identity, resource, and outcome per service | May have latency, missing payloads, or retention limits |
| Application or workflow logs | Task, execution step, and business outcome | Must assess trustworthiness and correlatability with target events |

Do not sum all sources and assume completeness. Specify which source is authoritative for each action type, what is reconciled, and what gaps remain.

## 3. Defining a command event

### 3.1. Identity and context

Include event, session, work request, and action identifiers to correlate records. Source users and execution identities must be stored separately when PAM uses a different target account.

| Field group | Content to represent |
| --- | --- |
| Identifiers | Event ID, command/action ID, session ID, request ID, or suitable correlation ID |
| Subject | Requester or workload, authentication source, and execution identity |
| Target | Asset ID, tenant/account/project, environment, and affected object |
| Action | Command or operation name, permitted parameters, structured interpretation |
| Decision | Allow or deny, rationale, and authorization policy version |
| Execution | Capture point, start/end timestamps, and source-reported status |
| Outcome | Exit code if any, sanitized errors, impact verification status |
| Log governance | Logging policy version, classification level, and related evidence sources |

Use stable identifiers rather than relying solely on display names. Identical account names across two domains or two servers do not necessarily denote the same principal.

### 3.2. Distinguishing phases

An event model may include the following phases:

```text
requested -> authorization_decided -> execution_started -> execution_finished
                                                    -> outcome_verified
```

This is an illustrative model; tools need not emit these exact names. Denied commands may stop at decision; disconnected tasks may lack a completion event; impact verification may happen afterward.

Do not assume success when a completion event is missing. Neither treat lack of response as certainty that a command never ran: a timeout can occur after the target already executed it.

For multi-step pipelines, scripts, or workflows, specify logging granularity. A “script executed” record may suffice for deployment reconciliation if the script is version-controlled, yet fail to support investigating sub-actions inside an arbitrary shell.

### 3.3. Entered commands vs. interpreted commands

Aliases, variables, pipelines, scripts, subprocesses, and parameters can cause execution meaning to differ from the typed string. Policy must clarify whether captured data reflects raw input, normalized actions, process events, or a combination.

Do not use splitting on spaces or semicolons as a generic parser for all shells. When reliable parsing is impossible, preserve event type and bound conclusions rather than presenting a processed string as execution truth.

## 4. Minimizing sensitive data before storage

### 4.1. Do not turn logs into a credential store

Command lines, scripts, stdout, stderr, and error messages can all contain passwords, tokens, private keys, or business data. Uncontrolled full capture can create another privileged leakage point.

Prefer structured interfaces: action name, resource, and explicitly permitted parameters. Fields containing secrets must be stripped or replaced with appropriate markers before writing to durable storage, queues, or other observability tools.

Do not sanitize only the log viewer UI while raw copies, buffers, dead-letter queues, or analytics backends retain secrets. Encryption at rest is a necessary layer in many designs, but does not replace minimizing unnecessary collection.

If an upstream source writes raw commands before PAM filters see them, evaluate and configure that source per supported capabilities. Do not claim secrets were removed merely because the SIEM-forwarded copy is masked.

### 4.2. Prefer keeping secrets out of commands

Where supported, tasks should receive credentials via secret managers or suitable identities rather than command-line arguments. However, switching to stdin, environment variables, or files does not guarantee safety: each channel can still be logged or read via other mechanisms.

When sensitive inputs occur inside a session, design protection for that segment while keeping sufficient administrative events. Recording that a credential reference was used does not require storing the credential value.

Regex-based secret filtering is only a supporting measure. Unlabeled tokens, alternate encodings, formatting errors, or secrets in output can slip past. Allowlisting safe fields in the data model is generally easier to govern than capturing everything and hunting for secrets afterward.

Do not use password hashes or hashed secret-bearing command strings as default masking solutions. Values with small guessable domains remain vulnerable to offline guessing; hashing also does not fix over-collection.

### 4.3. Output controls

Policy must specify whether output is stored, which fields are kept, size caps, and how sensitive output is handled. For tasks needing only service health, storing permitted status and referencing other evidence may suffice.

If output is truncated or uncollected, state that explicitly. Do not present partial logs as complete execution output.

## 5. Designing a verifiable collection pipeline

A conceptual architecture can look like:

```text
Defined capture point
    -> normalization and sensitive-data reduction
    -> protected durable buffer when needed
    -> authenticated and protected transport channel
    -> collector verifying source, schema, and identities
    -> controlled evidence store
    -> query and analysis interface
```

Sources may implement steps differently, yet must document who controls each stage, what durability is guaranteed, and where data loss can occur.

### 5.1. Time and ordering

Keep source event time and ingestion time separate. Source clocks must be managed; skew or untrusted time sources must be identified.

Per-session or per-source sequence numbers and boot/restart IDs can help detect gaps, duplicates, or collector restarts. Do not infer a strict global ordering solely from multi-host timestamps.

Late-arriving events must preserve original timestamps and ingestion metadata. Do not rewrite timestamps to make records look delivered on schedule.

### 5.2. Integrity and authenticity

Permissions to edit, delete, or disable logs must be restricted and monitored. Append-only stores, retention locks, or equivalent mechanisms may be used per requirements, while also assessing administrators of the storage platform itself.

Hashes, signatures, or event chaining can aid tamper detection within design bounds. They do not themselves prove the capture point saw every action or that recorded content equals target system truth.

Records protected after data reduction prove integrity of the stored record, not every byte of the original input if that raw input was not retained. Keep this clear when interpreting evidence.

Events from untrusted clients must not self-assert actors, roles, or authorization decisions without verification. Authoritative fields must come from accountable components or appropriate verification checks.

### 5.3. Retries and loss prevention

Post-failure retries require deduplication by source and event ID. If matching IDs carry conflicting payloads, do not silently drop one; treat it as a data or integrity issue.

Buffers need capacity caps, retention limits, access controls, and alerting. When full, do not silently overwrite mandatory evidence while continuing to report healthy operation.

Log viewers must also treat untrusted content strictly as data. Newlines, terminal escape sequences, or markup must not forge extra events or execute inside the viewing UI.

## 6. Rules when logging capability is lost

Policy must specify behavior both before and after an action starts. Do not rely on vague rules like “if logging fails, retry” across all cases.

| Situation | Decision to define |
| --- | --- |
| High-risk operation not yet started and mandatory capture guarantees unmet | Block normal flow or transition to qualifying emergency mechanism |
| Central channel failing while authorized durable buffer remains secure | Whether continuation is allowed, within what scope and limits |
| Buffer full or integrity no longer assured | Halt accepting actions requiring that guarantee and alert per policy |
| Command ran but completion event lost | Record unknown status, reconcile at target, and handle evidence gap |
| Logging lost while service recovery is required | Apply defined break-glass with substitute evidence and review |

For sensitive operations, pre-execution evidence may need durable persistence at a trusted location before start is allowed. “Durably recorded” must have a concrete meaning: process memory, a sent network request, and storage-confirmed persistence represent different assurance levels.

Not every operation must block synchronously on the central store. If local buffering is allowed, assess who can alter or delete the buffer, host loss risk, and limits on unsent duration.

If a command executed yet result logging failed, do not treat it as having no impact. Do not re-run the command solely to get a cleaner log entry; repeated execution can cause duplicate changes.

## 7. Access rights, retention, and evidence protection

### 7.1. Role separation

Performers of privileged actions should not simultaneously hold permission to delete evidence of those same actions. Collector operators, investigators, and storage administrators need permissions scoped to their duties.

Log access and exports must also be audited. Investigator access may be scoped by incident, asset, timeframe, or data class rather than opening all transcripts to every admin role.

Collector credentials and log-protection keys must be managed as sensitive assets. Changes to capture settings, filtering policies, access rights, and retention mechanisms require change history and proper authority.

### 7.2. Retention periods and recoverability

Retention must align with purpose, risk, organizational requirements, and data types. Do not assume retaining everything forever is the better choice.

Clarify hot-query windows, longer archival tiers if used, recoverability, and expiration deletion methods. Data subject to an investigation hold must be preserved under authorized decisions to avoid routine scheduled deletion.

If backups or exports still hold evidence, they also require appropriate access, retention, and deletion policies. Post-restore readability must be verified rather than trusting backup-success alerts alone.

## 8. Structured event example

The JSON below is an internal illustrative schema, not a product standard format. Identifiers and timestamps are examples.

```json
{
  "event_id": "event-10042",
  "action_id": "action-4307",
  "session_id": "session-8201",
  "request_id": "change-2601",
  "event_time": "2026-11-26T03:10:00Z",
  "actor_ref": "user-oncall-17",
  "execution_identity_ref": "principal-billing-ops",
  "target": {
    "asset_ref": "asset-app-pay-02",
    "service_name": "ContosoBillingAgent"
  },
  "operation": "service.restart",
  "command_name": "Restart-BillingAgent",
  "handler_version": "billing-ops-v4",
  "capture_point": "management-endpoint",
  "authorization_decision": "allow",
  "phase": "execution_finished",
  "reported_result": "success",
  "resource_verification": "not_performed",
  "output_capture": "metadata_only",
  "command_log_policy_version": "cmdlog-v3",
  "authorization_policy_version": "pam-ops-v7"
}
```

The event links caller, execution identity, asset, capability, and applicable versions without containing credentials. The service name is the action target, not proof that the user could pick arbitrary service names.

`reported_result` reflects the source-reported outcome. Since `resource_verification` is `not_performed`, do not interpret this record as proof that the billing application recovered. If an authorized health check runs, log a linked event with its own source and result.

If a command is denied, record the decision and rationale without fabricating an `execution_finished` event. If connectivity drops after launch, maintain unknown status until additional evidence arrives.

## 9. Example application to an on-call session

An on-call engineer receives JIT access to view status and restart a service on `APP-PAY-02`. A JEA endpoint constrains functions; the execution component uses a dedicated identity on the host.

The logging policy for this scenario must specify:

1. Linkage across user identity, approved request, JIT session, and execution identity.
2. Logging both permitted operations and out-of-scope denied attempts.
3. Logging permitted functions and objects without logging execution identity secrets.
4. Separating service operation results from application health-check results.
5. Recording termination status or evidence gaps if the session is interrupted.
6. Protecting evidence from modification or deletion via rights granted to the on-call user.

If the user attempts to invoke out-of-scope functions, decision logs show what was blocked. With only process execution logs, attempts blocked prior to process creation may never appear in that source.

If the central collector drops mid-session, the system must follow defined buffering or operation-blocking rules rather than silently switching to unlogged mode.

When JIT expires, link session evidence with expiration or revocation outcomes. A “session closed” gateway record alone does not prove no background tasks or independent target paths remain.

## 10. Responsibilities, exceptions, and gap handling

| Role | Primary responsibilities |
| --- | --- |
| Policy owner | Define objectives, scope, captured fields, and assurance levels |
| System or service owner | Confirm capture sources, action semantics, and operational impact |
| PAM and logging platform teams | Deploy, monitor, reconcile, recover, and protect collection paths |
| Monitoring or investigation team | Assess anomalies and consume evidence under proper authority |
| Relevant data owner | Coordinate classification, viewing rights, and sensitive content handling |
| Exception approver | Accept risk within assigned scope and timeframe |

Exceptions for systems lacking logging capability require rationale, affected actions, substitute measures, accountable owner, deadline, and review date. Do not tag a system as excepted and then exclude it from coverage statistics.

When log gaps occur, identify potentially affected sources, windows, principals, and assets. Collect supplemental evidence from remaining trusted sources and clearly separate direct observation from reconstruction.

Do not re-execute actions to recreate historical events and pass them off as original logs. Post-event supplements must record source, addition time, and conclusion limits.

If secrets appear in logs, control access and copies, assess downstream recipients, coordinate credential handling, and preserve needed evidence. Masking one line in a UI may miss copies already exported or forwarded.

## 11. Verifying policy before operation

The table below suggests verification tests by platform and risk level. It does not represent test results from a specific deployment.

| Scenario | What to verify |
| --- | --- |
| Two users accessing the same target account via PAM | Source users and individual actions remain distinguishable |
| Command blocked before execution | Denial event recorded; no fabricated run result |
| Aliases, pipelines, multi-line scripts, or API tasks | Proper action type and observation limits reflected |
| Shell builtin creating no new process | Gap in process-audit source identified and addressed |
| Secrets in arguments, output, or errors | Do not leak into unapproved stores, including buffers and error queues |
| Collector restarts or events are resent | Duplicates, gaps, and restarts detected properly |
| Source clock skew or late-arriving events | Original timestamps and trust markers preserved without altering history |
| Central channel fails, buffer fills | Policy-compliant behavior and alerting triggered |
| Timeout after command may have run | No automatic failure conclusion or blind command retries |
| Task-privileged user attempts log tampering | Blocked or monitored as designed |
| Payload contains control characters or markup | Viewer does not interpret as commands, active content, or forged events |
| Evidence restored from archive | Readable, correlatable, and integrity-verifiable across required scope |

Test performance and backpressure at expected load. A functionally correct setup that overflows buffers during incident spikes can lose evidence at the most critical moment.

Changes to agents, shells, protocols, schemas, filters, or stores must trigger re-verification of affected assumptions. Do not check merely whether events reach a dashboard; verify meaning, completeness, and absence of prohibited data.

## 12. Measuring and maintaining policy

Useful metrics include:

- Percentage of in-scope admin paths and assets with verified capture sources.
- Percentage of events correlatable across source user, execution identity, request, and target.
- Ingestion latency, buffer age, sequence gaps, and forwarding failures.
- Actions lacking final outcomes or showing discrepancies between PAM and target sources.
- Sensitive-data leakage incidents and unauthorized log access or exports.
- Overdue exceptions, unresolved gaps, and collection recovery time.

Denominators must reflect known scope plus unobserved areas. Completeness cannot be calculated by dividing logged commands by the commands the logger itself observed and claiming all activity is covered.

Heartbeats show a component still sends signals, not that every action was captured. Cross-check independent sources and controlled verification scenarios.

Policy requires an owner, version, effective date, scope, exception rules, and review schedule. Every change must trace to deployed configurations and corresponding evidence so it is clear which rules governed any given action.

A command logging policy is effective when it produces meaningful evidence of privileged actions, protects data across the capture pipeline, and defines handling for incomplete evidence. Audit value lies in that traceability and verifiability, not merely in raw log line counts.
