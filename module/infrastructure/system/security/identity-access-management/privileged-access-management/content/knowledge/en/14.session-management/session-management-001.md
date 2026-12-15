# Privileged session broker

## 1. What problem does a session broker solve?

In Privileged Access Management (PAM), a person may need administrative access to a server or database for a short period to handle a specific task. Simply handing out a password makes it difficult for the system to ensure the credential is used on the right resource, for the right purpose, and through a monitored path.

A **privileged session broker** is the component that receives an authenticated access request, coordinates the authorization decision, and orchestrates establishing a privileged session on the target resource. Depending on the architecture, the broker may sit directly in the session traffic path or coordinate a proxy, gateway, or agent to do so.

For example, an engineer needs to restart a service on a production server. The broker does not merely hand out an SSH address. It must bind the request to an individual identity, resource, target account, permission profile, duration, and conditions such as approval, MFA, or session recording; then it opens the session only through a component capable of enforcing those conditions.

Within the scope of PAM for administrative accounts, service accounts, and sensitive infrastructure, a session broker helps to:

- Separate the requester's identity from the privileged account used at the target.
- Orchestrate connections without disclosing the target credential to the user when the model supports it.
- Apply least privilege, temporary JIT access, and appropriate JEA task profiles.
- Link approvals, decisions, session activity, and revocation outcomes.
- Reduce unmanaged direct access paths.

A broker does not automatically create these assurances merely by existing on a diagram. It must be clear where each constraint is verified and enforced, along with how to handle cases where that enforcement point is unavailable.

## 2. Distinguishing broker, proxy, gateway, and vault

Component names can vary across products. A useful way to distinguish them is by behavior, not by commercial name.

| Role | Primary responsibility | Limitations to understand |
|---|---|---|
| Policy engine | Decides whether to allow access, with what scope and conditions | Cannot close a session or restrict commands on its own without an enforcement point |
| Session broker | Coordinates requests, selects connection paths, links grants and session lifecycle | May not sit in the forwarding path of every byte |
| Session proxy | Intermediary that processes/relays sessions and applies protocol-level controls | Visibility, filtering, and recording capabilities depend on the protocol model |
| Gateway | Provides an entry point or connectivity path to a resource zone | Does not inherently provide credential substitution or capture every operation |
| Vault / credential service | Protects and manages credential usage/issuance | Does not inherently know all session activity once a credential has been used |
| Agent / endpoint control | Enforces permissions or profiles on the target system | Effective only within the scope where it is deployed and protected |

A single service may combine multiple roles. For example, a broker running in the same process as a proxy can both orchestrate and relay SSH. Conversely, a broker that only issues connection initialization data needs to coordinate with another enforcement point to terminate sessions or record activity.

### Three common logical deployment models

| Model | What does the broker do? | Where is in-session enforcement performed? |
|---|---|---|
| Connection orchestration | Selects target and grants session startup capability | Proxy, agent, or the target system itself; the broker cannot observe all content on its own |
| Combined broker and proxy | Verifies permissions, establishes, and relays the session | The intermediary component, combined with permissions at the target |
| Orchestration with agent | Grants permissions/leases and instructs the agent to open or control activity | Agent/endpoint alongside target system mechanisms |

If traffic is forwarded intact and encrypted content is not processed by the intermediary component, that component cannot be assumed to read, filter, or record session content. The architecture must define whether it observes metadata or full content, and which requirements that satisfies.

## 3. Reference architecture and trust boundaries

```mermaid
flowchart LR
    U[User / client] -->|Identity and request| B[Session broker]
    B --> P[Policy and approvals]
    P -->|Scoped decision| B
    B -->|Session orchestration| X[Session proxy / enforcement point]
    X -->|Uses permitted credential| V[Vault]
    X -->|Controlled connection| T[Target resource]
    E[Inventory and trust config] --> B
    B --> A[Decision and lifecycle evidence]
    X --> R[Session evidence]
    T --> A
```

This is a logical diagram. A client may connect directly to the proxy after being granted session startup authorization by the broker; the broker does not necessarily relay client traffic in that model.

Trust boundaries that must be protected include:

