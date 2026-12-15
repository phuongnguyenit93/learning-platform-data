# Group Policy admin control

## 1. Why is Group Policy administration a special privilege?

In Active Directory Domain Services (AD DS), Group Policy is the mechanism for distributing configuration to users and computers within managed scope. A Group Policy Object (GPO) can affect security policies, user rights, firewalls, service configurations, logon or startup scripts, and many other settings.

Therefore, permission to edit a GPO is not merely permission to change a configuration document. In some cases, someone permitted to modify a GPO applied to servers can cause changes to execute on those servers with high privileges. If a GPO affects domain controllers or privileged administrative workstations, impact can spread across the entire domain.

**Group Policy admin control** is controlling who can create, read, edit, link, change permissions on, and delete GPOs; at what scope, during which time window, under which approval, and with what retained evidence.

In the Privileged Access Management (PAM) module, the goal is identifying genuinely needed privileges, granting least privilege, limiting execution duration, monitoring sessions, and verifying outcomes on target systems. Putting the Domain Admin password in a vault does not by itself solve GPO authorization.

This lesson focuses on GPOs in AD DS environments. MDM policies or Local Group Policy on standalone machines have different management mechanisms; they can jointly affect final configuration yet are not treated as the same privilege object type.

## 2. Learning objectives

After this lesson, you can:

- Distinguish permission to edit a GPO from permission to link a GPO to a domain or OU.
- Identify GPO permissions that can become privilege-escalation paths.
- Design role-based authorization aligned with system sensitivity levels.
- Organize GPO change sessions using JIT privileges, separate admin accounts, and PAM.
- Prepare baselines, testing, phased rollout, verification, and recovery.
- Collect evidence of operator, changed contents, and effective state on target machines.

## 3. GPO model: object, contents, links, and effect

### 3.1. Components requiring protection

A GPO can be viewed as a logical object with two primary storage parts, brought into deployment scope via links:

| Component | Storage location | Administrative significance |
|---|---|---|
| Group Policy Container | Active Directory | Metadata, status, and GPO-related attributes |
| Group Policy Template | SYSVOL | Configuration files, scripts, and policy-processing contents |
| GPO Link | Site, domain, or OU | Defines target scope eligible for the GPO and link attributes |

Linking is not synonymous with permission to edit a GPO. Permissions on the GPO and permissions on the link-holding container are separate administrative boundaries.

Supported tools such as Group Policy Management Console (GPMC) keep operations consistent. Directly editing ACLs or SYSVOL contents out-of-band can create discrepancies between components and lose change trails.

### 3.2. Flow from administrator to target machine

~~~mermaid
flowchart LR
    A[Administrator with JIT privilege] --> B[Edit assigned GPO]
    B --> C[GPO in AD and SYSVOL]
    D[Link management right at OU] --> E[Link GPO]
    C --> E
    E --> F[Scope and applicability conditions]
    F --> G[Client processes Group Policy]
    G --> H[Effective configuration]
    H --> I[Verification and evidence]
~~~

A change saved successfully in GPMC does not prove target machines received or successfully processed it. Account for scope, filtering, precedence order, refresh timing, AD/SYSVOL replication, and individual client-side extension outcomes.

### 3.3. Edit rights and applied scope create combined risk

Suppose account A has permission to edit GPO "Server Baseline," without permission to link GPOs to new OUs. If that GPO is already linked to the OU containing all production servers, A can still create broad impact through the existing link.

Conversely, account B cannot edit GPOs yet holds link-management rights on a critical OU and can change which policies enter that OU's processing scope.

Therefore, inventory must answer all four questions:

1. Who can modify a GPO's contents or permissions?
2. Who can alter links, ordering, and enforcement attributes on containers?
3. Which systems does the GPO currently affect?
4. Are there dependent resources such as scripts or shares that others can modify?

## 4. Privileged operations to separate

### 4.1. Common permission sets

GPMC provides permission levels and delegation capabilities for GPO administration. Display labels may depend on UI language, yet distinguish these meanings:

| Operation | Impact | How to constrain |
|---|---|---|
| Create new GPO | Creates new policy object in domain | Grant only to groups needing creation with owner-tracking workflows |
| Read GPO | View config or support policy processing | Do not treat read rights as admin rights |
| Edit settings | Modify GPO configuration content | Assign exact GPO and role; still treat as special privilege |
| Delete GPO | Removes GPO, risking policy disruption | Separate from daily config editing where possible |
| Modify GPO security | Change DACLs, grant rights, or alter targets | Restrict tightly since it can grant rights to others |
| Manage links | Add, remove, reorder, or alter link attributes | Delegate on exact site, domain, or OU to manage |
| Edit WMI filters | Alter machine-selection criteria | Treat as part of scope control |
| Edit dependent resources | Modify scripts, packages, or policy-referenced files | Protect commensurate with resource execution intent |

Common GPO levels include "Read," "Edit settings," and "Edit settings, delete, modify security." Never grant the last level merely because an operator needs to adjust a few settings.

"Edit settings" is also not safe to grant broadly. Different settings within the same GPO can have vastly different impacts. GPMC does not offer a general per-setting permission model guaranteeing editors change only approved settings.

### 4.2. Separating creation rights from link rights

Members of Group Policy Creator Owners can create GPOs per domain permissions; creating does not automatically grant permission to link GPOs to every OU. Check effective permissions and owners of created GPOs.

A common design is:

- Engineering teams may prepare GPOs within assigned administrative scope.
- Production-environment owners control linking and rollout.
- Approvers inspect both GPO contents and target scope before granting change privileges.

This separation reduces the ability of one person to both craft dangerous content and expand its applied scope. However, already-linked GPOs still require strict content-edit controls.

### 4.3. Object owners and DACL-modification rights

Listing only groups with "Edit settings" is insufficient. Object owners and rights such as modifying DACLs can also enable a principal to grant additional rights under Windows security mechanics.

During reviews, inspect owner, explicit ACEs, inherited ACEs, and nested members. Someone absent from direct ACL entries may still receive rights through multiple group layers.

Do not use bulk deny ACEs to compensate for overly broad group models. Deny ACEs complicate reasoning about effective permissions and risk outages. Prefer removing unnecessary permissions at the grant source and designing clearly scoped groups.

## 5. Sensitivity classification

### 5.1. Classifying by affected systems

GPO sensitivity depends on where it can cause changes, not solely on the GPO's name.

| Scope | Example affected systems | Governance requirement |
|---|---|---|
| Critical identity systems | Domain controllers, AD recovery infrastructure | Dedicated admin accounts and machines; strict approval |
| Business servers | Application servers, management servers | Per-OU or system-group rights; phased rollout |
| User workstations | Endpoints and application settings | Separate approver and executor for major changes |
| Test environments | Lab OUs, representative test machines | Manage so no reverse path reaches production |

Tier naming is decided by the organization. What matters is that workstation admin accounts must not be able to edit policies governing critical identity systems.

### 5.2. Easily missed boundary-crossing paths

Pay special attention to:

- Shared GPOs linked into multiple OUs of differing sensitivity levels.
- Scripts stored on a share writable by a lower-privilege group.
- GPOs targeting administrative workstations edited by the regular endpoint team.
- GPOs inadvertently altering local administrator group membership on out-of-scope servers.
- GPOs with modify-security rights assigned to groups containing regular user accounts.

If a GPO serves systems at differing sensitivity levels, protect the GPO at the highest tier in its impact scope, or split it into GPOs with independent owners and lifecycles.

## 6. Applied scope: do not confuse with edit rights

### 6.1. Processing order and inheritance

The basic Group Policy processing model follows Local, Site, Domain, then OU, with parent OUs before child OUs. When multiple policies configure the same setting, order and setting behavior determine the final result.

Within the same container, link order affects precedence; link order 1 typically holds highest precedence in that container. "Enforced" and "Block Inheritance" alter how inheritance is processed. A GPO can also disable its Computer Configuration or User Configuration half.

This is a foundational analysis model, not a substitute for inspecting Resultant Set of Policy. Some settings behave cumulatively, require logoff or reboot, or follow extension-specific behavior.

