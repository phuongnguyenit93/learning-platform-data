# Endpoint admin session

## 1. What is an administrative session on an endpoint?

An **endpoint admin session** is an accountable period of administrative activity on a workstation or server within Endpoint PAM scope. The session binds the operator to the target device, business purpose, granted privileges, permitted duration, and evidence of actions performed.

For example, a technician needs to repair a service on a finance workstation. The actual requirement is not "make this person a local administrator," but:

> Allow an identified technician to repair the exact service on the exact machine within an approved time window; record privilege issuance, observable actions, and revocation outcomes.

A session can be a locally elevated process, a remote support tool, a terminal connection, or a desktop session for maintenance. Control and visibility capabilities depend on the operating system, endpoint agent, connection path, and deployed product. Not every system has an identical "admin session" object or supports every control in this lesson.

In the Privileged Access Management module, an endpoint session is the junction connecting:

- **Least privilege:** restricting privileges by task, application, and device.
- **JIT/JEA:** granting privileges just in time and restricting actions when supported by the platform.
- **Vault and credential management:** using, protecting, and rotating administrative credentials.
- **Session monitoring:** tracking privileged activity at a published observability level.
- **Audit and incident response:** reconstructing who did what, where, and during which timeframe.

Do not interpret "having PAM" as "all admin activity is controlled." A tool may control agent-launched processes well while failing to control previously opened sessions or unintegrated administrative paths.

## 2. Learning objectives and scope

After this lesson, learners can:

1. Describe the endpoint admin session lifecycle from request to session closure.
2. Distinguish human operator identity, privileged account, logon session, and privilege-bearing process.
3. Choose a privilege grant scope matching a support task.
4. Explain why approval expiration does not guarantee all active privileges have vanished.
5. Identify evidence required to conclude a session is closed and privileges are revoked.
6. Handle disconnected agents, out-of-scope sessions, or missing records.

This lesson focuses on organizing and controlling sessions. Publisher, hash, ticket policies, or temporary token issuance are tools participating in this lifecycle, not substitutes for managing the entire session.

Examples use mock data and vendor-neutral models. YAML, JSON, and pseudocode blocks illustrate design; they are not configurations importable directly into a product.

## 3. Four layers to distinguish

Confusing account, session, and process often leads to false conclusions about revocation capability.

| Layer | Question to answer | Example |
| --- | --- | --- |
| Human identity | Who is accountable for the work? | Authenticated technician `tech-an` |
| Account or execution identity | Under which identity does the OS see the task run? | Separate admin account or managed elevation mechanism |
| Interactive session | Through which channel did they work, starting and ending when? | Remote support session with correlation ID |
| Process and effective privileges | Which process actually holds what privileges? | An installer or admin tool running elevated |

One person can have multiple sessions on the same device. One session can spawn multiple processes. Privileged processes can create child processes, modify configurations, or start services outliving the interactive window.

Therefore:

- Closing a window does not automatically prove all child tasks ended.
- Removing a user from a privileged group does not automatically prove existing tokens or processes lost privileges.
- Ending a network session does not automatically prove no persistent changes remain on the machine.
- MFA authentication at session start does not prove all subsequent actions align with intent.

### 3.1. Example of persisting effective privileges

Suppose a session is approved from 09:00 to 09:20. At 09:19, the operator opens an elevated shell. At 09:20, PAM blocks new elevation requests.

The remaining question is what happens to the running shell. The answer depends on enforcement mechanisms: the system may kill the process, close the session, require sign-out, or merely block subsequent grants. Do not assume approval expiration automatically alters privileges of all existing processes.

On Windows, a process's effective privileges relate to access tokens; membership changes do not mean already-issued tokens are replaced immediately. On Linux, disallowing subsequent `sudo` calls also does not turn an already-running root shell into a regular shell.

This is why session design must specify **grant duration** separately from **handling of already-used privileges**.

## 4. When is an administrative session needed?

Before granting a session, determine whether the task genuinely requires administrative privileges.

