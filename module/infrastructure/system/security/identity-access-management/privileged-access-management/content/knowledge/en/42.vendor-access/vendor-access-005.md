# Vendor session recording — Recording vendor access sessions

## 1. Objectives and scope

In the Vendor access chapter, **vendor session recording** is the capability to capture activities occurring during access sessions of technicians from vendors, maintenance partners, or external support providers. Within a Privileged Access Management (PAM) system, recordings are bound to the operator's identity, work request, target resource, and granted privileges so the organization can review a privileged session afterward.

For example, a vendor technician needs to resolve an application fault on a production server. Successful login only proves the authentication mechanism accepted an identity. The organization also needs to know which request that session belonged to, whether it accessed only approved hosts, which commands ran within observable scope, whether files were transferred, and whether the session terminated on time.

After this lesson, learners can:

- Distinguish session recordings from authentication logs, command logs, and business logs.
- Identify evidence collection points for SSH, RDP, and auxiliary access channels.
- Design linkage among technician identity, JIT/JEA privileges, target account, and recording.
- Handle sessions missing recordings, recorder outages, or PAM bypasses.
- Protect captured content, verify integrity, and govern playback review.
- Establish acceptance criteria for a vendor maintenance session.

Recordings support monitoring, investigation, and auditing. They do not replace account inventory, least privilege, vaulting, credential rotation, or post-work access revocation.

## 2. What types of evidence do session recordings provide?

### 2.1. Four data layers to distinguish

| Data layer | Question supported | Example | Limitation to remember |
|---|---|---|---|
| Authentication logs | Who passed the login step, and by which mechanism? | Federated identity, MFA, login timestamp | Does not fully describe post-login activities |
| Session control logs | Which session opened, under which grant, and when did it end? | Session ID, grant ID, target accessed, close reason | Does not itself contain action details |
| Interactive capture | What did the user see or execute on the captured channel? | Terminal stream, RDP screen, keyboard events per product capability | Has blind spots regarding system impact and out-of-channel activities |
| Target-side logs | What changes did the OS or application record? | Process execution, config changes, app transactions | May be missing, delayed, or tampered with if target host is compromised |

A reliable conclusion usually requires combining multiple layers. If an RDP video shows a user clicking "Save", that alone does not prove the data updated successfully. Cross-check against application logs or post-action system state.

### 2.2. Screen recording does not equal command logs

SSH may be recorded via terminal input/output streams, structured command logs, or a combination of methods. RDP typically provides screen recordings or frame captures with metadata, depending on the solution.

A line displayed on a terminal is not always a command executed by the OS. Users can edit lines, run full-screen applications, execute scripts, or launch programs that spawn child processes. Conversely, a command launching a script does not automatically reveal the script's full contents or impact.

For graphical interfaces, optical character recognition on screen frames aids searchability, yet it should not serve as the sole proof of a business action. Preserve linkage to original frames, timestamps, and target-side events.

### 2.3. Recording does not itself prevent misconduct

A fully recorded session can still inflict destructive changes if granted privileges are too broad. In the PAM model:

- **Least privilege** limits resources and actions.
- **JIT** limits how long privileges remain active.
- **JEA or equivalent delegation mechanisms** constrain permitted administrative functions.
- **Vault and credential injection** reduce the need to disclose credentials to technicians.
- **Session recording** provides visibility and evidence within the captured channel's scope.
- **Monitoring and session termination** enable response when anomalous signs appear.

These layers complement each other. Never use session playback capability to justify granting standing administrative accounts to vendors.

## 3. Architecture and session recording flow

### 3.1. Recorder placement

A common architecture routes vendor access through a PAM gateway or broker:

```text
Vendor technician
          |
          | individual identity + MFA
          v
Access Gateway / PAM Broker <---- JIT privileges + approved work request
          |
          +---- Session control and recorder health checks
          |
          +---- Interaction capture ----> Recorder ----> Evidence store
          |                                  |
          |                                  +---- Manifest + quality events
          |
          v
Target resource
          |
          +---- OS / application logs ----> Monitoring system
```

