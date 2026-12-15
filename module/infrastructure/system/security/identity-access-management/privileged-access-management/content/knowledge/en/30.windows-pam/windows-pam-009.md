# RDP privileged session

## 1. Objectives and scope

An **RDP privileged session** is a Remote Desktop session used to perform work requiring special privileges on Windows: changing system configuration, troubleshooting services, managing accounts, or operating sensitive applications. In PAM, the unit of control is the entire working session, from requester to Windows account, target machine, duration, actions, and closure evidence.

This lesson belongs to the **Windows PAM** chapter, focusing on turning an RDP connection into an authorized, constrained, and traceable administrative session. Scope covers administrative accounts, source devices, access gateways, credentials, session monitoring, and privilege revocation. Durations, group names, and resources in examples are illustrative designs to adapt per environment.

After this lesson, learners can:

- Distinguish permission to enter a desktop from permission to administer resources inside the desktop.
- Design RDP access paths routed through a PAM control point while blocking bypass paths.
- Link the human operator to specific Windows identities and sessions.
- Choose credential-handling mechanisms matching the architecture.
- Distinguish disconnect, logoff, privilege expiration, and PAM session closure.
- Collect sufficient evidence to verify who did what, where, and when.
- Handle broken recordings, hung sessions, or incomplete revocations.

## 2. Why does enabling Remote Desktop not constitute PAM?

Suppose an operations engineer has a shared admin password and connects directly to `app-win-01`. The machine has NLA enabled, uses TLS, and accepts connections only from the internal network. The transport has several protective layers, yet the organization still may not know who used the account, who approved changes, or where the password was copied.

PAM must answer additional questions:

| Question | Evidence required |
| --- | --- |
| Who is operating? | Individual identity, authentication result, source device |
| Why are they allowed in? | Work request, ticket, approver, or auto-approval policy |
| Where are they allowed? | Target machine, environment, admin tier, and target account |
| To what extent can they act? | Roles, application rights, actual OS privileges |
| For how long? | Start time, end deadline, extension rules |
| Can the session be stopped? | Revocation mechanism, target-side logoff capability, outcome verification |
| What remains afterward? | Recording, logs, permission changes, credential state, and work outcome |

A video-recorded session can still exercise overly broad privileges. A session that hides the password from the user can still allow creating a new admin account. Thus, credential protection, privilege restriction, and behavioral monitoring are complementary layers.

RDP provides an interactive desktop. If a task only needs a minor operation already served by a well-constrained admin interface or JEA endpoint, evaluate that option before granting a full administrative desktop. Decisions rest on operational need, constraint capability, and collectable evidence.

## 3. Identity and access-path model

### 3.1. Four entities to keep separate

Multiple distinct identities can appear within a single PAM session:

1. **Requester:** e.g., `CORP\linh`, accountable for the work.
2. **Administrative identity:** e.g., `CORP\linh-admin` or a vault-managed account.
3. **Connection component:** gateway, connector, or intermediary machine establishing the connection.
4. **Target resource:** e.g., `app-win-01.corp.example`, where privileges execute.

The account used to sign in to the PAM portal is not necessarily the account appearing in the target machine's Security log. If PAM uses a shared target account, there must be a clear mapping among each human, each credential lease, and the corresponding Windows session. A shared account lacking mapping destroys accountability.

Prefer named administrative accounts where suitable. If applications or workflows mandate a shared account, design exclusive leases for each account–target pair or a verified session-disambiguation mechanism. Never let two people share one credential and rely solely on proximity of timestamps to guess who made changes.

### 3.2. Illustrative architecture

```mermaid
flowchart LR
    U[Operator on admin machine] --> P[PAM portal: auth and request]
    P --> A[Policy: resource, rights, duration]
    A --> G[Connection point and session monitoring]
    V[Vault or identity mechanism] --> G
    G --> W[Target Windows machine]
    P --> E[Evidence store and SIEM]
    G --> E
    W --> E
```

This is a functional model; it does not prescribe exact separate servers per product. Some solutions use native clients with connectors, some deliver desktops via browser, and some use target-side agents. Every approach must be verified for authentication, credentials, recording, reconnect, and session termination.

