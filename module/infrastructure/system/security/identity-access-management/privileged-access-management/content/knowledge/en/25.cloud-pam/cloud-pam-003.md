# Cloud IAM role

## 1. Cloud IAM Roles in Privileged Access Management

A cloud IAM role is a way to represent a set of permissions within a cloud environment's identity and access management system. Roles help organizations grant permissions by function rather than configuring every operation separately for each account.

However, the word "role" does not share the same technical model across all platforms. Some systems use a role as a permission set assigned to a principal at a scope. Other systems also use a role as an identity that another principal can assume for a session. Therefore, you must never extrapolate how one product handles roles to every other product.

In this lesson, Cloud IAM roles are analyzed through three core questions:

1. Which actions does the role allow?
2. Which subjects may use the role, at which scope, and under what conditions?
3. Which policies and mechanisms determine effective permissions for an actual request?

For PAM, a role becomes an object requiring privileged access control when it allows administering resources, managing others' permissions, accessing sensitive data, using powerful credentials, or creating an access path with equivalent impact.

For example, a role not named "Administrator" that allows modifying the code of a workload holding secret-reading permissions can create an indirect path to secrets. Conversely, a role named "Admin" for a narrow function does not automatically grant permission to administer the entire cloud.

The goal of this lesson is to help you inventory, analyze, and operate roles under least privilege; grant temporary access aligned with need; separate human from workload access; and capture evidence of both usage and access termination.

## 2. Concepts That Must Be Distinguished

| Concept | Meaning in This Lesson | Illustrative Example |
|---|---|---|
| Principal | Subject recognized by the system when evaluating access | Federated user, workload, service account |
| Permission | Capability to perform an action on a resource type | Reading service config, modifying access policy |
| Role definition | Definition of a packaged set of permissions | Service operations role |
| Role assignment or binding | Relationship granting a role to a principal at a scope | Operations group receives role in test environment |
| Trust or assumption condition | Rules on who may use or assume an identity or role | Only workloads from a verified source |
| Session | Access context existing over a time interval | Administrative session after activation |
| Credential | Technical proof used to authenticate or sign requests | Token, access key, certificate |
| Resource scope | Set of resources to which permissions can apply | A specific project, account, service, or resource |
| Effective access | Actual ability to perform a request after evaluating relevant policies | Whether production resource configuration can be modified right now |

Exact terminology and how concepts connect depend on the platform. In real deployments, map them to the product's actual IAM model.

### 2.1. Role Definition Differs from Role Assignment

Changing who is assigned a role and changing the role's contents are two distinct privilege changes.

If you add secret-management permissions to a custom role already assigned to multiple teams, all associated principals can gain new capabilities without any new role assignment event occurring.

Therefore, auditing only "role assigned to user" events is insufficient. You must manage changes to role definitions, assumption conditions, resource policies, and any mechanisms that can alter effective access.

### 2.2. Holding a Role Does Not Mean Always Performing Every Action in It

An operation may also be subject to conditions on the resource, environment, session state, organization policies, or identity limits.

Conversely, not seeing a role directly assigned to a user does not prove they lack access. They may obtain permissions via groups, scope inheritance, identity federation, delegation, or a workload they control.

Analyze the full permission path rather than just reading a role list on one console page.

## 3. Reading a Role from Both Sides: Who Uses It and What It Does

A permission configuration can be tight on permissions yet loose on recipients, or vice versa.

### The Recipient Side

Determine:

- Which principals are allowed to use the role?
- Which identity sources are trusted?
- Is it via a group or a delegation relationship?
- Is activation, step-up authentication, or approval required?
- From which data is the recipient scope established?
- How long are credentials or sessions issued for?

### The Action Side

Determine:

- Which operations are permitted?
- On which resources and environments?
- Can it modify IAM policies, trusts, or identities?
- Can it read data or only manage resources?
- Can it make another workload act on its behalf?
- Can it create credentials or permissions that outlive the current session?

A role with narrow permissions can still be misused if assumption conditions trust an overly broad source. A role with tight assumption conditions remains dangerous if legitimate users receive more permissions than needed.

### Relationship Diagram

