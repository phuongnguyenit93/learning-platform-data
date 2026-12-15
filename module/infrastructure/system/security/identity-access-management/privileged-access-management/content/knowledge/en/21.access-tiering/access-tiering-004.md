# Separating domain admin from server admin in PAM

## 1. Goal of separating the two roles

In Active Directory Domain Services environments, domain administration and member server administration carry different scopes of impact.

In this lesson, **domain admin** refers to roles holding very high administrative privileges over the domain and related identity-controlling components. The `Domain Admins` group is an important example, though not the only source creating equivalent impact.

**Server admin** is the role operating a set of servers or services: patching, configuration, diagnostics, restarting services, and delegated tasks within that scope.

Separating the two roles aims to:

- Avoid using domain administrative privileges for routine member server work.
- Reduce where the highest-privilege credentials and sessions appear.
- Limit the likelihood that a compromised member server leads to identity control.
- Separate permission scope, source machines, tools, and PAM flows.
- Preserve accountability and revocation by work type.

For example, an engineer needing to restart a service on `APP-A-01` does not inherently need permissions to modify privileged groups or domain policies.

Separation is not merely creating two account names. Actual usage paths and controls must align with that boundary.

## 2. Domain admin does not mean every admin account

### 2.1. Domain administration scope

In a typical AD DS domain, `Domain Admins` holds very high privilege. Effective permissions also depend on configuration, ACLs, delegations, and environment mechanisms.

One should not equate administering one domain with all privileges across an entire forest or every trust domain. Domain, forest, and trust boundaries must be evaluated separately.

Tasks that can heavily impact the identity domain include:

- Managing members or permissions of privileged groups.
- Changing policies applied to identity-control components.
- Administering domain controllers and dependencies capable of controlling them.
- Managing key sources, certificates, or identity links carrying significant privilege.
- Modifying delegation rights or tools capable of producing domain changes.

Even within this scope, delegation should be task-scoped. Not every directory task requires using full `Domain Admins` privileges.

### 2.2. Server administration scope

Server admins may need high permissions on assigned servers, but that scope must not automatically expand to all servers or to the identity control plane.

It is necessary to define:

- The set of managed servers or services.
- Tasks to be performed.
- Corresponding local, application, and elevated permissions.
- Related deployment, backup, and monitoring tools.
- Credentials or tokens accessible from the servers.

A server admin with full OS privileges can impact applications and secrets on that server. Therefore, this remains significant privilege requiring appropriate PAM and least privilege.

### 2.3. A domain controller is not an ordinary member server

A domain controller is a server in deployment terms, yet its identity-control function gives it a different impact scope.

Do not place domain controllers into an “all servers” group and let the member-server operations team administer all of them under the same policy.

Similarly, a server named backup, management, or sync may hold the capability to affect the identity domain. Classify by actual control permissions, not solely by OS type or inventory folder name.

## 3. Why using domain admin on member servers creates risk

### 3.1. Lower-privilege environments can affect high-privilege sessions

When an identity with domain administrative rights is used on an application server, the organization introduces a high-privilege context into an environment potentially managed by multiple teams or having a wider exposure surface.

Depending on logon type, protocol, protection mechanisms, and configuration, credentials, tokens, tickets, or identity usage capabilities may appear. A component controlling the server can also influence input, processes, or tools of the session.

Not every connection type stores the same kind of secret. Therefore, one should not interpret every logon as necessarily leaving behind the exact same reusable credential.

Nevertheless, minimizing where domain-administration identities are introduced into ordinary server environments remains a core objective of privilege usage boundaries.

### 3.2. Broad permissions obscure actual needs

If everything runs as domain admin, the system struggles to identify the minimum permissions required for a task. Tools and scripts can gradually come to depend on unnecessary broad rights.

Later, reducing privileges is easily perceived as “breaking workflows”, even though the root cause may be failing to identify the exact permissions requiring delegation.

### 3.3. Hard to contain during an incident

A credential used across many servers with broad domain permissions increases the scope requiring inspection, revocation, and recovery.

Conversely, a server admin identity scoped to a target group helps narrow part of the blast radius. That holds value only if no indirect path remains for server admins to alter the identity control plane.

## 4. Separating by control permissions, not just groups

### 4.1. Group membership is only one source of privilege

An account outside `Domain Admins` may still have the capability to produce equivalent privilege within a scope, for example by:

- Being able to modify a privileged group or object.
- Holding permissions to reset or change authentication methods of sensitive identities.
- Being able to modify policies or tools applied to domain controllers.
- Managing the platform hosting VMs or recovery data of identity components.
- Being able to distribute code running with high privilege on those components.
- Managing a credential-issuance system trusted by many resources.