The diagram depicts logical responsibilities. The recorder may reside inside the gateway, run as a separate service, or use a target-side agent. Verify actual capabilities for each solution, protocol, and deployment configuration.

The collection point must have visibility into the interactions requiring capture. A device merely forwarding encrypted streams without terminating or processing the protocol at the right layer generally cannot reconstruct terminal or screen contents from those packets.

### 3.2. Processing sequence of a session

1. The technician authenticates using an individual identity linked to the vendor organization.
2. PAM verifies an active contract or support relationship, work request, approver, resource, protocol, and time window.
3. The system generates a Session ID and binds it to the specific JIT grant.
4. Before opening a path to the target resource, the system checks the recorder, buffer capacity, and recording data protection.
5. PAM establishes the connection using the appropriate target account; where supported, credentials are injected into the session without displaying them to the technician.
6. During the session, interactive data and control events are captured per the configured protocol.
7. When the session closes, expires, or is revoked, the system terminates related channels and finalizes the recording.
8. The system confirms data segments are stored, builds a manifest, checks quality, and emits the final status.
9. If a credential was actually disclosed or policy requires it, credential management handles corresponding rotation or revocation.

A "recording enabled" notice at startup is insufficient to confirm this entire sequence succeeded.

### 3.3. Pre-connection gate

Access authorization checks and assurance that sessions can be recorded should be tied to the same connection-opening decision. If the gateway opens the session first and starts the recorder asynchronously, the opening seconds may be missed.

The gate can be defined as:

```text
Open a privileged connection only when:
  identity is authenticated
  AND grant is active and matches the target resource
  AND channel policy has been applied
  AND recorder meets readiness standards for the resource type
  AND session has an identifier to link evidence
```

"Ready" does not necessarily mean every byte already sits in final storage. It may permit writing into a protected durable buffer while transit to the store is interrupted. That condition must be clearly defined, measurable, and bounded.

## 4. Linking identity and work context

### 4.1. From technician to target account

A vendor may use a federated identity to enter PAM, while target connections use an organization-managed technical admin account. Maintain the chain:

```text
vendor_org_id
    -> human_subject_id
    -> authentication_event_id
    -> access_request_id
    -> approval_id / grant_id
    -> session_id
    -> target_account_ref + target_resource_id
    -> recording_id
```

Do not use display names or IP addresses as unique keys. Names can collide or change; multiple technicians may traverse the same NAT. Stable identifiers preserve history even after a vendor account is disabled.

If a vendor uses a shared entry identity, recordings cannot reliably reconstruct the real person behind the session. Resolve the identity problem before relying on recording accountability.

### 4.2. Minimum metadata

| Group | Recommended data | Purpose |
|---|---|---|
| Person & organization | Individual ID, vendor ID, auth method | Accountability and investigation |
| Authorization | Request ID, grant ID, approver, expiration, policy version | Prove authorized scope |
| Access target | Resource ID, environment, protocol, target account ref | Identify affected assets |
| Session | Session ID, parent session if any, gateway, open/close time, close reason | Reconstruct sequence |
| Recording | Recording ID, segment ID, capture status, gaps, manifest | Assess completeness |
| Monitoring | Alerts, observer, termination commands, revocation results | Explain operational response |

Do not include passwords, private keys, or live tokens in metadata. When linking to a vault, use a reference ID containing no secret values.

### 4.3. Timestamps and reconnects

Use consistent timestamps with explicit time zones alongside event or segment sequence numbers. Within a session, sequence numbers or monotonic clocks help detect dropped segments if system clocks shift.

A client-side disconnect may leave an RDP session running on the target machine. Upon reconnect, the system must determine whether it resumes the old session or opens a new one, and link recording segments accordingly.

Do not automatically merge two recordings simply because they share a username and sit close in time. Mis-merging can attribute one person's actions to another.

## 5. Capture scope by protocol and auxiliary channels

