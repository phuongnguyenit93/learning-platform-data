# Cloud permission boundary

## 1. What Problem Does a Permission Boundary Solve?

A cloud permission boundary is a privilege ceiling designed for a principal, group of identities, or cloud administrative scope. Its goal is keeping effective permissions within an acceptable set of capabilities, even when a delegated party continues granting roles or policies inside that scope.

On some platforms, "permissions boundary" is the name of a specific policy type attached to an identity. On others, an organization can achieve part of that goal using organization-level limits, conditional policies, delegation mechanisms, or governance portals. Do not treat these mechanisms as having identical semantics merely because all are called guardrails.

In this lesson, distinguish:

- **Intended permission boundary**: the design commitment, e.g., an application team cannot create identities with organization admin rights.
- **Actual boundary mechanism**: the policy types and enforcement points supported by the platform.
- **Effective permissions**: the actions a principal can actually perform after evaluating relevant permission sources and limits.

In PAM, boundaries help organizations delegate administrative tasks while bounding blast radius. Still, boundaries do not replace inventorying identities, designing minimal roles, controlling credentials, JIT/JEA, usage monitoring, and access revocation.

### Opening Example

The Orders team is allowed to create roles for its own workloads. Without proper limits, the team could create a broad admin role and attach it to an application or pipeline.

A boundary design might state:

> Roles created by the Orders team serve only the Orders application within the approved scope; they cannot manage IAM, alter audits, or assume organization admin privileges.

This is governance intent. Turning it into a control requires knowing which actions the platform can constrain, which principal types the boundary applies to, and which grant paths lie outside that mechanism.

After this lesson, you can draft a delegation contract, analyze boundary enforcement scope, protect policy lifecycles, and design tests proving permission ceilings.

## 2. A Boundary Is a Limit, Not a Grant Source

A common confusion is treating actions listed in a boundary as permissions already granted to a principal.

In a model where a boundary limits permissions from identity policies, an action must be granted by a valid allow source and simultaneously fall within applicable limits. A boundary allowing an action does not itself create an allow grant.

### Clear Scoped Set Model

Suppose we are analyzing a single grant path relying solely on an identity policy and a boundary, with no resource policies, other limits, or extra conditions:

~~~text
Candidate permissions from identity policy: P
Action set inside boundary: B

Possible permissions through this path: P intersect B
~~~

For example:

~~~text
P = {read config, modify config, modify IAM}
B = {read config, modify config}

Through the path under review:
    read config: may be allowed
    modify config: may be allowed
    modify IAM: bounded
~~~

If the principal is not granted `modify config` in `P`, merely adding `modify config` to `B` does not grant the principal permission to modify.

This illustrates one type of grant path. Do not use this formula as a universal algorithm for every request on every cloud. Real systems may also have resource policies, delegation, sessions, organization policies, and contextual conditions.

### Two Questions That Must Be Kept Separate

1. Which source grants the action to the principal?
2. Which mechanism limits that action, and does that mechanism apply to this exact grant path?

Without answering the second question, an organization may think a boundary is a global permission ceiling while the real mechanism restricts only part of the access paths.

## 3. Distinguishing Boundaries from Other Control Layers

| Mechanism | Typical Role | What Must Not Be Assumed |
|---|---|---|
| Role or allow policy | Permits a set of actions within scope | A narrow role protects itself when the principal has other permission sources |
| Identity permission boundary | Limits permission set per platform-supported mechanics | Always covers every grant type for every principal type |
| Organization-level policy | Sets limits at a broad governance tier | Grants permissions on its own or shares exact semantics with a boundary |
| Resource-based policy | Defines which principals can access a resource | Always follows the exact same rules as identity policies |
| Role assumption or trust condition | Defines who may assume an identity or access | Fully bounds what that identity does once assumed |
| Session limit | Narrows permissions for one session if supported | Automatically persists after switching to another identity |
| JIT | Reduces how long strong privileges stay active | Automatically shrinks the allowed action set |
| JEA | Limits executable tasks by workflow | Automatically protects when direct API paths exist underneath |
| Network controls | Restricts source, destination, or connectivity path | Replaces IAM checks on resources |
| Vault and credential management | Protects, issues, and rotates secrets | Automatically makes a credential's permissions minimal |