Enforced is a link attribute, not a way to grant GPO edit rights. Block Inheritance on an OU is also not a measure to strip admin rights from someone who can edit the GPO.

### 6.2. Security filtering

For an object to receive a GPO, scope and processing-permission conditions must align. "Read" and "Apply Group Policy" permissions serve different roles:

- "Read" allows reading the object or content per corresponding rights.
- "Apply Group Policy" participates in deciding whether the object applies the GPO.
- Having edit permission on a GPO does not mean that machine or user is an applied target.

Do not mechanically remove Authenticated Users just to narrow target objects. When using security filtering for user policies, ensure relevant computers still hold necessary read permissions during policy processing. Read can be kept for an appropriate group while granting Apply to the target group, verified with representative accounts and machines.

Review Scope and Delegation tabs together in GPMC. Changing filters can simultaneously alter read or apply permissions depending on the operation performed.

### 6.3. WMI filters and loopback processing

WMI filters limit which machines meet conditions to process a GPO. Wrong conditions can prevent policy application; complex queries can also impact processing time.

Loopback processing changes how user policies are selected based on computer location, commonly seen on shared machines or special access environments. Therefore, inspecting only the user's OU can miss actual impact.

Change workflows must document security filters, WMI filters, loopback settings, and related link attributes. These belong to deployment scope, not minor details.

## 7. Designing least-privilege delegation

### 7.1. A reference role model

Suppose an organization has a "Workstations" OU, an "Application Servers" OU, and a separately protected domain controller scope.

| Role | Permitted actions | Rights to avoid granting by default |
|---|---|---|
| Viewer and auditor | Read configs, view approved reports | Edit content or alter ACLs |
| Config preparer | Edit designated test GPOs | Edit production GPOs or link at domain root |
| Endpoint deployer | Edit GPOs and links within approved endpoint scope | Rights over server or domain controller GPOs |
| Server deployer | Edit designated server GPOs per change | Modify security of all domain GPOs |
| GPO platform admin | Manage delegation, owners, and structure per task | Unmonitored standing privileges |
| Emergency responder | Temporary rights per break-glass workflow | Bypassing evidence and post-event review |

Roles must be implemented as groups with owners, member lists, approval rules, and review cycles.

### 7.2. Granting privileges via dedicated groups

An illustrative naming pattern:

~~~text
GG-PAM-GPO-WS-EDIT-JIT
GG-PAM-GPO-WS-LINK-JIT
GG-PAM-GPO-SRV-EDIT-JIT
GG-PAM-GPO-SECURITY-ADMIN-JIT
~~~

Permissions are assigned to appropriately scoped groups. PAM or JIT workflows govern how long administrators belong to the group, depending on infrastructure capabilities. JIT provides just-in-time access; JEA can constrain admin operations exposed through a properly designed endpoint.

Do not treat an interactive GPMC session able to edit an entire GPO as "per-setting JEA." Achieving that granularity requires an intermediate management mechanism, validated inputs, and appropriately designed underlying permissions.

Distinguish:

- When the PAM system records the privilege grant.
- When group membership replicates or is recognized.
- When new access tokens or auth sessions contain the needed rights.
- When rights are removed and surviving sessions are terminated.

Never claim "after 30 minutes all rights vanish immediately" without testing how tokens, tickets, remote sessions, and group membership changes behave in that specific environment.

### 7.3. Administrative accounts and operating environment

Operators use dedicated administrative accounts, never daily email or web-browsing accounts, to manage sensitive GPOs.

Sessions can traverse dedicated admin machines or PAM-controlled jump hosts. Protect access paths to both domain controllers and the SYSVOL share; recording a GPMC window does not stop another edit path if ACLs or connectivity still allow it.

If using a credential vault, avoid turning one shared account into the sole identity in logs. PAM session records must map the real human, used account, timestamps, and related change. Named individual accounts generally yield clearer traceability when infrastructure supports them.

For vault-managed credentials, checkout, checkin, or rotation must follow mechanisms supported by the account and apps. Never rotate passwords mechanically in ways that break services or skip terminating open sessions.

