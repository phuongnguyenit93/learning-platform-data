# Tiered privileged accounts

## 1. Why partition privileged accounts by system tier?

In PAM — Privileged Access Management, an **administrative tier** is a layer separating control permissions and trust relationships across system groups. Tiered accounts are accounts or privileged contexts used only within an administrative scope suited to that layer.

The goal is preventing compromise of a lower-scope system from becoming a path to obtain credentials or exercise administrative permissions over a higher-impact scope.

For example, an engineer administers both employee workstations and the central identity system. Using the same full-privilege account to log into both places allows a compromised workstation to become a point for exposing or abusing identity-system administration context. An incident on an endpoint can then spread across many systems.

Tiering must simultaneously answer:

- Which systems does this account actually control?
- On which resources and from which administrative environments is it permitted for use?
- Where can its credentials, tokens, or sessions be exposed?
- Which platforms can alter or take over its permissions?
- Are there indirect paths crossing boundaries between tiers?

Creating names like `admin-t0`, `admin-t1`, and `admin-t2` is only a representation. Boundaries hold value only when enforced through permissions, login conditions, credential protection, administrative environments, and related controls.

## 2. How do administrative tiers differ from other classifications?

| Classification | Primary question | Why it cannot fully substitute for administrative tiers |
|---|---|---|
| Business criticality | What happens if the system goes down or loses data? | A small system able to issue identities for many systems still carries huge control influence |
| Development, staging, production | Which operational stage or environment does the resource belong to? | Production contains multiple control layers; non-production tools can still hold permissions impacting production |
| UI, application, data layers | What function does the component perform in software architecture? | Functional layering does not fully describe control permissions and credentials |
| Support levels or staff seniority | Who handles which type of request? | Job titles and tenure do not determine which systems an identity is allowed to control |
| Role labels inside a product | What is the permission set within product scope? | A role may have indirect paths to another product or administrative domain |
| Administrative tier | Who or what can control, authorize, or take over what? | Must be built from actual permission relationships |

Two systems with the same business criticality are not necessarily in the same administrative tier. Conversely, two systems with different functions may need equal protection if one can directly take over administrative control of the other.

Also separate **tier** from **horizontal scope**. Two accounts in the same tier may still belong to different customers, environments, or network zones and must not access one another.

## 3. A three-tier model to understand the principle

The following illustrative model can be used to learn separation principles. It is not a mandatory numbering convention for every organization or platform.

| Illustrative tier | Control scope | Examples to evaluate |
|---|---|---|
| Tier 0 | Identity, authorization, or platform mechanisms capable of taking over highest administration within the considered domain | Central identity systems, root administrative permissions, platforms holding credentials or equivalent control capabilities |
| Tier 1 | Servers, applications, and operational infrastructure within defined scope | Application servers, databases, resource groups, and infrastructure appliances lacking paths to control Tier 0 |
| Tier 2 | Workstations and user endpoints within defined scope | Employee devices, endpoint support tools, local administrative accounts serving support |

In this lesson, "higher tier" refers to the layer with more sensitive control capability; under the illustrative numbering, Tier 0 is higher than Tier 1 and Tier 2. Hierarchy should not be inferred solely from numbers if an organization uses a different convention.

### Do not tier solely by machine type or product label

An ordinary server initially placed in Tier 1 on a diagram may need Tier 0 protection if it genuinely holds permissions controlling the Tier 0 identity system.

Similarly:

- Virtualization platforms capable of controlling identity virtual machines must be evaluated by that control capability.
- Backup systems capable of restoring or modifying sensitive identity components require review of permissions and recovery paths.
- Deployment systems able to execute code on Tier 0 resources carry very different trust relationships from tools deploying only regular applications.
- Certificate or key management components able to issue, use, or alter sensitive authentication mechanisms must be evaluated by actual impact scope.
- A log system merely receiving events does not automatically hold administrative permissions over all log senders. Even so, permissions to modify or delete evidence still require commensurate protection.

Not every hypervisor, backup store, deployment tool, or certificate platform automatically belongs to Tier 0. Examine effective permissions, configurations, managed objects, and concrete impact paths.

### Tiers in cloud and hybrid environments

In cloud environments, boundaries may lie at organizations, tenants, accounts, projects, subscriptions, identity platforms, or centralized management systems. Do not merely copy tier labels from a traditional server environment and assume all permissions are covered.

An account without OS login permissions can still assign cloud administrative roles, attach identities to workloads, or alter trust policies. These capabilities must appear in the tier model.

## 4. Deriving tiers from control relationships

A useful approach is mapping relationships among identities, management platforms, credentials, and resources.