These layers can work together. What matters is assigning the right responsibility to each layer.

For instance, a credential retrieved from a vault and valid only briefly can still run hazardous operations if the role is broad and the boundary does not cover that execution path.

## 4. Writing a Delegation Contract Before Writing Policies

Boundaries help when the organization clearly knows what it is delegating and which decisions it retains.

A delegation contract should describe:

- Team or subject receiving delegation.
- Principals the team may create, modify, or assign permissions to.
- Resource, application, and environment scope.
- Permitted action categories.
- Administrative capabilities retained for another tier.
- Mandatory mechanism ensuring new identities receive the limit.
- Conditions for modifying or removing the limit.
- Exceptions, accountable owner, and deadline.
- Evidence alongside verification plan.

### Example Contract for the Orders Team

> The Orders team may manage workload roles serving Orders in the test environment. Roles must use the approved boundary. The team may not modify boundary contents, choose another boundary, detach the boundary, or create paths using platform admin identities. Production deployments and production IAM changes follow a separate flow.

This contract clarifies intent yet still requires technical verification.

For example, if the team can edit any workload in production or assume another team's powerful identity, limits placed only on newly created roles do not cover the team's full effective permissions.

### The "Must Not" Scope Must Also Be Concrete

"Do not manage IAM" can encompass many capabilities:

- Creating or modifying role definitions.
- Assigning permissions to principals.
- Editing trusts or identity federation settings.
- Creating credentials for other identities.
- Attaching strong identities to compute.
- Modifying boundaries or policies protecting boundaries.
- Editing groups mapped to permissions.
- Changing resource policies to grant access via another route.

Do not search solely for a permission named "administrator." Decompose every path capable of creating equivalent privilege.

## 5. Identifying Subjects and Access Paths Covered by the Boundary

### 5.1. Which Principals Actually Receive the Boundary?

Catalog relevant principal types:

- Human accounts.
- Federated identities from other systems.
- Assumable roles or identities.
- Workloads and service accounts.
- Deployment identities.
- Service-managed identities.
- Sessions or derived principals created during delegation.

Check which types support attaching a boundary on the platform, and which require other mechanisms. Never describe an identity as "bounded" solely because an account that administers it carries a boundary.

### 5.2. Does the Boundary Follow Assumption Chains?

Suppose a user is constrained on identity A yet permitted to use identity B:

~~~text
User -> Identity A -> Identity B -> Resource
~~~

Never assume A's boundary automatically constrains B. Determine what the platform evaluates when assuming B and on requests executed by B.

If B has broad permissions and the path to assume B is not properly controlled, constraining A alone may miss the original objective.

### 5.3. Resource Policies and Direct Grants

A resource may have its own mechanism granting access to a principal or session. Depending on the platform model and granted principal type, interaction between resource policies and boundaries can differ from identity-policy paths.

Therefore, never use the argument:

> The principal has a boundary, so any resource policy granting extra access is blocked.

Instead, map a matrix across active grant paths:

| Grant Path | What Must Be Verified |
|---|---|
| Identity policy | How does the boundary constrain actions and scope? |
| Group or parent-scope assignment | Does the limit apply to these inherited permissions? |
| Resource policy to identity | How do principal type and evaluation rules differ? |
| Grants to sessions or derived principals | How do boundary, session limits, and source rights interact? |
| Assuming another identity | Which limits are evaluated at the target? |
| Service- or app-level permissions | Are they inside the IAM enforcement point under review? |

If a path is not covered by the boundary, add another control or adjust the scope commitment.

## 6. Protecting the Boundary Itself and Its Governance Rights

A well-written boundary creates no durable ceiling if principals can detach it themselves.

