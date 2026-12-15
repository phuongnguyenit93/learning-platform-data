# Enterprise Admin control

## 1. Lesson objectives

Enterprise Admins (EA) is a privileged group in Active Directory Domain Services (AD DS) with impact across the entire forest. Controlling this group is not merely reducing the number of people listed as members. A Privileged Access Management (PAM) design must control who can receive the privilege, who can grant it, where it can be used from, for how long, and what evidence proves the privilege has been revoked.

After this lesson, you will be able to:

- Distinguish Enterprise Admins from Domain Admins, Schema Admins, and Microsoft Entra ID administrative roles.
- Inventory direct members, nested members, and indirect control paths.
- Design a request-based, independently approved, time-bound privilege-granting workflow.
- Combine separate administrative accounts, trusted administrative machines, a vault, and session monitoring.
- Verify revocation of both membership and active sessions.
- Collect evidence for forest-level auditing and incident response.

The scope of this lesson is organization-managed AD DS. Examples use the hypothetical forest `corp.example`, root domain `corp.example`, and child domain `vn.corp.example`.

## 2. What does Enterprise Admins control?

### 2.1. Group location and identity

Enterprise Admins resides in the forest root domain. In modern AD DS, it is a universal security group; the group's RID is `519`. The full SID is formed from the root domain's SID plus this RID:

```text
<RootDomainSID>-519
```

