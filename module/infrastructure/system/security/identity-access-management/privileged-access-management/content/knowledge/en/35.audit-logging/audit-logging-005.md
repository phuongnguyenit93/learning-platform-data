# Privileged Command Logs: Recording Privileged Commands for Traceability and Investigation

## 1. Lesson Objectives

In Privileged Access Management (PAM), granting the right privilege is not enough. Organizations must also be able to answer: who used the privilege, on which resource, for what purpose, whether the command actually ran, and whether the evidence is trustworthy.

This lesson focuses on **privileged command logs**: structured recording of administrative commands or operations in connection with identity, authorization decisions, working sessions, and execution outcomes. After this lesson, you will be able to:

- Distinguish command logs, session recordings, and operating system or application audit logs.
- Design an evidence chain from JIT/JEA requests to commands executed on the target.
- Select log fields useful for investigation while limiting the collection of secrets and personal data.
- Recognize limitations of command logs, uncovered access paths, and signs of evidence loss.
- Establish test criteria for an administrative command logging pipeline.

The event structures and rules below are **vendor-neutral illustrative models**, not mandatory schemas for any specific PAM product.

## 2. What Do Privileged Command Logs Actually Record?

A good command log is not just a text line like `restart order-api`. It is an event linking an operation to its access-control context:

> Identity `user-042` used JIT grant `grant-317`, via session `session-702`, to request restarting service `order-api` on host `app-prod-03`; the authorization decision permitted this operation; the execution process finished with a recorded exit code.

At least four assertion levels must be distinguished:

| Observed Evidence | What Can Be Concluded | What Cannot Yet Be Concluded Alone |
| --- | --- | --- |
| User submitted a command string | An execution request occurred | The command was accepted or ran |
| Executor recorded start | Operation began at that observation point | Operation completed or met its goal |
| Process finished with exit code | Technical outcome of the process exists | Post-operation business state is healthy |
| Independent check confirms target state | Evidence of desired state exists at check time | No side effects or subsequent changes occurred |

For instance, an admin tool may return success after submitting an asynchronous request. The target service may still fail to start seconds later. Therefore, do not translate `exit_code=0` directly into “the system is operating normally.”

### 2.1. Privilege Can Exist Outside the Terminal

Items requiring recording also include:

- Commands executed under administrative accounts or privilege escalation mechanisms on servers.
- Administrative operations on databases, network devices, or container platforms.
- API requests modifying policies, creating credentials, granting roles, or altering configuration.
- Automated jobs using highly privileged service accounts.
- Break-glass commands during emergency situations.

Across different interfaces, a “command” may be a process, an administrative statement, an API method, or a structured action. Do not force everything into a shell string and lose original structural information.

### 2.2. Three Complementary Evidence Sources

| Source | Primary Value | Common Limitations |
| --- | --- | --- |
| Command log at PAM gateway or command broker | Links request to user, grant, policy, and session | May only see requests sent via gateway; does not prove all internal target execution |
| Audit log at target OS, service, or application | Observes activity close to execution | Granularity depends on mechanism; may lack original user identity if only seeing shared account |
| Session recording | Adds interactive flow and review context | Video or terminal streams do not replace structured events; may contain sensitive data |

Shell history is a user convenience feature and should not be treated as the sole evidence source. It can miss commands, lack privilege escalation context, be written late, or be modified under user privileges.

## 3. End-to-End Scenario: Restarting a Production Service

An on-call operations engineer needs to restart `order-api` on `app-prod-03` during an approved maintenance window.

The access design includes:

1. The engineer logs in with a personal identity and satisfies PAM authentication requirements.
2. A JIT request grants time-bound privilege referencing change ticket `CHG-LAB-031`.
3. JEA policy permits only the necessary administrative action on the designated service.
4. A PAM broker or controlled administrative environment performs the operation using the appropriate target account; credentials are managed in the vault per system design.
5. Events for granting, session opening, command request, authorization decision, execution start, and completion are linked.
6. An independent check confirms service health; upon expiration or task completion, temporary privileges are revoked.

```mermaid
sequenceDiagram
    participant U as Engineer
    participant P as PAM / JIT
    participant B as Command Broker
    participant T as Target Server
    participant L as Log System
    U->>P: Request privilege with change ticket
    P->>L: grant.approved
    U->>B: Request operation in session
    B->>L: command.requested + authorization
    B->>T: Execute permitted action
    T->>L: command.started / command.finished
    T-->>B: Technical outcome
    B-->>U: Response outcome
    P->>L: grant.revoked / grant.expired
```