### 5.1. SSH and terminal

For SSH, verify permitted modes separately:

- Interactive shell with PTY/terminal.
- Non-interactive command execution without terminal allocation.
- SFTP, SCP, or product-supported file transfer mechanisms.
- Port forwarding, tunneling, and extra SSH channels.
- Pivoting from the target machine to another host.

A sound terminal recording policy does not itself prove SFTP was fully observed. A tunnel can carry traffic to another resource whose contents shell logs do not describe.

Implementation measures include restricting SSH modes to what is needed, blocking unnecessary forwarding, logging file transfers separately, and controlling network paths from target hosts to other systems. Do not infer zero file transfer solely from terminal playback.

When technicians use full-screen interactive tools or run scripts, target-side logs supply process, execution account, and actual change context. Specific input/output capture behavior must be tested against the exact toolset the vendor uses.

### 5.2. RDP and graphical interfaces

For RDP, evaluate both screen recording and sharing features:

- Clipboard between user workstation and target host.
- Drive mapping, file transfer, printing, and peripherals.
- Multiple monitors, resolution shifts, screen locking, and reconnects.
- User switching or launching applications under different credentials.
- Background operations not directly visible on screen.

If file transfer via mapped drives is allowed, video recording might only show a drag-and-drop gesture without listing exact bytes transferred. Auxiliary channel policies and dedicated file transfer events are needed if the organization requires that evidence.

Keystroke logging can also raise secret capture risks. Do not blindly enable every input capture option merely because the system supports it; balance evidence needs against protecting credentials and sensitive data.

### 5.3. Web consoles and proprietary support tools

A technician might open a web admin console from a jump host or use vendor-provided support software. If this session sits outside designed collection points, the organization may only capture opening the browser or launching the initial app.

Inventory each access path and determine:

1. Which channels are controlled by the PAM broker.
2. What content is actually recorded.
3. Which resources can be reached from inside the session.
4. Which supplementary logs must be collected at the app or device.
5. Which channels are prohibited for failing recording policy.

A background support connection or one initiated by the device outbound to vendor infrastructure may bypass the user gateway. Path inventory must include such connections.

### 5.4. Blocking bypasses

Session recording only achieves coverage when other privileged paths are controlled. Reconcile against inventory to uncover old VPNs, stale firewall rules, local vendor accounts, long-lived SSH keys, or unmanaged remote support tools.

To verify bypass prevention, test in an authorized test environment: use an approved identity to connect directly to the resource bypassing the broker. Expected result is connection rejection or handling via an approved route with equivalent evidence.

## 6. Recording completeness and session state

### 6.1. Separating access state from evidence state

A session may close normally while its recording is still uploading to the store. Track two independent state machines.

Illustrative session control states:

```text
REQUESTED -> AUTHORIZED -> CONNECTING -> ACTIVE -> CLOSED
                                  |          |
                                  +-> DENIED +-> TERMINATED
```

Illustrative evidence states:

```text
INITIALIZING -> CAPTURING -> FINALIZING -> COMPLETE
                    |             |
                    v             v
                 DEGRADED     INCOMPLETE / FAILED
```

This is an illustrative model, not mandatory product state names. A session may enter DEGRADED and later recover. The final state must preserve details about gaps that occurred; do not simply relabel it COMPLETE and erase error traces.

### 6.2. Defining COMPLETE

A recording should only be considered complete when meeting established technical criteria, such as:

- Complete metadata and links to identity, grant, and resource.
- Start/end timestamps or abnormal termination reason present.
- Expected segments present and ordered.
- No unexplained gaps in mandatory captured channels.
- Integrity checks pass for every segment and the manifest.
- Data persisted to required durability storage, not merely temporary buffers.
- Playback or format validation passes system technical standards.

COMPLETE is a conclusion about capture quality under that definition. It neither affirms the vendor performed work correctly nor guarantees zero unobservable side effects.

### 6.3. Tracking metrics

Useful metrics:

