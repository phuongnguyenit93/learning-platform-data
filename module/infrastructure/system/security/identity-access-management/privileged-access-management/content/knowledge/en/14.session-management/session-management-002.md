# Session recording

## 1. Objectives of privileged session recording

Session recording is capturing the data or events of an access session so it can be reviewed and investigated. In Privileged Access Management (PAM), targets are typically administrative sessions on servers, network devices, applications, or sensitive databases.

A useful recording helps answer: which identity was authorized to access, which resource, via which target account, during which time interval, and what activities the system observed. It supports auditing, incident response, operation review, and change reconciliation.

For example, an on-call engineer opens a 15-minute production diagnostic session through a broker using a vault-managed target account. When an unexpected change appears, investigators need to link the approved request to the session, transcript, or recorded screen, and cross-reference logs on the target system. Seeing only a shared account name in target logs is usually insufficient to distinguish who used it.

Session recording does not replace access control. An overly broad account can still cause damage even if every frame is saved. Least privilege, JIT/JEA, protocol limits, session timeouts, and credential management must be enforced alongside recording mechanisms.

This lesson belongs to the Session management chapter, focusing on administrative accounts, service identities, and sensitive infrastructure. Diagrams, states, and metadata are reference design models; specific recording capabilities must be verified against the actual protocol, broker, agent, and platform.

## 2. What can a session recording contain?

### 2.1. Distinguishing data types

| Data type | Typical content recorded | Limitations to understand |
|---|---|---|
| Session metadata | Identity, resource, target account, timestamps, end reason | Does not fully describe operation content |
| Terminal transcript | Input, output, and terminal events per integration capability | Not automatically a list of successfully executed commands |
| Video or screen events | Images, graphical updates, or supported interactions | May not capture file contents, side channels, or transaction results |
| Command or query log | Commands or requests recognized by the observation point | May miss logic inside scripts, binaries, or stored procedures |
| Target system logs | Logins, processes, changes, and results logged by the target | Needs accurate session correlation and source trust protection |
| Live monitoring events | Alerts, live viewers, session termination decisions | Distinct from replayable recording content |

Audit logs record management events and authorization decisions; session recordings store content or interactions within the designed scope. The two sources complement each other. Having a "session started" event does not prove subsequent content was completely recorded.

### 2.2. Scope by protocol

For SSH, there may be interactive shells, non-interactive commands, file transfer subsystems, port forwarding, or agent forwarding. Recording a shell terminal does not automatically capture all other channels. Which channels are permitted, recorded, and blocked must be defined.

Keystroke data does not equal executed commands: a user can edit a line, use an editor, open a full-screen program, or run a script. A line appearing on screen also does not prove a change was durably written on the target. During investigations, process, application, or transaction evidence should be combined where available.

For graphical interfaces like RDP, the screen may show interactions but does not inherently cover clipboard, file transfer, redirected devices, or other channels. Image quality, update rate, and capture method affect text readability, not just file size.

For database access, a proxy or appropriate audit mechanism can log queries and events as supported. Do not infer transaction contents solely from a terminal video, nor treat seeing a query statement as proof it committed successfully.

### 2.3. Observation scope must be declared

For each profile, a scope table is needed: what data is recorded, what data is not recorded, and which features are prohibited to meet control requirements. Do not use the phrase "full recording" when only a single-channel transcript exists.

A system that merely observes encrypted network traffic cannot inherently read session content. Content recording requires an authorized observation point, such as a protocol-handling broker or a target agent. Those points sit inside the trust boundary and must be protected accordingly.

## 3. Reference architecture

```mermaid
flowchart LR
    U[User or workload] --> B[Broker / session enforcement point]
    I[IdP and policy] --> B
    V[Vault / credential issuer] --> B
    B --> T[Target system]
    B --> R[Protocol-aware capture point]
    R --> Q[Protected buffer / spool]
    Q --> S[Recording store and manifest]
    B --> A[Session management audit]
    R --> A
    T --> L[Related target logs]
    S --> P[Authorized replay / search]
    A --> P
    L --> P
```

A broker can mediate two connection legs to the client and target, or deploy using an appropriately privileged agent. Each model has different limitations and operational impacts. Do not place a recording point outside the processing path and assume it sees all data.

