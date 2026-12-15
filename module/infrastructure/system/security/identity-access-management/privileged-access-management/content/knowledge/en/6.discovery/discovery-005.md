# Detecting Powerful Cloud Roles

In Privileged Access Management (PAM), discovery is not merely finding accounts named `admin`. In the cloud, administrative privileges can be granted through roles, groups, workload identities, cross-account trust relationships, and policies attached directly to resources. A role without "administrator" in its name can still allow reading secrets, modifying code of a service running under a powerful identity, or altering permission-granting policies.

In this lesson, a **powerful cloud role** is a role capable of causing major impact to access rights, data, availability, or monitoring mechanisms across a significant scope. This is a classification for discovery and PAM, not a standard role type shared across all providers.

The objective is to identify which roles need to be managed as privileged, who can use those roles, where those permissions can take effect, and what evidence substantiates the conclusion. Results help prioritize least privilege, JIT/JEA, credential protection, session monitoring, and retaining evidence for audits and incident response.

## 1. Role Name Is Only a Starting Point

A role generally needs to be examined across three components:

1. **Permission definition:** which actions are allowed or excluded.
2. **Granting relationship and scope:** who receives the role, on which resources, and whether it inherits from a parent level.
3. **Usage conditions:** who can activate or assume that identity, during what period, and under what constraints.

For example, a role permitted only to restart a test VM is vastly different from a role that can modify every production VM. Conversely, permission to edit a workload's configuration can be highly sensitive if that workload uses an identity permitted to read the system-wide secret store.

Do not conflate the following concepts:

| Concept | Question to answer |
|---|---|
| Defined role | What permissions does the role contain? |
| Assigned role | Which principals receive the role, directly or through groups? |
| Usable role | Under what conditions can a principal assume, activate, or use that identity? |
| Effective privilege | Is a specific action on a specific resource allowed after evaluating all policies? |
| Used privilege | Which actions did logs record during the observation window? |

A role that is defined but unassigned is still an inventory item. However, its current exposure differs from a role permanently assigned to many principals. Likewise, seeing no usage logs is not enough to conclude the role is no longer needed.

## 2. Sources to Inventory

Discovery should build a dataset capable of connecting **principal → assignment relationship → role → resource**, then add paths transitioning to other identities.

| Data group | Content to collect | Value for evaluation |
|---|---|---|
| Organizational structure | Organization, tenant, account, management group, folder, subscription, project | Defines boundaries and inherited privileges |
| Human identities | Users, groups, federated principals via identity provider | Identifies people who can actually receive privileges |
| Machine identities | Service principals, managed identities, service accounts, workload IAM roles | Detects privileges not tied to human login sessions |
| Role and policy definitions | Built-in roles, custom roles, inline or shared policies | Identifies actions, resources, and conditions |
| Assignments and bindings | Assigned subject, scope, conditions, active or eligible status | Separates standing privileges from conditional ones |
| Trust relationships | Federation, assume role, impersonation, external principals | Identifies paths to acquire strong identities |
| Resource-based policies | Permissions placed directly on data stores, keys, vaults, or corresponding resources | Captures privileges absent from plain role assignments |
| Constraints and guardrails | Denies, permission boundaries, organizational policies, and applicable conditions | Prevents overestimating or missing access paths |
| Logs and ownership metadata | Recent usage, custodian, purpose, ticket ID, and change history | Prioritizes remediation and prepares evidence |

Display names are insufficient as identifier keys. Two identically named roles in two accounts or projects are two different objects. Use provider-assigned stable identifiers together with the corresponding cloud, tenant or organization, account/project, and scope.

For service accounts, record which workloads use the identity, where they run, and the operational owner. Seeing a powerful service account without knowing which applications depend on it makes narrowing privileges or rotating credentials prone to disruption.

## 3. Indicators of Highly Privileged Roles

### 3.1. Broad Administration Over a Large Scope

Roles allowing many action groups across an entire account, subscription, project, or organization level deserve priority. Wildcards are a useful signal, but you must check where the wildcard appears, the target resources, and conditions.

Absence of wildcards does not mean narrow privileges. A finite list of identity-management or critical data-read permissions can still create major impact.

