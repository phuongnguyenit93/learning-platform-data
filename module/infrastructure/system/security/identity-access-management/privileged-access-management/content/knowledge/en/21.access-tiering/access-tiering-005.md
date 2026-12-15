# Separating the cloud control plane

## 1. Why do cloud administrative privileges need a separate boundary?

The cloud control plane is the set of capabilities used to create, modify, and administer resources and access relationships in a cloud environment. A person or workload can impact multiple systems via APIs without needing to log directly into a server.

In PAM, it is necessary to protect not only root passwords or SSH/RDP sessions, but also the ability to modify IAM, alter trusts, attach identities to compute, change deployment configurations, modify networking, manage keys, or alter evidence logging paths.

For example, someone without direct permission to read a database can still create an access path if allowed to run code under an identity with read rights, restore a data copy to another resource, or grant themselves a strong role. These indirect capabilities determine actual sensitivity.

Separating the cloud control plane means organizing identities, devices, authority, scope, and execution paths so that a principal in a less protected zone cannot easily control administrative capabilities with higher impact.

The goal is not merely creating a new subscription or account and naming it “management”. Boundaries must be enforced at the points capable of modifying permissions and resources.

This lesson belongs to the Tiering chapter, combining access tiering with least privilege, JIT/JEA, vaults, short-lived credentials, monitoring, and evidence. The diagrams, roles, and workflows below are reference models, not configurations applicable verbatim to every cloud.

## 2. Aligning on the meaning of control plane before tiering

Documentation may use the term “control plane” across different scopes:

| Scope | Meaning |
|---|---|
| Cloud service API | Operations that manage resources rather than consuming data inside resources |
| Enterprise access architecture | Broad-scope identity and access control systems |
| Provider internal infrastructure | Platform-operating components managed by the provider |

In this lesson, the focus is on **administrative capabilities that customers can use or configure**, including identity/permission administration and cloud resource administration. It does not assume the organization holds administrative rights over the provider's internal infrastructure.