~~~mermaid
flowchart LR
    A[Human or workload] --> B[Verify identity and trust source]
    B --> C[Grant relationship or activation]
    C --> D[Role and scope]
    D --> E[Evaluate specific request]
    F[Organization and resource policies] --> E
    G[Session context and conditions] --> E
    E --> H[Allow or deny]
~~~

This is a conceptual model, not a mandatory evaluation order for every provider.

## 4. Analyzing Effective Permissions

An access conclusion must bind to a specific request:

> Can principal P perform action A on resource R, in context C, at time T?

Knowing that P holds role X is only one input.

Sources to reconcile may include:

| Permission or Constraint Source | Question to Check |
|---|---|
| Direct assignment | Which role is assigned to the principal at which scope? |
| Groups and inheritance | Are there nested groups, federated groups, or parent-scope assignments? |
| Resource-based policies | Does the resource grant access to an external principal or source? |
| Role assumption or delegation | Can the principal assume a stronger identity? |
| Organization-level policies | Are limits or conditions applied from a higher management level? |
| Session or identity limits | Are permissions issued to the session further narrowed? |
| Request conditions | Are resource, source, tags, and authentication state satisfied? |
| Target service policies | Does the service enforce its own permission layer outside general IAM? |
| Caches and token state | When are permission changes recognized? |

Do not use a simple union or intersection formula to claim effective permissions across all clouds. Platforms differ in inheritance, denies, resource policies, and session handling.

The reliable approach is to identify relevant mechanisms on the specific platform, then verify via policy analysis and real requests in an authorized environment.

### Example: Permissions from a Parent Scope

Minh is assigned a read role on a project, while one of Minh's groups holds an administrative role at a parent scope affecting that project.

If an auditor only reviews assignments at the project level, they might conclude Minh only has read access. You must trace inherited permission sources and determine whether they actually apply to the resource under review.

Removing the local read assignment does not eliminate the admin role from the parent scope.

## 5. Defining Scope Before Choosing a Role

A request saying "need cloud admin" is insufficient to grant access. Convert it into a verifiable set of tasks.

Example need:

> An engineer needs to update the load balancer configuration of the Orders application in staging and read status to verify.

From there, determine:

1. Target resources and dependent resources.
2. Read actions needed to locate or verify resources.
3. Write actions genuinely required.
4. Smallest environment and scope supported by the system that fits the need.
5. Activation conditions and duration.
6. Permissions that must not arise from the task.

| Description | Assessment |
|---|---|
| Cloud administration | Too broad to understand the need |
| Test account administration | Has scope, still lacks action limits |
| Modify Orders service config in staging | Closer to task; needs resource and action IDs |
| Modify approved attributes of Orders resource in maintenance window | Clearer; verify whether platform enforces attribute-level limits |

Not every permission supports restriction down to individual resources or attributes. If the platform cannot express the desired constraint, document the broader permission and design compensating workflows or enforcement mechanisms.

Never describe a role as "only modifies field X" if its actual configuration allows modifying the entire object.

## 6. Least Privilege and Choosing Built-in vs. Custom Roles

### 6.1. Built-in Roles

Built-in roles can reduce maintenance effort and fit common task groups. However, a role name is not enough to prove least-privilege compliance.

Check:

- Actual permissions and applicable scope.
- Potential permission changes over the product lifecycle.
- Included identity or policy management operations.
- Permissions to read data, secrets, or keys.
- Auxiliary permissions broader than required.

If a role is provider-maintained, have a way to detect significant changes to roles in use. An access decision that is reasonable today still needs review when the role's contents change.

### 6.2. Custom Roles

Custom roles can express narrower tasks, but create maintenance responsibilities:

- Tracking new or modified permissions.
- Retaining enough auxiliary permissions for operational tasks to work.
- Managing revisions and impact reviews.
- Avoiding copying a broad role and merely renaming it.
- Testing both allowed and denied cases.

Do not solve missing-permission errors by repeatedly adding broad permissions without finding the root cause. The error may stem from scope, conditions, identity source, or a target-service authorization layer.

### 6.3. Read-Only Roles Are Not Inherently Harmless

Read permissions can expose sensitive data, configurations containing secrets, or metadata that maps out the system.