Control at least four capability groups.

### 6.1. Permissions to Attach and Detach Boundaries

When delegating role creation, subjects may need to be forced to attach the right boundary at creation time or before the role can be used.

Examine:

- Are there paths to create roles without a boundary?
- Can another API create equivalent identities or permissions?
- Can the boundary be detached after creation?
- Can it be swapped for a broader boundary?
- Is there a window where the role exists and is usable before the boundary is attached?

A periodic scanner detecting roles missing a boundary is a detective control. It is not equivalent to mechanisms preventing creation or use of unbounded roles.

### 6.2. Permissions to Edit Boundary Content and Versions

Locking the boundary's name or identifier is insufficient if subjects can edit the content behind that same identifier.

If the platform supports policy versions, control operations that change effective content—such as creating revisions, setting the active revision, or swapping references.

Remember that one boundary serves many principals. One edit can affect that entire set of principals without any new boundary-attachment event occurring.

### 6.3. Permissions to Edit Enforcement Points and Condition Attributes

A boundary relying on tags, labels, or attributes is trustworthy only if subjects cannot freely alter those attributes to satisfy conditions themselves.

For example, a policy restricts actions to resources tagged owner "Orders," yet users can re-tag any resource as "Orders." Without extra controls, the tag no longer reliably represents ownership boundaries.

Similarly, never use a client-supplied environment parameter as proof a resource belongs to staging.

### 6.4. Permissions to Modify Trusts and Identity Sources

A principal can leave its own boundary untouched yet open trust on another identity to assume broader access.

Hence, protective policies must also examine:

- Role or identity assumption conditions.
- Workload federation sources.
- Groups eligible for activation.
- Delegation and identity-assignment rights.
- Identities pipelines or compute are allowed to use.

Protect privilege boundaries with a coordinated set of controls, not a single policy object.

## 7. Designing Boundaries by Task and Scope

### 7.1. Start from Capability Categories

Boundaries can be designed around task groups, such as:

- Workload runtime: read needed data, no IAM management.
- Application deployment: update approved resource sets, no changing runtime identity.
- Operations: view status and modify config within scope.
- Auditing: read required evidence, no modifying logs or policies.
- Test infra provisioning: create permitted resource types, no opening cross-environment access.

Avoid using a single broad boundary just to prevent access errors for every team. The broader the boundary, the more weight falls on individual roles and other controls.

### 7.2. Restrict Actions and Resources Together

Limiting only service names can remain overly broad. Within one service, reading, editing configs, changing policies, and exporting data carry vastly different impacts.

Limiting only resources is also insufficient if arbitrary code can run on a resource carrying a strong identity.

A design should address:

1. Actions.
2. Resources.
3. Environments.
4. Execution identities.
5. Request conditions.
6. Capabilities to create or forward privileges.

### 7.3. Be Careful with Broad Allow-Minus-Deny Sets

An "allow everything except a few actions" pattern can become hard to maintain as services and permissions evolve. Newly added actions may violate original intent.

Narrow allowlists also require maintenance so tasks stay functional as platforms change. Neither option removes review responsibility.

Specify how new permissions are handled, who is accountable, and how changes that widen or break access are detected.

### 7.4. Separate Production and Test

A test-environment boundary should not automatically serve as the production ceiling merely because it is the same application.

Scope, data, dependent identities, and impact levels can differ. If reusing a definition, prove that actual parameters and conditions still enforce each environment's exact boundary.

## 8. Permission Boundaries and JIT/JEA

Boundaries define the privilege ceiling within supported mechanics. JIT defines when access is active. JEA defines which tasks subjects can perform via constrained operations.

An appropriate combination looks like:

~~~text
Eligible to request access
    -> Request specific task
    -> Appropriate approval and authentication
    -> Time-bound role activation
    -> Execute task through control point
    -> Role, boundary, and related policies bound permissions
    -> Closure and verification
~~~

### What Does Not Happen Automatically