If using Microsoft RD Gateway, the gateway can establish encrypted tunnels, authenticate access, and apply RD CAP/RD RAP to restrict users and resources. MFA requires integration configuration; installing the gateway role does not automatically build a full PAM workflow. See [Remote Desktop Services — Access from anywhere](https://learn.microsoft.com/en-us/windows-server/remote/remote-desktop-services/rds-plan-access-from-anywhere).

Do not assume RD Gateway is a desktop video recorder. Recording and session control capabilities must be verified on the component actually performing them.

### 3.3. Blocking bypass paths

A policy stating "must go through PAM" only works when networks and target machines jointly enforce it:

- Allow RDP connections only from approved connectors or administrative machines.
- Control internal paths, VPNs, management networks, IPv4, and IPv6 if deployed.
- Review intermediate machines capable of chaining connections to targets.
- Separate break-glass paths with dedicated identities and monitoring as owned exceptions.
- Apply equivalent rules to newly provisioned targets, restored machines, and DR environments.

Moving RDP off its default port does not replace source restrictions. Having MFA at the PAM portal while still allowing direct connections to targets leaves an access path exempt from MFA and recording.

## 4. Protecting source devices, transport, and credentials

### 4.1. Source device is part of the trust boundary

A compromised user machine can be keylogged, UI-hijacked, or used to steer an open admin session. Therefore, special privileges should originate from managed, patched administrative machines meeting organizational device requirements.

Microsoft highlights credential risks on source machines and recommends privileged access workstations for sensitive accounts. Standard RDP can also introduce reusable credentials onto target machines; that property differs from merely encrypting transport. See [Administrative tools and logon types](https://learn.microsoft.com/en-us/windows-server/identity/securing-privileged-access/reference-tools-logon-types).

Practical design rules in this lesson:

- Separate administrative accounts from accounts used for daily email and web browsing.
- Do not enter administrative credentials on unmanaged devices.
- Check source device posture before issuing privileges.
- Lock machines when stepping away and require re-authentication when risk changes.
- Restrict Internet access from administrative environments as needed.

A gateway or vault cannot fix a user opening a session from an already compromised source machine.

### 4.2. NLA, TLS, and MFA solve different problems

NLA requires authentication before establishing a remote session. NLA is not synonymous with MFA and does not confirm the user is approved for a specific change. See [Enable Remote Desktop — Network Level Authentication](https://learn.microsoft.com/en-us/windows-server/remote/remote-desktop-services/remotepc/remote-desktop-allow-access).

In PAM design:

| Layer | Control purpose | What to verify |
| --- | --- | --- |
| TLS and certificates | Protect channel, verify endpoint | Target name, trust chain, cert expiry |
| NLA | Authenticate before creating desktop | Effective config on target and compatible clients |
| MFA | Increase assurance of human operator | Enforced on exact access path with logged outcome |
| Approval | Authorize specific work | Resource, account, duration, reason |
| Windows rights | Decide permitted operations | Actual tokens, groups, and ACLs |
| Recording and auditing | Provide observability | Coverage, storage, and reconcilability |

Abort connections when certificates fail expectations and verify root cause via admin channels. Ignoring certificate warnings weakens detection of spoofed servers or wrong targets.

If a session crosses multiple hops, know who each hop authenticates to and how it is protected. Encryption from user machine to gateway does not prove the gateway-to-target leg meets the same requirement.

### 4.3. Choosing credential mechanisms

Credential injection lets a PAM component use vault secrets to open sessions. Verify the product does not expose secrets in process arguments, logs, or downloaded files. "The user cannot see the password" does not prove the secret never existed on the connector or target machine.

Distinguish two Windows modes:

- **Remote Credential Guard:** uses Kerberos, does not pass credentials to the target; still allows using user identity inside the session.
- **Restricted Admin:** does not pass credentials; outbound network access from target uses the machine identity and requires administrator rights on target.

Remote Credential Guard supports only direct connections, not via RD Gateway or Connection Broker. For helpdesk entering potentially compromised machines, Microsoft recommends Restricted Admin. Check deployment prerequisites at [Remote Credential Guard](https://learn.microsoft.com/en-us/windows/security/identity-protection/remote-credential-guard).

Architectural choices must rest on compatibility testing across clients, policies, target machines, and PAM solutions. Do not combine features just because their names sound complementary. If a mechanism breaks recording or changes control paths, re-evaluate the design before rollout.

## 5. Granting the right permissions for a Windows session

### 5.1. Logon rights and admin rights are two decisions

Allowing a user into RDP does not mean adding them to local Administrators. A task might require only folder permissions, event-viewing rights, or delegated application permissions.

The **Allow log on through Remote Desktop Services** policy governs remote logon rights. When an account is simultaneously in scope of **Deny log on through Remote Desktop Services**, deny takes precedence. Check nested groups and effective applied policies. See [Deny log on through Remote Desktop Services](https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-10/security/threat-protection/security-policy-settings/deny-log-on-through-remote-desktop-services).

Illustrative authorization model:

| Need | Designed rights | Scope |
| --- | --- | --- |
| View app info | Delegated read permissions | One app on one machine |
| Operate specific service | Delegated management rights or constrained tool | Designated service |
| Apply OS patches | Time-bound admin rights | Machine group in change |
| Domain administration | Separate identity-tier role | Approved identity resources |

Table roles are design requirements, not built-in Windows group names. Corresponding ACLs, service permissions, or admin endpoints must be implemented and tested.

Do not use Domain Admin to bypass a permission error on a member server. Granting rights at a higher tier than needed expands impact if the target machine is compromised.

### 5.2. JIT must have enforcement and revocation points

JIT can be implemented via temporary membership, short-lived accounts, or platform-managed entitlements. The exact mechanism must record expiration and assign responsibility for revocation.

For group-based privileges, account for replication delay, token creation at logon, and existing sessions. Removing membership is not proof an old session's token lost privileges immediately. Changing a password is also not a logoff command for open sessions.

Therefore, design requires two tracks:

1. Prevent new provisioning or logons past expiration.
2. Terminate and verify sessions already created under that privilege.

If extensions are needed, record the extension decision and new deadline before the old privilege expires. Never silently prolong access just because the user is still active.

## 6. Lifecycle of a privileged RDP session

### 6.1. Before opening the session

Users pick resources from a catalog rather than typing arbitrary target addresses. Requests should include:

```yaml
request:
  requester: CORP\linh
  target: app-win-01.corp.example
  managedAccount: CORP\linh-admin
  purpose: Inspect application service configuration
  ticket: CHG-LAB-042
  requestedMinutes: 30
  accessRole: app-operations
  fileTransfer: denied
  clipboard: denied
```

This is an illustrative PAM request schema, not a Windows configuration or mandatory product format.

Policy evaluation engines should verify:

- Does the user belong to the requested role?
- Is the resource within assigned responsibility and matching admin tier?
- Are ticket, maintenance window, and approval valid?
- Does the source device meet posture requirements?
- Are gateway, recorder, evidence store, and revocation mechanisms available?
- Is the account or credential currently held exclusively by another session?

An approved request should not be reused indefinitely across multiple machines or days. If multiple targets are allowed, specify the exact target set and conditions.

### 6.2. When creating the session

Deployment ordering must ensure no gap between privilege grant and observation:

1. Record the allow decision with expiration deadline.
2. Prepare least privileges and the exact target connection path.
3. Initialize evidence collection per policy.
4. Open the connection using the chosen credential mechanism.
5. Verify target machine, Windows account, and session ID.
6. Mark session active once required confirmations succeed.

If connection fails after privileges were granted, roll back temporary privileges and release leases. A "failed to log on" state does not mean zero privileges remain to clean up.

### 6.3. During the session

Operators must verify identity and target machine before the first change. Session banners should indicate environment and resource to reduce mistakes between production and lab.

Monitoring focuses on actions deviating from purpose: creating new accounts, modifying security policies, disabling protection services, altering firewalls, or initiating outbound connections to other targets. Such actions may be valid in some tasks, so reconcile against the approved request.

A desktop with local administrator does not automatically become an environment "allowing only a few commands." If real JEA or allowlisting is needed, enforce it via appropriate mechanisms beyond screen recording.

### 6.4. When closing the session

Closure workflows need observable outcomes:

- Prevent issuing additional sessions for the ended request.
- Close the access channel at the PAM component.
- Log off or terminate the target-side session per policy.
- Remove granted temporary entitlements, membership, or accounts.
- Release leases and handle credentials per vault policy.
- Confirm recordings, logs, and work outcomes are stored.
- Explicitly flag any failed revocation steps for follow-up.

Never set `CLOSED` status merely because the user closed a browser tab.

## 7. Disconnect, logoff, and privilege expiration

### 7.1. Commonly confused states

| State | What happened | What cannot yet be concluded |
| --- | --- | --- |
| Locked | Desktop is locked | Processes and privileges ended |
| Disconnected | Interactive channel dropped | Windows session logged off |
| Logged off | User session terminated | No persistent changes remain from session |
| Entitlement expired | Granted privilege expired | Old sessions or tokens invalidated |
| PAM session closed | PAM record closed | Target machine completed full revocation |

Windows can keep sessions and programs running when RDP disconnects. Idle limits, active session limits, and disconnected session durations must be configured with matching termination actions. See [Troubleshoot unexpected RDS session locks or disconnections](https://learn.microsoft.com/en-us/troubleshoot/windows-server/remote/troubleshoot-unexpected-rds-session-locks-or-disconnections).

### 7.2. Illustrative duration design

For a lab operational session:

- Privilege granted for at most 30 minutes.
- Warn user ahead of deadline.
- Inactive sessions handled via idle timeout.
- Disconnect has a short grace period for network glitches.
- Reconnect allowed only while request and identity remain valid.
- Expiration triggers revocation, including disconnected sessions.

Numbers illustrate relationships among timing layers. Long-running tasks need a dedicated workflow rather than disabling all timeouts.

Under policy group `Remote Desktop Session Host > Session Time Limits`, inspect settings for active sessions, active-but-idle sessions, disconnected sessions, and actions upon reaching limits. Verify outcomes on the target machine, because gateway timeouts do not prove Windows sessions ended.

### 7.3. Failed revocation is an operational state

If the connector loses contact with the target at expiration, new connections may be blocked while existing sessions are not yet logged off. The accurate status is `REVOKE_PENDING` or `REVOKE_FAILED`, detailing which parts succeeded.

Orchestrators need bounded retries, alerts to owners, and reconciliation when the target returns. Do not skip revocation work just because the original request timed out.

Terminating a user session also does not remove services or scheduled tasks created by that user. When abuse is suspected, investigate persistent changes rather than only checking the session list.

## 8. Controlling clipboard, file transfer, and device redirection

RDP can create side channels alongside the desktop image. For sensitive administrative sessions, explicitly define which channels serve work and which must be blocked.

Illustrative policy:

| Channel | Default in example | How to meet legitimate needs |
| --- | --- | --- |
| Clipboard | Block | Time-bound exception with size limits if supported |
| Drive redirection | Block | Approved file transfer repository with scanning and logging |
| Printer redirection | Block | Controlled report-export workflow |
| Other devices | Block unless needed | Separate evaluation by task and auth mechanism |

Windows provides policies governing clipboard and drive redirection under `Device and Resource Redirection`. Specific capabilities depend on OS build and configuration. See [RemoteDesktopServices Policy CSP](https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-remotedesktopservices).

Policies must be enforced by managed components. Merely unchecking clipboard in a personal client does not stop users from re-enabling it.

Blocking clipboard also does not stop someone authorized to read data from retyping it or photographing the screen externally. The goal is reducing unnecessary data transfer channels, paired with data permissions and monitoring.

If installation packages must enter a machine, use a separate file-transfer flow: file identification, hash verification, policy scanning, approval, and stored outcome. Never put passwords or production data into the clipboard as a shortcut.

## 9. Recording and audit evidence

### 9.1. What value does recording add?

Recording helps reviewers inspect GUI context and chronological progression. It supports investigating wrong-target incidents, config changes, and disputes over in-session activity.

However, never assume video captures all OS activity. Processes can run off-screen; GUI-driven actions may lack easily searchable command records. Support for capturing UAC prompts, multiple monitors, reconnects, and control handoffs depends on the solution.

Test these cases before claiming full recording coverage. OCR search or command recognition are analytical aids, not absolute proof an action never occurred.

### 9.2. Session evidence package

An evidence package should link:

- Request, ticket, and approval decision.
- Individual identity, source device, and authentication result.
- Windows account, target, connector, and access mechanism.
- Session creation, disconnect, reconnect, extension, and termination timestamps.
- Recording with timing metadata and completeness status.
- Related Windows and application events.
- Privilege removal, lease release, and credential handling outcomes.
- Access logs for the evidence store itself.

Recordings can hold sensitive data. Restrict viewers, control exports, and set retention per organizational data policy. Never allow target-machine administrators by default to delete recordings of sessions they just ran.

Hashes detect changes against a trusted reference value, yet do not prove origin by themselves. If someone can modify both the video and its accompanying hash, that pair provides no independent assurance. Evidence store design should separate edit, view, and retention-admin permissions.

### 9.3. When the recorder fails

For resource groups requiring mandatory recording, an example policy is refusing new sessions if the recorder is unready. If the recorder fails mid-session, the system alerts and executes a defined action: stop, revoke, or transition to an owned emergency workflow.

Do not continue silently and mark "recording complete." If session termination fails, maintain an incomplete state, log the evidence gap, and track until resolved.

Emergency workflows need dedicated identities, justification, narrow scope, and post-use review. Emergency paths are pre-designed procedures, not opening direct RDP whenever PAM breaks.

## 10. Correlating PAM and Windows logs

### 10.1. Do not use one ID for every layer

Distinguish three identifiers:

- **PAM session ID:** business ID of the PAM solution.
- **Windows session ID:** session number on the target machine.
- **Windows Logon ID:** logon identifier in security events.

These three values are not inherently equal. Windows session IDs can be reused after old sessions end; Logon IDs must be scoped by target machine and system lifecycle. Never use account name alone as a unique key across concurrent sessions.

Illustrative mapping record:

```json
{
  "pamSessionId": "pam-lab-0042",
  "requestId": "CHG-LAB-042",
  "human": "CORP\\linh",
  "targetAccount": "CORP\\linh-admin",
  "targetHost": "app-win-01.corp.example",
  "connector": "pam-connector-01",
  "windowsSessionId": 5,
  "windowsLogonId": "0x4a82d",
  "startedAt": "2026-11-27T02:00:00Z",
  "expiresAt": "2026-11-27T02:30:00Z"
}
```

Values are mock data for illustration. Collect mappings reliably via connectors, agents, or platform mechanisms, then reconcile target-side events. Time synchronization and UTC storage minimize skew during investigations.

### 10.2. Useful event groups

Event 4624 is generated on the machine where the logon session forms. For RDP, `LogonType = 10` is the RemoteInteractive indicator of interest; do not treat every 4624 as an RDP desktop. See [Event 4624](https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-10/security/threat-protection/auditing/event-4624).

Audit Other Logon/Logoff Events includes 4778 for reconnect and 4779 for disconnect. They help reconstruct timelines, though disconnect does not equal logoff. See [Audit Other Logon/Logoff Events](https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-10/security/threat-protection/auditing/audit-other-logonlogoff-events).

Sources to reconcile in this design:

| Source | Value during investigation | Limitation |
| --- | --- | --- |
| PAM audit | Human, request, decision, session ID | Does not replace actual Windows state |
| Gateway/connector | Connection route, target, timestamps | Source address on target may be the connector |
| Windows Security | Logon and security events | Depends on audit policy and log forwarding |
| Terminal Services logs | RDP service progression | Schema and interpretation need testing on active build |
| EDR and applications | Processes, changes, business actions | Coverage depends on collection config |
| Vault audit | Lease, issuance, credential handling | Does not by itself prove Windows session closed |

A successful authentication event at the gateway proves only that a gateway check passed. Concluding the user entered the target desktop requires confirmation from the target or session-observation component.

Alerts buildable from this model include: RDP from unlisted sources, sessions lacking valid requests, post-expiry reconnects, missing recordings, or Windows sessions persisting past revocation.

## 11. Inspection commands in the lab

Commands below are examples for learners to run in an authorized lab. They do not deploy PAM on their own. Run on the exact machine within the approved privilege window.

### 11.1. Confirming machine and identity

Run inside the RDP session:

```powershell
hostname
whoami
whoami /user
whoami /groups
whoami /priv
```

Reconcile hostname with request, account with expected administrative identity, and groups with granted scope. If anything differs from expectations, stop changes and resolve session mapping.

Group results must be read alongside token status and UAC. Seeing the Administrators group listed does not mean every process runs with an elevated token.

### 11.2. Viewing Windows sessions

On the target machine:

```powershell
query user
```

From an administrative machine with appropriate query rights:

```powershell
query user /server:app-win-01.corp.example
```

The command returns users, session IDs, states, and timing info. Query permissions and administrative connectivity must satisfy environmental rules. See [query user](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/query-user).

Do not automatically split columns from this output for bulk logoffs without handling blank session names, localized labels, and query errors. For production automation, prefer management interfaces returning structured data and test mappings.

### 11.3. Extracting recent RDP logons via XML

Read-only example on the target machine, run by an account permitted to read Security logs:

```powershell
$rdpSince = (Get-Date).AddMinutes(-60)

Get-WinEvent -FilterHashtable @{
    LogName = 'Security'
    Id = 4624
    StartTime = $rdpSince
} -ErrorAction Stop | ForEach-Object {
    [xml]$rdpEventXml = $_.ToXml()
    $rdpFields = @{}

    foreach ($rdpField in $rdpEventXml.Event.EventData.Data) {
        $rdpFields[[string]$rdpField.Name] = [string]$rdpField.'#text'
    }

    if ($rdpFields['LogonType'] -eq '10') {
        [pscustomobject]@{
            TimeUtc = $_.TimeCreated.ToUniversalTime().ToString('o')
            Computer = $_.MachineName
            RecordId = $_.RecordId
            Account = '{0}\{1}' -f $rdpFields['TargetDomainName'],
                                      $rdpFields['TargetUserName']
            LogonId = $rdpFields['TargetLogonId']
            SourceAddress = $rdpFields['IpAddress']
        }
    }
}
```

Using XML field names avoids depending on column positions or localized messages. This code filters only one evidence source; it does not fully identify all reconnects or every authentication step. Empty output could reflect zero events, missing auditing, overwritten logs, or read-permission issues; distinguish those causes.

### 11.4. Ending the session in the hands-on exercise

Users should use **Sign out** after saving work. If an authorized session operator must log off remotely, first re-query and confirm exact target, account, session ID, and timestamp.

For example, session ID 5 is used only after verifying it is the exact lab session to end:

```powershell
logoff 5 /server:app-win-01.corp.example /v
```

Logoff can discard unsaved data; permission to manage others' sessions must be appropriately granted. See [logoff](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/logoff).

After running the command, re-query to confirm the session vanished and reconcile PAM status. Never reuse a session ID from an old log without re-verifying.

## 12. Complete hands-on scenario

### 12.1. Context

Linh needs to inspect an application service configuration on `app-win-01`. The job has ticket `CHG-LAB-042`, 30-minute duration, and requires no file transfers.

The lab setup includes an administrative machine, a PAM access point, a vault or equivalent identity mechanism, a Windows member server, and a log receiver. Regular user accounts lack direct RDP rights to the target. The delegated app role holds only permissions needed for the exercise; if forced to use local administrator to test the flow, document that broader scope explicitly.

### 12.2. Execution

1. Sign in to PAM with an individual identity and complete required authentication.
2. Select exact target, role, ticket, and duration.
3. Verify allow record and recorder status before opening the session.
4. Open the session via the platform's mechanism without copying passwords out.
5. Run commands confirming hostname and identity.
6. Inspect in-scope service config and record results in the ticket.
7. Attempt copying a dummy string to verify clipboard blocking; do not use secrets.
8. Close the RDP window in a separate trial to observe disconnected state.
9. Reconnect while request remains valid and confirm mapping still matches the person to the session.
10. Sign out to finish work, then verify revocation and evidence.

Separate expiration testing into another lab session. Do not test forced logoff while simultaneously performing an important change that could be interrupted.

### 12.3. Outcome verification scenarios

| Test | Target design outcome |
| --- | --- |
| Open from non-compliant device | Session not issued; denial reason recorded |
| Direct connection outside allowed path | Blocked with appropriate monitoring signal |
| Select machine outside role scope | Permission not granted |
| Close window while time remains | Disconnected state accurately recorded |
| Reconnect after privilege expiration | Denied |
| Session remains disconnected until expiry | Target-side session handled, not merely closing PAM record |
| Recorder broken | Configured policy enforced; evidence gap recorded |
| Revocation fails due to unreachable target | Pending status maintained and alert raised |
| Normal completion | Matching session gone, temporary rights removed, evidence retrievable |

The exercise passes when the learner explains outcomes on both PAM and Windows. A client screenshot showing "session ended" is insufficient to prove all revocation conditions succeeded.

## 13. Layer-by-layer troubleshooting

| Symptom | Items to inspect | Scoped remediation |
| --- | --- | --- |
| Cannot reach access point | DNS, network route, listener, certificate | Fix exact approved connection component |
| Entered PAM but cannot open session | Role, duration, target, connector, lease | Reconcile request and decision logs |
| Windows denies logon | Allow/deny rights, groups, account state | Check effective policy on target |
| Entered desktop but lacks action rights | Token, ACLs, app rights, UAC | Grant exact task rights, not whole role elevation |
| Wrong Windows account | Mapping, credential mechanism, target config | Stop session and fix mapping before changes |
| Video exists but segments missing | Recorder, reconnect, storage, clocks | Record gap, handle per policy |
| PAM reports closed yet session survives | Disconnect/logoff behavior, management link | Perform and verify target-side revocation |
| Cannot link human to events | Shared account, missing logs, wrong mapping | Restore correlation from evidenced sources |

Do not fix every error by disabling NLA, dropping MFA, opening broad firewalls, or granting Domain Admin. Each error belongs to a distinct layer; changes must solve the exact cause and preserve rollback paths.

When data is lacking, note explicitly what remains unverified. Never infer "no events seen" means "no activity" or "gateway closed" means "all privileges revoked."

## 14. Common design mistakes

**Managing passwords only while skipping session management.** Vaults control secrets but do not identify who is operating or whether a session expired. Add leases, mappings, and closure workflows with readback.

**Allowing administrative machines to act as arbitrary intermediaries.** Users can open nested RDP from an entered desktop. Restrict onward connection targets and tier administration; never treat initial session entry as approval for everything afterward.

**Using recording instead of least privilege.** Video provides visibility only. Restrict privileges directly at resources and govern task-required actions.

**Closing network ports and marking logged off.** Cutting transport can leave disconnected sessions behind. Track target-side outcomes and handle incomplete revocations.

**Rotating passwords while leaving old sessions.** New credentials protect subsequent authentications per mechanism; existing tokenized sessions still need separate management.

**Keeping evidence under the same admin permissions as monitored operators.** If operators can erase the sole copy of logs and recordings, investigations depend on data they control. Offload evidence to stores with independent permissions.

**Exceptions turning into daily operational paths.** Every bypass needs a reason and owner, reviewed to fix root causes. High break-glass frequency signals normal design problems.

## 15. Self-check

### Q1: Why are MFA and approval still needed when NLA exists?

NLA handles authentication timing when establishing RDP. MFA strengthens assurance of the human operator, while approval binds access to a specific task, target, and duration. The three mechanisms do not provide the same guarantee.

### Q2: Does closing the PAM tab mean the Windows session ended?

No such conclusion can be drawn. You must know whether the connector disconnected or logged off, then verify state on the target machine. If unverified, keep status as revocation incomplete.

### Q3: Can a shared admin account still be traceable?

Mappings can be designed from individual humans to leases and Windows sessions, paired with concurrency restrictions and independent evidence. Without mappings, or if credentials are usable outside PAM, accountability degrades.

### Q4: Why not grant local administrator just so users can log on?

That mixes logon rights with action rights. RDP logon rights and task rights must be defined separately; if blocked by deny policies or wrong settings, adding administrator may not even solve the real issue.

### Q5: If the JIT group expired while the session remains active, is revocation complete?

No. Existing sessions and tokens must be handled per policy while blocking new logons. Revocation requires outcomes where privileges execute.

### Q6: What evidence shows a session closed properly?

Link PAM closure status, Windows-side outcome, removal of temporary privileges, credential or lease state, and evidence-storage status. Each outcome must match the exact human, account, target, and session under review.

## 16. Criteria for operational adoption

An RDP PAM design is ready for operations once valid access paths, privilege boundaries, operator attribution, and expiration handling are proven across both normal and failure cases.

For each resource group, design records must specify:

- Identities used and where credentials are handled.
- Accepted source devices, connection points, and network paths.
- Logon rights, task rights, and durations for each privilege.
- Behavior on disconnect, reconnect, idle, and timeout.
- Recording mechanism, visibility limits, and evidence storage.
- Session-blocking conditions, emergency procedures, and accountable owners.
- Revocation verification, retries, and handling surviving sessions.

The target outcome is an administrative session with a clear principal, defined scope, enforced duration, and independently reconcilable evidence. When these layers work together, RDP becomes a privileged access path controlled throughout its entire lifecycle.