```text
A component capable of:
    - Granting or editing permissions of another component
    - Executing code with high privileges on another component
    - Reading or using credentials of another component
    - Altering trust state or recovery mechanisms of another component
        -> Must be evaluated as a control path
```

Example:

```text
Platform management host A
    -> controls hypervisor B
        -> capable of affecting identity host C
            -> C grants permissions across many systems
```

If those capabilities genuinely allow taking over administrative control of C, then A and B cannot be protected like lower components simply because of initial names or functions. Two main directions exist: raise protection proportionally, or change architecture to eliminate or restrict that control path with an enforced boundary.

Not every network connection or functional dependency equals control permission. An application calling an authentication service does not thereby administer the authentication service. Evaluate actions, credentials, conditions, and trust mechanisms rather than merely drawing network lines.

### Indirect paths easily missed

- Editing scripts or templates executed with high privileges in another tier.
- Changing group memberships, policies, or role-activation conditions.
- Resetting passwords, authentication factors, or recovery methods of accounts in another tier.
- Reading secret stores, keys, or tokens spanning multiple tiers.
- Controlling jump hosts, administrative workstations, or places holding privileged sessions.
- Managing backups, machine images, or configurations restorable onto higher systems.
- Creating or using workload identities with permissions on more sensitive systems.

Tiering results must reflect paths usable in practice, even when accounts carry no "senior admin" label.

## 5. Separating accounts and usage contexts

### 5.1. One person may need multiple accounts or contexts

An engineer holding duties across multiple tiers should not default to using the same privileged principal everywhere. Separate per-tier accounts, temporary roles, or combinations supported by the platform can be used.

Illustrative examples:

| Context | Purpose | Scope |
|---|---|---|
| Regular working identity | Reading documents, communicating, non-privileged work | Holds no standing sensitive administrative rights |
| Endpoint administration | Supporting assigned workstations | Tier 2 and corresponding endpoint scope |
| Application administration | Operating assigned servers or applications | Tier 1 within defined resource domain |
| Identity administration | Managing central authorization mechanisms | Tier 0 per assigned policies and tasks |

Not everyone needs all four contexts. Grant only what is genuinely required; account count is not a goal in itself.

Each principal must link to its user, permission owner, purpose, and lifecycle. Account names in governance documents serve only identification; they are not security mechanisms.

### 5.2. Do not use higher-tier credentials on lower systems

If a less protected workstation is compromised, entering passwords, receiving tokens, or opening high-privilege sessions from that machine creates opportunities to steal or abuse administrative context.

Therefore, do not merely prohibit logging a Tier 0 account into a Tier 1 server. Examine where administrators initiate sessions, intermediary hosts, where credentials are injected, and which sessions persist.

Situations to avoid include:

- Logging into identity-admin accounts on workstations used for email and daily work.
- Using high-tier accounts to install software or troubleshoot errors on lower systems.
- Storing high-tier keys or tokens inside tools on lower machines.
- Reusing passwords between accounts belonging to different tiers.
- Letting lower-tier credential managers or deployment tools read high-tier secrets.

When operating lower systems, administrators use accounts or roles matched to that lower scope via designed paths rather than bringing high-tier credentials there.

### 5.3. Temporary roles do not eliminate environment-of-use risk

A personal identity capable of requesting Tier 0 permissions remains a sensitive path even when the role is granted only via JIT. Protect request conditions, re-authentication, approval rights, and session-creation environments.

If a lower machine can freely activate a higher role without adequate constraints, tier boundaries can still be crossed.

## 6. Administrative environments and paths by tier

Separating accounts while using all of them on the same compromised operating system may fail the goal. Administrative environments must be trustworthy enough for the credentials and sessions they handle.

| Component | What to establish |
|---|---|
| Administrative device | Which tier's tasks it is allowed to perform; whether protection level is adequate |
| Jump host or administrative endpoint | Who controls it, where sessions and credentials pass through |
| Access interfaces | CLI, web, API, console, and alternative paths |
| Connection source | Which devices or zones are allowed to initiate access |
| Credential vault | Which roles can read or use credentials of each tier |
| Hosting platform | Whether any lower component controls higher administrative hosts |
| Recovery mechanism | When a component fails, whether fallback paths preserve boundaries |

Dedicated administrative devices or isolated environments suited to the threat model can be used. Merely switching browsers, using private windows, or opening a VM session does not establish a trust boundary if the underlying OS or hosting platform can control the higher context.

A Tier 0 jump host placed on infrastructure that Tier 1 administrators can arbitrarily modify or inspect creates a reverse control relationship requiring remediation.

