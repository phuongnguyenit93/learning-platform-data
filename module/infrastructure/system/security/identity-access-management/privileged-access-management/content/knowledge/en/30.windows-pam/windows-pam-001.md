# Domain Admin separation: separating domain administration privileges from daily work

## 1. Objectives of Domain Admin separation

In Active Directory Domain Services, an account belonging to the Domain Admins group has a very broad scope of impact over the domain. If an administrator uses that same account to read email, open documents, browse the web, or administer ordinary servers, an incident on a less trusted device or application can become the starting point for taking over the domain.

**Domain Admin separation** is the design and operation of separating domain administration work from other work. This separation must encompass identity, privileges, source devices, access targets, sessions, and provisioning workflows. Simply creating an extra account named `adm-*` is not enough.

Within the scope of Privileged Access Management (PAM), the goal is not to make every administrator a Domain Admin in a recorded session. The goal is to reduce the number of people who need that privilege, reduce how long the privilege exists, control where it is used, and retain evidence for each grant and revocation.

After this lesson, learners can:

- Distinguish between daily-use accounts, task-based administrative accounts, and domain administrative accounts.
- Identify which tasks need narrow delegation instead of being added to Domain Admins.
- Design the access path from an administrative device to systems that control the domain.
- Build JIT workflows, credential management, and emergency access handling for domain privileges.
- Read evidence to assess whether separation is genuinely enforced or exists only on diagrams.

## 2. What privileges does Domain Admin hold and where do the risks lie?

### 2.1. Distinguishing accounts, groups, and effective capabilities

`Domain Admins` is a privileged group per AD domain. A user account that is a direct or indirect member of the group can receive the corresponding privileges when creating a token or obtaining access in the appropriate context. Renaming an account does not change its privileges; renaming a group also does not change that group's SID.

In the default configuration, the Domain Admins group has a privileged relationship with the domain's Administrators group and with the local Administrators group on domain-joined member machines. However, the actual configuration may have been modified. Therefore, when inventorying, you must verify the environment's configuration and effective permissions, rather than inferring that every machine has the same configuration based solely on the group name.

Domain Admins is not a generic label for every Windows administrative account. An account with local administrator rights on a workstation, administrative rights for an application, or permissions to operate on an OU does not automatically need to be a Domain Admin.

Conversely, not appearing in the Domain Admins list does not prove an account is low-privilege. A principal can have equivalent impact if it controls another path to the domain, such as:

- Modifying the membership, owner, or ACL of a privileged group.
- Modifying a Group Policy applied to domain controllers or privileged administrative devices.
- Changing a domain administrative account, its authentication method, or its recovery path.
- Controlling a backup system, virtualization platform, or deployment tool that can affect domain controllers.
- Holding permissions related to directory replication or configuring a critical identity component.

Therefore, controlling Domain Admin must be placed within the broader picture of managing all control paths over the domain.

### 2.2. Domain scope and forest scope

Domain Admins is bound to a single domain; Enterprise Admins has broader administrative scope across the forest. These are different groups and must not be used interchangeably to satisfy an operational request.

However, that distinction must not be interpreted as a promise that compromising administration of one domain will be safely isolated from all other domains in the same forest. When assessing AD risk, the forest is a critical security boundary; control over one domain can create attack paths affecting the entire forest.

A Domain Admin separation plan must therefore clarify both the administered domain and the dependencies that could expand the blast radius.

### 2.3. Typical risk chain

```mermaid
flowchart LR
    A[Email or apps on a regular workstation] --> B[Regular workstation compromised]
    B --> C[Domain admin account used on that machine]
    C --> D[Credentials or privileged session abused]
    D --> E[Changes to groups, GPOs, or identity systems]
    E --> F[Broad impact across the domain and forest]
```

What authentication material may be exposed depends on the protocol, logon type, Windows configuration, and existing protection layers. You should not claim that every connection leaves behind the same type of password or hash. The design point to remember is that an already compromised system is not a safe place to use an identity with higher privileges than that system's trust level.

## 3. Six separation layers that must be deployed together