Distinguish:

- Reading administrative configuration.
- Reading data contents.
- Reading secret values.
- Using keys to decrypt or sign.
- Listing resources and identity details.

Never treat a role as low risk solely because it lacks write operations.

## 7. Indirect Privilege Escalation Paths

Privilege does not reside solely in role assignment permissions.

| Capability | Potential Impact Path | Limits to Evaluate |
|---|---|---|
| Modify custom role definition | Expands permissions for principals holding the role | Who can edit, who approves, and who is affected? |
| Modify trust or federation conditions | Lets a new source receive permissions | Which identity sources and attributes are trusted? |
| Create credentials for another identity | Access under that identity's permissions | Can credentials be created, downloaded, or used? |
| Use or impersonate workload identity | Act with workload permissions | Which identities can be used, in which tasks? |
| Attach identity to compute | Runs code on compute using a strong identity | Are attached identities and runnable code controlled? |
| Modify code or deployment config | Controls a workload holding strong permissions | Are review, build, and deploy chains protected? |
| Modify resource policies | Grants access to self or others | Are principals, scope, and conditions controlled? |
| Modify key or secret permissions | Opens path to data or other credentials | Are key management and key usage actually separated? |
| Modify audit system | Reduces detection and accountability | Is evidence protected in an independent scope? |

The table describes capabilities to analyze. A single permission alone may not complete an entire escalation path; additional permissions, resources, or conditions may be needed.

For instance, the ability to attach a workload identity only creates a significant impact path if the subject can also control the code or task using that identity. Look at the effective combination of permissions, rather than concluding from a single permission name.

### Separating Usage Rights from Identity Administration Rights

A workload needing to call an API does not mean it needs to modify its own role. A service operator does not inherently need to create credentials for the runtime identity.

If one principal can both replace workload code and pick any powerful identity for that workload, it can go far beyond "operating the application." This combination must be identified during separation-of-duties analysis.

## 8. Human Access: Identity Federation and JIT

### 8.1. Separate Sign-In from Privileged Access

Successful authentication only proves identity per the mechanism used. It does not prove the user needs production administrative rights.

A human workflow should clarify:

- Identity source and employment status.
- Accountable individual account.
- Routine daily permissions needed.
- Eligible permissions activatable on demand.
- Step-up authentication and risk-based approval.
- Activation scope, purpose, and duration.
- Termination or revocation conditions.

Federating sign-in from a centralized identity system helps manage lifecycle, but does not automatically make cloud roles compliant with least privilege.

### 8.2. Eligibility Is Not Active Access

Someone can be in the set permitted to request a role, yet receive effective permissions only upon valid activation.

~~~text
Eligible
    -> Request bound to task
    -> Check scope and conflicts
    -> Approve if policy requires
    -> Time-bound activation
    -> Execute, record evidence
    -> Terminate and verify
~~~

If access is already granted permanently through another path, a new activation mechanism does not remove that permanent grant. Before declaring JIT live, reconcile parallel assignments and grant paths.

### 8.3. Controlling Separation-of-Duties Conflicts

A requester should not be able to engineer eligibility to approve their own requests for tasks requiring independence.

Also examine who can:

- Modify approver group membership.
- Edit group-to-role mappings.
- Change activation policies.
- Create an alternative role.
- Modify trusted identity sources.

If the same person can perform these steps without control, displaying two roles—"requester" and "approver"—does not create real separation.

## 9. Workload Access and Short-Lived Credentials

Workloads typically do not have a human sitting to authenticate each run. Design proper machine identities instead of placing human admin accounts into applications.

### 9.1. One Identity per Appropriate Responsibility Boundary

You may need to separate identities by:

- Application or functional group.
- Test and production environments.
- Runtime, deployment, and migration.
- Trusted build/run sources vs. sources processing untrusted code.
- Organizational domain or owning unit.

It is unnecessary to create an identity for every tiny process. The goal is limiting blast radius and managing owner, permissions, and lifecycle.

A single identity shared across all applications means revoking one compromised workload can break the whole system. It also hampers identifying the source of an operation if evidence does not distinguish individual workloads.