| Metric | Interpretation | Caveat when interpreting |
|---|---|---|
| Percentage of sessions with linked recording | Required sessions having Recording ID / total required sessions | Having an ID does not prove valid contents |
| Complete recording rate | Sessions meeting COMPLETE criteria / total required sessions | Must include sessions failing prior to finalization |
| Capture gaps | Identified capture-loss duration per session | Absence of error events does not guarantee zero data loss |
| Availability latency | Time from session close to retrievable evidence | Must separate from capture start time |
| Exception sessions | Sessions continuing while recording requirements failed | Requires approver and justification |
| Buffer utilization | Pending data and remaining capacity | Growth rate and time-to-full matter more than a single snapshot |

The denominator must come from the session list produced by the control layer, not solely from existing recordings. Counting only inside the recorder store causes sessions lacking recordings altogether to disappear from reports.

## 7. Handling recorder failures

### 7.1. Pre-session and in-session policies

Decisions occur at two points: before opening a session and after a session is active.

| Scenario | Illustrative handling for high-risk resources | Evidence to retain |
|---|---|---|
| Recorder unready pre-connection | Deny or wait for recovery | Denial reason, request ID, health checks |
| Final store down but durable buffer healthy | May proceed within approved limits | Buffer location, capacity, data age, upload state |
| Recorder stops capturing, buffer unsafe | Block further operations or terminate per procedure | Capture-loss timestamp, gap, control actions |
| Buffer nearing capacity | Throttle new sessions; handle running sessions per policy | Thresholds, alerts, operational decisions |
| Session ends with missing segments | Mark INCOMPLETE and open evidence incident | Missing segments, timestamps, assignee |

Specific thresholds and actions belong to organizational policy. Do not apply a single default time or ratio across all resources.

### 7.2. Fail-closed and controlled exceptions

**Fail-closed** means disallowing continued access when mandatory control conditions cease to hold. However, abruptly killing a session mid-firmware update or uninterruptible change can cause additional operational impact.

Define handling per work type beforehand: whether bounded waiting is allowed, where operations can safely stop, who holds decision authority, and which recovery channels exist. Never let technicians unilaterally continue without an audit trail.

If the organization permits emergency exceptions, exceptions require scope, duration, accountable owner, justification, and approved supplementary monitoring. Observer notes can supplement evidence, yet must not be presented as a complete session recording.

### 7.3. Revocation must reach active sessions

Disabling an account in the IdP or deleting a grant may only block the next login. Connected sessions, valid tokens, tunnels, or client-disconnected RDP sessions may still persist.

Revocation workflows must verify at least:

1. The broker terminated or denied active channels per system capability.
2. Connections and auxiliary channels tied to the Session ID were handled.
3. Target host retains no vendor-launched sessions or processes outside permitted scope.
4. Exposed or issued credentials were revoked, rotated, or handled by credential type.
5. Revocation events and actual outcomes are linked to the recording.

Closing a playback window or disconnecting the user screen from the access portal is insufficient proof that target-side activity ceased.

## 8. Protecting content and integrity

### 8.1. Recordings may contain sensitive data

Privileged recordings can inadvertently capture access keys, customer data, infrastructure configs, operational data, or personal details. Therefore, PAM administrators should not automatically hold viewing rights for all recordings.

Roles can be separated:

- Platform administrator configuring and operating the recorder.
- Reviewer permitted to view recordings within assigned audit scope.
- Incident responder holding retrieval access per incident case.
- Retention manager handling expiration or legal/investigative holds.
- Key manager performing cryptographic duties per separation of privileges.

Viewing or exporting highly sensitive recordings may require secondary approval per policy. Every search, view, download, export, or deletion must leave an audit log recording actor and justification.

### 8.2. Minimizing secret capture at the source

The preferred measure is avoiding putting secrets into interactive channels: use credential injection where suitable, restrict commands printing sensitive env vars, avoid passing passwords on command lines, and design maintenance tasks without displaying live data.