Each capability must be evaluated based on actual configuration. Not every server named PKI, backup, or monitoring automatically shares the same impact level; what matters is what it is permitted to do.

### 4.2. Tracing control paths

A useful question is:

~~~text
If principal A controls component B,
in what ways can A make B alter C?

If C is an identity-controlling component,
the path A → B → C must be included in the evaluation scope.
~~~

For example, a deployment tool may execute code on domain controllers. The account administering that tool should not be evaluated merely as a server admin of the web interface where it logs in.

### 4.3. Boundaries are often asymmetric

The identity domain can distribute policies or affect permissions on member servers. Tier separation does not mean all downward administrative capability from domain to server disappears.

The goal is to restrict using strong identities in less protected environments while preventing server admin privileges from forming an upward path to the identity control plane.

A domain admin able to alter the protective policy itself remains a very powerful principal. Tiering does not replace controlling, monitoring, and constraining that privilege.

## 5. One person can hold multiple task-based identities

Illustrative example:

| Identity | Purpose | Usage source | Permission scope |
|---|---|---|---|
| `an.work` | Email and daily work | Standard machine | No special administrative rights under this role |
| `an.server` | Operating application server group A | Admin environment for servers | Only assigned targets and tasks |
| `an.directory` | Identity domain administration tasks | Admin environment suited to identity domain | Approved directory task-based permissions |

Names are examples only. The system must link these identities to the same human for lifecycle management and accountability.

One person may be assigned both roles if the organization permits. That does not remove the need to separate usage contexts, credentials, and session scopes.

If a task requires separation between requester and approver, two accounts belonging to the same person do not count as two independent people.

### 5.1. Do not share credentials

Do not set the same password, private key, or secret across identities for switching convenience. One exposed copy can undermine the intended boundary.

Target technical accounts also need an owner and purpose. Do not use a human identity with domain administrative permissions to run services or long-lived automation.

### 5.2. Do not bring high-privilege state into daily environments

Cookies, tokens, browser profiles, password stores, SSH agents, tool configurations, and synchronization mechanisms must be considered.

Creating separate accounts yet using all of them on the same OS that processes email and external content does not achieve the same goal as an appropriately protected administrative source.

## 6. Separating access sources and PAM flows

~~~mermaid
flowchart LR
    U["Same administrator"] --> I1["Server admin identity"]
    U --> I2["Directory admin identity"]
    I1 --> W1["Admin source for member servers"]
    I2 --> W2["Admin source for identity domain"]
    W1 --> P1["Server policy and gateway"]
    W2 --> P2["Directory policy and gateway"]
    P1 --> S["Assigned member server group"]
    P2 --> D["Classified domain controllers and control plane"]
    V1["Server-scoped credentials"] --> P1
    V2["Directory-scoped credentials"] --> P2
    P1 --> L["Identity-linked evidence"]
    P2 --> L
~~~

This is a logical architecture. A shared PAM platform or multiple components may be used, yet actual permission boundaries must be defined.

### 6.1. Directory administrative source

This source must be protected commensurate with the privileges usable from it. Software, remote support tools, endpoint management systems, images, and identity recovery permissions must be evaluated.

Do not use that source as a routine workstation or as a place to routinely administer member servers if doing so breaks the designed boundary.

### 6.2. Member server administrative source

The server admin source needs sufficient tools for the duty without holding directory admin credentials or sessions.

If directory changes are needed to support server work, handle them through a delegated task or separate workflow. Do not bring directory admin credentials into a server session merely to bypass an unexplained permission error.

### 6.3. Shared gateways and vaults require evaluation

A gateway able to fetch secrets for both scopes carries broad impact. Administrative permissions on gateways, connectors, plugins, or vaults can exceed those of ordinary users.

Connectors, secret-usage permission stores, policies, or management zones can be separated by design. Separating folder names inside a vault alone is insufficient if the same administrative role can modify and use all secrets.

One does not automatically need a separate product per tier; enforced boundaries must be proven within the chosen architecture.

## 7. Task delegation instead of broad domain privileges

### 7.1. Routine server work

Examples of needs to map to concrete permissions:

| Task | Scope to examine |
|---|---|
| View service status | Read and query permissions on server or application |
| Restart a service | Control permission for that service per platform capabilities |
| Install updates | Update management flow and corresponding execution rights |
| Change application configuration | Permissions on related configs, secrets, and deployment tools |
| Manage local accounts | Local scope and credential lifecycle |
| Join machine to domain per workflow | Delegated permission and appropriate provisioning flow |