| Separation layer | Question to answer | Satisfactory example |
|---|---|---|
| Identity | Which identity is the user working under? | Email account is separate from domain admin account |
| Privilege | What privileges does this task actually need? | Resetting passwords in an OU using delegated permissions |
| Access source | Where is the privileged account used from? | Administrative device managed specifically for the identity plane |
| Access target | Which systems is this identity allowed to touch? | Domain admin identity blocked from logging on to regular workstations |
| Time and session | Does the privilege exist beyond the needed window? | Ticket-based activation, expiration, and verified session termination |
| Accountability and evidence | Who approved, executed, and verified? | Individual identity linked to ticket, session, and AD events |

Missing one layer can invalidate many of the remaining layers. For example, a Domain Admin account granted for only 30 minutes but used from a laptop also used for web browsing still carries major risk. A recorded RDP session also does not fix the fact that the same account can simultaneously log on directly to machines outside the PAM path.

## 4. Separating identities by role for the same person

### 4.1. One person may need multiple identities

For example, Linh belongs to the Windows infrastructure team:

| Illustrative identity | Tasks | Do not use for |
|---|---|---|
| `linh.nguyen` | Email, documents, tickets, collaboration | System administration with high privileges |
| `adm-srv-linh` | Administering assigned application servers | Modifying AD or accessing domain controllers |
| `adm-id-linh` | Privileged work on the identity plane when granted | Reading email, regular web browsing, desktop support |

Account names only help with identification. Permissions and logon restrictions must be actually configured, tested, and monitored.

Not everyone necessarily needs all three accounts. Only create the identities that the actual role requires; avoid pre-provisioning Domain Admin accounts for the entire operations team on the grounds that they might be needed in the future.

### 4.2. Required administrative attributes

Each privileged identity should be associated with at least:

- An accountable person, or a mechanism to identify the operator if it is a controlled shared emergency account.
- Purpose and scope of systems administered.
- Business or technical owner of that privilege.
- Provisioning, approval, role-change, and revocation workflows.
- Allowed logon sources and targets.
- Corresponding authentication, credential management, and recovery mechanisms.
- Expiration period or privilege review schedule.

Do not reuse the same password between regular accounts and privileged accounts. Do not allow resetting or recovering a privileged account to depend on a regular account with a lower level of protection. Permissions to manage the vault, MFA tooling, administrative devices, and provisioning systems must also be treated as control paths affecting privileged identities.

### 4.3. Service accounts do not belong in the personal admin account model

Applications, scheduled tasks, monitoring agents, and Windows services should not run using an employee's Domain Admin account. If a personal account is used for a service, machine activity and human activity are mixed; changing a password or revoking an employee's access can disrupt the service.

Machine identities need to be designed separately with least privilege, an owner, access scope, and a credential rotation process. Managed service accounts or group managed service accounts can be evaluated when supported by the software and environment. This is a service identity decision, not a reason to grant Domain Admin to a service to avoid authorization errors.

## 5. Separating tasks: not every Windows request needs Domain Admin

### 5.1. Start from the task, not from the group name

Before granting privileges, state clearly the operation to be performed, the target objects, and the intended change. The question "does this team need Domain Admin?" is usually too broad. A more useful question is "which attributes on which objects does this team need to modify, using which tools, and during what time window?".

| Request | Preferred authorization direction | What to check |
|---|---|---|
| Unlock employee accounts | Delegate to the support group on the appropriate OU | Exclude privileged accounts and out-of-scope objects |
| Join machines to the domain | Delegated join workflow on the target OU | Permissions to create, reuse, and manage computer objects |
| Restart an application service | Permissions on the service or a constrained administrative endpoint | Avoid turning command execution rights into full machine admin rights |
| Update configuration of an application | Application role or assigned server group | Indirect impact paths to the identity system |
| Manage GPOs | Permissions on GPOs and link permissions at the right scope | Whether the GPO applies to DCs or administrative devices |
| Change critical identity configuration | Approved identity-plane administrative role | Whether Domain Admin, another privilege, or a special workflow is needed |

