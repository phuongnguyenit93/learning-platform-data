# Vault Folders and Namespaces

In Privileged Access Management (PAM), a vault manages credentials for administrative accounts, service accounts, and sensitive infrastructure. **Folders** and **namespaces** help organize those objects, define management scope, and bind access policies to clear boundaries.

This lesson belongs to the **Vault** chapter and focuses on designing a storage structure to support entitlement inventory, least privilege, just-in-time (JIT) access, operation restriction, credential rotation, session monitoring, and evidence retention. This structure needs to serve both human administrators and workloads that consume secrets.

The terms folder and namespace do not have a single uniform technical meaning across all products. In one system, a folder is an object with its own ACL; in another, it is merely path segments. A namespace may be an independent configuration and authorization scope, or it may simply be a classification label. Always determine the actual enforcement mechanism before treating them as security boundaries.

After this lesson, you will be able to:

- Distinguish between a folder, a namespace, a credential object, and a reference path.
- Choose a structure based on environment, owner, and risk scope.
- Design permissions on objects and operations rather than relying solely on directory names.
- Verify isolation, inherited permissions, rotation, and credential migration.
- Identify the evidence that must be retained when the vault structure changes.

## 1. Four Concepts to Keep Separate

| Concept | Role | What Not to Assume |
|---|---|---|
| Credential or secret object | Contains the protected value or a reference to the credential issuance mechanism | Every object type has the same read, use, and rotation operations |
| Folder | Groups objects in a tree or by path segments | Creating a folder automatically creates an access boundary |
| Namespace | Defines a naming scope and may include a policy, identity, or configuration scope | A namespace always has independent encryption keys, infrastructure, and administrators |
| Path or reference | Locates an object within a specific context | Knowing the path equates to being allowed to read the secret |

An administrative account record may include the resource identifier, account name, owner, rotation policy, and encrypted credential value. For dynamic credentials, an object in the vault may describe a role or issuance mechanism rather than storing a fixed password in advance.

Account names, endpoints, and relationships between systems can also be sensitive information. Therefore, permissions to view metadata or list folders need to be designed separately from permissions to read secret values.

## 2. What Organizational Problem Do Folders Solve?

Folders help operators locate the right objects, apply consistent management practices, and reduce confusion when there are many accounts or resources.

Illustrative example:

```text
Namespace: prod-payments

/servers/linux/payment-api-01/service-operator
/servers/windows/payment-batch-01/maintenance-account
/databases/orders/application-runtime
/network/devices/edge-router-01/administrator
/automation/deployment/credential-reference
```

This is a reference naming model, not a mandatory syntax of any particular product. The trailing segments may be objects, secret paths, or references depending on the implementation.

A useful structure usually helps answer quickly:

- Which service or resource group does the object belong to?
- Who is responsible for operations and handling credential failures?
- Is the object intended for human administrators or workloads?
- Which access and rotation policies apply?
- Is it an emergency account or an exception requiring separate management?

Do not put secret values, tokens, or unnecessary personal information into folder names. Paths can appear in logs, error messages, search interfaces, and audit records.

### Folders May or May Not Have ACLs

If a product supports ACLs on folders, you must know whether those ACLs apply to the folder itself, child objects, metadata, or all operation types. If a folder is only a name prefix, authorization must rely on the corresponding policy mechanism.

A folder named `/restricted` does not restrict access by itself. A boundary is meaningful only when all related read, write, issuance, export, and administrative paths are controlled.

## 3. Namespaces Add a Management Scope

Namespaces are typically used when it is necessary to distinguish domains that share the same object names but have different owners or policies. For example:

```text
Namespace prod-payments:
  /databases/orders/application-runtime

Namespace nonprod-payments:
  /databases/orders/application-runtime
```

Two identical paths can still point to two different objects because the namespace context differs. A complete reference needs sufficient information to distinguish them.

### 3.1 Capabilities to Verify

Depending on the solution, a namespace may support a subset of the following capabilities:

- Independent naming scope.
- Separate policies and identity mappings.
- Separate authentication methods or integration configurations.
- Delegation to operational teams.
- Separate quotas, audit, or lifecycle configurations.
- Parent-child relationships and some form of administrative inheritance.

Do not infer all of these capabilities merely because the UI has a "namespace" section. In particular, you must verify to what extent parent administrators, system-wide administrators, and backup restoration privileges can affect child namespaces.

### 3.2 A Namespace Is Not Inherently Infrastructure Isolation

