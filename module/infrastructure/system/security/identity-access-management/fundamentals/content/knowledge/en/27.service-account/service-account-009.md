# Service Account Privilege

## 1. What Are Service Account Privileges?

A service account is an identity used by an application, automated task, or infrastructure component when interacting with other systems. **Service account privilege** refers to the capabilities that identity is permitted to exercise on resources, including both business permissions and permissions capable of altering security boundaries.

For example, `invoice-exporter-prod` may need to read invoices and write export files to a storage area. It does not inherently need permission to delete invoices, create accounts, alter IAM policies, or assume another service's identity.

In much literature, privilege is used nearly synonymously with permission. However, a **privileged service account** typically designates an account holding sensitive permissions or broad blast radius, such as data administration, authorization changes, software deployment, or infrastructure operations. Not every service account needs to become a privileged account.

Three components must be distinguished:

| Component | Meaning | Example |
| --- | --- | --- |
| Identity | Which entity the account represents | `invoice-exporter-prod` |
| Credential | Proof used to authenticate the account | Appropriate token or certificate |
| Privilege | Operations the account is allowed to perform | Reading invoices belonging to a designated tenant |

A short-lived token can still carry very broad permissions. Conversely, a carefully stored credential does not make an excessive set of administrative permissions reasonable. Credential management and privilege management must be carried out together.

## 2. Describing Permissions by Action, Resource, and Condition

A useful permission grant request must be more specific than "the service needs access to the accounting system." It can be described using these questions:

1. Which principal needs the permission?
2. Which action must be performed?
3. Which resource or set of resources does the action apply to?
4. Under what conditions is the permission valid?
5. How long does the need last, and who is accountable?

Example:

```text
Principal: invoice-exporter-prod
Action: read finalized invoices
Resource: invoices of tenant-42
Condition: requests routed to the designated production invoice API
Purpose: end-of-day report export
Owner: reporting operations team
```

Resource scope must be enforced by the party responsible for authorization. Putting a path named `tenant-42` in application configuration does not prove the account is restricted to that tenant. If the API or resource policy still allows the account to read all tenants, effective permissions remain broad.

Conditions also hold value only when the system supports and evaluates them using trustworthy inputs. A caller-supplied header such as `environment=production` does not on its own constitute proof of the workload's runtime environment.

## 3. Effective Permissions Can Be Broader Than Permissions Visible on the Account

A service account can receive permissions from many sources: directly assigned roles, groups, parent scopes, resource-level policies, identity federation, or delegation mechanisms. In addition, organizational boundaries, session policies, time conditions, and deny rules may exist.

Do not apply a simplistic additive permission formula across all platforms. How policies combine, evaluation order, and the effect of denies depend on the specific IAM model. When evaluating effective permissions, inspect all granting sources and applicable constraints using the system's exact semantics.

| Source or constraint | Question to verify |
| --- | --- |
| Directly assigned roles | Exactly which operations does the role contain? |
| Groups or memberships | Does the account inherit permissions via groups? Who can alter membership? |
| Parent scopes | Are permissions inherited from organization, project, or namespace? |
| Resource policies | Does the resource grant extra permissions to the account or a broader principal set? |
| Conditions and constraints | Which conditions are actually evaluated per request? |
| Credentials or sessions | Are permissions looked up at call time or embedded in the credential? |
| Caches and policy sync | After a change, how long before enforcement sees the new state? |

A role name is not sufficient proof of safety level. A role named `Reader` may allow reading secrets, personal data, or sensitive configuration. Being able to read high-value data remains a sensitive permission, even without write operations.

When a built-in role is too broad, custom roles can be considered if the platform supports them and the organization can manage their lifecycle. Custom roles also require tracking as APIs, business logic, or resource structures evolve.

## 4. Separating Business Permissions from Administrative Permissions

### Permissions on data and business functions

These are operations such as reading invoices, updating delivery status, writing objects to a storage repository, or processing a queue. They typically tie directly to the workload's job.

Even within this category, distinguish read, create, update, and delete. A data export job should not automatically receive delete permissions on source data simply because a prebuilt role bundles both.

### Permissions on management mechanisms

Administrative permissions can include creating credentials, modifying access policies, assigning roles, editing trust sources, deploying code, changing configuration, or attaching identities to workloads.

These permissions can alter who is permitted to access resources, rather than merely executing a specific data operation. Therefore, they must be evaluated as part of the privilege boundary.

For example, an account that does not need to read a database directly yet holds permission to replace code of a service that owns database read permissions can create an indirect access path. You must know whether new code executes automatically, what controls govern deployment, and which identity the service runs under.

This separation also appears in operations: a deployment account may need to modify resources, while a runtime account only needs to execute business logic. Do not bring all deployment permissions into the runtime identity simply because both belong to the same application.

## 5. Indirect Privileges and the Ability to Represent an Account

