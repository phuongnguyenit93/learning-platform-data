# Local privileged account

## 1. What is a local privileged account?

A **local privileged account** is an account managed within the scope of a single target system that holds significant administrative permissions on that system. In this lesson, target systems are primarily servers or workstations; the management principles also apply to administrative accounts stored separately on an appliance.

Common examples are the `root` account on Unix-style operating systems and local user accounts belonging to the administrative group on Windows. An account with an ordinary name can still be a privileged account if it can elevate privileges, modify sensitive configuration, or control a process running with high privileges.

In Privileged Access Management (PAM), the word "local" describes **where the identity is managed**, not that the account can only be used while sitting in front of the machine. Depending on configuration, a local account can still log in remotely, perform administration over the network, or be used by a service.

The problem to solve is identifying which machine each account belongs to, who is accountable for it, what it can actually do, how credentials are managed, and how access capability is ended when no longer needed.

After this lesson in the Privileged Accounts chapter, learners can:

- Distinguish local accounts from domain accounts or federated identities holding permissions on a host.
- Inventory direct privileges and indirect privilege-escalation paths.
- Manage per-host credentials, vaulting, and verified rotation.
- Combine personal accounts, JIT, JEA, and session monitoring.
- Design emergency access, revocation, and incident handling related to local accounts.

## 2. Distinguishing where an account is managed vs. where it holds permissions

An account with administrative permissions on a host is not necessarily a local account of that host. Separate two questions: "where is the identity managed?" and "where does the identity hold permissions?".

| Case | Where identity is managed | Where permissions are enforced | Interpretation |
| --- | --- | --- | --- |
| Local user belonging to the host's admin group | Local system | That host | Local privileged account |
| Domain account added to the host's admin group | Domain identity system | That host | Domain identity with local admin permissions |
| Personal account allowed to elevate on the host | May be local or central source | That host | Must identify identity source and elevation mechanism |
| Cloud account managing VM lifecycle | Cloud platform | Cloud control layer | Not automatically synonymous with local accounts inside the host |
| Local account running a service with high privileges | Local system | Granted services and resources | Host or service identity requiring separate management |

A machine can accept both local identities and centralized identities. Joining a host to domain management does not prove local accounts have disappeared or lost permissions.

Similarly, the ability to log in when unable to reach the central identity system may involve cached authentication mechanisms. Do not conclude an account is local solely from offline login behavior.

### 2.1. Do not identify solely by account name

Two hosts both having an `ops-admin` account does not mean it is a single identity. Each account has its own record, credential, permissions, and lifecycle on the system containing it.

A profile should bind the account to a stable asset identifier of the host and the account identifier provided by the platform. UIDs or SIDs can assist identification in appropriate contexts; understand their scope and do not use one value alone to identify accounts across all hosts.

Hostnames or IP addresses can also change or be reused. If a host is rebuilt, verify that the PAM record still points to the intended system and account.

## 3. How does a local account become privileged?

### 3.1. Direct administrative permissions

An account can receive administrative permissions through operating system mechanisms, administrative groups, or special identifiers. On Unix-style systems, identities with UID equal to 0 must be examined as very high privilege, even if the name is not `root`.

On Windows, members of the local administrative group must be brought into inventory scope. Effective permissions of an operation also depend on tokens, policies, and session context; group names do not describe all execution behavior.

### 3.2. Permission to elevate to another identity

An account may initially log in with normal permissions yet be allowed to run some or all tasks under a privileged identity. This capability must be recorded in PAM, not just the permissions at initial login.

Elevation limits must consider actions, parameters, target resources, and dependent components. Allowing an administrative command while letting the user modify the script that the command executes can create an arbitrary code execution path with high privileges.

### 3.3. Indirect privileges via configuration, services, and secrets

An account can achieve privileged impact capability if permitted to:

- Modify executables, scripts, or configurations used by a privileged service.
- Change scheduled tasks running under a high-privilege identity.
- Read keys, tokens, or credentials of other administrative accounts.
- Change authentication configuration or mechanisms allowing elevation.
- Modify storage locations or components collecting evidence of administrative activity.

Not every file write permission leads to privilege escalation. Identify which process uses the file, execution identity, trigger conditions, and protections. The goal is evaluating concrete impact paths rather than concluding solely from a permission name.

### 3.4. Local accounts do not imply small blast radius

An administrative account on one host can access data, secrets, sessions, or network resources that the host is permitted to use. If credentials are identical across multiple hosts, exposing one credential can also expand impact to other hosts.

Local account boundaries must be evaluated alongside trust relationships and resources to which the system connects.

## 4. Why are local accounts easily missed?

Local accounts often arise during installation, incident troubleshooting, software deployment, or vendor support. They may sit outside centralized identity provisioning and revocation flows.

| Origin | Risk to watch |
| --- | --- |
| Account created during host installation | Initial credential unchanged or lacks an owner |
| System image used for cloning | Multiple hosts retain identical secrets or unintended privileged configs |
| Temporary support account | Remains after task or contract ends |
| Shared account of operations team | Difficult to attribute to an individual |
| Account running services or scheduled tasks | Changing credentials can break dependents |
| Backup/fallback account | Forgotten due to rare use, or used like a daily account |
| Hosts rarely connected to network | Difficult to sync policies, rotate, and verify revocation |
| Restored or rebuilt hosts | PAM records and credential state may no longer match |

A list of "managed hosts" is insufficient to prove all local privileged accounts on those hosts have been inventoried. Know which account types were discovered, which permissions were examined, and when data was updated.

## 5. Inventorying by the triad of host, account, and credential

### 5.1. Minimum profile

| Information | Purpose |
| --- | --- |
| Host identifier and environment | Avoid confusing hosts with identical names or reused addresses |
| Account identifier and name | Link record to the exact object in the operating system |
| Identity source | Distinguish local, domain, or other identity sources |
| Usage type | Personal admin, shared, service, or emergency |
| Owner and need validator | Establish accountability and lifecycle decisions |
| Direct permissions and elevation paths | Know actual impact capability |
| Access methods | Console, remote protocols, elevation, or automated tasks |
| Credential and management location | Know which secrets need protection, change, or revocation |
| Dependents | Avoid breaking services when altering the account |
| Status and inspection timestamp | Distinguish current data from stale records |
| Logs and attribution capability | Know whether activity can be traced back to requester |

Do not store password values or private keys directly in inventory tables. Tables can hold reference IDs to managed objects in the vault, with controlled read permissions.

### 5.2. Cross-checking multiple sources

Discovery results on a host, lists in PAM, vault data, and owner requirements can diverge. For example, PAM may still hold a record for a deleted account while the host recently gained an unregistered support account.

Have a way to detect discrepancies, verify root causes, and update according to process. Do not automatically treat an unfamiliar account as valid merely because it exists on the host, nor immediately delete an account with an unclear purpose without assessing operational impact.

### 5.3. Defining inventory completion criteria

An account is considered to have a management profile when it is known:

1. Which exact system it belongs to.
2. Who is accountable and why it is still needed.
3. What permissions it holds, including indirect ones.
4. Who or which service uses the credential.
5. How access, observation, and termination work.
6. When information was last confirmed.

Knowing only a name and that a password sits in the vault still leaves major parts of privileged management missing.

## 6. Choosing an account usage model

### 6.1. Personal identity and task-based elevation

When the platform permits, administrators should start from an attributable personal identity and then receive permissions suited to the task. Personal accounts need not always hold full-host administrative permissions.

JIT can grant permissions upon request and end them after a defined time. JEA limits performable tasks, such as only viewing status and restarting one service.

If a task demands broader permissions, document rationale, scope, duration, and evidence. Do not use an open-ended exception in place of permission design.

### 6.2. Shared target administrative account