- **Client → broker:** authenticate identity, check requester permissions, and do not trust self-asserted resources/accounts outside the inventory.
- **Broker → policy:** pass requests from a trusted source, and receive decisions with the right version and scope.
- **Broker → proxy/agent:** authenticate services, protect integrity, and bind grants to the right enforcement point.
- **Proxy/broker → vault:** permit using only the credential for the granted account, without broad read access to the entire vault for integration convenience.
- **Enforcement point → target:** select the right target and verify target identity per protocol before using credentials.
- **Components → evidence:** protect content, integrity, read permissions, and durable storage state.

The broker is a sensitive component because it can lead to privileged activity. Service identity, configuration, plugins, deployment pipelines, and runtime must all be protected; an API that disallows reading secrets is insufficient if someone can replace the code of the component that handles secrets.

## 4. Two identities in one session

A session typically involves at least two identities that must be linked:

1. **Initiating identity:** the authenticated user or workload authorized to request the session.
2. **Target identity:** the account, role, or credential used to perform work on the resource.

For example, `user:linh` requests to use `account:payments-operator` on `server:payments-prod-02`. The broker must persist this linkage alongside the decision, approval, and actual session.

If multiple users share a single target account, target logs may show only the shared account. The PAM evidence chain helps map the initiator to the session, but one should not claim the target system inherently knows the individual identity if the protocol does not transmit or map that information.

Users do not inherently need to view the password or private key of the target account. The broker/proxy can use the credential on their behalf where the model supports it. However, if the credential is delivered to a local launcher or client, endpoint risk must be properly assessed; auto-filling a password does not mean the secret never reached the user's machine.

### Do not turn the broker into an arbitrary access path

A broker should not accept an arbitrary hostname, URL, account, and secret ID sent by a client and connect on its behalf. Those values must be mapped from a governed inventory and checked against granted permissions.

An encrypted connection to the wrong host is still the wrong target. Certificate verification, host identity checks, or equivalent mechanisms must match the protocol and trust configuration; do not skip them simply because the resource is on an internal network.

## 5. Session requests and authorization decisions

A request should clearly express the subject, resource, action, profile, and duration. Fields like justification or ticket do not grant permission by themselves; they are inputs that must be verified.

Illustrative request example:

```json
{
  "request_id": "req-406",
  "resource_id": "server:payments-prod-02",
  "account_id": "account:payments-operator",
  "protocol": "ssh",
  "action": "session.start",
  "profile_id": "service-restart",
  "requested_duration_seconds": 900,
  "change_reference": "change:406",
  "purpose": "Restart service per approved change"
}
```

The initiating identity must be determined by the broker from a trusted authentication context, not solely from a username field in the body. Resources, accounts, and profiles must also be resolved via authoritative identifiers.

Policy may evaluate groups/roles, identity state, MFA, device posture, risk, ticket, approver, change window, and enforcement capability. Missing or stale attributes must have explicit behavior; do not treat unknown risk as low or an unverifiable ticket as approved.

The outcome may be deny, pending fulfillment of conditions, or allow within a defined scope. A pending-approval state must not use credentials, grant special permissions for the user to consume, or open a session.

Once conditions such as MFA/approval are fulfilled, the request must be re-evaluated before activation. During the wait, the account, ticket, device, or resource may have changed.

## 6. Grants, leases, and session startup data

The broker needs a clear contract with the enforcement point. A standalone `ALLOW` flag is not enough to determine who may connect where and which limits must apply.

| Contract attribute | Purpose |
|---|---|
| Request/grant ID | Links decisions and operations, supports duplicate processing detection |
| Subject | Binds authorization to an authorized identity/authenticated session |
| Resource, account, protocol, action | Constrains target and usage |
| Permission profile | Maps to actual JEA mechanism or role |
| Audience / enforcement point | Restricts where the decision may be received and used |
| Activation deadline | Cutoff to use the decision to start a session |
| Access expiration | Cutoff for usage rights within the granted scope |
| Mandatory obligations | Session recording, feature restrictions, termination or re-evaluation conditions |
| Policy version | Explains and traces the decision |