## 8. GPO change workflow in PAM

### 8.1. Pre-request change record

A change request should specify at minimum:

~~~text
Change ID: CHG-EXAMPLE-042
Objective: Adjust an approved security setting
GPO: Exact display name and GUID
Scope: Specific target OUs and machine groups
Setting: Policy path, before and after values
Impact: Services, users, effective timing
Needed rights: Edit settings; link rights if genuinely required
Timing: Execution window and JIT privilege duration
Testing: Representative machines, pass/fail criteria
Recovery: Backup, prior config, how to restore links
Evidence: GPO reports, logs, client outcomes, and PAM records
~~~

GUIDs prevent confusing GPOs with similar or renamed display names. Display names remain useful operationally yet should not serve as the sole identifier in evidence.

### 8.2. Operational sequence

1. Requester describes the change and scope.
2. Service owner and security approver assess by risk level.
3. Executor captures baseline and confirms recovery plan.
4. PAM grants least privilege during the approved window.
5. Executor opens the appropriate admin session and verifies identity.
6. Test change on pilot scope or prepared test GPO.
7. Compare before and after reports, then deploy in waves.
8. Verify effective state and service health on target systems.
9. Close session, revoke privileges, and verify revocation.
10. Store evidence, confirm outcome, and close change.

Someone holding "Edit settings" can still alter content outside the record. Therefore, approval must pair with before/after content comparison, session monitoring, and outcome review.

### 8.3. Changes risking administrative lockouts

Changing logon rights, firewall configs, remote access restrictions, or local admin groups can cut off recovery paths.

Before rollout, check:

- Whether backup administrative paths actually work.
- Whether recovery accounts are affected by the same GPO.
- Whether the pilot represents production across roles, OUs, and filters.
- Which conditions force stopping rollout.
- Who owns deciding recovery if primary sessions are lost.

Never test changes capable of locking out all administrative paths directly on the domain root or all server OUs.

## 9. Inventorying and generating evidence with admin tools

The following examples assume the Group Policy PowerShell module and appropriate RSAT tools are installed, the account holds needed rights, and approved output directories exist.

Domain names, OUs, GUIDs, and paths are examples; replace with verified values. Reports can contain sensitive configurations and must be saved with appropriate ACLs.

### 9.1. Locating a GPO by GUID and viewing permissions

~~~powershell
Import-Module GroupPolicy

$gpoId = [guid]'11111111-2222-3333-4444-555555555555'
$domainName = 'corp.example'

Get-GPO -Guid $gpoId -Domain $domainName |
    Select-Object DisplayName, Id, Owner, GpoStatus,
        CreationTime, ModificationTime

Get-GPPermission -Guid $gpoId -Domain $domainName -All |
    Select-Object Trustee, Permission, Inherited
~~~

Outputs identify trustees and permission levels represented by the tool. They do not compute every nested-group path or replace checking OU permissions and dependent resources.

To confirm effective rights, combine group member lists, actual ACLs, owner, and link scope. Do not automatically delete an ACE just because a group name looks unfamiliar; identify owner and dependencies first.

### 9.2. Viewing inheritance and links on an OU

~~~powershell
$targetOu = 'OU=Workstations,DC=corp,DC=example'

$inheritance = Get-GPInheritance -Target $targetOu -Domain $domainName

$inheritance |
    Select-Object Path, GpoInheritanceBlocked

$inheritance.GpoLinks |
    Select-Object DisplayName, GpoId, Enabled, Enforced, Order

$inheritance.InheritedGpoLinks |
    Select-Object DisplayName, GpoId, Enabled, Enforced, Order
~~~

This command returns link and inheritance info at the queried scope. Do not read a parent OU once and conclude all child OUs share the same outcome. OU delegation rights must also be checked separately using approved AD security viewers.

### 9.3. Exporting reports and creating backups

Exporting reports reads configs while writing evidence files. Backups generate backup data; use access-controlled locations.

~~~powershell
$evidenceDirectory = 'C:\PAM-Evidence\CHG-EXAMPLE-042'
$backupDirectory = 'C:\PAM-Backup\CHG-EXAMPLE-042'

