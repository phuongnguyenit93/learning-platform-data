# Command recording

## 1. Command recording in Network PAM

Command recording is the capture of administrative commands or operations passing through an observation point. In Network PAM, the goal is to help the organization reconcile who requested what operation, on which device, in which session, and within which privilege scope.

A good recording must support investigation and audit without itself becoming a source of credential exposure. It must also accurately reflect its limits: seeing a user send a command does not mean the device executed it successfully, configuration was saved, or traffic changed as intended.

For example, an engineer is granted a session to Edge-A to inspect an uplink. The system may collect:

- Individual identity at the PAM portal.
- Access session identifier.
- Observed commands.
- Authorization decisions.
- Device responses.
- Post-task state evidence.
- Closure timestamp and recording health status.

This data can come from multiple sources. Do not call all of it "complete command recording" if only terminal video or login logs exist.

After this lesson, you will be able to design recording scope, link identities, protect collection pipelines, and verify evidence completeness within stated scope.

## 2. Distinguishing recording, accounting, and authorization

| Concept | Primary question | Limitation |
|---|---|---|
| Authentication log | Who authenticated to where? | Does not show subsequent actions |
| Authorization record | Was the operation permitted? | Does not prove it was executed |
| Command accounting | Which activity did the device or system report? | Depends on source-sent data and configuration |
| Session recording | Which interactive stream did the capture point observe? | Does not automatically cover all channels and bypass paths |
| Configuration audit | Which state or config parts changed? | Needs extra linkage for accountability |
| Operational verification | How is the system behaving? | Does not replace operational history |