Display names can be changed or localized. Inventory and alerting systems should identify the group by SID rather than only comparing the string `Enterprise Admins`. Location, scope, and RID are described in [Microsoft's AD DS protocol documentation](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-adts/7799841e-1963-46cd-99f3-99dfa2e4dab2).

Do not take a child domain's SID and append `-519` to look for EA. Doing so does not identify the forest's Enterprise Admins group.

### 2.2. Distinguishing groups and roles

| Group or role | Scope of concern | Meaning for PAM design |
| --- | --- | --- |
| Enterprise Admins | Forest-level changes and administrative capabilities | Activate only when the work truly requires this privilege |
| Domain Admins | Broad administrative privileges within a single domain | Do not substitute with EA merely for convenience |
| Schema Admins | Schema modification operations granted to the group | Evaluate need and approval workflow separately |
| Administrators in a domain | Strong privileges over the domain and domain controllers | Verify membership and effective permissions |
| Local Administrators on a member server | Administration of one machine or machine group | Use appropriate delegation or server/endpoint PAM |
| Global Administrator in Microsoft Entra ID | Role in an Entra ID tenant | Not identical to AD DS EA |

This table describes operational scope; it does not assert that these groups are absolute isolation boundaries. A strong privilege in one domain can create broader impact paths depending on configuration and trust relationships.

EA is added by default to the Administrators group of each domain in the forest. Microsoft describes EA as a group intended for certain forest-level changes; well-designed delegation reduces the need to use this group. See [Privileged Accounts and Groups in Active Directory](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/plan/security-best-practices/appendix-b--privileged-accounts-and-groups-in-active-directory).

### 2.3. Why not use EA for every task?

An engineer who needs to restart a service on an application server does not therefore need forest-level privileges. Adding that person to EA might make the operation succeed while masking an authorization design issue.

The first question of a PAM workflow must be:

> Which specific permissions on which objects does this job need, and have narrower-scope solutions been ruled out?

Resetting passwords in an OU, managing business groups, operating servers, and administering applications must be evaluated with corresponding delegation. Do not use EA as a workaround for every Access Denied error.

For changes involving AD-integrated products, read the permission requirements for each installation and operational phase. A preparation step may need high privileges, which does not mean the service-running account needs to retain those privileges afterward.

## 3. Risk model: looking beyond membership

A report stating "EA has no standing users" is a good signal, but it does not prove the forest is secure.

There are four layers to control:

1. **Current membership:** which accounts or groups directly or indirectly receive the privilege.
2. **Ability to change membership:** who can add themselves or others.
3. **Ability to take over accounts:** who can reset passwords or control administrative machines.
4. **Ability to control identity infrastructure:** who administers DCs, virtualization platforms, backups, and systems capable of affecting AD.

A support group that is not in EA but can reset passwords for EA-eligible accounts is still part of the privileged control path. Likewise, a connector account with permission to modify EA membership must be protected commensurate with its forest-level impact.

### 3.1. Nested members

Suppose the group structure is as follows:

```text
Enterprise Admins
└── Forest-Maintenance
    └── Emergency-Operators
        └── adm.linh
```

If the owner of `Emergency-Operators` can add members without forest-level approval, they can indirectly increase the number of people with EA.

Nested membership requires controlling the entire group chain. An easily reconcilable policy is to accept only approved, named administrative accounts, or a group structure that is explicitly designed and monitored. A group name containing the word "Admin" is not proof of control quality.

### 3.2. An empty group does not erase effects of prior sessions

Someone who previously held EA could have created accounts, modified ACLs, altered policies, or changed infrastructure. Removing membership does not automatically reverse those changes.

Two conclusions must be distinguished:

- No EA membership is currently granted.
- No out-of-scope privileged paths created after the session were detected.

The second conclusion requires change reconciliation and appropriate investigation; it cannot be inferred from the first conclusion alone.

## 4. Enterprise Admins granting policy

The operational goal is not to hold standing EA for daily work. Microsoft recommends keeping this group empty of users during routine operations, with a conditional exception for a properly protected root domain Administrator. This is not a requirement to delete built-in accounts or remove all recovery paths. See [Securing Enterprise Admins Groups in Active Directory](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/plan/security-best-practices/appendix-e--securing-enterprise-admins-groups-in-active-directory).

Sample internal policy:

| Item | Illustrative rule |
| --- | --- |
| Condition to request EA | Task confirmed to require forest-level privilege |
| Account granted | Dedicated administrative account tied to one individual |
| Approval | Approver independent of the executor |
| Duration | Short window matched to the task, e.g., 30 minutes |
| Access point | Approved administrative machine for identity systems |
| Authentication | Strong identity verification at the access point and relevant logon paths |
| Closure | Revoke membership, close session, and verify evidence |
| Exceptions | Assigned owner, justification, expiration date, and periodic review |

The 30-minute figure is a design example, not a Windows default limit.

A request saying "need EA for one week to handle multiple tasks" must be broken down into specific activities or solved through delegation. Otherwise, the JIT workflow easily becomes standing membership with an expiration date.

### 4.1. Role separation in the workflow

At minimum, distinguish:

- Requester: explains the work and scope.
- Approver: confirms the privilege need and change window.
- Executor: uses a named administrative account.
- Provisioning system or operator: adds and revokes membership.
- Monitor: receives alerts and inspects evidence.

Each role does not always have to be a separate individual. However, never allow the same person to self-request, self-approve, self-provision, and self-close evidence without compensating controls.

### 4.2. Exception conditions

An exception must describe the condition of existence, impact, accountable owner, and re-evaluation date. "Legacy app needs privileges" is not enough: it must specify which operation needs the privilege and the plan to remove the dependency.

Track exceptions by age and renewal count. A repeatedly renewed exception is an unresolved privilege-design work item, not a stabilized operational state.

## 5. Read-only inventory with PowerShell

Examples require the RSAT Active Directory module, AD connectivity, and appropriate read permissions. Scripts in this section do not modify AD.

### 5.1. Identifying the group via root domain SID

```powershell
Import-Module ActiveDirectory
$ErrorActionPreference = 'Stop'

$forest = Get-ADForest
$rootDomain = Get-ADDomain -Identity $forest.RootDomain
$rootPdc = $rootDomain.PDCEmulator
$eaSid = '{0}-519' -f $rootDomain.DomainSID.Value

$groupQuery = @{
    Identity = $eaSid
    Server = $rootPdc
    Properties = 'member', 'whenChanged', 'groupScope', 'groupCategory'
}
$eaGroup = Get-ADGroup @groupQuery

$eaGroup |
    Select-Object Name, DistinguishedName, SID,
                  GroupScope, GroupCategory, whenChanged
```

Specifying `-Server` avoids situations where the session is connected to a child domain and queries a root domain object in an inappropriate context.

`whenChanged` is a survey marker, not a full membership history. It does not replace Security logs or PAM request history.

### 5.2. Direct and recursive members

Continue running in the same session:

```powershell
$memberQuery = @{
    Identity = $eaGroup.DistinguishedName
    Server = $rootPdc
}
$directMembers = @(Get-ADGroupMember @memberQuery)
$recursiveLeafMembers = @(Get-ADGroupMember @memberQuery -Recursive)

$directMembers |
    Select-Object Name, ObjectClass, SID, DistinguishedName

$recursiveLeafMembers |
    Select-Object Name, ObjectClass, SID, DistinguishedName

[pscustomobject]@{
    EnterpriseAdminsSID = $eaSid
    DirectMemberCount = $directMembers.Count
    RecursiveLeafMemberCount = $recursiveLeafMembers.Count
    ObservedOnDC = $rootPdc
    ObservedAtUtc = [DateTime]::UtcNow
}
```

Keep both views:

- The direct list shows which groups are nested into EA.
- `-Recursive` surfaces principals at the end of the chain, but does not fully present the path through intermediate groups.

Do not use the count of recursive results as sole proof of effective permissions. Unresolvable principals or partially queried group chains must be recorded as unverified portions.

If a query fails, the report must indicate failure. Do not replace a failed result with an empty array and conclude "no members."

### 5.3. Checking indirect permissions

Supplement this by reviewing the security descriptor of EA and related objects using appropriate AD tools.

Pay attention to the ability to edit membership attributes, change DACLs, change owner, or control privileged accounts. You must read applicability scope, allow/deny ACEs, inheritance, and the membership of grantee principals. Simply seeing a permission name in an ACL is not enough to conclude effective rights.

Do not broaden the ACL on EA for ordinary support groups for integration convenience. If a PAM system can modify EA, its execution account, connector host, configuration, and update paths all fall under privileged control scope.

Inventory outputs should record the observation timestamp, source DC, query errors, and operator. A snapshot without timestamp and data source is very difficult to reconcile when investigating changes.

## 6. Administrative access path architecture

```mermaid
flowchart LR
    U["Named administrator"] --> P["Trusted administrative device"]
    P --> G["PAM gateway and authentication"]
    G --> A["Request and approval"]
    A --> J["Time-bound privilege activation"]
    J --> S["Constrained administrative session"]
    S --> T["Forest-level task"]
    S --> E["Revocation and session closure"]
    A --> L["Independent evidence"]
    J --> L
    S --> L
    E --> L
```

This is a reference model; not every product implements each block as a separate component.

### 6.1. Accounts and devices

Use regular accounts for email, web browsing, and office work; use separate accounts for identity administration. Activate privileges only under verified conditions.

Administrative devices need restrictions on software and connections that do not serve administration. A jump server shared between desktop support and forest-level changes can become a convergence point for credentials from multiple trust levels.

Trace the actual path of credentials. Having a PAM gateway at the front of the path does not prove credentials do not appear on the target machine or in an uncontrolled session.

Software update paths, remote management, and recovery paths of the administrative device itself also require review. If an office-workstation admin team can alter the entire configuration of a machine used for EA, account separation alone has not achieved the desired protection.

### 6.2. Role of the vault

A vault supports secret storage, checkout, access restriction, and rotation via integrated mechanisms. Storing a standing EA password in a vault still leaves standing privilege in AD.

You must answer separately:

1. Who can request or retrieve the credentials?
2. Are credentials exposed directly to the user?
3. When does the account receive EA?
4. Which system ensures revocation upon expiration?
5. If the vault or connector goes down, what is the recovery path?

For named accounts, do not automatically reset the password after every session if authentication design and policy do not require it. For shared or exposed secrets, there must be a corresponding rotation workflow. The goal is credential control aligned with the actual model, not just having a Rotate button on a dashboard.

Do not use the same administrative secret for all automation. A single credential exposure should not destroy the ability to distinguish which person or system performed an activity.

### 6.3. MFA and protection scope

MFA at the PAM gateway protects entry to that gateway; it does not automatically apply to every protocol or direct logon path into AD.

Check out-of-band paths: other admin machines, direct RDP, command-line tools, and credentials from prior sessions. If they still work outside desired policy, address them through access architecture and appropriate authentication configuration.

EA in AD DS also does not automatically become a role managed by Microsoft Entra PIM. Hybrid integration must be specifically demonstrated; do not assume PIM configuration in the tenant has revoked EA membership in AD.

## 7. Time-bound privilege-granting workflow

### 7.1. Before activation

Each request should record:

- Ticket or change ID.
- Account and accountable person.
- Task, target objects, and affected components.
- Why delegation or narrower privileges do not suffice.
- Start time, maximum limit, and stop condition.
- Administrative machine, connection path, approver.
- Rollback plan and recovery procedure if AD administration is disrupted.

Do not grant EA first and add a ticket later in normal workflows. In emergencies, use the designed break-glass workflow with corresponding exceptions and evidence.

### 7.2. Upon activation

After the privilege is granted:

1. Verify the account, group SID, and duration match the request.
2. Confirm state on the relevant DC and replication according to session needs.
3. Start a new logon session using the designed mechanism to receive the privilege.
4. Perform only the approved task.
5. Stop or request additional approval if scope changes.

Do not expect every PowerShell window opened prior to privilege grant to automatically update permissions uniformly. Directory membership and privileges inside an existing access token are two different layers.

If a task takes longer than expected, extending must be a recorded decision. Do not chain consecutive short requests to bypass total duration limits.

### 7.3. Two ways to implement duration

**Standard membership orchestrated by PAM:** the system adds the principal, records the limit, and actively deletes membership. The design must handle connector errors, stalled queues, and retries. A lone scheduled task is insufficient without monitoring and independent reconciliation.

**AD TTL-based membership:** environments meeting prerequisites can use time-limited membership. `Add-ADGroupMember` has a `-MemberTimeToLive` parameter; this does not mean every forest is ready for TTL. See [Add-ADGroupMember documentation](https://learn.microsoft.com/en-us/powershell/module/activedirectory/add-adgroupmember?view=windowsserver2025-ps).

The platform team must confirm forest functional level, required PAM features, DCs, replication, and orchestration systems are all compatible. Do not enable a forest-wide optional feature as a side step inside an EA grant request.

Illustrative example for a lab verified to meet prerequisites:

```powershell
# Add-ADGroupMember will modify AD if -WhatIf is removed.
# Use only in a lab where TTL prerequisites are confirmed.
# $eaGroup and $rootPdc are defined in the inventory section.

$labAdmin = Get-ADUser -Identity 'adm.lab-change' -Server $rootPdc
$requestedDuration = New-TimeSpan -Minutes 15

$grantPreview = @{
    Identity = $eaGroup.DistinguishedName
    Members = $labAdmin
    MemberTimeToLive = $requestedDuration
    Server = $rootPdc
    WhatIf = $true
}
Add-ADGroupMember @grantPreview
```

`-WhatIf` only simulates the impact supported by the cmdlet; it does not grant privileges and does not prove the full TTL path works end-to-end. Do not remove this option just to test on an unassessed forest.

TTL only solves part of the membership lifecycle. JIT still requires approval, identification, session control, and closure verification.

## 8. Revoking privileges: more than removing members

When membership is removed or expires, existing logon sessions and issued access tokens do not necessarily vanish immediately. Kerberos tickets, service sessions, and related authentication states must be reviewed according to actual mechanisms and access paths.

Session closure procedures must check:

1. No remaining direct or nested membership.
2. Revocation has reached the DCs used by the access path.
3. Administrative sessions are closed at the PAM gateway and relevant target machines.
4. No out-of-gateway sessions or processes continue running with the granted context.
5. New access attempts no longer receive EA as designed.
6. Changes performed match the request.

Do not treat `klist purge` on one machine as a forest-wide revocation method. It does not automatically close all sessions, cancel all access tokens, or revert changes.

Resetting a password is also not sole proof that all access using issued credentials has ended. When compromise is suspected, follow incident response procedures rather than just closing the PAM ticket.

### 8.1. Definition of done

```text
Approved
  -> Membership granted
  -> Authorized session started
  -> Approved operation finished
  -> Membership removed or expired
  -> Sessions closed
  -> Revocation checked
  -> Evidence reviewed
  -> Closed
```

Failed revocation must generate an error requiring action, not turn into success merely because the portal timer expired.

Reconciliation should run independently of the provisioning workflow. If the same connector grants, revokes, and self-declares every step successful without external observation, a connector bug can hide discrepancies.

## 9. Restricting where EA can be used

The objective is to avoid exposing forest-level credentials or sessions onto machines with lower trust levels.

For workstations and member servers not used for identity administration, policies can be designed to block inappropriate EA logon types. Microsoft lists deny rights for network, batch, service, local, and Remote Desktop Services in [guidance on securing Enterprise Admins](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/plan/security-best-practices/appendix-e--securing-enterprise-admins-groups-in-active-directory).

Application must have clear OU scope, machine groups, and exceptions. Do not copy a workstation policy to DCs or link it at the domain root without testing impact.

In the lab, verify:

- Which machines receive the GPO and which do not.
- Whether there are conflicts between allow and deny rights.
- Valid identity administration paths still work.
- Recovery paths work at the designed locations.
- No service or scheduled task depends on EA.

If a service uses EA, redesign the service's permissions. Indefinite exceptions merely preserve that dependency.

Do not remove EA from domain Administrators groups just to reduce privilege counts on reports. Preserve intentional recovery structure and reduce membership grants, per [Microsoft recommendations](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/plan/security-best-practices/appendix-e--securing-enterprise-admins-groups-in-active-directory).

## 10. AdminSDHolder and previously privileged accounts

EA belongs to AD DS protected groups. AdminSDHolder and SDProp can affect the security descriptor and inheritance of protected principals. OU delegation therefore does not necessarily take effect as expected on an account that was recently granted administrative privileges.

Remember:

- An account that once belonged to a protected group may retain `adminCount=1` after leaving the group.
- Inheritance does not automatically return to the desired state merely because membership was removed.
- `adminCount` is not the sole source for determining who currently holds EA.
- Do not modify AdminSDHolder or bulk-enable inheritance as a quick fix for permission errors.

Microsoft describes the protection mechanism in [Appendix C: Protected Accounts and Groups](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/plan/security-best-practices/appendix-c--protected-accounts-and-groups-in-active-directory), and post-removal state in [Reducing the Active Directory Attack Surface](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/plan/security-best-practices/reducing-the-active-directory-attack-surface).

If accounts are frequently added to and removed from EA, the AD team must evaluate lifecycle impact in advance. ACL restoration requires a separate procedure based on total membership and account-protection goals.

Do not use the presence of adminCount as a reason to keep EA privileges. Those are two distinct issues: one is object-protection state, the other is current administrative privilege.

## 11. Monitoring and alerting

### 11.1. Right group, right events, right DCs

With EA being a universal security group, notable events include:

| Event ID | Meaning | Usage |
| --- | --- | --- |
| 4756 | A member was added to a security-enabled universal group | Reconcile group SID, principal, actor, ticket |
| 4757 | A member was removed from such a group | Verify normal membership revocation |
| 4755 | A security-enabled universal group was changed | Investigate attributes and actor |
| 5136 | A directory service object was modified | Supplementary observation with appropriate audit policy and SACLs |
| 4624 | Successful logon | Correlate account, machine, and timestamp |
| 4672 | Special privileges assigned to new logon | Supporting data, not specific to EA |
| 1102 | The Security audit log was cleared | Alert on evidence tampering |

Audit meanings and categories are covered in [Advanced Audit Policy Configuration](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/plan/security-best-practices/advanced-audit-policy-configuration). Do not treat 4672 as an event meaning "a user was just added to EA."

Appropriate auditing must be enabled on DCs, with collection, time synchronization, and forwarding to independent storage verified. Membership events appear on the DC processing the change; collecting only from the PDC does not guarantee coverage of all write paths.

With TTL, test the signal emitted when membership expires. Do not assume automatic expiration produces the exact same event sequence as manual removal.

### 11.2. Querying membership events by SID

The read-only example below uses variables from the inventory section:

```powershell
$rootDCs = @(
    Get-ADDomainController -Filter * -Server $rootDomain.DNSRoot
)
$startTime = (Get-Date).AddHours(-24)

$membershipEvents = foreach ($dc in $rootDCs) {
    $eventQuery = @{
        ComputerName = $dc.HostName
        FilterHashtable = @{
            LogName = 'Security'
            Id = 4756, 4757
            StartTime = $startTime
        }
        ErrorAction = 'Continue'
    }
    $events = Get-WinEvent @eventQuery

    foreach ($event in $events) {
        $eventXml = [xml]$event.ToXml()
        $fields = @{}
        foreach ($field in $eventXml.Event.EventData.Data) {
            $fields[[string]$field.Name] = [string]$field.InnerText
        }

        if ($fields['TargetSid'] -eq $eaSid) {
            [pscustomobject]@{
                TimeCreated = $event.TimeCreated
                DC = $event.MachineName
                RecordId = $event.RecordId
                EventId = $event.Id
                GroupSid = $fields['TargetSid']
                MemberSid = $fields['MemberSid']
                MemberName = $fields['MemberName']
                Actor = '{0}\{1}' -f
                    $fields['SubjectDomainName'],
                    $fields['SubjectUserName']
                SubjectLogonId = $fields['SubjectLogonId']
            }
        }
    }
}

$membershipEvents |
    Sort-Object TimeCreated |
    Format-Table -AutoSize
```

Reading XML by field name avoids depending on localized message display text.

This is a survey script, not a complete operational collector. DC access errors, overwritten logs, or missing audit policies are data gaps. Returning zero rows does not prove no changes occurred.

If a connector adds members, the actor in AD logs may be the connector. To find the requester, correlate the event with PAM logs, approvals, and sessions.

### 11.3. Alerts with business context

You should detect:

- EA membership without an active approved request.
- Principal, actor, or timing differing from ticket data.
- Membership persisting past expiration.
- New group nested into EA.
- Membership or ACL of an intermediate group changing.
- EA account logging on from a machine outside the administrative path.
- Connector failing to revoke.
- Provisioning or audit configuration modified outside planned changes.
- Log collection stopping.

Every alert needs an owner and an action. A dashboard turning red with no one handling expired privileges does not produce effective control.

Approved activities still need logging. Do not silence alerts by dropping data completely; instead mark activities matching tickets and retain evidence for review.

## 12. Evidence for each EA usage

| Evidence group | Minimum illustrative fields |
| --- | --- |
| Request | Ticket, reason, task, scope |
| Identity | Executor, account, SID |
| Approval | Approver, timestamp, decision, expiration |
| Provisioning | Group SID, principal, DC, timestamp, duration mechanism |
| Session | Source machine, target machine, session ID, timestamps |
| Change | Task outcome, configuration diff, or appropriate logs |
| Revocation | Post-revocation membership, session state, new access test |
| Conclusion | Reviewer, discrepancies, follow-up actions |

Session recording is useful, but it does not necessarily capture all effects of scripts, APIs, background tasks, or out-of-session connections. Recordings must be correlated with logs and object changes.

Store evidence where the person currently using EA cannot easily alter or delete all of it. Retention policies and read permissions must account for sensitive data in transcripts. Do not log passwords just to prove the vault was used.

For configuration changes, a "command completed" result does not show whether the final state is right or wrong. Define expected outcomes in advance and store post-task observations.

### 12.1. Operational metrics

Trackable metrics include:

- Number of principals holding EA outside approved windows.
- Number of grants not linked to a ticket.
- Number of failed revocations or session closures.
- Delay between expiration and completed remediation.
- Number of standing exceptions and exception age.
- Percentage of sessions missing closure evidence.
- Duration of log-collection outages.

Do not optimize the "people in group" metric by consolidating all privileges into one shared account. That reduces row count while weakening accountability.

## 13. Illustrative scenario

An Phuc Company has three domains in one forest and six standing EA accounts. One engineer uses EA to run applications and occasionally logs on to a support workstation.

The PAM team inventories the work and discovers:

- Three accounts only administer member servers.
- Two accounts reset passwords and manage groups in business OUs.
- One account is used for forest-level identity infrastructure changes.
- One scheduled task runs using the credentials of the first account.

### 13.1. Redesign

The infrastructure team designs scoped permissions for servers and OUs. The scheduled task moves to a service identity with appropriate permissions after testing. These tasks no longer require EA.

For forest-level changes, the organization requires a dedicated account, a justified ticket, an independent approver, and an illustrative 30-minute window. Sessions start only from registered administrative devices.

Recovery accounts are managed via a separate workflow with drills; they are not used to bypass daily workflows.

### 13.2. Discrepancy during pilot run

The portal reports Expired and membership disappears on the connector's DC, yet the administrative session on the target machine remains open. This is a failure in the definition of done.

The PAM team adds session closure, verification on the actual access path, and a new-access check. Tickets close only when verified complete or escalate to an owned incident.

Later, one grant shows the actor as the connector account rather than the engineer. The team links the PAM request ID, grant timestamp, grantee account SID, and session to identify the requester. Do not rename the connector account to a user's name just to make logs look neat.

The scenario shows that directory state, sessions, and actual changes must all be observed. A status label on a portal does not replace these three layers.

## 14. When unauthorized EA use is suspected

Reference sequence:

1. Confirm the group SID, principal, and DC generating the event.
2. Reconcile tickets, emergency activities, and connector actors.
3. Preserve DC, PAM, administrative device, and target machine logs.
4. Block unauthorized sessions and access paths per the response plan.
5. Revoke out-of-band membership and provisioning paths.
6. Check for new accounts, nested groups, ACLs, policies, and infrastructure changes within the relevant window.
7. Decide recovery scope together with the AD and incident response teams.
8. Monitor for reappearance of privileges or suspicious activity.

Do not remove the principal from EA and conclude the issue is resolved. Someone who held the privilege may have created other access mechanisms.

Forest-level recovery and rotating critical secrets must follow dedicated runbooks. Do not automatically make sweeping bulk changes based solely on one membership event.

Nor should you delete logs or immediately reset all machines before preserving necessary evidence. Practical priority between containment and collection must be decided by the response team based on how the incident unfolds.

## 15. Common design mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Using group name instead of SID | Misses renames or localization | Locate via root domain SID and RID 519 |
| Inventorying only direct users | Misses nested groups | Keep direct list and membership paths |
| Vault holding standing EA | Secret is managed but privilege remains long-lived | Separate secret management from privilege lifecycle |
| Self-approving every request | Loses independent control | Separate roles and review exceptions |
| Closing ticket upon portal expiration | Membership or sessions may persist | Verify at the directory and access path |
| Collecting logs from only one DC | Misses change events | Collect from all relevant DCs |
| Running services with EA | Forest-level credentials exist long-term | Design appropriate service identities |
| Overly broad deny logon | Breaks admin/recovery paths | Test scope by machine group |
| Bulk-clearing adminCount | Unjustified ACL protection changes | Check object lifecycle individually |
| Treating portal MFA as protecting all protocols | Direct paths still exist | Verify each actual path |

## 16. Hands-on lab exercise

### 16.1. Preparation

Use an isolated lab forest with at least one DC and an administrative machine with RSAT. If available, add a child domain to observe differences between the root domain and the logged-on domain.

Prepare lab accounts, an intermediate group, and log collection. Do not use production accounts or credentials.

### 16.2. Execution

1. Identify the forest root domain and EA SID using the read-only script.
2. Capture direct and recursive members.
3. In an authorized lab activity, observe membership via an intermediate group.
4. Search events by SID; reconcile actor and DC.
5. Write a mock EA request with task, approval, duration, and source machine.
6. Simulate grant and revocation; use TTL only if the lab supports it.
7. Compare sessions opened before and after the privilege grant.
8. After revocation, verify membership, open sessions, and new access attempts.
9. Build an evidence table clearly recording verified and unverified items.
10. Return the lab to its initial state per plan.

You do not need to perform a dangerous forest-level change to test PAM orchestration skills. Choose safe lab operations and focus on the privilege lifecycle.

### 16.3. Completion criteria

Learners must demonstrate:

- Identifying the correct group in the root domain.
- Not concluding safety from failed queries or missing data.
- Distinguishing direct members from nested paths.
- Having clear requester, approver, and executor accounts.
- Having a duration limit and a way to detect failed revocation.
- Not equating membership expiration with all sessions having ended.
- Retaining post-session evidence and leaving no unintended lab changes.

## 17. Self-check questions

1. Why can't you take a child domain SID plus RID 519 to find EA?
2. Does an empty EA group prove no one can grant EA to themselves?
3. Why does storing a password in a vault not solve standing privilege?
4. How do nested groups expand the scope that must be monitored?
5. Portal shows Expired, yet a target machine session remains open: is the request complete?
6. Does Event 4672 prove someone was just added to EA?
7. Why might collecting Security logs only from the PDC miss evidence?
8. Should `adminCount` be automatically cleared after every removal from EA?
9. How should multi-day requests be re-evaluated?
10. When the AD actor is a connector, what data must be joined to find the requester?

Reasoning hint: start from the task and target objects, then trace the grant, usage, and revocation paths. Every conclusion requires evidence at the exact layer it describes.

## 18. Principles to remember

Enterprise Admin control is controlling a forest-wide impact capability. Keeping the group small is only the starting point.

Design is effective when privileges are used for the right task, by the right identity, through a trusted administrative path, and within an approved window. The organization must simultaneously detect out-of-band grants, revoke privileges, and verify post-session state.

When a step cannot yet be proved, record the gap and assign an owner to address it. Do not turn empty queries, absence of alerts, or an Expired label into proof that privileges are fully controlled.