### Valid management path does not mean every connection is valid

A higher system may need to perform management functions over a lower system. That does not mean logging into every target system with the higher platform's own administrative credential.

For example, a PAM platform may use target credentials dedicated to a server group while PAM's internal administrative permissions are never carried into sessions on those servers. Distinguish platform administrative principals from principals used to perform tasks at targets.

Log-collection or status-polling flows also need purpose-fitted permissions. They should not become an uncontrolled reverse authorization channel.

## 7. Combining tier with horizontal scope

Tiering solves one dimension of privilege. Separation across applications, environments, customers, and responsibility zones is still needed.

A Tier 1 account does not thereby administer all servers in the organization. Two application teams in the same tier may require separate credentials, roles, and deployment paths.

| Restriction dimension | Example |
|---|---|
| Tier | Application administrators cannot alter the central identity system |
| Environment | Development accounts lack permission to deploy to production |
| Application or service | On-call staff for app A do not inherently administer app B |
| Customer or tenant | Tenant A permissions do not apply to tenant B |
| Region or site | Maintainers of one branch hold only assigned scope |
| Task | Viewing status differs from editing configuration or creating accounts |
| Time | Permissions remain effective only during required work windows |

If a development pipeline can modify production, separating environment labels has not created a real boundary. Similarly, credentials reused between two tenants can weaken separation even when both sit in the same tier.

## 8. PAM's role in enforcing boundaries

### 8.1. Inventory and classify effective permissions

PAM needs information on accounts, using people or workloads, tiers, resource scopes, credentials, and administrative paths. Consider both permissions to grant onward access and permissions to use other identities.

A role labeled Tier 1 on paper that can read Tier 0 credentials must be investigated and remediated. Do not merely change labels to hide an unrestricted control path.

### 8.2. Least privilege and JEA

**Least privilege** limits permissions to need. **JEA — just-enough administration** limits administrative capability to exact tasks.

Within each tier, still define permitted operations. Someone holding Tier 1 permission to restart one service does not itself need an arbitrary shell across all Tier 1 servers.

Similarly, an administrator tasked with handling one Tier 0 component does not inherently need permission to change every policy of the identity domain.

### 8.3. JIT and permission request capabilities

**JIT — just-in-time access** reduces how long privileges persist. Tie permission requests to tier, resource, task, access source, and appropriate approval conditions.

JIT does not replace tier boundaries. A short-lived high role granted from an inappropriate environment can still be abused during that window. Expiring permissions also do not guarantee issued sessions or tokens end.

### 8.4. Vaulting and boundary-aligned credential management

Credentials of each tier must be protected by appropriate policies. Lower-tier users or admin tools should not be able to read, use, or self-grant retrieval of higher-tier credentials.

Points to consider:

- Separate credential scopes and meaningful policy-administration permissions.
- Avoid reusing secrets across tiers and independent domains.
- Restrict displaying credentials to users when integration mechanisms allow.
- Manage rotation alongside dependencies and recovery capabilities.
- Protect backups, encryption keys, and vault administrative permissions.
- Examine dynamic credentials, tokens, and onward-grant capabilities.

Dividing a vault into multiple folders is insufficient if the same role can read all of them or edit policies to expand its own permissions.

A PAM platform managing very strong credentials can become a sensitive part of a high-control domain. However, classify each component, data path, and administrative permission by actual capability; not all PAM operational data carries identical impact.

### 8.5. Monitoring and detecting boundary crossings

Signals to consider include:

- High-tier accounts logging in from unpermitted environments.
- Low-tier accounts requesting high-tier secrets, roles, or resources.
- Policy changes enabling cross-tier access.
- Creation of new tokens, groups, or trust paths expanding scope.
- A lower deployment tool beginning to affect higher resources.
- Target events lacking corresponding sessions or requests in expected PAM flows.

Logging aids detection and investigation, yet does not replace blocking out-of-scope actions. Enforcement points and appropriate response capabilities are required.

## 9. Inventorying a tiered account

A profile should describe both the designed tier and evidence of effective permissions.

| Information | Question to answer |
|---|---|
| Subject | Which person or workload uses it? |
| Principal | Which account or role, in which identity domain? |
| Assigned tier | Based on which control capabilities? |
| Resources and tasks | What can it do, where, in which environment? |
| Access source | From which devices or administrative contexts is it used? |
| Credentials and sessions | How are they issued, stored, used, and revoked? |
| Indirect permissions | Which policies, scripts, groups, backups, or identities can it modify? |
| Administrative dependencies | Who can control the platform holding these permissions? |
| Exceptions | What cross-tier paths remain, why, and end conditions? |
| Evidence | What review outcomes, log sources, and boundary checks exist? |