Illustrative response for the enforcement point:

```json
{
  "grant_id": "grant-406",
  "request_id": "req-406",
  "subject_id": "user:linh",
  "resource_id": "server:payments-prod-02",
  "account_id": "account:payments-operator",
  "profile_id": "service-restart",
  "audience": "proxy:prod-a",
  "activate_before": "2026-11-26T04:01:00Z",
  "access_expires_at": "2026-11-26T04:15:00Z",
  "policy_version": "pam-sessions-v9",
  "obligations": {
    "record_session": true,
    "credential_export": false,
    "file_transfer": false
  }
}
```

This is conceptual data, not a product schema or self-authenticating proof. Decisions must be protected by a protocol with authentication/integrity, and the enforcement point must verify source, scope, expiration, revocation status, and anti-replay protection.

A Grant ID does not prevent reuse on its own. If a grant allows only a single session start, activation state or an equivalent mechanism is needed so two concurrent requests do not both create sessions outside policy. Retries of the same operation must have clear semantics and not become a way to open extra sessions.

Startup data received by a client to start a session may contain a token or short-lived access capability. Even though it is not the target credential, it remains sensitive and must be kept out of URLs, logs, history, configuration files, or error responses.

The activation deadline differs from access expiration. Activating near the end of an approved window must not extend access duration by the full amount. Actual duration must stay within all applicable limits of policy, approval, and identity/credential.

## 7. Establishing sessions with enforcement gates

A setup flow may include:

1. Broker receives a request from an authenticated identity and normalizes objects.
2. Policy checks conditions, completes approval/MFA if needed, and re-evaluates.
3. Broker selects a proxy/agent matching the right zone, protocol, and required capabilities.
4. Enforcement point verifies the grant, subject, audience, usage state, and expiration.
5. If JIT is required, the orchestrator provisions temporary rights and verifies they can be revoked; the JEA profile is applied at the actual enforcement point.
6. Recorder or evidence mechanism is prepared as required before activities must be captured.
7. Enforcement point verifies the target, uses the permitted credential, and opens the connection.
8. System links session ID with grant, subject, resource, account, and evidence; marks the session active only after required gates have been satisfied.

If a mandatory obligation is unsupported, the corresponding flow must be blocked or another capable enforcement point selected. Do not skip session recording or profiles merely because the proxy received an allow decision.

Failures after provisioning steps can leave behind JIT privileges, partial connections, or account locks/holds. Cleanup and reconciliation are required; if the outcome is unknown, keep an unverified state rather than reporting rollback succeeded.

## 8. Session lifecycle and time policies

A broker must manage session lifecycle more granularly than just two values, "running" and "closed". State names may differ across platforms; the model below is used to analyze responsibilities.

| Logical state | Meaning |
|---|---|
| Pending conditions | Request lacks required approvals/authentication; privileges cannot yet be used |
| Granted, unactivated | Valid grant exists but session has not opened, bounded by activation deadline |
| Preparing | Provisioning temporary rights, selecting enforcement point, preparing capture and connection |
| Active | Session is open and mandatory controls are applied |
| Disconnected / awaiting reconnect | Client or transport interrupted; state at target may still exist |
| Terminating | Closure and privilege cleanup requested, awaiting outcome |
| Confirmed terminated | Termination conditions within scope have been verified |
| Unverified | Error/timeout left insufficient evidence of session or privilege state |

### Timers to distinguish

- **Approval wait limit:** once expired, the request cannot continue using an out-of-date approval.
- **Grant activation deadline:** prevents using an old decision to start a session late.
- **Absolute lifetime:** bounds privileges even if the user remains continuously active.
- **Idle timeout:** bounds inactivity as defined by the protocol and product.
- **Re-evaluation/lease interval:** bounds continued use of a decision when condition confirmation is required.

For example, a learning scenario may allow a 15-minute maximum session and a separate inactivity limit. Numbers are illustrative only; they must be chosen based on task, sensitivity, and enforcement capability, not treated as universal defaults.