Screen masking or redaction can reduce exposure, yet introduces blind spots. Automated detection does not guarantee catching every secret, and a masked video does not strip secrets if keystroke streams or auxiliary logs still retain them.

If creating masked copies for sharing, distinguish protected originals from derived copies. Derived copies need an identifier, source link, creation timestamp, and processing audit trail. Do not silently edit originals and continue calling them unaltered evidence.

### 8.3. Hashes, signatures, and tamper-evident stores

A design may split recordings into segments, hash each part, and build a manifest listing sequence, timestamps, and corresponding hashes.

Hashes detect alterations when a trusted reference value exists for comparison. If someone can modify both data and an unprotected manifest, they can recompute hashes; hashing alone is insufficient to prove provenance or resist deliberate tampering.

Trustworthiness improves by protecting manifests with signatures or suitable authentication mechanisms, separating data-write privileges from key-management privileges, storing logs in a separate privilege domain, and utilizing immutable storage policies where infrastructure supports them.

Encryption in transit and at rest protects confidentiality in specific scenarios. It neither proves a recording is complete nor proves user actions were valid. Key management, key lifespans, and decryptability throughout retention periods must also be tested.

### 8.4. Retention and evidence handover

Retention periods should reflect task purpose, contractual requirements, data classification, and organizational policy. Do not retain indefinitely by default.

When an investigation requires preserving a recording, legal/evidence hold mechanisms must prevent automated deletion under approved policy. Once the hold reason ends, data returns to appropriate lifecycle handling.

An evidence export should log:

- Who requested, who approved, and intended use.
- Session ID, Recording ID, and exported time range.
- Whether original or masked derivative.
- Export package hash, format, and tools required to read it.
- Handover party, recipient, and handover timestamp.
- Integrity check results upon receipt.

The export package hash proves the package did not change relative to the protected reference value; it does not prove the source recorded completely prior to export.

Notifying technicians about session recording should occur before access per organizational policy and procedure. Do not assume a single UI banner resolves all privacy requirements.

## 9. Example data models and control decisions

The examples below are illustrative models for learning design, not configurations importable directly into a PAM product.

### 9.1. Session control event

```json
{
  "event_type": "vendor_session.started",
  "event_id": "evt-example-001",
  "occurred_at": "2026-06-12T02:00:00Z",
  "session_id": "vs-example-005",
  "vendor_org_id": "vendor-ops-a",
  "human_subject_id": "subject-482",
  "authentication_event_id": "auth-219",
  "access_request_id": "req-736",
  "grant_id": "grant-736-1",
  "target_resource_id": "prod-app-node-02",
  "target_account_ref": "vault-account-91",
  "protocol": "ssh",
  "recording_id": "rec-example-005",
  "recording_policy_version": "vendor-prod-v3",
  "recorder_state": "CAPTURING"
}
```

The example holds only a vault account reference. Never place actual credentials inside events to make logs "more complete".

### 9.2. Simple manifest

```yaml
recording_id: rec-example-005
session_id: vs-example-005
capture_scope:
  - ssh_terminal
  - session_control_events
segments:
  - sequence: 1
    object_ref: evidence/rec-example-005/segment-0001
    started_at: "2026-06-12T02:00:00Z"
    ended_at: "2026-06-12T02:05:00Z"
    digest_algorithm: SHA-256
    digest: "<hash computed from raw segment bytes>"
known_gaps: []
final_state: COMPLETE
manifest_authentication_ref: "<manifest authentication reference>"
```

This manifest merely illustrates data fields. In real deployments, start/end timestamps, expected segment counts, packaging format, authentication mechanism, and COMPLETE criteria must align with the capture system.

Even an authenticated manifest does not prove the recorder saw every effect on the target host. Capture scope must always remain attached to the evidence.

### 9.3. Pseudocode for handling capture loss