The diagram shows a logical flow. A real implementation may combine or separate components. What matters is clearly identifying **which events each source actually observes**, rather than treating broker logs as proof of all activity on the target.

Vault credential issuance or rotation details only need to be linked via appropriate event IDs or credential identifiers. Do not place credential values into command logs to “make evidence complete.”

## 4. Define Collection Scope Before Selecting Log Fields

Before enabling bulk collection, map out the paths taken by administrative privileges:

| Access Path | Observation Points to Consider | Questions About Gaps |
| --- | --- | --- |
| Terminal via PAM gateway | Gateway, privilege escalation mechanism, target host audit | Can users go directly to the target? |
| Command broker with JEA action set | Broker and executing service | Can permitted actions spawn extra shells or run arbitrary code? |
| Database administration tools | Proxy or DBMS auditing | Are GUI/API operations covered? |
| Automation using service accounts | Job platform, workload identity, target API | Can the specific job and workflow version using the privilege be identified? |
| Break-glass | Emergency privilege system and target audit sources | Is there an evidence collection path when primary PAM is disrupted? |

No single logging layer inherently covers every access path. If the target host permits direct logins bypassing the gateway, the gateway recording no commands does not prove no commands ran.

Each scope should have an owner, log source, recorded activity types, coverage start time, and known limitations. This forms the basis for assessing confidence during investigations.

## 5. Designing Structured Records

### 5.1. Identity: Requester and Executing Account Are Two Entities

A session may originate from a personal identity yet execute under a shared administrative account. Conversely, automation may have no interactive human user at runtime.

Store separately:

- `actor.id`: identity initiating the request; prefer a stable identifier over display name.
- `actor.type`: human, workload, or appropriate identity type.
- `effective_principal`: account or security context executing on the target.
- `grant.id`: active privilege grant governing the operation.
- `session.id`: administrative session containing the request, if any.
- `automation.run_id`: run identifier when the actor is a workload or job.
- `change_ref`: approved work reference, when required by process.

For automation, references to approver or workflow owner can be added. Do not arbitrarily assign the person who committed code as the direct executor of every job command.

### 5.2. Command: Preserve Meaning While Limiting Sensitive Data

Keeping only a single `command_text` field makes searching and data governance difficult. When supported by the source, store:

- Structured action type, such as `service.restart`.
- Identifier of the affected service or object.
- Actual executable and arguments after sensitive data sanitization.
- Working directory or namespace if needed to distinguish scope.
- Requesting identity and effective security context.
- Policy decision alongside policy version ID.
- Information showing whether the event came from broker, OS, or application.

Distinguish **requested command** from **observed command or action upon execution**. Shells can expand variables, aliases, wildcards, pipelines, or run scripts; the initial input string does not necessarily equal the final set of actions.

Do not collect all environment variables, stdin, stdout, and stderr by default. These streams may contain passwords, tokens, private keys, connection strings, or business data.

### 5.3. Timestamps and Collection Status

| Field | Purpose |
| --- | --- |
| `event.id` | Distinguish events; support deduplication |
| `event.type` | Distinguish request, start, completion, or privilege change |
| `occurred_at` | Time the source recorded the activity |
| `received_at` | Time the collection system received the record |
| `source.id` and `source.sequence` | Track source and ordering within the scope guaranteed by the source |
| `command.id` or `operation.id` | Link the lifecycle of a single execution |
| `schema_version` | Interpret data accurately by version |
| `capture.coverage` | Describe observation level: request, process, or application operation |
| `capture.redaction` | Indicate which fields or values were stripped/masked |

Two sources may have clock skew; the network may deliver events out of order. Thus, sorting by `received_at` does not establish causal order. Operation IDs and clearly scoped sequences are generally more useful than relying on timestamps alone.

A sequence is only meaningful when you know the scope in which it increments: per collector, per session, or per process. Sequence gaps can be a sign needing inspection, though they can also stem from filters or source partitioning if the data contract is misunderstood.

### 5.4. Example of a Completion Event