| Need | Appropriate handling |
| --- | --- |
| Reading routine diagnostic info | Use user privileges or a restricted collection channel |
| Restarting a permitted service | Prefer a tool or task scoped strictly to that service |
| Installing standardized software packages | Prefer a managed software distribution channel |
| Troubleshooting unknown root cause | May need interactive admin session with appropriate scope and monitoring |
| Major incident response | Use predefined emergency workflow with post-review |
| Repetitive maintenance across many machines | Consider controlled automation instead of opening many manual sessions |

The goal is not creating lots of recorded sessions. The goal is completing work with just enough privilege, shrinking privileged time, and retaining evidence.

For example, if an approved script only needs to gather logs of one app, granting a full admin desktop opens extra capabilities beyond need. Conversely, forcing a complex outage into an under-featured tool can push staff toward workarounds. Scope must be practical and risk-reviewed.

## 5. Control model for a session

A deployment typically has these components:

- **Requester:** describes task, device, and duration.
- **Approver or auto-policy:** decides based on task, role, and risk.
- **PAM service:** stores decisions, orchestrates grants, and receives events.
- **Endpoint agent or enforcement mechanism:** checks conditions, enforces policy, and sends telemetry.
- **Support channel or proxy:** binds access paths if applicable.
- **Evidence store:** retains events and recordings per data protection policies.

The endpoint agent does not necessarily provide remote-control tooling directly. If two separate products are used, correlate session IDs, identities, and timestamps between them.

```mermaid
sequenceDiagram
    participant U as Administrator
    participant P as PAM and approval
    participant E as Endpoint
    participant L as Evidence store
    U->>P: Request task, device, and duration
    P->>P: Verify identity, policy, and approval
    P->>E: Grant scoped privileges
    E-->>P: Confirm conditions and validity
    U->>E: Begin work
    E->>L: Available events and evidence
    P->>E: Request termination and revocation
    E-->>P: Handling outcomes for privileges, session, and processes
    P->>L: Reconcile and close record
```

The diagram shows the ideal flow; it does not guarantee every message always arrives. Design must cover endpoint network loss, agent errors, or unacknowledged revocation commands.

## 6. Defining scope before opening a session

A good request helps approvers understand upcoming privileges and completion criteria.

### 6.1. Minimum fields

| Information group | Content to record |
| --- | --- |
| Identity | Requester, actual operator, role |
| Device | Stable endpoint ID, business owner, environment |
| Purpose | Error or change to address, linked ticket |
| Privileges | Tools, accounts, services, or functions needed |
| Timing | Permitted start time, maximum duration, extension rules |
| Monitoring | Types of events captured, whether session recording applies |
| Closure | How to revoke, check processes, and confirm results |
| Exceptions | Who handles when endpoint is offline or task cannot stop yet |

Do not use machine display names as the sole key if names can change or collide. Identifiers must tie to a device management record the organization can reconcile.

### 6.2. Scoped request example

```yaml
# Illustrative request data, not a product policy.
request:
  id: PAM-REQ-0042
  operator: tech-an
  endpoint_id: ep-lab-017
  ticket: INC-LAB-238
  purpose: "Restore print service in lab environment"
  requested_start: "2026-11-27T09:00:00+07:00"
  max_duration_minutes: 20
  allowed_task: "Diagnose and restart approved service"
  access_mode: "Managed support session"
  closure:
    prevent_new_elevation: true
    handle_active_privileged_processes: "Per tested policy"
    verify_endpoint_response: true
```

Intent-describing fields must map to enforcement measures. Writing `allowed_task` in a record does not stop users from running another command. If the system cannot enforce task restrictions, the record must state actual granted privilege levels and compensating controls.

## 7. Session lifecycle: from request to closure

A clear state model avoids treating a UI click as proof of completion.

```text
REQUESTED -> APPROVED -> READY -> ACTIVE -> ENDING -> CLOSED
     |           |          |         |         |
     +-> DENIED  +-> EXPIRED +-> FAILED         +-> RECONCILIATION_REQUIRED
```

This is an illustrative model. Organizations may use different names, but must separate an accepted request, active privilege, active session, and verified revocation.

### 7.1. REQUESTED: recording the request

Store identity, work scope, and device. One ticket may contain multiple tasks, yet each session grant should have its own correlation ID to distinguish attempts, extensions, and handoffs.

### 7.2. APPROVED: authorization decision exists