### 9.2. Workload Identity Federation

If the environment supports workload identity federation, workloads can use proofs from a trusted source to receive appropriate credentials.

Policies must properly verify:

- The proof issuer.
- The intended audience of the proof.
- The permitted workload identifier or subject.
- Context conditions supported and protected by the platform.
- Permitted role and scope.
- Duration and how the session binds to the workload source.

Never treat a field in a request self-declared by the workload as a verified attribute. Even attributes inside signed tokens must be understood accurately: who controls the source creating that attribute, and does it sufficiently distinguish authorized sources?

For example, a production environment name offers no protection if anyone creating a job can set that same name and obtain the same credentials.

### 9.3. Short-Lived Credentials Do Not Replace Narrow Permissions

A credential living only a few minutes can still create longer-lived access if it is allowed to modify IAM, create new keys, or change trusts.

Conversely, narrow permissions with leaked long-lived credentials can be used continuously for a long time.

Manage all of the following:

1. Which human or workload receives the credential.
2. Which permissions and scope the credential holds.
3. How long the credential can be used.
4. Through which paths new credentials can be obtained.
5. Which artifacts created can persist after the credential expires.

### 9.4. Role of a Vault

A vault can assist with storing, issuing, rotating, and controlling credentials when the architecture requires centrally managed secrets.

However, storing a credential in a vault does not automatically narrow its cloud role. If the credential holds broad admin rights, the human or workload retrieving it still gains that blast radius.

When suitable workload identity mechanisms exist, evaluate reducing long-lived secrets. When stored credentials are still required, enforce ownership, access controls, rotation, revocation, and reconciliation against cloud usage.

Never write credentials into logs, public config files, build caches, or artifacts. Log masking is only a supporting layer, not proof that secrets were not transmitted elsewhere.

## 10. Cross-Scope and Cross-Identity-Domain Permissions

In multi-account, multi-project, multi-subscription, or multi-domain organizations, users can receive permissions in another scope via trust relationships or cross-domain assignments.

Do not assume signing in at one place can only affect resources there.

### Questions to Answer

- Which principals does the source domain authenticate?
- Which principals or attributes from the source domain does the target domain trust?
- Which groups or mappings turn identity into permissions?
- Who can modify trust settings on each side?
- What scope actually applies at the target?
- Can evidence correlate the target session back to the source subject?
- When revoked at the source, how do permissions and sessions at the target change?

An overly broad trust configuration can make all users or workloads in the source domain eligible for access, when the actual need is for only a small group.

### Assumption Chains

A principal may traverse multiple delegation or identity-assumption steps if the platform supports it:

~~~text
User
  -> Intermediate operational privilege
  -> Deployment identity
  -> Action on production resource
~~~

Analyze both the path and chaining potential. Never assume durations, source-identifying attributes, or protective conditions automatically persist across every step.

Nor should you use a caller-supplied session name as the sole proof of the executor. Verifiable source identifiers and correlation records are required.

## 11. Inventory Record for a Cloud IAM Role

A useful inventory must describe both business meaning and technical configuration.

| Group | Content to Manage |
|---|---|
| Identification | Role, version or revision, platform, and administrative domain |
| Purpose | Tasks the role serves, justification for privilege |
| Owner | Accountable team and change decision-maker |
| Permissions | Actions, resources, constraints, and dependencies |
| Grant sources | Principals, groups, trusts, delegations, and federation |
| Scope | Environments, organizational units, and resource sets |
| Lifecycle | Permanent assignment vs. activation, duration, and closure criteria |
| Conflicts | Permission combinations enabling self-grant or self-approval |
| Evidence | Audit sources, request IDs, and review history |
| Exceptions | Permissions broader than needed, justification, deadline, and remediation plan |

The template below is only an illustrative governance record. It is not an IAM configuration imported directly into a cloud.

