# Remote Vendor Access: Controlling Vendor Remote Access with PAM

## Lesson objectives

Vendors may need system access to maintain appliances, troubleshoot software bugs, or support a production incident. That access must suffice to finish the job, be time-bounded, tied to the acting individual, and leave reconcilable evidence.

Within Privileged Access Management (PAM), this lesson helps you:

- Distinguish remote connectivity from permission to use elevated privileges.
- Design vendor access paths around individual identity, least privilege, Just-in-Time (JIT), and Just Enough Administration (JEA).
- Combine vaulting, approvals, session control, monitoring, and privilege revocation into an operational process.
- Handle emergency access, technician handoffs, interrupted sessions, and contract termination.
- Assemble evidence dossiers explaining who did what, on which asset, within which approved scope.

Account names, assets, tickets, durations, and thresholds in this lesson are illustrative data. They are not configurations ready to apply verbatim to any specific product.

## 1. The problem: external to the organization yet able to touch admin rights

**Remote vendor access** is access to an organization's resources from afar by someone belonging to a vendor, maintenance partner, or external support unit to perform authorized work.

A typical scenario:

> An inventory management application throws errors while processing orders. The vendor's technician needs to read logs, check one service, and possibly restart that service. They do not need a domain admin account, do not need to read the entire database, and do not need access to remaining servers.

A successful network connection proves only that the user passed through an access portal. It does not prove that person is permitted to log into the target server, run privileged commands, or copy data.

A complete design must answer separate questions:

| Question | Required control | Example |
|---|---|---|
| Who is accessing? | Individual identity, authentication, and external account lifecycle | A separate account for each technician |
| Why are they accessing? | Internal owner, ticket, and approval | Bug-fix ticket approved by the service owner |
| What can they touch? | Segmentation and asset scoping | Only the application server listed in the ticket |
| What can they do? | Least privilege and operation limits | Read logs, view status, restart the exact service |
| Until when do rights exist? | JIT, session limits, and revocation mechanism | End of maintenance window or when ticket closes |
| Can it be verified and stopped? | Logs, monitoring, session termination, and evidence | Correlate PAM session with logs on target machine |

VPN, MFA, vaulting, or session recording solve different parts of the problem. No single component alone guarantees the entire control chain.

## 2. Characteristic risks of vendor access

### 2.1. Knowing the company name without knowing the individual actor

A `vendor-support` account shared by multiple technicians causes logs to reflect only an organizational label. When an incident occurs, it is impossible to determine reliably who logged in, who passed the password to whom, or whether that person still works for the vendor.

Distinguish two layers:

- **Requester and session-controller identity:** must be an accountable individual.
- **Execution identity on target system:** may be a PAM-managed technical account, provided there is a trustworthy mapping from this account back to the person controlling each session.

If legacy systems force use of a shared local account, PAM can reduce risk by holding the secret in a vault and tying usage to individual sessions. If concurrent sessions use the same target account and target logs cannot distinguish sessions, attribution remains limited. In that case, restrict concurrency or apply a better mapping mechanism.

### 2.2. One maintenance event becomes standing access

Privileges opened to fix a bug that are never closed afterward can linger for months. A compromised vendor account then becomes a ready-made entry point.

Contract expiry, identity expiry, window to request rights, and session duration are distinct milestones. All need an accountable owner and enforcement mechanism; a note in a ticket does not make privileges expire automatically.

### 2.3. External devices and organizations have varying trust levels

The organization cannot necessarily manage the technician's computer. That machine may lack patches, carry unapproved tools, or suffer session theft.

Strong authentication protects login, but does not neutralize malware controlling a valid session. Posture-compliant devices, organization-managed intermediary workstations, or support modes that do not hand over direct control may be needed.

An intermediary workstation also does not eliminate risk entirely: the remote person can still view the screen, take photos, or control an authenticated session. Therefore, displayed data and execution rights still require limits.