Approval does not mean privileges are already granted. Decisions need expirations and conditions. If the device or work objective shifts significantly, the system must re-evaluate rather than mechanically reusing approvals.

For sensitive tasks, independent approvers or dual control may be needed. These requirements follow organizational policy; not every session needs the same approval tier.

### 7.3. READY: eligible to begin

Verify target endpoint, healthy agent, applied policy, and working evidence channels. If policy is merely queued, do not describe privileges as fully controlled on the machine yet.

### 7.4. ACTIVE: performing work

Route the operator into the right management channel. Record actual start time, used privileges, and observable events. Re-evaluate if signs of scope creep or device state changes appear.

### 7.5. ENDING: terminating

Prevent new privilege grants, handle sessions and processes per policy, and revoke temporary credentials or privileges requiring revocation. This can be a multi-step process, not a boolean toggle.

### 7.6. CLOSED: results reconciled

Mark closed only when mandatory conditions are confirmed or exceptions are recorded under an owned workflow. If revocation confirmation is missing, use a state reflecting needed reconciliation instead of stating safe conclusions without evidence.

## 8. Conditions to start a session

Decisions to open a session should check both human and device.

### 8.1. Identity and authentication

- Operators use personal identities for accountability.
- Apply strong authentication aligned to policy.
- If a shared privileged OS account is used, maintain reliable mapping from the operator to that account usage.
- Changing operators requires a handoff event or new session per workflow; never pass credentials via chat.

A support session where multiple technicians swap control while logging only the opener's name weakens accountability.

### 8.2. Device and access path

Check whether the device is in management scope, receiving policy, and in suitable state. If multiple access paths exist like console, RDP, SSH, or dedicated support tools, identify which paths sit inside session control scope.

Do not conclude "there is only one admin session" merely because one tool's console displays one session. Channels outside that tool may need separate data sources to inspect.

### 8.3. Timing and monitoring

Approval, issuance, and interactive open timestamps must be logged separately. For distributed systems, retain source event time, ingestion time, and clock-sync quality info.

Rules for screen recording, command capture, and sensitive data must be established before the session begins. If recording is mandatory and the recorder fails, apply the predefined handling branch.

## 9. Controls while the session is active

### 9.1. Restricting tools and actions

Prefer mechanisms able to restrict to the exact need: brokered tasks, specialized tools, or constrained elevated processes. Opening a general admin shell usually expands capabilities far beyond a single task.

When reviewing a tool, examine its ability to invoke other programs, load extensions, run scripts, or write to locations affecting privileged processes. A familiar app name does not guarantee safe scope.

### 9.2. Active duration and idle timeout

Distinguish:

- **Grant window:** period permitted to request or initiate privileged tasks.
- **Maximum session duration:** limit on total time of a session.
- **Idle time:** period without interactive activity per system criteria.
- **Grace period for closure:** interval allowing running tasks to finish safely.

A background process may keep running even when the user is idle. Idle criteria must make sense for the session type, not rely solely on whether a support window remains open.

### 9.3. Extensions

Extensions are evidenced decisions, not endless stretching. Record reason, added time, and approving person or policy. When scope changes, a new request may be required instead of extending the old session.

Expiration warnings help operators save work and avoid leaving tasks half-done. Warning levels and termination deferral capabilities must match operational risk.

### 9.4. Detecting out-of-scope activity

Signals to watch:

- Opening tools or resources outside the assignment.
- Creating accounts or auto-start mechanisms absent from the approved change.
- Accessing multiple endpoints when approved for only one device.
- Disabling or weakening logging components.
- Spawning privileged processes outliving expected durations.
- Network or config changes severing management channels.

A signal does not automatically prove malicious behavior. Responses may include requesting explanation, preserving evidence, restricting new privileges, or terminating the session per severity and workflow.

## 10. Evidence: what is observed and what is missing?

Do not use one word `"recording"` to describe all evidence types. Different data sources have different limitations.

| Source | Helps reveal | Limitations to disclose |
| --- | --- | --- |
| Approval events | Who permitted which privileges, when | Does not prove actual actions |
| Grant or revocation events | What PAM processed | Separate requests from endpoint confirmations |
| Logon and session logs | Execution identity, timing, entry channel | May miss task-level details |
| Process telemetry | Processes, creator, parent-child links if any | Quality depends on source and config |
| Command or terminal logs | Partial command-line activity | Does not cover all GUI actions or internal behavior |
| Video recording | Context of on-screen actions captured | Does not prove all background processes or system changes |
| Config change logs | Certain changes to resources | May require combining sources for attribution |