Target identity must be verified through an appropriate trust mechanism, protecting transport channels and service identity. The fact that a proxy terminates a secure connection is not a reason to skip host verification on the next leg.

Direct access paths must be inventoried and controlled. If users have standing administrative credentials and a network path bypassing the broker, broker-based recording requirements can be circumvented. Exceptions like break-glass need separate governance and evidence, and must not be assumed to be recorded under the same profile.

## 4. Linking sessions to identities and authorization decisions

Each session should link at least the following references:

```text
Authenticated identity
    -> access request and allow decision
    -> tenant, resource, and target account
    -> activation / session ID
    -> connection ID, channel, or stream
    -> recording ID and related evidence
```

Users authenticating with individual identities and then using a shared target account through a broker provides clearer traceability than everyone knowing a shared password. However, conclusions about who performed an action still rest on the trustworthiness of authentication, tokens, and capture points; a recording alone does not prove human identity outside those assumptions.

Before opening a session, check tenant, resource, task, grant, expiration, and recording policy. Permission to open a session differs from permission to view or export recordings. Account administrators should not necessarily be able to delete recordings of their own actions.

If a session requires mandatory recording, capture readiness must have concrete technical preconditions before allowing sensitive activity. A red dot in the UI is no substitute for capture being attached to the data path and policy-compliant storage being ready.

## 5. Recording lifecycle

### 5.1. Before and during the session

A typical flow includes:

1. **Admission:** verify permission to open the session, resource, account, expiration, and applied recording profile.
2. **Initialization:** generate session ID and recording ID, link identity and authorization decision; check capture, spool, keys, and required capacity.
3. **Start capture:** attach the capture point to in-scope channels before granting the subject ability to perform sensitive operations.
4. **Continuous capture:** segment data, attach stream and sequence metadata, handle sensitive regions per design, write metadata, and ship to storage.
5. **Health monitoring:** monitor capture errors, backlog, latency, capacity, and whether newly opened channels remain within policy.
6. **Closure:** record reason, close or confirm connection state per protocol, flush remaining data, and generate manifest.
7. **Reconciliation:** verify segments, ordering, integrity, gaps, and access permissions before enabling playback per policy.

Credential authentication to the target and content capture must be coordinated so secrets are not over-captured, while not leaving unrecorded gaps where the user can already act. Start conditions must fit the protocol and be verified in implementation.

### 5.2. Separating session state from recording state

A session may be closed while its recording is still uploading. Conversely, a dropped client connection does not prove the target session or backend tasks have ended. Related states must be managed separately.

| Illustrative state field | Meaning |
|---|---|
| `session_state` | Session open, closing, or confirmed closed within managed scope |
| `recording_state` | Capturing, awaiting upload, finalizing, or manifest packaged |
| `capture_health` | Capture point operating normally or degraded |
| `completeness` | Complete within defined scope, missing data, or inconclusive |
| `integrity_state` | Result of integrity checks, independent of whether capture gaps exist |

In this model, a recording marked `FINALIZED` only means packaging has finished. It can still carry `completeness: INCOMPLETE`. Do not equate having a manifest or playable video file with complete content.

Session endings due to grant expiry, logout, supervisor intervention, or failure must carry appropriate reason codes. Terminating a broker channel does not guarantee all background processes, scheduled tasks, or out-of-scope tunnels disappear. Separate task-specific controls and reconciliation are needed without impacting unrelated work.

## 6. Collection, integrity, and storage

### 6.1. Data ordering and timestamps

Each segment or event needs tenant, recording ID, connection or stream ID, and appropriate sequence metadata. With multiple streams, ordering rules must be described; do not assume timestamps from two different hosts form an exact absolute order.

Server-side wall time aids correlation, while monotonic time sources measure intervals and detect anomalies within a processing scope. Needed information on time source and trust level must be stored, clock skew handled, and history never rewritten to hide uncertainty windows.

If the same segment is resent after a dropped response, the receiving store needs idempotent deduplication scoped to recording, stream, and sequence. Same identifier with different content must be detected as a conflict for handling, not silently overwritten. Retries must never mix segments across tenants or sessions.

### 6.2. Checksums, hash chains, and manifests

