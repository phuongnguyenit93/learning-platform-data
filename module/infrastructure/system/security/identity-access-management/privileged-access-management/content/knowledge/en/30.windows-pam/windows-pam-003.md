# Protected Users

## 1. Objectives and usage scenarios

A Windows administrative account may have a strong password and still be abused if authentication material appears on a compromised machine. Therefore, protecting privileged accounts is not only keeping password secrets in a vault; it also requires controlling how the account authenticates, where it is used, and what authentication artifacts remain after the session ends.

In Active Directory Domain Services (AD DS), **Protected Users** is a security group used to apply authentication restrictions to user accounts. The group does not grant additional administrative permissions. Accounts still need separate authorization for the machines, services, and tasks the user must perform. This is a credential protection layer in Windows PAM design. [Microsoft Learn — Protected Users](https://learn.microsoft.com/en-us/windows-server/security/credentials-protection-and-management/protected-users-security-group).

After this lesson, learners can:

- Distinguish credential protection from privilege granting and session management.
- Evaluate whether an individual administrative account is suitable for inclusion in the group.
- Prepare testing with evidence, stop criteria, and a recovery path.
- Read authentication outcomes rather than merely checking membership.
- Integrate the change into a PAM workflow with owners, approvals, and exception tracking.

**Recurring scenario:** an enterprise uses the `corp.example` domain, administrative machine `PAW01`, target machine `SRV01`, and individual administrative account `adm.pam.lab`. The PAM team wants to protect this account without disrupting operational workflows. Machine and account names in this lesson are lab data only.

## 2. Mechanisms to understand

### 2.1. Two enforcement points

Both the logon machine and the domain controller (DC) must be evaluated together, because looking only at the group list does not indicate whether the entire authentication path is protected.

| Enforcement point | Key restrictions |
| --- | --- |
| Logon machine supporting the feature | Restricts caching credentials for WDigest, CredSSP, NTLM, and long-term Kerberos keys; does not create a verifier for offline logon. |
| DC in a domain meeting requirements | Blocks NTLM, DES/RC4 in Kerberos preauthentication, and delegation; TGT has a four-hour initial limit. |

Client-side logon-machine protections take effect when the user signs in anew. Do not treat adding the group as proof that existing sessions have changed. [Microsoft Learn — Protected Users mechanisms](https://learn.microsoft.com/en-us/windows-server/security/credentials-protection-and-management/protected-users-security-group).

The operational consequence is that a clear test boundary must be set: change membership, wait for domain data consistency, close old lab sessions, sign in again, and then perform the task. Reusing an administrative window opened before the change will not accurately reflect the state being verified.

### 2.2. Four hours is not the privilege grant duration

A TGT is the Kerberos ticket used in the process of requesting service tickets. For Protected Users, TGT lifetime and renewal capability are bounded at 240 minutes. [Microsoft Learn — TGT limits](https://learn.microsoft.com/en-us/windows-server/security/credentials-protection-and-management/protected-users-security-group).

Do not use this value as a PAM session termination timer. Operational design must distinguish:

- Duration approved for performing the change.
- Duration the account holds permissions on resources.
- Duration the authentication ticket remains usable.
- Duration the application session or connection remains alive.

If the business requirement is "configuration modification rights expire after 30 minutes," design the corresponding privilege revocation and session handling mechanisms. Do not infer that behavior from TGT lifetime.

### 2.3. Protecting credentials does not mean protecting all actions

In this lesson's threat model, an active administrative session remains a sensitive asset. PAM workflows must control tasks and target machines even when the authentication path meets requirements.

For example, an operator allowed to modify one service might accidentally run an out-of-scope script. Protected Users membership is not a script approval mechanism. Least privilege, command restrictions, change management, and session observation must be combined according to actual need.

## 3. Prerequisites and account scope

### 3.1. Platform and AES keys

Before rollout, confirm domain functional level Windows Server 2012 R2 or later, supported client platforms, and usable AES keys on the account. For older or domain-migrated accounts, check password-change history; changing algorithm flags does not automatically generate missing keys. [Microsoft Learn — configuring protected accounts](https://learn.microsoft.com/en-us/windows-server/security/windows-authentication/how-to-configure-protected-accounts).

These are three separate questions:

1. Which algorithms does policy allow?
2. Does the account actually possess the corresponding key material?
3. What did the specific authentication event under review use?

Do not infer the third answer from a configuration snapshot. If a password change is part of the plan, coordinate with the vault and credential management process; do not write passwords into scripts or test records.

### 3.2. Select user accounts, not every privileged principal

Do not add service accounts or computer accounts to Protected Users. Microsoft also warns that adding all privileged accounts to the group indiscriminately can cause the administrative team to lose access paths. [Microsoft Learn — account selection](https://learn.microsoft.com/en-us/windows-server/security/windows-authentication/how-to-configure-protected-accounts).

Suggested classification for the lab:

| Identity type | Deployment decision |
| --- | --- |
| Individual administrative account, interactive tasks inventoried | Candidate for pilot. |
| User account running services or scheduled tasks | Separate identity responsibilities before further evaluation. |
| Service account, gMSA, or computer account | Design separate protection mechanisms per identity type. |
| Emergency recovery account | Evaluate inside break-glass design; do not include in bulk waves. |
| Administrative account without clear owner or purpose | Complete inventory before altering authentication. |

This table is a rollout organization approach, not a default Windows permission list. The PAM team is responsible for identifying owners and consequences if each account becomes unusable.

### 3.3. Inventory actual working paths

For `adm.pam.lab`, list both common tasks and rare but critical ones:

- Administrative tools, source machines, target machines, and connection names.
- Paths via jump hosts, proxies, or PAM intermediaries.
- Operations accessing a second resource from a remote session.
- Legacy applications, scripts, and periodic tasks inadvertently sharing the identity.
- Long shifts, DC connectivity loss, and recovery procedures.

Do not ask only "can the account log on?". The question to answer is "can the operator complete the exact approved tasks through the exact protected path?".

## 4. Placing Protected Users in PAM architecture

A reference rollout flow:

```mermaid
flowchart LR
    A[Inventory accounts and tasks] --> B[Approve least privilege]
    B --> C[Select administrative machine and path]
    C --> D[Verify Protected Users]
    D --> E[Execute approved session]
    E --> F[Revoke privilege and reconcile evidence]
```

Protected Users sits in the identity verification and authentication step. Other steps require their own mechanisms:

| PAM need | Component to design |
| --- | --- |
| Who can do what | Scoped permission groups, ACLs, and roles. |
| When privileges can be used | Approvals, JIT, and privilege expiration mechanisms. |
| Which tasks can run | JEA or appropriate task-restriction mechanisms. |
| How credentials are stored and changed | Vault, owner, and rotation workflows. |
| Whether the session complies | Logs, monitoring, recording when needed, and change reconciliation. |
| When the admin path fails | Drilled recovery and break-glass runbooks. |

### 4.1. Restricting where accounts are used

If the goal is to allow an administrative group to use only selected administrative machines, evaluate Authentication Policies and Authentication Policy Silos. These mechanisms apply authentication conditions by account, device, and service; they add a different control dimension from Protected Users membership. [Microsoft Learn — Authentication Policies and Silos](https://learn.microsoft.com/en-us/windows-server/security/credentials-protection-and-management/authentication-policies-and-authentication-policy-silos).

A practical recommendation is to document two decisions separately in the design record: which mechanism protects the account, and where it is permitted to be used. Avoid merging two decisions into one "security enabled" checkbox.

### 4.2. RDP and paths through an intermediary

For RDP, identify the actual connection mode. Do not infer that all connections succeed or fail simply from the name "RDP."

Remote Credential Guard is an option to evaluate separately: it uses Kerberos and redirects authentication requests back to the source device instead of sending credentials to the target machine. It has deployment prerequisites and does not allow NTLM fallback. [Microsoft Learn — Remote Credential Guard](https://learn.microsoft.com/en-us/windows/security/identity-protection/remote-credential-guard).

In the lab, test the exact client version, target machine policy, and path through the planned PAM product. If an intermediary creates a Windows session using a different identity, evidence from `adm.pam.lab` is not enough to conclude the final session is protected. You must trace the actual identity at every hop.

## 5. Preparing a recoverable pilot

The commands below are examples to run in an authorized AD lab. They do not create accounts or grant administrative privileges on their own. Do not run the entire contents as a single script: inspect the output of each step before continuing.

Preparation:

- A lab administrative account with clear test tasks.
- An operator or operational account modifying membership independently of the test object.
- AD read and group-modification permissions granted per task.
- Active Directory PowerShell tools on the administrative machine.
- Connectivity to a DC and appropriate log access.
- A verified recovery plan before closing the active administrative session.

### 5.1. Collecting baseline information

```powershell
Import-Module ActiveDirectory

$pamDc = 'dc01.corp.example'
$pamAccount = 'adm.pam.lab'

$pamDomain = Get-ADDomain -Identity 'corp.example' -Server $pamDc

$pamUserQuery = @{
    Identity   = $pamAccount
    Server     = $pamDc
    Properties = @(
        'Enabled', 'PasswordLastSet', 'MemberOf',
        'msDS-SupportedEncryptionTypes'
    )
}
$pamUser = Get-ADUser @pamUserQuery

$pamDomain |
    Select-Object DNSRoot, DomainMode, DomainSID

$pamUser |
    Select-Object SamAccountName, SID, Enabled, PasswordLastSet,
                  msDS-SupportedEncryptionTypes, MemberOf
```

`Get-ADDomain` allows selecting the domain and DC used for the query; output includes attributes such as DomainMode and DomainSID. [Microsoft Learn — Get-ADDomain](https://learn.microsoft.com/en-us/powershell/module/activedirectory/get-addomain?view=windowsserver2025-ps).

Save relevant outputs to the change record per internal policy. For each value, record both timestamp and queried DC. In particular, do not rely solely on `msDS-SupportedEncryptionTypes` to prove an actual authentication used AES.

### 5.2. Identifying the right group

The RID of Protected Users is `525`. Using the domain SID combined with the RID avoids relying on display names across different environments. [Microsoft Learn — group attributes](https://learn.microsoft.com/en-us/windows-server/security/credentials-protection-and-management/protected-users-security-group).

```powershell
$pamProtectedSid = '{0}-525' -f $pamDomain.DomainSID.Value
$pamGroup = Get-ADGroup -Identity $pamProtectedSid -Server $pamDc

$pamGroup |
    Select-Object Name, SID, DistinguishedName

Get-ADGroupMember -Identity $pamGroup.DistinguishedName -Server $pamDc |
    Select-Object Name, SamAccountName, ObjectClass, SID
```

The operator inspects the output before making changes. If the domain or SID does not match the pilot record, stop here to correct locating information; do not search for a similarly named group and continue.

### 5.3. Previewing and then adding the right account

```powershell
$pamMembershipChange = @{
    Identity = $pamGroup.DistinguishedName
    Members  = $pamUser.DistinguishedName
    Server   = $pamDc
}

Add-ADGroupMember @pamMembershipChange -WhatIf

# Run only after verifying the exact lab group and account.
Add-ADGroupMember @pamMembershipChange -Confirm

Get-ADGroupMember -Identity $pamGroup.DistinguishedName -Server $pamDc |
    Where-Object { $_.SID.Value -eq $pamUser.SID.Value } |
    Select-Object SamAccountName, SID
```

`Add-ADGroupMember` supports specifying group, members, and DC; `-WhatIf` previews the operation. [Microsoft Learn — Add-ADGroupMember](https://learn.microsoft.com/en-us/powershell/module/activedirectory/add-adgroupmember?view=windowsserver2025-ps).

Readback here proves the membership change on the selected DC. To test behavior, proceed with a fresh logon and identify which DC actually participates in authentication. If replication status is unclear, do not use a contradictory test attempt to conclude the mechanism is disabled.

## 6. Testing behavior and collecting evidence

### 6.1. Checking session context

In a new session of the lab account on `PAW01`:

```powershell
whoami
whoami /groups
klist tgt
klist
```

`klist` displays Kerberos tickets for the current session; `klist tgt` views the TGT, including timing information. Verify you are checking the right logon session, especially when multiple windows run under different identities. [Microsoft Learn — klist](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/klist).

Recommended evidence includes username, source machine, logon timestamp, and ticket start and end times. Do not copy sensitive session data to unmanaged channels.

Do not use `klist purge` as a default step in production. This command deletes tickets for the selected session and can disrupt access. Signing out and signing back in within a controlled lab session usually creates an easier-to-reconcile test boundary. [Microsoft Learn — impact of klist purge](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/klist).

### 6.2. Recommended test matrix

This is a lesson-proposed matrix for a pilot, to be adapted to actual tasks:

| ID | Test | Evidence to retain |
| --- | --- | --- |
| P1 | New logon from the selected administrative machine. | Identity, effective membership, DC, and timestamps. |
| P2 | Perform an authorized task against a valid service name. | Task completion, correct resource, and observed protocol. |
| P3 | Attempt an old path confirmed in lab to depend on NTLM. | Corresponding error, client and DC logs, no infinite retry loop. |
| P4 | Test multi-hop operations required for operations. | Identity at each hop and the first step differing from expectations. |
| P5 | Test a long-shift scenario. | Tickets and application behavior around re-authentication boundaries. |
| P6 | Drill recovery of the lab account. | Recorded operation, membership readback, and new logon result. |

For P3, there is no need to generate attack traffic or capture hashes. The purpose is to verify whether the old usage path still meets requirements after the change. Choose dedicated test resources to avoid affecting real accounts.

Do not use connecting by IP address as sole proof of a protocol. Record how the application connects, the service name, and actual logs; do not equate address syntax with authentication conclusions.

### 6.3. Reading authentication logs

Event 4768 on a DC relates to TGT requests/issuance. On systems with newer schemas, additional fields on available keys and preauthentication may appear. Do not treat the TGT's `TicketEncryptionType` alone as full proof of the user's long-term keys; distinguish ticket, session key, and preauthentication fields. [Microsoft Learn — Event 4768](https://learn.microsoft.com/en-us/windows/security/threat-protection/auditing/event-4768).

Event 4776 helps identify credential validation via NTLM; for domain accounts, the authoritative validator is the DC. This event does not by itself supply the full target machine of the connection chain. [Microsoft Learn — Event 4776](https://learn.microsoft.com/en-us/windows/security/threat-protection/auditing/event-4776).

Example querying a narrow time window on the selected DC:

```powershell
$pamSince = (Get-Date).AddMinutes(-20)

Get-WinEvent -ComputerName $pamDc -FilterHashtable @{
    LogName   = 'Security'
    Id        = 4768, 4771, 4776
    StartTime = $pamSince
} -ErrorAction Stop |
    Select-Object TimeCreated, MachineName, Id, Message
```

This example is for lab investigation, not a production automated parser. The querying machine must be permitted to read logs remotely, connectivity must work, and relevant auditing must be configured. When building parsers, read XML fields by name and event version rather than fixed positions in the Message string.

Feature-related channels can be viewed with:

```powershell
Get-WinEvent -ListLog '*ProtectedUser*' |
    Select-Object LogName, IsEnabled, RecordCount
```

Operations should verify channel existence and collection status before the pilot. "No events seen" is only an observation; rule out wrong machine, wrong time range, disabled logging, or missing test attempts before drawing conclusions.

### 6.4. Template for recording a test

```text
Change: PAM-LAB-017
Account: CORP\adm.pam.lab
Source machine: PAW01
Target resource: SRV01.corp.example
Tool / connection mode: <record exactly>
Start and end timestamps: <with timezone>
Observed DC: <DC name>
Approved task: <action and scope>
Application outcome: <success / failure>
Authentication evidence: <events, fields, tickets of the exact session>
Conclusion: <pass / fail / insufficient evidence>
Reconciler: <test owner>
```

The record must link the application action to the authentication observation. Two screenshots lacking matching account, machine, and timestamp do not form a trustworthy evidence chain.

## 7. Layer-by-layer troubleshooting

When a task fails after a pilot, do not assume the cause is a wrong password or a broken PAM system. First reconstruct the path:

```text
Identity -> source machine -> tool -> service name ->
authenticating DC -> target machine -> authorized task
```

Then check in order to avoid changing multiple factors at once:

| Symptom | Question to answer | Remediation direction |
| --- | --- | --- |
| Cannot sign in anew | Right account, right domain, key prerequisites met, and DC reachable? | Reconcile failure against logs; use prepared recovery path. |
| Signed in, but one tool fails | Which authentication path is that tool using? | Compare configuration and logs of that tool with passing tests. |
| Only operations via jump host fail | Did the identity change at the intermediate hop? | PAM team traces the session end-to-end. |
| Second step of multi-hop task fails | Does it depend on delegation or another identity? | Redesign the task path; do not open broad permissions just to test. |
| Results differ across machines | Differences in policy, old session, DC, or tool version? | Tabulate differences and re-test one controlled change. |
| Error after long working hours | How does failure time relate to tickets and app sessions? | Determine re-authentication behavior for that exact task. |

A helpful investigative rule is to keep three conclusions separate: error identified, fixed in lab, and enough evidence for broad rollout. Do not promote a conclusion just because the latest attempt succeeded.

### Analysis example

Suppose the pilot has three observations:

1. Task from `PAW01` to `SRV01` completed.
2. Task through intermediary `JUMP01` failed.
3. Current records do not document which identity the intermediary uses on the target machine.

There is not yet enough basis to conclude the entire PAM path is compatible or incompatible. The next step is to record the session configuration and identity at `JUMP01`, then collect evidence for the same task. If the intermediary changes the identity, that identity must be evaluated separately.

In this situation, adding admin privileges to the account or removing the whole team from the group does not resolve the evidence gap.

## 8. Recovery and exception management

Recovery must be part of the pre-pilot plan. The executor needs an independent administrative session that remains usable, a change record, and a specific account scope.

Example previewing and then removing the exact lab account:

```powershell
# Run from the prepared independent administrative session.
$pamMembershipRollback = @{
    Identity = $pamGroup.DistinguishedName
    Members  = $pamUser.DistinguishedName
    Server   = $pamDc
}

Remove-ADGroupMember @pamMembershipRollback -WhatIf
Remove-ADGroupMember @pamMembershipRollback -Confirm

Get-ADGroupMember -Identity $pamGroup.DistinguishedName -Server $pamDc |
    Where-Object { $_.SID.Value -eq $pamUser.SID.Value } |
    Select-Object SamAccountName, SID
```

`Remove-ADGroupMember` supports removing members by exact identity; preview and confirmation options help reconcile the operation. [Microsoft Learn — Remove-ADGroupMember](https://learn.microsoft.com/en-us/powershell/module/activedirectory/remove-adgroupmember?view=windowsserver2025-ps).

If the filtered result is empty, verify that the query actually succeeded. Then check relevant DCs per the replication plan and test a new session. Do not treat removing membership as proof that every state of old sessions has been restored immediately.

For extended exceptions, records should include:

- Business task to maintain and accountable owner.
- Evidence of incompatibility.
- Affected accounts and resources.
- Temporary risk-reduction measures, such as narrowing source machines or privilege scope.
- Expiration date and dependency-removal plan.
- Criteria to return the account under protection.

If there are signs credentials were exposed, handle via incident response procedures. Changing membership only alters group configuration; it does not replace investigation, disabling access, or rotating credentials per incident assessment.

## 9. Scaling deployment and operations

After a successful pilot, the PAM team can sequence waves by task path rather than solely by account count. For example: admin groups using the same source machine and tools go first; groups with multiple hops or legacy app dependencies go later.

Each wave should have a tracking table:

| Field | Purpose |
| --- | --- |
| Account and owner | Know who is accountable before and after the change. |
| Tested tasks | Avoid generalizing from one tool to all work. |
| Source machine, target machine, intermediary | Preserve access-path structure. |
| Outcome and evidence reference | Allow others to verify conclusions. |
| Exceptions and expiration date | Prevent temporary workarounds from becoming permanent config. |
| Last verification time | Identify stale evidence after system changes. |

Recommended operational metrics include percentage of accounts with owners, percentage of task paths verified, and number of overdue exceptions. Membership percentage is meaningful only with the right denominator and behavioral evidence.

When changing the PAM product, RDP client version, administrative machine, or access flow, determine which tests must be re-run. Evidence from an old architecture does not automatically prove the new architecture retains the same protective properties.

## 10. Self-practice exercises

### Exercise: deciding whether to expand the pilot

The operations team reports:

- Lab account appeared in the right group on the selected DC.
- One direct administrative task completed.
- Path through the intermediary used in production has not been tested.
- Recovery has not been drilled.
- Screenshot of `klist` exists, but does not record which session it belonged to.

Write the deployment decision and the list of missing evidence.

**Solution hint:** do not expand based solely on these facts. Require tying the ticket screenshot to the exact session, testing the intermediary path, and drilling recovery. A successful direct task is useful evidence for that exact path, not certification for all access paths.

### Self-check questions

1. Why does membership not prove an account has least privilege?
2. Which time boundaries must be distinguished when designing an approved session?
3. Why must user accounts running scheduled tasks be inventoried before the pilot?
4. When a task through a jump host fails, at which hops do you need to know the identity?
5. What context does an event or screenshot need to become usable evidence?
6. After membership rollback, what must be verified before concluding recovery is complete?

**Answer guidance:** explain using specific accounts, tasks, source machines, target machines, sessions, and timestamps. A good PAM design must link intended policy with observed behavior and have an accountable owner for both.

## 11. Takeaways

Protected Users is an authentication protection layer for user accounts in AD DS. To use it effectively in Windows PAM, select the right identities, test the right access paths, retain evidence of new sessions, and prepare recovery before expanding.

The goal of deployment is not merely adding members to a group. The goal is for administrators to perform the right work through a verified access path, with appropriate privileges, observability, and procedures to handle changing operational conditions.