```json
{
  "schema_version": "pam.command.v1",
  "event": {
    "id": "event-lab-0194",
    "type": "command.finished",
    "occurred_at": "2026-01-15T09:14:32.441Z",
    "received_at": "2026-01-15T09:14:32.830Z"
  },
  "source": {
    "id": "host-audit-app-prod-03",
    "sequence": 194
  },
  "actor": {
    "id": "user-042",
    "type": "human"
  },
  "effective_principal": "svc-operator",
  "grant": {
    "id": "grant-317"
  },
  "session": {
    "id": "session-702"
  },
  "change_ref": "CHG-LAB-031",
  "target": {
    "id": "asset-app-prod-03",
    "environment": "production"
  },
  "command": {
    "id": "command-088",
    "action": "service.restart",
    "resource": "order-api",
    "display": "service-control restart order-api"
  },
  "authorization": {
    "decision": "allow",
    "decision_id": "decision-088",
    "policy_ref": "operator-order-api-v3"
  },
  "result": {
    "state": "finished",
    "exit_code": 0,
    "business_outcome": "not_verified"
  },
  "capture": {
    "coverage": "process_completion",
    "redaction": "applied",
    "output_collected": false
  }
}
```

`service-control` in the example is a hypothetical tool name, not a command to copy and run. The record has been enriched from correlated sources; a sensor on the target host may not inherently know the full `actor`, `grant`, and authorization decision.

When enriching, preserve field provenance and correlation state. If no matching session is found, record `unresolved` or missing values per schema; never guess the actor from the most recent login.

## 6. Recording the Full Lifecycle of an Operation

### 6.1. Separate Request, Authorization, and Execution

An event model may include:

1. `command.requested`: request reached the control point.
2. `command.authorized` or `command.denied`: privilege evaluation outcome.
3. `command.started`: execution source confirmed start.
4. `command.finished`: completion outcome observed.
5. `command.observation_lost`: collection mechanism lost tracking capability, if the platform supports this state.

These names are illustrative conventions. Not every system emits all five events. The design must explicitly document actual coverage rather than synthesizing a “ran” event from an “allowed” record.

If an operation is denied prior to execution, denial evidence must exist and no start event should originate from that request. If execution is still observed, investigate alternate paths, correlation errors, or access control failures.

### 6.2. Missing End Result Does Not Mean Failure

When a start event lacks a finish event, possibilities include:

- The command is still running longer than the observation window.
- Collector or transport path was interrupted.
- Target host rebooted.
- Process was handed off to a background mechanism or another system.
- Record was lost or has not yet reached the central system.

The appropriate status is “outcome unknown” or “completion observation missing,” along with known causes. Do not fabricate an exit code, nor mark success simply because the terminal session closed.

For asynchronous tasks, link the initial request to the target system's job ID and job completion event. HTTP request completion or client process exit may prove only request submission.

### 6.3. Resending and Deduplication

During network disruptions, collectors may resend an event. The system should use stable identifiers to recognize duplicates while distinguishing **resending a log** from **re-executing a command**.

A retried command may be a new execution with a different outcome; it should receive a new `command.id` linked to the original request or prior attempt. Do not deduplicate solely by command string and rounded timestamp, because two identical commands can still be two distinct actions.

## 7. Protecting Secrets and Sensitive Data by Design

An overly verbose logging system can become a concentration point for credentials. Accounts with log-reading access then indirectly gain access to systems they were not granted.

### 7.1. Minimize Data First, Mask Data Second

Prioritize in order:

1. Design tools so secrets do not appear in arguments or command strings; use credential-passing mechanisms appropriate to the platform and threat model.
2. Collect only fields necessary for the defined traceability purpose.
3. Strip or mask sensitive data before writing to durable storage destinations, including queues, spool files, and diagnostic logs.
4. Control permissions to read, export, search, and retain remaining data.
5. Test redaction using synthetic data in a test environment.

Illustrative example:

```text
Do not store verbatim:
  admin-client --user operator --password <secret-value>

Post-sanitization display:
  admin-client --user operator --password [REDACTED]

Structured fields:
  executable = admin-client
  credential_source = managed-reference
  credential_value_collected = false
```

The first line describes the risk to avoid, not a recommended way to pass passwords.

### 7.2. Why Regex Alone Is Not Enough