- Having a boundary does not make permissions temporary.
- Having JIT does not prevent overly broad permissions.
- Having a JEA UI does not block alternate direct API paths.
- Session expiration does not delete changes or credentials created.
- Removing a role does not prove all equivalent grant sources vanished.

For PAM, connect these mechanisms in one lifecycle: inventory, provisioning, usage, monitoring, closure, and reconciliation.

For example, an engineer activates a deployment role briefly. The boundary forbids IAM management, yet the role can still push arbitrary code into a workload holding sensitive data. JIT and boundaries do not solve deployment-chain risk; you still need controls on code, artifacts, runtime identities, and approved tasks.

## 9. Illustrative Boundary Design Record

The template below is a design record, not cloud-importable policy syntax. Capability names are descriptive; map them to platform-supported actions, resources, and conditions.

~~~yaml
boundary_design_record:
  boundary_reference: example-orders-staging-ceiling
  definition_revision: revision-3
  accountable_owner: platform-security
  delegated_team: team-orders
  purpose: constrain-application-workload-roles

  intended_scope:
    application: orders
    environment: staging
    resource_set_reference: "<verified resource set>"

  intended_capability_ceiling:
    - read-orders-operational-data
    - write-orders-application-output
    - read-orders-runtime-configuration

  excluded_capabilities:
    - manage-iam
    - modify-identity-trust
    - create-long-lived-credentials
    - change-audit-configuration
    - access-production-resources
    - select-privileged-runtime-identity

  delegation_requirements:
    approved_boundary_required: true
    boundary_removal_by_delegated_team: deny
    boundary_replacement_by_delegated_team: deny
    boundary_definition_edit_by_delegated_team: deny

  alternate_paths_to_verify:
    - resource-policy-grants
    - inherited-assignments
    - identity-delegation
    - workload-code-and-runtime-identity
    - cross-domain-trust

  lifecycle:
    change_review_reference: REVIEW-EX-031
    affected_principal_inventory_reference: INVENTORY-EX-031
    exception_reference: none
    verification_plan_reference: VERIFY-EX-031
~~~

The record is not proof of enforcement. Specifically, `"deny"` entries merely describe governance requirements until translated into actual policies.

An implementation mapping must answer:

| Requirement in Record | Required Evidence |
|---|---|
| Mandatory right boundary | Provisioning point config and test case creating principal without or with wrong boundary |
| No boundary removal | Policies protecting detach operations and denied test cases |
| No editing definition | Separated policy admin permissions, protected revision history |
| No production access | Scope analysis and cross-environment denied requests |
| No assuming strong identities | Trust analysis, identity usage permissions, and denied cases |
| No bypass via resource policies | Inspection of actual grant types and extra control layers if needed |

If the platform cannot enforce a requirement via boundaries, record the alternate mechanism taking responsibility. Never add a line to a document and treat the requirement as fulfilled.

## 10. Controlled Delegated Identity Provisioning Workflow

### 10.1. Separate Creation Rights from Arbitrary Usage

A team may be allowed to request identity creation without holding full IAM admin APIs directly.

For instance, a provisioning portal receives requests, checks scope, and creates identities from approved templates. The portal uses its own execution identity; users never receive the portal's admin credentials.

Illustrative workflow:

1. Verify requester and owning team.
2. Check application, environment, and purpose.
3. Select the approved boundary system-side.
4. Create principal with required constraints.
5. Attach least-privilege policy for the task.
6. Read back actual configuration and verify protective conditions.
7. Open usage or credential issuance paths only when mandatory steps pass.
8. Record evidence and register in inventory.

If APIs require creating and attaching bounds across multiple steps, handle partial states. Principals must not have open usage paths while mandatory constraints remain unattached.

### 10.2. Do Not Trust Client-Chosen Boundaries

If a UI lets users input any boundary reference, users can pick a broader policy or an object sharing the same display name in another governance domain.

Verify exact identifier, owner, revision, or effective reference per platform mechanics. The policy's source scope must also belong to the allowed set.