Keepalives or background traffic do not necessarily constitute user activity. A long-running command may also produce no keystrokes for some period. Idle must be defined appropriately to avoid both keeping sessions alive indefinitely and prematurely interrupting legitimate tasks.

An extension request is a new authorization decision or a policy re-evaluation step, not just editing a timer in the UI. Current conditions, scope, and approval authority must be checked; re-authentication alone does not extend an approved access window.

### Reconnect

Losing a browser tab or dropping network connectivity does not mean the session on the target has logged out. The broker must specify whether reconnect is allowed, for how long, under which identity, and what conditions must be re-evaluated.

Reconnecting must bind the right person to the right session and remaining duration, not create a new privileged session outside policy. Knowing a session ID or path must not be sufficient for someone else to hijack a session.

## 9. Least privilege, JIT/JEA, and feature controls

The broker must orchestrate the exact privileges the task needs, rather than opening a root shell or full-privilege administrative desktop by default. A profile listed in a request has value only when enforced at the proxy, endpoint, or target resource.

| Need | Direction of privilege restriction | Points to verify |
|---|---|---|
| View service status | Read-only profile | No commands or tools allowing config changes or escaping to a stronger shell |
| Restart a specific service | JEA or target permissions limited to the assigned task | Do not grant system-wide admin privileges just to perform one task |
| Maintenance requiring temporary elevation | JIT with appropriate scope, duration, and approval | Privileges expire and old sessions/tokens are handled per design |
| Data access via admin tools | Required data and functional roles | Proxy does not replace database or application permissions |

Command string filtering may be insufficient if permitted tools can execute code, open a shell, read sensitive files, or alter authentication settings. Capabilities of the entire allowed toolset must be evaluated, not just command names.

Features such as file transfer, clipboard, port forwarding, tunneling, or drive mounting can create alternative data or access channels. The broker must coordinate policy and corresponding enforcement points; do not assume disabling a UI button blocks every protocol channel.

If the target account is allowed to create users, add keys, or change policies, a user can establish an access path no longer dependent on the original session. Keeping the original credential out of sight does not prevent this. Least privilege, change control, and reconciliation matching sensitivity are required.

### Humans and workloads

Session brokers primarily serve interactive administrative access, though automation integrations may exist depending on platform capabilities. For workloads, verified machine identity and task-scoped permissions are needed; do not impose interactive MFA flows on every run simply because interactive users require MFA.

Nor is it necessary to force every background task into a screen-recorded RDP/SSH session. A broker API mechanism, short-lived credentials, or appropriate target permissions may be needed, along with evidence identifying the workload and corresponding actions.

## 10. Monitoring and session evidence

**Recording**, **live observation**, and **intervention** must be distinguished. A stored recording for later playback does not mean the system blocks actions in real time. Nor does a session viewer inherently have permission to send input or terminate the session.

| Capability | Questions to verify |
|---|---|
| Session metadata | Are initiator, target account, resource, duration, and status known? |
| Content recording | What is recorded: video, terminal, protocol actions, or events? Are there gaps? |
| Live observation | Who may view, is viewing audited, and is content restricted? |
| Intervention | Who may lock input, require re-authentication, or terminate? Which point actually enforces it? |
| Lookup | Can the recording be linked to request, grant, approval, and policy? |

Not every terminal recording should be called a complete command list, nor every video a semantic audit of actions. Analytical capability depends on tools, protocols, applications, and other channels within the session.

Recordings may contain sensitive data viewed by the user on the resource. Hiding the login password does not make the rest of the session content non-sensitive. Viewer access control, integrity protection, download permissions, and appropriate retention periods are required.

Do not put passwords, private keys, or full tokens into decision logs, diagnostics, or session startup data. If authentication is automated, verify credentials are not inadvertently captured into video, terminal logs, or support bundles.

### Linking evidence

A session record should link appropriate identifiers: subject, request ID, approval ID, grant/lease ID, session ID, enforcement point, target resource/account, policy version, and recording reference. Event occurrence timestamps must be distinguished from when the central store ingested the event.

Control plane evidence shows what decision was made; enforcement point and target evidence help determine what occurred. Integrity of stored logs does not by itself prove a compromised component emitted every event, so cross-referencing multiple sources may be needed.

