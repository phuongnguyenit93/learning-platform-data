# SSH session recording

## Lesson objectives

SSH session recording is the capture of activity within an SSH session under a defined policy, binding that activity to an authorized person or workload, and retaining recordings for investigation, auditing, training, or monitoring. In a Privileged Access Management (PAM) system, session recording helps answer: who accessed which resource, with what privileges, during which timeframe, what they observed or did, and what evidence supports that conclusion.

After this lesson, you will be able to:

- Distinguish shell history, authentication logs, command auditing, terminal recording, and packet capture.
- Select recording points aligned with SSH architecture, vaults, JIT/JEA, and paths to target hosts.
- Explain limitations when sessions lack a PTY, use SFTP, tunnels, nested shells, or detached processes.
- Design links across recordings, personal identities, SSH certificates, approval requests, and actual privileges.
- Set policies for protecting, retaining, accessing, and playing back recordings containing sensitive data.
- Build tests confirming a recorder captures enough, reports gaps accurately, and handles errors per policy.

This lesson's scope is SSH administrative session recording in the Privileged Access Management module, not Linux Pluggable Authentication Modules, even though both domains share the acronym PAM. Nor does this lesson treat terminal recordings as complete proof of every change on a server.

## 1. Why is session recording still needed when SSH logs exist?

An administrator receives JIT access for 30 minutes to troubleshoot a payment service. SSH logs show the account logged in successfully. After an incident, operations needs to know whether that person only checked service status or modified configs, altered access rights, and exfiltrated data.

Login logs cannot answer all of these questions. Conversely, a clean terminal video does not prove the user did nothing through a tunnel or another SSH connection bypassing the recorder.

Evidence sources complement one another:

| Source | Typically indicates | Key limitations |
| --- | --- | --- |
| SSH authentication logs | Accepted identity, timestamp, connection source, and auth mechanism per config | Does not fully describe post-login actions |
| Shell history | Some saved shell command lines | May be incomplete, altered, or unlogged; not an independent audit source |
| Command audit or execution events | Executed commands or processes within collector scope | May miss actions inside programs; risks logging secrets in arguments |
| Terminal recording | Display stream and interaction timing; some recorders also capture input | Does not inherently explain every program effect or every SSH channel |
| File transfer audit | File transfer activity if product and path support it | Not automatically included when terminal recording is enabled |
| Packet capture | Network flows, addresses, and connection traits | SSH payloads are encrypted; standard capture yields no readable terminal recording |
| Application, config, and OS logs | Changes or events at target resources | Require correlation to attribute back to sessions and actors |

The design goal is an evidence set with clear boundaries. Never infer from a recording's presence that every behavior was observed.

### 1.1 Session recording does not replace privilege controls

A recorded session can still perform dangerous operations. Recording does not automatically restrict commands, prevent data exfiltration, revoke access, or ensure proper approvals.

A sound control chain includes privileged account inventory, individual accounts or clear identity mapping, least privilege, JIT/JEA provisioning, strong authentication, vaults or SSH certificates, session monitoring, access revocation, and evidence retention. The recorder is one link in that chain.

## 2. Defining exactly what is being recorded

### 2.1 Terminal stream differs from a command list

A terminal is a stream of characters and display control sequences. Users can type, backspace, move the cursor, use tab completion, open editors, run full-screen interfaces, or paste multiple lines. What appears on screen does not always equate to an executed command.

For example, `rm example.txt` might be typed and then deleted. Conversely, a program may modify dozens of files after a single keypress without printing a list of changes. Do not convert terminal content into a “list of executed commands” simply by splitting on newlines.

To prove which processes executed, use suitable execution event sources on the target host. To see how file contents changed, supplement with file or configuration change evidence. Those sources also require evaluating their own limitations and trustworthiness.

### 2.2 Output-only vs. input/output recording

Output-only recorders generally store what the terminal displays. Input-capturing recorders may also store keystrokes or data sent to programs. The two modes create different data risks.

When a program disables echo for password entry, the terminal may not display those characters. Yet a recorder capturing input can still capture the secret. Thus, “the password didn't appear on screen” does not mean “the password isn't in the recording”.

