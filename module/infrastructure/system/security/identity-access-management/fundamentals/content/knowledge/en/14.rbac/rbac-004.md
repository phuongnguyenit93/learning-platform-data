# Role hierarchy: role partitioning and inheritance in RBAC

## 1. What problem does role hierarchy solve?

A learning platform has roles for reading courses, editing courses, and managing content. Editors need read access before editing; content managers may need all editing permissions plus several additional permissions.

If every role lists all permissions again independently, the system easily develops inconsistent configurations. When a necessary read permission is added, administrators have to remember to update multiple roles. **Role hierarchy** expresses inheritance relationships so that one role uses the permissions of another role according to a defined structure.

Throughout this lesson's convention:

> A senior role inherits the permissions of a junior role, plus the permissions directly assigned to itself.

"Senior" and "junior" here describe permission relationships, not HR rank. A department manager does not automatically inherit the database operations permissions of engineers in their department.

NIST distinguishes Hierarchical RBAC from RBAC that only assigns users and permissions to roles. The hierarchical component adds relationships among roles and the notion of permissions and roles authorized through those relationships. [NIST RBAC FAQ](https://csrc.nist.gov/projects/role-based-access-control/faqs)

In an IAM platform, hierarchy helps organize permissions systematically, but it must still be paired with resource scope, grant lifecycles, backend enforcement, and auditing. Successful authentication via password, MFA, or SSO does not place a user at the top of the hierarchy.

After this lesson, learners will be able to:

- Read inheritance direction accurately and calculate effective permissions.
- Distinguish assigned roles, authorized roles, and active roles.
- Design multi-branch hierarchies without unintended privilege expansion.
- Preserve tenant scope, resource scope, and conditions when expanding permissions.
- Assess the impact of adding permissions, adding edges, or revoking access.

## 2. Inheritance direction conventions must be clear

### 2.1. Convention used in this lesson

This lesson writes:

```text
COURSE_EDITOR >= COURSE_READER
```

meaning:

```text
COURSE_EDITOR is senior to COURSE_READER
COURSE_EDITOR inherits the permissions of COURSE_READER
```

When drawing a graph, the arrow points from the inheriting role to the inherited role:

```text
COURSE_EDITOR --inherits--> COURSE_READER
```

Under this convention, the evaluator starts at `COURSE_EDITOR` and follows arrows to collect permissions. Saying "permissions are inherited up to senior" and drawing arrows "senior to junior" remain consistent because the arrows here represent a dependency relation, not permission flow.

Another product may draw or name parent/child in the reverse direction. Before configuring, read the exact semantics of the product; never infer permissions solely from screen layout.

### 2.2. What cannot be inferred from this relationship

If `COURSE_EDITOR >= COURSE_READER`, then:

- Editor receives reader's permissions under the chosen inheritance model.
- Reader does not automatically receive editor's own permissions.
- Someone assigned reader cannot automatically activate editor.
- Editor does not automatically get the permission to assign roles to others.
- An editor in tenant A does not automatically become an editor in tenant B.

Role management rights are separate administrative permissions. If they are genuinely assigned to a role within the hierarchy, they too can be inherited; therefore, where those permissions are assigned must be strictly controlled.

## 3. Example of a multi-branch hierarchy

### 3.1. Directly assigned permissions

Suppose the platform defines four roles:

| Role | Direct permissions | Directly inherited roles |
|---|---|---|
| `COURSE_READER` | `course.read` | None |
| `COURSE_EDITOR` | `course.edit` | `COURSE_READER` |
| `COURSE_EXPORTER` | `course.export` | `COURSE_READER` |
| `CONTENT_STEWARD` | `course.archive` | `COURSE_EDITOR`, `COURSE_EXPORTER` |

This is an illustrative policy for the lesson. An organization may need to separate data export or course archiving from content management; do not copy this hierarchy if actual responsibilities differ.

```mermaid
flowchart TD
    S[CONTENT_STEWARD] -->|inherits| E[COURSE_EDITOR]
    S -->|inherits| X[COURSE_EXPORTER]
    E -->|inherits| R[COURSE_READER]
    X -->|inherits| R
```

`CONTENT_STEWARD` has two inheritance branches, both leading to `COURSE_READER`. This is a diamond structure.

### 3.2. Effective permissions

| Role | Direct permissions | Effective permissions after inheritance |
|---|---|---|
| `COURSE_READER` | `course.read` | `course.read` |
| `COURSE_EDITOR` | `course.edit` | `course.read`, `course.edit` |
| `COURSE_EXPORTER` | `course.export` | `course.read`, `course.export` |
| `CONTENT_STEWARD` | `course.archive` | `course.read`, `course.edit`, `course.export`, `course.archive` |

Permissions are computed as a set. `course.read` appearing along two paths does not produce two distinct read permissions and is not counted twice.

In this graph, editor and exporter have no senior/junior relationship to one another. Both inherit reader, yet editor does not automatically export data and exporter does not automatically edit content.

### 3.3. A single top role is not required

Multiple disconnected branches can exist, such as content management, student support, and infrastructure operations.

There is no need to create an "all-powerful" role merely so all branches share a single apex. Merging branches creates a new permission set that can be very large and requires its own business justification.

## 4. Minimal mathematical model

### 4.1. Partial order relation

The notation `r >= q` means r is senior to q, including the case where r and q are the same role.

A hierarchy modeled as a partial order has three properties:

| Property | Statement | Design meaning |
|---|---|---|
| Reflexive | `r >= r` | A role uses its own direct permissions |
| Transitive | If `r >= q` and `q >= t`, then `r >= t` | Inheritance traverses across multiple levels |
| Antisymmetric | If `r >= q` and `q >= r`, then `r = q` | Two distinct roles do not inherit each other in a cycle |

Reflexivity belongs to the mathematical model. A table storing direct edges usually does not need to store `r -> r`; in the illustrative design, self-referencing edges are rejected because they add no information.

The proposed RBAC standard by Ferraiolo et al. describes hierarchy via a partial order relation in which senior roles acquire permissions from junior roles. This is a foundational document from 2000, not a claim that every current IAM product implements the exact same mechanism. [A Proposed Standard for Role-Based Access Control, Hierarchical RBAC section](https://csrc.nist.gov/csrc/media/projects/role-based-access-control/documents/rbac-std-draft.pdf)

### 4.2. Formula for effective permissions

Let:

```text
D(r) = set of permissions directly assigned to role r

C(r) = set consisting of r and all junior roles reachable from r
       via zero or more inherits edges

E(r) = effective permission set of role r
```

In this lesson's purely additive permission inheritance model:

```text
E(r) = union of D(q), for all q in C(r)
```

For example:

```text
C(COURSE_EDITOR)
    = {COURSE_EDITOR, COURSE_READER}

E(COURSE_EDITOR)
    = {course.edit} union {course.read}
    = {course.edit, course.read}
```

If `r >= q`, then `E(q)` is a subset of `E(r)` in this model.

The reverse cannot be inferred automatically: two roles having identical permission sets do not have to share an inheritance relation. Hierarchy relations are explicit policy configuration, not inferred from permissions that happen to match.

### 4.3. General hierarchy vs. tree structure

A tree structure is simpler to operate, but cannot represent every case of reusing permissions across multiple branches.

General hierarchy models can support multiple inheritance like the diamond in the example. Whether general or limited hierarchies are supported is a point to distinguish when evaluating tools. [The NIST Model for Role-Based Access Control: Towards a Unified Standard, Hierarchical RBAC section](https://tsapps.nist.gov/publication/get_pdf.cfm?pub_id=916402)

For storage, a directed acyclic graph of edges between distinct roles can represent this hierarchy; the full relation is derived via transitive and reflexive closure.

You do not need to create direct edges between every pair that already has a path. However, deleting one direct edge does not necessarily remove the inheritance relation if another path remains.

## 5. Assigned, authorized, and active roles

### 5.1. Distinguishing three layers

| Concept | Example with Lan | Key takeaway |
|---|---|---|
| Directly assigned role | Lan is assigned `CONTENT_STEWARD` | This is the initial grant record |
| Roles authorized via hierarchy | Steward and corresponding juniors | No need to write extra physical assignments just to compute inheritance |
| Active roles in a session | Lan chooses to use `COURSE_READER` | Must belong to the authorized set and satisfy activation constraints |

In examples with role activation, Lan can use a junior role just to read content rather than activating steward for every task.

The evaluator can be modeled as:

```text
AuthorizedRoles(user)
    = union of C(r) for effective assigned roles r

ActiveRoles(session)
    is an allowed subset of AuthorizedRoles(user)

SessionPermissions(session)
    = union of E(r) for active roles r
```

These formulas consider a single defined permission scope. When multiple tenants or multiple bindings with different scopes exist, the scope on each permission must be preserved as shown in the next section.

### 5.2. Activating a senior role brings inherited permissions

If a session activates `CONTENT_STEWARD` under this lesson's permission inheritance model, the session uses permissions from the entire associated junior branch.

Do not assume that because the active role list has only one element, the session only gets that role's direct permissions.

Some systems have different conventions for inheritance and activation. Distinguish being allowed to activate a role from automatically receiving all permissions of that role; do not mix two interpretations within the same calculation.

### 5.3. Sessions and authentication remain separate concerns

An active role does not prove a session is still valid, the account is not locked, or MFA requirements were met.

When an account leaves the organization or has permissions revoked, the system needs to determine how existing assignments, sessions, tokens, and caches are handled. Re-login is not the only mechanism to update permissions, and one should not assume users must log in again for revocation to take effect.

## 6. Preserving tenant and resource scope during inheritance

### 6.1. Scoped role bindings

In this lesson's application model, a binding may consist of:

```text
principal = user-lan
role = CONTENT_STEWARD
scope = tenant-a / course-collection-1
validUntil = granted expiration
```

Inheritance expands the actions permitted by the binding, but does not automatically expand `scope` to tenant B or to all courses of tenant A.

Adding scope and expiration is application design around the role model; not every RBAC implementation is required to have the exact same binding schema.

### 6.2. Avoiding Cartesian products of roles and scopes

Lan has two bindings:

```text
COURSE_EDITOR in tenant-a
COURSE_READER in tenant-b
```

An incorrect calculation is:

```text
roles = {COURSE_EDITOR, COURSE_READER}
tenants = {tenant-a, tenant-b}

allow every combination of role and tenant
```

This accidentally creates editor permissions in tenant B.

The right approach for this lesson's design is keeping each binding as a unit:

```text
binding 1:
    course.edit and course.read within tenant-a

binding 2:
    course.read within tenant-b
```

Hierarchy expansion must not sever the relationship between role, subject, and original scope.

### 6.3. Conditional permissions must not be flattened arbitrarily

A real permission may be a statement consisting of action, resource scope, and conditions, rather than just the string `course.read`.

If junior is only allowed to read published courses, inheriting that permission does not automatically erase the "published" condition. If senior has an additional grant to read drafts, that is a separate basis for authorization.

Within one binding, usable permission scope may be designed as the intersection of the binding scope and the permission statement scope. Global conditions, such as account status or forbidding self-approval, continue to be evaluated per policy.

If a subject has multiple valid bindings, another binding may grant broader permissions. Thus, one must distinguish a limitation on a single grant from a deny rule effective across all grants. Allow/deny combination semantics must be clearly defined in the system used.

### 6.4. Hierarchy does not replace object checks

Holding `course.edit` via a role is not enough to edit just any course. The backend still needs to verify tenant, binding scope, course relationship, and current conditions.

Role hierarchy addresses relationships between roles. It does not by itself solve the entire resource authorization problem.

## 7. Data representation and closure computation

### 7.1. Illustrative storage model

```text
Role(
    roleId,
    policyNamespace
)

RolePermission(
    roleId,
    permissionId
)

RoleInheritance(
    seniorRoleId,
    juniorRoleId
)

RoleBinding(
    bindingId,
    principalId,
    roleId,
    scope,
    validUntil
)
```

`policyNamespace` helps distinguish role sets managed by different policy domains. The design must explicitly specify which roles are allowed to be linked to which roles.

If using a shared role template set for multiple tenants, bindings preserve per-tenant scope. If each tenant has custom roles, resolving roles and edges must verify the right namespace to prevent accidentally linking two organizations.

Display names like "Editor" should not be unique identifiers if they can change or collide across domains.

### 7.2. Permission collection algorithm

The pseudocode below assumes reading a complete policy snapshot verified to be cycle-free:

```text
effectivePermissions(startRole, snapshot):
    require startRole exists in snapshot

    pending = stack containing startRole
    visited = empty set
    result = empty set

    while pending is not empty:
        role = pop an item from pending

        if role in visited:
            continue

        require role exists
        add role to visited
        add all directPermissions(role) to result

        for each junior in directJuniors(role):
            add junior to pending

    return result
```

`visited` avoids duplicate processing in diamond structures. It also guarantees termination if corrupted data has a cycle, though **it does not replace validating hierarchy integrity**.

Do not silently accept an edge referencing a non-existent role. In this design, such a snapshot is considered invalid and must not be used to grant additional permissions.

If computing permissions for a single role, traversal cost depends on the number of roles and edges reachable from that role, plus the cost of unioning permission sets. Large systems may precompute closures, but must manage versioning and consistent updates.

### 7.3. Derived assignments do not always need materialization

When assigning steward to Lan, the system can compute reader, editor, and exporter without creating three additional binding records.

If choosing to materialize derived data for speed, provenance must be marked so it is clear which records come from direct assignment versus inheritance, and records must be updated when hierarchy changes.

Without keeping provenance, revoking one role may mistakenly delete permissions granted from another source or leave stale derived permissions behind.

## 8. Blocking cycles and concurrent updates

### 8.1. Checking a new edge

Under the `senior -> junior` convention, when adding edge `A -> B`:

```text
1. Verify A and B exist and belong to linkable domains.
2. Reject if A = B in this direct-edge storage model.
3. Check whether a path B -> ... -> A exists.
4. If so, the new edge creates a cycle and must be rejected.
5. Evaluate permission changes and related constraints.
6. Publish the new snapshot using a consistent update mechanism.
```

In the example, adding:

```text
COURSE_READER -> CONTENT_STEWARD
```

is invalid because the path already exists:

```text
CONTENT_STEWARD -> COURSE_EDITOR -> COURSE_READER
```

A cycle causes reader to receive permissions back from senior and breaks the ordering relationship between distinct roles.

### 8.2. Two separate updates can create a cycle

Suppose initially A and B have no relationship:

```text
Transaction 1 checks A -> B: valid on snapshot v10.
Transaction 2 checks B -> A: valid on snapshot v10.
If both write without coordination: the result has a cycle.
```

Therefore, graph checks must be tied to the published version. Appropriate locks, transactions with required guarantees, or version comparison with atomic updates can be used.

If the version has changed, the operation must re-evaluate against the new graph, including permission impact and constraints. Do not just retry the old edge-write statement.

### 8.3. A valid snapshot differs from a fresh decision

A cycle-free snapshot can still be stale relative to a recently published revocation. Thus there are two separate requirements:

- Structural consistency: never read half an old graph and half a new graph.
- Freshness: whether the snapshot in use satisfies the permission validity latency committed by the system.

Versioning, caches, and sessions must serve both requirements at the chosen assurance level.

## 9. Explaining the origin of permissions

An admin UI showing only that Lan has `course.read` is insufficient to handle permission revocation.

In the example, there may be two paths:

```text
binding Lan -> CONTENT_STEWARD
    -> COURSE_EDITOR
    -> COURSE_READER
    -> course.read

binding Lan -> CONTENT_STEWARD
    -> COURSE_EXPORTER
    -> COURSE_READER
    -> course.read
```

When explaining permissions, the system should show the source binding, scope, active role if applicable, inheritance path, and related permission statement.

It is not mandatory to enumerate every path in a huge graph. One witness path can be returned along with notice that other bases exist, or query drill-down can be provided. What matters is never claiming full revocation merely because one path was removed.

For instance, deleting the edge:

```text
CONTENT_STEWARD -> COURSE_EDITOR
```

causes steward to lose `course.edit` if no other grant source exists, while still keeping `course.read` through exporter.

Similarly, removing a direct permission does not mean losing effective permission if the role still inherits that permission from a junior.

## 10. Least privilege and hierarchy

### 10.1. Benefits and risks of reuse

Hierarchy reduces configuration duplication. In return, a new permission on a junior role can propagate to many seniors and many users.

Suppose `grade.export` is added to `COURSE_READER` so a reporting team can work conveniently. That change also makes editor, exporter, and steward candidates for this permission in their corresponding scopes.

The issue lies in choosing the base role: reading course content and exporting grades are not the same responsibility. A role inherited by multiple branches should have a small, stable permission set appropriate for every consumer of it.

### 10.2. Do not use numeric rank as a general hierarchy

The following check cannot express a multi-branch structure:

```text
READER = 10
EDITOR = 20
EXPORTER = 30

if userRoleLevel >= requiredRoleLevel then allow
```

It makes exporter appear allowed to do everything editor can, whereas the original example had no such relationship.

Total numeric ordering only fits if the policy is genuinely a single chain and all permission relationships follow that chain. Do not use this shorthand as a substitute for a designed graph.

### 10.3. Do not force all permissions to converge into a general admin

Content management does not automatically include viewing all grades, resetting MFA, issuing workload credentials, or editing audit logs.

If a high-level role truly needs those permissions, bundling them must be approved as a policy decision. The name `ADMIN` is not a sufficient reason to add every edge.

You can separate routine operational roles, access administration roles, and temporary privileged roles. Time-bound activation or MFA requirements for privileges are supplemental conditions; they do not fix a hierarchy that grants too many permissions to begin with.

## 11. Hierarchy and separation of duties

### 11.1. Conflicts can originate from inherited permissions

Suppose two duties must be separated:

```text
COURSE_AUTHOR:
    course.submit

COURSE_APPROVER:
    course.approve
```

If a role inheriting both author and approver is added and assigned to one person, that person can receive both capabilities without being directly assigned the two original roles.

Checking only the direct assignments table misses the conflict. Policy must state clearly whether checks evaluate assigned roles, roles authorized through hierarchy, effective permissions, or specific business relationships.

NIST distinguishes static separation of duty constraints from constraints related to roles activated in a session; the documentation also notes that interactions between hierarchy and static constraints must be considered. [NIST RBAC FAQ, SSD and DSD components](https://csrc.nist.gov/projects/role-based-access-control/faqs)

### 11.2. Checking direct active roles can be insufficient

In a permission inheritance model, a single senior active role can carry both `course.submit` and `course.approve`.

Therefore, a check that merely forbids the active role list from containing both `COURSE_AUTHOR` and `COURSE_APPROVER` names is insufficient if a senior role combines both permissions.

The hierarchy and activation constraints must be designed so there is no path through a composite role to bypass separation requirements.

### 11.3. Separating sessions does not guarantee separating people

If the business requirement is "the person who submits a draft cannot approve that same draft," a user could submit in an author session and then open an approver session.

This constraint must check the actor's identity and the object's history, such as `submittedBy != approvingPrincipal`, according to the specific policy. Restricting active roles within a single session does not satisfy the full requirement.

Role hierarchy helps organize permissions; transaction-level or object-level constraints still need enforcement at the business execution point.

## 12. Changing the hierarchy is changing permissions

### 12.1. Computing the blast radius

If editing permissions of role q, identify:

```text
q
+ all senior roles reachable from q (that can reach q)
+ bindings and sessions that can use those roles
+ corresponding resource scopes
```

If adding or deleting edges, compare before-and-after effective permissions. A new edge can expand permissions for people whose assignments were never edited.

Useful preview information includes:

| Item | Question to answer |
|---|---|
| Added permissions | Who receives new capabilities, and in what scope? |
| Lost permissions | Which legitimate tasks might stop working? |
| Duty conflicts | Do any newly forbidden permission combinations appear? |
| Admin permissions | Does anyone indirectly gain ability to grant roles or edit policy? |
| Sessions and tokens | Until when can old permissions still be used? |
| Other grant sources | Does removal actually eliminate the effective permission? |

### 12.2. Publishing by version

An illustrative governance workflow is:

```text
create candidate configuration
    -> check structure and modifier permissions
    -> compute effective permission diff
    -> validate constraints
    -> approve according to impact level
    -> atomically publish policy version
    -> update caches and monitor
```

This is a design workflow for the IAM application in this lesson, not a requirement to run a tool or step through module creation.

Recorded decisions should tie to the policy version used. When investigating, distinguish current configuration from the configuration actually in force when the request occurred.

### 12.3. Revocation must check all sources

Deleting an edge does not achieve full revocation if the permission still comes from:

- Another inheritance branch.
- Permissions directly assigned to the senior role.
- Another binding held by the same user.
- An additional granting mechanism outside the role under review.
- Tokens, sessions, or caches still using old facts within the allowed validity window.

Determine whether the revocation goal is removing one grant source or ensuring a subject can no longer perform the action. These two goals require different verification steps.

### 12.4. Rollback does not reverse all impacts

Restoring an old hierarchy can restore permission configuration, but it does not recall exported data or automatically reverse actions performed while broad permissions were active.

Therefore, high-impact changes need previews, scoped rollout, and auditing. Do not treat the ability to roll back configuration as an excuse to skip permission analysis.

## 13. Who is allowed to edit hierarchy and assign roles?

At minimum, distinguish these capabilities:

```text
using a role's business permissions
assigning a role to a subject
editing a role's direct permissions
editing inheritance edges
editing authorization constraints
```

Someone allowed to edit the hierarchy can create a path to a privileged role without needing a "grant super admin" function. Thus, editing edges is a sensitive administrative action.

In a delegated administration mechanism, you can restrict:

- Which roles an administrator may assign or edit.
- Tenants and resource sets where administrative operations take effect.
- Maximum permission set permitted inside custom roles.
- Protected edges or roles.
- Approval and expiration requirements for privileged changes.

An administrator holding a permission does not prove they are allowed to grant that permission to others. Usage rights and delegation rights need separate policies.

Administrative checks must also evaluate derived permissions after the change. Blocking direct permission addition while allowing linking to a role containing that permission still leaves an escalation path.

## 14. Commonly confused concepts

| Concept | Primary relationship | Automatically means this lesson's role hierarchy? |
|---|---|---|
| Org chart | Who reports to whom | No; HR reporting lines do not imply permission containment |
| Resource tree | Files in folders, courses in tenants | No; resource scope inheritance is a different mechanism |
| Nested user groups | Members of one group belong to another | Depends on how the system maps groups to permissions |
| Composite role | Bundling multiple roles or capabilities | Must read the product's expansion and activation semantics |
| Role hierarchy | Inheritance relationship between roles | Yes, when defined per the model in use |
| ABAC rules | Conditions on subject, resource, environment | Can add restrictions; not a hierarchy edge on its own |

A purely additive hierarchy has no "senior inherits everything except permission X" simply by omitting direct assignment of X to senior. X still arrives from junior if an inheritance path exists.

If exceptions are needed, base roles can be redesigned or explicitly defined conditions and deny mechanisms can be used. When deny is introduced, do not keep applying a purely additive union formula as the final decision.

## 15. Verification scenarios during implementation

The table below uses the four-role hierarchy from the beginning of the lesson. Results assume no supplemental grants, no deny rules, and the same valid scope.

| Scenario | Expected outcome |
|---|---|
| Compute permissions of reader | Only `course.read` |
| Compute permissions of editor | Has read and edit, lacks export |
| Compute permissions of exporter | Has read and export, lacks edit |
| Compute permissions of steward | Has read, edit, export, and archive |
| Traverse two branches to reader | Read is set-unioned, not duplicated |
| User assigned only reader requests activating steward | Denied |
| Steward activated per this lesson's model | Has inherited permissions, not only archive |
| Tenant A editor requests edit in tenant B | Not granted via tenant A binding |
| Tenant A editor and tenant B reader | No tenant B editor appears |
| Add edge reader inherits steward | Rejected because it creates a cycle |
| Edge points to non-existent role | Candidate configuration is invalid |
| Two opposing updates based on the same version | Publishing mechanism prevents combining into a cycle |
| Remove edge from steward to editor | Loses edit while still reading via exporter |
| Remove one read source while another remains | Do not claim full revocation of read |
| Add permission to reader | Full preview of affected seniors |
| Create composite role carrying two conflicting duties | Constraints checked on derived permissions or roles per policy |

Verification properties can be added for the permission evaluator:

```text
Direct permissions of r are always in E(r).

If r >= q then E(q) is a subset of E(r).

Branch traversal order does not alter E(r).

Two paths to the same permission do not change the resulting set.

An invalid snapshot must not silently create extra permissions.
```

Subset properties apply to the purely additive permission inheritance model under discussion. When resource conditions, deny rules, or custom activation policies exist, the final decision must also be verified according to the system's semantics.

These are scenarios for learners to design tests during implementation; the lesson does not claim to have run tests against a specific IAM application.

## 16. Designing hierarchies that remain operable long-term

A manageable hierarchy starts from real responsibilities and stable, meaningful permission sets. Each edge must be able to explain why the senior role genuinely needs every permission it receives from the junior role.

When a relationship holds only for certain resources, a time window, or a specific workflow, express that condition in bindings and appropriate policies. Do not create a global edge to simulate a narrow exception.

Permissions must be viewed in both directions: what a role receives through its juniors, and which seniors, subjects, and scopes a change to that role reaches. This bidirectional traceability enables accurate granting, accurate revocation, and detection of privilege accumulation over time.