## 11. Session termination, revocation, and target impact

Session termination is a sequence of actions requiring verification. It may be triggered by user check-in, expiration, idle timeout, high risk, canceled ticket, or an authorized requester.

A sample flow:

```text
Receive termination or revocation event
    -> Block start/reconnect outside permitted scope
    -> Issue command to appropriate proxy/agent/target
    -> Close access path and handle target session per policy
    -> Remove JIT rights, invalidate tokens, or handle credentials if needed
    -> Finalize evidence, reconcile state
    -> Confirm termination or record unverified parts for remediation
```

What is being confirmed must be explicitly stated:

| Action or event | What cannot be automatically inferred |
|---|---|
| User closes tab | Target session, permissions, and processes have ended |
| TCP to proxy is closed | All sessions or tasks on the target have stopped |
| RDP is disconnected | User has logged off and all processes have terminated |
| SSH is dropped | Detached processes or started tasks have stopped |
| JIT role/group is removed | Tokens/sessions that previously received rights immediately lose all privileges |
| Password is rotated | All old connections and tokens are invalidated |

Closing a connection does not undo business impact. A command that modified data or a submitted job may continue or have already completed. If canceling/reverting a task is needed, that is an application or target-system operation requiring appropriate permissions and procedures.

Post-session rotation must follow account policy and dependencies. A service account with other consumers cannot have its password rotated arbitrarily after every session without accounting for how consumers are updated.

If the enforcement point does not respond, the state must remain revoking/unverified per the system model. A sent message is not proof that privileges have stopped. Reconciliation and alerting for remaining privileges are required.

## 12. Dependency failures and availability

The broker sits on the authorization path, while the proxy may sit on the access path. Failure behavior of both layers must be specified separately for new requests and active sessions.

| Scenario | Behavior to define |
|---|---|
| Policy cannot be evaluated | Do not turn an error into permission to open a session |
| Vault unavailable | Do not open connections requiring unretrieved credentials; use cache only if allowed and still valid |
| Recorder fails before session start | Block if session recording is a mandatory obligation |
| Recorder lost while active | Block, pause, or terminate per policy/capability; do not silently drop recording requirement |
| Cannot ship evidence centrally | Bound and protect durable buffering if permitted; handle when full/expired |
| Control plane lost mid-session | Apply defined lease/continuation deadline; do not extend indefinitely |
| Proxy fails or restarts | Record interruption, determine target state, and clean up remaining privileges |
| Termination command times out | Keep unverified outcome, retry/reconcile under safe semantics |

"Fail closed" must be interpreted by stage: blocking new authorizations does not automatically dictate immediately killing all existing sessions. Designs need approved rules for active sessions based on sensitivity and operational impact.

When the data plane loses connectivity to the control plane, it can verify local expirations or data but cannot inherently know all new suspension/revocation events. Short leases and event/reconciliation mechanisms can bound delay; instant revocation should not be claimed when the communication path is down.

### HA does not mean seamless session migration

Multiple brokers can help handle new requests when a node fails. However, SSH/RDP sessions or state on a proxy may not migrate to another node if the platform does not support it. Assurances must be distinguished for new requests, held permissions, active sessions, and unshipped recording data.

During upgrades or policy rollout, older enforcement points might not understand new obligations. A version/capability contract is required to block unsupported mandatory obligations rather than ignoring them to let the connection proceed.

Emergency access paths must be designed beforehand with scope, identity, evidence, and reconciliation. Broker failure is not a reason to open a full-privilege direct path for everyone allowed to submit requests.

## 13. Illustrative scenario

Engineer Linh needs to restart the production payments service. They are permitted to request the `service-restart` profile, have an independently approved ticket with matching scope, and meet device conditions. In this learning example, access is capped at 15 minutes and session recording is mandatory.

### Setup

The broker identifies Linh from their individual authenticated session, resolves the target resource and account from the inventory, and calls policy. Once conditions pass, the broker selects a production proxy capable of session recording and enforcing the profile. The proxy verifies the grant, prepares evidence, verifies the target, and uses the credential from the vault without returning the target secret to Linh.