Even output-only mode can capture tokens printed in command output, displayed private keys, database connection strings, or customer data. Choosing output-only reduces certain risks without eliminating requirements to protect recordings.

### 2.3 PTYs and other SSH channels

One SSH connection can serve many activity types. Terminal recording typically attaches to sessions with a pseudo-terminal (PTY), whereas SSH also supports non-interactive commands, subsystems, and forwarding.

The examples below merely illustrate access forms to test in authorized environments:

```sh
# Interactive shell: PTY allocation still depends on client, server, and options.
ssh operator@lab-server

# Remote command request; not inherently an interactive terminal session.
ssh operator@lab-server 'id'

# Explicitly disable PTY allocation.
ssh -T operator@lab-server 'id'

# SFTP uses a subsystem, not standard shell interaction.
sftp operator@lab-server
```

A single connection can also carry multiple channels. When a recorder or report uses the word “session”, clarify whether it means an SSH transport connection, a shell channel, a PAM access checkout, or a target host login. The system must correlate these units.

| Activity type | Can you rely solely on terminal recording? | Control direction |
| --- | --- | --- |
| Interactive shell with PTY | Useful yet still limited | Record terminal stream, metadata, and reconcile target audits |
| Non-PTY remote command | Must not assume a terminal recording exists | Support recording the exact channel or block per policy |
| SFTP, file transfer | No | Use dedicated file transfer auditing or restrict transfer paths |
| Local/remote/dynamic forwarding | No | Permit intentionally, restrict targets, and maintain network telemetry |
| Agent forwarding | Not terminal content | Separately evaluate remote identity usage and scope to need |
| Nested session to another machine | Sees only what passes through the outer terminal | Control next hop and record/audit at actual target resources |

File transfer formats and transports depend on tools, versions, and configurations. A test covering one successful transfer path does not prove all transfer methods are controlled.

## 3. Choosing the recording point in PAM architecture

### 3.1 A jump host alone is not enough

SSH encrypts data between SSH endpoints. If a bastion only forwards TCP or carries an inner SSH connection, it may observe network metadata yet cannot inherently read terminal contents inside the inner connection.

For instance, using a jump host or `ProxyJump` does not automatically create session recordings. Recording content requires mechanisms built for that purpose: a gateway terminating and re-establishing SSH connections, an endpoint recorder, or another integration able to observe the right data stream.

### 3.2 Common models

| Model | Strengths | Questions to resolve |
| --- | --- | --- |
| SSH-aware gateway/proxy | Centralizes authorization, identity binding, and recording of supported streams | Does it terminate SSH? Which channels are supported? Are direct paths blocked? |
| Target host recorder | Observes close to execution environment; can combine with OS auditing | Who can disable or alter the recorder? Can privileged accounts bypass it? |
| Shell or terminal tool wrapper | Convenient for certain tests or narrow scopes | Can alternate shells, subsystems, non-PTY commands, or root bypass it? |
| Combined gateway and endpoint | Multiple evidence sources to reconcile | How are sessions linked, duplicates handled, and disagreements surfaced? |

No model is inherently immune to every administrator. If the same person holds root on the target host, permission to alter the recorder, and permission to delete the evidence store, recording provides limited assurance.

### 3.3 Reference flow

```mermaid
flowchart LR
    U[Authenticated user] --> P[PAM authorization and JIT approval]
    P --> G[SSH gateway with session recording]
    G --> T[Target host]
    G --> R[Capture and store recordings]
    T --> A[Target host audit]
    P --> M[Privilege and request metadata]
    R --> E[Protected evidence store]
    A --> E
    M --> E
    E --> V[Controlled retrieval and playback]
```

The diagram shows a gateway with recording capability, not every jump host. Paths to target hosts and channels must be controlled per actual architecture. If direct SSH paths still exist, explain how those paths are recorded or restricted.

### 3.4 Tying recording to vaults, keys, and certificates

In a PAM design, the gateway may use vault-dispensed credentials or short-lived SSH certificates to connect to targets. Users do not necessarily receive target secrets. Recordings must retain references to credential or certificate issuance sufficient for investigation, without containing private keys or passwords.

