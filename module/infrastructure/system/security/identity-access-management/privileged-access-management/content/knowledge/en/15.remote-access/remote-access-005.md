# RDP Control in PAM

RDP control is the set of controls applied to remote desktop access via the Remote Desktop Protocol in a Privileged Access Management (PAM) architecture. The goal is to determine who can connect to which Windows machine, using which account and privileges, for how long, over which path, and with which data-exchange capabilities.

An RDP session does not transmit only screen graphics, keyboard, and mouse input. Depending on configuration, it can provide clipboard sharing, redirected drive access, printing, and other device channels. Someone with permissions on the target machine can also run tools, open network connections, or alter the system within permitted scope.

Therefore, RDP control must combine PAM policies, gateways, Windows configuration, and network controls. Session video recording aids detection and investigation, but does not automatically restrict all actions or prevent all data extraction paths.

## 1. Learning objectives

After this lesson, learners can:

- Separate control layers from the user to the gateway and target system.
- Preserve individual identity when a session uses a PAM-managed Windows account.
- Restrict logon rights, execution rights, and data redirection channels.
- Design JIT, session duration limits, monitoring, and disconnect handling.
- Identify required evidence and observation limits of graphical sessions.
- Build acceptance tests before opening privileged RDP access.

This lesson presents a design independent of any specific PAM product. Configuration names, proxy capabilities, authentication methods, and redirection feature sets must be verified against the actual product, OS, and connection path.

## 2. Separating access layers

```mermaid
flowchart LR
    USER[Administrator] --> IDP[Authentication and access conditions]
    IDP --> PAM[PAM request, approval, and policy]
    PAM --> GATE[RDP session gateway or proxy]
    VAULT[Vault or authorization service] --> GATE
    GATE --> WIN[Windows target]
    GATE --> RECORD[Audit and session recordings]
    WIN -. logon and privilege logs .-> AUDIT[Evidence store]
    RECORD --> AUDIT
```

The diagram shows logical relationships; components do not all have to sit on separate machines. Each boundary must be controlled:

| Layer | Control question |
| --- | --- |
| Identity | Has the initiator been appropriately authenticated? |
| PAM policy | Which targets, accounts, tasks, and time intervals is that person permitted? |
| Gateway | Does it connect to the right target, limit features, and preserve evidence? |
| Network | Are there direct paths or other intermediary paths bypassing PAM? |
| Windows target | Which logon rights and actual post-logon privileges does the account hold? |
| Data and devices | Which exchange channels are permitted, and in which direction? |
| Lifecycle | Where are disconnects, logoffs, expirations, and revocations handled? |

MFA at the PAM portal does not automatically add MFA to all other RDP paths. If users can still connect directly to the target with known credentials, those paths must be controlled under the chosen architecture.

## 3. Controlling network paths and host identity

### 3.1. Restricting sources that can reach RDP

A reference design allows only designated gateways or approved administrative sources to reach the target's RDP service. Addresses, ports, and protocols must match real configuration rather than being inferred solely from default port numbers.

Inspect firewalls at relevant layers, routing, DNS, and alternative paths. Blocking direct paths from one test machine does not prove every network zone or every gateway is properly constrained.

A VPN can provide transport and network conditions, but network access does not mean permission to use every administrative account. Target- and identity-based policies are needed at appropriate layers.

Emergency paths, if present, must have an owner, scope, conditions, and separate evidence. Do not let a broad network rule remain indefinitely under the label "temporary for incident handling".

### 3.2. Verifying the exact target

The gateway must connect to the target bound by the access decision. Do not accept an arbitrary address from the client and use administrative credentials to connect.

Verify host identity and protect the channel according to the deployed TLS, certificate, and trust model. Clearly identify which segment terminates at the gateway, which reaches the target, and where plaintext data may be handled.

Encrypting the client–gateway segment does not prove gateway–target is configured properly. An unexpected certificate or endpoint change must be verified rather than disabling checks to continue logging in.

### 3.3. Network Level Authentication

Network Level Authentication (NLA) allows authentication to occur before establishing a full desktop session via supported mechanisms. It is a control layer related to connection acceptance, not a replacement for MFA, PAM policies, or Windows privileges.

When using NLA, verify compatibility across client, gateway, target, and credential-handling method. Do not disable NLA or skip host identity checks as a standard step to resolve integration errors.

If compatibility limits exist, determine supported options and evaluate change scope. A configuration label on the gateway does not prove the target is enforcing the mechanism as intended.

## 4. Preserving accurate identity and effective privileges

### 4.1. Three identities may differ