Conceptual record example:

```json
{
  "principalRef": "idp:payments-operator-021",
  "subjectType": "human",
  "personRef": "person-021",
  "administrativeTier": "tier-1",
  "resourceScope": ["payments-production-service-group"],
  "allowedTasks": ["read-service-status", "restart-designated-service"],
  "allowedAccessContext": "approved-tier-1-administration",
  "grantMode": "time-bound",
  "credentialRef": "managed-reference-only",
  "canManageTier0": false
}
```

This is a profile example, not a platform policy. The `canManageTier0` field does not itself block any action. Inspect roles, policies, access paths, and trust relationships to confirm that value reflects reality.

Do not store passwords, tokens, or private keys in profiles. Exceptions also require accountable owners and clear scope rather than merely an unowned note.

## 10. End-to-end example: an engineer working across multiple tiers

Ha administers the identity system, operates an application, and supports workstations when on call. Initially, Ha used one strong administrative account across all systems, from daily work computers to servers and the identity console.

### Risk paths

- Identity-administration credentials or sessions could appear on a machine used for daily work.
- One principal's permissions span multiple tiers and tasks.
- If a workstation or server is compromised, high-privilege context could be extracted or abused.
- Logs show only one broad account, making it hard to distinguish the permission scope needed per task.
- Revoking one duty is difficult when all permissions attach to the same context.

### Illustrative design after tiering

| Ha's work | Context used | Boundary to enforce |
|---|---|---|
| Daily work | Regular identity | Holds no standing administrative privileges |
| Endpoint support | Tier 2 account or role | Only assigned endpoints; no permissions on applications and central identity |
| Application operations | Tier 1 account or role | Only assigned applications and tasks; cannot retrieve Tier 0 credentials |
| Identity administration | Tier 0 account or role | Only from appropriate environments; never used to log in and troubleshoot lower tiers |

Contexts may map to the same person yet differ in principals, policies, and usage conditions. If the platform uses temporary role assumption instead of separate accounts, provide equivalent protection for context-switching steps and session-holding environments.

### Discovering a dependency that breaks the model

After tiering, the team realizes the Tier 1 application deployment system can run scripts on a Tier 0 identity host. Even though accounts were separated, this indirect control path remains.

Options include separating deployment flows for the identity system, removing out-of-scope permissions, or moving the component holding genuine control permissions into the appropriate protection domain. The choice depends on architecture, yet boundaries cannot be considered achieved merely because accounts carry tier suffixes.

### When an application host is compromised

Response teams must determine which accounts and sessions were present on the host, which credentials might have been read, and whether paths exist to higher tiers.

If a Tier 0 account was ever used on that host, evaluate collateral exposure based on evidence and contact surface rather than handling only the application's Tier 1 account. When no path is known, still distinguish "not yet discovered" from proving non-existence.

## 11. Lifecycle changes and exceptions

### 11.1. When someone changes roles

Someone moving from endpoint administration to server operations must have new permissions evaluated and unneeded old permissions revoked. Role transfers must not lead to accumulating permissions across all tiers.

Review accounts, nested groups, role-request eligibility, tokens, previously displayed credentials, and permissions on target systems.

### 11.2. When a system changes function

A platform previously managing only applications may be granted deployment permissions into the identity system. When that happens, re-evaluate the tier classification and administrative conditions of the platform itself.

Similarly, adding sensitive credentials to a vault, changing hosting infrastructure, or expanding recovery capabilities can introduce new control relationships.

### 11.3. When cross-tier exceptions are unavoidable

Exceptions may arise from platform limits or transition needs. Describe clearly:

- Which access path or permission crosses boundaries.
- Applicable resources, subjects, and duration.
- Why it cannot yet be eliminated.
- Mitigations reducing abuse potential and evidence to monitor.
- Accountable owner and conditions for re-review or termination.

Never grant indefinite exceptions merely for convenience. Compensating controls must also reflect real capability; manual approval does not eliminate credential-exposure risk on an untrusted machine.

### 11.4. Emergency access

Break-glass mechanisms must be designed by control domain and recovery scenario. An emergency account holding permissions across multiple tiers can create a huge blast radius if exposed.

Define who can activate it, from where it is used, how logging works when central components fail, and how permissions, credentials, and sessions are handled afterward. Recovery paths must be independent enough to meet expected scenarios while remaining commensurately protected.

## 12. Revocation and response when cross-tier compromise is suspected

If an account or administrative environment is compromised, response scope must examine what it can actually control.