Checksums or digests can detect modification when a trusted reference value exists. A hash chain can bind segments to their sequence and predecessors. Yet if an attacker can modify both the data and all verification values, adding checksums alone does not produce tamper evidence.

Designs can combine manifests, protected signatures or checkpoints, storage with append/modification controls, and separation of administrative privileges. Manifests typically need stream info, segment counts or sequence ranges, digests, timestamps, formats, and known gaps. A trusted final checkpoint helps detect tail truncation, which checking only remaining segments might miss.

Signing permissions, key governance, and storage policy changes must be controlled. If an actor can alter recorder code, forge signatures, and delete audits, assurance rests on that shared boundary. Protecting data post-capture also does not prove the recorder did not drop actions before capture; cross-checking other sources is necessary during investigations.

### 6.3. Encryption and long-term playback

Recordings can contain production data and privileged content, so they need protection in transit, at rest, and during temporary processing. Define which service identities can write, read, decrypt, export, and delete; infrastructure operations privileges should not implicitly grant access to view every recording.

Encryption context can be bound to tenant, recording, and segment where supported. That protects context integrity but does not replace viewer authorization checks. Keys and key recovery capability must align with data retention requirements.

Store format, codec version, or metadata needed for playback; verify readability after software updates. Compression and visual quality must meet content readability needs within the chosen scope, not optimize storage size alone. OCR or search results derived from video must be treated as error-prone derived data, not substitutes for the original source.

### 6.4. Defining the exact durability boundary

Data residing in broker memory, local spool, and central storage carries different loss risks. Define when the system considers a segment durably stored and the data loss exposure if a host, disk, or store fails.

An HTTP response or queued acknowledgment is not necessarily proof that data sits on the required durable storage tier. An explicit acknowledgment contract is needed. Clean up the spool only after storage and reconciliation conditions are met per design; never delete right after starting upload.

## 7. When recording fails

### 7.1. Do not silently degrade into an unrecorded session

Behavior when the recorder or store fails must be defined according to risk prior to operations.

| Scenario | Required design behavior |
|---|---|
| Mandatory recording fails to initialize | Do not open new session on the normal path |
| Central store temporarily unreachable, spool meets criteria | May continue within permitted limits, tracking backlog and recovery capability |
| Spool near capacity or over limit | Alert, throttle activity, or terminate per protocol capability and policy before losing control |
| Capture fails mid-session | Record degraded state, react per policy, and mark missing interval |
| Broker or agent crashes | Recover what is salvageable; do not assume all data is complete |
| Digest, signature, or context mismatch | Preserve evidence, block normal recording handling, and escalate per authority |

If an exception permits continuing a session without recording, it must be a governed path with separate scope, duration, and evidence. Do not use unconditional fallbacks that strip away recording requirements. Loss-of-recording events must be protected and routed to appropriate monitoring channels; if immediate delivery fails, buffer and report delivery delay per design.

### 7.2. Bounded buffering

Spools need encryption, tight access permissions, size caps, and time limits. Backpressure or stream pausing can only be applied per protocol capability and acceptable impact. If policy compliance can no longer be maintained, a defined termination or exception behavior must trigger rather than dropping old data to simulate continuous recording.

Once the store recovers, perform controlled uploads, reconcile segments and gaps, and only then finalize state. Capture loss during an interval cannot be compensated simply because remaining parts uploaded cleanly. Keep `INCOMPLETE` or `UNKNOWN` when that is all the evidence supports.

### 7.3. Reconnect and failover

Reconnecting requires verifying still-valid permissions and binding to the right identity and session or new connection per the model. Do not let someone else take over a session just by knowing the recording ID or target account.

If a broker fails over, segments may originate from different epochs or capture points. Preserve source identity, ordering, and gaps rather than stitching files by estimated timestamps and reporting completeness. Seamless session survival depends on protocol and implementation and must be tested, not inferred from having an HA cluster.

## 8. Protecting sensitive data in recordings

### 8.1. Minimize unnecessary collection

Recording scope should match the session's purpose and risk rather than expanding into recording all activity on personal machines. Define what data is truly needed, who can view it, retention duration, and recording notification methods per applicable policy.

Recordings can contain customer data, infrastructure configs, application content, and secrets displayed during the session. Consequently, recordings must be protected as sensitive data, not merely as routine operational videos.

