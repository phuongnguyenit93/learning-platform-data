# Cloud organization administrator

## 1. Organization-Level Administration Is a Privilege with Broad Impact

A cloud organization administrator is a human or automated identity entrusted with administering part or all of an organizational structure on a cloud platform. Duties may include managing the resource hierarchy, setting global policies, delegating administrative rights, or configuring service integrations at large scale.

This is a functional label. There is no single "organization administrator" role across all providers with an identical set of permissions.

The sensitive nature of this privilege is that **a change at the administrative layer can affect many underlying environments**, even when the operator never signs into a server or reads application data directly.

For example:

- Changing a group granted permissions at a high level can expand access down into multiple units.
- Moving a resource unit can alter which policies are inherited.
- Changing identity federation configuration can allow a new source to request administrative permissions.
- Granting permissions to an automated identity can create a long-lived access path after the administrative session has ended.
- Changing log collection settings can reduce the security team's visibility.

In PAM, it is necessary to control not only login credentials, but also **the ability to change how the entire system grants and enforces permissions**.

### Learning Objectives

After this lesson, the learner can:

1. Identify the actual scope of an organization-level administrative function.
2. Distinguish identity administration, resource administration, policy administration, and data access.
3. Design permission delegation following least privilege, JIT, JEA, and separation of duties.
4. Execute organization-level changes with clear scope, evidence, and recovery paths.
5. Verify access termination, detect newly created permissions, and handle incidents appropriately.

## 2. Identifying Exactly Which Object Is Being Administered

### 2.1. Scope Must Have a Stable Identifier

A display name such as "Production Organization" is not enough to identify the target of an operation. Two environments can share the same name, or one account can access multiple tenants and organizations.

Every access request must bind to a stable identifier of the actual object:

| Object | Question to Answer |
|---|---|
| Organization or tenant | Which administrative domain is being operated on? |
| Account, subscription, or project | Which resource unit is in scope? |
| OU, management group, or folder | Which governance branch does the object belong to? |
| Principal | Which human or workload holds the permission? |
| Role or permission set | Which actions are granted? |
| Policy | Which policy will be modified, and at which attachment point? |
| Identity provider | Which source can authenticate or issue identities? |
| Integrated service | What can the integration do, and in which units? |

The object names in the table are not exact 1:1 mappings across platforms. In practice, you must use the resource model of the specific provider in use.

### 2.2. Distinguish Assigned Responsibility from Technical Permissions

Someone holding the job title "cloud organization administrator" in a company may only be assigned to:

- View structure and produce reports.
- Manage a test environment branch.
- Propose policies without permission to apply them.
- Administer IAM without modifying organization-wide security policies.
- Execute organization-level changes per approved activation.

Do not turn a job title into a technical role with permanent all-encompassing permissions. Derive permissions, scope, and execution conditions from the specific task.

### 2.3. Different Types of "Root" Are Not the Same

The term root can refer to a special account, the root node of an organization tree, or the highest-level permission assignment scope.

A root node in a resource tree is not a user. Having permission to administer an organization is not synonymous with holding the root account's credentials.

Confusing these concepts easily leads to false conclusions such as:

- Anyone who administers the hierarchy automatically holds all data permissions.
- Having a policy at the root guarantees every account is restricted identically.
- Only the root account is a privilege worth controlling.
- An emergency mechanism can bypass every deny policy.

Identify the exact object and permission evaluation mechanism rather than inferring from names.

## 3. Three Platform Models to Distinguish

### 3.1. AWS Organizations