Some systems or tools still require a shared target administrative account. PAM can broker access to link each request with an individual user and reduce the need to disclose credentials.

However, if everyone still knows the password and logs in directly outside PAM, records of "who opened a PAM session" do not prove who performed all actions of the target account. Control alternative access paths, secret viewing, and how long credentials remain valid.

### 6.3. Service accounts

Local accounts used by services should have identities and permissions dedicated to that task. Do not use the same credential for both background services and interactive administration when responsibilities can be separated.

For services, inventory dependencies before changing credentials or locking accounts. Human permission-request flows should not be copied verbatim as manual approval requirements for every service execution.

### 6.4. Emergency accounts

Fallback accounts serving recovery need separate classification from daily accounts. They require usage conditions, owners, storage plans, and post-use evidence; fallback credentials should not become secrets shared broadly across the operations team.

## 7. Managing per-host credentials

### 7.1. Avoid using one secret for an entire host group

If multiple local administrative accounts use the same password, exposing one secret can impact many systems. When changes are needed, the organization must also coordinate changes across many places and struggles to determine where the old secret remains in use.

The practical principle is managing distinct credentials for each account on each host, within mechanisms supported by the platform. Two identically named accounts on two hosts still require two distinct managed objects.

Renaming an account does not replace protecting credentials and permissions. The identity may still be recognized by its operating system identifier or discovered via configurations and behavior.

### 7.2. Not just passwords

An account may be accessed via password, public key, certificate, or other mechanisms. If only the password is changed while still-permitted login keys are overlooked, access capability may persist.

Profiles must record accepted methods and which person or tool controls corresponding authentication factors. For keys or certificates, determine how to remove usage permissions and handle established sessions.

Authentication material can be abused without an attacker knowing a plaintext password value, depending on the mechanism. Therefore, credential protection covers storage locations, memory, configuration files, and administrative devices, not just password-display screens.

### 7.3. Vault storage and access control

A vault can support:

- Storing secrets with appropriate access permissions and logs.
- Binding credentials to the right host and account.
- Issuing credentials or injecting them into connection flows depending on deployment.
- Rotating credentials and re-verifying per policy.
- Recording who requested, viewed, or used managed objects.

Restrict vault administrative permissions and permissions to retrieve credentials across many hosts. An identity permitted to read all local secrets can create a very large blast radius, even if each target account belongs to only one host.

## 8. Credential rotation is a stateful workflow

### 8.1. Two places requiring synchronization

When PAM manages a local account password, at least two states are involved: the value accepted by the target host and the value managed by the vault. Changing can succeed in one place while failing or remaining unverified in the other.

Therefore, "change command sent" is insufficient to conclude rotation succeeded. A verification step confirming the right account, right host, and right credential state is required.

### 8.2. Illustrative sequence

1. **Check preconditions:** confirm target host, account, connectivity, and permission to execute change.
2. **Assess dependencies:** identify services, scheduled tasks, or tools using the credential.
3. **Prepare change:** generate and handle the secret per the management system's protection mechanism.
4. **Change at target:** apply the new credential via a supported flow.
5. **Verify:** test credential usability in a way that neither exposes the secret nor unnecessarily locks the account.
6. **Sync related parties:** update dependents and verify operation if applicable.
7. **Complete:** record that the credential is managed, the outcome, and verification timestamp.

Internal sequences and recovery mechanisms may vary across products. What must be achieved is a verified consistent state, not applying an identical sequence of steps verbatim to every platform.

```mermaid
flowchart TD
    A[Check host, account, and dependencies] --> B{Preconditions met?}
    B -->|No| C[Defer, record reason, and assign handling]
    B -->|Yes| D[Execute credential change]
    D --> E[Verify on host and dependents]
    E --> F{States match?}
    F -->|Yes| G[Record completion and evidence]
    F -->|No| H[Mark unverified or mismatched]
    H --> I[Reconcile via controlled workflow]
    I --> E
```

### 8.3. Reconciling when vault and target host mismatch