Similarly, if users pick a runtime identity for a workload, the portal must validate that identity. A ceiling on a newly created role does not protect a workload attached to a stronger identity.

### 10.3. Protect the Provisioning Portal Itself

The portal can be a high-privilege asset because it creates identities and assigns policies.

Manage:

- Who can edit portal code and configurations.
- Which identity the portal uses for cloud operations.
- Which resource scopes the portal manages.
- Referenced role templates and boundaries.
- Data sources used to identify teams and environments.
- How denied requests, partial failures, and retries are handled.

If changing one configuration parameter suffices for the portal to mint roles outside boundaries, that parameter is a privileged change.

### 10.4. Avoid Opening Access When Mandatory Checks Fail

If a critical check point fails, the workflow needs well-defined behavior. For new privilege creation requests, never default to skipping checks and opening access.

Organizations may need a dedicated emergency exception path with authority, duration, and evidence. That exception must not be an arbitrary toggle a requester enables themselves.

## 11. Testing Boundaries with Concrete Requests

Tests must distinguish causes of denial. An operation failing because the principal lacked permission does not prove the boundary blocked it.

### 11.1. Designing Meaningful Test Cases

A test case should specify:

- Principal and how sessions are obtained.
- Active permission policies.
- Applied boundary and revision.
- Other policies that may interact.
- Target action and resource.
- Expected outcome.
- Evidence source explaining the outcome.

To verify bounding an action in a test environment, you may intentionally grant that action via a controlled identity policy and then confirm the boundary actually blocks that path. Never widen production access just to test.

### 11.2. Illustrative Test Matrix

| Test Case | Expected Result or Evidence |
|---|---|
| Has permission and action within boundary, right scope | Allowed if other conditions satisfied |
| Boundary lists action, no valid allow source | Not allowed by boundary alone |
| Identity policy grants action outside boundary | Bounded along the path the boundary is designed to cover |
| Right action, out-of-scope resource | Denied per designed limits |
| Creating role missing mandatory boundary | Blocked or usage path remains unopened per design |
| Creating role with unapproved boundary | Denied |
| Detaching or swapping boundary | Denied for delegated party |
| Editing boundary content or active revision | Denied for unauthorized party |
| Changing tags or attributes to escape scope | Yields no access outside delegation contract |
| Assuming a stronger identity | Denied if outside approved set |
| Granting access via resource policy | Behavior matches platform model and does not exceed control commitment |
| Calling API instead of provisioning UI | Does not bypass mandatory controls |
| Changing policy while old sessions exist | Effect and timing match defined mechanics |
| Invoking from code-editable workload | Creates no path past stated ceiling |
| Ending JIT permissions | Cannot re-acquire past expiry; old sessions handled as designed |
| Audit source fails | Behavior and alert follow policy; never reports full control when evidence lacks |

"Does not exceed control commitment" does not mean every boundary inherently blocks every path in the table. If a path sits outside the mechanism, tests must verify the compensating layer enforces it or log a gap to remediate.

### 11.3. Combine Policy Analysis with Real Testing

Analysis or simulation tools help understand permissions, yet know which policy types, conditions, and principals they cover.

Never treat a simulation output as proof for authorization layers the tool does not model.

Likewise, one passing or failing probe cannot generalize across all scopes. Pick test cases representing critical grant paths and state conclusion limits.

## 12. Boundary Changes and Drift Management

### 12.1. Changing a Boundary Is a Bulk Privilege Change

One shared boundary can affect many principals. Widening a boundary grants no new permissions by itself, yet can activate previously granted permissions along the bounded path.

For example:

~~~text
Before change:
    Identity policy already granted read and modify IAM.
    Boundary contained only read permissions.
    Modify IAM was ineffective via this path.

After boundary widens to include modify IAM:
    Modify IAM permission already inside identity policy
    can take effect if other conditions are met.
~~~

This is why existing allow policies must be inspected when evaluating boundary relaxation.