When users do not need to know the target password, the broker can consume credentials from the vault through supported mechanisms without sending the secret to the client. However, broker and target remain inside the trust boundary; traces or captures at the wrong point can still expose authentication data.

### 8.2. Redaction must happen at the right capture point

A non-echoing input field only suppresses on-screen display. Keystroke capture points may receive the data before the screen masks it. Likewise, blurring regions in a viewer does not prove the original video or raw stream had the secret removed.

Identify where sensitive fields are recognized and where content is stripped or replaced prior to protected storage points. For redacted data, retain metadata on scope and reason so investigators understand evidence boundaries. Do not promise detection of every arbitrary password appearing in a terminal or custom-drawn application.

If an unredacted original must be stored for a specially authorized purpose, it needs separate scope, permissions, and protection policies. A masked export does not make a plaintext original or search index safe. This should not become a default excuse to avoid designing source-level redaction.

File transfers, clipboard, and side channels need separate policies. If they cannot be recorded to the required level, they may need to be blocked or routed through another managed path. Blocking SSH port forwarding does not automatically block all network connections that programs on the target can initiate; target permissions and network controls remain necessary.

### 8.3. Retention and derived data

Retention duration must be based on purpose, sensitivity, and organizational operational requirements. There is no single universal number of days suitable for all recordings. Retention must cover segments, manifests, spools, indexes, OCR data, thumbnails, exports, and related backups.

When modifying redaction or revoking view permissions, consider derived data and caches. Search indexes may still hold text masked out in playback. Deleting a primary object does not prove all exports or copies have vanished.

If evidence preservation is required for an incident, apply appropriate scope and permissions while protecting against unauthorized modification or deletion. Destroying decryption keys as a lifecycle measure must account for key copies and shared data scopes; do not break another tenant's recordings through improper key management.

## 9. Review, search, live monitoring, and export

### 9.1. Distinct permissions

| Capability | Scope to define |
|---|---|
| View metadata | Allowed session list, resources, actors, and states |
| Replay | Which recording content, tenant, time range, or incident |
| Search | Indexes and derived data within the same permission scope |
| Live viewing | Which active sessions, for what purpose and duration |
| Join control | Permission to send input, distinct from observation permission |
| Export | Data, format, destination, access control, and retention of exported copy |
| Delete or alter retention | Lifecycle conditions and separation of duties |

Do not treat session-start permission as default permission to view all recordings. A user who guesses a recording ID must not bypass tenant, resource, and purpose checks. Index or support service identities also need explicit scope so they do not become a path to read all content.

If a supervisor is permitted to send input, that actor must be separately identified in evidence. Do not attribute all control inputs to the session initiator and conclude that person performed everything.

### 9.2. Viewers must treat content as untrusted data

Transcripts and application output may contain control characters, escape sequences, or HTML-like content. Viewers must render safely, without executing scripts, commands, or connecting to live systems just because recorded data instructs them to.

Replay is evidence playback, not re-running commands against a live session. Separate permissions and connection paths accordingly. Download or playback links must follow designed authentication, scope, and expiration controls rather than relying on unguessable URLs alone.

Annotations, OCR, translations, or suspicion markers should be versioned, provenance-tracked derived data, without altering source content to make opinions look like original session occurrences. During investigation, distinguish directly observed facts from search-tool inferences.

### 9.3. Export and viewer traceability

Exports need scope, permissions, and protections matching the original. If using evidence packages, keep provenance, manifests, and appropriate verification mechanisms without including secret keys in the package. Redacted exports must clearly indicate they are derived copies and state their limitations.

Watermarks or viewer labels can assist accountability, but do not prevent screenshots or capturing content a viewer is allowed to see. Restricting view and export permissions remains the primary control.

Audit sensitive searches, replays, live views, control joins, exports, and deletions per policy. Events should include actor, tenant, recording reference, related purpose or incident, timestamp, and outcome. Do not copy recording content into audit logs just to prove it was viewed.

An access event shows the system served that action, not that the user read every frame or did not copy content by other means. When in doubt, combine appropriate evidence sources rather than inferring from a single page open.

## 10. Example: production diagnostic SSH session recording