Causes can include an offline host, an administrator changing it outside PAM, a host restored from an old image, or incomplete tool updates. Unverified states must be displayed separately, not recorded as success.

Reconciliation workflows need to define who may reset credentials, using which identity, and how to avoid impacting services. Accounts or connectors authorized to reset credentials are also privileged assets requiring restriction and monitoring.

Do not automatically revert to an old secret suspected of exposure just to make both sides "match". When management capability needs recovery, use a value and workflow appropriate to the system's security state.

### 8.4. Do not confuse changing passwords with ending all access

Changing a password can block subsequent authentications using the old password. It does not guarantee closing all sessions, stopping all processes, or invalidating already-used keys and tokens.

If the goal is ending access after an administrative session or incident, handle those states as well using appropriate mechanisms of the operating system and related systems.

## 9. Example: a local administrative account for an application host

### 9.1. Context

Host `app-07` has local account `local-ops` with administrative permissions. Previously the support team shared the password, and that same password also appeared on several other hosts. When an engineer left, the organization did not know where that person still held copies of the credential.

Management goals include separating credentials per host, tying access to individuals, and controlling privilege usage duration.

### 9.2. Design profile

| Component | Illustrative decision |
| --- | --- |
| System | `app-07`, with stable asset identifier in inventory |
| Target account | `local-ops`, confirmed as a local account |
| Owner | Application operations team |
| Purpose | Defined administrative operations on the host |
| Credential | Unique to this account on this host, managed in vault |
| Requester | Authenticates with personal identity at PAM |
| Scope | Prefer just-enough tasks; broad permissions are justified exceptions |
| Duration | Example approved session up to 30 minutes |
| Access paths | Controlled flow; direct paths reviewed separately |
| Evidence | Requester, ticket, target account, session, actions, and termination |

The 30-minute duration is illustrative only. Required permissions and duration must be chosen by task. A short full-privilege session still has major impact, so duration cannot substitute for narrowing actions.

### 9.3. Managed object model

The JSON snippet below expresses information needing linkage. This is an **illustrative model**, not an enforcement configuration of a PAM product and contains no secret values.

```json
{
  "assetId": "asset-app-07",
  "account": {
    "name": "local-ops",
    "identitySource": "local",
    "purpose": "host-administration"
  },
  "owner": "application-operations",
  "credential": {
    "vaultObjectRef": "managed-credential-app-07-local-ops",
    "uniqueToAccountAndHost": true
  },
  "access": {
    "requesterAttribution": "individual",
    "requireApprovedTask": true,
    "maxSessionMinutes": 30
  },
  "evidence": [
    "request",
    "targetIdentity",
    "session",
    "rotationResult",
    "revocationResult"
  ]
}
```

Hostname and account name are insufficient to ensure accurate mapping. During implementation, reconcile actual identifiers, especially after hosts are rebuilt or names are reused.

### 9.4. Operational flow

An engineer submits a request tied to a ticket and task. PAM checks conditions, then opens a supported administrative flow. If the task can be performed with narrower permissions, grant by task rather than defaulting to `local-ops`'s full permissions.

Upon completion, the system handles sessions, temporary permissions, and credentials per policy. If the credential was disclosed, consider changing it because the user may have kept a copy. Changing must go through verification workflows, not rely solely on a "return credential" UI action.

Finally, correlate evidence from PAM and the target host to confirm the operator, actions, and outcome. If direct login paths via other credentials remain, handle those paths within control scope.

## 10. Privilege revocation must consider both assigned permissions and sessions

### 10.1. Granting permissions does not always take effect immediately

Some permissions are embedded into a login context or token when a session starts. Group membership changes may require a new session or refresh mechanism to be fully reflected.

When granting JIT by adding a user to an administrative group, verify the actual task received the right permissions and did not receive more permissions than requested.

### 10.2. Removing permissions does not always end already-in-use privileges