### 2.4. Network scope and business scope do not match

A request to "view logs on one machine" can accidentally be implemented as "enter the entire management network". From one permitted device, a technician might reach other assets via secondary network paths, remote control tools, or credentials found on the target machine.

Inspect both the approved path and paths that could bypass that mechanism. Privilege limits in PAM lose effect if the same account can still log in directly via another path.

## 3. Controllable access model

A reference architecture:

```text
Identified technician
        |
        v
External access portal / IdP
  - strong authentication
  - access condition checks
        |
        v
PAM access gateway / session broker
  - verify approval and duration
  - restrict assets, accounts, actions
  - monitor and terminate sessions
        |
        +------ fetch or issue credential ------> Vault / authorization mechanism
        |
        v
Segmented management zone
        |
        v
Approved target asset
  - least-privilege execution rights
  - host, app, and data logs

Tickets, approvals, PAM logs, and target logs
        |
        v
Role-restricted evidence store / monitoring system
```

This is a functional diagram. One product may fulfill several roles or require coordination with other systems. Having a session broker does not automatically mean every protocol type, side channel, or operation is controlled.

### 3.1. Network paths

At network boundaries, open only needed connections from the access layer to target assets. Where systems permit, accept administrative connections only from controlled sources such as gateways or approved administrative workstations.

Check:

- Can the asset be logged into directly with the same account, bypassing PAM?
- Are other remote support tools or legacy tunnels still active?
- Can the supported asset connect outward to other out-of-scope servers?
- Can the technician open a file transfer channel or unrecorded background session?

An emergency support path may still exist by design, but must have its own owner, activation conditions, duration, and evidence.

### 3.2. VPN, application-level access, and intermediary workstations

Selection depends on protocols, data sensitivity, and device control capabilities:

| Option | Points to evaluate |
|---|---|
| Route- and target-restricted VPN | After connecting, which assets, ports, and services can the user actually reach? |
| App- or resource-level access portal | Does the mechanism check exact person, exact resource, and needed side channels? |
| Session via managed intermediary workstation | How are tools, clipboard, file downloads, temporary storage, and network egress controlled? |
| Screen sharing under internal staff control | Who performs final operations, who monitors, and how far does captured evidence reach? |

Do not choose an option solely for a technology label. Test limits on the real access path.

## 4. Individual identity and vendor lifecycle

Each technician needs an identity with an internal owner and expiration date. Profiles should show at minimum:

- Company and, if applicable, subcontractor unit.
- Authorized individual, verification method, and agreed contact channel.
- Internal sponsor, supported systems, and relevant contract or scope of work.
- Start date, expiration date, and review conditions.
- Authentication method, device conditions, and notification process when personnel change.

If federating with a vendor's IdP, the organization still needs onboarding policies, scope bindings, and revocation mechanisms on its own side. Do not treat every account from an email domain as authorized personnel.

If using organization-managed external accounts, maintain provisioning, auth recovery, locking, and review procedures. Weak MFA recovery procedures can undermine strong login itself.

### Mid-shift technician handoff

Do not hand over a logged-in session or share authentication factors with a relief technician. The new person must hold an approved identity and open a separate session. The ticket may stay the same if policy permits, but participants, access window, and action scope must be re-checked.

When a technician leaves the vendor, the organization must be able to lock access without waiting for a pre-scheduled maintenance window to finish.

## 5. Task-based authorization: JIT and JEA

**JIT** limits how long privileges exist. **JEA** limits what those privileges allow doing. Both complement each other: system-wide admin rights for 15 minutes can still be too broad; very narrow rights lasting indefinitely still accumulate risk.

For example, ticket `CHG-4821` requests inspecting service `warehouse-api` on `app-maint-01`. An illustrative request record:

```yaml
request_id: CHG-4821
vendor_person: external-tech-17
internal_sponsor: warehouse-service-owner
target_asset: app-maint-01
purpose: Check order processing error
allowed_actions:
  - read_service_logs
  - inspect_service_health
  - restart_warehouse_api
excluded_actions:
  - unrestricted_shell
  - export_customer_database
  - create_persistent_account
access_window:
  starts_at: "2026-12-02T20:00:00+07:00"
  ends_at: "2026-12-02T21:00:00+07:00"
approval_required_before_activation: true
transfer_policy: reviewed_files_only
expiry_behavior:
  block_new_sessions: true
  terminate_existing_sessions: true
```

This is an illustrative request template, not a product configuration schema. Every action must map to a real enforcement mechanism such as an application role, restricted admin endpoint, or controlled command group.

### 5.1. Do not confuse approval with enforcement

A ticket stating "do not export data" does not prevent exporting data if the session still holds read access to the entire database. Similarly, "view logs only" should not be implemented using a machine-wide admin account.

Some file readers, editors, or task runners can spawn shells or invoke other programs. Therefore, allowed command lists must be verified in the actual execution context; checking command names alone is insufficient.

### 5.2. Separating responsibilities commensurate with risk

The requester is the technician; the person accountable for impact is the internal owner; the system or operations team enforces policy. These roles must be separated according to risk, avoiding self-requesting and self-approving production rights.

For high-risk operations, an additional monitor or separate approval may be needed. Not every log-reading session needs the same ceremony as changing security configuration; what matters is that real scope matches approval level.

### 5.3. Changing scope mid-work

If additional assets, write rights, or time are needed, the technician must request an expansion. Approvers evaluate the change before new rights activate.

Do not resolve this by sending extra passwords over chat or opening an out-of-band admin account. Supplemental privileges also need time bounds and must appear in evidence for the related session.

## 6. Credentials: keeping secrets confidential and controlling use

The goal is reducing how many people know privileged credentials and reducing how long credentials stay valid beyond work needs.

### 6.1. Credential injection and short-lived accounts

When supported, PAM can fetch credentials from a vault and establish connections without showing secrets to the technician. On platforms supporting short-lived identities or credentials, temporary rights tied to the request can be issued.

Distinguish:

- Not displaying passwords reduces human secret exposure.
- Session privileges still decide what the controller can do.
- Credentials held in a vault do not automatically stop the account from creating new keys, tokens, or persistence mechanisms on the target machine.

Therefore, control account privileges, persistence creation capabilities, and direct connection paths together.

### 6.2. Mandatory secret checkout cases

Some legacy systems force users to receive credentials. In that case, specify recipient, reason, duration, and asset; restrict disclosure; monitor usage; and rotate after use per policy.

Changing passwords can affect services or connections using that account. Know dependencies and have verification procedures; do not apply unchecked rotation to shared service accounts.

A new password usually affects the next authentication. It does not guarantee terminating previously created sessions, tokens, or processes. Revocation must handle those objects separately.

### 6.3. Do not turn the vault into a permanent dumping ground

Credentials need an owner, related assets, usage purpose, and lifecycle. Credentials meant for one vendor or one support campaign should not become permanent access means without reviewed justification.

Do not record passwords, private keys, tokens, or recovery codes in tickets, chat threads, or evidence descriptions.

## 7. Session control, file transfer, and sensitive data

### 7.1. Before starting

The system must verify identity, approved rights, duration, asset, and access conditions. Users must be notified of monitoring and limits per applicable policy.

Expiration should be checked at session creation and during the session lifecycle as needed. A request approved yesterday does not automatically stay valid when conditions have changed.

### 7.2. During the session

Depending on protocol and risk level, it may be necessary to:

- Record timestamps, asset, target account, controller, and policy decisions.
- Record video or command activity within tool-supported scope.
- Restrict clipboard, drive mapping, file transfers, and unneeded forwarding channels.
- Watch for out-of-scope signals, attempts to log into other assets, or creating new accounts.
- Allow authorized staff to terminate sessions and lock re-opening.

