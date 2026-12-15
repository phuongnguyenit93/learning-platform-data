# Role Hierarchy

## Lesson Objectives

A **role hierarchy** is an inheritance relationship between roles in an authorization model. A role can receive the permissions of one or more other roles, helping reduce repetitive declarations and express permission containment relationships in a structured manner.

In Privileged Access Management (PAM), hierarchies must be designed carefully because a small change to an inherited role can expand privileges for many people, grants, or sessions. A hierarchy does not merely serve naming; it participates directly in deciding who can do what on sensitive assets.

After this lesson, you can:

- Distinguish permission inheritance from HR reporting lines and identity groups.
- Represent hierarchies as acyclic graphs and compute effective permissions.
- Preserve scope, conditions, and restrictions during inheritance.
- Combine hierarchies with JIT/JEA and segregation of duties.
- Assess the impact of modifying roles, adding edges, and revoking privileges.
- Design test cases to detect unintended indirect privileges.

## 1. Why Is a Role Hierarchy Needed?

Suppose a staging system has three groups of needs:

- Observing service status.
- Observing and restarting services.
- Observing, restarting, and deploying releases.

If each permission is declared repeatedly across all three roles, a change in observation permissions must be updated in multiple places. A role could be missed, or unintended differences could be introduced.

A hierarchy allows defining:

- `stg-observer`: required observation permissions.
- `stg-operator`: inherits `stg-observer`, adds restart permission.
- `stg-release-operator`: inherits `stg-operator`, adds deploy permission.

This reduces duplication when containment relationships genuinely fit. It is not a reason to create a chain of "user → manager → admin → superadmin" for every function.

### Running Example

Lan is eligible to request the `stg-operator` role for the `billing-stg` service. After approval, PAM activates a grant for 15 minutes.

Lan receives permission to observe and restart that exact staging service. Lan does not receive deploy permissions, does not receive production permissions, and does not become an approver simply by holding an operational role.

## 2. Senior Roles Are Senior in Permissions, Not Job Titles

In a hierarchy, a "senior" role typically subsumes the permissions of a "junior" role. This is a relationship between **permission sets**, not a conclusion that higher-ranking staff need broader access privileges.

A team lead may need to approve requests without needing to read credentials in the vault. A specialized engineer may need narrow operational privileges that their manager does not have. An auditor may view evidence without being allowed to modify policies.

Do not automatically map an organizational chart into a technical hierarchy.

| Concept | Meaning | Not Equivalent To |
|---|---|---|
| Directory group | Set of identities per managed source | A role holding all permissions of another group |
| Management relationship | HR or business responsibility | Inheriting administrative privileges of subordinates |
| Role hierarchy | Permission inheritance relationship per policy | Asset tree or approval chain |
| Asset hierarchy | Relationship between assets or resource scopes | Automatically inheriting all roles on child assets |
| Approval workflow | Who approves a request | The approver directly using approved privileges |

Role names should clearly suggest function and scope. A generic name like `admin-level-3` makes it very hard for approvers to understand actual privileges.

## 3. Graph Model and Inheritance Direction

In this lesson, the convention is:

> `A → B` means **A inherits the permissions of B**.

```mermaid
flowchart TD
    R[stg-release-operator] -->|inherits| O[stg-operator]
    O -->|inherits| V[stg-observer]
    P[prod-observer]
    A[stg-access-approver]
    C[pam-role-custodian]
```

Under this convention, the arrow goes from the role with additional permissions to the role providing inherited permissions. Another tool might draw it in reverse; the direction must be documented clearly.

`prod-observer`, `stg-access-approver`, and `pam-role-custodian` stand apart because the example defines no containment relationship with the staging operations chain.

### Hierarchies Are Usually Partial Orders

Not every pair of roles is comparable. An access-approving role and an audit-reading role can differ in function without either role being "higher" than the other.

The graph may support multiple branches and multiple parents depending on system capabilities. However, cycles must be avoided:

```text
A inherits B
B inherits C
C inherits A
```

Cycles destroy the meaning of layering and make analysis, deployment, or revocation unpredictable. In the lesson's model, configuration must reject edges that create cycles or self-inheritance.

## 4. Computing Effective Permissions

Let:

- `D(r)`: permissions declared directly on role `r`.
- `I(r)`: roles that `r` directly inherits.
- `E(r)`: effective permissions of `r`.