Evaluating service account privilege requires examining both directions:

- What can the service account do to other resources or identities?
- Which parties can act as that service account?

A narrow-permission account can still serve as a stepping stone to a stronger account if it is allowed to impersonate, create credentials for, or alter trust policies of the stronger account.

Conversely, a developer lacking direct permission to read production data might still access that data if allowed to deploy arbitrary code running under a service account with read permission.

```mermaid
flowchart LR
    U[Deployment identity] -->|Allowed to push code into workload| W[Production workload]
    W -->|Attached and using identity| S[Service account]
    S -->|Allowed to read auth secret| K[Database secret]
    K -->|Credential accepted by DB| D[Sensitive data]
```

The diagram illustrates a conditional permission path, not an assertion that every deployment permission enables reading all data. This path exists only when the corresponding edges are actually permitted and unblocked by other controls. It shows why checking database roles alone is insufficient to conclude a deployer cannot access data.

Capabilities deserving particular scrutiny include:

1. Creating or obtaining credentials representing another account.
2. Modifying roles, group memberships, or resource policies.
3. Changing the identity attached to a workload, or running code under a stronger identity.
4. Modifying pipelines, source code, artifacts, or configs executed by a privileged component.
5. Reading secrets that unlock permissions in other systems.

It is not only total permission count, but how permissions combine that determines impact. Permission to read one secret plus connectivity to the target system can outweigh dozens of ordinary metadata-read permissions.

## 6. Applying the Principle of Least Privilege

The principle of least privilege means granting enough permissions to perform the defined job, within the required scope and duration. It does not mean granting an admin role for speed and trusting the application to behave carefully.

### Start from the business flow

For an invoice export job, one can enumerate:

| Business step | Intended permission | Scope to restrict |
| --- | --- | --- |
| Find invoices eligible for export | List or search invoices | Tenant and status to process |
| Read invoice contents | Read invoices | Invoices within permitted scope |
| Write export file | Create objects | Designated output storage area |
| Emit execution status | Write permitted events or metrics | Service observability endpoint |

List permission does not always imply permission to read individual objects, and create permission does not always imply overwrite or delete. Reconcile against the API's actual permission model.

Beyond the happy path, inspect startup flows, config loading, error handling, retries, recovery, and periodic tasks. However, "might need it someday" is not sufficient reason to hold administrative permissions permanently.

### Bound scope along meaningful boundaries

Accounts can be separated by environment, service group, privilege level, or tenant when isolation demands it. It is unnecessary to create an account for every function; what matters is that a shared account does not dissolve a trust boundary requiring protection.

If two workloads have markedly different permission needs, sharing one account causes each workload to inherit permissions serving both. Separating identities cuts excess permissions and improves traceability.

### Time-bound sensitive privileges

A maintenance task may need elevated privileges for a short duration. Where supported by platforms and processes, grant temporary privileges with activation conditions, an end time, and usage evidence.

Privileged tasks should be separated from normal serving processes whenever possible. A continuously running web service does not need to keep schema-alteration permissions simply because deployments occasionally run migrations.

Temporary permissions still require proper scoping. Granting overly broad administrative permissions for ten minutes can suffice to establish another long-lived access path if credential creation and policy edits are left unchecked.

## 7. Documenting Permissions Before Granting

A permission grant record helps approvers understand why a permission exists and helps operators know when it can be revoked. Information should include:

```text
Service account: invoice-exporter-prod
Consuming workload: end-of-day invoice export job
Owner: reporting team
Environment: production
Need: read tenant-42 invoices, create export files in designated storage area
Out of scope: delete invoices, manage users, alter IAM, create credentials for other accounts
Review cadence: periodic and upon business changes
Verification evidence: allowed test cases and denied test cases
```

This is a conceptual form, not policy syntax for a specific product. Constraints described in the record must be implemented using proper enforcement mechanisms, rather than existing only on paper.

Grantors must also inspect who can use the account and who administers the account itself. If an account receives a new permission, every party already capable of representing it gains increased impact from that change.

Therefore, modifying a service account's roles and modifying the list of parties permitted to impersonate it should be reviewed together. Each change may look small in isolation, yet combined they can open production permissions to an unintended source.

## 8. Verifying Permissions with Both Allow and Deny Cases

A successful business request only proves that specific path works. It does not prove the account is properly bounded.

For the invoice export account, a verification suite might include:

| Case | Expected outcome |
| --- | --- |
| Read an invoice belonging to the granted tenant | Allowed |
| Read an invoice of an out-of-scope tenant | Denied |
| Create a file in the granted export area | Allowed |
| Write to another service's storage area | Denied |
| Delete source invoices | Denied |
| Assign extra roles or create credentials for another account | Denied |
| Staging credential requests production identity | Denied per trust policy |

