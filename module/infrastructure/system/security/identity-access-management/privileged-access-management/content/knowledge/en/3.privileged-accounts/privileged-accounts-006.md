# Domain privileged account

## Lesson objectives

In the **Privileged Accounts** chapter, this lesson explains privileged accounts within an identity governance domain, using **Active Directory Domain Services — AD DS** as the primary example. This content belongs to module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_PRIVILEGED_ACCESS_MANAGEMENT`, focusing on controlling administrative permissions, service accounts, and sensitive infrastructure.

After this lesson, you can:

- Distinguish regular domain accounts, local administrative accounts, and accounts with privileges in a domain.
- Identify direct permissions, delegated permissions, and indirect impact paths to the identity layer.
- Define inventory scope extending beyond a group with an administrative name.
- Design access under least privilege, JIT/JEA, vaulting, and appropriate monitoring.
- Explain why changing a password or removing group membership is insufficient to conclude access has been revoked.

## 1. What is a domain privileged account?

A **domain privileged account** is an account capable of administering or significantly impacting objects, policies, services, or resources within a domain. The account may receive privileges directly through groups, via delegation over a set of objects, or by controlling a component that holds higher privileges.

In AD DS, a domain is an administrative boundary of the directory and identity governance system. It is not merely a DNS name. Having a domain-style account name does not itself mean that account holds administrative permissions.

Example:

- An employee account used to sign into internal applications may be a regular domain account.
- An account delegated to reset passwords for a group of users holds privileges within the delegated scope.
- An account permitted to edit policies applied across many hosts can indirectly impact those hosts.
- An account administering domain controllers or controlling identity-layer recovery components carries very high sensitivity.

The decisive question is **what the account can do and how far its impact reaches**, rather than whether the account name carries an `admin` suffix.

## 2. Distinguishing easily confused concepts

| Concept | Scope of meaning | Point to note |
|---|---|---|
| Domain account | Account managed in the domain | Can be an ordinary user or privileged |
| Local administrative account | Account or subject with admin permissions on a specific host | Host permissions can create paths to reach others' credentials or sessions |
| Domain privileged account | Account with sensitive permissions in the domain or on domain-managed resources | Must evaluate effective permissions and impact paths |
| Domain Admins | A privileged group in AD DS | Group members are not the entire set of identities carrying privilege risk |
| Forest-level administrative account | Account holding permissions at the forest layer, e.g., via forest admin roles | Different scope from administering a set of objects in one domain |
| Domain controller — DC | Server performing AD DS directory and authentication functions | Control over DCs is tied to security of the identity layer |

A domain account can be granted local administrative permissions on a group of hosts without being a member of Domain Admins. Conversely, an account with directory-object administrative permissions does not necessarily need administrative permissions on every application server.

In AD DS, domains within the same forest should not be treated as absolute security isolation boundaries. Designs must consider forest-level permissions, trust relationships, and shared management components. Splitting domains does not by itself prove an incident was contained within one region.

## 3. Why does this account type require strict control?

A domain typically connects identities to many systems. If an account can modify groups, policies, or credentials of other accounts, its impact can exceed permissions on any single application.

High-impact capability groups include:

- Modifying identities: creating accounts, resetting credentials, or editing sensitive attributes.
- Modifying permissions: managing privileged groups, editing object permissions, or delegation mechanisms.
- Modifying policies: altering configurations effective across users or computers.
- Controlling identity infrastructure: administering DCs, management systems, backups, or platforms running DCs.
- Accessing sensitive data: reading directory data, backups, or authentication material beyond need.
- Creating persistence paths: adding identities, credentials, or configurations allowing continued access after the original account is handled.

Impact depends on actual permissions and architecture. Not every account delegated on an OU can control the entire domain. However, do not underestimate a narrow-scope permission if it touches a critical identity or component.

## 4. Types of privileges to bring into scope

### 4.1. Members of privileged groups

This is the easiest group to identify: accounts receiving permissions through an administrative group or high-impact role. Both direct membership and nested group relationships enforced by the system must be examined.

Group names guide inventory, yet default permissions may have been altered. An organization-created custom group can also hold equivalent permissions or create paths to other administrative groups.

### 4.2. Delegated permissions on directory objects

A support team may be allowed to reset passwords or manage certain objects within an Organizational Unit — OU. This is a way to reduce the need to grant domain-wide administration.

However, verify precisely:

- Which objects fall within the effective scope?
- How are permissions inherited and what exceptions exist?
- Can it modify sensitive group memberships or recovery details of administrative accounts?
- Can it change object ownership or access permissions to expand privileges?
- When moving objects or changing OU structure, does the delegation scope shift?

Do not assume every object in an OU follows identical inheritance rules. Verify effective permissions on sensitive objects against actual configuration.

### 4.3. Permissions to manage policies and automation tools

Group Policy Objects — GPOs can affect many users or computers when linked and applied. The ability to edit GPO content and the ability to manage links/scope are permissions that must be examined separately.

An unapplied GPO does not create the same impact as a GPO currently enforced on critical resources. Conversely, permission to edit a GPO active on sensitive systems can create a high-impact path without directly assigning a domain admin group.

Scripts, management software, and workflows running under high-privilege identities require similar protection. An account able to edit inputs or executable code can influence the actions of the executing identity.

### 4.4. Service accounts

Synchronization, backup, or system management accounts may hold high permissions to perform their work. The fact that no human logs into them interactively does not reduce their sensitivity.

Determine permissions genuinely required for the service, the owner, permitted hosts, credential issuance mechanisms, and interactive login capability. Do not grant domain admin permissions to a service account merely to avoid diagnosing a missing permission error.

### 4.5. Permissions controlling supporting infrastructure

An account without a privileged group in AD can still affect the identity layer if it administers the platform hosting DCs, host management systems, backups, or tools holding administrative credentials.

This is why PAM inventory must follow both **directory permissions** and **control paths over related components**. In hybrid environments, also examine synchronization tools, connector identities, and administrative flows bridging system domains.

## 5. Modeling impact paths rather than just counting accounts

A simple diagram helps reveal privileged relationships:

```mermaid
flowchart TD
    A[Personal administrative identity] --> B[Groups and roles]
    B --> C[Permissions on directory objects]
    C --> D[Sensitive accounts or groups]
    A --> E[Permissions to edit policies or workflows]
    E --> F[Affected hosts and services]
    G[Service account] --> C
    H[Platform or backup administration] --> I[Identity infrastructure]
    D --> I
    F --> I