### 3.2. Changing Who Receives Privileges

The ability to create or edit roles, assign permissions, edit trust policies, or alter bindings is a critical privilege. Someone authorized to modify authorization mechanisms can affect many other identities even without direct data-read permissions.

Check which roles the role can grant, to whom, at what scope, and whether limiting conditions apply. Permission to assign only a few designated roles is not equivalent to assigning any role.

### 3.3. Using or Issuing Another Identity

Permissions to issue tokens, impersonate allowed identities, attach identities to workloads, or supply credentials to a service are signals requiring analysis. Risk depends on the target identity's permissions and actual ability to use it.

An identity handoff permission does not automatically form a full escalation path. It may also require permission to create or edit a workload, trigger it, a valid trust relationship, and ability to retrieve output. Discovery must record those conditions rather than inferring solely from permission names.

### 3.4. Accessing Data, Secrets, and Keys

Read-only roles can also be privileged if they permit reading production data, retrieving secrets, or using decryption keys. Inventories checking only verbs like `write`, `admin`, or `manage` easily miss this group.

In particular, distinguish permission to manage a secret store from permission to read secret values, or permission to manage key metadata from permission to use the key. Their relationship depends on the resource and provider's authorization model.

### 3.5. Modifying Workloads and Monitoring Evidence

Permissions to deploy code, swap images, edit startup scripts, or alter configurations can lead to execution under a workload's powerful identity. Permissions to disable log collection, change log destinations, or delete evidence amplify the impact of other privileges.

| Indicator group | What else to cross-check |
|---|---|
| Broad administration | Effective scope, inherited rights, and active constraints |
| IAM/RBAC management | Assignable roles, recipient subjects, and grant conditions |
| Identity handoff or usage | Target identity privileges and missing steps |
| Reading secrets or decrypting | Specific resources, data conditions, and usage logs |
| Workload control | Execution identity, code/config edit rights, and trigger capability |
| Monitoring tampering | Log types affected, independent storage, and deletion permissions |

## 4. Least-Privilege Discovery Collection

### 4.1. Defining Scope and Coverage

Before collecting, clearly define organizations, accounts, subscriptions, projects, and resource groups in scope. A sufficiently reliable scope reference is needed to know if any areas went unobserved.

Collectors must record collection time, API or export source, access errors, unretrieved data pages, and unreadable scopes. An empty result only proves the query returned no objects; it does not by itself prove the environment has no powerful roles.

If only some projects in an organization are visible, reports must reflect partial coverage. Do not interpret unobserved areas as low risk.

### 4.2. Separating Observation from Modification Permissions

Prefer read APIs for configuration and necessary audit data. A collector does not inherently need IAM edit rights, permission to assume every role, create access keys, or read secret values to prove a role is privileged.

If verification requires executing an action at a target, separate it as an explicitly authorized and controlled activity. Configuration discovery can flag a privilege or transition path as a candidate requiring verification without attempting exploitation in production.

Collector credentials also fall under PAM scope: clear custodian, minimal scope, appropriate lifetime, secure storage, and usage logging. Avoid creating a discovery account with long-lived administrative rights merely for collection convenience.

### 4.3. Preserving Source Data for Traceability

Retain policy snapshots or corresponding version references alongside observation timestamps. Storing only the conclusion "powerful role" makes audits unable to reconstruct reasoning after policies change.

Do not put credentials, tokens, or secret values into discovery data. Details such as principal names, group relationships, and asset scopes still need protection because they map the organization's sensitive privilege structure.

## 5. Analyzing Effective Privileges and Privilege Paths

### 5.1. Do Not Mechanically Sum All Visible Permissions

Effective privileges depend on each provider's evaluation engine. Identity policies, resource policies, denies, permission boundaries, conditions, and session types participate under different rules. Do not apply a single unified formula across AWS, Azure, and Google Cloud.

For each finding, answer a specific question:

> Through which grant path can principal P perform action A on resource R under condition C?

Distinguish a potential grant from an executable privilege in the current context. A network condition may reduce external reachability without eliminating the privilege when the principal operates from an authorized network.