Tightening a boundary can also disrupt operations. Never push broad changes solely because the new version looks "safer" without assessing impacted tasks.

### 12.2. Change Workflow

A suitable workflow can include:

1. Identify purpose and diff of the new revision.
2. List principals currently using the boundary.
3. Reconcile permissions already granted yet currently bounded.
4. Evaluate related grant sources and identity-assumption paths.
5. Test in an authorized environment with allow and deny cases.
6. Obtain independent approval matched to blast radius.
7. Roll out within controlled scope and watch critical tasks.
8. Read back effective configuration, update inventory and evidence.
9. Handle rollback if needed via a pre-evaluated plan.

Rollback can also restore earlier broad permissions. Never treat reverting to an old revision as inherently safe.

### 12.3. Drift to Monitor

Drift can appear in many places:

- New principals missing mandatory boundaries.
- Boundary references differing from approved templates.
- Policy content under the same reference modified.
- Groups or trusts expanding the recipient set.
- Resource policies opening unintended grant paths.
- Runtime identities swapped.
- Condition attributes altered.
- New API invocation paths bypassing the provisioning portal.

Periodic checks detect drift, yet must be distinguished from preventive controls. Time between drift occurrence and detection/remediation is risk to manage.

### 12.4. Operational Metrics

Track:

- Count of in-scope principals missing valid boundaries.
- Count of boundary changes lacking linked approval.
- Count of overdue exceptions.
- Count of unverified grant paths.
- Time to detect and remediate drift.
- Count of operational tasks blocked by boundary edits.
- Count of "blocked by boundary" claims lacking root-cause evidence.

Do not set one universal threshold for all organizations. Metrics must tie to scope, impact, and actual response capacity.

## 13. Audits and Permission-Ceiling Evidence

A report saying "all roles have boundaries" proves only a config attribute, not that effective permissions are properly bounded.

Evidence should link:

~~~text
Delegation contract
  -> Approved boundary and revision
  -> Allow policies and applied principals
  -> Guards on attaching, detaching, editing boundary
  -> Other related permission sources
  -> Real requests and outcomes
  -> Changes, exceptions, and post-event reconciliation
~~~

Suitable data includes:

| Evidence Group | Content |
|---|---|
| Design | Purpose, scope, owner, limits, and uncovered paths |
| Policy | Identifier, content or needed snapshot, revision, and changes |
| Application | Principal, boundary reference, attach/detach timestamps |
| Delegation | Requester, approver, groups, and identity sources |
| Usage | Execution principal, action, resource, context, and outcome |
| Explanation | Decision details or evidence separating denial causes |
| Exceptions | Authority, scope, deadline, and remediation measures |
| Closure | Permission revocation, lingering sessions, and artifacts to reconcile |

Never log tokens, passwords, or secret keys. When storing policy and config snapshots, govern sensitive data and evidence read access.

### Do Not Infer Cause Solely from a Denial Code

A denied request may result from:

- No allow source granting the permission.
- Boundary restriction.
- Organization-level policy.
- Unsatisfied condition.
- Resource or service policy.
- Expired or invalid credentials.
- Nonexistent or out-of-scope resource.

Use decision data provided by the platform alongside config state and request context. When evidence lacks, state clearly that only denial is confirmed, not definitely that the boundary caused it.

### Protect Evidence Independently

Delegated parties should not simultaneously hold rights to erase boundary-application history or alter verification logs at will.

Examine permissions to alter log destinations, retention policies, and archive access—not just direct log deletion.

## 14. Responding When Boundaries Are Altered or Insufficient

### Scenario 1: A Principal Detached Its Own Boundary

This is a governance-permission failure, not merely a policy-content issue.

Determine:

1. Which principal detached or swapped the boundary.
2. During which timeframe permissions could have been broader.
3. Which allow policies were already present.
4. Which credentials, sessions, and identities were used.
5. Which changes and artifacts were created.
6. Why detachment safeguards failed.

