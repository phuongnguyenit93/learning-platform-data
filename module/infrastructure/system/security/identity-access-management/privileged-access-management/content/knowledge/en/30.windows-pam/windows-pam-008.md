# Remote PowerShell control — Controlling remote PowerShell in Windows PAM

## 1. Objectives and scope

PowerShell Remoting enables administrators to operate Windows remotely using commands and structured objects. In a privileged access management system, the question to answer is not merely "can this machine connect?", but also: who can connect, from which device, to which endpoint, what work is allowed, for how long, and what evidence proves what occurred.

This lesson belongs to the **Windows PAM** chapter, within the scope of privileged access management for administrative accounts, service accounts, and sensitive infrastructure. We combine access-path inventory, least privilege, JIT temporary privileges, JEA operation constraints, execution-identity management, session monitoring, and access revocation. The direct topic is **Remote PowerShell control**: designing and verifying remote control paths.

After this lesson, learners can:

- Distinguish transport, authentication, endpoint entry permissions, and execution permissions on resources.
- Design an administrative path routing through an administrative workstation or controlled broker.
- Use JEA endpoints to restrict operations without granting a general-purpose administrative shell.
- Identify second-hop risks, privileges surviving past JIT expiration, and alternative access paths.
- Build tests for allow, deny, revocation, and evidence collection.

Endpoint deployment examples use **Windows PowerShell 5.1 x64 on an AD-joined Windows member server**. The example server is `app01.corp.example`; the illustrative domain is `CORP`. This is not a configuration for domain controllers. PowerShell 7 and remoting over SSH must be inventoried, designed, and tested separately per actual engine and transport.

## 2. Four layers deciding whether a session is allowed

A successful connection passes through multiple independent decisions:

| Layer | Question to answer | Control example | Common design mistake |
| --- | --- | --- | --- |
| Network path and transport | Which sources can reach which services? | Firewall, network segmentation, listener, TLS | Every workstation can reach admin ports |
| Authentication | Who are the caller and target machine? | Kerberos, server certificate, individual identity | Filtering by IP then accepting unexpected auth methods |
| Endpoint access permission | Can this identity open this session configuration? | Session configuration ACL, approved groups | Checking only local administrator membership |
| Operation and resource rights | Which commands may run on which objects? | JEA, parameter validation, resource ACLs | Having JEA yet allowing arbitrary script execution |

HTTPS does not replace command restrictions. Endpoint ACLs also do not restrict actions if the endpoint exposes a full shell. Conversely, a tight JEA role is insufficient if the person has a path to a general-purpose endpoint via another privilege.

Two identities must be distinguished:

- **Connecting user**: the human or workload initiating the connection.
- **Run-as identity**: the account the process actually uses to act on the target machine.

If the endpoint runs under a virtual account or gMSA, these two identities can differ. Auditing must tie the initiator to the execution identity; seeing only the account appearing in an application event is insufficient.

## 3. Architecture of a controlled administrative path

Consider a scenario where operations needs to inspect service health on application servers. Some remediation operations may be approved separately, without needing Domain Admin.

~~~mermaid
flowchart LR
    U["Operator with individual identity"] --> P["PAM: request, approval, MFA, duration"]
    P --> A["PAW or administrative broker"]
    A -->|"Exact source, target, transport"| W["WinRM on application server"]
    W --> E["Task-scoped JEA endpoint"]
    E --> R["Permitted resources"]
    P --> L["Central evidence store"]
    W --> L
    E --> L
    R --> L
~~~

A PAW is an administrative workstation whose protection level and usage are separated from regular work devices. A broker is an intermediary that executes or relays tasks per policy. You must know whether the broker genuinely terminates and re-establishes sessions or merely forwards network traffic.

In an illustrative design:

1. Operator requests `RemoteRead` privilege on `app01`, linked to a ticket and a 20-minute limit.
2. PAM verifies the user, device, and approver; then grants temporary access conditions.
3. Only the PAW or broker is permitted to reach the target machine's management listener.
4. The session must select the `PAM.RemoteRead` endpoint.
5. The endpoint exposes only predefined service-status read operations.
6. Upon expiration, the system closes new-session creation rights and handles existing sessions.
7. Ticket, grant decision, session, and outcome are reconciled in the evidence store.

**MFA at the PAM portal does not automatically protect every direct WinRM connection.** If a user still holds sufficient credentials or tokens and another network path to the target, they can establish access outside that portal. Therefore, verify network paths and target-machine permissions, not just the privilege-request UI.

## 4. Choosing transport and authentication

### 4.1. WinRM, HTTP, and HTTPS

PowerShell Remoting over WinRM typically uses HTTP port 5985 or HTTPS port 5986. In domain environments, Kerberos can provide mutual authentication and message encryption even when transport is HTTP. Therefore, never conclude every WinRM session over HTTP sends command content in cleartext. HTTPS adds TLS at the transport layer; Basic auth does not natively encrypt. Microsoft describes these properties in [Security considerations for PowerShell Remoting using WinRM](https://learn.microsoft.com/en-us/powershell/scripting/learn/remoting/winrmsecurity).

In this lesson's design, we choose **HTTPS and Kerberos** for the domain administrative path. This is an illustrative architectural choice to standardize TLS and domain-identity checks, not a claim that Kerberos requires HTTPS.

The baseline must specify:

- DNS name used to connect and matching SPN for Kerberos authentication.
- Server certificate with matching SAN, protected private key, valid trust chain, and clear renewal lifecycle.
- List of permitted access sources and corresponding target machine groups.
- Which listeners may exist; whether HTTP or other listeners must be disabled per policy.
- Which authentication mechanisms are permitted on client and server; impact on active operational tools.

Do not put `-SkipCACheck`, `-SkipCNCheck`, or certificate-check bypasses into operational configs to work around PKI deployment errors. When a certificate has the wrong name or expires, fix the root cause.

### 4.2. Kerberos, Negotiate, and TrustedHosts

On a domain administrative path, connecting by FQDN and requiring `-Authentication Kerberos` directly validates the Kerberos design. On failure, check DNS, time, DC reachability, trusts, and SPNs before switching authentication methods.

`Negotiate` is a negotiation mechanism, not proof Kerberos was definitely used. IP addresses or workgroup setups generally do not satisfy standard Kerberos prerequisites. For workgroup or cross-domain exceptions, explicitly document how target identity is verified and how exception identities are managed.

`TrustedHosts` is not a firewall, an allowed-users list, or an endpoint authorization mechanism. Adding a machine to the list does not turn it into a machine verified by Kerberos. Wildcard configuration widens client acceptance scope and is not a default troubleshooting fix.

If the requirement is "Kerberos only," writing `-Authentication Kerberos` in a sample script does not prove the entire system blocks other methods. Verify server policy, managed clients, and other access tools as well.

### 4.3. Do not conflate WinRM with PowerShell over SSH

PowerShell over SSH launches a host on the target machine via an SSH subsystem. It has its own authentication path, daemon configuration, and key lifecycle. Per [PowerShell remoting over SSH](https://learn.microsoft.com/en-us/powershell/scripting/security/remoting/ssh-remoting-in-powershell), this model does not provide the same WinRM endpoint configuration and JEA mechanisms.

Consequently, JEA endpoint `PAM.RemoteRead` does not automatically constrain someone entering the machine via an SSH shell. Inventory must cover WinRM, SSH, RDP, application admin tools, automation agents, and other administrative paths present in the system.

## 5. Constraining endpoints and execution identities

### 5.1. Defining rights by task

Instead of granting "remote admin," express privileges as:

> During the approved window, from a managed PAW, the operator may invoke the RemoteRead endpoint on the APP-LAB machine group and only read the status of the W32Time service.

From this description derive access groups, endpoints, role capabilities, and tests. Do not start from a broad administrative group and try to narrow privileges via user guidelines.

| Task | Illustrative endpoint | Exposed operation | Scope | Condition |
| --- | --- | --- | --- | --- |
| Basic diagnostics | PAM.RemoteRead | Get-PamServiceState | W32Time service on assigned machines | Ticket, short window |
| Service recovery | PAM.AppRecovery | Specialized recovery function | Specific application service | Change approval, health check |
| Incident investigation | Dedicated investigation endpoint | Reviewed read-only operations | Machines in incident | Incident ID, data controls |
| Emergency | Separate break-glass path | Per emergency scenario | Specific target | Alerting, post-use review |

Endpoints outside the lab are design examples only. They do not exist automatically after deploying the read endpoint in the hands-on section.

### 5.2. Choosing run-as identity purposefully

A virtual account in JEA is a temporary per-session identity. By default, a virtual account on a member server can belong to Administrators; on domain controllers it has different privilege characteristics and higher risk. `RunAsVirtualAccountGroups` can specify appropriate groups instead of the default administrative group. A gMSA fits tasks needing network identity, though it increases requirements for tying actions back to the initiator. See [JEA Security Considerations](https://learn.microsoft.com/en-us/powershell/scripting/security/remoting/jea/security-considerations).

For read-only service status queries, there is no default reason to grant local administrator to the runtime. The lab uses a dedicated local group not nested inside administrative groups. That group's service-query permissions must still be verified on the actual Windows baseline.

If moving to service-restart tasks, delegate least privilege on the exact service object and review rights to alter service config, executable, folder, and dependencies. Controlling a service while also being able to swap its binary can create a stronger code execution path than intended.

### 5.3. JEA must restrict both syntax and semantics

A role allowing `Get-Service` without requiring a name may still permit listing beyond intended scope. A wrapper accepting a `Name` parameter that internally concatenates strings and calls `Invoke-Expression` creates another execution path.

A better pattern is a function with mandatory parameters, explicit allowed values, and direct cmdlet calls. Do not expose external shells, interpreters, or arbitrary script-running functions to business roles. Microsoft explains restricting cmdlets, parameters, and wrappers in [JEA Role Capabilities](https://learn.microsoft.com/en-us/powershell/scripting/security/remoting/jea/role-capabilities).

Beyond role definitions, protect the code behind the endpoint. Endpoint users must not modify modules, role capabilities, session configurations, or dependencies loaded by the runtime. Modifying a broadly writable module can alter endpoint behavior without touching access ACLs.

## 6. Lab: read-only endpoint for one service's status

### 6.1. Practice prerequisites

Use a lab member server with Windows PowerShell 5.1 x64 and an existing `W32Time` service. AD group `CORP\PAM_RemoteRead_Eligible` has been created via the identity management process. The test user is not a local administrator and receives group membership only during the lab window.

Prerequisites prepared beforehand:

- WinRM HTTPS has a listener and matching certificate.
- PAW resolves `app01.corp.example` and can authenticate with Kerberos to the target.
- Firewall opens only needed paths from PAW or broker.
- A recovery administrative path is tested before altering endpoints.
- A collector receives logs and someone verifies log forwarding.
- No existing module, role, or endpoint conflicts with example names.

Code blocks are deployment instructions for a lab machine, not a comprehensive WinRM configuration script. Do not run them on domain controllers. Registering or altering endpoints can affect the WinRM service and active sessions; run within an appropriate maintenance window.

### 6.2. Inspecting current state

Run in Windows PowerShell 5.1 x64 with administrative rights on the lab machine:

~~~powershell
$PSVersionTable.PSVersion

Get-Service -Name WinRM, W32Time

Get-ChildItem -Path WSMan:\localhost\Listener

Get-PSSessionConfiguration | Select-Object Name, Permission

Get-Item -Path WSMan:\localhost\Service\AllowUnencrypted

Get-ChildItem -Path WSMan:\localhost\Service\Auth
~~~

These are baseline configuration and prerequisite checks. Seeing a listener does not prove clients accept the certificate; seeing an endpoint does not prove actual users are properly constrained. Record outputs for post-deployment comparison.

Do not re-enable all of remoting repeatedly as a troubleshooting step: doing so can change endpoint states or rules outside intended targets.

### 6.3. Creating the runtime group and config locations

~~~powershell
$runtimeGroup = 'PAM_RemoteReadRuntime'
$moduleRoot = Join-Path $env:ProgramFiles 'WindowsPowerShell\Modules\CorpPamRemoteRead'
$roleRoot = Join-Path $moduleRoot 'RoleCapabilities'
$configRoot = 'C:\ProgramData\PAM\RemoteRead'
$transcriptRoot = Join-Path $configRoot 'Transcripts'

if (Get-LocalGroup -Name $runtimeGroup -ErrorAction SilentlyContinue) {
    throw 'Runtime group already exists; review its ownership and rights first.'
}

if (Test-Path -LiteralPath $moduleRoot) {
    throw 'Module path already exists; do not overwrite an existing deployment.'
}

if (Get-PSSessionConfiguration -Name 'PAM.RemoteRead' -ErrorAction SilentlyContinue) {
    throw 'Endpoint already exists; use the approved update procedure.'
}

New-LocalGroup -Name $runtimeGroup -Description 'Runtime group for the PAM RemoteRead lab'

New-Item -ItemType Directory -Path $roleRoot -Force | Out-Null
New-Item -ItemType Directory -Path $configRoot -Force | Out-Null
New-Item -ItemType Directory -Path $transcriptRoot -Force | Out-Null

$manifestParameters = @{
    Path = Join-Path $moduleRoot 'CorpPamRemoteRead.psd1'
    ModuleVersion = '1.0.0'
    Description = 'Constrained remote service-state queries'
}
New-ModuleManifest @manifestParameters
~~~

Before the next step, configure and verify NTFS ACLs:

| Location | Managing principal | Required runtime permission |
| --- | --- | --- |
| Module and RoleCapabilities | SYSTEM, designated deployment admins | Read, execute; no modify |
| Endpoint configuration file | Designated deployment group | No modify permission |
| Transcript directory | Log management group, runtime per policy | Sufficient to create and write transcripts |
| Central evidence store | Independent evidence management team | Runtime cannot modify received evidence |

In an isolated lab, Modify can be granted to the runtime group on **only the transcript directory** to verify the write flow:

~~~powershell
$runtimeAccount = '{0}\{1}' -f $env:COMPUTERNAME, $runtimeGroup
$runtimeGrant = '{0}:(OI)(CI)M' -f $runtimeAccount

& icacls.exe $transcriptRoot /grant $runtimeGrant
if ($LASTEXITCODE -ne 0) {
    throw 'Failed to grant transcript write permissions.'
}

Get-Acl -LiteralPath $moduleRoot | Format-List
Get-Acl -LiteralPath $transcriptRoot | Format-List
~~~

Modify here is a simplified lab choice allowing edits or deletions inside that folder. **Do not treat local transcripts as immutable evidence.** In operations, design appropriate write ACLs, offload logs promptly to an independent store, and test scenarios where the runtime or local administrator is compromised. Never open module write permissions to resolve transcript errors.

### 6.4. Creating role capability with a constrained function

~~~powershell
$queryFunction = @{
    Name = 'Get-PamServiceState'
    ScriptBlock = {
        [CmdletBinding()]
        param(
            [Parameter(Mandatory = $true)]
            [ValidateSet('W32Time')]
            [string]$Name
        )

        $service = Microsoft.PowerShell.Management\Get-Service -Name $Name -ErrorAction Stop
        $service | Microsoft.PowerShell.Utility\Select-Object -Property Name, DisplayName, Status
    }
}

$rolePath = Join-Path $roleRoot 'CorpPamRemoteReadRole.psrc'

$roleParameters = @{
    Path = $rolePath
    ModulesToImport = @(
        'Microsoft.PowerShell.Management',
        'Microsoft.PowerShell.Utility'
    )
    VisibleFunctions = 'Get-PamServiceState'
    FunctionDefinitions = $queryFunction
}

New-PSRoleCapabilityFile @roleParameters
~~~

Callers see only the exposed business function along with core commands of a restricted session. The function requires `Name`, accepts only `W32Time`, and returns three properties. Calling `Get-Service` internally does not expose that cmdlet publicly to the user.

The role name is uniquely chosen to reduce collision risk with role capabilities in other modules. The module loads into a privileged execution context; module write rights must be governed as tightly as endpoint modification rights.

### 6.5. Creating and registering the session configuration

~~~powershell
$configPath = Join-Path $configRoot 'PAM.RemoteRead.pssc'

$roleDefinitions = @{
    'CORP\PAM_RemoteRead_Eligible' = @{
        RoleCapabilities = 'CorpPamRemoteReadRole'
    }
}

$configParameters = @{
    Path = $configPath
    SessionType = 'RestrictedRemoteServer'
    LanguageMode = 'NoLanguage'
    RunAsVirtualAccount = $true
    RunAsVirtualAccountGroups = @($runtimeGroup)
    TranscriptDirectory = $transcriptRoot
    RoleDefinitions = $roleDefinitions
}

New-PSSessionConfigurationFile @configParameters

if (-not (Test-PSSessionConfigurationFile -Path $configPath)) {
    throw 'Invalid session configuration file.'
}

Register-PSSessionConfiguration -Name 'PAM.RemoteRead' -Path $configPath -Force

Get-PSSessionConfiguration -Name 'PAM.RemoteRead' | Format-List Name, Permission
~~~

Configuring the virtual account group prevents the runtime from receiving default administrative groups. If querying the service is denied by the lab machine's baseline, check service object permissions and runtime config; do not make the user an administrator just to turn tests "green."

`Test-PSSessionConfigurationFile` checks file validity, not whether the role meets least privilege. Effective permissions must be tested with real identities after the JIT group is activated. Session configurations and transcripts are covered in [JEA Session Configurations](https://learn.microsoft.com/en-us/powershell/scripting/security/remoting/jea/session-configurations).

### 6.6. Testing from PAW with an authorized identity

Sign in to the PAW using the operational identity holding temporary privilege. Old logon sessions or tickets may not reflect group changes; check according to your environment's token-refresh mechanism.

~~~powershell
$sessionOptions = New-PSSessionOption -IdleTimeout 300000

$sessionParameters = @{
    ComputerName = 'app01.corp.example'
    ConfigurationName = 'PAM.RemoteRead'
    Authentication = 'Kerberos'
    UseSSL = $true
    SessionOption = $sessionOptions
}

$session = $null

try {
    $session = New-PSSession @sessionParameters

    $session | Select-Object Id, InstanceId, ComputerName, ConfigurationName, State

    Invoke-Command -Session $session -ScriptBlock {
        Get-Command
    }

    Invoke-Command -Session $session -ScriptBlock {
        Get-PamServiceState -Name 'W32Time'
    }
}
finally {
    if ($null -ne $session) {
        Remove-PSSession -Session $session
    }
}
~~~

Business output must contain only `W32Time` status. Additional remoting properties added by PowerShell to identify object origin may appear. Either stopped or running service status is a valid test outcome; the lab does not alter service state.

`IdleTimeout 300000` requests a 5-minute idle timeout from the client within server-allowed limits. It is not a 5-minute cap on total session lifetime and does not enforce a 20-minute JIT window. Server-side limits and separate revocation mechanisms are required.

The `finally` block cleans up the session created by this script while the execution path remains active. It does not guarantee execution if the PAW shuts down abruptly, does not clean up other clients' sessions, and does not replace target-side session handling.

### 6.7. Denial testing

Create new test sessions and execute each probe separately to isolate root causes:

~~~powershell
$session = New-PSSession @sessionParameters

try {
    Invoke-Command -Session $session -ScriptBlock {
        Get-PamServiceState -Name 'WinRM'
    }
}
finally {
    Remove-PSSession -Session $session
}
~~~

The request above must be denied due to a value outside `ValidateSet`. Continue testing with separate sessions:

- Call `Get-Service -Name W32Time` directly: cmdlet is not exposed.
- Call `Get-PamServiceState -Name '*'`: wildcard is rejected.
- Call function omitting `Name`: must not return a list of all services.
- Attempt unexposed read-only commands such as `Get-Process`: must be denied.
- Use someone outside the authorized group: must not execute the task.
- Use a network source outside PAW or broker: blocked per network policy.
- Test general-purpose endpoints with the same identity: must not get a full admin shell.

Do not use commands altering admin groups or stopping real services as your initial "denial test." Misconfiguration could let that test succeed and cause unintended changes. Stronger boundary-breaking tests require dedicated environments and rollback plans.

## 7. JIT must cover active running sessions

There are three distinct milestones:

- Approval period expires in PAM.
- Identity is no longer eligible to create new sessions.
- All related sessions and tasks have terminated or been revoked.

These three milestones do not coincide automatically. Removing someone from an AD group does not guarantee tokens of already-created sessions vanish. Revoking membership also does not alter rights inside an existing session or still-valid ticket in ways an administrator might assume.

| Time | Action | What to observe |
| --- | --- | --- |
| T0 | Grant privilege for 20 minutes | Ticket, approver, source, and target |
| T0 + 2 min | Open JEA session, run allowed command | Corresponding session and transcript |
| T0 + 20 min | Privilege expires | Log revocation, block new sessions per SLA |
| Post-expiry | Continue trying on old session | Old session handled per policy |
| Post-handling | Attempt reconnect, reconcile tasks | No execution continues past window |

If the system only blocks new connections, document that exact capability in the design and backlog. Do not report "instant revocation" when tests on an old session still succeed.

Normal client-side closure uses `Remove-PSSession`. However, `Get-PSSession` with no parameters reflects only sessions known in the current client context; empty output does not prove zero sessions remain on the target machine. Target-side or broker-side session inventory and termination mechanisms with adequate management scope are needed.

Windows PowerShell also supports disconnected sessions: some sessions and commands can keep running on the server after the client disconnects. Closing a terminal or cutting network connectivity is not proof all tasks stopped. See [about_Remote_Disconnected_Sessions](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_remote_disconnected_sessions?view=powershell-7.5).

When compromise is suspected:

1. Block new grants and isolate source or target per response plan.
2. Identify related sessions, execution identities, processes, and tasks.
3. Use tested target-side or broker-side admin mechanisms to terminate exact sessions.
4. Inspect tasks detached from sessions and persistent changes created.
5. Handle compromised credentials or identities per secret management procedures.
6. Confirm reconnecting and continuing execution are blocked; store evidence.

An endpoint can be disabled in emergencies:

~~~powershell
Disable-PSSessionConfiguration -Name 'PAM.RemoteRead' -Force
~~~

This is an administrative action that can affect services and sessions and requires a recovery path. [Disable-PSSessionConfiguration](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/disable-pssessionconfiguration) disables the configuration to prevent session creation. Do not rely solely on this command's output to certify all previously launched processes ended.

## 8. Second hop and credential control

Suppose an operator goes from PAW A to application server B. From B, a script reads files or calls services on machine C. This is the second-hop problem: authentication rights to B do not automatically become authority to access C on the user's behalf.

For example, reading local service status succeeds, yet a diagnostic script reading `\\files01\diagnostics\config.json` is denied. Before "fixing authentication," ask whether the task genuinely needs access to C inside an interactive session.

| Need | Handling direction | Control points |
| --- | --- | --- |
| Need only approved configs | Stage data locally via deployment | Source, data integrity |
| Need to run task on C | Direct approved task to C | Separate permissions and evidence for C |
| Service needs network resource | Dedicated runtime identity, possibly gMSA | Resource scope, machines allowed to use identity |
| Delegation mandatory | Design per protocol and specific trust | Supportability, scope, testing |

CredSSP can solve some cases by passing credentials to an intermediate machine, yet it increases risk if that machine is compromised. Do not enable CredSSP broadly to fix every access error. KCD or RBCD are also not automatic fixes for every WinRM second-hop path; check protocols and support limits. See [Making the second hop in PowerShell Remoting](https://learn.microsoft.com/en-us/powershell/scripting/security/remoting/ps-remoting-second-hop).

If the endpoint uses a gMSA to call C, resources on C see the gMSA identity by design rather than individual operators. In that case, linking transcripts, tickets, and initiators is a mandatory part of auditing.

Do not put passwords, tokens, or private keys into scripts, command-line arguments, or transcripts for convenience. For vault-fetched credentials, determine where they are decrypted, which processes see them, their lifetime, and post-use revocation or rotation mechanisms.

## 9. Evidence and detecting out-of-policy access

### 9.1. Evidence chain that must link together

An access record must let reviewers answer:

> Which ticket allowed which person, from which device, onto which machine, using which endpoint, under which runtime identity, performing which actions, and ending when?

Fields to collect include:

- Request ID, ticket, justification, approver, and access window.
- Initiating identity, source device, and source address.
- Target machine, engine, transport, endpoint, and session identifier if present.
- Runtime identity, operation, policy-compliant parameters, and outcome.
- Creation, termination, expiration, revocation, and retry-test timestamps.
- Endpoint configuration, role capability, and module versions.
- Evidence location, collector receipt timestamp, and integrity status.

Do not assume Request ID automatically appears in every WinRM event. If the product does not propagate IDs end-to-end, design reconciliation from real sources and document confidence levels. User-entered free-text notes are supplementary data, not authoritative grant evidence.

### 9.2. Complementary log layers

For Windows PowerShell 5.1, useful sources include WinRM logs, `Microsoft-Windows-PowerShell/Operational`, Security logs per audit policy, JEA transcripts, and managed-resource logs.

Script Block Logging can record event 4104 when enabled. Windows PowerShell 5.1 and PowerShell 7 have respective logging channels and configs to check; never use one engine's channel name to conclude the other engine had no activity. Logging can also capture sensitive data, so control read access and protect data. See [about_Logging for Windows PowerShell 5.1](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_logging?view=powershell-5.1).

Example local diagnostic query on a lab machine from a valid administrative context:

~~~powershell
$since = (Get-Date).AddMinutes(-30)

Get-WinEvent -FilterHashtable @{
    LogName = 'Microsoft-Windows-WinRM/Operational'
    StartTime = $since
} -MaxEvents 30 | Select-Object TimeCreated, Id, ProviderName, Message

Get-WinEvent -FilterHashtable @{
    LogName = 'Microsoft-Windows-PowerShell/Operational'
    Id = 4104
    StartTime = $since
} -MaxEvents 30 | Select-Object TimeCreated, Id, Message
~~~

Empty results can stem from disabled policy, unforwarded logs, wrong query time range, or missing read permissions. They do not prove zero sessions occurred. Transcripts are also not immutable records of every OS event, side effect, or data exfiltration attempt.

To inspect a person's effective permissions on an endpoint, administrators can run:

~~~powershell
Get-PSSessionCapability -ConfigurationName 'PAM.RemoteRead' -Username 'CORP\pam.reader01'
~~~

Results must be reconciled with JIT groups and actual sessions, especially right after membership changes. Auditing rights and linking connecting users to execution accounts are covered in [Auditing and Reporting on JEA](https://learn.microsoft.com/en-us/powershell/scripting/security/remoting/jea/audit-and-report).

### 9.3. Signals worth monitoring

Detections should map to specific policies rather than merely alerting "PowerShell ran":

| Signal | Reason to review | Reconciliation data |
| --- | --- | --- |
| Source outside PAW connects to admin port | Possible out-of-band path | Firewall, device, authentication |
| Read role uses general-purpose endpoint | Wrong privileges or alternate access path | Endpoint ACL, groups, session logs |
| Authentication outside baseline | Uncontrolled exception | Config, authentication events |
| Operations past privilege deadline | Revocation did not cover session | JIT, target-side sessions, transcripts |
| Role or module changed outside deployment window | Action boundary may have shifted | Hash, modifier, config management |
| Session exists yet collector received no evidence | Visibility gap | Agent health, queues, disk capacity |

For high-privilege administrative paths, define explicitly whether broken logging halts new session grants or permits continuation under specific exceptions. Decisions must be tested and documented rather than letting operators broaden rights when errors occur.

## 10. Layer-by-layer troubleshooting

| Symptom | Possibilities to check | Approach |
| --- | --- | --- |
| Cannot reach port | Firewall, listener, network | Check exact source, target, port |
| TLS error | Name, cert expiry, trust, private key | Fix certificate or listener |
| Kerberos fails | DNS, time, SPN, trust, DC | Keep intended auth method, inspect domain |
| Access denied before session creation | Endpoint ACL, groups, token | Verify actual identity and grant |
| Session opens but function missing | Mapping, module, capability name | Review config and module read rights |
| Function denied resource access | Runtime rights or service ACL | Inspect run-as and least privilege |
| Out-of-scope commands run | Broad role or cumulative rights | Check membership and effective capability |
| No transcript | Folder ACL, disk space, config | Check local storage and collector |
| JIT expired yet session runs | Surviving session or token | Revoke session, measure latency |

One person can receive multiple roles via nested groups or multiple mappings. Effective permissions can be broader than the single role an implementer is inspecting. Review actual combined permissions, not just one `.psrc` file.

On failure, apply the smallest change at the exact failing layer. Do not simultaneously open firewalls, add TrustedHosts, and grant administrator: doing so destroys root-cause diagnosis while creating admin paths exceeding approved scope.

## 11. Operational scenario: reading status then requesting remediation

An employee is approved for the RemoteRead role to investigate a time-sync alert on `app01`. Results show W32Time is stopped. The employee requests adding machine-reboot rights because that is how they previously handled similar incidents.

Task-based analysis:

1. Granted privileges support only status reads; they do not imply machine modification rights.
2. Rebooting the entire machine affects applications and users, far broader than the issue under investigation.
3. Before granting new rights, verify root cause, dependencies, and change workflows.
4. If remediation is approved, use a separate constrained operation with pre- and post-checks.
5. If different credentials are needed, retrieve them through identity and vault workflows rather than borrowing a colleague's account.
6. After handling, verify outcome and revoke supplemental privileges per the granted window.

The closure record should document initial request, read result, remediation decision, approver, actual operation, post-change state, and revocation evidence. A transcript showing `Get-PamServiceState` does not prove subsequent changes were also approved.

## 12. Acceptance criteria

A Remote PowerShell control deployment meets lesson goals when proven in a test environment:

- Correct identity, from correct source, enters correct endpoint, and executes assigned operations.
- Out-of-scope identities or sources are denied.
- Out-of-list parameters, unexposed commands, and general-purpose endpoints do not grant capabilities beyond the task.
- Runtime holds needed resource permissions without receiving unexpected broad privileges.
- Business users cannot modify endpoint configurations, modules, or role capabilities.
- JIT duration is tested for both new connections and active existing sessions.
- Disconnect, timeout, session closure, and revocation are distinguished by observed outcomes.
- Ticket, initiator, runtime identity, operation, and outcome reconcile in the evidence store.
- Logging loss, config changes, auth errors, and second hops have clear handling procedures.
- Recovery paths are tested when disabling or updating endpoints.

Managing remote PowerShell in PAM means managing the entire execution-privilege lifecycle. Control strength is demonstrated through operation scope, revocation capability, and reconcilable evidence.