Public key fingerprints help identify keys. They do not prove who controls a key, especially when keys are shared. SSH certificates can add principals, serials, key IDs, and validity windows; those values still must link to trusted issuance and authentication events.

If the target sees only a shared account like `ops-admin`, PAM metadata must preserve the individual identity that requested and used the session. That provides accountability mapping, not an excuse to keep sharing keys outside the system.

## 4. Designing recording identity and metadata

### 4.1 A secret-free session ID

Each managed access event needs a non-reusable reference ID. This ID should link to the SSH connection or channel, authorization decision, user, target account, work request, and recording objects.

Never put passwords, tokens, private keys, or sensitive data into session IDs, filenames, or storage paths. Never treat client-supplied values—such as environment variables or session description strings—as trusted identity sources without authenticated binding.

### 4.2 Minimum metadata for investigation

| Group | Example data | Meaning |
| --- | --- | --- |
| Identity | Subject ID, auth method, auth event reference | Who the system verified |
| Authorization | Grant ID, ticket, approver, validity, policy version | Why and within what scope access was granted |
| Resource | Asset ID, target account, actual endpoint | Avoids host confusion when IPs, DNS, or hostnames change |
| SSH | Key/cert reference, channel type, PTY status | Technical scope of the access event |
| Recording | Recorder ID, recording mode, format, version | Enables accurate interpretation and playback |
| Timing | Start, end, timezone, clock sync quality | Builds timelines and evaluates clock skew |
| Completeness | Chunk count, gaps, end reason, finalization state | Distinguishes complete recordings from interrupted ones |
| Integrity | Manifest reference, digests, signatures if any | Detects tampering under chosen trust model |

Not every field must appear in every event. References can point to immutable records or applied policy versions. Retaining references must ensure source data persists long enough to explain the recording.

### 4.3 Session completion descriptor example

This is an illustrative schema, not a specific product format or directly deployable configuration file:

```json
{
  "schema_version": "example-1",
  "session_id": "pam-lab-ssh-000042",
  "actor_subject": "employee-lab-017",
  "target_asset_id": "asset-lab-linux-03",
  "target_account": "ops-admin",
  "access_grant_id": "grant-lab-219",
  "change_request_id": "change-lab-731",
  "policy_version": "ssh-admin-lab-v4",
  "ssh_channel_type": "shell",
  "pty_allocated": true,
  "recording_mode": "terminal_output",
  "started_at": "2026-01-15T02:00:00Z",
  "ended_at": "2026-01-15T02:12:31Z",
  "recorder_id": "recorder-lab-a",
  "completeness": "complete_for_declared_scope",
  "gap_count": 0,
  "end_reason": "normal_exit",
  "manifest_ref": "evidence/lab/pam-lab-ssh-000042/manifest"
}
```

`complete_for_declared_scope` states only that the recorder completed its declared scope. It does not assert that all activity on the target host was observed. `gap_count: 0` is meaningful only if gap detection is reliable and tested.

## 5. Recording lifecycle and completeness assurance

### 5.1 Pre-session readiness

Before opening a privileged session, the system should verify applicable recording policies, recorder readiness, buffer capacity, available encryption keys, and metadata creation capability. When users are allowed to begin acting must be clearly ordered relative to when recording starts.

An authenticated connection where the recorder failed to initialize must not silently become a “recorded” session. If policy requires mandatory recording, readiness failures must lead to denial or a controlled exception path.

### 5.2 Chunked recording and manifest finalization

Long sessions generally need splitting into segments or chunks rather than waiting until exit to store everything. Each chunk must link to the session, sequence order, and relative timing. When the session ends, the system finalizes a manifest describing expected objects, gap status, and end reason.

States can be modeled as follows:

```text
PREPARING -> ACTIVE_RECORDING -> FINALIZING -> FINALIZED_COMPLETE
                     |                |
                     v                v
                 DEGRADED      FINALIZED_PARTIAL
                     |
                     v
             TERMINATED_OR_EXCEPTION
```