A request changing the resource ID to another server is rejected. A call to read the password using Linh's identity is also disallowed simply because they have session-start permission. The profile is enforced at the appropriate point rather than opening a broad admin shell and merely logging the justification in metadata.

### Interruption

Linh's browser connection drops for a few minutes. The broker does not report the session as ended solely from the client disappearing. The enforcement point determines target state and applies reconnect rules per policy.

If Linh returns within the permitted window, the system authenticates and checks continuation permissions per design, reattaching to the right session and granting only the remaining duration. If the grant/lease has expired or been revoked, reopening must not be allowed merely because the session ID is known.

### Termination

At expiration, the proxy closes the access path; the orchestrator removes temporary privileges and checks the outcome. If the service already received the restart command, closing the session does not undo the restart. The final record links the approver, policy, grant, session ID, resource, and revocation result.

If the endpoint has not confirmed privilege removal, the broker keeps that item open and alerts operators. Reporting "proxy connection closed, target privilege revocation unverified" reflects reality more clearly than a catch-all "session ended" label.

## 14. Design testing and common mistakes

The scenarios below serve for planning verification within authorized scope; there is no need to open production admin sessions to test every branch.

| Scenario | Expected result |
|---|---|
| Valid request, conditions met | Opens right session, right target, and enforces all mandatory obligations |
| Request pending approval | Does not open session or allow advance use of special privileges |
| Modifying account/resource/profile in request | Grant cannot be used for a different scope |
| Another person uses session ID/startup token | Cannot hijack access outside identity and protocol bindings |
| Reusing single-use grant or concurrent activation | Does not create extra sessions violating policy |
| Target fails trusted identity check | Credential is not used with that target |
| Proxy lacks required recording/profile support | Does not silently drop obligations |
| Client disconnects and returns | Applies reconnect rules and remaining duration properly |
| Mid-session revocation | Enforcement point handles it; outcome confirmed or flagged unverified |
| Proxy restarts or recorder fails | Explicit degraded behavior and reconciliation of remaining state |
| JIT privilege expires | Actual session/token/privilege handled per policy, not just portal state change |

Common mistakes:

| Mistake | Consequence | Remediation |
|---|---|---|
| Treating every broker as a full-content proxy | False expectations about recording and action blocking | Clarify where the broker sits and what the enforcement point observes |
| Only hiding passwords in the UI | Credentials may still reach the client | Inspect data flows, APIs, launchers, and logs |
| Granting a broad shell for a narrow task | Users can exceed purpose or create new access paths | Enforced JEA/target roles and review tool capabilities |
| Trusting self-asserted resources/accounts | Broker becomes an out-of-scope access path | Authoritative inventory and tightly bound grants |
| Treating tab closure as session end | Target session/privileges remain alive | Track multi-layer states, confirm closure within scope |
| Storing video without linking grants/identities | Difficult attribution and authorization explanation | Correlate IDs and decision–enforcement evidence |
| Treating sent revocation commands as success | Missed residual privileges | Confirm enforcement point, reconcile, and alert on incomplete items |
| Assuming adding nodes gives HA for all sessions | Active sessions still drop or lose evidence | State exact assurances for new requests, session state, and buffers |

To self-verify a design, answer:

1. Which steps does the broker orchestrate, and which point actually enforces each constraint?
2. Does the target credential pass through a user-controlled client or launcher?
3. What prevents a grant from being used by the wrong person, on the wrong resource, past expiration, or more times than allowed?
4. If the proxy cannot read encrypted content, what can the system still record/control?
5. When a client disconnects, how do the target session, processes, and JIT rights persist?
6. Under high risk, how long until the enforcement point confirms privileges are actually blocked?
7. From a session on a resource, can you trace back to the initiator, approval, and policy?
8. If the broker, recorder, or control plane fails, what is the behavior for new requests and existing sessions?

A privileged session broker delivers value when it connects authorization decisions to a concrete execution path and a verifiable session lifecycle. Clear identities, narrow scope, protected credentials, enforced session bounds, and evidence of termination outcomes form the foundation for managing privileged access in operations and incident response.