The examples above are design directions, not template ACLs that can be applied verbatim. AD contains many inheritance relationships, extended rights, and indirect control paths; effective permissions must be tested in an appropriate environment.

### 5.2. Do not replace one broad group with another broad group

Removing users from Domain Admins and then adding them to another group that has permission to modify all domain objects produces no real privilege reduction. Similarly, granting full control over a GPO that affects domain controllers can leave an especially dangerous control path open.

When delegating, you must check:

1. Object scope and inheritance scope.
2. Permissions to modify membership, owner, and ACLs.
3. Ability to create or modify code execution mechanisms.
4. Ability to modify higher-privilege accounts, credentials, or administrative devices.
5. Ability to use intermediate tools to step outside the assigned task.

JEA or a constrained administrative endpoint can help narrow operations, but you need to evaluate the commands, parameters, and escape paths of the endpoint itself. Simply hiding a button in an administrative UI is not equivalent to enforcing permission limits on the system side.

## 6. Separating administrative devices and access paths

### 6.1. The identity plane needs a commensurate administration source

Domain controllers and systems capable of controlling the domain are typically placed in a special trust zone, which many organizations call Tier 0. Tiering must be based on actual control capability, not solely on operating system type.

A backup machine capable of restoring or reading sensitive domain controller data, a virtualization platform capable of controlling DCs, or a vault holding domain credentials may belong to the same scope requiring strict protection. If a system can control a critical identity component, it must be evaluated as an administrative path of that plane.

Domain administrative identities should be used from a dedicated administrative device or an administrative environment designed for this trust level. That device needs appropriate baselines, software management, patching, application control, monitoring, and access policies.

Do not use the privileged session itself to open email, download scripts from uncontrolled sources, or browse documentation on the Internet. If reference documentation is needed, design a lookup channel and transfer vetted content; do not turn an administrative device into a general-purpose workstation.

### 6.2. A jump host does not automatically create separation

```mermaid
flowchart LR
    U[Authenticated administrator] --> P[Trusted administrative device]
    P --> G[Controlled administrative gateway or PAM]
    G --> D[Approved domain controller or identity target]
    R[Regular workstation] -. Block domain admin path .-> D
```

If a user enters Domain Admin credentials on a regular machine and connects to a jump host from there, the credentials or session may already be compromised before reaching the jump host. If a jump host is shared between application server administration and domain administration, that combination can also create movement paths between trust levels.

The PAM gateway, jump host, source device, and access target are all components of the same chain. You must assess where authentication material appears, who can control the session, and which paths can bypass the control gateway.

### 6.3. A logon matrix needs both allow and deny dimensions

| Source or target | Daily-use account | Server admin account | Domain admin account |
|---|---|---|---|
| Regular workstation | Per user policy | Do not use for privileged admin unless designed for it | Block defined usage types |
| Application server | Per application need | Only within assigned scope | Do not use for routine operations |
| Identity administrative device | Do not use as daily work session | Separated by design | Allowed per policy and approval |
| Domain controller | No administrative logon | Not granted by default | Only for necessary tasks via approved path |

Cells in the table must be translated into concrete configurations. Windows has multiple logon types: interactive at the machine, Remote Desktop, network logon, batch, and service. Blocking one type does not mean all other types are blocked.

For example, a policy denying local logon does not by itself replace a policy denying RDP or controlling network logon. On the other hand, applying an overly broad deny network logon policy to domain controllers can break essential administrative paths. You must identify the exact account groups, logon types, and machine scope receiving the policy.

Deny rights can override corresponding allow rights, so misdeployment can cause access lockouts. Test on a pilot machine group, verify with test accounts, and prepare a recovery path before expanding. Do not apply a broad logon GPO based solely on a conceptual table.

### 6.4. Supporting mechanisms do not replace architecture

- UAC does not replace using a separate regular account from a domain administrative account.
- `runas` or `runas /netonly` does not create a clean device or a new trust boundary. Depending on mode, network credentials can still be used for subsequent connections.
- MFA at the PAM gateway helps protect entry into the gateway; you must check whether direct logon paths to AD or target machines still exist.
- Credential Guard, account protection mechanisms, and protocol restrictions can reduce risk, but do not permit arbitrary use of domain accounts on low-trust devices.
- Choosing Protected Users, Authentication Policies, or other authentication-restriction mechanisms must be evaluated for compatibility and operability before rollout.