$xmlBefore = Join-Path $evidenceDirectory 'gpo-before.xml'
$htmlBefore = Join-Path $evidenceDirectory 'gpo-before.html'

Get-GPOReport -Guid $gpoId -Domain $domainName -ReportType Xml -Path $xmlBefore
Get-GPOReport -Guid $gpoId -Domain $domainName -ReportType Html -Path $htmlBefore

Backup-GPO -Guid $gpoId -Domain $domainName -Path $backupDirectory
~~~

Also store GUID, domain, timestamp, exporter, and backup identifier. Exported configs can reveal internal paths or security policies, so never place them in public repositories.

A GPO backup is not a backup of the whole OU structure, links, group memberships, or policy-referenced resources. Those items require their own evidence and recovery plans.

After changes, export a new report to a separate file and compare against baseline. Do not overwrite the prior copy; keeping both states supports auditing out-of-request edits.

## 10. Verification on target machines

### 10.1. Do not equate "edited" with "applied"

Four milestones must remain distinct:

| Milestone | What is confirmed | What is not yet confirmed |
|---|---|---|
| Saved | Admin tool recorded change | Domain controllers converged |
| Replicated properly | AD and SYSVOL verified per procedure | Clients received and processed |
| Processed on client | Group Policy results and logs exist | Business services still work properly |
| Accepted | Settings and behavior on test sample pass | All machines outside sample converged |

Phased rollout progressively expands verification coverage while controlling impact.

If domain controllers are not yet consistent, connecting to different DCs can yield differing observations. Identify which DC is used and coordinate replication checks rather than repeatedly editing the GPO.

### 10.2. Checking Resultant Set of Policy

On the pilot machine, with appropriate context and rights:

~~~powershell
gpresult /r
gpresult /h "C:\PAM-Evidence\CHG-EXAMPLE-042\pilot-gpresult.html"
~~~

Reports identify applied GPOs, filtered GPOs, and processing info for the machine or user in the collected context. For computer and user halves, ensure the report reflects the exact object under test.

Combine this report with the Microsoft-Windows-GroupPolicy/Operational log channel, relevant extension error logs, and direct checks of settings or business behavior.

If proactive refresh is needed, run inside an approved window:

~~~powershell
gpupdate /target:computer
~~~

Some changes require logoff or reboot. Refreshing does not guarantee every setting takes effect immediately, and forcing simultaneous refreshes can create load or disruption. Scope and execute only per the change plan.

### 10.3. Verifying JIT privileges

Beyond policy outcomes, verify:

- Executor held rights only on approved GPOs and containers.
- Session used the exact administrative account and machine.
- No unrequested group members or ACLs were added.
- Temporary rights were removed after completion.
- Surviving sessions and credentials were handled per PAM revocation mechanisms.

Do not test by attempting to edit sensitive out-of-scope GPOs. Assess permissions using read tools, test groups, and authorized environments.

## 11. Evidence and auditability

### 11.1. A complete traceability chain

A solid record links:

~~~text
Real human
  -> change request
  -> approver
  -> granted privileges and duration
  -> account and administrative session
  -> GPO GUID and link scope
  -> before/after contents
  -> client outcomes
  -> privilege revocation and change closure
~~~

Session video alone cannot precisely show before/after config states. A diff alone cannot identify who acted through a shared account. Evidence sources complement each other.

Evidence needs consistent timestamps, protected storage, and retention aligned with internal rules. Avoid letting someone permitted to edit GPOs also erase all traces in the evidence store.

### 11.2. Log sources

Usable sources include:

- PAM logs: approval, grant, session start, session end, and revocation.
- Domain controller Security logs when suitable audit policies and SACLs are configured.
- AD object change trails, including GPO metadata and link attributes.
- File and permission monitoring in SYSVOL per system capabilities.
- Before and after GPO reports.
- Group Policy processing logs and target-machine check results.

For instance, Directory Service Changes events such as 5136 can assist in observing AD object changes when audit conditions align. Do not treat one Event ID as the sole or default source for all GPO edits. SYSVOL contents and container links may require separate tracking sources.