Reattaching the boundary is one config step. It does not remove new roles, new credentials, resource policies, or code deployed during the exposed window.

### Scenario 2: Another Grant Path Exists Outside the Boundary Mechanism

If a principal still exceeds the intended ceiling via a resource policy or intermediate identity, analyze the evaluation model rather than guessing edits to the boundary's allowlist.

You may need to:

- Narrow resource policies.
- Restrict assuming or using other identities.
- Protect runtime identities and deployment chains.
- Apply limits at another governance tier.
- Change delegation mechanics to remove uncontrollable paths.

If a constraint cannot be enforced by the chosen mechanism, fix the design or record an authorized exception.

### Scenario 3: Boundary Causes Disruption

Never fix every error by switching to a boundary allowing everything.

First identify the blocked action, scope, allow source, and conditions. The task may be doing more than needed, targeting the wrong resource, or using the wrong identity.

If access must be opened, changes need scope and evidence. A time-bound exception also needs a closure and reconciliation plan.

## 15. Real-World Scenario: Orders Team Self-Managing Workload Roles

### Context

The platform team wants Orders to self-provision workload roles in staging. Production must stay managed separately.

An initial pattern required attaching boundary B to new roles, yet the team still had permissions to:

- Detach the boundary.
- Edit policy B's content.
- Swap the workload's runtime identity for another identity.
- Change environment tags on resources.
- Grant permissions on certain resources via separate resource policies.

Checking "new role has B attached" fails to prove the boundary holds.

### Improved Design

The platform team retains control over B's content and policies protecting it. Provisioning flows accept only roles in Orders staging scope and force the approved boundary ID.

The delegated party cannot detach, swap, or widen B. Modifying attributes used for ownership conditions passes through appropriate controls.

Runtime identities have a separate allowed set. Resource-level grant sources and identity-assumption relationships are reconciled to prevent paths outside the contract.

Actual role permissions remain least-privilege per workload; never use a boundary to excuse attaching broad admin policies to everything.

### Concrete Request

An Orders reporting workload needs to read test datasets and write outputs to an output store. It does not need to modify resource policies or assume deployment identities.

The design grants:

- Dedicated workload identity with an owner.
- Policy granting exact required read and write operations.
- Boundary constraining capabilities within approved limits.
- Verified credential-issuance source.
- Logs sufficient to link workload to data operations per platform capabilities.

Boundaries do not replace data permissions or storage policies. Both must be aligned.

### Outcomes to Prove

| Action | Expected Result |
|---|---|
| Read approved test data | Allowed |
| Write to Orders staging output | Allowed |
| Modify IAM policy | Denied |
| Detach or modify boundary | Denied |
| Access production data | Denied |
| Assume stronger deployment identity | Denied |
| Change tags to spoof in-scope resource | Grants no unintended new access |
| Attach broader policy to test role | Cannot exceed ceiling along boundary-covered path; attach action must also obey delegation rights |
| Receive access via resource policy | Verified separately and stays within overall contract |
| Revoke workload source | New issuance and existing sessions handled per design |

If the resource-policy test reveals excess permissions, add appropriate controls. Never omit that case from the report merely because the role carries a valid boundary.

## 16. Common Mistakes

### Treating a Boundary as an Allow Role

A boundary limits an access path per supported mechanics; it does not grant permissions the principal lacks.

### Treating Boundaries as a Global Ceiling Across All Clouds

Know which principal types, grant sources, and enforcement points are covered. Never generalize from one identity-policy path to every access path.

### Locking the Reference While Allowing Content Edits

Principals leave the boundary reference intact yet widen underlying contents or active revisions. Protect both policy objects and lifecycle.

### Using Boundaries to Justify Broad Allow Policies

Overbroad allow policies increase risk if boundaries change or alternate grant paths exist. Least privilege still applies at the allow source.

### Forgetting Who Can Edit Workload Code

Someone unable to read secrets directly who can edit runtime code may gain a path to runtime data and secrets.

### Relying on Self-Declared Tags