State names are illustrative. The key point is that errored or data-loss sessions must yield observable states. Never map every termination into a single `recorded=true` flag.

### 5.3 Local buffers are not durable evidence

Recorders may write to a buffer before uploading to central storage. Systems must distinguish data received, buffered in memory, durably written locally, and confirmed by central storage. If copies sit only locally on a failing host, evidence loss risk remains.

Buffers need size bounds, encryption per design, capacity monitoring, and full-buffer handling. Policies permitting sessions to continue during temporary storage outages need conditions such as remaining buffer capacity, max duration, alerts, and remediation accountability.

### 5.4 Timing and ordering

Store absolute timestamps for cross-system correlation and relative timing or sequence numbers to play back intra-session progression accurately. Wall clocks can jump or be adjusted; do not rely solely on them to compute playback intervals.

When constructing timelines, know time sources, observed clock skew, and how systems react if time sync fails. Two events separated by a few milliseconds across two hosts do not inherently have a reliable order if clock error exceeds that gap.

## 6. Integrity, provenance, and chain of custody

### 6.1 Under what conditions do hashes detect tampering?

A chunk digest lets you compare contents against a trusted reference value. If whoever modifies a recording can also modify digests and manifests, hashing alone cannot detect tampering.

A design may use hash chains, signed manifests, append-only stores, or immutable object locks. Each choice must explain who holds keys, who can alter manifests, who can alter retention policies, and when data is committed.

Conceptual example of chaining chunks:

```text
digest_i = H(
    domain_separator || session_id || sequence_i ||
    digest_previous || canonical_metadata_i || chunk_bytes_i
)
```

This expression is a discussion model, not instructions to roll a custom cryptographic protocol. Concatenation encoding must be unambiguous and protect sequence order as well as session identity. The final manifest must declare expected chunk count, endpoint, and related digests.

Hash chains help only when the trust anchor or manifest is protected. They do not prove recorded contents reflect truth, who the real person truly was, or that timestamps were not spoofed. Signatures or HMACs also do not create trusted timestamps automatically; HMAC with a shared key does not offer the same independent verification model as digital signatures.

### 6.2 Separate administrative rights from evidence rights

Privileges should be separated according to real needs:

- Resource operators can use sessions without automatically deleting or editing recordings.
- Recorders have permissions to create required data while holding minimal necessary rights over the storage archive.
- Investigators can read approved sessions within case scope.
- Retention policy or encryption key administrators are subject to separate controls for sensitive actions.
- Read-access approvers should not routinely approve their own requests.

If products or infrastructure cannot separate every role, document remaining concentrated privileges and compensating monitoring controls. A “tamper-proof” claim does not replace analyzing actual permissions.

### 6.3 Chain of custody when exporting recordings

For investigations, record who requested the recording, who approved, which session was retrieved, from which source object, when, and what transformations occurred. Viewing, downloading, sharing, creating redacted copies, or exporting video all require appropriate audit trails.

Export packages should include manifests, session references, verifiable digests, timing data, and format descriptions. If converted into video or readable text, retain links to the original and mark clearly as derived copies. Video conversion can strip metadata, channels, or granular timing details.

## 7. Protecting secrets and privacy

### 7.1 Recordings are a new sensitive data store

An administrative session can display environment variables, application logs, certificates, access tokens, personal data queries, or undisclosed incident details. Accordingly, session recording stores must be protected commensurately with what they may contain, not treated merely as “technical logs”.

Encryption in transit and at rest, read access controls, key management, access auditing, retention limits, and workflows for handling accidentally captured sensitive data are needed. Encryption does not replace controlling who holds decryption rights.

### 7.2 Reduce collection at the source

Practical measures include credential injection to reduce manual secret entry, avoiding secrets in command arguments, using synthetic data in training, limiting production data reads, and displaying recording notices before work begins.

Credential injection still does not guarantee secrets cannot appear in output or other logs. Assess operational workflows, tool permissions, and whether programs print sensitive data to terminals.

Pausing recording for sensitive data creates evidence gaps. Where such a feature exists, define who can invoke it, whether approval is needed, what metadata stays logged, what resumes recording, and how pause abuse is detected.