Multiple namespaces may share the same vault cluster, database, keys or key service, and platform operations team. In that case, they may separate routine access permissions while still sharing a failure domain and high-level administrative privileges.

If the requirement is isolation of infrastructure, keys, administrators, or recovery processes, you need to evaluate an appropriate deployment architecture. Separating namespaces alone may not satisfy that requirement.

## 4. Choosing Folders, Namespaces, or Separate Systems

| Need | Potentially Suitable Design Approach | Mandatory Verification |
|---|---|---|
| Group credentials sharing the same policy and owner | Folders within the same management scope | Permissions on objects and inheritance behavior |
| Separate production and non-production | Separate namespaces or equivalent scopes with independent policies | Cross-access, parent permissions, integration credentials |
| Delegation to multiple product teams | Namespaces or equivalent team-based administrative boundaries | How far a delegated team can expand its own privileges |
| Isolate customers or units with strict isolation requirements | Evaluate namespaces with additional protection layers or separate deployments | Infrastructure, keys, backups, administration, and compromise blast radius |
| Reduce impact when a vault cluster fails | HA/DR design or failure-domain separation | Namespaces do not create infrastructure redundancy by themselves |

There is no need to create a namespace for every folder. Excessive fragmentation increases the number of policies, authentication configurations, audit records, and management overhead. Conversely, putting all credentials into a single broadly privileged scope increases the impact when an identity or policy is compromised.

A practical criterion is: **create boundaries where policy, responsibility, or risk level needs separation; use internal grouping structures to support operations**.

## 5. Designing Trees Around Stable Dimensions

You can organize by environment, owning team, service, resource type, or account purpose. Choose only as few dimensions as needed for locating and authorizing objects, rather than building an overly deep tree containing every asset attribute.

Example model:

```text
prod-payments                  ← namespace
├── servers                    ← resource group folder
│   ├── linux
│   └── windows
├── databases
│   ├── orders
│   └── reporting
├── automation
└── emergency
```

Metadata such as owner, asset ID, account type, sensitivity level, and rotation policy can reside in the object profile. It is not necessary to turn all of them into path levels.

### 5.1 Naming Rules

- Use consistent identifiers that can be reconciled against actual resources and accounts.
- Separate production from testing environments using clear policy boundaries.
- Avoid renaming paths solely because a team or project display name changed.
- Define how case sensitivity, special characters, and name collisions are handled according to product capabilities.
- Avoid overly generic names like `admin1` without resource context.
- Do not place secrets or unnecessary sensitive data in paths.

### 5.2 A Target Account Needs an Authoritative Management Source

If the same server account is stored as multiple objects across multiple namespaces, two rotation workers might change the password concurrently and cause the records to drift out of sync.

Establish a single authoritative credential management source for each target account. If multiple teams need to use it, use controlled grants, references, or a broker if supported by the solution. Creating duplicate secret values for sharing typically increases the number of places that must be revoked, inventoried, and updated.

## 6. Binding Identities to Resources and Operations

An access decision can be represented as follows:

```text
Subject
  + namespace
  + object or set of objects
  + operation
  + conditions
  → allow or deny
```

- **Subject:** an authenticated user, group, workload, or internal PAM service.
- **Namespace:** the management context targeted by the request.
- **Object:** a credential, metadata, issuance role, or configuration.
- **Operation:** list, read, use via broker, create, modify, rotate, delete, or manage policy.
- **Conditions:** duration, MFA, approval, target resource, or attributes supported and verified by the system.

Operation names and granularity vary by product. Not every solution can separate the permission to "use a credential without reading its value." Even when that capability exists, you must verify that the user has no alternative API, export function, or administrative path to retrieve the secret.

### Reference Permission Matrix

| Role | Need | Restriction Scope |
|---|---|---|
| Operator via session proxy | Use target account for approved work | Only required resource group; not inherently allowed to view the secret |
| Application workload | Read required secrets or obtain dynamic credentials | Single service and environment; no permission to list the entire vault |
| Rotation worker | Update credentials on target and in vault per workflow | Only managed account set; protect worker identity |
| Structure manager | Create or modify folders and metadata per responsibility | Cannot escalate to policies or extract secrets via move operations |
| Policy manager | Design and modify permissions per process | Sensitive privilege because it can lead to granting secret access |
| Auditor | Read events and metadata needed for reconciliation | Not inherently allowed to read credential values or all sensitive records |