```

Each edge represents a capability that must be verified against actual configuration. The diagram does not mean every policy-editing permission automatically leads to DC control.

For example, a support account allowed to manage only ordinary users in OU A has a narrower scope than one managing all users. Yet if a very powerful service identity is placed inside OU A and falls under that same delegation, the risk profile can change.

Therefore, reviews must cover managed objects, combined permissions, and structural changes that can shift boundaries.

## 6. Inventory: what needs to be recorded?

A useful profile should connect identity, permissions, purpose, and resources:

| Information field | Content to record |
|---|---|
| Identity ID | Stable identifier and domain/administrative realm |
| Subject type | Human, service account, shared account, or emergency account |
| Owner | Accountable person or team, backup contact |
| Task | Reason permissions are needed and assigned work |
| Permission source | Groups, roles, ACLs, delegations, policies, and other control paths |
| Scope | Objects, OUs, hosts, environments, and administrative tier |
| Credential | Type and management source reference; do not record secrets |
| Login source | Permitted devices, gateways, or systems |
| Dependencies | Services, workflows, or configurations needing updates upon change |
| Lifecycle | Provisioning, activation, review, revocation, and session/token handling |

Illustrative profile example:

```text
Identity: ops-directory-users
Type: role-based personal administrative account
Business owner: identity support team
Task: support ordinary users within assigned scope
Permissions: defined delegated operations on appropriate object set
Restrictions: does not manage administrative identities or privileged group members
Access source: approved administrative environment
Credential: per corresponding authentication and secret management policy
Evidence: work request, source identity, object changes, and outcome
Review: upon role change, OU structure change, and per owner schedule
```

Inventories should not contain passwords, keys, or token copies. Data about permissions and administrative structure also requires restricted access because it can reveal sensitive impact paths.

## 7. Applying least privilege and separating identities

An engineer administering a domain should have a daily working identity separate from the identity used for privileged work per the organization's design. Administrative identities should not be used to read email or open non-administrative content.

Separation must cover:

- Permissions on the domain and target resources.
- Credentials and identity recovery mechanisms.
- Devices or environments used.
- Access sessions and where credentials can appear.
- Ownership records and revocation upon job changes.

Sharing passwords or being able to reset administrative credentials solely via an ordinary mailbox can weaken boundaries. Check both who has permission to recover administrative identities and who manages the workstations used for administration.

### Task-based delegation

For example, a support team may only need to manage a set of ordinary users, while an operations team needs permissions on a group of application servers. These two tasks do not inherently require the same domain-wide administrative account.

Identity-layer administrative permissions must be protected differently from application-server operations permissions. If the same identity holds permissions on both and routinely logs into application servers, an incident on that server can affect identity-layer administration material.

Do not let highly privileged accounts log into multiple lower-trust systems merely for convenience. Define appropriate administrative paths and login types, and verify concrete system authentication behavior.

## 8. JIT and JEA: narrowing both time and actions

**JIT** limits how long permissions are granted or activated. **JEA**, or a restricted task-administration mechanism, narrows which operations can be performed. These two control dimensions complement account separation.

Example:

| Task | Design to consider |
|---|---|
| Support unlocking an ordinary user | Task interface with object restrictions, conditions, and evidence |
| Editing configuration of an application server group | Dedicated role for exact resources, duration, and changes |
| Administering critical identity policies | Dedicated identity, stronger conditions, risk-based approval |
| Recovering when PAM flow fails | Prepared emergency identity avoiding circular dependencies |

Granting Domain Admins for a short duration can reduce time holding permissions, yet does not prove the permission scope fits the task. If a task can be delegated more narrowly, evaluate that option.

Also do not assume a platform's JIT mechanism applies directly to every domain or every login type. Determine how permissions are granted, change-propagation latency, and behavior of existing sessions in actual infrastructure.

If a task interface runs under a strong identity, protect its code, configuration, and parameters. Requesters must not be able to edit the tool to turn a restricted operation into arbitrary execution capability.

## 9. Credentials, vault, and rotation

Vaults support credential management, issuance control, usage logging, and rotation integration where supported by systems. For domain privileged accounts, consider both the account's permission scope and the scope of people permitted to retrieve secrets.

Two common models:

- Users receive credentials per policy. Control disclosure, copying, and remaining validity duration.
- Brokering systems connect using credentials without users needing to know them. Still restrict permissions and monitor activity at targets.

Putting a password into a vault does not erase copies inside scripts or configurations. Nor does it prevent direct access if users still hold the credential and network path to resources.

### Rotation must consider dependencies

A service account may be used across multiple hosts, tasks, and applications. Changing its password without knowing usage locations can disrupt services.

An appropriate plan must identify:

1. Which components use the credential.
2. Whether technology supports automated management or suitable short-lived credentials.
3. Update ordering, functional testing, and failure handling.
4. How to confirm the old credential is no longer accepted as designed.
5. How to handle existing sessions or tokens.

Automatically managed service accounts, when suited to infrastructure, can reduce the need for humans to handle passwords. That capability does not automatically reduce account permissions or remove the requirement to control which hosts may use it.

Do not alter credentials of special system identities via ordinary password workflows without understanding the impact. Recovery operations involving domain authentication material require dedicated plans, identified dependencies, and execution by authorized personnel.

## 10. Controlling access sources and administrative sessions

A well-protected strong account still faces risk if used on a compromised device. Designs must define trusted administrative environments and approved connection paths.

Consider:

- Protected administrative workstations or environments with restricted activities.
- Administrative gateways, bastions, or session brokering mechanisms where appropriate.
- Restricting login types and target destinations to actual needs.
- Protecting authentication mechanisms, additional factors, and credential management tools.
- Recording activity at access points and target resources.

MFA at a gateway does not automatically mean all authentication paths behind it are equivalently controlled. Inventory direct paths, administrative protocols, background tasks, and ability to use credentials outside the gateway.

Session video recording is only one type of evidence. Activities executed via API, remote tools, or background processes may require logs from DCs, target hosts, and corresponding management systems. Recording capability and prevention capability are two functions that must be evaluated separately.

## 11. Permission lifecycle and the problem of still-valid sessions

A control lifecycle may include:

```text
Task and owner
    -> determine required role/delegation
    -> approve and grant or activate permissions
    -> authenticate from approved environment
    -> execute, monitor, and record changes
    -> finish work and revoke permissions
    -> handle related sessions/tokens/credentials
    -> review and retain evidence