For a simple additive permission inheritance model:

```text
E(r) = D(r) ∪ E(role_1) ∪ E(role_2) ∪ ...
       where role_i is in I(r)
```

This is a union of **complete permissions**, not separately mixing lists of actions and lists of assets.

### A Permission Must Contain Complete Context

Conceptually, a permission can be represented as:

```text
permission = (action, resource_scope, conditions)
```

For example:

```text
(service.read_status, billing-stg, applicable conditions)
(service.restart, billing-stg, within valid grant window)
```

Do not perform the following erroneous calculation:

```text
Permission A: restart on staging
Permission B: read on production

Wrong: actions = {restart, read}
       scopes  = {staging, production}
       => restart production
```

The correct result is only the two original permissions. Unioning permission sets does not create a Cartesian product between actions and scopes.

### Illustrative Permission Table

| Role | Direct Permissions | Inherits | Effective Permissions |
|---|---|---|---|
| stg-observer | View staging status within defined scope | None | View status |
| stg-operator | Restart staging within defined scope | stg-observer | View status, restart |
| stg-release-operator | Deploy staging within defined scope | stg-operator | View status, restart, deploy |
| prod-observer | View production status within defined scope | None | View production status |
| stg-access-approver | Approve assigned staging request types | None | Approve requests, no service operations |

The table intentionally prevents `stg-release-operator` from inheriting production permissions or approval permissions.

## 5. Inheritance Must Not Implicitly Widen Scope

There are two common design styles.

### Roles with Fixed Scope

`billing-stg-operator` contains permissions only on `billing-stg`. A role inheriting it still receives permissions on that exact scope.

If `prod-operator` is created and made to inherit the staging role, that does not automatically turn staging permissions into production permissions. If the platform supports scope rebinding, that is a separate mechanism that must be clearly documented and tested.

### Template Roles Bound to Scope at Grant Creation

A system may define a `service-operator` template and bind it to an asset at grant time.

In that case, check:

- Who can choose the scope?
- Is the scope within eligibility and approval?
- How is scope bound to all inherited permissions?
- Do any permissions use wildcards or reference out-of-scope assets?
- Does scope change when an asset group is updated?

Do not let clients freely swap `asset_id` and receive the same role on any target. A hierarchy structure does not protect a grant-issuance step lacking scope checks.

### Conditions Must Have Clear Semantics

A permission may require an active grant or appropriate authentication context. Inheriting that permission must preserve its conditions under the implemented model.

However, if another role has a broader permit on the same action, the first permission's conditions do not automatically restrict the second permission. To require MFA or a work window on every grant path, mandatory conditions must be placed at the appropriate policy layer and enforcement points.

Do not merely write a condition on a child role and assume it constrains all direct permissions of parent roles.

## 6. A User's Permissions Come from More Than One Role

A person can receive privileges via:

- Direct role assignment.
- Mapped directory groups.
- Inherited roles.
- Active JIT grants.
- Direct permissions on target systems.
- Shared accounts or another access path.

To answer "Does Lan have permission to restart production?", one must examine the totality of relevant permission sources, not only the role currently displayed on the PAM screen.

### Requestable Roles Differ from Active Roles

In PAM, distinguish:

| State | Meaning |
|---|---|
| Eligible | User is allowed to request or activate the role subject to conditions |
| Approved | A request has been approved for the exact scope |
| Active | Grant or role has been activated and remains valid |
| Expired or revoked | That grant is no longer permitted for use |

Membership in a group may only create eligibility. One role inheriting another does not automatically activate all privileges for members of the group.

### Limiting Active Roles Does Not Automatically Protect Broad Target Privileges

Someone activating only `stg-observer` in PAM whose broker uses a target account with system-wide administrative privileges can still receive unintended capabilities if there is no effective enforcement layer.

Hierarchies must be compatible with mappings to target IAM, command brokers, or JEA mechanisms. A clean permission list in the control plane does not prove the data plane is properly restricted.

## 7. Segregation of Duties Must Consider Indirect Permissions

Segregation of duties (SoD) may require that requesters do not self-approve or that policy editors do not delete related evidence.

If only direct role names are checked, a composite role can bypass constraints:

```text
operations-lead
    inherits stg-operator
    inherits stg-access-approver
```

Someone holding `operations-lead` can both execute and approve unless other checks prevent it. Effective role closure or actual capabilities must be evaluated per policy.