Separating roles in name alone is not enough to achieve separation of duties. For example, an administrator without direct secret-read permissions who can modify policies to grant themselves read access still has indirect access to the secret.

## 7. Inherited Permissions and Parent Administration

A folder or namespace tree may use permission inheritance, but the exact rules must be verified:

- Do permissions on a parent automatically apply to children?
- By what rule are allow and deny permissions combined?
- Can inheritance be broken at a child node?
- When an object is moved, are permissions recalculated or preserved?
- Can a subject access an object via a direct reference even without folder listing permission?
- Can parent administrators modify policies or create identities within child scopes?

Do not assume "deny always wins" or "child permissions always override parent permissions" without knowing the solution's evaluation model.

### Example of Broad Parent Permissions

The `operations` group is granted read access to all objects under `/servers`. A folder `/servers/linux/payment-api-01` is created for dedicated work by the payments team. If parent permissions continue to be inherited, new credentials may be readable by the `operations` group even though the creator intended to share them only with the payments team.

The fix is not merely naming folders more specifically. You must adjust the permission scope, inheritance mechanism, or namespace boundary, and then verify the effective permissions of the relevant groups.

### Metadata and List Permissions

A workload may need to read a specific secret without needing to list the names of other secrets. Direct read capability and list capability may be independent depending on the product.

Conversely, allowing listing can expose resource structure even without allowing value reads. Examine the UI, metadata APIs, search, version history, and export features when assessing information exposure.

## 8. Paths and Namespace Context Must Be Explicit

### 8.1 Complete References

An integration profile may hold components such as:

```text
vault_reference: primary-pam-vault
namespace: prod-payments
object_reference: databases/orders/application-runtime
object_id: a stable system-assigned identifier if available
```

These are illustrative fields. A solution may use object IDs, paths, or another mechanism. If stable identifiers are supported, understand whether they remain valid when an object is renamed or moved.

Clients must not silently fall back to a default namespace when required context is missing. When object names are identical between production and non-production, silent fallback can retrieve the wrong credential or grant access in the wrong environment.

### 8.2 Validating the Namespace Does Not Replace Authorization

Having a client send a namespace name only indicates the requested scope. The system must still verify identity and permissions for that scope. Never trust that because a user can select a namespace in the UI, they are authorized for every object inside it.

Identities or tokens must also match the context and be scoped according to the product's mechanism. Verify what happens when a token from one scope is submitted to another scope, rather than assuming all tokens are constrained identically.

### 8.3 Path Matching Must Be Structural

A string-based policy must properly distinguish objects, child elements, and similarly named siblings. For example, permissions for the `payment` tree must not inadvertently cover the `payment-archive` tree merely because both start with the same character string.

During implementation or verification, consider normalization rules, delimiters, encoded characters, aliases, and case sensitivity. Use the platform's native authorization mechanism with well-defined semantics rather than building a naive prefix check in a client.

API paths for data, metadata, versions, or configuration may differ. A policy pattern that looks right for a data-read API may fail to control version deletion or metadata retrieval. Map policies to the actual endpoints and operations in use.

## 9. Policy Example for the Payments Team

Suppose the payments team has production and test environments. The application only needs its own database credential; operators need to open sessions to a group of hosts; the rotation worker manages designated credentials.

### 9.1 Desired Structure

```text
prod-payments
├── databases/orders/application-runtime
├── servers/linux/payment-api-01/service-operator
└── emergency/platform-recovery

nonprod-payments
├── databases/orders/application-runtime
└── servers/linux/payment-api-test-01/service-operator
```

Emergency accounts may need a recovery mechanism independent of PAM's primary dependencies. Placing one in the `emergency` folder only aids classification; usability during a vault outage and protection of recovery material still require separate design.

### 9.2 Illustrative Policy

The following describes intent, not the policy syntax of a specific vault product:

```yaml
policy_model:
  default_decision: deny
  grants:
    - subject_reference: payments-runtime-production
      namespace: prod-payments
      resource_reference: databases/orders/application-runtime
      operations:
        - obtain_application_credential
    - subject_reference: payments-production-operators
      namespace: prod-payments
      resource_reference: servers/linux/payment-api-01/service-operator
      operations:
        - use_via_session_broker
      conditions:
        approval_required: true
        mfa_required: true
        maximum_access_minutes: 30
    - subject_reference: payments-credential-rotation-worker
      namespace: prod-payments
      resource_reference: databases/orders/application-runtime
      operations:
        - rotate_managed_credential
```