Steps to consider include:

1. Identify affected principals, roles, requested permissions, and existing sessions.
2. Identify access sources, intermediary hosts, and potentially exposed credentials.
3. Contain new permissions and ongoing activity per system mechanisms.
4. Handle credentials, tokens, keys, and newly created principals or policies.
5. Check indirect paths through scripts, hosting platforms, deployment tools, and recovery.
6. Preserve evidence, identify affected resources, and restore trusted state.
7. Confirm boundaries operate again before re-granting privileges.

Locking an account does not automatically terminate all sessions, changing passwords does not automatically revoke all tokens, and closing sessions does not undo performed changes. Plans must cover each object type per system capabilities.

If the very identity platform or high-privilege PAM system loses control, do not assume a single role-edit inside that same platform restored full trustworthiness. Recovery scope must rest on compromise extent, evidence, and related control paths.

## 13. Validating tier boundaries

In an authorized test environment or exercise, evaluate:

| Scenario | Expected outcome |
|---|---|
| Properly tiered account performs valid task on assigned resource | Succeeds with evidence chain |
| Tier 2 account requests Tier 0 permissions or credentials | Denied by policy |
| High-tier account is used from an inappropriate environment | Cannot execute access flow outside permitted conditions |
| Properly tiered account accesses out-of-horizontal-scope app or tenant | Denied |
| Low-tier tool attempts to modify high-tier scripts, policies, or platforms | Blocked at corresponding permission boundary |
| Temporary role expires while session or token remains | Behavior matches published goal for each access type |
| AAA, PAM, or network component fails | Recovery path works per scenario without unconditionally opening cross-tier access |
| A lower-classified component genuinely controls a higher component | Discrepancy detected and permissions or architecture adjusted |

These are validation suggestions for learners, not claims that tests were run on a live system.

Useful evidence includes effective policies, allow and deny events, session origins, permission change histories, credential issuance relationships, and platform control rights. Counting only renamed accounts or tiered vault folders does not show whether boundaries are enforced.

## 14. Common mistakes

| Practice | Problem |
|---|---|
| Only appending tier suffixes to account names | Does not change effective permissions or usage paths |
| Tiering solely by workstation, server, and product names | Misses indirect control permissions and supporting infrastructure |
| Using identical credentials for accounts across different tiers | Breaks separation when one credential leaks |
| Separating accounts yet using all on the same lower environment | Higher credentials or sessions remain reachable |
| Thinking JIT permits skipping access-source conditions | Short-lived high permissions remain sensitive while granted |
| Assuming all accounts in the same tier share permissions | Ignores app, tenant, environment, and task boundaries |
| Placing high administrative hosts on platforms controlled by low tiers | Creates reverse control paths |
| Protecting only user accounts | Misses workloads, pipelines, vaults, and recovery tools |
| Closing all fallback paths without a recovery plan | Risks losing administration when central components fail |
| Assigning tiers once and never updating | New permissions and architectural changes make the model stale |

## 15. Practice scenario

An organization has a central identity system, an application server cluster, employee workstations, and an automation platform. Each engineer already has three accounts suffixed by tier. However:

- The accounts share passwords.
- Engineers log into all accounts from their daily work computers.
- The automation platform is labeled Tier 1 yet can run jobs on identity hosts.
- The vault divides folders by tier, yet the app-admin team can edit policies across all folders.
- One emergency account holds administrative permissions across all environments.

Analyze:

1. Which boundaries exist only in names or folder structure?
2. Which components have direct or indirect control paths to Tier 0?
3. Why does switching to distinct passwords alone fail to resolve everything?
4. What must change in session-creation environments, vault permissions, and the automation platform?
5. How can Tier 1 accounts be restricted per application and environment?
6. What evidence is needed to confirm low-tier accounts cannot obtain high-tier permissions or credentials?
7. Along which scopes and scenarios must the emergency mechanism be redesigned?

Hint: draw relationships among people, principals, admin hosts, credential vaults, deployment platforms, and target systems. Mark edges allowing permission grants, secret retrieval, code execution, or platform control. Then decide where to raise protections and where to sever control paths.

## 16. Takeaways

Tiering accounts is a way to limit privileges across control domains and trust relationships. The goal is preventing a compromise at a lower scope from becoming a path to take over higher permissions or expose sensitive administrative context.

An effective design must combine classification by effective permissions, separating principals and usage contexts, protecting administrative environments, restricting credentials, JIT/JEA, horizontal scope separation, monitoring, and revocation. Tier labels are useful only when they reflect enforced boundaries and are updated as systems change.