```

In domain environments, permission information may be embedded into tokens or authentication tickets at context creation time. Group or policy changes should not be assumed to alter every old session's access capability immediately in the same way.

Additionally, changes in distributed infrastructure may take time to be observed consistently. Therefore, designs must identify verification points and session-handling mechanisms on each resource type.

Example after revoking a role:

| Question | What to verify |
|---|---|
| Can the account still receive new permissions? | Group membership, roles, conditions, and account status |
| Can old sessions still operate? | Login context, connections, and termination mechanisms on targets |
| Can exposed credentials still be used? | Replace/disable the right credential type and test appropriately |
| Were other access paths created? | New identities, keys, groups, ACLs, policies, or modified tasks |

Changing passwords, locking accounts, or removing groups are valuable measures but cannot replace assessing the entire existing access state.

## 12. Audit evidence must link to actual activity

An audit record should answer who received permissions, why permissions existed, what scope permissions held, and how they were used.

| Question | Illustrative evidence |
|---|---|
| Which person or workload owns the account? | Ownership record and linked identifier |
| Why are permissions needed? | Task, owner decision, and grant conditions |
| Where did permissions come from? | Groups, roles, ACLs, delegations, and related changes |
| Where was access initiated from? | Source device, intermediary system, and timestamp |
| What was changed? | Operations on objects, policies, and target resources |
| Have permissions ended? | Revocation along with session/token and credential handling outcomes where applicable |

Monitoring should cover both login activities and permission changes: adding group members, editing ACLs, changing policies, altering authentication factors, or creating new identities. Whether an event is valid must be cross-checked against task and authority, not judged solely by account name.

Configure collection appropriately; do not assume all sensitive changes are already fully logged. Protect logs from unauthorized modification/deletion, keep clocks sufficiently consistent, and use request IDs or session IDs to correlate data across sources.

Logs and session recordings may contain sensitive information. Viewing, exporting, and retaining evidence must also be controlled. Do not record real secret values as proof of rotation.

## 13. Example: supporting users without granting domain-wide admin

### Context

The support team needs to unlock and reset passwords for ordinary users in OU `Branch-Users`. Previously, the whole team was added to a broad administrative group to avoid permission errors.

### Proposed design

1. The identity owner defines the set of users and exact support operations actually needed.
2. Create a role or group receiving delegation over the defined scope, avoiding domain-wide admin permissions as the default.
3. Separate privileged support identities from daily email accounts per applicable model.
4. Protect permissions to edit support group membership and delegation configuration.
5. Use an appropriate administrative environment or interface, with ticket/request IDs and actor linkage.
6. Remove prior broad permissions after verifying legitimate work still succeeds.
7. Re-review when moving objects, changing OU structure, or adding new identity types.

### Points to verify

| Case | Expected outcome |
|---|---|
| Supporting an ordinary user within scope | Permitted per user verification workflow |
| Affecting users outside scope | Denied |
| Resetting credentials of out-of-scope admin identities | Denied by design |
| Editing privileged group memberships or delegation rights | Denied if outside task |
| Self-modifying policies to expand scope | Blocked |
| Accessing via regular account after removing old rights | No remaining out-of-policy privileges |

If an operation is denied because of special protection mechanisms on an object, do not immediately solve it by granting domain-wide permissions. Confirm whether that task genuinely belongs to support duties and whether a different administrative flow is required.

## 14. Responding when a privileged domain account is suspected compromised

Response scope must match the permissions the account held and the components it could control.

A conceptual handling flow includes:

1. **Determine scope:** identity, permission sources, timeframe, resources, and related sessions.
2. **Restrict access:** prevent new grants, handle sessions and credentials per response plan.
3. **Preserve evidence:** retain logs, change data, and related sources appropriately.
4. **Investigate changes:** inspect newly created identities, groups, ACLs, policies, automation tools, and credentials.
5. **Assess identity layer:** determine whether DCs, administrative infrastructure, or sensitive authentication material were affected.
6. **Controlled recovery:** execute a plan suited to identified scope, verifying trustworthiness and functionality.
7. **Root-cause review:** address excess permissions, device sources, delegation paths, and monitoring gaps.

If the identity layer was controlled, merely changing the initial account's password does not prove the environment is safe. Recovery plans may have to address multiple identities, keys, systems, and trust chains, depending on investigation findings.

Break-glass paths must be prepared in advance, avoiding circular dependencies on components needing recovery. Also verify that path remains trustworthy in an attack scenario rather than assuming it is safe simply because it is rarely used.

## 15. Common mistakes

| Mistake | Consequence | Handling direction |
|---|---|---|
| Inventorying only Domain Admins | Misses delegations, policy permissions, and supporting infrastructure | Inventory effective permissions and control paths |
| Granting domain-wide rights to fix every error | Increases privilege beyond need | Diagnose missing permission and delegate by task |
| Using privileged domain accounts for email | Exposes credentials/sessions in daily flows | Separate identities and administrative environments |
| Service accounts with broad rights and no owner | Hard to narrow permissions, rotate, and investigate | Assign purpose, dependencies, and owner |
| Password in vault yet anyone can retrieve it | Vault fails to establish needed access boundary | Restrict permissions to retrieve/use credentials |
| Allowing edits to high-privilege tools without treating it as privilege | Creates indirect impact paths | Protect code, configuration, and execution identity |
| Removing group member and concluding all sessions lost access | Misses authentication context and existing connections | Verify actual revocation mechanisms on targets |
| Treating every domain in the same forest as completely isolated | Underestimates shared impact paths | Consider forest-level permissions and administrative relationships |
| Changing credentials without knowing dependencies | Breaks services or leaves old copies active | Map usage and test transitions |

## 16. Case study exercise

### Scenario

A company has three account groups:

- A support team delegated to manage users in one OU.
- A server-management service account with very broad permissions whose password is stored in legacy scripts.
- An infrastructure team with no Domain Admins members, yet able to administer the platform running the DCs.

A support member was recently granted additional permission to edit a GPO active on critical servers. The company believes only the Domain Admins group falls within PAM scope.

Analyze:

1. Which identities need evaluation and why?
2. What must be checked regarding delegated permissions and GPO scope?
3. How must the service account's credentials and permissions be managed?
4. Why cannot the infrastructure team be excluded from evaluation merely because they are not named in Domain Admins?
5. What evidence is needed to confirm broad permissions have been narrowed?

### Analysis hints

All three groups require evaluation by practical capability. Delegation within an OU is scoped privilege; an active GPO can create an impact path to hosts; the service account holds permissions and potentially exposed secrets; the platform admin team can affect identity infrastructure.

Identify objects subject to delegation, inheritance mechanisms, sensitive identities, permissions to edit GPO content, and permissions to manage application scope. Do not infer impact level solely from OU names or GPO names.

Service accounts need an owner, purpose, dependency map, task-based permissions, and managed credential source. Handling secrets in scripts must pair with appropriate rotation, updating usage locations, and functional verification. Moving one copy of a password into a vault does not eliminate already-copied versions.

Narrowing evidence includes before/after permissions, owner decisions, legitimate task outcomes via the new flow, denial results for out-of-scope actions, and post-revocation access state. Reporting only that Domain Admins headcount dropped does not prove other control paths were addressed.

## 17. Takeaways

A domain privileged account is defined by its ability to impact the domain and related resources. Prominent administrative groups are only part of the scope; delegated permissions, policies, service accounts, and supporting infrastructure can also create critical privileges.

PAM must inventory by effective permissions, assign owners, separate identities and administrative environments, narrow permissions by task, manage credentials, and collect evidence. Ending access must address sessions, tokens, credentials, and generated changes, especially when signs indicate the identity layer was affected.