These operations are logical names only. During implementation, translate them into actual permissions, distinguish credential types, and verify whether the product supports separating them. Human MFA conditions should also not be applied mechanically to workloads; workloads require authentication mechanisms suited to machine identities.

### 9.3 What This Policy Does Not Yet Prove

You must confirm that the application has no additional permissions via other groups, operators have no credential export path, the worker cannot modify policies outside its responsibility, and non-production identities cannot access the production scope.

At the same time, account privileges on the target server or database must be minimal. Restricting only the path to obtain a credential does not reduce the target account's privileges. JEA or target-side action-restriction mechanisms must be designed separately when needed.

## 10. Object Lifecycle and Structural Impact

### 10.1 Creation

Before adding a credential, define the target resource, account, owner, namespace, access policy, consumers, and rotation mechanism. Verify effective permissions at the target location before inserting the secret.

Metadata can be prepared first, followed by onboarding the secret through a protected flow. Do not use a broadly privileged location as a default staging area for all new credentials if objects could be read while waiting to be moved.

### 10.2 Rotation

The worker needs to know which object maps to which target account and which job is authorized to perform the change. Changing folders must not break mappings, rotation schedules, or in-flight job states.

Password rotation must coordinate with the target host and consumers. A new version in the vault does not prove the password was changed successfully on the target; conversely, changing it on the target without recording it in the vault can cause state drift.

### 10.3 Renaming or Moving

Moving a credential can change:

- Inherited permissions and authorized groups.
- Paths used by applications, proxies, or workers.
- Namespace context and integration identities.
- Version history, object IDs, or audit references depending on the solution.
- Access via aliases, caches, and remaining copies.

Do not treat a move operation as a mere UI change. Verify both usability and who can use the credential before and after the move.

### 10.4 Deletion or Decommissioning

Deleting a record does not inherently invalidate the credential on the target. If someone copied a password or access key, they can continue using it until the credential is changed, revoked, or expired via the actual target mechanism.

When decommissioning, address the target account, permissions, credentials, dependent consumers, copies, and evidence according to plan. Soft deletion, restoration, or permanent destruction of versions also have product-specific semantics and must be separately authorized when required.

## 11. Migrating Credentials from a Legacy Structure

Suppose previously both production and test credentials resided in `/shared/payments`. The organization wants to split them into `prod-payments` and `nonprod-payments`.

A reference procedure:

1. **Inventory:** identify the target account, environment, owner, versions, and consumers for each object.
2. **Design the destination:** create the new scopes and policies, and verify effective permissions before placing credentials inside.
3. **Choose the transfer mechanism:** understand whether a move preserves IDs/history or a copy creates an independent object; control access to both source and destination during migration.
4. **Coordinate active jobs:** prevent two workers from rotating the same account simultaneously or a proxy from continuing to use an old reference unexpectedly.
5. **Update consumers:** update references for applications, session brokers, and automation during the selected window.
6. **Verify:** test legitimate access, prohibited cross-access, rotation capability, and audit correlation.
7. **Retire the legacy structure:** remove permissions, aliases, or unnecessary copies; handle credentials that were previously exposed to a broader group.
8. **Hand over:** document the new authoritative source, exceptions, rollback conditions, and responsible owner.

If a secret was previously shared broadly, moving it to a restricted namespace does not make people who already knew the secret forget its value. Evaluate rotating or revoking it while updating consumers to avoid unexpected disruption.

Rollback must also account for credential state on the target. Restoring an old path that points to an invalidated value will not restore the service; restoring a previously exposed credential can reintroduce risk.

## 12. Audit, Versioning, and Indirect Administrative Privileges

### 12.1 Events to Observe

Identify key events according to system capabilities:

- Creating, renaming, moving, or deleting folders and namespaces.
- Changing policies, inheritance, groups, and identity mappings.
- Reading metadata, listing, and retrieving secret values or versions.
- Issuing dynamic credentials, brokered usage, and rotation.
- Exports, backups, restores, and emergency access usage.
- Changing audit configuration, authentication, or key system connections.

Each event needs sufficient context to determine who, what operation, on which object, in which namespace, when, and with what outcome. Use stable IDs when available to correlate across renames.

Do not put secrets, tokens, or private keys into audit logs. Path names must also be handled according to their sensitivity because they can reveal infrastructure layout.

### 12.2 Reading Old Versions Is Still Reading Secrets