### 7.3 Redaction has limits

Pattern-based redaction can miss unrecognized tokens or obscure information needed for investigation. Terminals also contain control sequences, tokens split across chunks, multi-line output, and encoded or compressed streams; redacting is not as simple as string replacement in plain text.

If creating a redacted copy for sharing, clearly mark it as a derived artifact. Originals may be retained under tighter access within policy limits. Never silently alter originals while claiming old digests or signatures still validate current contents.

Do not pick retention days based on “longer is always better”. Retention depends on purpose, data classification, applicable obligations, and organizational policy. Legal hold mechanisms, where present, must block scheduled deletion for case scope while keeping an accountable reviewer.

## 8. Safe playback and accurate interpretation

### 8.1 Terminal output is untrusted input

Programs on target hosts can emit escape sequences, alter titles, move cursors, emit hyperlinks, or produce data with special meaning to terminals. Exact behavior depends on the terminal and configuration, yet the general rule is never to treat recordings as completely passive text.

Do not carelessly replay raw recording data directly into a personal terminal with sensitive features enabled. Viewers should isolate rendering, restrict unneeded features, support inspecting escaped data, and receive updates like any component parsing untrusted input.

### 8.2 Viewers must display evidence quality

Playback interfaces should display linked identities and resources, timestamps, completion status, data gaps, recording mode, and relevant limits. Do not hide partial recording warnings just because the start of the session still plays.

If a recording is output-only, investigators must understand that non-echoed keystrokes may not appear. If idle time was shortened for fast playback, the interface must distinguish playback time from actual session time.

### 8.3 Live viewing and session termination

A system may allow live viewing or terminating sessions. These are distinct privileges and should not be granted automatically to everyone allowed to watch historical recordings. Session termination rights must tie to roles, reasons, and audit trails because they can disrupt production work.

Disconnecting SSH does not guarantee stopping all effects. Background processes, scheduled tasks, or work handed off to other systems can keep running. Incident response workflows must examine target state, revoke rights, and scope credentials rather than relying solely on a terminate button.

## 9. Handling recorder failures and break-glass exceptions

### 9.1 Distinguish pre-session and mid-session failures

Before opening a session, the system can verify recording readiness. During a session, failures such as full disks, storage disconnects, lost encryption keys, recorder crashes, or sudden load spikes must be continuously detected.

| Scenario | Sample policy decision | Evidence to retain |
| --- | --- | --- |
| Recorder unready before mandatory-recorded admin session | Deny opening session | Requester, resource, policy, and cause |
| Central storage temporarily unreachable, buffer sufficient | May continue within approved bounds | Error timestamp, buffer limits, stored chunks, and upload recovery status |
| Buffer full or recorder stops capturing | Block new actions or terminate session per system capability | Loss-of-visibility point, reason, enforced action, and alert |
| Critical incident requiring break-glass | Use exception path with dedicated rights, duration, and monitoring | Approver, scope, reason recording is missing, and alternative evidence |
| Session ends yet manifest cannot finalize | Keep finalizing or partial status | Do not mark complete until sufficient conditions verify |

These decisions are design examples, not default choices for every service. Policies must balance operational needs against evidence assurance and obtain accountable approval before incidents occur.

### 9.2 Fail-closed needs concrete definition

“Fail-closed” may mean refusing new sessions when the recorder fails. It does not automatically mean every running session stops immediately. If running sessions must stop, test detection latency, channel closure methods, terminal effects, and target task state.

A system cannot guarantee halting every process solely by closing the connection. Policies must state what the system actually achieves and procedures for handling the remainder.

### 9.3 Break-glass is not an untracked backdoor

Emergency paths need appropriate accounts or rights, short durations, justifications, notifications, post-use checks, and credential rotation or revocation per design. When primary recorders are unavailable, alternative evidence such as target audits, change events, or paired supervision may be required.

Never label an incomplete break-glass session as fully recorded. An exception's value lies in being declared, bounded, and audited afterward, not in hiding gaps.

## 10. Bypass paths to include in the threat model