When constraints have not been fully collected, record the conclusion as a candidate or potential privilege. Never automatically write "confirmed full privileges" merely because a policy contains `*`.

### 5.2. Building a Relationship Graph

Edge types can be modeled as follows:

```text
User --member of--> Group
Group --assigned--> Role
Role --permits action on--> Resource
Principal --can assume identity of--> Another role
Principal --can modify--> Workload
Workload --runs as--> Service identity
Service identity --permitted to read--> Secret store
```

Each edge requires evidence, scope, conditions, and observation timestamp. A graph path is a feasible privilege transition only when required conditions can be satisfied simultaneously. Do not connect two permissions in unrelated scopes and treat them as a verified escalation path.

For example, a deployer being able to edit workload A while workload B holds a strong identity is insufficient to conclude the deployer obtains B's privileges. You must prove linkage to the right workload and platform execution feasibility.

### 5.3. Separating Impact from Confidence

Store two separate attributes:

- **Impact / risk level:** if the privilege or transition path exists, how far can it reach and what data is affected.
- **Confidence:** how far evidence suffices to assert it; whether data or conditions are missing.

A path potentially leading to environment-wide admin yet missing group data still warrants priority verification. However, reports must not turn hypotheses into confirmed privileges. Conversely, a secret-read privilege on one specific system may be clearly confirmed despite narrow scope.

## 6. Identification Examples on AWS

In AWS, collect IAM roles, trust policies, directly attached or managed policies, active policy versions, permissions boundaries if present, and relevant constraint metadata. For cross-account access, check both the side able to request role assumption and the trusting side under applicable evaluation rules.

### 6.1. Roles with Broad Administrative Policies

A role attached to `AdministratorAccess` is a high-priority signal. Next determine who can assume the role, which account owns it, whether organization SCPs or session conditions apply, and which resources are affected.

Do not conclude a role has full effective privileges from policy name alone. Read the actual attached policy contents and evaluate relevant boundary layers. For custom roles, a name like `ReadOnlyOps` likewise does not guarantee read-only permissions.

### 6.2. Permission to Pass Roles to Services

`iam:PassRole` warrants review alongside permissions to create or modify service resources running under the passed role. By itself, this permission does not mean the user can call `sts:AssumeRole` to directly become that role.

Discovery must determine which roles can be passed, which target services are allowed, whether trust policies match, and what additional operational permissions the principal holds. If the target role can read secrets or access production data, this can be a significant indirect privilege path.

Avoid a rule stating "has `iam:PassRole` = administrator." A more useful conclusion is: able to pass specific roles to specific services, combined with observed permissions, plus which conditions remain to be verified.

### 6.3. Trusts and Resource-Based Policies

Trust policies define who can assume a role, but do not replace policies describing the role's permissions once assumed. Discovery must evaluate both identity assumption capability and capability to use that identity.

Permissions on buckets, keys, or other resources can be granted via resource-based policies. Reading only role policies can miss critical permissions. Evaluation models must handle principal types and policy types accurately rather than assuming identity boundaries apply identically to every grant.

When using IAM Identity Center or federation, connect permissions configured at the source with corresponding principals and roles in target accounts. Do not inventory only IAM users and treat that as everyone holding administrative access.

## 7. Identification Examples on Azure

In Azure, link **role definition**, **role assignment**, principal, and scope. Scopes may sit at management group, subscription, resource group, or resource levels, with inheritance per applicable hierarchy.

### 7.1. Built-In Roles as Classification Signals

- `Owner` signals resource administration and access management within the corresponding scope.
- `User Access Administrator` signals ability to manage access rights; check scope and conditions limiting assignments.
- `Contributor` can manage many resources but does not inherently grant permission to create Azure RBAC role assignments under this built-in role.

Do not rate `Contributor` as low privilege merely because it lacks role-assignment rights. Modifying applications or VMs running with strong managed identities can still produce indirect impact. Examine exact edit permissions on workloads and related resources.

Nor should you infer from `Owner` that a principal can always directly read all data across every service. Data planes, resource permission models, and other conditions must be evaluated separately.

### 7.2. Reading Custom Role Contents