Suppose an on-call engineer has a 15-minute grant to a restricted diagnostic account on a production machine. The profile permits terminal and non-interactive command channels with appropriate recording; file transfer, port forwarding, and agent forwarding are blocked by deployment policy. Target permissions are scoped strictly to diagnostic tasks, not a broad admin shell just because recording is enabled.

The processing flow includes:

1. Broker authenticates the engineer and verifies tenant, resource, grant, expiration, and recording profile.
2. Generates session and recording references, confirming capture and policy-compliant storage are ready before granting action capability.
3. Retrieves or uses the credential from the vault within the granted scope without sending the secret to the browser.
4. Captures data on permitted channels with stream and sequence metadata; retains audits of channel open decisions and denied channels.
5. Monitors capture health and backlog while the session is active.
6. When the grant ends, enforces privilege or session closure per design, logs the reason, and reconciles target state.
7. Flushes remaining data, verifies segments, builds the manifest, and determines completeness before handing over the recording.

If the central store temporarily drops while the spool remains within permitted limits, the session can continue under that policy scope. Once the store recovers, data is uploaded and reconciled. If there are no gaps and all other criteria pass, the recording can be confirmed complete within the profile scope.

The following metadata is an example for a closed and reconciled session; it contains no session content or secrets:

```json
{
  "tenant_ref": "tenant-payments",
  "actor_ref": "user-oncall-17",
  "resource_ref": "linux-payments-prod-01",
  "target_account_ref": "ops-diagnostic",
  "session_ref": "session-diag-241",
  "recording_ref": "recording-diag-241",
  "policy_ref": "diagnostic-ssh-v3",
  "session_state": "CLOSED",
  "recording_state": "FINALIZED",
  "captured_channels": ["ssh-pty"],
  "denied_channel_types": ["sftp", "port-forwarding", "agent-forwarding"],
  "completeness": "COMPLETE",
  "integrity_state": "VERIFIED",
  "end_reason": "GRANT_EXPIRED",
  "known_gaps": []
}
```

These fields are an illustrative model, not a specific product API. `COMPLETE` here applies to the defined capture scope, not every possible activity across the entire server. `VERIFIED` refers to designed integrity checks and does not by itself prove each command executed successfully.

If the recorder failed during an interval and no data remains to recover, the recording must retain the corresponding incomplete or unknown status. Do not switch it to complete simply because remaining segments uploaded cleanly. Investigators need to see that gap and can cross-reference target logs, audits, or other sources within granted scope.

If the target connection could not be closed when the grant expired, session status must also reflect that unconfirmed state. Do not use browser closure to assert all privileges and tasks on the target have terminated.

## 11. Session recording verification matrix

Execute in an authorized environment and scope using test data. Inspect the actual data path and storage artifacts, not just a UI badge saying recording is active.

| Scenario | Required behavior | Evidence to inspect |
|---|---|---|
| Opening a session with mandatory recording when recorder is not ready | Sensitive actions not permitted on normal path | Admission decision and capture status |
| Interactive shell session | Captures in-profile streams, links actor and resource | Segments, metadata, and verified replay |
| Opening exec, file transfer, or forwarding channels | Recorded or blocked per channel type policy; never assume terminal covers all | Channel decisions and actually captured data |
| Full-screen apps or line editing | Replay accurately reflects observed data; keystrokes not called executed commands | Playback content and related target logs |
| Non-echoing secret input field | Checked both input and output paths, not just screen display | Capture, raw stream, stored artifact, and export per policy |
| Central store interruption | Spool, quota, and continuation/stop behavior match design | Backlog, acks, session state, and gaps |
| Spool near capacity or over limit | Does not silently drop data to report recording success | Alerts, throttling, or termination decisions |
| Broker crashes before upload | Recovers salvageable data; marks completeness per evidence | Spool, sequence numbers, recovery state, and manifest |
| Resending a segment | No unintended duplication; same ID with different content detected | Segment store and conflict events |
| Missing, reordered, or modified segments | Checks detect per design; not presented as normal complete recording | Manifest, digests, checkpoints, or related signatures |
| Clock or source broker changes | Preserves explainable source, order, and time bounds | UTC, relative offsets, epochs, and streams |
| Reconnect or failover | Checks still-valid permissions without mixing actors or sessions | Connection references, grants, and recording segments |
| Client closes while target remains active | Does not assert target ended solely from client state | Target connection state and reconciliation |
| Tenant A user guesses B's recording ID | Cannot replay, search, or export B's data | Server-side authorization decision and response |
| Live viewer attempts to send input | Permitted only with separate control rights | Input decision and actor if allowed |
| Transcript contains HTML or unusual escape sequences | Viewer does not execute content or send commands to live systems | Renderer behavior and connection boundaries |
| Redaction or view permissions change | Derived data, caches, and exports handled per policy scope | Source, index, thumbnails, and related exports |
| Restoring recording from backup | Preserves tenant, keys, integrity, and access rights | Reconciliation results and authorized playback |