These capabilities depend on protocol and deployment. Desktop video recording does not offer the same observability as command logs; command logs also do not fully describe a program's impact on data.

Recording is supporting evidence, not a preventive mechanism. It can also contain sensitive data, so encrypt it, restrict viewers, and audit access to the recordings themselves.

### 7.3. Intentional file transfer

Vendors may need to bring patches into the system or take diagnostic bundles out. File transfer flows should be separated into a controlled action:

1. Identify sender, purpose, target asset, and approver.
2. Receive file through an agreed channel.
3. Verify provenance, signatures where available, hashes, and scan results per policy.
4. Restrict storage location, execution rights, and file retention duration.
5. For outbound data, inspect contents and strip secrets or unnecessary data.
6. Record which file was transferred, which session was involved, and who authorized it.

Hashes help verify exact file identity, not safety by themselves. File scanning is also not an absolute guarantee.

Diagnostic bundles can contain configurations, tokens, customer info, or memory data. Do not treat the name "support bundle" as proof the file can be sent freely to the vendor.

### 7.4. Interrupted or reconnected sessions

Connectivity loss on the technician's machine does not necessarily stop processes on the target machine. Define policies for hung sessions, inactivity durations, and how sessions resume.

Upon reconnecting, re-check active permissions. Do not allow resuming a session whose approval window has expired merely because that session was created earlier.

## 8. Privilege revocation: verifying outcomes across the entire access path

Revocation is a multi-layer process:

| Layer | Potentially needed actions | What to verify |
|---|---|---|
| External identity | Lock account, end identity sessions, or revoke tokens per system capability | No new access sessions can be created |
| Approved rights | Cancel grants, access schedules, and temporary permission groups | Cannot reactivate via old request |
| PAM session | Disconnect session and block reconnect | Gateway terminated control channel |
| Target system | Close lingering sessions, strip temporary rights, handle related processes | No residual privileges or sessions outside approval |
| Credentials | Rotate or invalidate depending on credential type | Old secret cannot authenticate after revocation |
| Persistent access traces | Inspect new accounts, keys, scheduled tasks, or support tools | No out-of-process access mechanisms remain |

Not every platform supports instant revocation the same way. Document latency, unrevoked objects, and compensating actions.

Terminating control connections does not automatically undo executed changes or stop background tasks. When anomalous behavior is suspected, operations teams must assess target-side impact rather than looking only at PAM session status.

Completion criteria may include: request closed; no new sessions openable; active sessions handled; temporary rights removed; related credentials handled; outcomes confirmed via logs or appropriate checks.

## 9. Emergency access and exceptions

Emergencies need a fast handling path with clear accountability. An emergency profile should specify:

- Activation conditions and internal staff authorized to declare an emergency.
- Technician verified through established contact channels.
- Permitted assets, rights, and maximum duration.
- Monitor or risk acceptor.
- Revocation, evidence preservation, and post-incident review methods.

If session recording fails, apply designed behavior: deny privileged sessions per policy, or use an approved emergency path with specific compensating controls. Do not unilaterally switch to another remote control tool and assume control level stays equivalent.

If PAM or IdP experiences an outage, emergency accounts and fallback paths must be part of a pre-tested plan. After use, inspect actual scope, revoke rights, handle credentials, and record accountable personnel.

Contract expiration still applies during emergencies. If work must continue, authorized staff must process an extension or time-bounded exception rather than silently keeping the account active.

## 10. Operational workflow from request to session closure

### Step 1: intake and verification

Internal staff verify the need, vendor, and technician. Do not grant rights solely from an email claiming to be technical support.

Output is a request with purpose, actor, asset, access window, and internal owner.

### Step 2: narrow the scope

Determine minimal operations and data needed for viewing. Prefer diagnosing in an appropriate non-prod environment or sharing de-sensitized data if that satisfies the work.

If production entry is required, document reason and potential impact.

### Step 3: approve and prepare