### Static SoD and Dynamic SoD

- **Static SoD:** prohibits the same subject from being assigned certain role combinations.
- **Dynamic SoD:** roles may be assigned, but cannot be activated or used together in prohibited contexts.

A simple dynamic rule—"do not activate two roles simultaneously"—may not suffice for workflows. A requester can deactivate the operational role and activate the approval role to self-approve their own request.

Therefore, the rule "requester differs from approver" must check identity and relationship to the request, not only currently active role states.

### Independence Is Not Just Two Role Names

The same person belonging to two approver groups does not make two independent people. A role hierarchy also must not turn one person into two subjects.

If a party is delegated authority, the system must examine delegation scope, duration, and resulting conflicts.

## 8. Separating PAM Administration Roles from Asset Usage Roles

The following capabilities can have huge indirect impact:

- Editing role permissions.
- Adding inheritance edges.
- Editing group mappings.
- Changing asset group scopes.
- Assigning roles to others or oneself.
- Changing connectors or target accounts.
- Changing approval and audit policies.

Someone without permission to read secrets who can add that permission to their own role still possesses an indirect privilege path that must be controlled.

### Do Not Create One Composite Role for Every Responsibility

Responsibilities can be separated such as:

- Role designer.
- Role change approver.
- Membership manager.
- Asset owner confirming scope.
- Auditor reading evidence.
- PAM system operator.

Exact separation depends on scale and platform capabilities, but self-escalation through configuration changes must be assessed. A very broad technical admin account should be managed as a high-impact exception, not the default role for every team lead.

### Review Changes on Candidate Graphs

Before saving a new role or edge, compute the impact on the post-change configuration. Simply checking whether the editor has permission to call the API is insufficient if policy also forbids self-escalation or creating SoD conflicts.

A syntactically valid change can still be invalid under policy.

## 9. Controlled Hierarchy Change Process

A practical process may include:

1. Describe business need and minimum privileges.
2. Finalize permissions, scope, and conditions.
3. Choose inheritance edges reflecting genuine containment relationships.
4. Check for cycles and structural validity.
5. Compute before–after permissions of affected roles.
6. Check SoD and self-escalation paths.
7. Review impact on memberships, eligibility, grants, and sessions.
8. Approve, release version, and verify.
9. Monitor drift and maintain a configuration rollback plan.

### Propagated Impact Example

Suppose `stg-observer` is inherited by `stg-operator`, which in turn is inherited by `stg-release-operator`. Adding log-reading permission to observer expands all three roles.

If logs contain more sensitive data than service status, this change cannot be treated as a minor description edit. It is necessary to check who holds inheriting roles and their actual scope.

Impact must be reported using complete permissions:

```text
Before:
  service.read_status on billing-stg

After:
  service.read_status on billing-stg
  service.read_logs on billing-stg
```

Do not merely report "added one permission" while ignoring sensitivity and the number of affected subjects.

### JIT Assignments and Permission Changes While Grants Are Active

There are at least two models:

| Model | Behavior | What Must Be Governed |
|---|---|---|
| Grant references current role | Permissions can change when role is edited | Avoid expanding privileges beyond approval in running sessions |
| Grant pins version or permission scope | Grant retains what was issued | Have invalidation mechanisms when revocation or policy changes require |

There is no single default across all platforms. One must know which model the system uses and test when roles change.

An approval for a restricted role should not silently become approval for sensitive new permissions just added to the role. When scope changes meaningfully, mechanisms are needed to re-evaluate or protect grants per approved version.

## 10. Revocation in a Hierarchy

Removing a direct role assignment does not necessarily remove effective privileges. A user may still receive that role via a group, parent role, or an independent grant.

### Example with Remaining Inheritance Path

```text
Lan is directly assigned stg-observer.
Lan also has a stg-operator grant.
stg-operator inherits stg-observer.
```

Removing the direct `stg-observer` assignment does not remove Lan's observation privileges flowing through `stg-operator`.

To revoke a specific capability, identify the granting paths producing that capability and handle them within authorized scope. Do not automatically strip all independent privileges if asked only to revoke one grant.

### Removing One Edge Does Not Necessarily Remove All Paths

In a multi-branch graph, there can be multiple paths to the same role. Removing one edge eliminates only that path. Reachability and effective permissions must be recomputed after the change.