TACACS+ separates authentication, authorization, and accounting; a deployment may not use all three in full. Therefore, centralized authentication does not suffice to conclude per-command accounting is present. [RFC 8907: TACACS+](https://www.rfc-editor.org/rfc/rfc8907.html).

In PAM design, complementary sources should be used together:

~~~text
Request and approval
    -> User session
    -> Privilege decision
    -> Observed command or operation
    -> Response and outcome
    -> Related configuration state
    -> Session termination and evidence quality
~~~

This chain describes the questions to answer. It does not mean every protocol automatically provides all of this data.

## 3. Where you record determines what you see

### 3.1. At PAM or the bastion

A gateway can observe sessions it actually terminates or processes. If it only forwards an encrypted channel without inspecting content, it does not naturally have plaintext commands to record.

Determine:

- Where does the gateway terminate the protocol?
- Can it see input, output, or only connection metadata?
- Does it know the backend identity on the device?
- Does it see every channel of the connection?
- Can the user open a channel that bypasses the recorder?

### 3.2. At the device

Devices can log activity by facility, severity, and dedicated configuration.

For example, Junos documentation distinguishes `interactive-commands` logging levels: `info` covers CLI commands in operational and configuration modes, whereas `notice` focuses more on rollback and commit. Do not infer collection scope from log file names. [Juniper: Check the Commands That Users Are Entering](https://www.juniper.net/documentation/us/en/software/junos/network-mgmt/topics/concept/users-commands-entered-checking.html).

This is an example of one platform, not universal syntax or behavior for every device.

### 3.3. At AAA

Accounting sent by the device can add user identifiers, tasks, and session metadata. Verify when events are generated and which fields are actually populated.

Do not assume an AAA protocol identifier maps one-to-one with a human session in PAM. The mapping must be understood and verified.

### 3.4. At controllers or automation

A controller can push changes to many devices under one machine identity. In that case, correlate:

- Requesting user or system.
- Configuration or code revision.
- Execution job.
- Automation identity.
- Target devices.
- Requests and per-device results.

Recording only the machine account on the device is not enough to know who approved or altered the configuration source.

## 4. Define channel scope before claiming coverage

An organization needs a matrix of management paths:

| Channel | Recording sources to consider |
|---|---|
| Interactive SSH | Recorder observing session and device logs |
| Non-interactive single-command SSH | Request metadata, executed command, and outcome source |
| Shell inside device OS | Dedicated shell audit mechanism if available |
| Physical console or console server | Port mapping, user, and device-side activity |
| Web interface | Request or action logs, identity, and outcome |
| NETCONF or RESTCONF | Supported operations, data targets, and outcomes |
| Controller or automated API | Job, change revision, and per-target evidence |
| Emergency channel | Dedicated evidence mechanism and post-incident reconciliation |

SSH defines `shell`, `exec`, and `subsystem` requests. Thus, a recorder tested only with interactive terminals has not proved coverage of all SSH usage modes. [RFC 4254: SSH Connection Protocol](https://www.rfc-editor.org/rfc/rfc4254.html).

Some platforms also have separate settings for shell logging. For example, Junos provides a statement for shell commands with version-specific support limits; do not assume enabling CLI logging automatically records every shell command. [Juniper: Shell Logging](https://www.juniper.net/documentation/us/en/software/junos/cli-reference/topics/ref/statement/shell-edit-system-syslog.html).

### Coverage must attach to concrete targets

A verifiable conclusion:

> Interactive CLI sessions via gateway G to the lab device group have input and output recorded per config R; management APIs are collected via a separate source; emergency console has a separate reconciliation procedure.

An overly broad conclusion:

> All administrative actions are completely recorded.

If a path is uncovered, document the gap and an accountable owner. Do not drop it from the inventory merely because no collection mechanism exists yet.

## 5. Distinguishing keystrokes, sent commands, and impact

A terminal is an interactive byte stream, not a clean list of structured statements.

Users can:

- Type and backspace before sending.
- Use history or auto-complete.
- Paste multiple lines.
- Switch configuration modes.
- Enter parameters at prompts.
- Use abbreviated commands.
- Receive paginated output.
- Invoke scripts or other execution mechanisms.

If the recorder's parser reconstructs the input stream incorrectly, the extracted command may differ from the operation the device actually received.

### Observation levels should be separated cleanly

~~~text
INPUT_OBSERVED
    Interactive data seen by the recording point.

COMMAND_EXTRACTED
    Parser produced a command representation from observed data.

AUTHORIZATION_OBSERVED
    Evidence source exists for privilege decision.

DEVICE_RESPONSE_OBSERVED
    Response received from the device.

EFFECT_VERIFIED
    Relevant state verified via an appropriate source.
~~~

These are illustrative design labels, not standard states of a product.

Do not automatically promote `DEVICE_RESPONSE_OBSERVED` to `EFFECT_VERIFIED` merely because no error line was seen. A response may not fully state saved configuration or network behavior.

### Context must accompany commands

The same short command can mean different things when the user has selected a different interface or configuration branch.

Storing only the final string while dropping context can cause investigators to misidentify the affected resource.

Record or reconcile:

- Operational mode.
- Currently selected resource if determinable.
- Effective role.
- Context-switching steps.
- Inference source and confidence level.

When indeterminable, use `unknown` or insufficient-evidence states rather than fabricating context to make a report look complete.

## 6. Linking identities from user to device

A log containing a username string does not necessarily prove the individual.

Distinguish:

1. Identity authenticated at the PAM portal.
2. Identity received by the device upon login.
3. Role or privilege context during execution.
4. Machine identity if traversing automation.
5. Change requester and approver.

### Shared accounts

If multiple people share a backend account, device logs may show only one name.

PAM can add session mapping, but verify:

- Can the credential be used directly outside PAM?
- Are concurrent sessions allowed under the same account?
- How are session identifiers joined on both sides?
- Does the gateway preserve exclusivity or enough context to distinguish users?
- Can metadata be altered to spoof mapping?
- Do console and emergency paths share the same credential?

Do not call a shared backend account an individual identity merely because the PAM UI displays a person's name.

### Do not trust user-supplied metadata

Client names, session labels, or ticket IDs typed by users are useful for searching, yet do not prove identity or approval.

Task IDs must reconcile against authoritative records. A user must not be able to type "approved" into metadata and turn it into an authorization decision.

### Stable identifiers and timestamps

IP addresses may be shared behind proxies or NAT. A PID or session number may only be meaningful on one device over a limited interval.

Include logical session IDs, resource identifiers, source details, and timestamps sufficient for reconciliation. Do not rely solely on temporal proximity to attribute a command to a person.

## 7. Structured event model

A structured record separates events from display text.

The following example uses synthetic data and descriptive operation names, not real logs or vendor command syntax:

~~~json
{
  "event_id": "EVT-EX-071-00012",
  "event_type": "network.command.observed",
  "logical_session_id": "SESSION-EX-071",
  "source_stream_id": "edge-a-cli-stream-3",
  "sequence": 12,
  "request_reference": "INCIDENT-EX-017",
  "actor_reference": "person-example-a",
  "backend_account_reference": "network-observer-example",
  "device_reference": "edge-a-training",
  "channel": "ssh-interactive",
  "observed_role": "network-observer",
  "command": {
    "display_text": "inspect interface uplink-a status",
    "text_kind": "normalized-example",
    "context_reference": "CTX-EX-071-02",
    "parser_revision": "parser-example-4"
  },
  "evidence": {
    "input_observed": true,
    "authorization_decision": "not-observed",
    "device_response_observed": true,
    "effect_verified": false
  },
  "timestamps": {
    "source_time": "<timestamp with timezone if available>",
    "collector_received_time": "<timestamp with timezone>"
  },
  "redaction": {
    "policy_revision": "REDACT-EX-006",
    "applied": true
  }
}
~~~

### Meaning of key fields

- `event_id` supports deduplication and evidence referencing.
- `source_stream_id` with `sequence` helps detect gaps or anomalies within a stream.
- `logical_session_id` joins gateway data with other sources.
- `text_kind` indicates whether this is the raw string or a normalized form.
- `parser_revision` lets reviewers understand how commands were extracted.
- `evidence` separates what was observed from what remains unverified.
- `redaction` describes how sensitive data was handled.

A sequence assigned by the collector itself only counts received events. It cannot detect source events that were never sent without an additional reconciliation mechanism.

Do not assume a rich schema proves complete data sourcing.

## 8. Collection pipeline and potential data-loss points

~~~mermaid
flowchart LR
    A[Device or recorder] --> B[Queue or buffer]
    B --> C[Protected transport channel]
    C --> D[Collector]
    D --> E[Parser and normalization]
    E --> F[Evidence storage]
    F --> G[Search and review]
    H[Health and quality checks] --> B
    H --> D
    H --> F
~~~

Each stage has failure modes:

| Point | Risk example |
|---|---|
| Source | Facility or severity not capturing needed operations |
| Buffer | Queue full or lost on reboot |
| Transport | Outage, duplicate delivery, spoofed source, or tampered data |
| Collector | Accepts request without durable persistence |
| Parser | Wrong encoding, lost context, or misdropped data |
| Storage | Improper access rights, data loss, or unauthorized modification |
| Index | Search misses records even though raw files exist |
| Viewer | Out-of-order rendering or unsafe content handling |

An open TCP connection does not prove every event was durably stored. A successful HTTP response must also be understood: does it confirm memory receipt, queuing, or durable storage completion?

### Quality state must be preserved

A session may be tagged:

- Recording active.
- Recording has gaps.
- Recording source interrupted.
- Parser failed to understand part of content.
- Termination record received but not fully reconciled.
- Verified within collection scope.

Do not silently drop failed segments and present a timeline that looks complete.

## 9. Protecting transport and event sources

Syslog defines header fields and structured data, yet the message format itself does not authenticate the sender. [RFC 5424: The Syslog Protocol](https://www.rfc-editor.org/rfc/rfc5424.html).

Protect:

- Which sources may send.
- Which collectors sources trust.
- Identities and trust on both ends per mechanism used.
- Transport path and fault detection.
- Device credentials used for sending.
- Certificate or key renewal policies.

RFC 5425 defines syslog over TLS. When used, verify actual authentication and trust configuration rather than merely checking that the TLS port is open. [RFC 5425: TLS Transport Mapping for Syslog](https://www.rfc-editor.org/rfc/rfc5425.html).

For AAA data, also determine whether the device-to-AAA path is protected. RFC 9887 adds TACACS+ over TLS 1.3; usage depends on capabilities and configuration on both sides. [RFC 9887: TACACS+ over TLS 1.3](https://www.rfc-editor.org/rfc/rfc9887.html).

Transport mechanisms do not prove commands executed. They protect one exchange leg; you still must trust the event-generating source and verify outcomes when required.

## 10. Redacting secrets before recordings become a credential store

Command recording can capture sensitive data in both inputs and outputs:

- Passwords entered via arguments.
- AAA shared secrets.
- Tokens in URLs or headers.
- Private keys or related certificate data.
- Configuration content.
- Topology and internal addressing information.
- Output from state-export or diagnostic commands.

RFC 8907 notes variations in accounting granularity and the risk of implementations logging passwords or keys. Therefore, do not assume sources automatically redact all secrets. [RFC 8907: Accounting Security](https://www.rfc-editor.org/rfc/rfc8907.html#section-10.4).

### No echo does not guarantee no capture

A prompt hiding a password on screen does not prove the recorder did not capture input. Conversely, a recorder capturing only output may miss input typed at that prompt.

Verify the recording source's actual mechanism. Do not use a screenshot lacking a password as proof the whole pipeline holds no passwords.

### Designing redaction

A policy must specify:

1. Which data types must be stripped or masked.
2. Redaction points: source, gateway, collector, or viewer.
3. Who manages patterns and versions.
4. How unrecognized syntax or output is handled.
5. Whether raw originals are stored, and if so where and who can read them.
6. Whether indexes, replicas, and exports undergo the same handling.
7. Evidence proving redaction ran.

Masking at the viewer does not remove secrets from raw storage, indexes, or exported files.

### Preserving investigative value without storing secret values

You can record:

~~~text
operation = rotate AAA credential
target = identified lab device
actor = verified identity
credential_reference = management reference
secret_value = not stored
result = per actual evidence source
redaction_policy = applied version
~~~

Do not store hashes of weak secrets and assume risk is eliminated. Values with small guessing spaces can be cracked by comparing hashes.

If a sensitive raw copy must be retained for an approved purpose, give it separate access scope and lifecycle rather than placing it by default in a search system open to everyone.

### Testing redaction with synthetic data

In the lab, use clearly identifiable synthetic test strings to check whether they appear in:

- Source recordings.
- Queues.
- Log collectors.
- Indexes.
- Viewers.
- Exported files.
- Backups.

Do not use real production passwords as test samples.

## 11. Record integrity does not equal completeness or truthfulness

A hash check tells you whether data matches a reference value. It does not prove data is genuine if someone can edit both the record and the reference value.

Signatures or hash chains can help detect tampering within design scope. Protect signing keys, verification anchors, and related metadata.

### Three separate questions

| Property | Question |
|---|---|
| Integrity | Was stored data altered outside authorized mechanisms? |
| Completeness | Are any required events missing? |
| Provenance and semantics | Did events originate from a trusted source and accurately describe what they claim? |

A validly signed file can still miss part of a session before recording started. A compromised source can also emit false events and sign them with a key it controls.

### Complementary measures

- Separate device administrators from evidence store administrators.
- Restrict modification, deletion, and retention changes.
- Audit reads, exports, and recording configuration changes.
- Reconcile opened session counts against started and ended recording counts.
- Track per-stream sequence gaps when sources support it.
- Monitor buffers, queues, and parser errors.
- Protect metadata and verification keys.
- Test data recoverability within authorized scope.

An "append-only" store still requires reviewing who can alter configuration or protection keys. Feature names do not replace admin privilege evidence.

## 12. Time, ordering, and duplicate events

Device sources, AAA, PAM, and collectors may have different clocks or transport delays.

Keep necessary timestamps, for example:

- Timestamp provided by the source.
- Timestamp received by the collector.
- Durable storage timestamp if available.
- Stream ID and sequence within appropriate scope.
- Clock quality metadata if a real verification source exists.

Do not sort all events by a single timestamp and treat that as certain causal order.

### Example

An event from a device arrives later than the PAM session close log. That does not prove the command ran after the session closed; the source or transport path may simply have lagged.

Conversely, do not dismiss every post-window command as "just log lag." Reconcile session, source time, request ordering, and whether the device still held an active session.

### Handling duplicates and replays

Transport retries can deliver an event multiple times. The system must keep identifiers sufficient to distinguish:

- One event resent.
- A user genuinely running the same command again.
- Two different sources reporting the same task.
- Unintended data replay.

Do not drop every row sharing the same command text within a time window. Two identical commands may be two real actions.

Deduplication needs clear rules and must preserve reconciliation back to raw records.

## 13. Command recording does not verify configuration changes

An investigation must trace each stage:

~~~text
Typed or sent
    -> Permitted if authorization source exists
    -> Device accepted
    -> Change took effect
    -> Persistence state matches platform model
    -> Network behavior verified
~~~

On a platform using candidate and commit, a command editing candidate does not mean running config changed. In a controller architecture, direct edits may be reconciled away.

Understand the specific model of the managed resource.

### Reconciling recordings with diffs

For example, a request allows editing only a test interface description. Recording shows a configuration session, yet the diff also shows an AAA change.

The right conclusion is to investigate the out-of-scope change. Do not assume every line in the diff belongs to the same person simply because it occurred in that window; other sessions or automation may have run.

Link:

- Before and after configuration revisions.
- Application timestamps.
- Related sessions or jobs.
- Concurrent operations.
- Configuration management sources.
- Approvals and task scope.

### Unknown state must be surfaced

If a session disconnects after sending an operation but before a response arrives, how far the device applied it may be unknown.

Do not mark it `FAILED` meaning "no effect" and rerun everything. Read state and assess duplication risk before taking the next step.

Recording helps ask questions and locate evidence; it does not replace device-side verification.

## 14. Recording when collectors or sources fail

Availability and evidence requirements must be decided before an incident.

A policy should specify:

- Can new sessions open when mandatory recording is down?
- Under what conditions do active sessions continue?
- Where is buffering stored, what is its limit, and is it protected?
- What happens when the buffer fills?
- Who receives alerts?
- Is there a separate emergency path?
- After recovery, how is data reconciled?

Do not let a silent logging failure report as "everything is still fully recorded."

### Buffers and durable confirmation

A buffer can absorb outages, yet you must know whether it survives reboots and how secrets inside it are protected.

Distinguish:

- Source generated event.
- Event entered buffer.
- Collector received event.
- Data durably persisted.
- Index ready for search.

Dashboards may need to show these milestones separately rather than a single green indicator.

### Emergency access

If an exception permits handling a network outage while recording infrastructure is down, require authority, scope, duration, and alternative evidence plans.

For example, protected local logs plus post-incident configuration reconciliation may be needed. Do not describe alternative evidence as equivalent to full session recording if it only captures partial data.

Once systems recover, inspect gaps and close the exception record.

## 15. Controlling viewers and recording exports

Recordings are sensitive data. They can expose topology, configuration contents, administrative operations, and leftover credentials.

Viewing permissions also require least privilege:

- Who may view which team's sessions?
- Is a reason or investigation ticket required?
- Are metadata viewing and content viewing separated?
- Who may export raw originals?
- Who manages redaction and retention periods?
- Are reads and exports audited?
- When someone switches teams or leaves, how are viewing rights handled?

Do not let an operations account view arbitrary recordings merely because it administers the dashboard.

### Viewers must treat content as untrusted data

Devices or sessions can emit control characters, escape sequences, spoofed lines, or content misleading viewers.

Viewers and indexers must handle encoding, field separation, and safe rendering. Do not pipe recording contents directly into a privileged terminal to "replay" by re-executing them.

Safe rendering may differ from the raw stream; document transformations so investigators do not misread them.

### Exports and copies

An export file can leave the original system's access policies behind.

Require:

- Reason and exporter.
- Session scope.
- Redaction level.
- Identifier or public hash suitable for reconciliation.
- Permitted delivery locations.
- Lifecycle and protection responsibilities.

Do not upload recordings containing secrets to broadly shared locations merely for collaboration convenience.

## 16. Testing command recording with known inputs

Testing should use synthetic or low-impact operations in an authorized environment. The goal is comparing what happened with what the system claims to have recorded.

### Illustrative test suite

1. Open a session with a test identity.
2. Run a chosen observation command.
3. Type and partially delete before submitting.
4. Use an interactive feature the parser claims to support.
5. Switch context and run another operation.
6. Run a command denied by policy.
7. Run an invalid command to observe error handling.
8. Send a synthetic string requiring redaction per policy.
9. Close the session normally.
10. Reconcile records across related sources.

Do not enter real credentials during redaction tests. Do not run config-breaking operations just to generate logs.

### Test matrix

| Test case | What to prove |
|---|---|
| Interactive SSH session | Right person, device, session, and input/output within stated scope |
| Non-interactive SSH | Path recorded or restricted per design |
| Entering shell if allowed | Appropriate recording source exists, not inferred from CLI logs |
| Emergency console | Stated evidence mechanism operates |
| Web or API | Not omitted from coverage contract |
| Denied command | Distinguishes privilege decision from executed command |
| Syntax error command | Does not report successful impact merely from seeing input |
| Typed then edited | Extracted string does not misattribute unsent commands |
| Multiline paste | Order and boundaries handled per capability |
| Two concurrent sessions | Users or streams not mixed |
| Synthetic credential in input/output | Handled at defined points |
| Collector disconnected | Buffering, alerts, and accurate quality states |
| Event redelivery | Does not duplicate tasks or drop real repeat actions |
| Source clock skew | Detection and conclusion limits in place |
| Parser unrecognized | Does not silently drop data |
| Monitored user tries editing logs | Blocked per privilege boundary |
| Export file | Appropriate redaction and audit |
| Session close | Closure timestamp and recording state reconciled |

Opening one video successfully does not prove the whole matrix passes.

### Coverage requires a denominator

"We have 500 recordings" does not tell you whether coverage is sufficient.

Reconcile:

- Total sessions within mandatory scope.
- Sessions with both start and end records.
- Sessions with gaps.
- Sources not sending.
- Streams the parser failed to parse.
- Uncovered management paths.
- Overdue exceptions.

Counts require clear sources and calculation rules. Do not classify data-less sessions as "no activity" without verification.

## 17. Recording deployment runbook

### Step 1: define evidence objectives

Choose what must be proved: administrative actions, configuration changes, credential usage, or out-of-task access investigation.

Do not assume storing every byte is required to meet every objective.

### Step 2: build device and channel matrix

Map each device group, version, and management path to supported recording sources. Record uncovered portions explicitly.

### Step 3: design identity mapping

Define originating user, backend account, PAM session, AAA events, and device identifier. Test shared accounts and concurrent sessions.

### Step 4: configure collection and protection

Set up sources, collection levels, transport, collectors, redaction, storage, and admin permissions. Do not port one vendor's configuration to another without mapping.

### Step 5: test before expanding

Use known operation sets, authorized simulated failures, and synthetic secret checks. Cross-check underlying sources, not only the search UI.

### Step 6: roll out in cohorts

Monitor device health, latency, buffers, capacity, and recording ability. Excessive logging can impact operations; tune based on evidence without silently eroding committed coverage.

### Step 7: periodic reconciliation

Review new sources, new paths, parser versions, viewer rights, and exceptions. Upgrades or controller changes can introduce new event types.

### Step 8: close task privileges

Personnel deploying recording may hold high privileges. After the change, terminate temporary rights and re-secure collection configs.

## 18. Illustrative recording governance record

The template below is a design record, not configuration to import into a product:

~~~yaml
network_command_recording:
  policy_reference: RECORD-EX-071
  accountable_owner: security-operations

  coverage:
    device_group_reference: network-training
    channels:
      - ssh-interactive
      - ssh-exec
      - management-api
    emergency_console_procedure: OOB-EX-071
    known_gaps_reference: GAPS-EX-071

  identity:
    personal_identity_required: true
    backend_account_mapping_reference: MAP-EX-071
    concurrent_session_test_reference: TEST-CONCURRENT-EX-071

  collection:
    source_configuration_revision: SOURCE-EX-004
    parser_revision: PARSER-EX-004
    transport_policy_reference: TRANSPORT-EX-071
    collector_acknowledgement_semantics: "<actually verified milestone>"
    recording_health_policy_reference: HEALTH-EX-071

  data_protection:
    redaction_policy_reference: REDACT-EX-006
    raw_secret_storage: forbidden
    raw_stream_retention_reference: "<if applicable>"
    viewer_access_policy_reference: VIEW-EX-071
    export_policy_reference: EXPORT-EX-071

  evidence:
    completeness_review_reference: REVIEW-EX-071
    integrity_verification_reference: INTEGRITY-EX-071
    configuration_effect_linkage_reference: DIFF-EX-071

  failure_handling:
    new_session_policy_reference: FAIL-EX-071
    active_session_policy_reference: ACTIVE-FAIL-EX-071
    gap_reconciliation_required: true
~~~

A YAML field does not create a control. Every commitment must tie to actual configuration, permissions, and tests.

For example, `raw_secret_storage: forbidden` has no value if the collector still writes full bodies into debug logs prior to redaction.

## 19. Real-world scenario: recording exists, yet who changed AAA is unknown

### Context

An unplanned AAA change is discovered on Edge-A. PAM has session videos for two engineers. The device uses a shared backend account. A controller also holds API rights to edit AAA.

The dashboard finds an AAA-related string in one session's output and alerts against the engineer who was only viewing configuration.

### Questions to check

- Was that string input or output?
- Was the user reading configuration or sending a change?
- Does the parser distinguish data direction?
- Was the backend account used directly elsewhere?
- Does the controller API have separate logs?
- Are diffs and config-apply timestamps available?
- Can clocks and log lag be reconciled?

Do not assign blame merely because a string appeared inside someone's video.

### Investigation approach

The team preserves evidence per procedure, inspects metadata, and checks context across sources. They correlate controller jobs, desired revisions, device events, and user sessions.

If data is insufficient to pinpoint the change source, explicitly report an inconclusive finding. Do not fill gaps by assuming every change came from a terminal.

### Post-incident improvements

- Separate input, output, and extracted commands.
- Add API audit and automation mapping.
- Review shared accounts and direct paths.
- Link command recording with configuration diffs.
- Record coverage state and known gaps.
- Test parsers using config-viewing scenarios containing sensitive strings.
- Protect AAA and recording configs so the same person cannot arbitrarily alter both.

The goal is an explainable evidence chain, not merely more recordings.

## 20. Common mistakes

### Calling terminal video an exact command list

Videos or byte streams require contextual interpretation. Extraction parsers can err and must have documented limits.

### Recording authorization and reporting execution

Permit is a privilege decision, not an operation outcome.

### Enabling one facility and assuming all channels are covered

CLI, shell, API, controller, and console may require distinct sources.

### Using a shared username as the basis for accountability

Require reliable mapping or distinct backend identities where appropriate.

### Failing to protect accounting paths

Sources and transport must be authenticated and protected per real architecture.

### Masking on screen and forgetting raw originals

Secrets may remain in indexes, queues, log collectors, and exports.

### Treating log signing as proof of completeness

Signatures do not detect events that were never generated or sent.

### Merging events with identical command text

Can wrongly drop two genuine actions or confuse replays with new tasks.

### Closing the session and reporting recording complete

Reconcile sources, close records, queues, and gaps.

### Replaying by piping recordings into a shell

Contents must be treated as untrusted data, never re-executed.

### Overlooking automation paths

Devices can be modified by jobs or controllers without anyone typing interactive commands.

### Setting overly broad retention without data governance

Recordings can hold sensitive information; scope, permissions, and lifecycle must fit the goal.

## 21. Hands-on lab

Design command recording for a lab environment consisting of Edge-A, a PAM gateway, and a controller.

Requirements:

- Individual identities for interactive access.
- Separate machine identity for the controller.
- Cover declared channels and document uncovered parts.
- Distinguish input, output, privilege decisions, and outcomes.
- Store no real credentials in reports.
- Detect source or collector failures.
- Test viewing permissions and evidence-modification restrictions.

Deliverables:

1. Matrix of devices, versions, channels, and recording sources.
2. Identity and session mapping diagram.
3. Event schema with appropriate `unknown` states.
4. Redaction policy with synthetic test data.
5. Transport, buffering, and storage confirmation design.
6. Integrity protection and gap detection plan.
7. Test suite including denied actions, syntax errors, and concurrent sessions.
8. Chain reconciling recordings with configuration changes.
9. Viewer, export, and retention policies.
10. Recording failure runbook and emergency exception rules.

Practice only on authorized environments and identities. Do not alter production AAA, disconnect real collectors, or create sensitive credentials to complete the exercise.

A strong plan clearly states which source each conclusion relies on and which limits remain unverified.

## 22. Self-check questions

**Does command recording by itself block unauthorized operations?**

No. Recording serves observation and evidence; authorization and enforcement points must be designed separately.

**What does a command string appearing in a video prove?**

First and foremost, only that the string appeared in recorded data. You must determine whether it was input, output, unsent text, or an executed command.

**Why test SSH exec after testing interactive terminals?**

Because it is a different execution path and may undergo different recording coverage.

**Is a validly signed recording always complete?**

No. It could have been generated after missing part of the stream, or the source may have failed to emit some events.

**Is masking secrets in the viewer enough?**

No, if raw files, queues, indexes, or exports retain secret values outside policy.

**Why record both source time and receive time?**

To evaluate latency and aid reconciliation when clocks or transport paths are inconsistent.

**Can you attribute a configuration change using only the nearest login time?**

Insufficient. You need session, channel, operation, and change-state mapping, especially with multiple operators and automation.

**What matters more than recording volume?**

Being able to explain covered scope, completeness, data quality, and the evidence source supporting each conclusion.