| Identity | Example | Role |
| --- | --- | --- |
| Initiator | An with a personal account at IdP | Accountable subject requesting and using access |
| Intermediary service | PAM gateway or broker | Component opening connections or using credentials on user's behalf |
| Effective Windows account | Managed maintenance account | Identity receiving privileges and creating the session on target |

Maintain links across the three layers via request ID, decision ID, session ID, and target session reference when available. Recording only a shared account at the target loses individual accountability.

Prefer an identity model that satisfies accountability and privilege bounds. If a shared account is still used, control session counts, who can reattach, checkout if applicable, and credential access.

### 4.2. Logon rights differ from administrative privileges

Allowing RDP into Windows does not automatically require granting full administrative rights. Distinguish remote logon rights from rights to alter system configuration, manage services, read data, and execute tools.

Evaluate groups, roles, local or domain rights, and effective deny conditions. Do not look only at a group name to conclude an account has the right scope.

UAC and OS mechanisms have their own roles, but do not use an elevation dialog as proof that a broadly privileged desktop is sufficiently restricted to a task.

### 4.3. JIT and task limits

With JIT, define which privileges are granted temporarily, where they are granted, duration, and how removal is confirmed. Having an expiration time in PAM policy while Windows privileges persist does not meet the objective.

For narrow task requirements, use a target-side enforcement mechanism or an appropriate task workflow. Writing "only restart service" in an approval does not prevent a user from opening another tool on the desktop.

Exposing a single remote app or hiding UI buttons does not itself create a complete privilege boundary. Check the ability to open files, run other tools, and effective rights via properly designed OS or application mechanisms.

Do not label a full-privilege desktop as JEA simply because the session is recorded. Task scope must have verifiable enforcement points.

## 5. Credentials for RDP sessions

### 5.1. Mediated usage and secret visibility

A gateway can use credentials from a vault to authenticate to the target without showing the password to the user, if supported by the product. This reduces one disclosure vector, but does not mean credentials never appear in memory or cannot be abused at the target.

Separate session-opening permission from password-viewing permission. Approval for RDP through a gateway does not automatically allow downloading credentials to a personal machine.

Authentication methods, delegation, and credential protection must fit the architecture. Identity protection modes have specific compatibility conditions; do not assume a mechanism named credential protection works across every proxy.

### 5.2. Credentials do not govern the entire session lifecycle

A rotated password does not necessarily terminate an already logged-in Windows session. Revoking new logon permissions also does not prove all old sessions have been logged off.

Therefore, track credential lifecycle, target privileges, and active sessions separately. During an incident, all three may need handling via supported mechanisms.

For accounts with service dependencies, do not automatically change passwords after an RDP session without a plan to update consumers. A safe rotation policy must consider actual account scope.

## 6. Controlling redirection channels

Channels can vary by client, gateway, Windows target, and configuration. The table below is an evaluation checklist, not a guarantee that every product provides all options.

| Channel | Legitimate need | Risks to examine | Policy questions |
| --- | --- | --- | --- |
| Text clipboard | Pasting a parameter or copying operational info | Moving data or secrets between environments | Is it allowed, in which direction, and what data types? |
| File clipboard or other data | Transferring work artifacts if supported | Bringing files in or taking data out | Is a separate controlled file-transfer channel needed? |
| Redirected drives | Reading or writing files via client resources | Out-of-process file exchange and introducing unwanted content | Is it scoped by target, user, and task? |
| Printers | Printing business content for specific needs | Creating copies of data elsewhere | Is it truly needed for administrative sessions? |
| Redirected devices and ports | Using a workflow-required device | Opening additional interaction or data paths | Which features are supported and permitted? |
| Audio or microphone | Supporting applications with audio needs | Capturing or playing unexpected content | Does it need enabling and is there corresponding evidence? |
| Smart card or related auth mechanisms | Authenticating per enterprise design | Delegation risk or misuse across contexts | Is it compatible and bound to the right method? |

### 6.1. Enforcing at an effective point

If an option is disabled only in a user-managed client, the user can switch clients or configurations. Identify the enforcement point at the gateway, target, or OS policy and check effective values.

Per-direction or per-data-type control is only feasible if the technology supports it. Do not describe a configuration as having content filtering when in reality it only toggles the whole channel on or off.

Policies across multiple layers can interact. Test the actual path to learn what is allowed, blocked, and modifiable by whom; do not merely screenshot a settings panel.

### 6.2. Blocking redirection does not block all copying

Blocking clipboard and drive redirection helps restrict certain data paths. Someone who can view information can still record it by other means; someone with privileges on the target can also use other network or application paths within granted scope.