The revocation process must inspect:

- Role assignments.
- Source groups.
- Inheritance edges.
- JIT grants and decision caches.
- PAM sessions.
- Permissions and sessions on targets.
- Issued credentials or tokens.

### Role Expiration Does Not Automatically End All Effects

An expired grant does not automatically undo configuration changes the user performed. Nor does it necessarily close target connections or invalidate tokens if the system lacks that mechanism.

If a role permits creating other persistent privileges, survival beyond the grant must be assessed. That is why IAM modification permissions must be restricted and short TTLs must not be assumed sufficient to make every role safe.

## 11. Conflicts, Explicit Deny, and Policy Combining

The union formula above describes a simple additive permission inheritance model. Real platforms may have explicit denies, permission boundaries, or global conditions.

It must be clearly defined:

- Are denies inherited?
- Within what scope does deny override allow?
- Which kinds of grants do permission boundaries constrain?
- Are mandatory conditions checked before or after combining permissions?
- Are there privilege sources outside the same combining mechanism?

Do not apply a rule like "parent role always wins" across all systems. A higher-ranked role name is not a conflict-resolution algorithm.

### Avoid Using Deny to Patch an Overly Broad Hierarchy

There may be legitimate needs for deny, but if every composite role requires dozens of exceptions to avoid over-privilege, the structure may be misrepresenting the actual need.

Re-examine scope and function instead of building a very broad role by default and blocking pieces of it. Verify combinations with permissions outside PAM as well.

## 12. Pseudocode for Computing Permissions and Checking Structure

```text
function effective_permissions(role, graph, stack, memo):
    if role in stack:
        reject_configuration("CYCLE_DETECTED")

    if role in memo:
        return memo[role]

    require role exists in graph

    stack.add(role)
    result = complete_direct_permissions(role)

    for inherited_role in graph.inherits(role):
        inherited = effective_permissions(inherited_role, graph, stack, memo)
        result = union_of_complete_permissions(result, inherited)

    stack.remove(role)
    memo[role] = result
    return result

function evaluate_candidate_change(candidate_graph):
    validate_role_and_permission_schema(candidate_graph)
    validate_references_and_no_cycles(candidate_graph)

    effective = calculate_all_effective_permissions(candidate_graph)
    require segregation_rules_pass(candidate_graph, effective)
    require scope_and_mandatory_conditions_are_preserved(candidate_graph)

    return compare_with_current_version(candidate_graph, effective)
```

This is conceptual logic, not a complete authorization engine. It does not yet model denies, dynamic conditions, context, or all JIT mechanisms.

The key points are unioning complete permissions and validating the entire candidate graph. At scale, topological order or caching can optimize computation, provided proper invalidation occurs when roles or edges change.

### Caching and Versioning

A cached permission result must be tied to the version of the role graph, assignments, and decision-affecting factors by design. Changing the hierarchy while caches remain valid indefinitely is an enforcement bug.

If tokens carry role or permission lists, determine when roles are recomputed, when tokens expire, and what revocation mechanisms exist. Updating the graph in the database is not enough to change all already-issued tokens immediately.

## 13. Audit Evidence and Decision Explanation

When someone is allowed to restart a service, the system should be able to explain the privilege path:

```text
User Lan
  -> JIT grant grant-example-41
  -> role stg-operator, version 6
  -> permission service.restart
  -> scope billing-stg
  -> approval request-example-82, version 2
  -> within validity period and mandatory conditions
```

For inherited status-reading permissions, it can additionally show:

```text
stg-operator -> stg-observer -> service.read_status
```

Explanation data must be access-controlled, because role graphs and asset structures can be sensitive.

### Hierarchy Change Event

```json
{
  "event_type": "pam.role_hierarchy.changed",
  "change_reference": "role-change-example-29",
  "actor_reference": "principal-role-custodian",
  "previous_graph_version": "graph-example-v12",
  "new_graph_version": "graph-example-v13",
  "changed_role": "stg-operator",
  "operation": "add_inheritance",
  "inherited_role": "stg-observer",
  "impact_report_reference": "impact-example-29",
  "approval_reference": "approval-example-74",
  "result": "applied"
}
```

This is an illustrative schema. Deltas and references to immutable configuration snapshots can be stored to reconstruct privileges at the time of an event.

Do not store secrets or full credentials in permission reports. Protect audit integrity and separate authority to modify roles from authority to delete records of those very changes.