Accountable person approves scope. Operations prepares roles, session policies, network paths, and impact mitigation plans.

Before the session, confirm required gateway, vault, and logging mechanisms are ready.

### Step 4: activate and monitor

User authenticates with personal identity. System grants privileges per approved window and links session to ticket.

If out-of-scope needs arise, follow expansion procedures rather than editing policies ad hoc mid-session.

### Step 5: terminate and revoke

Upon work completion, expiration, or cancellation, terminate sessions per policy; remove temporary rights; handle credentials and inspect target assets.

If work is unfinished, create or approve the next access session with appropriate scope.

### Step 6: close evidence dossier

Reconcile approved scope against actual operations and outcomes. Record exceptions, executed changes, revocation, and confirming person.

Close the ticket after required items are verified; avoid using ticket status as the sole proof that rights were revoked.

## 11. Reconcilable evidence bundle

A session dossier should allow linking events via request ID, session ID, and asset identifier:

| Evidence group | Useful content |
|---|---|
| Request | Purpose, technician, asset, operations, and duration |
| Approval | Approver, timestamp, scope, and exceptions |
| Authentication | Identity, result, evaluated conditions, and timestamp |
| Privilege activation | Granted rights, target account, start and expiry times |
| Session activity | Session ID, protocol, timestamps, and recording location if available |
| Target logs | Login events, operations, and related changes |
| File transfer | Direction, file, hash, checks, and authorizer |
| Revocation | Removed rights, disconnected sessions, handled credentials, and confirmation outcomes |

Clock synchronization and explicit timezones aid cross-system event correlation. PAM session IDs may not appear verbatim in target logs, so describe correlation via account, connection source, asset, and timestamps.

Evidence must be protected from unauthorized modification or deletion. Session controllers should not be able to delete their own audit records.

Retention periods must follow organizational policies, contracts, and applicable requirements; there is no single number fitting every vendor session. Limit collected data, restrict viewers, and handle expired records per procedure.

## 12. Practical scenario: supporting warehouse app error

### Context

A vendor needs to fix a service issue on `app-maint-01`. The technician is allowed to read logs and restart `warehouse-api`. Support window is 20:00–21:00. There is no requirement to read customer data or administer the database.

### Initial design

- Create or use an active personal identity for the technician.
- Link internal sponsor and ticket to the exact asset.
- Require strong authentication and appropriate device conditions.
- Issue sessions through the gateway with a role restricted to the exact service.
- Prohibit direct admin login paths outside the approved design.
- Enable necessary logging and enforce termination at expiry.
- Allow receiving files via a separate inspection flow if needed later.

### Timeline and decisions

| Time | Event | Handling |
|---|---|---|
| 19:55 | Technician tries starting session | Do not grant access before window |
| 20:05 | Logs in and reads service logs | Allow if conditions remain valid |
| 20:20 | Requests full database export | Do not grant in current scope; re-evaluate need and data-minimization options |
| 20:35 | Requests restarting exact service | Execute per approved rights and conditions |
| 20:50 | Another technician wants to take over | Verify, approve new person, and open separate session |
| 21:00 | Window ends | Block new sessions and end existing sessions per policy |
| Post-session | Ticket reported fixed | Verify logs, revocation, and evidence before closing dossier |

If 30 more minutes are still needed at 20:55, the technician does not extend the session themselves. An authorized approver approves the extension before new rights take effect. If unapproved, the session ends and work is handed over as planned.

### What must be proven after the session

It is possible to point to the exact individual who did the work; that person accessed only in-scope assets; actions link to the request; data was not exported outside approval; and temporary rights were revoked.

If a background diagnostic process remains or credentials could not be rotated yet, the dossier must record actual status, handler, and remediation deadline. Do not mark revocation complete merely because the user closed the browser window.

## 13. Pre-production design verification

Test in authorized environments and scope. Evaluate technical outcomes rather than merely checking UI config toggles.