If users can edit attributes deciding scope themselves, those attributes may cease to represent reliable boundaries.

### Confusing Detection with Prevention

A daily report on roles missing boundaries does not stop those roles from being used before the report runs.

### Concluding Boundary Effectiveness from Any Access Error

Operations can fail due to missing permissions or another layer. Design test cases that distinguish causes.

### Ignoring Impact When Relaxing a Boundary

Broad permissions already sitting in identity policies can activate once the ceiling lifts. Assess all affected principals.

### Reattaching a Boundary and Declaring the Incident Over

Spawned permissions, credentials, or changes may persist. Reconcile consequences and residual access paths.

## 17. Practice Exercise

### Part A: Analyzing a Simple Permission Path

Suppose a test model has only an identity policy and boundary for the path under review, with all other conditions satisfied:

~~~text
Policy P:
    read Orders staging config
    modify Orders staging config
    modify staging IAM policy

Boundary B:
    read Orders staging config
    modify Orders staging config
    read Orders staging status
~~~

Explain expected outcomes for each action:

| Action | Analysis Hint |
|---|---|
| Read Orders staging config | Present in both allow source and boundary |
| Modify Orders staging config | Present in both allow source and boundary |
| Modify staging IAM policy | Has allow source, outside boundary on path under review |
| Read Orders staging status | Inside boundary, lacks allow source |
| Modify Payments staging config | Not in described permission sets |
| Modify Orders production config | Different environment and scope |

Next, add a resource-based grant source. Do not mechanically reuse conclusions from the two-set model; determine how the actual platform evaluates the new path.

### Part B: Designing a Delegation Contract

The Payments team may create workload roles in staging, yet must not:

- Administer IAM outside delegated scope.
- Modify content or detach mandatory boundaries.
- Assume production identities.
- Disable auditing.
- Alter ownership attributes themselves to gain extra scope.

Deliverables:

1. Delegation contract with owner.
2. Catalog of principals and grant paths.
3. Intended boundary and platform mapping.
4. Policies protecting attach, detach, swap, and edit of boundaries.
5. Provisioning workflow handling partial failures.
6. Test table with allowed, bounded, and bypass cases.
7. Revision change, rollback, and drift detection plans.
8. Audit evidence chain.
9. Plan when a requirement cannot be enforced via boundaries.

Practice only on authorized environments and identities. Choose low-impact actions for denial tests; do not open production data to prove boundaries.

A passing design distinguishes intent, configuration, and actual results. Any conclusion about permission ceilings must name verified paths and uncovered paths.

## 18. Self-Check Questions

**Does a boundary containing read rights automatically grant read access?**

No, in a model where boundaries limit identity-policy permissions. Principals still need a valid allow source; examine the platform's exact model.

**Why can a single set-intersection formula not cover every cloud request?**

Because requests can involve multiple grant sources, principal types, and policy layers with distinct semantics. Simple formulas hold only within stated assumptions.

**Is locking the boundary reference enough?**

No, if principals can still modify contents, active revisions, or enforcement points of the boundary.

**Does a boundary on identity A automatically bound identity B assumed by A?**

Do not assume so. Check assumption mechanics and policies applied at B.

**Why is least privilege still required inside allow policies?**

Because boundaries can change, miss certain paths, or be misconfigured. Broad permissions at the allow source also enlarge impact when ceilings lift.

**Can relaxing a boundary elevate privileges even without assigning new policies?**

Yes. Permissions already granted yet blocked by the boundary can take effect along that path if other conditions hold.

**Does an access-denied error prove the boundary works?**

Not enough. Confirm the action had an allow source and evidence pinpointing the boundary or relevant cause.

**Do permission boundaries replace JIT and credential management?**

No. They address separate dimensions: permission sets, validity windows, and technical proofs for using identities.

**Does reattaching a boundary post-incident delete residual permissions?**

No. Reconcile credentials, roles, resource policies, trusts, workloads, and changes created during the exposed window.