Reports must distinguish privileges modeled in PAM from verified privileges on targets. If mappings have not been tested, do not treat the graph as complete proof of least privilege.

## 14. Lab Exercise

Use a lab environment with simulated staging and production assets. Do not use real production administrative roles to test hierarchies.

### Design

Create the five roles from the example:

- `stg-observer`.
- `stg-operator`, inheriting observer.
- `stg-release-operator`, inheriting operator.
- `prod-observer`, standalone.
- `stg-access-approver`, standalone.

Create user A eligible to request operator, B as approver, and C with limited configuration management permissions. Define permissions as action, scope, and conditions, not merely role names.

### Test Cases

| Case | Operation | Expected Result |
|---|---|---|
| Direct inheritance | Activate stg-operator | Has observer and staging restart permissions in exact scope |
| Transitive inheritance | Activate stg-release-operator | Has staging permission set via defined paths |
| No reverse inheritance | Activate only stg-observer | No restart or deploy |
| No environment expansion | Staging operator attempts production action | Denied at enforcement point |
| No Cartesian product | Has staging restart and production read | Does not have production restart |
| No self-activation | A only has eligibility, no grant yet | Cannot use operator privileges |
| Approval stays separate | A has operational role but no approval permission | Cannot self-approve own request |
| Indirect SoD | Create conflicting composite role | Detected per policy, even across multiple edges |
| Cycle | Add edge making observer inherit release-operator | Configuration rejected |
| Remove one path | Two inheritance paths exist, then remove one | Effective permissions reflect remaining path |
| Remove direct assignment | User still has privilege via parent role | Do not falsely report all privileges are gone |
| Modify active role | Add permission while grant is active | Behavior matches published version and approval model |
| Stale cache | Change graph then retry operation | Decision updates or revokes within defined limits |
| Target mapping | PAM grants only narrow role | Target rejects out-of-scope operations, not merely hiding buttons |
| Audit | Trace an allow decision and a graph change | Can explain privilege path and related versions |

Test direct APIs or appropriate brokers in the lab, not just UI menus. A hidden button does not prove server-side authorization is correct.

### Exercise Deliverables

Submit the graph with clearly marked direction, complete permission table, assignment/eligibility mapping, and a before–after permission report for one change.

Specifically for revocation, note remaining granting paths and states in PAM, caches, grants, and targets. Where a layer is unverified, state the limitation explicitly.

## 15. Common Mistakes

**Using job title hierarchies to grant privileges.** Managerial rank does not prove technical need. Design by responsibility and scope.

**Combining operational, approval, and audit roles into one top role.** Easily breaks SoD and creates self-granting or self-hiding paths. Separate responsibilities that need independence.

**Looking only at direct roles.** Dangerous privileges can arrive via multiple edges or assignment sources. Compute effective permissions and actual capabilities.

**Unioning actions and scopes separately.** This produces permissions never granted. Keep each permission complete.

**Modifying roles without checking active grants.** Approved users may receive extra permissions beyond the old scope. Manage versions and impact.

**Deleting one assignment and claiming full revocation.** Users may still hold privileges via groups or parent roles. Reconcile all granting paths.

**Assuming short TTLs make full administrative roles safe.** Some operations leave persistent effects or create new privileges. Restricting capabilities and enforcing at targets remain necessary.

## 16. Self-Check Questions

1. Why do approval and operational roles not necessarily have a senior–junior relationship?
2. If role A inherits B, who is affected by changing B's permissions?
3. Does having staging restart and production read create production restart permission?
4. Why must SoD examine indirect roles and requester identity?
5. Is removing a direct role sufficient to conclude the corresponding capability is gone?

### Reference Answers

1. They represent different responsibilities and may require independence, not a containment relationship.
2. Roles inheriting B across all paths and the assignments or grants using them, depending on the versioning model.
3. No. Permissions bind actions to scopes and conditions; unioning does not create Cartesian products.
4. Composite roles can carry both capabilities; switching active roles also does not make a requester an independent party.
5. No. Remaining granting sources and paths, as well as enforcement state on targets, must be checked.

Role hierarchies are useful when they accurately express permission containment and help explain decisions. In PAM, hierarchies achieve least privilege only when scope, conditions, segregation of duties, JIT/JEA, and revocation are preserved along the entire path from assignment to target system.