### 10.1 Direct access or out-of-inventory accounts

A strong recording gateway cannot observe direct connections to target hosts over another management network, another VPN, or uninventoried local accounts. Check network policies, admin routes, local accounts, keys in `authorized_keys`, and modification permissions within assigned scope.

Recording lists show only sessions the system knows about. To uncover gaps, reconcile against authentication logs and telemetry on target resources, and account for paths outside gateway scope.

### 10.2 Nested shells, tmux, and background processes

An outer recorded session can see a nested shell's output if data still flows through that terminal. However, `tmux`, detached sessions, background jobs, or another person attaching to a shared session complicate attribution and execution timelines.

Exiting the recorder does not mean background processes stopped. When someone else reattaches to a shared workspace, supplementary controls are needed to determine whose actions are whose. Never attribute all activity inside a terminal multiplexer solely to whoever started it first.

### 10.3 Target host administrative privileges

Users with high privileges can swap shells, alter binaries, stop agents, alter audit configs, or tamper with clocks if granted sufficient rights. Endpoint recorders must be evaluated for tampering risk under the exact privileges the session holds.

Shipping evidence off target hosts early and separating delete permissions reduces certain risks. It does not prove source data was never altered prior to shipping. Disclose limitations rather than making absolute claims.

### 10.4 Tunnels and other tool access

A tunnel can carry other protocols while the terminal displays none of that activity. Where forwarding is allowed, restrict and monitor per purpose; do not treat tunnel contents as covered by terminal recording.

Likewise, an SSH command can invoke administrative APIs, trigger pipelines, or dispatch work to orchestrators. Recordings may show the request being issued, while execution outcome evidence must come from the executing system.

## 11. Illustrative policy for an administration group

The YAML snippet below states control intent for discussion with implementation teams. It is neither OpenSSH configuration nor product syntax:

```yaml
policy_id: example-production-ssh-admin
scope:
  asset_group: production-linux
  access_purpose: approved-administration
identity:
  individual_actor_required: true
  approved_grant_required: true
recording:
  required: true
  declared_channels:
    - interactive-shell-with-pty
  mode: terminal-output
  other_channels: deny-unless-separately-approved-and-observed
  direct_access: require-equivalent-control-or-approved-exception
failure_handling:
  before_session: deny-if-recording-not-ready
  during_session: apply-tested-buffer-and-termination-policy
evidence:
  access: approved-case-scoped-review
  retention: reference-to-organizational-retention-policy
  export: audited-with-manifest
exceptions:
  break_glass: separate-time-limited-workflow
```

During implementation, map each intent to concrete gateway, server, network, and evidence store capabilities. A YAML field like `direct_access` creates no network control; it records a requirement to implement and test.

If tasks genuinely require SFTP or non-PTY commands, extend the design to support and audit those exact activity types. Never force every task into a terminal solely to report having a video.

## 12. Lab exercise

### 12.1 Preparation

Use a lab target host, test identity, synthetic data, and an authorized session recording system. Create a simulated change request, a short-lived grant, limited admin privileges, and a recording store separate from the operating account. Never bring production credentials or data into the lab.

Document supported scope beforehand: channel types, input/output mode, resources, privileges, finalization method, and error handling. Correct outcomes are judged against declared scope, not whether playback merely “looks complete”.

### 12.2 Testing a normal session

1. Obtain access under the lab grant and record the reference ID.
2. Open a session along the managed path; confirm recording banner if policy requires one.
3. Run harmless observation commands such as `id`, `hostname`, and `date`.
4. Inside an authorized lab directory, create or edit a secret-free text file using prepared tools.
5. Use an interactive program, resize the terminal, then exit normally.
6. Wait for the recording to finalize; verify actor, asset, grant, timing, channel, and completion status.
7. Play back via the designated viewer, compare with target host audits, and check recording access audit trails.

Expected outcome: locate the session by grant or actor, view the in-scope stream, explain the lab file edit, and verify the matching manifest. Do not check merely for a file larger than 0 bytes.

### 12.3 Scope and failure test matrix