The table does not dictate that every task can be performed with a single permission. Actual tasks and impacts of used tools must be verified.

### 7.2. Directory work can also be narrower

An identity support task or managing a set of objects does not inherently require full domain admin permissions.

Delegation must have clear object and permission scopes. Particular attention is required for credential resets, group membership edits, or ACL edits because they can indirectly grant higher privileges.

Do not check only whether the task succeeds. Verify whether the grantee can use that permission to affect privileged objects outside their duty.

### 7.3. Handling tools that depend on broad permissions

If a tool only works when run as domain admin, determine why: which resources it accesses, which APIs it calls, what permissions it needs, and whether an alternative deployment path exists.

It may be necessary to modify the tool, split steps, use a constrained service identity, or change the workflow. Do not treat a script's demand for broad permissions as sufficient grounds to discard tier boundaries.

## 8. Restricting sign-in and access paths

### 8.1. Separating where identities are used

Policies must define which identity class can log on or open sessions to which resource groups, from which sources, and over which protocols.

Example of intent:

~~~text
Directory administration identity:
  used only for directory tasks from approved sources.

Server admin identity:
  used only for assigned member server groups and tasks.

Standard identity:
  does not inherently become a source for using administrative credentials.
~~~

Enforcement may require coordinating OS policies, PAM conditions, network, application, and management tools.

### 8.2. Distinguishing logon types

Interactive logon, remote desktop, network access, service, and batch have different semantics. A restriction on one type does not automatically cover all remaining types.

When applying policies, inspect nested groups, policy recipients, and dependencies. Do not apply a broad deny template across all accounts and inadvertently break machine accounts, services, or domain operations.

Infrastructure protocols such as authentication and directory lookup serving member servers do not mean users must use domain admin identities to operate them.

### 8.3. Do not protect only RDP or SSH

Management web UIs, APIs, deployment tools, hypervisor consoles, remote support, and out-of-band paths can produce impacts similar to an interactive session.

Tiering must cover control paths, not just common network ports.

A server admin blocked from RDP into a domain controller who can still modify a deployment package running on it represents an incomplete boundary.

## 9. JIT, MFA, JEA, and credentials across the two scopes

### 9.1. JIT for sensitive directory permissions

Organizations can design activation of only the necessary permissions for each task and window when supported by the platform.

Grant conditions, approvers, targets, roles, duration, and revocation mechanisms must be defined. Do not permanently add everyone to a privileged group simply because they might need a rare task.

Group membership changes do not immediately update all previously created tokens, tickets, or sessions. Permission lifecycles must be verified for both new grants and existing sessions.

### 9.2. MFA does not replace tier boundaries

MFA helps authenticate the subject per requirement, yet a domain admin with MFA logging onto a compromised source remains exposed to session and input risks.

Apply MFA alongside an appropriate administrative source, narrow permissions, and controlled credential flows.

### 9.3. JEA on member servers

Diagnostic or operational tasks can be constrained if target capabilities support it and are verified. A server admin role does not have to be full OS privilege for every task.

Permitted tools still need evaluation for shell escapes, script editing, plugin loading, or access to other secrets. A “limited operator” label does not create constraints by itself.

### 9.4. Credentials per scope

Vaults or brokers need policies allowing the right component to use the right credentials. Secret read permissions, mapping edits, target changes, or signing-capability calls all require review.

Do not export directory admin credentials to a server operator simply because they hold a valid PAM session in the server scope.

## 10. Commonly overlooked indirect influence paths

### 10.1. Hypervisors and platforms hosting domain controllers

A platform capable of affecting VMs, disks, snapshots, or memory of identity components can carry high impact.

Actual permissions and protection mechanisms must be evaluated. Do not classify that entire platform's administration group as an ordinary server group if they can control domain controllers within their scope.

### 10.2. Backup and recovery

Permissions to read, modify, or restore identity domain data can impact confidentiality and system control.

Backup repositories, decryption keys, restore permissions, tools, and execution accounts must all be reviewed. A role that only views a backup UI differs from a role that can retrieve or restore sensitive data.

### 10.3. Deployment, patching, and agents

A tool installing packages or running scripts on domain controllers becomes a control path requiring commensurate protection.

An agent serving monitoring does not automatically make every agent-administration permission low-risk. Know what code, configuration, or tasks can be executed on the host.

### 10.4. Certificates, federation, and identity synchronization

Capabilities to issue certificates accepted for privileged identities, edit federation configuration, or alter sync data can create impact paths into the trust domain.