If the goal is restricting data exfiltration, combine data permissions, network controls, application controls, and appropriate processes. Do not promise "impossible to extract data" from a single RDP policy.

### 6.3. Controlled file-transfer flows

If file exchange is required, design a separate channel identifying sender, destination, purpose, appropriate content checks, and auditing. Exact procedures depend on risk level and environment capabilities.

Do not expose an entire client drive just to move one small artifact if the need can be satisfied with narrower scope. At the same time, do not mark a file as security-verified merely because it passed through the gateway.

## 7. Session duration, disconnects, and reconnects

### 7.1. Distinguishing disconnect, lock, and logoff

| Action or state | Meaning to verify |
| --- | --- |
| Closing client window or disconnect | Channel may be broken while target session remains |
| Desktop lock | Blocks UI interaction per Windows mechanism; does not terminate all processes |
| Target logoff or session termination | Can end logon state per target mechanism; needs observable outcome |
| Blocking new session starts | Restricts future access; does not prove old sessions closed |
| Revoking grant | Ends entitlement per issuance mechanism; impact on existing sessions must be checked |

Policy must define idle timeout, disconnected timeout, absolute duration limit, and behavior at each milestone. Do not use these concepts interchangeably.

Idle definitions must match observability: lack of user input differs from lack of network packets. Keepalives or background activity do not necessarily prove the user is working.

### 7.2. Time-based limits

If approval allows access until 10:00, reconnecting at 09:55 must not automatically grant the full initial duration again. Grants and target conditions must honor the remaining deadline.

Merely setting an expiry hour in PAM metadata does not guarantee Windows logs off on time. Specify the enforcing component, failure handling, and confirmation method.

Forcible session termination can lose unsaved work or disrupt in-flight operations. Such behavior belongs in policy and runbooks according to risk level, rather than being decided ad hoc during an incident.

### 7.3. Reconnecting the right subject and target session

Authenticate the current caller and re-check approval, privileges, duration, target, and session state. Use PAM session ID, connection ID, and target session reference when available to attach to the right object.

Be especially cautious when Windows accounts are shared. Sharing a username is insufficient to conclude a reconnecting user is allowed to control every desktop belonging to that account.

If the target session cannot be safely identified, apply restricted mode or a separately evaluated new-session procedure. Do not automatically take over an existing session simply because it is easiest to attach.

## 8. Session monitoring and intervention

### 8.1. Defining monitor permissions

Separate live viewing, playback viewing, shared control, takeover, and termination rights. Someone permitted to observe should not inherently send keyboard or mouse input.

If transferring control, require identity, reason, timestamp, and a mechanism preventing dual control outside policy. Preserve the initiator's identity and participant history rather than overwriting a single owner field.

Viewing screens can expose sensitive data and thus also requires authorization and auditing. Do not grant viewing access to all production sessions merely because a role is named support.

### 8.2. Termination is a flow with outcomes

When a monitor requests termination, record who requested, why, which component received it, and the observed outcome.

A command sent does not mean the target has logged off. The gateway can close a channel while the target session still exists. State layers must be represented and unconfirmed parts handled further.

During an incident, it may be necessary to block new openings, close connections, handle target sessions, revoke rights, and rotate disclosed credentials. Do not bundle everything under one button without knowing the scope it actually executes.

### 8.3. Do not assume operations are rolled back

Closing RDP does not undo configuration changes, copied files, or launched tasks. Inspect application and target system state when assessing impact.

If connectivity drops after a user clicks a state-changing button, do not automatically replay that action on reconnect. The effect may have already occurred even if the client never saw the response.

## 9. Graphical recordings and evidence limits

### 9.1. What recording can and cannot prove

Screen or graphical stream recordings can aid reviewing actions within captured scope. They do not automatically provide a complete list of all processes, background commands, or system changes.

Ability to capture special screens, elevation prompts, side channels, and protected content depends on the product and configuration. Actual limits must be tested and documented.

Do not claim exact retrieval of every command from video. OCR, image analysis, or input events—if present—all have limits; conclusions about actions must be cross-checked with appropriate evidence.

### 9.2. Identifier chain

Maintain links across:

- Initiator and identity source.
- Request, approval, policy or decision, and grant.
- Target ID, effective Windows account, and gateway.
- Logical session ID, connection IDs, and target session reference if captured.
- Recording ID, manifest, segments, and completeness status.
- Intervention commands, termination results, revocation, and credential handling.

A display name or source IP alone cannot replace this chain. IPs may pass through NAT or proxies; effective accounts may be shared.

### 9.3. Protecting recorded content