A recording with video but no reliable identity still resists attribution. Logs with identity yet missing the middle of a session still must be flagged incomplete.

### 10.1. Suggested correlation field set

```json
{
  "event_id": "evt-lab-0186",
  "event_type": "privileged_process_started",
  "session_id": "pam-session-lab-0042",
  "grant_id": "grant-lab-0081",
  "request_id": "PAM-REQ-0042",
  "ticket_id": "INC-LAB-238",
  "operator_id": "tech-an",
  "endpoint_id": "ep-lab-017",
  "execution_identity": "managed-admin-lab",
  "occurred_at": "2026-11-27T09:04:10+07:00",
  "received_at": "2026-11-27T09:04:12+07:00",
  "source": "endpoint-agent",
  "process_instance_id": "proc-instance-lab-112",
  "policy_revision": "lab-policy-r7"
}
```

Process instance identifiers should distinguish PID reuse; relying solely on PID can cause confusion when reconciling history.

### 10.2. Protecting collected data

Recordings can contain user data, internal paths, or sensitive info. Restrict viewers, log viewing or exports, set appropriate retention, and protect data in transit and at rest.

Do not capture entire clipboards, all keystrokes, or all secrets by default to boost auditability. Choose purposeful collection levels, apply masking where fitting, and state what goes unobserved.

Checksums can verify data hasn't changed against a trusted value, yet by themselves neither prove origin nor stop someone privileged from altering both data and checksum. Combine access controls with storage mechanisms meeting evidence-preservation needs.

## 11. Termination and revocation: the most under-assessed step

A closure process can include these layers:

1. Block opening new sessions or elevation requests from the temporary grant.
2. Revoke membership, entitlement, or credential leases per chosen mechanism.
3. Close interactive channels or require sign-out if needed.
4. Identify privileged processes belonging to the session and handle per policy.
5. Verify outcomes from the endpoint.
6. Reconcile changes, evidence, and remaining exceptions.

Exact order depends on the task. For example, killing a process updating system components can cause errors; designs need controlled termination steps and handling paths when tasks fail to finish within allowed time.

Do not extend indefinitely simply because "work is happening." If extra time is needed, use defined extension or exception mechanisms.

### 11.1. Verifiable closure criteria

| Condition | Example evidence |
| --- | --- |
| No new privileges openable from old grant | Denial result on new request or revoked grant status |
| Interactive session handled | Close or sign-out confirmation from control component |
| Related processes handled | Inspection results or handling actions with reference IDs |
| Temporary privileges removed on machine | Endpoint confirmation of applied changes |
| Evidence ingested | List of events or recordings, timeframe, and gaps |
| Changes have accountable owner | Outcome notes and linked ticket |
| Exceptions handled | Record with clear owner, deadline, and status |

Not every system auto-confirms every condition. When technical capability is lacking, cite substitute evidence and confidence level; do not let a `"CLOSED"` field make stronger claims than the data supports.

### 11.2. Revocation is not rollback

Revoking privileges prevents or reduces continued privileged operations. It does not automatically:

- Remove a created account.
- Delete an installed auto-start task or service.
- Revert altered configurations.
- Restore modified or copied data.
- Invalidate secrets exposed during the session.

Changes must be reconciled against the approved scope. If compromise is suspected, escalate to incident response; ending the session is only part of remediation.

### 11.3. Credentials already used

If the session used vault-issued credentials, determine whether credentials were ever revealed to the user or only injected by the system into the connection channel.

Even if secrets were hidden in the UI, do not assume all endpoint risk is gone. Rotate or invalidate according to credential type, lease mechanism, and policy. Do not mechanically rotate a shared service credential without assessing operational dependencies.

## 12. Offline endpoints and failure branches

### 12.1. Losing connection to central control

Separate two questions: can the endpoint still enforce local expirations and policies; and can central control still observe and issue new commands?

A design may use bounded local leases. When network drops, the agent continues enforcing received conditions. However, test this capability on actual deployments; never assume every agent behaves this way.