For role definitions, inspect `Actions`, `NotActions`, `DataActions`, and `NotDataActions`. Exclusions inside one role definition are not global denies; permissions can come from another assignment.

`AssignableScopes` describes where a role can be assigned, not proof it is assigned everywhere there. Actual scope must come from assignments and inheritance relationships.

Cross-check relevant deny assignments and conditions, alongside permissions received through groups. Do not treat a person's direct assignment list as their total privileges.

### 7.3. Distinguishing Eligible vs. Active Privileges

When using time-bound privileged management mechanisms like PIM, record active assignments, eligible assignments, effective schedules, and activation conditions separately. They carry different exposure levels and control requirements.

Permissions in Microsoft Entra at the directory layer and Azure RBAC at the resource layer must also be separated in data. Both systems involve identities, yet do not share the same role list or scope mechanism.

## 8. Identification Examples on Google Cloud

In Google Cloud, collect IAM policies and bindings at relevant levels such as organization, folder, project, and supported resources. Connect inherited privileges, groups, and applicable conditions.

### 8.1. Broad Roles and Custom Roles

Basic roles such as `roles/owner` and `roles/editor` are signals requiring review due to broad scope. Do not interpret them as identical privileges or capability to perform every IAM action.

For custom roles, read the actual permission list. A role capable of modifying a resource's IAM policy must be analyzed by where that permission applies and what permissions the principal can grant through policy edits.

Beyond allow policies, examine deny policies and applicable constraints per their actual mechanism and scope. An organization policy may restrict specific configurations or behaviors; do not assume it narrows every permission of a broad role.

### 8.2. Service Account Impersonation and Identity Attachment Rights

`roles/iam.serviceAccountTokenCreator` is a signal to review for generating short-lived credentials for target service accounts, subject to permissions and conditions. Connect that service account to the roles and resources it can access.

`roles/iam.serviceAccountUser` with `iam.serviceAccounts.actAs` does not equate to the same token-minting capability as Token Creator. However, combined with permissions to create or modify workloads that run as the service account, it can form an indirect privilege path.

Service account key creation rights also warrant priority because they can create credentials outliving a short admin session. Discovery should evaluate permissions and metadata; you do not need to actually create keys to prove risk.

If a service account holds strong privileges in other projects or resources, do not stop analysis at the project containing the service account. At the same time, clearly document which cross-project links could not be observed to avoid unsupported conclusions.

## 9. Creating Verifiable Finding Records

A finding should describe both direct permissions and indirect paths without blending them into an ambiguous conclusion. An internal data structure can use the following fields; this is a design suggestion, not a universal provider schema.

| Information field | Content to capture |
|---|---|
| Identifiers | Finding ID, cloud, tenant/account/project, role, and assignment/binding |
| Principal | Granted identity, identity type, intermediate groups, and owner |
| Scope | Affected resource or org level; inherited source if applicable |
| Privileged capability | Sensitive direct actions or observed privilege transition path |
| Conditions and limits | Activation conditions, denies, permission boundaries, and checked constraints |
| Source evidence | Policy content or version, assignments, and relevant trust relationships |
| Timestamps | Observation time, most recent usage if available, data freshness |
| Assessment | Impact level, confidence, missing data, and prioritization rationale |
| Follow-up governance | Action owner, recommended control, verification state, and exception decision |

A concrete conclusion can be written as:

> The operations group is assigned a role with permission to modify access policies at production scope. The assignment is inherited from a parent level; role definition and group membership were collected at observation time. Further verification of conditions restricting assignment of certain roles is required before concluding the full extent of grantable privileges.

This finding is far more useful than saying "is admin" because it specifies the grant relationship, scope, evidence, and conclusion limits.

When group membership resides in another identity system unreadable by the collector, record an unresolved status. Do not assume the group is empty and do not assume everyone in the organization is a member.

## 10. Example: Analyzing an Application Deployment Role

Suppose discovery observes the following facts in a cloud environment:

1. Group `release-team` is permitted to update the code or runtime configuration of workload `payment-worker`.
2. This workload uses identity `payment-runtime`.
3. `payment-runtime` is permitted to read a set of payment secrets.
4. There is no evidence the release group can directly read secrets using human identities.