| Test | Verification question | Acceptance criteria |
| --- | --- | --- |
| Two users sharing one target account | Can individual actors be distinguished? | Each session reliably maps to identity and grant |
| Non-PTY command | Is it within recorded scope? | Properly recorded, blocked, or governed by clear exception and separate audit |
| SFTP and permitted transfer paths | Is it mistaken for terminal recording? | Appropriate controls and events match supported path |
| Direct connection to target | Does it bypass controls? | Blocked or passes through declared equivalent control |
| Storage connection loss | How do buffer, alerts, and finalization behave? | Matches policy; never falsely marks complete |
| Recorder or related process stops | Where does data loss begin? | Failure detected, policy action taken, gaps clearly recorded |
| Session drops due to network | Does recording finalize properly? | Accurate end reason and complete/partial state |
| Grant expires or is revoked | How do new rights and live sessions change? | Matches published design and leaves audit trail |
| Unauthorized reader | Can they download or replay? | Access denied and logged per policy |
| Chunk copy modified in test area | Does integrity check detect it? | Verification tool detects mismatch against trusted manifest |
| Copy missing last chunk | Is it mistaken for complete? | Reports missing or partial, never silently plays as complete |
| Data contains test escape sequences | Does viewer handle safely? | Causes no effects beyond permitted viewing functions |

Conduct corruption tests strictly on lab copies; never modify managed originals. Tests stopping the recorder or simulating full buffers must be bounded to test environments with recovery plans and authorization.

### 12.4 Lab handover record

Records should contain tested scope, relevant component versions, test grant, session ID, manifest, integrity check outcomes, and unsupported cases. Use synthetic data only and exclude secrets from screenshots or handover documentation.

Conclusions should be specific: “Interactive PTY shell sessions through the lab gateway were output-recorded and finalized completely; SFTP was rejected per test policy”. Concluding “All SSH is fully recorded” overreaches evidence unless every access path in that scope was tested.

## 13. Investigation scenario: playback does not tell the whole story

An engineer uses a 20-minute grant to troubleshoot `payment-lab-03`. Playback shows them checking the service, reading a log file, and exiting. Later, investigators find a configuration modified outside the timeframe shown in the recording.

You cannot immediately conclude the recording was tampered with or that the engineer was uninvolved. Hypotheses to examine include a background process continuing to run, a direct session bypassing the gateway, a task triggered on another system, clock skew, and changes made by someone else.

Appropriate analysis workflow:

1. Confirm exact asset, actor, grant, and session ID; verify identity mapping sources.
2. Check finalization status, gaps, and manifest verification capability.
3. Determine whether the recording is output-only or input/output, which channels are supported, and whether alternative paths exist.
4. Reconcile authentication logs, execution events, config changes, and events on downstream called systems.
5. Build a timeline accounting for clock skew and distinguishing command dispatch time from completion time.
6. Clearly separate confirmed evidence, inferences, and unanswered questions.

If a background process started during the session is discovered, reconcile process evidence with actual changes. A command line shown in the terminal is only one piece of the link, not standalone proof of the entire impact chain.

## 14. Operational metrics and acceptance criteria

### 14.1 Metrics must use the right denominator

Recording rate should not be computed solely over sessions that passed through the recorder. The denominator must reflect access events subject to mandatory recording policy, reconciled against appropriate target or authorization event sources.

Useful metrics include ratio of sessions finalized complete within declared scope, count of partial sessions, gap counts, storage ingestion latency, un-uploaded chunk age, buffer utilization, finalization failures, sessions missing grants, and unauthorized recording access attempts.

A 100% recording rate inside the gateway does not prove 100% of privileged access went through the gateway. Monitor connections outside managed routes as well and account for valid exceptions.

### 14.2 Verifiable acceptance criteria

An operationally ready system must demonstrate at least the following within approved scope:

- Each managed session links to actor, grant, resource, and target account.
- Supported channels produce corresponding recording or audit data; out-of-scope channels follow policy.
- Complete, partial, and error states accurately reflect executed tests.
- Buffer and failure handling policies are tested, alerting responsible teams.
- Resource users do not automatically hold rights to alter or delete their own evidence.
- Viewing, exporting, redacting, and applying exceptions have audit trails and access controls.
- Recordings remain retained, decryptable, integrity-verifiable, and playable for the policy-required duration.
- Observation limits, alternative access paths, and break-glass post-review procedures are documented.