~~~yaml
role_governance_record:
  role_reference: example-orders-operations
  definition_revision: revision-4
  platform_reference: "<platform to map>"
  administrative_domain: "<management domain>"
  accountable_owner: team-orders
  purpose: update-approved-service-configuration

  scope:
    application: orders
    environment: production
    resource_set_reference: "<approved resource set>"

  intended_capabilities:
    - read-service-status
    - update-approved-operational-configuration

  excluded_capabilities:
    - manage-iam-policy
    - change-identity-trust
    - create-long-lived-credentials
    - change-runtime-identity
    - read-secret-values
    - disable-audit

  human_access:
    eligible_group_reference: "<eligible requester group>"
    activation_required: true
    independent_approval: true
    request_reference_required: true
    end_time_required: true

  workload_access:
    separate_identity_required: true
    trusted_source_reference: "<verified workload source>"

  revocation:
    new_credential_issuance: "<mechanism blocking new issuance>"
    existing_sessions: "<handling mechanism per platform>"
    verification_plan_reference: VERIFY-EX-017

  evidence:
    review_reference: REVIEW-EX-017
    audit_destination_reference: "<evidence protection destination>"
~~~

Excluded items in the record are not a deny policy enforced by the system. Translate them into real platform configurations and verify indirect paths that could bypass intent.

For example, "no direct secret reading" is insufficient if the role can simultaneously modify code of a workload permitted to read secrets.

## 12. Task-Based Access Provisioning Workflow

### Step 1: Clarify the Need

Requests must state the application, resource, action, environment, and time window. Reject requests based solely on job titles such as "team lead needs administrator."

### Step 2: Select or Design the Role

Compare existing roles against the need. If a broader role must be used, identify the delta and appropriate controls.

Do not add IAM management permissions merely because a current deployment operation both creates infrastructure and grants permissions. You may need to split tasks and execution identities.

### Step 3: Check Principal and Grant Paths

Verify the right principal, groups, federated sources, and assumption conditions. Check whether the principal already holds broad permissions via another path.

### Step 4: Approve and Activate

Approval must bind to the role, scope, subject, purpose, and duration. If scope or role changes after approval, re-evaluate per policy rather than reusing a generic approval code.

### Step 5: Execute and Record Evidence

Correlate requester, assumed session, issued credentials, and target actions. Record successes, failures, and denials relevant for investigation.

### Step 6: Terminate and Verify

Clean up assignments, activations, new credential issuance capabilities, old sessions, and artifacts that could leave residual access. Base conclusions on effective permissions rather than form status alone.

## 13. Revoking Roles, Sessions, and Credentials

### 13.1. Multiple Lifecycle Clocks Exist

The following timestamps do not necessarily align:

- Time eligibility is removed.
- Time JIT activation ends.
- Time new credential issuance stops.
- Time issued credentials expire.
- Time the target service recognizes the new policy.
- Time application sessions or background tasks finish.

The architecture must define each timestamp and acceptable limit. Never conclude revocation is instantaneous merely because an assignment vanished from the UI.

### 13.2. Objects to Reconcile

| Object | Post-Revocation Check |
|---|---|
| Direct role assignment | Removed from the right principal at the right scope? |
| Groups and parent scopes | Do equivalent grant paths remain? |
| Trusts and delegations | Is re-assuming a strong identity still possible? |
| New credential issuance | Can the revoked source still obtain credentials? |
| Old credentials and sessions | How and within what timeframe does the target handle them? |
| Created roles or accounts | Was residual access created during the granted window? |
| Workloads and background tasks | Are submitted actions or code still running under another identity? |
| Resource-level permissions | Are direct grants independent of the removed role present? |

Some systems re-evaluate policies per request; some mechanisms keep permission info in tokens or caches with different characteristics. Verify against the actual platform and access path.

Do not delete all credentials across the entire organization when only one role is revoked. Scope targets based on incident blast radius and system revocation capabilities.

### 13.3. Revocation Verification Plan

In an authorized environment, prepare test identities and low-impact admin actions. Then verify:

1. Requests for new access or credentials are denied.
2. Pre-revocation sessions behave as designed.
3. Actions via API and CLI encounter the same boundaries.
4. Group, parent-scope, and delegation permissions do not create unintended alternative paths.
5. Valid non-privileged permissions still work if policy requires.
6. Audits capture the events needed for reconciliation.

If delays exist, record start, observation, and completion timestamps. Never state a single blanket guarantee for all cloud services.