Recordings may contain business data, personal information, or secrets appearing on the desktop. Minimize unnecessary capture, restrict viewing and export permissions, protect storage, and audit access.

Do not assume a masked password field on screen means the secret cannot appear elsewhere in the session. Also do not treat data-masking features as flawless without verification.

If a recording misses segments after reconnect or upload failure, represent that status explicitly. Do not splice segments in a way that misleads viewers into thinking the entire duration was continuously observed.

### 9.4. Correlating Windows and application logs

Logon logs, privilege changes, and target-side activity can supplement recordings. Consistent time sources, identifiers, and correlation methods are required.

High-privilege accounts can impact certain log sources on the target. Therefore, collection and retention design must consider privilege boundaries rather than merely enabling logs on the same machine and calling the evidence independent.

## 10. Illustrative RDP policy

The configuration below describes control intentions, not a mandatory schema or policy syntax for Windows or any PAM product:

```yaml
rdp_access_policy:
  policy_id: orders-production-maintenance
  owner_group: platform-orders
  target_scope_ref: approved-orders-windows-targets
  requester_group_ref: production-maintenance-engineers
  authentication_profile_ref: privileged-access-assurance
  approval_profile_ref: production-maintenance-approval
  network:
    gateway_pool_ref: production-rdp-gateways
    direct_access_profile_ref: gateway-only-with-reviewed-emergency-path
    target_trust_profile_ref: verified-windows-targets
  identity:
    effective_principal_profile_ref: temporary-maintenance-role
    credential_delivery: gateway_use
    secret_reveal_profile_ref: separate-explicit-authorization
  capabilities:
    redirection_profile_ref: approved-maintenance-channel-restrictions
    application_control_profile_ref: target-maintenance-task-boundaries
  lifecycle:
    duration_profile_ref: approved-maintenance-time-limits
    reconnect_profile_ref: verified-owner-and-target-session
    termination_profile_ref: controlled-target-session-cleanup
  evidence:
    recording_profile_ref: privileged-desktop-session-evidence
    target_audit_profile_ref: windows-and-application-events
```

Each reference must be concretized: which sources can reach targets, which principals hold permissions, which channels are blocked, where expirations are enforced, and who receives failure handling.

Do not create the illusion of task control merely by naming a profile `maintenance`. Acceptance criteria must verify actual privileges and behavior.

## 11. Failure handling and emergency paths

| Situation | Handling that must be designed |
| --- | --- |
| Gateway cannot reach target | Check network, DNS, target, and service status; do not open broad direct paths to bypass policy |
| Target authentication fails | Classify credential, logon rights, account lockout, and integration conditions; bounded retry |
| Target certificate or identity check fails | Stop unverified path; handle per trust procedure |
| Client or target fails mandatory profile | Use supported configuration or deny; do not silently downgrade controls |
| Recording fails | Apply approved operating mode; record exact evidence-loss scope |
| Gateway fails while target session may remain | Reconcile and handle unknown sessions; do not treat failover as safe resume |
| JIT revocation fails | Alert, continue handling, and restrict per policy; do not close record merely because client exited |
| Post-use rotation fails | Retain credential-pending status and evaluate related dependencies |

Break-glass needs a separately defined administrative path with an accountable person, scope, duration, and post-use reconciliation. It is not a branch that automatically allows all requests when PAM is disrupted.

If an emergency path can operate outside PAM, define compensating evidence, network limits, credentials, and post-use handling. Do not describe it as fully session-recorded if it lacks that capability in reality.

## 12. Scenario: maintaining production Windows via RDP

Binh needs to inspect and restart an Orders service on a production Windows machine. Binh is permitted to use a limited maintenance role by design, within an approved window.

### Step 1: Lock in identity and access path

Binh authenticates with a personal account at the PAM portal. Policy binds the exact target, role, RDP-via-gateway method, and duration.

The gateway is allowed to reach the target machine's RDP service; Binh's client source is not given direct paths outside approved exceptions. Authentication and host trust mechanisms are checked on the real path.

### Step 2: Grant privileges and open session

If using JIT, privileges are granted on the target component via the deployed mechanism with evidence. The gateway uses authorized credentials without automatically showing the password to Binh.

Metadata records Binh as the initiator, the Windows account as the effective identity, and links approval with session. Windows privileges are checked to fit the task rather than granting full rights for convenience.

### Step 3: Enforce data and task restrictions

The session profile disallows unnecessary redirection channels. If an artifact must be brought in, Binh uses the approved file-transfer path rather than mounting the entire client drive.