Secrets can appear in arguments not named `password`, in URLs, connection strings, payloads, scripts, or transformed data. A filter recognizing only a few keywords can miss them. Conversely, an overly broad filter can erase resource names or critical evidence.

A better solution prioritizes schema-backed actions where allowed fields and dropped fields are explicitly known. Regex can serve as an additional layer, not the sole guarantee.

Clearly mark when logs have been processed; do not interpret `[REDACTED]` as the literal value entered by the user. Do not keep raw copies in another store just because “we might need it later” without matching purpose, access controls, and protection mechanisms.

A hash of a low-entropy secret can aid offline guessing, so hashing is not a default substitute for removing secrets. Conversely, a fingerprint of an administrative script or artifact can help identify which version ran, provided the content is securely managed and the fingerprint is not mistaken for proof of every behavior inside the script.

### 7.3. Log Injection and Safe Display

Command data is untrusted input. A string containing newlines or control characters can make plain-text logs look like multiple separate events; a poorly built display interface can interpret data as HTML.

Use structured formats and proper serializers; separate data fields from system-generated metadata. Log viewing interfaces must escape content appropriately for the rendering context. When length limits apply, explicitly record `truncated=true` and which part was truncated—never silently present a truncated copy as a complete command.

## 8. Reliability of the Logging Pipeline

### 8.1. Separate Operational Privileges from Evidence Modification Privileges

People administering applications should not simultaneously hold arbitrary permission to delete central records of that same activity. Measures include:

- Sending logs from target hosts or brokers to the central system using a dedicated service identity.
- Restricting sender permissions to what is necessary, avoiding history modify/delete rights.
- Separating roles for PAM administration, log storage administration, and evidence viewers.
- Auditing reading, exporting, or modifying log collection configuration.
- Protecting data in transit and at rest per organizational design.

If an administrative account can alter or stop the sensor directly on the target, target-local logs alone cannot prove absolute integrity. Shipping data out early narrows the window for tampering with history, yet you must still monitor collection disablement and activity occurring before records are shipped.

### 8.2. Monitor Collection Health as a Separate Signal

Observe:

- Which sources still send heartbeats and which are silent.
- Latency between `occurred_at` and `received_at`.
- Queues, buffer capacity, dropped event counts, and parse errors.
- Changes to sensor configuration, filters, or audit policies.
- Clock skew and resynchronization.
- Collector authentication status when shipping data.

“No command logs” has two very different interpretations: no activity, or no observability. Dashboards must separate these two states.

### 8.3. Handling Log Store Unavailability

Depending on sensitivity and operational requirements, organizations may decide to block new operations, use protected buffers, or route through compensating emergency procedures. This decision must be designed and tested ahead of time.

Define buffer limits, overflow behavior, alerts, and recovery procedures. Never silently drop logs while continuing to report that the session is fully audited. Nor mechanically block every command if doing so prevents resolving critical incidents; break-glass procedures must specify observability loss, approvers, and supplemental evidence.

### 8.4. Tamper Resistance Does Not Prove Completeness

Append-only/restricted storage, digital signatures, or hash chains can assist in detecting certain types of data modification. However:

- Signatures only prove data binds to a signing key under key-protection assumptions.
- Hash chains require protected trust anchors or verification proofs; if both data and anchors are replaced, verification value diminishes.
- An unaltered set of records can still be missing events that were never collected.

Therefore, record integrity, coverage scope, and collection continuity are three issues that must be evaluated separately.

## 9. From Logs to Contextual Alerts

Do not alert solely on a keyword list like `delete`, `root`, or `restart`. Those words can appear in valid commands, filenames, parameters, or descriptions.

More valuable conditions include:

| Indicator | Context to Reconcile | Handling Direction |
| --- | --- | --- |
| Command outside JEA scope | Action, resource, policy version, actual decision | Check whether blocked or executed; review control bypass paths |
| Execution outside JIT window | Grant validity at control point and execution time | Check latency, long-lived sessions, and how revocation applies |
| Activity using privileged account without actor attribution | Target audit, session, job, collector | Create investigation event; do not auto-assign user |
| Audit collection config changed or stopped | Admin privileges, change ticket, collector health | Prioritize verifying observability loss |
| Sequence of multiple denials followed by similar execution | Grant, session, access path, and resource | Check access via alternate path or miscorrelation |
| Break-glass generates sensitive commands | Emergency procedure, approver, and expiration | Post-incident review and timely privilege closure |