### 11.3. Changes requiring alerts

Prioritize detecting:

- Adding groups with GPO edit or GPO modify-security rights.
- Sensitive GPOs changing owner.
- Changes to scripts, scheduled tasks, or settings executable with high privileges.
- New GPO links at domain root or critical OUs.
- Changes to Enforced, Block Inheritance, security filters, or WMI filters outside change control.
- GPO disabled or Computer/User configuration half disabled.
- Operator making changes outside an approved session or time window.
- JIT privileges not removed or groups gaining standing members.

Alerts need GUID, affected object, account, timestamp, and related change. A bare "GPO changed" alert rarely gives on-call staff enough to prioritize.

## 12. Recovery and incident handling

### 12.1. Recovering by change type

Not every incident is solved simply by unlinking.

| Incident | Recovery direction to evaluate |
|---|---|
| Wrong setting inside GPO | Return value to approved baseline or restore appropriate GPO |
| Linked to wrong OU | Restore links, order, and pre-change attributes |
| Wrong security filter | Restore read/apply rights and re-check target objects |
| GPO ACL broadened | Revoke unauthorized rights, verify owner and grant paths |
| Dependent script altered | Restore resource, inspect write permissions and execution scope |
| Change already created machine-side effects | Remediate residual state if removing policy does not revert |

Some settings or policy-triggered actions leave persistent state after the policy stops applying. Therefore, "unlink" is not synonymous with "full rollback."

When using backups, verify exact domain, GPO, backup copy, and target state. Restoring a GPO can roll many settings back to an older version, including legitimate edits made after that backup timestamp. Review conflicts before executing.

### 12.2. Suspected GPO abuse scenario

1. Identify potentially affected GPOs, links, and systems.
2. Activate response workflow and assign decision authority.
3. Preserve relevant logs, reports, and data as practically feasible.
4. Restrict unauthorized edit paths, suspected accounts, or sessions.
5. Stop further spread using operationally assessed measures.
6. Restore configurations and related resources from trustworthy baselines.
7. Inspect target machines, credentials, and signs of persistence.
8. Review root cause: ACLs, nested groups, JIT, admin machines, or dependent resources.

Do not immediately delete GPOs or logs just to make alerts vanish. At the same time, preserving evidence does not mean delaying all containment while systems remain impacted; responders balance both objectives in the specific situation.

After an incident, re-examine standing rights and alternate admin paths. Restoring GPO content while leaving compromised accounts or ACLs intact invites recurrence.

## 13. Real-world scenario: delegating to the endpoint team

### Context

The endpoint team needs to manage workstation baselines. Previously, a shared admin group could edit many GPOs, including server GPOs. The organization wants to transition to PAM and reduce standing privileges.

### Analysis

Simply placing the shared account's password in a vault does not resolve privilege scope. You must identify which GPOs the endpoint team actually uses, where they link, and which other principals can modify dependent resources.

Inventory reveals the "Common Security Settings" GPO applies to both workstations and servers. Granting edit rights on this GPO to the endpoint team still grants privileges beyond their job scope.

### Design

- Split baselines by scope with appropriate owners and governance lifecycles.
- Assign workstation GPO edit rights to a dedicated JIT group.
- Grant link management on workstation OUs to a separately approved role.
- Restrict ACL modification and GPO deletion to a controlled platform role.
- Use dedicated administrative accounts in a protected operating environment.
- Pilot and compare before/after reports.
- Monitor contents, links, permissions, and referenced resources.

### Acceptance criteria

The endpoint team performs approved tasks without receiving server GPO edit rights; changes have evidence; privilege expiration is verified; pilot machines and rollout waves meet technical criteria.

Splitting GPOs requires testing because it can alter precedence or config interactions. Never copy, split, and link in bulk while skipping effective-state analysis.

## 14. Controlled hands-on exercise

Practice in a lab domain or authorized scope. Use a test GPO, a pilot OU, and a low-impact setting chosen by the instructor.

### Part A — Mapping permissions