Each control layer needs a clearly described scope and corresponding test evidence.

## 7. Combining PAM, JIT, and credential management

### 7.1. Privileges with a lifecycle

A JIT workflow for work requiring domain privileges may include:

1. The administrator submits a request stating the task, target, duration, and change ticket.
2. The system or approver determines whether the task requires domain privileges or can use narrower permissions.
3. Authorized approvers approve based on impact level; sensitive tasks may require the two-person principle.
4. PAM or an integrated mechanism grants time-limited privileges to the designated identity.
5. The administrator uses the permitted device and connection path; the session is tied to the request.
6. Upon expiration or early completion, revoke privileges, close the session, and handle credentials or tickets per design.
7. The system verifies the post-revocation state, stores evidence, and closes the request.

Traditional AD does not inherently provide a complete JIT workflow just because an organization owns a PAM product. How membership is granted and expired, deployment prerequisites, and system integration depend on the specific solution. You must also test failure paths: the revocation job does not run, a DC has not received the change yet, or a session persists outside the gateway.

### 7.2. Removing membership does not guarantee all privileges disappear immediately

When membership changes, the token of a running process or session may not have updated to reflect that change. Kerberos tickets, application sessions, and replication time across DCs must also be accounted for.

Therefore, do not write in a runbook that "removing from Domain Admins makes privileges disappear everywhere immediately." Completion conditions must clearly specify:

- Membership on the DCs to be checked reflects the desired state.
- Privileged sessions are closed or terminated via a tested mechanism.
- Remaining valid tickets or authentication contexts are handled according to the solution and risk level.
- No unexplained out-of-window privilege activation paths or sessions remain.
- Evidence is sufficient to reconcile grant, usage, and revocation timestamps.

An important test is to open a session during the granted window, let the request expire, and then test from that same session whether the operation can still be performed. Results must be used to refine the runbook, not merely re-checking membership with a single command.

### 7.3. Vault and credential rotation

If credentials are managed in a vault, you must control who can retrieve them, who can use them without viewing them, who can modify policies, and who can recover the vault. Administrative rights over a vault containing domain credentials can be a path to domain privileges.

Prefer individual identities for traceability. For shared privileged accounts in accepted scenarios, there must be a strong link among requester, approval, checkout event, and usage session. A log line showing only a generic account name is not enough to identify who acted.

Upon checkout, credentials should be handled and rotated per appropriate policy, especially after emergency use or suspected exposure. Changing a password does not automatically terminate all sessions or immediately invalidate all issued tickets; it must be combined with session handling and verification.

Do not configure automatic rotation for an account without knowing whether that account is being used in scheduled tasks, services, or other integrations. Such dependencies must be eliminated or migrated to purpose-built service identities.

## 8. Inventorying Domain Admin using read-only operations

The examples below support inventorying and do not replace a full effective-permissions analysis. Run them in an authorized administrative session on an appropriate device, with the ActiveDirectory module and required read permissions. There is no need to grant Domain Admin just to run read queries if current policies and ACLs already allow reading this data.

### 8.1. Identifying the group by SID

Group display names can be renamed or localized. For a domain's Domain Admins group, it can be identified using the domain SID combined with RID `512`:

```powershell
Import-Module ActiveDirectory

# Domain targeted by the current query session.
$targetDomain = Get-ADDomain -ErrorAction Stop
$domainAdminSid = '{0}-512' -f $targetDomain.DomainSID.Value

$domainAdminGroup = Get-ADGroup `
    -Identity $domainAdminSid `
    -Server $targetDomain.DNSRoot `
    -Properties member, whenChanged `
    -ErrorAction Stop

$domainAdminGroup |
    Select-Object Name, SID, DistinguishedName, whenChanged
```

In a multi-domain environment, specify and verify the target domain explicitly per the organization's runbook. A successful query in one domain does not prove other domains have been inventoried.