### 9.1. Example Detection Logic

```text
Input: a command.started event confirmed from execution source

If actor or grant cannot be correlated:
    create finding "privileged execution with unresolved attribution"
    retain unknown state, do not guess performer

If grant is correlated:
    compare target, action, and resource against grant scope
    check expiration and system policy enforcement semantics
    if out of scope:
        create finding with grant decision and execution evidence

If collector health is degraded:
    attach observability gap finding
    do not conclude "no other commands occurred"
```

This is explanatory pseudocode, not syntax for a SIEM product. A finding is a signal requiring investigation, not a conclusion that an attack occurred.

### 9.2. Expiration Reconciliation Must Understand the Grant Mechanism

Grant expiration does not always stop running processes. One platform checks privileges at session open; another checks per operation. Revocation may affect new requests without canceling already-accepted tasks.

When evaluating a command running past expiration, know where the privilege checkpoint sits and what the policy guaranteed. Logs must help distinguish “accepted prior to expiration” from “new request accepted after expiration.”

## 10. Investigating One Privilege Usage End to End

Suppose a report states `order-api` experienced an outage right after an administrative session. A sound evidence-reading workflow is:

1. Identify the stable asset and investigation time window; note known clock skew.
2. Search execution events at the target rather than only command strings in the PAM UI.
3. Link `command.id` to session, grant, actor, and change ticket.
4. Reconcile request, policy decision, start time, and completion time.
5. Check service, configuration, or application events to confirm actual impact.
6. Review collection health, missing results, and non-PAM access paths.
7. Extract required evidence per organizational procedure, preserving provenance and processing steps.

### 10.1. Illustrative Timeline

| UTC Time | Event | Cautious Interpretation |
| --- | --- | --- |
| 09:10:00 | Grant issued for `order-api` on `app-prod-03` | Temporary privilege existed within recorded scope |
| 09:14:31 | Broker permitted `service.restart` | Request passed broker control point |
| 09:14:32 | Target audit recorded operation completion | Technical outcome exists at target source |
| 09:14:36 | Health check reported not ready | Service state did not meet expectation at this check |
| 09:15:10 | Application log reported config load error | Signal exists to investigate outage root cause |
| 09:20:00 | Grant expired | Temporary privilege ended per configured mechanism |

The timeline shows temporal proximity; it does not by itself prove the engineer introduced the faulty config. The config might have changed earlier and only surfaced the error upon service restart. Continue reconciling configuration or deployment history.

### 10.2. Preserve Provenance When Exporting Evidence

An evidence package should record query, time range, sources, schema, export timestamp, exporter, and filtering/redaction steps. If a checksum is generated for the export file, the checksum helps verify whether that file changed after creation; it does not itself prove sources were complete or events were accurate.

Maintain the separation between source data, enriched data, and investigator interpretation. Do not edit records to “make the timeline match”; if fixing normalization bugs, preserve processing trails and traceability.

## 11. Frequently Overlooked Gaps

### 11.1. Recording Privilege Escalation Without Seeing Subsequent Work

An elevated shell opening event may only prove the shell launched. It does not automatically supply all commands run inside that shell. Deeper traceability requires appropriate target observation mechanisms, a command broker, or restricted action sets.

### 11.2. Looking Only at Executable Name

An interpreter, editor, or admin tool can perform vastly different operations depending on arguments, input files, or configuration. Permitting an executable does not equate to bounding its behavior.

JEA must be evaluated at the level of actual capability. Do not rely on command logs alone to compensate for an overly broad privilege grant policy.

### 11.3. Not Every Action Spawns a New Process

Some operations execute inside an existing process or via APIs. Sensors logging only process creation may fail to observe those actions completely. Use application or service auditing when traceability at this layer is the goal.

### 11.4. Ignoring Data Read Actions

Configuration changes are not the only sensitive operations. Reading secrets, exporting data, or viewing administrative information can also be privileged activities requiring tracking. Classify by resource and capability, rather than simply splitting “safe read commands” from “dangerous write commands.”

### 11.5. Collecting Plenty Yet Unable to Query

If each source uses different hostnames, account names, and timestamp formats, data is hard to link. Stable asset IDs, controlled identity mappings, clear schemas, and indexes aligned with investigative questions are needed.