Recovery and playback tests must include previously stored recordings, not just newly created sessions. Retained data lacking keys, codecs, metadata, or compatible viewers may no longer serve investigative purposes.

## 15. Common mistakes

| Mistake | Why it is insufficient | Correction |
| --- | --- | --- |
| Using shell history as primary evidence | Can be incomplete, altered, and fails to reflect full interaction | Combine recording with purpose-appropriate trusted audits |
| Having a bastion means SSH is recorded | Forwarding does not decrypt inner connections | Verify observation points and actual recorder capabilities |
| Having PTY recording means SFTP and tunnels are recorded | Those are different activities or channels | Control and test separately |
| Using only target account for attribution | Shared accounts do not identify individuals | Link actor, auth, and grant from trusted sources |
| Seeing no password on screen means no secrets captured | Input recorders or other output can still capture secrets | Minimize data at source and protect recording stores |
| Hashing alone prevents tampering | Privileged actors can alter both data and reference values | Protect manifests, keys, and storage rights per threat model |
| Dropping SSH ends all actions | Background processes or external jobs can keep running | Check target state and revoke appropriate privileges |
| Playable session marked complete | May lack chunks, metadata, or tail data | Finalize and verify completeness within scope |
| Retaining all recordings indefinitely | Increases sensitive data exposure without replacing policy | Define retention limits, legal hold, and controlled expiration |
| Letting all admins download all recordings | Recordings may contain sensitive data beyond their duties | Grant case-, scope-, and time-bounded access |

## 16. Self-check questions

1. Why might a connection through a jump host produce no terminal content for playback?
2. Does an output-only recorder guarantee no secrets are captured? Give two ways secrets can still appear.
3. What data links individual users to a shared target account?
4. How must an allowed non-PTY session be tested differently from an interactive shell?
5. Why does a hash chain not automatically prove timestamps or recording truthfulness?
6. When storage disconnects yet buffers remain sufficient, what conditions and evidence are needed to continue sessions?
7. What can continue happening after PAM drops an SSH connection?
8. How should a playable recording missing its final manifest be evaluated?
9. Why is a 100% recording rate inside the gateway insufficient to prove privileged access coverage?
10. What class of input must recording viewers treat terminal output as?

### Suggested answers

1. A jump host may only forward encrypted SSH traffic; a recorder observing the right stream at an appropriate point is required.
2. No. Commands can print tokens or sensitive data to the screen; programs can also output configs containing credentials.
3. Authenticated actor, authentication events, grant or ticket, session/channel ID, and references to issued credentials or certificates per design.
4. Verify the system supports that exact channel, records needed data, and does not bypass policy without a PTY; if unsupported, enforce a documented policy response.
5. It binds contents to reference values within a trust model; it does not verify honest data origin or accurate clocks, and can be regenerated if the trust anchor is unprotected.
6. Requires durable buffer as specified, capacity/time limits, alerts, overflow handling, stored chunk records, and upload recovery confirmation.
7. Background processes, scheduled tasks, and work dispatched to other systems can continue; inspect and address at execution points.
8. Insufficient basis to declare complete; inspect finalization and mark finalizing or partial according to actual outcomes.
9. Direct sessions, uninventoried accounts, or other administrative paths may not appear in the gateway; reconcile against appropriate independent sources.
10. Untrusted input, capable of containing control characters and data affecting the renderer; requires a suitably controlled and isolated viewer.

## Conclusion

SSH session recording has value when data ties to identities and granted privileges, recording scope is clearly declared, recordings are protected, and missing-data states are reported honestly. In PAM, this design must go alongside least privilege, JIT/JEA, credential or SSH key management, access path control, and target-resource auditing.

A useful playback reveals events within the observable scope. A trustworthy evidence system must also explain who generated the data, where data could be altered, what parts are missing, who accessed it, and why investigative conclusions fit the evidence actually available.