### 8.2. Viewing direct members and expanding nested groups

```powershell
# Direct members: preserve nested group information to investigate privilege-granting paths.
Get-ADGroupMember `
    -Identity $domainAdminGroup.DistinguishedName `
    -Server $targetDomain.DNSRoot `
    -ErrorAction Stop |
    Select-Object Name, SamAccountName, ObjectClass, DistinguishedName

# Expand membership to find principals inside nested groups.
Get-ADGroupMember `
    -Identity $domainAdminGroup.DistinguishedName `
    -Server $targetDomain.DNSRoot `
    -Recursive `
    -ErrorAction Stop |
    Select-Object Name, SamAccountName, ObjectClass, DistinguishedName
```

Keep both outputs because the expanded list does not fully show every privilege-granting path. If an intermediate group is added to Domain Admins, anyone with permission to modify that intermediate group's membership must also be included in the analysis.

Do not interpret query errors, unresolvable principals, or empty results as "no privileges." Handle cross-domain objects, foreign security principals, and connection errors according to the actual environment scope.

### 8.3. Checking the primary group case

Membership represented via `primaryGroupID` is something that can be missed when relying solely on the `member` or `memberOf` attributes. For users whose primary group is Domain Admins in the domain under review, an additional read query can be run:

```powershell
Get-ADUser `
    -LDAPFilter '(primaryGroupID=512)' `
    -Server $targetDomain.DNSRoot `
    -Properties primaryGroupID, Enabled, Description `
    -ErrorAction Stop |
    Select-Object SamAccountName, Enabled, primaryGroupID, Description
```

This is a supplementary check for a specific case, not a solver for all AD permissions. It does not replace analyzing ACLs, indirect control paths, accounts in other domains, or other privilege-granting mechanisms.

### 8.4. Turning results into an accountable inventory

Every account or membership path found needs an inventory row with owner, reason for existence, identity type, expiration, allowed logon sources, and most recent usage according to trustworthy data sources.

Do not use a single attribute such as a replicated logon timestamp to conclude the exact last usage time across all DCs. Logon data, centralized logs, and PAM records must be interpreted according to the characteristics of each source.

A member list without owners or business justifications is an input for privilege review, not evidence that separation has been achieved.

## 9. Monitoring and audit evidence

### 9.1. Events to tie to investigative questions

| Question | Useful data source | How to interpret |
|---|---|---|
| Who granted or removed Domain Admins membership? | Security log on DCs, events `4728` and `4729` when appropriate auditing is enabled | Correlate group SID, subject, member, and timestamp |
| Where did the privileged account log on? | Events `4624`, `4625` on relevant systems, gateway and authentication logs | Inspect logon type, source, target, and outcome |
| Which session received sensitive privileges? | Event `4672` when logging conditions apply | Supplementary signal; does not by itself prove the account is Domain Admin |
| Were explicit credentials used outside the expected path? | Event `4648` where recorded and related logs | Investigate together with process, host, and session context |
| Were there AD or critical configuration changes? | Directory Service Changes, policy change logs, and admin tools | Depends on audit policy and appropriate SACLs |
| Was the privilege grant approved? | Ticket, PAM approval, activation window | Link to the individual identity and actual operations |

Events adding or removing members of an intermediate group may be of a different event type depending on group scope. Therefore, monitoring only `4728`/`4729` on Domain Admins itself will miss privilege grants via nested groups.

Absence of events does not mean absence of activity. You must verify audit policies, collection scope, SACLs where needed, log-forwarding continuity, and retention duration.

### 9.2. Situations that should trigger alerts

- A domain admin account logs on to a workstation or application server outside allowed scope.
- Privileged membership changes without a corresponding approved request.
- An intermediate group appears in a new membership path or is modified by an unapproved principal.
- A privileged account is used outside its granted window or from a source other than the registered source.
- An emergency account is used, regardless of whether subsequent actions succeeded.
- The PAM system reports privileges expired, yet a privileged session or post-expiration activity continues.
- Changes occur to logon-restriction policies, audit configurations, or administrative paths protecting those very accounts.

Each alert needs an assigned handling owner, triage priority criteria, and a way to distinguish legitimate changes from anomalies. Do not create an alert and then assume all cases are under control.

### 9.3. A minimum evidence package

For an on-demand Domain Admin grant, the evidence package should link:

```text
Accountable person
    -> request and purpose
    -> approval and scope
    -> grant timestamp
    -> source, target, and session used
    -> actual changes
    -> revocation timestamp
    -> post-revocation session and privilege verification