Similarly, removing a group or deleting an elevation rule may not cause all running processes to lose privileges immediately. A process already launched with high privileges may continue existing per operating system behavior.

| Change | Additional item to verify |
| --- | --- |
| Remove admin group membership | Do existing sessions still carry the old permission context? |
| Revoke elevation permission to another identity | Are already-elevated processes still running? |
| Lock account | Does it block all expected login methods, and how are old sessions handled? |
| Change password | Are keys, certificates, or active sessions still valid? |
| Terminate PAM session | Are there direct sessions or background tasks outside PAM scope? |

No universal operation guarantees terminating every form of access across all operating systems. Designs must enumerate existing capabilities and how effectiveness is verified on the target host.

### 10.3. Action limits must be enforceable

If policy allows only restarting one service while the implementation mechanism grants a full-privilege shell, the limit exists only on paper. An endpoint, tool, or operating system mechanism capable of enforcing the exact scope is required.

Also control parameters, script modification permissions, execution paths, and dependent configurations. An operation named "safe" can still be overly broad if callers control those components.

## 11. Offline hosts and emergency access

### 11.1. Do not equate losing network with losing all access capability

A host may be unable to reach PAM or the central identity system yet still allow local logins per configuration. This can be useful for recovery while preventing remote credential changes or revocations from taking effect.

Management records must distinguish unreachable hosts, locked accounts, and unverified states. Do not report rotation as successful simply because the job was queued.

### 11.2. Preparing recovery paths

Emergency plans must define:

- Who is permitted to use it and under which situations.
- How to obtain access factors when primary services are down.
- Credentials belonging to the exact host and the latest verified state.
- How to collect still-available evidence during disconnection.
- How to return the host to managed flows, reconcile credentials, and end permissions after the incident.

Do not create a single fallback credential shared across an entire host group merely to simplify recovery. Also do not place all recovery information in a location openable only via the very system experiencing failure.

If logs are stored only locally while offline, evaluate the risk of tampering when a full-host administrative account is used. When connectivity returns, forwarding logs does not itself prove records were never altered.

## 12. Managing from host creation to decommissioning

### 12.1. When deploying new hosts

Golden images should not propagate a fixed administrative secret to every host. Deployment workflows must generate or set unique credentials, register the exact host, and verify managed status before entering operational use as required.

Initialization mechanisms, scripts, and permissions allowed to read initial secrets must also be protected. Moving a secret out of the image only to write it into deployment logs still creates another exposure point.

### 12.2. When operators or teams change

Revoke session-request permissions, secret-view permissions, and vault administration permissions of people no longer holding the duty. If they previously knew shared credentials, address the possibility they retained copies rather than merely deleting names from approval lists.

Also transfer ownership and verify service tasks that remain necessary.

### 12.3. When rebuilding or restoring hosts

A restored host may carry account and secret states from an earlier point in time. Reconcile identifiers, permissions, and credentials with PAM before assuming prior state remains valid.

Rebuilding a host and reusing its old name does not guarantee records and access permissions automatically map accurately.

### 12.4. When decommissioning a system

Stop access paths and handle accounts and credential objects per decommissioning procedures. Historical evidence and information needed for recovery are retained per appropriate policy, with restricted viewing permissions.

Do not prematurely delete vault objects while approved recovery needs remain; also do not keep active secrets indefinitely simply because "they might be needed later".

## 13. Responding when a credential or account is abused

First identify the exact host, account, timestamp, authentication methods, and where the credential may be in use. If the secret was reused, investigation scope must include other hosts sharing the same secret.

Containment measures may include blocking new access, handling existing sessions, changing or disabling credentials, and isolating systems per response needs. Assess service impact and use trusted administrative paths.

If an attacker already obtained full-host administrative permissions, do not assume changing the password is sufficient to restore trust. Inspect:

- New accounts, groups, or login methods.
- Modified elevation rules, services, and scheduled tasks.
- Keys, secrets, or other credentials that may have been extracted.
- Modified privileged code and configurations.
- Tampered logs or monitoring tools.
- Off-host resources accessible by identities on the host.