For capture loss, separately test cases recoverable from spool and cases where data was never stored. The latter must leave missing-evidence indicators even if the session and subsequent uploads finish normally.

For video, test readability of required content under realistic lab quality and load conditions. For terminals, test interactive applications, control characters, and multiple streams. Results should state the exact proven scope rather than generalizing identical coverage to all protocols.

## 12. Acceptance criteria

Use the following checklist when designing or deploying recording:

- [ ] Defined purpose, protocols, permitted channels, recorded data, and uncovered areas.
- [ ] Linked authenticated identity, tenant, request, grant, target account, session, connection, and recording.
- [ ] Scoped permissions clearly for opening sessions, viewing metadata, replay, search, live view, control, export, and deletion.
- [ ] Managed bypass paths; exceptions and break-glass are not described as normally recorded sessions.
- [ ] Capture attached and storage ready at the policy-required time, not just a client indicator.
- [ ] Segments have identifiers, ordering, timestamps, and appropriate duplicate/conflict handling.
- [ ] Integrity has a trusted reference source and declared limits; does not rely solely on checksums modifiable alongside data.
- [ ] Encryption, key permissions, spool, storage, and recovery protected; formats remain playable throughout retention requirements.
- [ ] Defined durability boundary, spool cleanup conditions, and gap identification; packaging status separated from completeness.
- [ ] Capture failures, full spools, store loss, crashes, and failovers have controlled behavior, never silently degrading into unrecorded sessions.
- [ ] Secrets and sensitive data have reduced collection or redaction at the right point; originals and derived data carry matching permissions.
- [ ] Replay treats content as untrusted data and never re-executes commands on targets.
- [ ] Expiration or revocation enforced at session management points, with limits on background tasks and out-of-session permissions stated.
- [ ] Retention, export, backup, deletion, and evidence holds cover copies within managed scope.
- [ ] Audits sufficiently show who accessed or changed recording policy without putting secret contents into events.

Each assurance needs an enforcing component and evidence. For instance, the broker decides channel opening, the recorder captures data, the store confirms durability, the playback service checks permissions, and the target system provides task outcomes. Do not substitute a single "recorded" status for all those conditions.

Where full proof is not yet possible, hand over specific limitations along with an owner. "Transcript exists but an allowed file-transfer channel could not be recorded" is actionable information requiring follow-up, not a reason to roll the session up as unconditionally complete.

## 13. Design exercise

Design recording for a production diagnostic SSH session with a 15-minute grant using a vault-managed target account. Use only synthetic data and authorized lab systems.

1. Build a table for shell, exec, file transfer, and forwarding channels: permitted or blocked, which mechanism records them, and observation limits.
2. Diagram the linkage between user, authorization decision, resource, account, session, stream, and recording reference.
3. Describe capture readiness conditions prior to sensitive actions, the durability acknowledgment point, and spool cleanup conditions.
4. Design the manifest and how duplicate, modified, or missing segments are detected; explain what standalone checksums fail to prove.
5. Diagram two scenarios: store disconnects while spool suffices, and recorder loses capture with no recoverable data. Show the different final states.
6. Define permissions for session user, supervisor, investigation team, and storage operator; separate observation from control.
7. Identify where secrets could enter the recording, collection minimization, redaction, and derived data requiring protection.
8. Specify evidence at grant expiry: which sessions closed, which recordings finalized, and which target tasks still require reconciliation.

The specification must enable investigators to tell what the system observed, within what scope data is trustworthy, and which intervals are missing. That is the basis for using session recording as evidence in privileged access management.