### 11.6. Confusing Audit Capability with Prevention

Logs aid detection, accountability, and investigation; logging itself does not block dangerous commands. Preventive controls still require least privilege, JIT/JEA, vaults, credential management, and access path restrictions.

## 12. Log Read Permissions, Retention, and Operations

Viewers of command logs can learn system architecture, resource names, privileged accounts, and work details. Restrict read permissions on a need-to-know basis, limit broad exports, and audit accesses to sensitive evidence.

Retention periods must be based on investigative, operational, data classification, and organizational obligations. No single default number suits all systems. Multi-tier storage with differing search speeds and access rights can be used, provided policy is clearly documented and data remains retrievable when needed.

Periodically test retrieving a sample session, exporting evidence, and explaining data fields. “Pushed logs into storage” does not prove operations teams can use them during an incident.

Schema changes, redaction policies, or collector version updates must be managed as engineering changes: with owners, compatibility testing, and post-deployment error monitoring.

## 13. Practice Exercise: Designing and Verifying a Command Log Pipeline

Execute in an authorized lab environment using synthetic identities, resources, and data. No production operations are required to complete this exercise.

### 13.1. Scenario Setup

Choose a bounded administrative action, such as requesting a restart of a simulated service. Create:

- A personal actor and a separate target account.
- A time-bound grant and a specific resource scope.
- An administrative session or an operation ID for sessionless operations.
- Two simulated observation sources: broker and target service.
- An event store queryable by actor, grant, session, and operation.

You can construct synthetic event sets on paper or in a learning tool. If testing an actual platform, use official platform test features within authorized lab scope.

### 13.2. Test Cases

| Case | Test Data or Scenario | Expected Outcome |
| --- | --- | --- |
| Permitted operation | Active grant, right target/action | Request, decision, and execution are linked |
| Denied operation | Request outside JEA scope in lab | Denial log exists; no execution from that blocked request |
| Missing completion | Synthetic event set with start only | Shows unknown outcome and missing observation signal |
| Out-of-order data | Send completion event before start record | Correlated by ID; do not alter timestamps to force order |
| Resent record | Duplicate same event ID | Recognized as duplicate without deleting a distinct execution |
| Synthetic secret | Argument contains fake marker, no real credentials | Marker does not appear in durable logs or export files |
| String with newlines | Data value contains control characters | Does not create fake events; UI displays safely |
| Lost observation source | Simulate missing heartbeat with test data | Distinguishes collection loss from no activity |
| Asynchronous action | Request returns before job completes | Separates request submission result from job result |

The synthetic secret case must inspect primary records, lab-scoped queues or buffers, parse errors, and export files. Checking only a masked `display` field is insufficient if the raw argument field still stores the value.

### 13.3. Completion Criteria

A design passes when it can answer with evidence:

- Which actor initiated, which account executed, and what is the correlation confidence?
- Which grant, policy, and privilege scope applied?
- Which observation points confirmed request, start, completion, and impact?
- Which sensitive fields were dropped or masked, and at which stage?
- Are there silent sources, truncated data, or unknown outcomes?
- Who is allowed to view or export logs, and are those actions audited?

Do not mark the exercise as passed if “success” is inferred solely from the broker accepting the request.

## 14. Self-Check Questions

1. Why is a line of shell history insufficient to prove all privileged activity?
2. In a session using a shared administrative account, which identifiers are needed to trace back to the initiator?
3. If `command.started` exists without `command.finished`, what status should you report and which sources should you check?
4. Why does `exit_code=0` not equate to a service being ready to serve?
5. What risk remains when masking a display field while leaving raw arguments intact in raw logs?
6. Does a log store that forbids modifying records prove that every command was collected?
7. How do you distinguish a resent event from a command actually run a second time?
8. When a grant expires, why must you know the privilege checkpoint before concluding a violation occurred?

## 15. Key Takeaways

Privileged command logs are valuable when they connect **identity → granted privilege → request → execution → outcome**, while explicitly surfacing observation sources and unknowns.

Effective designs combine structured command logs with target auditing and appropriate session evidence; minimize secrets from the start; separate evidence modification privileges from operational privileges; monitor collection health; and verify investigative capability using concrete test scenarios.

The goal is not to record every character an administrator saw, but to have sufficiently trustworthy evidence to explain privilege usage within the observed scope.