## 14. Audit: From Source Subject to Resource Action

A token-issuance event does not prove the token was used, and a resource operation event may not reveal the real human behind an intermediate identity.

Evidence should connect:

~~~text
Source subject
  -> Request and approval
  -> Role assignment or activation
  -> Identity or credential acquisition
  -> Action on target resource
  -> Outcome and access termination
~~~

Useful fields include:

- Identifiers of source principal and execution principal.
- Reconcilable role, scope, and session identifiers.
- Request ID, activation ID, and correlation ID.
- Action, resource, and outcome.
- Timestamps with timezone or unified time standard.
- Verified workload or identity source.
- Policy revisions or snapshots needed to understand decisions.
- Change events for roles, trusts, groups, and audit policies.

Logging capabilities can differ between management operations and data operations. Identify which event types are actually collected in the current architecture rather than assuming all are present.

Never log tokens, private keys, passwords, or full secret values in pursuit of "complete evidence."

### Protecting Evidence

If a resource administrator can delete or alter logs in the same scope, an appropriately protected independent collection destination is needed.

Examine permissions to:

- Modify collection settings.
- Change log export destinations.
- Delete stored data.
- Modify retention policies.
- Change protection keys or evidence read access.

A role that "cannot delete logs" can still cause missing evidence if it changes the export destination or disables collection sources.

### Signals Requiring Investigation

- Adding sensitive permissions to a broadly assigned role.
- Opening trust to new principals or identity sources.
- Creating credentials for a high-privilege identity.
- Using a role outside the scope or timeframe tied to a request.
- Modifying a workload and then performing sensitive actions with the workload identity.
- Altering audit policies near privileged access usage.
- Target operations that cannot be correlated back to a source subject.

Evaluate these signals with context. Legitimate changes can produce the same events; the goal is sufficient evidence to tell them apart.

## 15. Real-World Scenario: Operating Orders in the Cloud

### Context

A team manages Orders in staging and production. Initially, all engineers in the Operations group are assigned a broad admin role from a parent scope.

The team wants to switch to temporary operational access for production. An engineer needs to update an approved operational configuration and view post-change status.

### Issues to Detect

If you only add a new JIT role while keeping the parent-scope admin role, effective production access remains permanent.

If users can edit the JIT role definition, they can expand their own permissions before activating.

If the operational role can change runtime identity or modify application code, its impact path exceeds the configuration task.

If a user is removed from the source group yet retains an active session or direct target assignment, revocation may be incomplete.

### Illustrative Design

The team inventories permission sources first. They separate routine staging access from production access and remediate broad admin assignments per an approved plan.

The production operational role contains only actions genuinely needed for the Orders resource set, within platform limits. The role cannot manage IAM, trusts, runtime identities, or audit settings.

Eligible users must submit a task-bound request. Access is activated with a time limit; the source principal is linked to the execution session and target actions.

Role definition and activation policy governance are controlled by a separate workflow. The team prepares a break-glass procedure for situations where the normal flow is unavailable.

### Test Matrix

| Check | Expected Result |
|---|---|
| Read Orders status in permitted scope | Succeeds if role allows |
| Modify config before activation | Denied |
| Modify config in right scope after activation | Succeeds |
| Modify Payments resources | Denied |
| Expand role definition | Denied |
| Modify trust conditions | Denied |
| Change runtime identity | Denied |
| Create credentials for stronger identity | Denied |
| Call operation past expiry via new grant path | Denied |
| Use old session after revocation | Outcome matches designed mechanism and is logged |
| Trace target operation | Correlates to source human and request |

Passing cases prove the task can be done. Denied cases prove the boundaries the organization claims.

If the role still has broad access due to another assignment, testing must uncover and remediate that source—not merely tweak the new role until the UI displays the right name.

## 16. Emergency Access and Recovering Administration

Privilege management must account for outages of the identity system, PAM, or normal approval flows.

An emergency path requires:

- Clear purpose and activation conditions.
- Dedicated identity or identification mechanism.
- Appropriate credential protection.
- Scope and duration tailored to the scenario.
- Mechanisms to record and detect usage.
- Post-use review, rotation, or revocation.
- Controlled testing to confirm usability when needed.