Depending on compromise severity, recovery or rebuilding from a verified source may be required along with replacing related secrets. Collect and protect evidence before actions that could destroy investigative data, per the organization's response procedures.

After remediation, re-verify effective permissions, remaining live sessions, credential states, and PAM connectivity. Concluding completion must rest on verified outcomes, not merely a list of sent commands.

## 14. Evidence and tracking metrics

### 14.1. Evidence chain to connect

**Requesting person or workload identity → target host and account → grant decision → session or task → actions → revocation or rotation.**

Evidence needs identifiers, correlatable timestamps, scope, and outcomes. If PAM records who opened a session while the host records only a shared account, attributes enabling correlation between both sources are required.

Restrict who can read, export, or delete evidence. Logs and session recordings may contain sensitive data; plaintext secret values should not be stored merely to prove an operation occurred.

### 14.2. Usable metrics

| Metric | Meaning |
| --- | --- |
| Local privileged accounts without owners | Accountability gap |
| Accounts using duplicate credentials across multiple hosts | Potential blast radius if one secret leaks |
| Credentials overdue per policy or unverified | Secret lifecycle gap |
| Failed rotations or vault/host mismatches | Synchronization and reconciliation quality |
| Sessions unattributed to individuals or workloads | Incomplete accountability |
| Direct access paths outside controlled flows | PAM bypass potential |
| Time from revocation decision to actual loss of access | Access termination effectiveness |
| Service tasks disrupted by credential changes | Completeness of dependency inventory |
| Emergency account usages and review results | Reliance on exceptions |

Percentages must carry clear scope and denominators. A host registered in PAM does not mean all local accounts on that host are managed or all sessions can be revoked immediately.

## 15. Pitfalls to avoid

| Practice | Why insufficient | Handling direction |
| --- | --- | --- |
| Using one administrative password for a host group | Exposing one secret can affect many hosts | Unique credentials per host and account |
| Only renaming special accounts | Permissions and authentication material remain | Manage permissions, credentials, and usage paths |
| Locking password login and assuming all access ended | Keys, sessions, or other processes may persist | Inventory all methods and verify revocation |
| Changing credentials without finding dependents | Services or scheduled tasks may stop working | Inventory, coordinate updates, and verify outcomes |
| Storing secrets in vault while keeping all permissions unchanged | Better storage, yet blast radius remains wide | Narrow permissions, JIT, and control actions |
| Only removing personnel accounts from PAM | The person may already know target secrets | Handle exposed credentials and other login paths |
| Reporting password change succeeded while host is offline | State at target unverified | Distinguish requested, unverified, and completed |
| Session recording instead of restricting permissions | Dangerous actions can still be executed | Enforce permissions at target and use evidence as supplement |

## 16. Practice: building a profile and lifecycle

Suppose three application hosts share the local account `support-admin`, one host runs a backup job using that account, and a vendor holds the password for support.

Propose:

1. How to separate the three identities by host and confirm identifiers.
2. Owners, needs, and just-enough permissions for each account.
3. How to replace shared credentials with unique credentials.
4. A plan to separate the backup job and check dependencies before changes.
5. A time-bound and attributable vendor access flow.
6. How to revoke when support ends, including already-disclosed credentials.
7. A plan for handling an offline host and reconciliation when the host reconnects.
8. Evidence to confirm the final state.

If it is unknown which services use the credential or which sessions remain alive, record that as an uninventoried portion. Do not use a "vaulted" status in place of answering these questions.

## 17. Takeaways

Local privileged accounts are managed at the target system yet can be used remotely and affect off-host resources. PAM management must clearly bind host, account, owner, permissions, and all authentication methods.

Per-host credentials, vaulting, JIT, JEA, and monitoring have value only when combined with dependency inventory, access path control, and verified revocation at the target. Changing a password or removing a group does not itself prove all sessions and privileged capabilities have ended.