A policy that denies reading the current value while allowing history retrieval can still expose usable credentials or sensitive data. Review permissions across versions, exports, and restores, not just the standard read endpoint.

Retaining old versions may support recovery, but it does not mean old credentials are still permitted for use. Data lifecycle in the vault and credential validity on the target must be tracked separately.

### 12.3 Backups and Platform Administration

Namespaces that appear separate in the UI may reside in the same backup. Export or restore privileges can cross boundaries visible to regular users.

Protect backups, decryption keys, recovery accounts, and restore test environments. Restoring old data can bring back revoked policies or permissions; after restoration, reconcile against current target state and identity sources.

A trustworthy separation-of-duties model must examine permissions to change policies, retrieve keys, restore backups, and modify audit settings. Hiding a "view password" button in the UI is insufficient when indirect privileges remain broad.

## 13. Common Failure Scenarios

| Symptom | Possible Cause | Remediation Approach |
|---|---|---|
| Created a new folder but an unrelated group can still read it | Broad parent permissions or another overlapping policy | Check effective permissions and policy combination model |
| Workload retrieves a secret from the wrong environment | Default namespace or reference lacking context | Enforce scope binding and verify resource identity |
| Renaming a folder breaks an application | Client uses hardcoded path or unupdated alias | Update references and check dependent consumers |
| Password keeps changing and authentication fails | Same target account managed by multiple objects or workers | Choose one authoritative source, reconcile state, and coordinate rotation |
| Cannot read secret but can still see all account names | Overly broad list/search or metadata permissions | Restrict discovery operations to what is needed |
| Someone without direct secret-read access still obtains it | Holds policy-modification, export, restore, or other admin rights | Fix separation of duties and audit indirect privileges |
| After migration, former users still have access | Credential was copied, or tokens/sessions remain valid | Revoke or rotate and handle sessions per actual target capability |
| Namespace is abandoned after team reorganization | Missing owner or handover process | Review owners, permissions, and operational duties |

A "not found" result may indicate either that the object genuinely does not exist or a concealment behavior due to lack of permission. When investigating, use authorized administrative and audit data rather than expanding a client's permissions to test.

## 14. Structure Verification Lab Exercise

In an authorized lab environment, create two illustrative scopes for production and non-production using dummy data that grants no access to real systems. Prepare an application identity, an operator, a worker, and an auditor.

### Scenarios to Test

| Scenario | Expected Design Outcome |
|---|---|
| Production application retrieves its granted object | Receives only the required credential or issuance result |
| Non-production identity accesses production | Denied at the authorization mechanism, not merely hidden in the UI |
| Application attempts to list the entire namespace | Has only granted discovery capabilities; no unnecessary structure exposure |
| Operator uses via broker | Session tied to request; no permission to read secret via another path |
| Worker acts on an object outside its managed set | Cannot modify credentials or metadata outside its scope |
| Create a new child folder | Effective permissions match expected inheritance rules |
| Use a similar name or different namespace context | Does not inadvertently match the policy of an authorized object |
| Rename or move an object | Consumers and permissions are updated; audit still correlates |
| Revoke a group or access permission | Verify impact considering actual sync delay, tokens, and active sessions |
| Read history, export, or restore | Only designated roles can perform these actions |

When testing revocation, distinguish denying new requests from terminating an already open session. Changing a vault ACL can prevent the next secret retrieval, but it does not automatically close a session on the target resource or invalidate a copied credential.

### Evidence to Retain from the Lab

Record the structure, policies, test identities, dummy objects, allow/deny results, and related audit events. Do not store real secrets in screenshots or test outputs. These scenarios are practical guidance, not a report that a specific system has been tested.

## 15. Operational Handover Criteria

A folder and namespace structure is ready for handover when operators can determine:

- The owner and purpose of each critical scope.
- The authoritative management source for every target account.
- Which identities are allowed to list, read, use, modify, rotate, delete, and manage policies.
- Parent permissions, indirect privileges, and what isolation layers actually exist.
- JIT mechanisms, target-side operation restrictions, and post-session credential handling where applicable.
- Dependent consumers that must be updated when an object is renamed, moved, or rotated.
- How to trace structural changes, restore data, and review permissions after a restore.
- How to detect orphaned credentials, duplicate copies, overly broad permissions, and unowned namespaces.

The vault structure must be reviewed whenever resources, organizations, and applications change. Folders aid organization; namespaces can support scope division; policies and enforcement mechanisms are what ultimately determine who actually reaches credentials and how far those privileges extend.