Do not disable all recovery paths before verifying alternatives. At the same time, prevent emergency accounts from becoming routine sign-in shortcuts to bypass JIT.

After an event, reconcile modified roles, trusts, credentials, workloads, and policies. Ending an emergency session does not automatically revert prior configurations.

## 17. Common Mistakes

### Trusting Role Names Instead of Actual Permissions

A role named "Operator" may still contain identity-management actions. Inspect the definition and actual impact paths.

### Inventorying Only Directly Assigned Roles

Groups, parent scopes, resource policies, and delegation mechanisms can preserve access after a direct assignment is deleted.

### Treating Tight Trust as Least Privilege

Trust determines who can assume access. Permissions and scope determine what they can do. Both sides must be designed.

### Using Human Accounts for Workloads

Human and workload identities have different lifecycles, evidence sources, and authentication mechanisms. Sharing them hinders revocation and accountability.

### Granting IAM Permissions to Fix Every Access Error

Errors may come from scope, conditions, or service permission layers. Granting broad admin rights masks root causes and adds escalation paths.

### Adding JIT Without Removing Standing Paths

Users can still take another assignment path. JIT must be verified across total effective access.

### Treating Credential Expiry as Handling All Consequences

Credentials may have created roles, accounts, keys, or code changes. Reconcile remaining artifacts and modifications.

### Confusing Key Management with Decryption Capability

Management rights and usage rights on keys may be modeled separately. Inspect real policies, including who can edit policies to grant themselves more access.

### Relying Solely on Policy Simulation

Analysis or simulation helps, yet may not cover every authorization layer and runtime condition. Combine with authorized testing and target-side observation.

## 18. Practice Exercise

Design Cloud IAM roles for two applications, Orders and Payments, each with staging and production.

Requirements:

- Developers can read status in both environments of the application they own.
- Operations can modify a specific configuration set in staging.
- Production requires task-activated access.
- Runtime workloads and deployment workloads use separate identities.
- Auditors can read required evidence.
- A source identity compromise must have a revocation plan across target scopes.

Deliverables:

1. Catalog of human principals, groups, and workloads.
2. Action matrix by application, environment, and scope.
3. Analysis of at least two permission combinations enabling indirect escalation.
4. Role records and grant sources, distinguishing definition from assignment.
5. JIT flow with approvers, duration, and closure criteria.
6. Workload credential issuance model and trusted attributes.
7. Test table covering allowed, denied, cross-scope, and post-revocation cases.
8. Evidence chain from source subject to resource action.
9. Break-glass plan and post-use reconciliation.

Practice only on authorized environments and identities. Denial test cases should use low-impact operations; do not access or alter production data to prove a broad permission.

A passing design must state where each constraint is enforced. If the cloud does not support a condition, document the unenforced portion and compensating measures rather than presenting a governance record as a running policy.

## 19. Self-Check Questions

**Is a Cloud IAM role always an assumable session identity?**

No. The term role may denote only a permission set or participate in an identity-assumption model, depending on the platform. Map to the actual mechanism.

**Why is editing a custom role a privileged change?**

Because it can expand the capabilities of existing principals holding that role without creating new assignments for each principal.

**Can effective access be concluded solely from a direct assignment?**

No. You must consider groups, scope inheritance, resource policies, delegation, session conditions, and related authorization layers.

**Do trust policies and permissions answer the same question?**

No. One determines who may use or assume access and under what conditions; the other determines which actions and resources can be affected.

**Is a role without secret-reading rights guaranteed unable to access secrets?**

No. Evaluate capabilities to modify workloads, assume other identities, or alter policies to build indirect access paths.

**Do short-lived credentials eliminate role lifecycle management?**

No. Subjects can keep obtaining new credentials or create persistent access if issuance mechanisms and permissions still allow it.

**Does removing a user from a source group immediately invalidate all cloud sessions?**

Do not assume so. Check federation models, assignment state, tokens, sessions, and platform-specific delays.

**What must audits retain to attribute actions through an intermediate identity?**

Verified source identifiers and an event chain linking request, activation, access acquisition, and resource action—not just a caller-supplied session name.