| Test | Expected outcome |
|---|---|
| Unapproved person requests same asset | Denied with explanatory event |
| Valid account logs in before or after window | Cannot activate privileges outside bounds |
| Approved session tries another asset | No corresponding path or access rights |
| Log-reading role tries out-of-scope operation | Restricted by enforcement mechanism |
| Technician tries direct connection bypassing gateway | Fails per designed access path |
| Attempts file transfer without permission | Blocked across defined channels |
| Window expires while session is open | Enforces exact policy on existing session |
| Account locked while session is active | Clearly observes which layers revoke immediately, which need extra action |
| Session recorder or vault unavailable | Handled per policy and raises appropriate alert |
| Close session then inspect target asset | No residual rights, sessions, or out-of-scope tasks left behind |
| Change password after checkout | Old secret cannot open new sessions; old sessions handled separately |
| Inspect evidence viewers | Only authorized roles can view and viewing is logged |

If a test fails, fix the mechanism or record an owner-bound, time-bounded exception before expanding usage.

## 14. Common mistakes

**Using a shared "vendor" account for all technicians.** This destroys individual attribution. Bind personal identity to every session, even when the target account is a controlled shared technical account.

**Assuming MFA means the management network can be opened wide.** MFA does not scope assets and post-login actions. Segmentation, least privilege, and session controls are still required.

**Putting passwords in a vault while allowing arbitrary downloads.** A vault loses value if secrets are freely disclosed and unhandled afterward. Prefer non-disclosing mechanisms and control checkout exceptions.

**Treating video recording as enough to stop dangerous behavior.** Recordings aid investigation but do not prevent operations from happening. Proper execution privileges, monitoring, and kill switches are needed.

**Locking an account and assuming sessions ended.** Tokens, connections, or processes can persist depending on mechanisms. Check revocation across every layer.

**Automatically sending every diagnostic bundle outward.** Support bundles may contain secrets or sensitive data. Transfer only needed parts through approved flows.

**Keeping privileges after an incident "for convenience next time".** This creates unnecessary standing access. Keep the request process smooth, while privileges are granted per job.

## 15. Self-check

1. Why is a successful VPN connection insufficient to allow a technician to restart a service?
2. When a target account must be shared, what is needed to trace back to the acting individual?
3. How do JIT and JEA reduce two different types of risk?
4. If the user needs to download a diagnostic bundle outward, what controls must the workflow add?
5. Why does changing a password not guarantee stopping active sessions?
6. What must be checked when rights expire yet a task keeps running on the target machine?
7. If PAM fails to record a session, who and which policy decide whether access continues?
8. What evidence confirms rights were revoked rather than only confirming the ticket closed?

### Suggested answers

1. VPN provides one level of connectivity; execution rights must rest on identity, approval, asset, action, and duration.
2. Personal identity at entry, mapping to PAM session and target account, timestamps, and reconcilable logs are needed; concurrent sessions must be addressed.
3. JIT narrows how long rights exist; JEA narrows execution capabilities during that time.
4. Data evaluation, stripping unneeded data, export approval, destination channel control, and file transfer evidence retention are required.
5. Already-authenticated sessions or tokens may remain valid; separate termination and revocation mechanisms are needed.
6. Check impact, task owner, temporary rights, sessions on the target machine, and an appropriate stop or handover plan.
7. Decisions must follow established policy and authority, with evidenced exceptions and compensating controls when permitted.
8. Outcomes of grant removal, blocking new sessions, handling existing sessions, target permissions, and related credentials are needed.

## Conclusion

Remote vendor access must be governed as a purposeful chain of authority: one verified individual, one approved task, a minimal set of assets and actions, a clear time window, and a verifiable revocation outcome.

PAM serves to connect identity, vaulting, JIT/JEA, and session monitoring along that chain. Control quality is demonstrated in actual access paths and enforcement evidence, from the initial request until zero residual privilege remains after the job.