Task-restriction mechanisms are enforced at the target or appropriate flow. Screen recordings only supplement evidence and are not used instead of privilege limits.

### Step 4: Disconnect and reconnect

Binh's client loses network while the target may still hold the session. PAM records accurate state, re-authenticates per applicable conditions, and checks the exact target session before reattaching.

Someone else knowing a shared account name must not automatically attach to that desktop. Reconnecting does not refresh the original deadline.

### Step 5: Termination and verification

The session ends per policy; the team confirms target state, revokes temporary rights, and checks the recording. If revocation failures or un-uploaded recording segments remain, those items continue to be tracked separately.

If Binh started a background task, logoff must not be treated as proof the task finished or was canceled. Outcomes must be checked in the target application or system.

## 13. Acceptance test matrix

Tests must stay within approved scope and environments. When checking data channels, use appropriate test data instead of secrets or sensitive production data.

| Test group | Pass criteria |
| --- | --- |
| Authorized user | Opens exact target, principal, and duration per policy |
| Out-of-scope user | Denied even when knowing endpoint or account name |
| Direct path | Restricted by architecture; exceptions have scope and evidence |
| Target trust | Endpoint and host identity match; checks not skipped on error |
| Authentication and NLA | Mandatory mechanisms work with selected client, gateway, and target |
| Logon rights | Accurate groups and effective privileges; no broad admin rights beyond need |
| Task scope | Out-of-scope actions blocked at appropriate enforcement points |
| Clipboard | Each direction and data type checked per profile capability |
| File, drive, and printer redirection | Real behavior matches policy, not just UI settings |
| Other device channels | Only approved features take effect on real paths |
| Alternate client | Cannot bypass controls merely by changing client or parameters |
| Reconnect | Only authorized subject attaches to exact session; does not extend duration |
| Disconnect vs. logoff | Able to distinguish channel state and target session state |
| Monitoring and intervention | Viewing, control, and termination permissions separated and audited |
| Recording | Playable evidence before and after reconnect; gaps explicitly stated |
| Revocation and credentials | Temporary rights and post-use steps have real outcomes, not inferred from client close |

Test both allowed and blocked cases. One valid session opening successfully does not prove the clipboard is blocked, the account has least privilege, or bypass paths are closed.

When changing client, gateway, Windows policy, or target, re-examine impacted tests. An old result does not guarantee all subsequent versions and routes share the same behavior.

## 14. Operational metrics and common mistakes

Useful metrics include sessions opened outside windows, targets retaining unapproved direct paths, disconnected sessions persisting past limits, JIT revocation failures, missing recordings, and redirection profile changes.

Monitor denied connection attempts, abnormal auth error spikes, and effective identities mismatching decisions. Source and data quality are needed to avoid treating every error as an attack.

| Design flaw | Consequence | Remediation |
| --- | --- | --- |
| MFA only at the portal | Direct paths can bypass that condition | Control network and entire access flows |
| All sessions use a shared admin account | Hard accountability and increased blast radius | Preserve original identity, limit privileges, and evaluate account separation |
| Disabling clipboard called blocking all data exfiltration | Misses screen, network, and other applications | State accurate limits; combine data and privilege controls |
| Client-only configuration | Users can switch clients or parameters | Enforce at organization-controlled points and test efficacy |
| Recording treated as JEA | Has evidence but does not block actions | Use real task-limiting mechanisms |
| Client closure treated as logoff | Privileged sessions or tasks may remain | Reconcile target and apply separate lifecycle |
| Password rotation treated as ending all sessions | Misses already-authenticated state | Manage credentials, privileges, and sessions separately |
| Reattaching by shared username | Can connect to someone else's desktop by mistake | Bind caller to target session and current permissions |

## 15. Design exercise

Design RDP control for an internal engineering group and a narrowly scoped vendor support group:

1. Diagram the path across client, gateway, vault, and Windows target, including emergency paths if any.
2. Define initiator, effective account, logon rights, and task rights.
3. List redirection channels to evaluate, enforcement points, and how to test each channel.
4. Distinguish data limits over RDP from data and network permissions at the target.
5. Set rules for idle, disconnect, reconnect, absolute limits, and logoff.
6. Describe who can view, take over, or terminate sessions and the evidence for each action.
7. Design tests for out-of-scope users, alternate clients, mis-attaching shared accounts, and recording failures.
8. Define closure criteria covering target status, privilege revocation, recording, and post-use credentials.

A design meets requirements when RDP access is restricted at effective layers and evidence accurately describes outcomes. In PAM, remote desktop control must connect identity, Windows privileges, data flows, and session lifecycle.