During verification, know which principal the system actually sees. A test tool might accidentally use an administrator's personal credential or a fallback credential instead of the target service account. A passing result then proves nothing about the target account's permissions.

Platform policy analyzers, config checks, and authorized-scope testing can all be used. Each has limits: simulation may miss runtime conditions, while logs reflect only events that occurred and were recorded.

Do not conclude a permission is unneeded merely because it does not appear in a few days of logs. A quarterly job or a rarely invoked recovery flow may not appear inside the observation window. Reconcile business requirements, confirmed code or design, and operational evidence before removing permissions.

Conversely, past usage of a permission does not prove it remains necessary or legitimately used. Usage could come from stale configuration, misconfiguration, or an unrelated workload sharing the account.

## 9. Modifying and Revoking Permissions Safely

When reducing permissions of an account serving multiple workloads, identify dependent parties first. A rollout process may include:

1. Confirm owner, consuming workloads, and current effective permission set.
2. Build the target permission set tied to approved requirements.
3. Verify in an appropriate environment, including expected denial cases.
4. Roll out within a controlled blast radius and monitor authorization errors.
5. Confirm old permissions are genuinely removed at the enforcement point.

If an operation lacks a permission, identify the denied action and resource and adjust only the missing piece. Never automatically assign an administrative role on failure just to restore service. Operational troubleshooting must not become an unbounded privilege-expansion mechanism.

When revoking, distinguish:

- Removing roles or granting policies.
- Blocking new credential issuance.
- Revoking already-issued credentials or sessions.
- Handling connections or jobs started under old permissions.

An access token may embed permission claims at issuance time; another API may look up current policy on every call. When a change takes effect depends on that mechanism, caches, and sync times. Do not assume removing a role immediately invalidates every active token or session.

When an incident demands rapid blocking, coordinate platform-supported mechanisms such as resource-side blocks, stopping token issuance, and session termination. Simultaneously confirm the blocked party has no alternate path to re-acquire permissions.

## 10. Reviewing Privileges Throughout the Lifecycle

Permissions often accumulate over multiple changes: a service adds features, an account joins extra groups, a role expands, or a resource moves under a broader parent scope. Operators do not always attach a brand-new role directly onto the account.

Events that should trigger a review include:

- Business logic or data sources change.
- Workload changes environment, owning team, or deployment method.
- Changes to roles, group memberships, resource policies, or trust.
- Adding parties permitted to create credentials, impersonate, or attach the account to workloads.
- Workload is retired, merged, or replaced.
- Credential exposure or anomalous usage is detected.

An account with no remaining consuming workloads can still hold extensive permissions and valid credentials. Stopping a job does not automatically revoke that account's permissions. End-of-lifecycle handling must address access permissions, credentials, trust relationships, and dependent resources.

Do not delete an account solely due to short-term inactivity. Verify infrequent jobs and recovery plans. Only once confirmed unneeded should disabling and cleanup proceed via a verifiable process.

## 11. Auditing and Detecting Privilege Usage

Both event categories matter: **permission changes** and **permission usage**. API call logs alone are insufficient without knowing who granted a role or altered trust earlier.

For permission changes, record the actor, affected account, change details, resource scope, timestamp, and approval reference when required by process. For permission usage, record the authenticated principal, action, resource, outcome, and correlation ID.

Where impersonation or delegation occurs, preserve traces of both the original actor and the represented identity per platform capabilities. Logging only the target service account name can obscure who triggered the operation.

Notable signals include accounts reading outside typical patterns, access from unexpected workload sources, new credential creation, IAM edits, or usage after an application was retired. Correlate these signals with operational context; not every frequency shift is an incident.

Logs must never contain tokens, passwords, or private keys. Privilege monitoring must aid investigation without creating another credential leak vector.

## 12. Misconceptions to Avoid

| Misconception | Accurate understanding |
| --- | --- |
| Service accounts are machine accounts so broad permissions are fine | Software can still be compromised; permissions must fit the job |
| Only admin roles are dangerous privileges | Reading secrets, altering pipelines, or impersonation can have huge impact |
| Short-lived credentials solve excessive permissions | Lifetime bounds duration, not actions or resources |
| Only directly assigned roles matter | Permissions can come from groups, parent scopes, resource policies, and delegation paths |
| Only people who can read secrets can use the account | Deployment, identity-attachment, or token-request rights also grant representation ability |
| Passing tests mean authorization is correct | Out-of-scope actions must also be tested for denial |
| Removing a role blocks all old sessions immediately | Must verify enforcement mechanics, tokens, caches, and sessions |
| Inactive accounts carry no risk | Permissions and credentials may still persist |

Service account privilege must be viewed as the actual capability to act of a machine identity, including representation paths and indirect privileges. Sound design ties every permission to clear need, guards privilege-change paths, verifies resource boundaries, and preserves revocation capability when needs end or incidents occur.