AWS distinguishes the management account from member accounts. The management account should only serve tasks that require that scope; AWS recommends restricting access, avoiding normal workloads there, and delegating administration outward where services support it. [AWS — Best practices for the management account](https://docs.aws.amazon.com/organizations/latest/userguide/orgs_best-practices_mgmt-acct.html).

A service control policy, or SCP, limits permissions rather than granting them. SCPs do not restrict users and roles in the management account. Therefore, attaching an SCP at the organization root does not mean the management account is protected by the same mechanism. You must examine both applicability scope and SCP exceptions. [AWS — Service control policies](https://docs.aws.amazon.com/organizations/latest/userguide/orgs_manage_policies_scps.html).

In a PAM inventory, distinguish Organizations operations, IAM permissions within each account, and cross-account access paths. Do not lump them under a single "AWS admin" label.

### 3.2. Microsoft Entra ID and Azure

Microsoft Entra ID administration and Azure resource administration are two separate authorization systems. A Global Administrator has a mechanism to elevate access to receive User Access Administrator at the root scope `/`, enabling management of role assignments across the tenant's subscriptions and management groups. [Microsoft Learn — Elevate access](https://learn.microsoft.com/en-us/azure/role-based-access-control/elevate-access-global-admin).

Microsoft notes that deactivating Global Administrator via PIM does not automatically reset this elevated access state. Therefore, the termination process must separately remove the elevated assignment at the root scope. [Microsoft Learn — Remove elevated access](https://learn.microsoft.com/en-us/azure/role-based-access-control/elevate-access-global-admin).

The governance lesson is to inventory permission domains and the bridges between them, rather than assuming expiring one role erases all privileges created from it.

### 3.3. Google Cloud

Google Cloud has organization resources, folders, and projects. Organization Administrator is a specific IAM role; Organization Policy Administrator is a separate role for managing configuration constraints via Organization Policy. Do not infer that every organization administrator holds both permission sets. [Google Cloud — Access control for organization resources](https://docs.cloud.google.com/resource-manager/docs/access-control-org).

Google also distinguishes a Google Workspace or Cloud Identity super administrator account from assigning the Organization Administrator role to cloud administration users or groups. [Google Cloud — Set up an organization resource](https://docs.cloud.google.com/resource-manager/docs/creating-managing-organization).

During review, inspect actual granted roles, assignment scopes, and related identity administration paths. Internal group names do not replace verifying those permissions.

### 3.4. What Is Shared and What Cannot Be Unified

What is shared is that high-level privileges can alter how many resources are governed. What differs lies in hierarchy models, identity systems, policy types, exceptions, and grant mechanisms.

Do not write a single IAM evaluation formula and apply it across all three platforms. Verify allow, deny, inheritance, conditions, and service identities separately on the real system.

## 4. Separating Privilege Domains

### 4.1. Structure Administration

This permission group involves creating administrative units, changing parent–child relationships, moving units, or managing resource lifecycles.

A structural change does not only have organizational impact. It can change inherited policies, visibility, or the scope of administrative tools.

### 4.2. IAM Administration

This permission group involves assigning roles, modifying permission policies, managing groups, or changing how a principal can request permissions.

Someone with broad permission-granting rights might not currently have data read permissions, yet still has the ability to create a path to obtain them. PAM must record this indirect path.

### 4.3. Guardrail Administration

Guardrail is a general term for governance constraints or requirements. Each platform implements them with different policy types.

Permission to modify guardrails can:

- Expand the actions underlying identities can perform.
- Disrupt running workflows.
- Permit non-compliant resource configurations.
- Remove a control layer that operations teams rely on.

A guardrail allowing an action does not necessarily grant permission to perform that action. Nor can you assume every guardrail applies to every principal.

### 4.4. Source Identity Administration

Administering identity providers, federation, synced groups, or recovery accounts can create a path to cloud privileges.

For example, if a group is assigned organization permissions, anyone able to add members to that group can influence effective access. Reviewing only cloud roles while ignoring group membership managers leaves a major blind spot.

### 4.5. Logging and Integration Administration

Permissions to configure log collection, storage destinations, retention, protection locks, or integrated services can impact detection and investigation capabilities.

Distinguish permission to configure log sources from permission to delete stored records. Separating these two permissions is useful, though it must be verified against the specific architecture.

### 4.6. Data Permissions

Reading databases, downloading objects, or decrypting content is a distinct privilege domain.

Do not assume organization-level administration automatically grants all data permissions. However, assess whether that administrative privilege can be used to grant data permissions, alter workload identities, or modify access configurations.

| Domain | Example Task | Primary Risk |
|---|---|---|
| Structure | Moving a resource unit | Alters inherited policies |
| IAM | Assigning a role to a principal | Creates new privilege paths |
| Guardrail | Modifying configuration constraints | Expands scope or disrupts operations |
| Source identity | Modifying federation or groups | Introduces new identities into the trust domain |
| Logging | Changing log collection paths | Reduces evidence and visibility |
| Data | Reading or decrypting content | Direct impact on sensitive data |

## 5. Determining Blast Radius Before Granting Access

Blast radius is the scope that can be impacted if permissions are misused or credentials are compromised.

Do not assess solely by permission count. One high-level policy modification permission can matter far more than dozens of read-status permissions in a test project.

### 5.1. Dimensions to Analyze

- How many branches and resource units are affected?
- Are production, sensitive data, or recovery systems in scope?
- Can the holder grant additional permissions to themselves or other principals?
- Can trusted identity sources be changed?
- Can auditing be disabled or redirected?
- Can resources be moved to a scope with different controls?
- Can workloads be created that execute under a stronger identity?
- Which changes persist after the session ends?

### 5.2. Indirect Privileges Are Part of the Scope

```mermaid
flowchart TD
    A["Organization-level admin identity"] --> I["Modify permission relationships"]
    A --> H["Alter governance hierarchy"]
    A --> G["Modify guardrails"]
    I --> P["Production"]
    I --> S["Security services"]
    H --> P
    H --> D["Development environment"]
    G --> P
    G --> D
```

The diagram illustrates impact paths to assess, not an assertion that a specific role on every platform holds all of these capabilities.

### 5.3. Bypass Paths via Automation

Someone without direct organization permissions may be able to modify code or pipeline configurations that use a privileged identity.

Therefore, the access inventory must also cover:

- Who can modify policy repositories.
- Who can alter deployment workflows.
- Who can change pipeline configuration variables or identity bindings.
- Who approves pipeline runs.
- Who can modify the JIT granting mechanism.
- Who can access credentials of automated systems.

PAM must cover both the granting system and the consuming system, not just the cloud sign-in screen.

## 6. Inventorying Before Applying Controls

A useful inventory must reflect actual permissions and the paths to obtain them.

```yaml
privileged_access_reference: ORG-ACCESS-DEMO-01

target:
  provider_reference: cloud-provider-demo
  organization_reference: organization-demo-main
  scope_reference: hierarchy-root-demo

principal:
  stable_reference: principal-demo-platform-admin
  principal_type: human
  identity_source_reference: workforce-idp-demo

access:
  function: hierarchy-governance
  assignment_mode: eligible
  role_reference: organization-role-demo
  inherited_from_reference: null

ownership:
  business_owner_reference: cloud-governance
  technical_owner_reference: platform-security
  review_record_reference: REVIEW-DEMO-204

risk:
  production_in_scope: true
  can_change_access_policy: true
  can_modify_identity_trust: false
  persistent_changes_possible: true
```

This is an illustrative schema for internal inventory, not a cloud provider configuration.

Distinguish:

- **Eligible**: able to request or activate permission under conditions.
- **Active**: permission is currently activated or assigned.
- **Standing**: permission exists permanently.
- **Effective**: actual ability to perform an action after evaluating relevant enforcement mechanisms.

These labels must map to real data. Someone listed as "eligible" in an internal spreadsheet may still hold a permanent role through another unmanaged group.

### 6.1. Easily Overlooked Cases

- Permissions inherited from higher levels.
- Nested groups or groups synced from another system.
- External accounts granted permissions.
- Service principals, service accounts, or federated workloads.
- Principals that were renamed while keeping the same identifier.
- Custom roles with permissions nearly equivalent to admin roles.
- Legacy credentials of a decommissioned provisioning system.
- Permissions to create or modify principals that can access the organization.

When data is missing, flag the gap. Never record "no access" just because an inventory tool failed to see that grant path.

## 7. Designing Task-Based Least Privilege

### 7.1. Start from the Smallest Task

Instead of requesting "administer the whole organization," state the task:

> Move an identified test unit from the Sandbox branch to the Staging branch, after verifying inherited policies at the destination.

From there, determine the required read, change, and verification actions. Permissions granted at a smaller scope should be preferred whenever platform mechanisms support it.

Not every permission can be scoped down to the same resource type. If an API only supports a broad scope, document that limitation and add appropriate compensating controls instead of falsely describing it as technically constrained.

### 7.2. Split Roles by Responsibility

An organizational model might divide responsibilities as follows:

| Functional Role | Primary Work | Boundaries to Maintain |
|---|---|---|
| Hierarchy viewer | Inventory and analysis | Cannot modify hierarchy or policies |
| Policy proposer | Draft changes | Cannot self-approve and apply |
| Change executor | Apply approved change | Cannot expand content on their own |
| Identity administrator | Manage identity sources and lifecycle | Not granted all cloud permissions by default |
| Monitor / auditor | Track events, verify results | Cannot delete evidence |
| Emergency responder | Recover per runbook | Activated only under defined conditions |

This is an assignment of responsibilities. For genuine separation of duties, technical permissions and upstream systems must prevent one person from easily bypassing boundaries.

### 7.3. Avoid Self-Approval via Another Path

Someone may be blocked from clicking approve themselves, yet still be able to edit the approver list or broker configuration.

In that case, "requester differs from approver" is insufficient. Evaluate who administers:

- The eligible requester group.
- The approver group.
- The granting policy.
- The execution identity.
- Evidence storage and alert settings.

Not every organization needs the same level of separation of duties. Control rigor should match the impact scope of the change.

## 8. JIT and JEA at the Organization Level

JIT limits when permissions are active. JEA limits what tasks can be performed. Both requirements must be designed separately.

A 15-minute session with permission to alter every policy still has a huge action scope. Conversely, a workflow restricted to changing a single setting but runnable indefinitely by a forgotten principal still carries lifecycle risk.

### 8.1. Access Request Contents

```yaml
request_reference: CHANGE-DEMO-731

requester_reference: principal-demo-huy
target_organization_reference: organization-demo-main

task:
  operation_reference: move-test-resource-unit
  resource_reference: resource-unit-demo-test
  source_parent_reference: sandbox-demo
  destination_parent_reference: staging-demo
  expected_state_reference: APPROVED-PLAN-DEMO-19

requested_capability_reference: hierarchy-maintenance
reason: align-test-unit-with-approved-governance

window:
  not_before: "2030-03-12T02:00:00Z"
  expires_at: "2030-03-12T02:20:00Z"

approval:
  change_owner_reference: platform-lead
  security_reviewer_reference: security-reviewer

verification:
  expected_policy_reference: DESTINATION-BASELINE-DEMO-08
  recovery_plan_reference: RECOVERY-DEMO-12
```

Operation and capability names are illustrative internal descriptions. They are not real permission names from AWS, Azure, or Google Cloud.

### 8.2. Pre-Activation Checks

Verify:

1. The requester is an active identity and an eligible subject.
2. The target organization and resource match the approved change.
3. Scope and duration do not exceed the approved content.
4. Appropriate step-up authentication requirements have been satisfied.
5. Separation of duties is not violated.
6. Auditing and alerting for this operation type are active.
7. An appropriate recovery path remains usable.
8. No concurrent changes have made the approved baseline stale.

Do not treat merely having a change ID as sufficient. Approval must bind to the exact change content and executor.

### 8.3. Choosing How to Enforce JEA

You can use narrow roles, platform-supported conditions, or controlled workflows that execute only the approved change.

If the API does not allow restricting the exact resource or change type, a workflow can enforce organizational constraints. However, you must control who can invoke the API directly using the execution identity.

A pipeline that validates inputs yet allows the requester to extract privileged credentials and call APIs outside the pipeline will not preserve the intended boundaries.

## 9. Organization-Level Change Workflow

```mermaid
flowchart LR
    A["Identify target and baseline"] --> B["Analyze blast radius"]
    B --> C["Approve change plan"]
    C --> D["Activate time-bound access"]
    D --> E["Apply approved change"]
    E --> F["Read back actual state"]
    F --> G["Verify impact and access paths"]
    G --> H["Terminate access and review spawned permissions"]
```

### 9.1. Capture a Comparable Baseline

Before making edits, capture the current state:

- Identifiers and parent–child relationships.
- Current policies or bindings.
- Objects affected by inheritance.
- Version, revision, or concurrency control details if supported by the API.
- Active approved exceptions.
- Workflows that could be affected.
- Owners and incident contacts.

The baseline does not need to contain credentials or copies of business data. Collect only what is needed for decision-making and recovery.

### 9.2. Analyze Post-Change State

For structural changes, evaluate policies at both source and destination. Do not merely check whether the API permits the move.

For policies, understand who is affected by added, removed, or modified conditions. A shorter policy does not necessarily have a smaller scope.

For IAM, evaluate indirect privileges such as credential creation, trust modification, or managing identities that can assume roles.

### 9.3. Test in a Narrow Scope When Appropriate

You can test in a representative environment, use policy simulation if supported by tooling, or roll out in phases.

Simulation results are supporting evidence, not a replacement for all runtime verification. Tools may not fully model every condition, service, or access path in active use.

Never equate "API update succeeded" with "the change is correct for security and the business."

### 9.4. Apply with Concurrency Controls

If the API supports revisions, ETags, or similar mechanisms, use them to avoid overwriting another change that appeared after approval.

If baseline drift is detected, re-compare. Never silently overwrite the entire current policy with an old snapshot.

For automated workflows, constrain target parameters and content to the approved version. Changing resources or scope between approval and execution must trigger re-evaluation.

### 9.5. Read Back from an Authoritative Source

After applying, check:

- Which objects actually changed.
- Whether current configuration matches the approved change.
- Whether effective policies match expectations.
- Whether required access paths still work.
- Whether paths intended to be blocked are actually blocked.
- Whether logs record the right actor, target, and outcome.

Some changes require propagation time. Record the wait window and observed results rather than assuming everywhere is synchronized immediately.

## 10. Scenario: Moving a Resource Unit

A test unit containing integration workloads currently sits in the Sandbox branch. The operations team wants to move it to the Staging branch to use release-preparation workflows.

### 10.1. Pre-Move Analysis

Identify relevant differences, such as:

- Roles or policies inherited from both branches.
- Constraints on services, locations, or resource configurations.
- Deployment pipeline permissions.
- Whether monitoring and inventory configurations depend on tree placement.
- Which security integrations might change scope.
- Conditions for reverting the unit or restoring configuration.

These are analytical questions, not a claim that every platform alters all of these items upon a move.

### 10.2. An Insufficient Assumption

> "Both branches belong to the same organization, so access permissions will not change."

Being in the same organization does not prove the same effective policy applies. The destination branch may have different inherited roles or constraints.

Compare the effective state of the workload and relevant principals rather than comparing only the organization name.

### 10.3. Outcomes to Prove

After moving, evidence may be needed that:

- The unit is under the approved parent.
- Legitimate pipelines can still deploy within required scope.
- Unauthorized principals did not gain unexpected new permissions.
- Restricted actions remain blocked.
- Telemetry from the unit is still being collected.
- No temporary permissions from the operation remain behind.

If an error occurs, moving the unit back to its old location may not undo all other changes that occurred in the interim. Read back state and remediate by configuration type.

## 11. Audit Evidence Must Cover the Control Plane

Recording a browser session can add context, but does not fully cover CLI calls, APIs, or automated pipelines.

Evidence should correlate:

1. Request and approval content.
2. Principal activated or issued credentials.
3. Session, execution run, or applicable delegation chain.
4. API modifying the organization object.
5. Before and after state.
6. Verification results.
7. Access termination and handling of spawned permissions.

### 11.1. Illustrative Event Record

```yaml
event_reference: EVENT-DEMO-904
event_type: organization-governance-change

actor:
  original_principal_reference: principal-demo-huy
  effective_principal_reference: privileged-session-demo
  identity_source_reference: workforce-idp-demo

target:
  organization_reference: organization-demo-main
  resource_reference: resource-unit-demo-test
  operation_reference: move-test-resource-unit

authorization:
  activation_reference: ACTIVATION-DEMO-44
  change_reference: CHANGE-DEMO-731
  approval_reference: APPROVAL-DEMO-55

state:
  before_reference: BASELINE-DEMO-61
  after_reference: READBACK-DEMO-62

result:
  api_outcome: success
  verification_state: pending

correlation:
  request_reference: REQUEST-DEMO-901
  workflow_run_reference: RUN-DEMO-316
```

`api_outcome: success` and `verification_state: pending` coexisting makes sense. The API accepted the change, while the operator has not yet finished verifying its consequences.

### 11.2. Preserve Both Original and Effective Identities

When using federation, temporary roles, or impersonation, events may contain a session identity instead of an individual's name.

Know how to trace back to the original principal using authoritative platform fields. Do not assume a caller-chosen session name is always reliable proof of the human behind it.

If the correlation chain is missing, document the limitation. Never fill in an actor by guessing and treat it as primary data.

### 11.3. Protect the Evidence

Someone granted permission to modify the organization should not easily modify or delete all of their own evidence.

You can separate permissions over log sources, log destinations, and data protection mechanisms according to the chosen architecture. Verify which permissions can still change retention, keys, destinations, or collection pipelines.

Do not call a log store immutable just because normal operators lack delete rights. Understand the exact mechanisms and administrative boundaries of that store.

## 12. Ending JIT and Persistent Permissions

### 12.1. Multiple Layers to Terminate

| Layer | Verification Question |
|---|---|
| Eligibility to request access | Can the user re-activate? |
| Active role | Have the assignment or activation expired? |
| Tokens or sessions | Are issued credentials still accepted by the target? |
| Running jobs | Can they keep calling APIs after the window ends? |
| Newly created roles | Were any permanent permissions granted during the session? |
| Policies or structure | Do changes persist and match approval? |
| New identities | Are there new principals, trusts, or credentials to review? |

Expiring an activation only handles the layers that mechanism actually manages.

### 12.2. Created Permissions Can Outlive the Access That Created Them

An administrator granted 20 minutes of access can create a permanent assignment at minute 5. The new assignment may not disappear automatically when the 20 minutes end.

The same can occur with trusts, credentials, or integrations created during the session, depending on the platform and granted permissions.

Therefore, post-check plans must compare spawned changes against approved content. Do not only check that the original principal lost the role.

### 12.3. Verify at the Target

After closure, test appropriate access paths to confirm actual enforcement:

- New sessions cannot be requested outside allowed conditions.
- Old credentials are blocked according to the designed mechanism and timing.
- Elevated privileges no longer exist unless approved to persist.
- Jobs or pipelines obey lifecycle contracts.
- No temporary assignments remain outside the approved catalog.

Revocation can be affected by caches, propagation delays, and credential types. Record measured behavior instead of asserting instant effectiveness for every platform.

## 13. Policy-as-Code and Automated Identities

Organization policies are often managed via repositories and pipelines. This supports code review and history, but does not automatically guarantee least privilege.

### 13.1. The Pipeline Itself Is a Privileged Path

Control:

- Permissions to modify code and workflow definitions.
- Permissions to approve and run changes.
- Conditions under which workloads receive credentials.
- Target organization or tenant.
- Permissions of the execution principal.
- Input fields that can alter scope.
- Run logs and approval artifacts.

If any code branch can obtain an organization-level administrative identity, a UI approval button may not hold the boundary.

### 13.2. Do Not Use One Identity for All Environments

If a test pipeline uses the same identity permitted to alter production policies, an issue in a test workflow can open a path to production.

Separate identities and scopes by task wherever the platform model supports it. Permission to modify organization-level policies should be restricted to workflows that genuinely require it.

### 13.3. Short-Lived Credentials Still Need Narrow Permissions

Replacing long-lived keys with short-lived credentials changes how credential lifecycle is managed. It does not automatically reduce the execution identity's permissions.

Simultaneously control who can obtain credentials, for which principals they can obtain them, and what actions those principals can perform.

### 13.4. Avoid Rollbacks That Overwrite Other Valid Changes

If a faulty policy is found, do not grab an old snapshot and blindly overwrite everything without comparing current state.

A proper recovery identifies which changes belonged to the run, whether concurrent changes occurred, and which versioning controls the API supports.

"Revert to baseline" is a goal to prove, not a license to wipe out every valid configuration introduced since the baseline.

## 14. Break-Glass and Resilience

Organization-level privileges may be needed to repair the authorization or identity system itself. Therefore, recovery paths must be designed before an incident strikes.

### 14.1. Dependencies to Identify

- If the identity provider goes down, who can recover?
- If the JIT broker or PIM fails, which workflow remains usable?
- If a policy blocks operators, is the recovery principal similarly blocked?
- Where are emergency credentials and authentication factors stored?
- Who has authority to activate when a primary custodian is unavailable?
- Are provider support contacts and required ownership proof available?

Never assume an account named emergency or root bypasses every deny. Actual capability must be verified against the platform and active policies.

### 14.2. Avoid Recovery Depending Entirely on the Failing Component

For example, if every method to retrieve emergency credentials requires the exact identity provider that is down, the recovery path may be unusable.

Balance resilience with credential protection, usage monitoring, and custodian accountability. Do not distribute emergency credentials broadly just to avoid individual dependency.

### 14.3. Scoped Drills

A drill should verify authentication capability, authority, access to the right scope, and notification flows without making dangerous changes in production.

If the drill creates temporary permissions or exceptions, verify revocation and store the results. Concluding "able to sign in" is not enough to prove the planned incident can be recovered.

## 15. Detecting and Responding to Anomalous Usage

### 15.1. Signals Worth Monitoring

Detections can be built for:

- Granting high-level administrative permissions to a new principal.
- Adding members to groups granted organization permissions.
- Changing identity providers or federation conditions.
- Modifying guardrails outside change windows.
- Moving resource units inconsistent with approved plans.
- Altering logging, retention, or destination settings.
- Creating new credentials or trusts during a privileged session.
- Repeated activations or usage beyond routine tasks.
- Activity occurring after permissions were reported as revoked.
- One person requesting, approving, and executing across multiple linked identities.

Each signal must be correlated with identity, scope, and change data. An approved rollout can generate many events; do not rely solely on volume to draw conclusions.

### 15.2. Prioritize by Trust-Domain Impact

Reading hierarchy structure may be inventory activity. Modifying a federation source or granting a high-level role can open a new access path.

When prioritizing investigations, examine what the new principal can do next and which boundaries changed, not just how rare the API call is.

### 15.3. When Compromised Admin Identity Is Suspected

Investigation steps may include:

1. Verify original principal, session, and path used to obtain access.
2. Block new privilege acquisition via appropriate mechanisms.
3. Identify existing tokens or sessions.
4. Preserve relevant logs and state.
5. Review spawned assignments, groups, trusts, and credentials.
6. Check modified hierarchy, guardrails, and logging.
7. Assess impact on downstream units.
8. Recover within the identified scope and verify outcomes.

Containment must account for remaining recovery paths. Disabling every administrative principal en masse without knowing who still has permission to fix the system can hinder response.

Terminating the initial credential is insufficient if another access path was successfully created.

## 16. Verifying Organization-Level PAM Controls

The following checks should be conducted in authorized test environments and objects.

| Topic | Scenario | Required Evidence |
|---|---|---|
| Target identity | Wrong organization or tenant selected | Workflow rejects before applying |
| Permission scope | User permitted only one branch acts outside it | Blocked at enforcement point |
| Separation of duties | Requester alters content after approval | Old approval no longer valid for new content |
| Membership | Adding user to admin group | Audited, approved, and evaluated for effective access |
| JIT | Calls before, during, and after granted window | Behavior matches time policy |
| Spawned permissions | Creating temporary assignment during session | Post-check detects and handles per contract |
| Inheritance | Moving test unit between two branches | Before and after effective policies compared |
| Concurrency | Baseline changes after approval | Does not blindly overwrite newer configuration |
| Automation | Altering scope via pipeline input | Cannot expand beyond approved plan |
| Logging | Attempting to alter log path with limited principal | Blocked or controlled as designed |
| Revocation | Credentials still exist after removing activation | Actual enforcement measured at target |
| Recovery | Primary identity component unavailable | Scoped recovery path remains usable |

Testing does not require locking out the entire real organization. The goal is choosing low-impact representative scenarios that sufficiently prove boundaries.

When reporting results, specify target objects, credential types, timestamps, and evidence sources. A PASS label alone does not describe coverage.

## 17. Analysis Exercise

A company uses the `Cloud-Org-Admins` group to grant high-level administrative permissions. Members sign in via SSO and must activate permissions for 30 minutes.

The operations team believes the design is secure because permissions expire automatically. However:

- The support team lead can add members to the eligible group themselves.
- A test pipeline can run under the same identity that applies organization-level changes.
- An active operator can create a permanent assignment for another principal.
- The system stores only sign-in logs and browser session screenshots.
- Tokens and jobs have not been verified after activation expiration.
- The recovery plan requires signing in through the very SSO system that needs recovery.

Answer:

1. Which paths to privilege are not adequately managed?
2. What does the 30-minute limit control, and what does it miss?
3. Across which systems is separation of duties needed?
4. What evidence is missing to know what actually changed?
5. How can actual access termination be confirmed?
6. Does the recovery path have a circular dependency?

### Analysis Guide

Group membership management and pipelines are both paths to organization-level privileges. They must be inventoried and constrained by task, rather than looking only at the active role list.

Activation expiration does not automatically handle new assignments, other credentials, modified policies, or initiated jobs. Distinguish the initial permission's lifecycle from capabilities and states it created.

Separation of duties must cover management of eligible groups, approvers, brokers, and pipeline code. Separating only the "request" and "approve" buttons is insufficient if one person can modify the entire underlying configuration.

Sign-in logs and session recordings do not replace control-plane audit. You need API events, original identities, effective principals, targets, before–after state, and approved changes.

Access termination must be verified via behavior at the target system and review of spawned permissions. Recording only "activation expired" cannot prove all access paths are blocked.

The recovery path depends on the component that needs repair. Design a protected and rehearsed plan aligned with actual provider and organizational mechanisms.

## 18. Key Points to Remember

Cloud organization administrator is an administrative function capable of impacting the structure, access permissions, and controls of many environments.

Precisely identify the organization or tenant, role, scope, and paths to privilege. Do not equate management account, Global Administrator, Organization Administrator, root account, and data permissions.

An appropriate PAM model combines inventorying privileged paths, scoping permissions by task, time-bound activation, scope enforcement, separation of duties, and control-plane evidence.

For organization-level changes, completion is not merely an API returning success. Read back state, verify inheritance effects, terminate access, and confirm no unapproved privileged paths remain.