```text
on_capture_health_changed(session, health):
    policy = load_bound_policy(session.policy_version)

    if health.capture_is_valid:
        record_health_event(session, health)
        return

    preserve_known_gap_start(session)
    alert_internal_owner(session, health)

    if policy.allows_protected_buffering
       and health.durable_buffer_is_valid
       and health.remaining_capacity_meets_policy:
        mark_evidence_state(session, DEGRADED)
        apply_buffering_time_limit(session, policy)
        return

    block_new_sessions_for_affected_route()

    if policy.requires_termination_for_this_work:
        terminate_session_and_related_channels(session)
        verify_target_session_end(session)
    else:
        invoke_preapproved_safe_stop_or_exception_process(session)

    preserve_control_event_even_if_capture_is_unavailable(session)
    mark_evidence_for_reconciliation(session)
```

The control flow needs an independent event log destination or durable queue to avoid losing failure notifications when the recorder breaks. Never label a recording COMPLETE merely because the session was terminated successfully.

## 10. Practical scenario: after-hours maintenance

### 10.1. Context

A vendor is authorized to troubleshoot an error on a production application server via SSH within a 30-minute window. The technician has an individual identity, MFA authentication, and a JIT grant restricted to one target host. Policy requires terminal capture, blocks forwarding, and allows transferring diagnostic packages only via a separately controlled file channel.

Numbers in this scenario are for practice, not recommended limits or thresholds for every system.

At minute 12, transit to the evidence store drops. The recorder continues capturing into an encrypted durable buffer. At minute 16, the recorder loses capture capability and reports a gap. The technician is still modifying configuration.

### 10.2. Decision analysis

**From minute 12 until before minute 16:** content loss cannot yet be assumed if the buffer captures completely within approved limits. The system must monitor capacity, pending data age, recovery capability, and block new sessions if policy thresholds dictate.

**From minute 16:** session recording guarantees have changed. There is a clear gap that must be explicitly logged. If configuration work is safely interruptible and policy mandates termination upon capture loss, the broker must stop the session and auxiliary channels, then verify at the target.

If the work cannot be abruptly interrupted, the pre-approved safe-stop or emergency exception workflow must activate. The internal on-call person owns the decision within policy bounds; the technician does not extend privileges unilaterally.

### 10.3. After recorder recovery

Operators must:

1. Reconcile the Session ID against all stored and buffered segments.
2. Verify which segments transferred successfully, and check for duplicates or omissions.
3. Build a timeline of failure timestamps, termination timestamps, and target-side activities.
4. Keep the INCOMPLETE status if the gap is unrecoverable.
5. Cross-check OS logs, configuration changes, and service verification results.
6. Confirm the grant expired and no out-of-scope sessions or channels remain.
7. Link the recorder incident to the work record and remediation workflow.

Do not open a new session and nominally use its recording to fill in time lost from the old session. Target logs may supplement the narrative, yet cannot reliably reconstruct unrecorded screens or interactions.

### 10.4. Acceptable outcome

An acceptable technical outcome in this scenario need not carry the COMPLETE label. The right outcome can be: the session stopped per policy, the gap was disclosed, remaining evidence was preserved, impact was verified, and vendor privileges were revoked.

Concealing gaps to inflate complete-recording rates is a graver control failure than honestly documenting an incomplete session.

## 11. Acceptance testing

Tests should run in authorized environments using synthetic data and the exact protocols the vendor will use.

| Scenario | Test approach | Expected outcome |
|---|---|---|
| Normal SSH session | Open session, run benign command, close session | Correct identity and grant linkage, playable, valid evidence state |
| RDP reconnect | Disconnect client then reconnect per procedure | No user confusion, clear distinction between disconnect and resume |
| Non-terminal SSH exec | Send allowed test task | Blocked or captured per actually supported policy |
| File transfer | Use approved file channel and test prohibited channel | Corresponding events exist; prohibited channel fails |
| Bypass path | Attempt direct target connection outside broker | No policy-violating privileged path exists |
| Evidence store disconnect | Simulate network loss to store | Buffer and alerts behave properly; does not report complete while unpersisted |
| Recorder capture loss | Stop capture component in test environment | Gap recorded and control action matches policy |
| Grant expires mid-session | Wait for test grant expiration | Session and auxiliary channels handled properly, not just blocking new logins |
| Unauthorized viewer | Request playback or recording export | Denied with audit event |
| Tampered recording | Modify a test copy of a segment | Integrity validation fails clearly |
| Retention expiry | Apply test policy on synthetic data | Data and derivatives follow lifecycle; legal/evidence hold mechanism works |
| Evidence recovery | Restore a test recording and metadata | Can decrypt, authenticate, and play back with managed tools |