1. Record the GPO GUID, owner, and status.
2. List trustees with read, edit, and modify-security rights.
3. Identify nested groups leading to operators.
4. List links and link attributes within lab scope.
5. Identify accounts able to manage links on the pilot OU.
6. Check whether the GPO references external files or scripts.

The deliverable is a table showing clearly "who can edit content," "who can edit scope," and "which machines can be affected."

### Part B — Executing a JIT change

1. Prepare a request with before/after settings and verification criteria.
2. Export reports and create a backup in an approved location.
3. Receive temporary privileges for the exact GPO.
4. Verify rights in a fresh session if required by the authentication mechanism.
5. Edit the exact test setting and save the post-change report.
6. Verify outcome on the pilot machine.
7. Close session and verify privilege revocation.

Do not use Domain Admin just to bypass delegation in the exercise. If a task fails, identify which permission is missing before considering broadening access.

### Part C — Recovery drill

Restore the test value to its prior state per plan. If links or filters changed, restore those components separately. Re-check both policy and client state.

Final evidence must show executor, granted rights, changed content, application outcome, recovery, and privilege revocation.

## 15. Common design mistakes

| Mistake | Why it is problematic | Adjustment |
|---|---|---|
| All GPO admins are Domain Admins | Rights far exceed tasks | Delegate per GPO and container; use temporary rights |
| Inventorying only GPO ACLs | Misses links, owners, and dependent resources | Assess the entire control path |
| Assuming GPO editors must be applied targets | Confuses admin rights with policy-processing rights | Analyze both permission sets separately |
| Granting "delete, modify security" for setting edits | Risks privilege escalation or unintended deletion | Grant minimum needed and verify effective rights |
| Blindly removing Authenticated Users from every GPO | Can break read rights needed for processing | Design clear Read/Apply and test on clients |
| Sharing GPOs across sensitivity boundaries | Lower-privilege groups impact sensitive systems | Separate lifecycles or protect at highest tier |
| Watching only PAM video | Insufficient to prove final configuration | Add reports, diffs, and client outcomes |
| Keeping admin session open after JIT expires | Tokens or sessions may retain access | Verify revocation and terminate sessions |
| Having GPO backup so skipping links | Backups do not cover full deployment topology | Separately save topology, filters, and dependencies |
| Treating unlink as full rollback | Already-applied effects may remain | Inspect actual state on machines |

## 16. Self-check questions

**1. Can someone without GPO link rights affect thousands of machines?**

Yes, if they can edit a GPO already linked and applying to those machines. Edit rights must be evaluated alongside existing link scope.

**2. Why must "Edit settings" still go through PAM?**

Because GPO content can alter security configurations and execution behavior on target systems. Lacking ACL-edit rights does not eliminate risks from editable content.

**3. Does an OU link manager need GPO content-edit rights to introduce risk?**

Not necessarily. Changing linked GPO sets, ordering, or enforcement attributes can alter effective configuration, depending on related rights and conditions.

**4. Why are before/after reports not enough to close a change?**

Reports show saved configuration, not whether clients processed successfully or services function properly. Target machines and privilege revocation must still be verified.

**5. Does removing members from a JIT group mean all sessions lose privileges immediately?**

No such conclusion can be drawn. Consider tokens, tickets, connections, replication, and session-termination mechanisms, then verify the result.

**6. Why protect scripts referenced by GPOs?**

If others can edit the script, they can influence executed content without touching the GPO itself. Write rights on dependent resources can become a privilege path.

**7. After unlinking, do machine states still need checking?**

Yes. Some configs or actions leave lingering effects. Verify final state rather than looking only at links.

## 17. Principles to remember

Group Policy administrative rights are special privileges because they can turn into control over configurations and behaviors across many systems. Risk is determined by GPO permissions, link permissions, target scope, and dependent resources.

A strong PAM design grants exact rights to exact GPOs and containers, limits duration, uses traceable identities, tests on narrow scope, and verifies actual client configuration.

A change should only be considered operationally complete when content, scope, effectiveness, service health, and privilege revocation all have appropriate evidence.