If a revocation command sits queued centrally, the accurate state is "requested, unconfirmed." Assign an accountable person to follow up until the endpoint reconnects or handles via an approved channel.

### 12.2. Agent stopped or untrusted

When someone with high privileges on the machine can affect the agent, treat missing data as an observation gap, not proof of inactivity.

Agent hardening, monitoring from independent sources, and handling suspected tampered devices belong in the overall design. Remaining control coverage must be explicitly stated.

### 12.3. Broken session recorder

If recording is mandatory, prevent starting or terminate the session when recording fails. If urgent work permits continuing, exceptions need justification, accountable owner, deadline, and substitute evidence sources.

Do not create a "complete recording" record from a file holding only the first few minutes. Reflect coverage duration and missing segments.

### 12.4. User closes the window

Disconnecting may merely transition the session to a disconnected state. Depending on technology, logon sessions and processes persist. Procedures must distinguish disconnect, logoff, and termination.

### 12.5. Partial revocation

Example: membership removed, yet an elevated shell keeps running and the endpoint ignores kill commands. This is partial revocation. Keep an action-needed status, restrict new privileges, and escalate per workflow; do not close as success simply because one step finished.

## 13. Practical scenario: supporting a workstation

### 13.1. Context

Machine `ep-lab-017` in the lab has a print service error. Regular users lack local admin. Technician `tech-an` needs to diagnose for at most 20 minutes.

Approved scope includes viewing service status, reading related logs, and performing the agreed recovery operation. Creating accounts, disabling protection tools, or accessing business data falls outside the assignment.

### 13.2. Preparation

Use a recoverable test machine. Define privilege revocation methods and fallback channels ahead of time if the agent disconnects. Do not practice privilege changes on production machines without proper workflows.

Create a session dossier listing requester, approver, device, validity, policy, and evidence sources. Pick tools scoped enough for the task. If a general admin session must be used, note actual privilege levels and apply matching monitoring.

### 13.3. Executing a normal session

1. Sign in with regular user identity.
2. Submit request linking ticket and device.
3. Complete approval and check endpoint conditions.
4. Start session through designated channel.
5. Perform approved tasks and record outcomes.
6. End early once work completes.
7. Reconcile preventing new privileges, closing session, handling active privileges, and collecting evidence.

The desired outcome is not just the service working again. The record must explain when privileges were granted, who used them, on which machine, and which closure criteria were verified.

### 13.4. Testing expiration and running processes

In the lab environment, prepare a benign administrative process permitted by policy. Keep it running past expiration and observe:

- Can new privileged tasks open?
- Does the existing process retain privileges?
- Does PAM receive an expiration event, or only change state centrally?
- Does closure enforcement execute on the endpoint?
- Does the outcome match policy descriptions?

If the process retains privileges, record that exact behavior and adjust closure design. Do not mark the test passed merely because the UI countdown hit zero.

### 13.5. Testing connectivity loss

Create a separate run to avoid mixing results. Simulate losing the management channel under safe recovery conditions.

Observe local policy enforcement, privilege duration, temporary event caching, and central status. When reconnecting, verify whether events backfill, whether duplicates appear, and whether occurrence time stays distinct from ingestion time.

### 13.6. Post-exercise submission

The dossier contains an actual lifecycle diagram, table of granted privileges, event timeline, revocation test outcomes, and a list of observed gaps. Do not insert passwords, tokens, or user data into the report.

A "non-compliant" result has value if it pinpoints which step lacks controls or evidence. The objective is understanding the deployment's real assurance level.

## 14. Sample reconciliation timeline

| Timestamp | Event | Interpretation |
| --- | --- | --- |
| 09:00 | Request approved for 20 minutes | Allow decision exists; does not prove privileges active yet |
| 09:01 | Endpoint confirms policy | Device received conditions to enforce |
| 09:03 | Interactive session starts | Observable activity window starts |
| 09:04 | Admin tool runs | Privileges used for identified process |
| 09:12 | Task finishes | Early closure can begin |
| 09:13 | PAM requests revocation | Revocation intent only |
| 09:13:02 | Endpoint confirms privilege handling | Execution evidence matching confirmation content |
| 09:14 | Reconcile logs and changes | Verify coverage, outcomes, and exceptions |
| 09:15 | Close record | Defined closure criteria met |