Templates, ACLs, signing rights, issuing sources, and actual synchronization directions must be evaluated. Do not assign a fixed label to every component while ignoring configuration.

### 10.5. PAW and PAM management

Systems controlling directory-admin PAWs or modifying PAM policies for the directory scope can affect the very source and usage conditions of high privileges.

Boundaries are meaningful only when these administrative rights are not inadvertently left inside a broad server admin group.

## 11. Illustrative policy

~~~yaml
# Pseudocode expressing intent, not product configuration.
access_domains:
  directory_administration:
    identities: approved_directory_admin_identities
    source: verified_directory_admin_environment
    targets: reviewed_directory_control_plane
    role: task_scoped_directory_role
    activation: approved_time_bound_grant
    authentication: accepted_privileged_profile
    credential_use: directory_scope_only

  member_server_administration:
    identities: approved_server_admin_identities
    source: verified_server_admin_environment
    targets: assigned_member_server_group
    role: approved_server_task_role
    activation: policy_controlled_grant
    authentication: accepted_privileged_profile
    credential_use: assigned_server_scope_only

boundaries:
  server_role_cannot_modify_directory_admin_authority: required
  directory_identity_not_used_for_routine_member_server_work: required
  evaluate_management_and_recovery_dependencies: required
  evaluate_direct_and_noninteractive_paths: required

evidence:
  link_person_identity_target_grant_and_session: true
  record_boundary_exceptions_and_expiry: true
~~~

The `boundaries` lines are goals that must be mapped to controls and evidence. They do not by themselves prove every ACL, group, policy, deployment tool, and recovery path is correct.

If a platform only restricts a PAM menu, one cannot conclude the server role cannot affect the directory via APIs or out-of-menu tools.

## 12. Running example: service administration and directory changes

### 12.1. Context

An is assigned to operate application A. An incident requires diagnosing a service on `APP-A-01`; another change requires updating permissions of a set of directory objects per workflow.

An is legitimately assigned both roles yet uses separate identities and administrative sources.

### 12.2. Member server work

An uses the server admin identity from an approved source, requesting the diagnostic role specifically for `APP-A-01` via PAM.

The gateway uses a server-scoped credential and maintains the link to An. The target role does not permit editing privileged groups or domain controller management tools.

If a command reports missing directory permissions, An identifies the requirement and goes through a delegated task or another workflow. Do not enter directory admin credentials into the `APP-A-01` session to test.

### 12.3. Directory work

An switches to the appropriate directory administration environment and uses the corresponding identity. The request specifies objects, operations, window, and required approvals.

Permissions are granted per task when supported by the platform, rather than defaulting to full domain admin rights.

Evidence links the human user to the right identity and action. An's two accounts must not count as two independent people if the workflow requires independent approval.

### 12.4. An indirect finding

Review reveals the server admin group can modify a deployment package running on domain controllers. Although they are not in `Domain Admins`, this remains an impact path requiring remediation.

Owner teams reclassify the management scope, restrict distribution rights, and verify the result. Simply removing membership from one direct group will not resolve this path.

### 12.5. Completing the work

Grants and sessions are handled under separate lifecycles. If temporary group membership is removed, it is necessary to know which tokens, tickets, and sessions still retain old context.

Closing a request does not by itself prove every credential usage capability has ended. Unconfirmed parts need explicit status and an owner.

## 13. Roadmap from shared privileges to clear boundaries

### 13.1. Inventory current state

Identify:

- Who currently holds high domain privileges, directly or indirectly.
- Who administers each member server group.
- Sign-in sources and where credentials are used.
- Service accounts, jobs, and tools depending on broad privileges.
- Hypervisor, backup, patching, PAW, and PAM paths.
- Direct sign-ins bypassing managed flows.
- Emergency and recovery paths.

Usage logs help surface dependencies yet do not prove every infrequent job was observed. Owners, configurations, and verification must be combined.

### 13.2. Define required roles and permissions

Build a matrix of tasks, targets, roles, and sources. Determine which permissions can be delegated, which require JIT, and which truly belong to sensitive directory scope.

Do not simply rename legacy groups while keeping all previous permissions intact.

### 13.3. Pilot on a representative scope

Select a representative server group and workload in a safe scope. Test both legitimate tasks and out-of-scope paths.

If something fails, classify the missing permission or unknown dependency. Do not automatically restore domain admin to the whole group to resolve a local error.

### 13.4. Migrate credentials and automation

Replace service or job execution identities when appropriate, with a plan to verify consumers and recovery. Do not lock or rotate shared credentials before knowing necessary impacts.