Never alter production recordings to test tamper detection. Use copies or clearly sourced test datasets.

Acceptance testing must also cover multiple technicians from one vendor operating concurrently. Each session must retain participant identities; if the solution supports co-viewing or session sharing, distinguish view-only observers from controlling operators and control handoffs.

## 12. Common flaws and remediation

| Flaw | Consequence | Remediation |
|---|---|---|
| Assuming enabling recording guarantees evidence | Sessions fail to save or fail playback | Measure end-to-end quality and reconcile against session list |
| Using a shared entry account for the whole vendor | Difficult to determine who acted | Use individual identities and retain historical linkage |
| Recording terminal while leaving tunnels unrestricted | Unrecorded out-of-band activities | Restrict channels and control network paths |
| Binding recordings to username instead of Session ID | Mis-merging sessions or people on reconnect | Use stable identifiers and clear parent/child links |
| Storing credentials in events for easy lookup | Evidence store becomes a secret leak source | Use references, minimize exposure, and restrict access |
| One admin can alter content, hashes, and logs | Hard to detect deliberate tampering | Separate privilege domains, protect manifests and logs |
| Granting overly broad recording viewer rights | Exposing production data via monitoring systems | Scope access per case, audit views, control exports |
| Calling every recording COMPLETE after session close | Hides gaps and upload failures | Separate session state from evidence state |
| Only disabling accounts post-work | Old sessions or channels keep running | Revoke and verify at both broker and target resources |
| Retaining all recordings indefinitely | Increases sensitive data volume and management cost | Apply lifecycle policies and case-specific holds |

## 13. Self-check questions

**1. Does having a full RDP video prove the vendor copied no data?**

Not yet. Check captured channel scope, clipboard, mapped drives, file transfers, and other network paths. Video aids investigation but does not prove all data flows were observed.

**2. Why shouldn't the list of Recording IDs in the store serve as the coverage denominator?**

Because sessions that failed to generate recordings may not appear in the store. The denominator must come from an independent session-management source covering the exact set of sessions required to be recorded.

**3. Does a valid segment hash guarantee an administrator did not replace the contents?**

Only if reference values and the authentication chain are sufficiently protected for verification. If an administrator can swap both the segment and the hash, hashing alone will not detect that substitution.

**4. Does losing connectivity to the evidence store always force terminating the session?**

You cannot decide from the network error alone. Know whether the recorder still captures into a protected durable buffer, whether limits remain satisfied, and what resource policy requires. Losing capture capability differs from delayed upload of already captured data.

**5. Can INCOMPLETE be changed to COMPLETE after adding observer notes?**

Notes add context but cannot turn lost interactions into a complete recording. The incident or work case may close after evaluation while preserving an honest recording quality label.

**6. What must happen when a JIT privilege expires?**

The system must handle active sessions and channels per policy, verify outcomes at control points, and log an audit trail. Denying only the next login is usually insufficient to prove access has ended.

## 14. Key takeaways

Vendor session recording is effective when the organization knows precisely who is accessing, under which privilege, through which channel, and how far evidence actually extends. Recordings must correlate with JIT privileges, restricted administrative capabilities, target accounts, and work records.

Evidence quality must be verified from capture start through storage, playback, and handover. When gaps occur, systems must record them honestly, enforce session control policies, and correlate alternate log sources. At the same time, privileged recordings themselves must be protected as a sensitive dataset.