If the 09:13:02 event is missing, do not fill it in with the send timestamp. If evidence arrives late, keep both source time and receipt time to avoid reconstructing wrong sequences.

## 15. Common design mistakes

### 15.1. Granting local admin and calling it a controlled session

If you only add a user to a group without managing active privileges, entry paths, durations, or evidence, control strength remains limited.

State exact enforcement measures and unmanaged portions accurately. A workaround still needs an owner and a gap-remediation plan.

### 15.2. Conflating privilege expiration with activity termination

Expiration can block new grants without stopping existing processes. Fix by testing both aspects and defining closure conditions accordingly.

### 15.3. Using shared accounts without mapping operators

OS logs recording only a shared account cannot distinguish individual operators. Maintain reliable links to personal sessions and authentication events.

### 15.4. Relying entirely on video

Video aids investigation but does not automatically reveal every system change. Combine appropriate sources and flag missing sources.

### 15.5. Auto-closing when the endpoint goes silent

Silence can stem from network loss, agent errors, or tampering. Require a pending-reconciliation status and follow-up process; never infer `"revoked"`.

### 15.6. Indiscriminately killing all privileged processes

System processes may not belong to the session being handled. Require reliable correlation, impact checks, and fitting termination policies. Never use broad criteria like "all admin processes on machine" for all situations.

### 15.7. Forgetting persistent changes

A session can close properly while out-of-scope configurations remain on the machine. Reconcile session outcomes with tickets and change management.

## 16. Operational metrics and how to read them

Metrics should help detect issues, not incentivize closing sessions fast at any cost.

| Metric | Operational question |
| --- | --- |
| Time from request to active privilege | Does the workflow slow work and drive workarounds? |
| Actual privilege duration | Is there excess privileged time after tasks finish? |
| Extension rate | Are initial scopes or durations frequently unrealistic? |
| Confirmed revocation latency | How long from request until enforcement evidence arrives? |
| Unreconciled sessions count | Are backlogs forming due to offline endpoints or missing data? |
| Evidence coverage | Which session types frequently miss mandatory observation sources? |
| Exception path usage rate | Do standard workflows meet real support needs? |
| Incidents of leftover privileges | Does the revocation mechanism have gaps to address? |

When measuring duration, state start and end points. "Time from approval to expiration" differs from "time a privileged process actually existed."

Set thresholds by device type, task, and technical capability. Never use a single average to hide sessions with very long revocation times.

## 17. Session outcome record template

```yaml
# Illustrative report template, adapt to deployment.
session_review:
  session_id: pam-session-lab-0042
  endpoint_id: ep-lab-017
  operator_id: tech-an
  ticket_id: INC-LAB-238
  outcome: "Lab service functioning again"
  authorization:
    scope_matched: true
    extension_used: false
  closure:
    new_elevation_blocked: confirmed
    temporary_entitlement_removed: confirmed
    interactive_channel_closed: confirmed
    related_privileged_processes: checked_and_handled
    credential_follow_up: "Per credential mechanism used in lab"
  evidence:
    approval_event: present
    endpoint_events: present
    recording: "Per test policy"
    gaps: []
  changes:
    matched_ticket: true
    unexpected_persistence: "None detected within inspection scope"
  remaining_actions: []
  final_state: closed
```

`"confirmed"` values must point to traceable evidence in the real system. The phrase `"None detected within inspection scope"` also needs proper understanding: it does not claim every possibility outside that scope was disproven.

If actions remain undone, record owner and deadline. Final state must reflect organizational closure criteria, not merely the operator clicking an end button.

## 18. Key takeaways

A well-managed endpoint admin session has clear scope, accountable identity, granted privileges fitting the task, and verifiable closure criteria.

Manage both the authorization decision and everything created while privileges were active: logon sessions, processes, credentials, and device changes. Expiration, window disconnect, and membership revocation are distinct events.

Evidence must describe actual observability. When endpoints have not confirmed or data is missing, preserve states reflecting those gaps and keep reconciling. PAM's value lies in explaining and controlling privilege lifecycles on devices, from initial need until work and associated privileges are fully resolved.