Accounts no longer needing domain rights must be handled per assessment outcomes, yet changes must preserve designed operational and recovery capabilities.

### 13.5. Expand and re-verify

After rollout, check nested groups, ACLs, distribution policies, key sources, support tools, and exceptions.

Changes to management systems or adding new domain controllers can re-create impact paths. Tiering is a property that must be maintained across the change lifecycle.

## 14. Exceptions, break-glass, and recovery

Rare situations may require broad permissions or alternative access. Exceptions must specify recipient, source, target, task, duration, authority, and evidence.

Do not turn an emergency task into justification for introducing domain admin credentials onto every related server.

Identity-domain recovery paths must be designed for scenarios where normal dependencies such as IdP, PAM, or management networks fail. Know which accounts and credentials work, where they are stored, and who can access them.

Emergency accounts should not become shared accounts for routine work. After use, process temporary permissions, credentials, sessions, and post-review as designed.

If a domain admin identity is suspected compromised, assessment scope may be wider than a single server. If a server admin is suspected compromised, indirect paths to the control plane must still be examined; do not conclude containment solely because the role name is `server admin`.

## 15. Boundary verification

| Scenario | Outcome to confirm |
|---|---|
| Server admin performs exact task on assigned server | Operates within defined permissions |
| Server admin tries out-of-group target | Cannot expand simply because target is also a member server |
| Directory admin identity used for routine server task | Restricted or detected per designed boundary |
| Server role has permission to edit privileged groups | Detected as an impact path needing remediation |
| Server role can reset directory administration identity | Not omitted from indirect permission evaluation |
| Server group administers tool running code on domain controller | That privilege is classified and constrained accordingly |
| Backup tool or hypervisor has rights over identity components | Control scope and owner are defined |
| User alters target or credential mapping in PAM | Does not cross boundary via parameters or configuration rights |
| Access via web, API, service, or batch | Not inferred from RDP blocking results |
| JIT permission expires | New grants, tokens or tickets, and sessions handled per separate semantics |
| Out-of-scope PAW or gateway source | Not bypassed solely because MFA succeeded |
| Exception ends | Temporary permissions, credentials, and paths are checked |
| New server or management tool added | Classification and boundary updated |
| Revoke an account used by multiple consumers | Impact and outcome tracked by scope |

Permission verification can start from configuration, effective permissions, and safe tasks in an appropriate environment. One does not need to alter privileged domain groups or run risky operations in production just to fill out the table.

When evidence is missing for a path, explicitly keep `UNKNOWN` or `NOT_TESTED` per procedure rather than folding it into passing results.

## 16. Evidence and operational metrics

Evidence must link:

~~~text
Human or workload.
Identity used and role scope.
Device source and gateway.
Target, account, and task.
Entitlement, approval, and grant.
Credential or signing capability under appropriate identifier.
Session and observable activity.
Expiry, revocation, and pending items.
Exceptions, group, ACL, or related policy changes.
~~~

Do not store full secrets or authentication tickets merely to prove a session opened. Use event identifiers and log sources that can be correlated.

Trackable metrics include:

- Directory administration identities appearing on out-of-scope sources or targets.
- Server roles with unresolved impact paths to the control plane.
- Service accounts still dependent on broad domain privileges.
- Credentials shared between directory and server scopes.
- Overdue exceptions.
- Gateways or management tools with broader scope than designed.
- Expired grants with unconfirmed session outcomes.
- Unclassified new resources.

Denominators must be clear. Reducing `Domain Admins` headcount does not by itself prove all equivalent privileges were reduced or that the two scopes were completely separated.

## 17. Applied exercise

A team uses the same domain admin account to administer applications, read email, and access domain controllers. After a reorganization, they create separate server admin accounts and remove those accounts from `Domain Admins`. However, the server admin group still administers the deployment tool running on domain controllers, the backup console, and the PAWs of directory administrators. Targets also accept direct sign-ins bypassing PAM.

Analyze:

1. Which credential sources and high-privilege sessions are being used out of scope?
2. Why are creating new accounts and removing one membership insufficient?
3. Which indirect impact paths must be inventoried?
4. Which server tasks can use narrower permissions or task-based delegation?
5. How must PAW sources, gateways, and credential usage rights be separated?
6. What does JIT expiration prove and fail to prove regarding tokens, tickets, and sessions?
7. What evidence is required before concluding server admins no longer hold unintended paths controlling the directory?
8. How must emergency paths be operated and closed?

A design that meets its goals must accurately reflect control permissions, where identities are used, and dependencies. Separating domain admin from server admin holds value when member server work does not entail exercising or controlling identity-domain privileges outside granted scope.