Microsoft Azure distinguishes the control plane used to manage resources from the data plane used to consume capabilities provided by a resource—for example, creating a storage account differs from reading/writing data inside it. [Microsoft — Control plane and data plane](https://learn.microsoft.com/en-us/azure/azure-resource-manager/management/control-plane-and-data-plane)

In Microsoft's enterprise access model, the control plane focuses on access/identity control, the management plane supports infrastructure administration, and the data/workload plane houses applications and data. [Microsoft — Enterprise access model](https://learn.microsoft.com/en-us/security/privileged-access-workstations/privileged-access-access-model)

The two usages do not conflict, yet must be stated clearly during design. An API classified as control plane by a provider may belong to operating a specific workload; an identity system may govern multiple clouds simultaneously.

### Consistent terminology in this lesson

- **Identity/permission administration:** issuers, federation, role assignments, access policies, and privilege-granting capabilities.
- **Cloud resource administration:** compute, network, deployment, and service configuration.
- **Workload/data operations:** tasks inside applications, operating systems, databases, or data.

Protection levels are chosen by the real impact of each capability, not merely by the API label.

## 3. Looking at control paths instead of only sign-in paths

An administrative capability can affect data through multiple paths:

```mermaid
flowchart TD
    I[Identity and trust administration] --> R[Roles, grants, and identities used]
    R --> C[Cloud administrative APIs]
    C --> W[Compute and workload configuration]
    C --> N[Networking and endpoints]
    C --> B[Backup, snapshot, and restore]
    W --> D[Application data and secrets]
    N --> D
    B --> D
    P[Pipeline / management tools] --> C
    K[Vault and key management permissions] --> R
    L[Evidence administration] --> A[Audit and investigative capability]
```

The diagram describes relationships to evaluate; it does not assert every permission in each group grants all downstream capabilities.

| Capability | Indirect impact question |
|---|---|
| Modify role assignment | Can it grant oneself or others stronger permissions? |
| Modify federation/mapping | Can it make another workload recognized as a trusted principal? |
| Attach or use service identity | Can it execute code using an identity with permissions over data? |
| Modify deployment/script | Can new code retrieve secrets or call APIs using the runtime's identity? |
| Manage snapshot/restore | Can it create a data copy in a less protected location? |
| Manage keys or key policies | Can it open key usage permissions or render data inaccessible? |
| Modify logging/export | Can it erase trails or alter where evidence is stored? |

Safety cannot be evaluated solely by checking that a role lacks a “read database” permission. The ability to create a principal, replica, or call path holding that permission must also be examined.

## 4. Boundaries that must be separated simultaneously

A design can examine at least five boundaries:

| Boundary | Goal |
|---|---|
| Identity | Do not use the same credentials/sessions for regular work and strong administration |
| Access source | Do not bring strong privileges onto endpoints with lower protection |
| Resource scope | Do not allow a local duty to expand across the entire environment |
| Change authority | Do not allow users to alter their own grant conditions |
| Execution path and evidence | Control APIs, automation, and emergency paths alike |

Separating only one boundary may be insufficient. For example, separate production accounts still leave a control path open if a development pipeline has permission to deploy code and use strong identities.

Similarly, a separate cloud admin account logged in from a personal browser profile on a regular machine still brings a strong session into a non-compliant source environment.

### Tiering is not just numbering machines

Every cloud does not have to copy a fixed numbered tier system. Protection groups must be built around blast radius and control relationships.

An administrator changing only a lab service's configuration differs from someone editing tenant-wide trust. Yet a tool managing multiple workloads, a vault system, or a central pipeline may require protection commensurate with its control capability, even if its machine name does not suggest “identity server”.

## 5. Separating human identities and activation conditions

### 5.1. Accounts by responsibility

One person can hold identities serving different purposes:

| Illustrative identity | Work |
|---|---|
| `an.work` | Email, collaboration, and routine work |
| `an.cloud-maint` | Resource administration tasks within assigned scope |
| `an.access-governance` | Access-relationship governance operations when delegated |

This is an organizational example and does not require everyone to have exactly three accounts. The number and separation approach depend on identity model, platform capability, and impact level.

Links to the same human must be preserved for auditing and self-approval rules. Separating accounts must not allow one person to submit a request with one account and approve it with another as two independent individuals.

### 5.2. Strong privileges should not always be active merely because a duty is assigned

PAM can manage eligibility and time-bound activation for sensitive tasks. Decisions should bind to actor, scope, role/profile, purpose, and duration.

Someone eligible for cloud administration does not automatically receive every role in every account/project. Activating a role also does not inherently grant permission to alter the policy that governs that role.

MFA, authentication freshness, administrative device, and approval must be applied per impact level. They complement permission limits rather than replacing permissions.

### 5.3. Recovery and identity support lie within the privileged boundary

If regular helpdesk can reset MFA or add authenticators for an account controlling the entire environment, that support function becomes a path to the strong administrative layer.

It is necessary to define who can recover these identities, with what evidence, whether separation of duties is needed, and how old sessions/permissions are handled. Do not protect only the primary sign-in flow while overlooking recovery.

## 6. Separating cloud scope and controlling inheritance

### 6.1. Account, subscription, project, and tenant have different semantics

Resource organization units help divide ownership, policy, billing, and permissions. Yet they do not share identical semantics across all providers.

Google Cloud uses an organization–folder–project hierarchy, in which permissions and policies can be inherited from parent levels. [Google Cloud — Resource hierarchy](https://docs.cloud.google.com/resource-manager/docs/cloud-platform-resource-hierarchy)

The design implication is that top-down inherited permissions must be inspected. A project separated from other workloads may still be subject to the same strong principal or assignment at a parent level.

Do not treat a resource group, folder, or environment label as an independent security boundary if higher-level permissions still permit modifying everything inside.

### 6.2. Using guardrails in their true sense

A guardrail can restrict what is allowed to happen, yet does not necessarily grant permission to perform tasks by itself.

For instance, AWS SCPs restrict available permission boundaries and do not themselves grant IAM permissions; SCPs also do not apply to users/roles in the management account the way they do to member accounts. [AWS Organizations — Service control policies](https://docs.aws.amazon.com/organizations/latest/userguide/orgs_manage_policies_scps.html)

One should not assume that placing everything under an organization policy protects every principal and call path. Applicability scope, exceptions, and permissions capable of altering the guardrail itself must be inspected.

### 6.3. Separating production and non-production by trust relationships

A model can use separate scopes, identities, pipelines, and credential stores for production and test environments.

What must be avoided is letting an actor in a lower environment alter configurations or secrets that govern paths into production. For example:

- A lab pipeline can assume a production deployment role via overly broad trust.
- Non-production operators can edit repositories/scripts trusted by production workflows.
- Test workloads use the same identity holding read rights to the production vault.
- Shared support teams can edit policies or recovery settings of high-level administrative accounts.

Resource separation must be accompanied by severing or governing these relationships.

## 7. Separating source machines, tools, and administrative sessions

### 7.1. Do not bring strong credentials or sessions down to less protected zones

Identity/permission administrators must use sources meeting commensurate protection levels. Do not log into strong accounts on application machines or jump hosts administered by a team with lower control levels merely for convenience.

An administrator can manage workloads via APIs or automation without opening a session carrying strong credentials directly inside that workload. An execution path suited to the task must be chosen.

### 7.2. Cloud console, CLI, and shell are all paths requiring governance

Blocking RDP/SSH does not stop someone from using cloud APIs to alter configurations. A browser console or cloud shell can also confer significant administrative capabilities.

It is necessary to know where tokens are stored, which identity the client selects, authentication freshness, and which credential sources SDK/CLI tools can use. Do not allow tools to silently fall back to long-lived access keys or another profile when the primary flow fails.

A single PAW may need context separation by impact level if the architecture supports and evaluates it. Yet simply using two tabs or two profile names does not prove an adequate boundary exists.

### 7.3. Output from workloads remains data requiring careful handling

Logs, scripts, or files retrieved from a workload may be subject to modification by other parties. Do not download and execute them on a strongly privileged administrative machine as a default step.

A support path must state explicitly which tools process the data and whether they trigger code execution. Responsibility for administering a workload does not turn every artifact from that workload into a trusted input for the control plane.

## 8. Designing roles around tasks and escalation capabilities

### 8.1. Separating capability groups

An intent matrix might look like:

| Responsibility | Capabilities considered | Capabilities to separate or delegate separately |
|---|---|---|
| Data user | Use application functions within scope | Modify infrastructure, IAM, or trusts |
| Workload operations | Diagnostics, assigned application/OS tasks | Self-assign strong cloud roles |
| Resource maintenance | Specific cloud tasks within scope | Modify federation, issue arbitrary service identities |
| Access governance | Manage a set of assignments per policy | Modify all of one's own boundaries |
| Strong pipeline administration | Manage deployment paths with corresponding impact | Let all developers modify production-executed code |
| Evidence reviewer | Read assigned audit sets | Modify/delete evidence or make resource changes |

These sets may overlap by organization, yet overlaps require impact assessment. Role names like “Contributor”, “Operator”, or “Viewer” are insufficient to understand real permissions without inspecting definitions.

### 8.2. Restricting delegation and using other identities

Examine capabilities to attach identities to compute, allow workloads to use roles, create keys, impersonate, or modify trusts. Someone might not assume a role directly, yet could deploy code into the place where that role is used.

Therefore, deployment permissions and identity-usage permissions must be evaluated together. Do not attach a strong identity to a workload where less protected groups can arbitrarily alter the image or runtime parameters.

### 8.3. Configuration-writing APIs can be broader than one task

A resource-update permission may allow modifying many attributes, not just the parameter needed for the job. Not every platform supports field-level permission constraints as desired.

If a very narrow task is needed, a protected execution workflow/broker can be used, with templates and parameters validated server-side. Callers may only request that task, without modifying code or submitting arbitrary templates to exercise backend permissions.

This mechanism is useful only when the enforcement point genuinely constrains the task and no direct call path exists using those same broad permissions.

## 9. Automation is part of the control plane

### 9.1. Separating workload identities from human users

Pipelines or jobs need separate identities with appropriate owners and scopes. Do not embed personal credentials of cloud admins for automation.

Short-lived credentials or federation reduce long-lived secret distribution, yet trusts must constrain the exact workload source, environment, and purpose. A validly signed token from a shared issuer does not guarantee it belongs to a pipeline authorized for production deployment.

If work requires approval, evidence must preserve relationships among the initiating human/system, decision, run, and executing automation identity.

### 9.2. Whoever modifies the pipeline can modify privileged behavior

Repositories, workflow definitions, runners, artifacts, templates, plugins, and provider configurations must be controlled. If someone can alter a script snippet executed under a strong administrative identity, they can influence that identity's capabilities.

A deployment approval should not check only the job name if execution content can change after approval. Decisions should bind to specific versions or artifacts as designed.

### 9.3. Separating task runners by scope

A runner shared across all environments can mix credentials, caches, and permissions. Separation by sensitivity level, runtimes with appropriate lifecycles, and restricted credential-retrieval paths may be required.

Do not solve this merely by renaming the variable `PROD_TOKEN`. Boundaries are needed on who can edit, where execution runs, credential sources, and policies on the target cloud.

## 10. Example: adjusting capacity using a fixed workflow

### 10.1. Need

The payments operations team needs to adjust capacity for a production compute set. They do not need to edit IAM, change service identities, run arbitrary scripts, or read secrets.

The organization chooses a protected maintenance workflow. The workflow accepts only permitted parameters and executes on server-resolved resource sets. Templates and execution code lie outside the task requester's edit permissions.

### 10.2. Parties and limits

| Component | Responsibility |
|---|---|
| Operations engineer | Submit task request within scope |
| Resource owner | Review need and change impact |
| Policy/PAM | Verify identity, source, permissions, grant, and conditions |
| Protected workflow | Validate parameters and call APIs using separate identity |
| Automation identity | Holds only the permission set needed for the chosen mechanism |
| Evidence store | Retain request, decision, run, and related cloud events |

If the provider does not allow sufficiently narrow backend permissions, the remaining broad privilege must be acknowledged and protected by a commensurate workflow boundary. Do not claim a field in YAML created an IAM limit when the platform does not support it.

### 10.3. Illustrative permission intent

```yaml
access_profile_ref: payments-capacity-maintenance-v3
human_scope:
  allowed_operation: request_capacity_change
  resource_set_ref: payments-production-compute
  direct_cloud_write: denied
  iam_and_trust_management: denied
execution:
  workflow_ref: protected-capacity-workflow
  artifact_revision_ref: reviewed-workflow-revision-731
  automation_identity_ref: payments-capacity-runner
  caller_supplied_template: denied
  parameter_profile_ref: approved-capacity-bounds
grant:
  request_ref: change-731
  beneficiary_ref: principal-operator-17
  not_before: "2026-11-26T14:00:00+07:00"
  absolute_access_until: "2026-11-26T14:30:00+07:00"
conditions:
  approved_admin_source: required
  strong_recent_authentication: required
  current_authorization: required
evidence:
  link_request_decision_run_cloud_events: true
```

This is synthetic data describing design intent. Action names are not standard provider permissions and fields are not self-enforcing. They must be mapped to real IAM, PAM, and workflow capabilities.

### 10.4. Flow

1. Engineer submits a request for an inventoried compute set with proposed capacity level.
2. System checks scope, parameter bounds, and change justification.
3. Decision is bound to the appropriate request revision and workflow revision.
4. At activation, PAM re-verifies actor, administrative source, grant, and current status.
5. Workflow receives a specific task; caller cannot alter identity or target out of scope.
6. Automation uses appropriate credentials with designed lifetime and permissions.
7. Cloud API executes or denies the operation; outcome is recorded with run reference.
8. System reconciles resource state, time-limited permissions, and evidence.

An approval decision does not prove a change succeeded. A cloud API returning success may also require reconciling asynchronous jobs through to final state.

### 10.5. What must not be inferred

- Having permission to submit a task does not mean being able to call arbitrary APIs with the backend identity.
- Being allowed to adjust capacity does not mean being allowed to change images or service identities.
- Completing MFA grants no extra scope.
- A workflow named `production` does not prove execution code is protected.
- Grant expiration does not automatically roll back changed capacity.
- Credential expiration does not automatically terminate already launched tasks.

## 11. Vaults, key management, backups, and logging can bridge tiers

### 11.1. Vaults are access-granting points

A vault holding credentials for multiple environments requires separated usage rights, value-read rights, rotation, and policy administration. Whoever can edit vault policies can influence who receives credentials.

Less sensitive workloads should not have rights to edit or retrieve credentials controlling an entire environment. Separating namespaces/paths is meaningful only when permissions and governance genuinely enforce that boundary.

### 11.2. Key management can affect both confidentiality and availability

Key administration, key policy administration, and key usage permissions can be distinct capabilities. Examine who can self-grant usage rights, alter conditions, or render data inaccessible.

Do not assume a role named “Key Administrator” means there is no path to data; nor assume every key administrator can directly read plaintext. Real permissions and modification capabilities must be inspected.

### 11.3. Backup and restore are paths to data copies

Permissions to create, copy, export, or restore snapshots can create data copies outside the original environment. Therefore, separating data-plane reads is insufficient if backup paths remain broadly open.

Examine destination, encryption/keys, executing identity, policy-modification capability, and evidence. In particular, central backup operational accounts may carry a larger impact scope than a single workload.

### 11.4. Evidence must be protected from the event creator

Those with permissions to alter resources should not inherently hold permissions to delete all audit trails of those changes. Separate storage scopes, split write/read/delete permissions, and protection mechanisms matching platform capabilities may be required.

However, a log repository “in another account” is insufficient if the same strong principal administers both or can alter the log-forwarding pipeline. Full control relationships must be evaluated.

## 12. Networking supports boundaries but does not replace IAM

Cloud APIs can be reached through multiple endpoints and channels. Blocking an SSH path does not alter permissions to call administrative APIs.

A design may use private endpoints, managed egress, or appropriate network conditions for certain services. Supported services, call types, and contexts on the platform must be confirmed.

A broker's source IP should not be treated as the original human user identity. If a backend calls APIs on behalf of an actor, subject, grant, task, and scope must remain in verified linkage.

Location/network conditions likewise do not replace trust or role governance. A principal inside the right network may still use only in-scope permissions. Conversely, overly broad network policies can enable direct paths bypassing the intended PAM point.

## 13. Revocation, incidents, and emergency paths

### 13.1. Distinguishing granted permissions from issued credentials

Revoking eligibility or trust can block new grants yet may not have the same effect on issued credentials, console sessions, asynchronous cloud tasks, or target connections.

Clarify per object type:

| Object | Question upon revocation |
|---|---|
| Assignment/grant | Are activation and new actions blocked? |
| Temporary credential | Is there an early-invalidation mechanism or must it wait for expiry/another enforcement point? |
| Console/CLI session | How are authentication state and permissions re-evaluated? |
| Automation run | Can the exact task be stopped, and what impacts already occurred? |
| Read secret | Which rotations or consumer actions are needed? |
| Modified resource | Is configuration restoration required under a separate decision? |

Do not report “fully revoked” simply because one system sent a command. Retain confirmed results, failures, and unknowns for reconciliation.

### 13.2. Response must account for escalation paths

When a workload is compromised, inspect its identity, vault permissions, pipeline impact capability, trusts, and other administrative resources. Do not just stop the container while ignoring credentials that may have been exfiltrated.

When a control plane account is suspected compromised, preserve evidence and identify changes to permissions, identities, keys, logging, and resources within the suspect scope. A single password change may fail to address altered authenticators, sessions, or trusts.

### 13.3. Break-glass must be independent enough for recovery

If the IdP or primary PAM path fails, an emergency path must be prepared in advance with identities, permissions, credential safekeeping, authorized activators, and evidence.

Every exception need not become an unbounded global privilege. Scope should suffice for recovery purposes; post-use, reconcile changes, process credentials, and close temporary access.

Procedures must also account for cloud administrators losing access to the emergency credential store due to the very incident being handled. Dependency planning is part of separating the control plane, not merely a backup-account exercise.

## 14. Testing boundaries and measuring outcomes

### 14.1. Inventory via control-capability graph

For each principal, tool, and service, ask:

- Whose permissions can it grant or alter?
- Under which identity can it modify executed code?
- To which resources can it attach strong identities?
- Which secrets/keys can it retrieve or which data copies can it create?
- Where can it modify logging, backups, or policies?
- Who administers that very device, pipeline, and evidence store?

A path absent from a role list can still emerge via automation, recovery, or infrastructure administration permissions.

### 14.2. Evidence must link human, decision, and API

The chain must correlate:

```text
Initiating human/system + administrative source
    -> Request and scope
    -> Time-bound decision/activation
    -> Executing identity or workflow
    -> Cloud API and target resource
    -> Change outcome
    -> Revocation/expiry and reconciliation
```

Do not assume session recording covers every cloud API. Browser recording, broker transcripts, and API audits have different observability coverage; know which source proves which step.

Logs should also not contain access keys, tokens, or secrets retrieved from vaults. Use principal, request, grant, and run references to link evidence against actual data.

### 14.3. Common mistakes

| Mistake | Why is the boundary still open? | Adjustment |
|---|---|---|
| Separating only accounts/projects | Same principal or pipeline still controls both | Examine identities, trusts, and inheritance |
| Role cannot read data so deemed safe | Can create an indirect read path | Examine deployment, identities, keys, and snapshots |
| Managing only SSH/RDP | Cloud APIs can still alter all resources | Cover console, CLI, and automation |
| All admins use one shared endpoint | Strong credentials/sessions enter lower zones | Separate sources and contexts by impact level |
| Production pipeline freely edited by lower group | Can alter code running under strong privileges | Protect definitions, artifacts, and runners |
| Guardrails treated as permissions | Confuses restrictions with granting access | Check provider evaluation model |
| Short-lived tokens so roles can be very broad | Impact remains large while token is valid | Least privilege and real scope |
| Deleting grant ends all activity | Credentials and tasks have separate lifecycles | Confirm per layer |
| Logs live elsewhere so cannot be deleted | Same party can administer both | Separate authority and protect audit paths |

### 14.4. Lab exercise

Choose a cloud lab environment with no production data. Model three responsibilities: operating a workload, performing a resource administration task, and governing permissions.

Tabulate identities, scopes, source tools, pipelines, vaults/keys, and evidence stores. Draw “can modify”, “can grant permissions”, and “can execute code under identity” relationships to find paths from workload to stronger capabilities.

Design a workflow with a narrow task, time-bound permissions, and validated parameters. Verify that operators cannot alter target, identity, template, or scope outside the decision; an old run or expired grant likewise creates no new permission window.

Finally, describe how to revoke the identity of an active run and reconcile impacts that occurred. The output must prove control boundaries genuinely exist across identities, devices, scopes, and automation, rather than merely placing resources in different folders.