```

Sources need time synchronization and appropriate correlation identifiers. Session recording can add context, but it does not replace system logs and does not guarantee visibility into every operation running through background channels. Permissions to read, modify, and delete evidence must also be protected; the person executing changes should not be able to arbitrarily erase all traces of their own actions.

## 10. Emergency access while maintaining separation

You should not make the system so completely dependent on a single PAM gateway that when the gateway fails there is no way to recover AD. At the same time, a backup account used daily becomes a permanent exception and defeats the purpose of separation.

Break-glass design for the identity plane needs to define:

1. Which conditions qualify as an emergency, who is authorized to activate it, and who must be notified.
2. How to retrieve credentials when dependent services fail, including the possibility that the vault is unavailable.
3. Tested emergency source devices and connection paths.
4. How to identify the operator, track activity, and preserve evidence even when regular tooling is disrupted.
5. How to revoke, rotate credentials, check sessions, and review after use.

Credentials for Directory Services Restore Mode serve a specific recovery context on a domain controller; do not treat them as synonymous with a Domain Admin account used for online administration. Both belong in purpose-appropriate recovery plans.

Drills must test the actual recovery path within authorized scope. A sealed envelope with a password written down does not prove the account still works, that on-call staff know how to access it, or that evidence will be preserved when PAM fails.

## 11. Design example for a Windows operations team

### 11.1. Current state

Minh An Company has one AD domain, two domain controllers, 60 application servers, and 500 workstations. Six infrastructure staff each have one shared account for email and administrative work. These accounts are in Domain Admins because the team previously had not built task-based delegation.

The support team occasionally asks one of the six people to reset passwords or join machines. A legacy agent uses the team lead's credentials to run periodic tasks. There is a jump host, yet direct RDP to servers remains open from multiple networks.

The problem is not just the count of six Domain Admins members. There are at least four paths to fix: mixed identities, overly broad task privileges, human credentials used for machines, and an administrative path that can bypass the gateway.

### 11.2. Target design

| Item | Design |
|---|---|
| Daily work | Regular account with no domain admin membership |
| User support | Support group delegated on defined OUs |
| Application server administration | Server admin identity, scoped to target groups |
| AD administration | Separate identity, from identity admin device, high privileges granted only when needed |
| Agent tasks | Separate service identity, least privilege, and clear owner |
| Access path | Source and target controls, verified blocking of out-of-band paths |
| Emergency | Tested emergency identity and runbook, alerting, and review |

Supporting systems capable of controlling DCs, such as related virtualization and backup platforms, are brought under review alongside the identity plane. Do not allow an application server admin identity to indirectly control DCs through these systems.

### 11.3. Transition order

First, inventory permissions, dependent services, and access paths. Next, build delegated permissions, service identities, and administrative devices; pilot with a small group. Only remove standing privileges once legitimate tasks have replacement execution paths and recovery paths are confirmed.

After each wave, test in both directions: approved tasks still succeed and out-of-scope actions are actually blocked. If a task fails, fix permissions based on the specific root cause; do not re-add Domain Admin to the whole team by default.

## 12. Testing separation before acceptance

The checks below must be scheduled and executed on authorized accounts, machines, and scope. There is no need to attempt credential-theft techniques to prove that baseline policies are enforced.

| Test | Expected result | Evidence |
|---|---|---|
| Regular account performs domain admin task | Denied within defined scope | Task outcome, effective permissions, and related logs |
| Domain admin account logs on to regular machine | Blocked for the designed logon types | Effective policy and authentication events |
| Support account resets an object in assigned OU | Succeeds | Operation outcome and appropriate audit |
| Support account modifies out-of-scope privileged object | Denied | Denial outcome and related ACLs |
| Admin accesses AD from approved source | Succeeds when approved and holding required privilege | Ticket, gateway logs, target logs |
| JIT request expires while session remains open | Post-expiration behavior matches designed runbook | Membership, session state, and operation check |
| Modifying membership of intermediate group leading to high privilege | Corresponding monitoring and control present | Group logs, alerts, and response |
| PAM tool disrupted in a prepared scenario | Emergency path works with traceability | Drill record, alerts, and post-event review |

The statement "administrators say they do not use that account on laptops" is a procedural claim, not evidence of configuration preventing use. At acceptance time, clearly distinguish policy rules, configuration, and behavioral verification.

## 13. Common mistakes and how to spot them

### Having two accounts but using both on the same regular laptop

Identities are separated, but the source device is not separated by trust level. A compromised system still has an opportunity to affect the privileged session. Review administrative sources and blocking of high-privilege account logons on regular machines.

### All administrators hold standing Domain Admin

Differently named accounts do not solve overly broad privilege assignment. You must separate tasks and delegate first, then grant domain privileges only to the number of people and duration actually required.

### Putting the account in a vault and considering the job done

A vault protects part of the credential lifecycle. It does not by itself remove direct logon paths, standing membership, overly broad vault admin rights, or sessions persisting after revocation.

### Monitoring only direct members of Domain Admins

Nested groups, primary group settings, and ACL-modification rights can leave the list incomplete. Analysis must include both grant paths and control paths, with documented scope.

### Using session recording instead of privilege limits

Recording helps with post-event audit, but it does not prevent all dangerous changes, does not guarantee visibility into every channel, and does not revoke privileges on the target system. Authorization, access-path control, and system logs are all needed together.

### Blocking logons too broadly and then reopening everything

Usually caused by failing to distinguish logon types, GPO scope, and required tasks. The fix is to pilot, verify effective policy, and open only approved paths rather than maintaining a permanent global exception.

### Break-glass accounts appearing in routine tasks

This indicates normal workflows do not meet operational needs or exceptions lack oversight. Investigate the cause, restore the proper workflow, and handle credentials after use.

## 14. Design exercise

### Scenario

An organization has four teams: helpdesk, application server administration, AD administration, and backup. Every team currently has at least one Domain Admin member. Backup has permission to restore DC virtual machines. Helpdesk needs to reset regular user passwords; the app team needs to restart services; the AD team needs to make domain configuration changes per tickets.

### Requirements

1. Build a matrix of identities, tasks, access sources, and allowed targets for each team.
2. Propose delegated permissions for helpdesk and the app team, explicitly stating which objects must be excluded.
3. Explain why DC-related backup permissions must be assessed at a high trust level.
4. Describe the privilege-grant lifecycle for an AD change: request, approval, grant, use, revocation, and verification.
5. Select at least three pieces of evidence to prove domain admin accounts are not used outside approved paths.
6. Design one test for a session still open when JIT expires and one test for the emergency path.

### Self-evaluation hints

A good design does more than rename groups or add a gateway. It identifies specific tasks, narrow replacement permissions, indirect control paths, how misuse from wrong sources is prevented, and the conditions confirming privileges have ended.

If the design still lets regular accounts reset domain admin accounts, still lets application servers control DC management tools, or does not know which services use domain credentials, separation is incomplete.

## 15. Principles to remember

Domain Admin separation starts by treating domain administration as a high-impact capability used only for tasks that genuinely require it. Privileged identities must be paired with an administrative source of commensurate trust, restricted access targets, and verifiable workflows.

Least privilege reduces scope; JIT reduces duration; vaulting and credential rotation manage secrets; session monitoring together with system logs provide traceability. These mechanisms complement one another, and no single mechanism replaces the entire design.

The ultimate measure is actual behavior: legitimate work still gets done, domain accounts are blocked where they are not allowed, expired privileges are handled properly, and every use can be tied back to an accountable person and an approved request.