If you check only whether roles assigned to users allow reading the vault, the release group may be overlooked. However, the ability to alter code executed by a workload under `payment-runtime` is an impact path warranting priority analysis.

Next points to verify include:

- Does update permission truly allow replacing executable content or only editing non-sensitive metadata?
- Are there review, approval, or integrity checks preventing arbitrary content from running?
- Which identity is used at runtime and on which resources does secret read permission apply?
- Under what conditions can the editor trigger or wait for the workload to run?
- How do network constraints, identity conditions, and remaining monitoring affect the impact path?

You do not need to deploy secret-reading code to detect this privilege path. Record configuration evidence and status "needs verification of indirect usage capability" until sufficient data or authorized testing is available.

After verification, controls may include separating identities by environment, narrowing secrets readable by the workload, routing code changes through approvals, and restricting who can deploy to production. Merely renaming the deployment role will not reduce its actual capabilities.

## 11. Transitioning Discovery Results to PAM Governance

Discovery provides inputs for control decisions; it does not execute role revocation or changes itself. Identify owners, legitimate tasks, and operational dependencies before proposing changes.

| Discovery finding | PAM remediation direction to consider |
|---|---|
| Humans with broad standing admin privileges | Split roles by task, limit scope, use JIT activation and appropriate approvals |
| Control over workloads bound to strong identities | Separate deployment rights, runtime identities, and data access; control change chains |
| Ability to mint credentials or tokens for strong identities | Restrict eligible principals, target objects, and usage conditions; monitor issuance |
| Service accounts lacking clear owners | Identify dependent workloads, custodians, lifecycle, and remediation plan |
| Broadly creatable long-lived credentials or keys | Prefer supported short-lived identity mechanisms; protect and rotate remaining secrets |
| Privileges from external organizations | Verify trusted parties, business need, conditions, and termination mechanisms |
| Evidence-tampering rights alongside system admin | Separate log governance, protect storage, and strengthen independent reconciliation |

A cloud role is not identical to a password to place in a vault. In some cases federation or short-lived tokens fit; in others application secrets still need protection. Choose controls based on identity type and actual usage.

When applying JIT to roles, distinguish assignment duration from validity of already-issued sessions or tokens. Removing an assignment does not automatically terminate all ongoing activity. Discovery results should help map components needing enforcement and monitoring.

Nor should a role be automatically deleted merely because logs show no recent usage. Consider log coverage, retention, periodic jobs, and emergency roles. If a role is kept under an exception, record the accountable person, rationale, conditions, and review date.

## 12. Validating Collectors and Maintaining Freshness

When deploying a discovery workflow, validate detection capabilities against scenarios with clear expected outcomes:

| Sample scenario | Expectation for discovery result |
|---|---|
| Ordinary-named role with broad admin permissions | Identified from actual permission contents |
| Admin-named role restricted in scope and actions | Accurate scope recorded; conclusions do not exceed evidence |
| Privileges inherited from parent or received via groups | Connected to grant origin or unresolved gaps clearly stated |
| Grant placed in resource policy | Not missed simply due to lacking direct role assignment |
| Conditions or denies altering effective outcome | Effective scope and confidence accurately reflected |
| Special privilege emerging only by combining relationships | Link path documented along with required conditions |
| Missing read rights, pagination errors, or missing accounts in scope | Partial coverage reported |
| Policy changed after scan | Data flagged stale and related conclusions recomputed |

Powerful roles can emerge after policy edits, group member additions, trust changes, workload identity swaps, or parent scope expansion. Therefore, combine periodic inventorying with change event processing per platform capabilities. When processing events, maintain complete reconciliation to catch missed events.

Useful metrics include percentage of scopes successfully collected, age of privilege snapshots, count of unresolved groups, count of unowned powerful roles, count of unverified transition paths, and time from detection to remediation decision.

Discovery's value lies in an evidence-backed privilege map: which roles are powerful, which principals can use them, how far impact reaches, and which conditions constrain them. That map enables PAM to govern privileges based on actual identity capabilities instead of role names or a static administrator list.
