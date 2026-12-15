# Permission assignment — Assigning permissions to roles in RBAC

## 1. Where does permission assignment sit in RBAC?

In Role-Based Access Control, systems organize access permissions through roles. A user is assigned roles matching their job; roles contain the permissions needed to carry out that job. **Permission assignment** is the relationship assigning permissions to a role: which operations on which resource types a role is allowed to perform.

For example, a learning platform has a `COURSE_EDITOR` role. This role might be assigned `course.read` and `course.update`, but not yet `course.publish`. Being assigned `COURSE_EDITOR` does not create publishing rights if the publish permission is not in that role's effective permission set.

Two relationships must be distinguished from the outset:

| Relationship | Question | Example |
| --- | --- | --- |
| User assignment, often written UA | Who is assigned which role? | Lan is assigned `COURSE_EDITOR` |
| Permission assignment, often written PA | Which permissions are assigned to a role? | `COURSE_EDITOR` has `course.update` |

Modifying UA typically changes the permissions of one or a group of assigned subjects. Modifying PA alters the content of the role and can affect every subject using that role, including through inheritance. Thus, adding a permission to a role is an access policy change, not just adding a configuration line.

NIST describes RBAC in terms of users, roles, permissions, assignment relationships, and roles activated in a session. In pure RBAC, users receive permissions through roles. Additional conditions may further restrict access. Reference: [NIST — Role Based Access Control FAQs](https://csrc.nist.gov/projects/role-based-access-control/faqs).

This lesson focuses on designing and managing PA in an IAM system: defining permissions, pairing permissions with roles, computing effective permissions, controlling changes, and delivering results to enforcement points. User-to-role assignment is mentioned only when needed to explain PA's impact.

## 2. A permission is an entitlement with clear business meaning

### 2.1. Permissions typically combine an action and a resource

A permission allows performing an operation on an object or object type. An application might name them:

```text
course.read
course.update
course.publish
enrollment.read
enrollment.manage
role.permissions.manage
```

The character string is merely an identifier chosen by the application. Dots, colons, or uppercase letters do not create authorization semantics on their own. Two systems with a permission named `course.read` can still apply different scopes; each system must define the meaning of its permission catalog.

A catalog entry should answer:

- What action does the permission allow, and which actions are excluded?
- Is the resource a specific object, an object type, or a parameterized scope?
- Are sensitive data, side effects, or privilege-expansion capabilities involved?
- Which endpoints, service methods, or jobs enforce this permission?
- Who is responsible for approving changes to the permission's meaning?

For instance, `course.update` might allow editing a draft without allowing publishing, deleting the course, or changing the owner. If an entity update API accepts those fields without checking separately, splitting permissions on paper does not protect the system.

### 2.2. Avoid overly broad or overly granular permissions

A permission like `manage.everything` is hard to align with the least privilege principle because editorial and operational duties cannot be separated. Conversely, creating a permission for every UI button can bloat the catalog without accurately reflecting business actions.

A feature may have multiple entry points: UI, REST API, batch jobs, and internal messages. If they all perform the same course-publishing action, there should be consistent permission semantics rather than each screen inventing an unrelated permission.

Variants like `course.read.summary` and `course.read.sensitive` are useful when two data tiers genuinely differ and need separate management. Do not split permissions just because two DTOs have different names.

### 2.3. Permissions do not imply containment on their own

In the illustrative catalog, `course.publish` does not automatically include `course.read`; `course.update` does not automatically include `course.delete`. If business logic requires permissions to go together, assign them explicitly or define intentional inference rules.

Similarly, a string `course.*` only works if the policy engine defines wildcards and matching semantics. An exact string comparison will not treat it as all course permissions. Wildcards can also accidentally cover sensitive permissions added in the future, so catalog changes require impact review.

## 3. Representing the PA relation and effective permissions

Let `U` be the set of users, `R` the set of roles, and `P` the set of permissions. One way to write the relations is:

```text
UA ⊆ U × R
PA ⊆ P × R

(Lan, COURSE_EDITOR) ∈ UA
(course.update, COURSE_EDITOR) ∈ PA
```

The element order in PA here is `(permission, role)`. In database or API design, column order may differ as long as the model and interpretation remain consistent.

For a session `s`, suppose `ActiveRoles(s)` has been verified as the set of roles the user is authorized to activate. In a model without hierarchy:

```text
DirectPermissions(r) = { p ∈ P | (p, r) ∈ PA }

SessionPermissions(s) = union of DirectPermissions(r)
                        for all r ∈ ActiveRoles(s)
```

For example:

```text
COURSE_EDITOR:   {course.read, course.update}
COURSE_REVIEWER: {course.read, course.publish}

If both roles are active:
    {course.read, course.update, course.publish}
```

Set union eliminates duplicates. Having two roles grant `course.read` does not double the strength of that permission. However, two distinct grant paths affect revocation: removing a permission from one role may not remove effective access if another role still grants it.

Do not assume every assigned role is active on every request. One system might auto-activate all eligible roles; another requires selecting or activating roles per session. Implementation semantics must be defined, especially for temporary privileges.

Having a permission in the effective set is also not enough to guarantee a request is permitted. The final decision may still require the right tenant, right resource, valid business state, and separation-of-duties constraints.

## 4. Designing a role–permission matrix

An illustrative matrix for a learning platform:

| Permission | COURSE_VIEWER | COURSE_EDITOR | COURSE_REVIEWER | ENROLLMENT_OPERATOR |
| --- | --- | --- | --- | --- |
| `course.read` | Yes | Yes | Yes | Yes |
| `course.update` | No | Yes | No | No |
| `course.publish` | No | No | Yes | No |
| `enrollment.read` | No | No | No | Yes |
| `enrollment.manage` | No | No | No | Yes |

This is an example policy choice, not a standard role set for every platform. The matrix describes direct assignments, with no inheritance. Permissions in the table must still be constrained by the scope to which the role is assigned and application resource conditions.

To build the matrix, start from duties: editors need to modify drafts, reviewers decide publication, enrollment operators handle registrations. Then map duties to the smallest sufficient permission set. Avoid copying all permissions from an administrative account and deleting items by guesswork.

IAM administration permissions such as assigning roles, editing PA, creating credentials, or altering identity federation config must be analyzed separately. They can create indirect privileges far larger than what the feature name suggests.

Separating `COURSE_EDITOR` and `COURSE_REVIEWER` does not by itself guarantee one person cannot self-publish content they authored. If that person holds both roles, policy still needs constraints at assignment, activation, or transaction level depending on the product's separation-of-duties requirements.

## 5. How does hierarchy propagate PA?

Suppose `SENIOR_EDITOR` inherits permissions from `COURSE_EDITOR`. Under this lesson's convention, a senior role receives permissions of a junior role:

```mermaid
flowchart BT
    V[COURSE_VIEWER: course.read] -->|propagates permissions up| E[COURSE_EDITOR: adds course.update]
    E -->|propagates permissions up| S[SENIOR_EDITOR: adds course.archive]
```

Then `SENIOR_EDITOR`'s effective permissions consist of its own plus those of lower roles reachable through inheritance. Do not infer inheritance direction from a `parent` table name or arrow direction without reading the system's convention.

A PA change on `COURSE_VIEWER` can affect `COURSE_EDITOR` and `SENIOR_EDITOR` users even without editing their role assignments. Before adding a sensitive permission to a widely inherited role, inspect all inheriting roles and affected subjects.

Hierarchies should reflect designed permission inheritance rather than copying an organizational title tree. A department head does not necessarily need every operational permission of every employee; dedicated oversight permissions may suffice.

When revoking `course.update` from a role, check whether the permission is still granted directly or through another branch of the hierarchy. In models with multiple inheritance paths, deleting one edge does not guarantee removing effective permission.

## 6. Binding permissions to tenants and resources

### 6.1. Identically named roles do not mean the same scope

A multi-tenant application may have `COURSE_EDITOR` in tenant A and tenant B. Someone assigned the role in tenant A does not automatically get to edit courses belonging to tenant B.

Scope can be represented by tenant-specific roles, a role template combined with scoped bindings, or another policy model. These are implementation choices, not a single structure mandated by RBAC. Whichever approach is chosen, the final decision must preserve the link between subject, role, and resource scope.

A dangerous mistake is flattening all bindings into a global authority set and losing tenant information. If an actor has `course.update` in A, checking "has string `course.update`" is insufficient to allow editing a course in B.

### 6.2. Scope within a tenant must also be clear

An instructor might only be allowed to edit assigned courses. Having a valid role in the right tenant is only a functional condition; the relationship to the course is an object-level condition.

Decision example:

```text
ALLOW update course if:
    actor is active
    AND has course.update via a role allowed active in this tenant
    AND course belongs to that exact tenant
    AND actor has an assignment relation accepted by policy
    AND course state permits updating
```

Resource owner, group scope, and object state must come from appropriate server sources. A client-sent `tenantId` or `ownerId` field can serve as a lookup input, not proof of permission.

### 6.3. Workloads also receive permissions by duty

A notification delivery service can use a role containing only the permission to read needed notification data. It does not need enrollment operations roles merely because it queries the same database.

Workload identities and credential lifetimes help verify the caller, but do not make overly broad permissions appropriate. PA for workloads must be reviewed like PA for user roles, including indirect privilege paths like accessing secrets or creating new credentials.

## 7. Minimal PA data model

An illustrative relational schema can separate the permission catalog and role-grant relationships. The DDL below uses common data types and should be adapted to the chosen DBMS:

```sql
CREATE TABLE iam_permission (
    permission_id VARCHAR(100) PRIMARY KEY,
    description VARCHAR(500) NOT NULL
);

CREATE TABLE iam_role (
    tenant_id VARCHAR(100) NOT NULL,
    role_id VARCHAR(100) NOT NULL,
    display_name VARCHAR(200) NOT NULL,
    policy_version BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, role_id)
);

CREATE TABLE iam_role_permission (
    tenant_id VARCHAR(100) NOT NULL,
    role_id VARCHAR(100) NOT NULL,
    permission_id VARCHAR(100) NOT NULL,
    PRIMARY KEY (tenant_id, role_id, permission_id),
    FOREIGN KEY (tenant_id, role_id)
        REFERENCES iam_role (tenant_id, role_id),
    FOREIGN KEY (permission_id)
        REFERENCES iam_permission (permission_id)
);
```

In this example, the catalog is shared application-wide while roles and PA are partitioned by tenant. The composite key ensures a PA row references the right role of the right tenant. Foreign keys enforce data integrity; they do not verify whether the entity issuing the SQL statement is authorized to grant that permission.

Primary keys prevent duplicate grants of the same permission to the same role in the same tenant. They do not prevent a role from receiving a dangerous permission set or receiving permissions outside an administrator's authority. Those conditions belong to permission governance workflows and policies.

The schema does not yet include UA, hierarchy, sessions, approvals, expirations, or audits. Do not infer that three tables represent full IAM. If temporary permissions exist, determine whether they attach to PA, user-role bindings, or activation state; each choice has different consequences.

In particular, granting a temporary PA to a shared role opens that permission to everyone using the role during that window. If only one employee needs a privilege for 30 minutes, usually the binding or activation mechanism for that specific employee should be considered instead of modifying a common role.

## 8. Java example: checking permissions through scoped roles

The following example uses Java 17 or later to illustrate functional permission checking. Bindings are already loaded by the server for the current request, verified as valid, and have active state determined. If the implementation has hierarchy, the data-loading layer has already expanded permissions according to the proper hierarchy and PA version.

```java
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class ScopedRbac {
    public enum Permission {
        COURSE_READ,
        COURSE_UPDATE,
        COURSE_PUBLISH
    }

    public record Actor(String subjectId, boolean active) {
        public Actor {
            Objects.requireNonNull(subjectId);
        }
    }

    public record RoleBinding(
            String subjectId,
            String tenantId,
            String roleId,
            boolean active,
            Set<Permission> effectivePermissions) {
        public RoleBinding {
            Objects.requireNonNull(subjectId);
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(roleId);
            effectivePermissions = Set.copyOf(effectivePermissions);
        }
    }

    public boolean hasPermission(
            Actor actor,
            String targetTenantId,
            Permission required,
            List<RoleBinding> bindings) {
        if (actor == null || !actor.active()
                || targetTenantId == null || required == null
                || bindings == null) {
            return false;
        }

        return bindings.stream()
                .filter(Objects::nonNull)
                .anyMatch(binding -> binding.active()
                        && actor.subjectId().equals(binding.subjectId())
                        && targetTenantId.equals(binding.tenantId())
                        && binding.effectivePermissions().contains(required));
    }
}
```

The enum is a small catalog for illustration, not a requirement that every application compile permissions into source code. Systems with dynamic catalogs can use stable permission IDs and validate IDs. Whether choosing enums or database records, the meaning of permissions still needs governance.

`Set.copyOf` creates a permission set that cannot be mutated through the original collection. Checking `subjectId` and `tenantId` keeps the link between the binding, the actor, and the scope. Without a valid binding containing the required permission, the result is `false`.

Suppose there are server-side bindings:

```text
Lan — tenant-A — COURSE_EDITOR — active
    permissions: COURSE_READ, COURSE_UPDATE

Lan — tenant-B — COURSE_VIEWER — active
    permissions: COURSE_READ
```

When checking `COURSE_UPDATE` for tenant A, the result is allow at the functional layer. The same permission for tenant B returns deny. Merging the two permission sets while dropping the tenant erases this distinction.

The code does not authenticate the caller, query PA, check expired bindings, verify allowed active roles, or resolve all SoD constraints. Those tasks belong to components that build the trusted context. `RoleBinding` is internal data; accepting an identically shaped object from a request body and passing it straight into this method would let clients self-declare permissions.

After checking functional permission, the service still needs object checks. For instance, `COURSE_UPDATE` in tenant A is insufficient if Lan is not assigned to the specific course or if the course is in a non-editable state.

Retrieve the resource's tenant from a controlled lookup result. Do not check permission using the request's `tenantId` and then update an entity loaded solely by ID without confirming the entity belongs to that tenant.

## 9. Who is allowed to change permission assignments?

### 9.1. Using a permission differs from distributing a permission

Someone holding `course.publish` is not automatically allowed to add that permission to someone else's role. Permission to perform a business operation and permission to manage PA are two distinct authorities.

Conversely, holding a permission named `role.permissions.manage` should not automatically allow editing every role and assigning every permission. Administrative policy must specify which tenants, which roles, and which permission sets the caller may grant or revoke.

An example administrative authorization policy:

```text
Tenant role administrator:
    Allowed to edit custom roles of their own tenant.
    Allowed to use an approved business permission catalog.
    Not allowed to edit platform roles or roles protecting IAM governance.
    Sensitive changes require the corresponding approval workflow.
```

This is an illustrative administrative policy. An organization may use a different administrative authorization model; the mandatory design point is that the scope of authority must be defined and enforced, not merely suggested by naming a role "admin."

### 9.2. The grantable set is not necessarily the currently held set

An administrator allowed to manage group configurations may have a separate `grantablePermissions` set. One should not mechanically deduce that "whichever permissions you hold, you can grant" or "if you manage roles, you can grant the whole catalog."

Both lines of reasoning can be wrong. A staff member permitted to view data to do their job should not necessarily be allowed to distribute that view permission. Someone administering access assignments might be allowed to grant specific business permissions that they themselves are not allowed to use to read data.

Administrative policy must inspect the outcome of a change. An administrator might not gain permissions immediately when editing a role, yet gain them afterward by assigning the role to themselves, adding themselves to a group, or activating an inherited role. Merely forbidding editing roles currently assigned to the caller does not cover all self-escalation paths.

### 9.3. Consider indirect recipients as well

Before adding `course.publish` to `COURSE_EDITOR`, determine:

- Which direct members does the role have, including users and workloads?
- Which groups or provisioning sources can bring additional subjects into the role?
- Which higher-level roles inherit the new permission?
- Would anyone simultaneously receive conflicting permissions after the change?
- Which tokens, sessions, or caches are currently using snapshots of the role?

If a role is used by thousands of people, adding a single permission can affect thousands of subjects. An operator selecting only one role row in the UI does not make the blast radius small.

## 10. A controllable workflow for changing PA

### 10.1. Describe changes as diffs

A change request should state the target role, tenant, current version, permissions added, and permissions removed. For example:

```text
Role:             COURSE_EDITOR
Tenant:           tenant-A
Expected version: 12
Add:              course.archive
Remove:           none
Business reason:  editors need to archive expired drafts
```

Do not look only at how long the new list is. Examine what the new permission does, whether it opens paths to read sensitive data or manage other permissions, and where the system enforces it.

If approvals are used, the approval decision must bind to the exact approved change: tenant, role, version, and permission set. Do not approve a request for `course.archive` and then apply a request modified to `role.permissions.manage`.

### 10.2. Check admin authority and integrity before writing

A processing flow may include:

1. Authenticate the caller and load administrative context from the server.
2. Locate the target role in the right tenant; verify whether the role is modifiable.
3. Verify permissions exist and fall within the managed scope.
4. Compute the post-change permission set, including hierarchy impacts and necessary constraints.
5. Verify approval if required by policy.
6. Persist the PA change and increment the version within the designed consistency boundary.
7. Record audit data and emit signals so enforcement points update permission data.

Do not return success merely because the PA insert statement ran. Administrative success must mean the valid change was stored per API semantics. If the system applies changes asynchronously, distinguish accepted, persisted, and effective states per the product contract.

### 10.3. Prevent concurrent changes from overwriting each other

Suppose two administrators both read role version 12. The first removes `course.publish`; the second adds `course.archive` by submitting the entire old permission set again. If the server replaces blindly, the second request can re-add the `course.publish` that was just revoked.

Optimistic concurrency can be used: require an expected version and accept the change only if the version still matches. Checking the version, modifying PA, and updating the version must sit inside a transaction or equivalent atomic mechanism. On conflict, return a result requiring the caller to re-read and evaluate the new diff.

Checking the version at the beginning of a request and writing at the end without protecting the interval between still leaves a race condition. Approval workflows and caches also need to tie to the right version; a role changed after approval may require re-evaluating the request.

## 11. Effective permissions, revocation, and other grant paths

### 11.1. Deleting a PA differs from removing all of a person's permissions

Suppose Lan receives `course.publish` from both `COURSE_REVIEWER` and `RELEASE_OPERATOR`. Removing the PA from `COURSE_REVIEWER` leaves the grant path via `RELEASE_OPERATOR` intact.

Distinguish the revocation target:

| Target | What must be checked |
| --- | --- |
| Role no longer directly contains the permission | Direct PA relation of that exact role |
| Role no longer has the effective permission | Both direct PA and all hierarchy paths |
| A person can no longer use the permission | All related roles/bindings, groups, supplemental grants, and activation states |
| A request is denied on a specific resource | Functional permission together with object conditions and restricting policies |

Products may add direct grants, ACLs, or explicit denies beyond pure RBAC. When they do, permission evaluation must follow the defined combination model. Do not assume a permission named `deny.course.publish` will automatically override `course.publish`.

### 11.2. Absence of permission and explicit deny are different

In the union-based calculation from earlier, a role not granting a permission simply means it does not create an allow path. Another role can still grant that permission. A "No" cell in the matrix is not a prohibition taking priority over all other roles.

If a system uses explicit deny, applicability conditions, scope, precedence or combining algorithms, and interaction with hierarchy must be clearly defined. This is additional policy engine semantics and should not be inferred from a minimal PA representation.

### 11.3. Changes in the permission store may not take effect immediately

An access token may carry an authority snapshot created before PA changed. A valid signature indicates the token was issued by the system's verification mechanism; it does not guarantee permissions inside the token match the latest PA state.

The application needs an appropriate synchronization approach: reading current permissions during handling, checking policy versions, managing session/token revocation, refreshing snapshots, or using bounded lifetimes. These mechanisms provide different guarantees. Short-lived tokens bound certain delays, but are not a promise of immediate revocation across every component.

For caches, a key containing only `roleId` can mix data across tenants. Tenant, role, PA version, and related hierarchy version may all be needed. Cache invalidation must account for inheriting roles and user snapshots that have aggregated permissions.

When a policy source fails, do not fall back to a broad permission set just to stay operational. Any use of stale snapshots, if permitted, must belong to a designed policy and meet revocation latency requirements.

## 12. Bringing PA to the right enforcement points

PA only works when permission decisions are enforced on actual execution paths. A complete catalog paired with an endpoint that only checks login still lets users invoke functions outside their permission set.

OWASP recommends least privilege, deny by default, and checking permissions on every request. In RBAC applications, these principles ensure PA is used consistently when protecting functions and resources. See [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

### 12.1. Role checks vs. permission checks

Checking a role like `COURSE_EDITOR` couples enforcement to a role name. Checking a permission like `course.update` couples enforcement to a business capability. The second approach generally lets multiple roles share a function without editing every endpoint when a new role is created.

However, changing the name of the check is not enough. Authorities must be computed properly from PA and scope, not taken from a client-supplied header. A library may require configuring the mapping between roles, permissions, and authorities; the application must understand that mapping before using it.

Do not assume a role named `ADMIN` holds all permissions or that a role name prefix creates inheritance. Such behaviors exist only if the policy or framework has been explicitly configured that way.

### 12.2. Cover all entry paths

Course editing may be invoked through REST APIs, imports, batch jobs, or message consumers. Each path must use the appropriate matching business semantics. If only the web controller checks `course.update` while the import job skips it, users can still modify data via import.

List, search, file download, and export APIs also need data-scope checks. Having `course.read` does not automatically grant downloading every course across every tenant. UI controls only help users see available functions; the server is where decisions must be enforced.

### 12.3. OAuth/OIDC does not complete local PA on its own

Signing in via OIDC helps the application receive and verify identity information per trust configuration. It does not determine which roles that person is assigned in a local tenant or which permissions local roles have.

An OAuth scope also does not automatically equal a permission in the application catalog. If mapped, issuer, audience, client, authorization scope, and corresponding local policy must be defined. Do not take a role claim from an untrusted source for a tenant and put it straight into effective permissions.

## 13. Auditing, reviewing, and verifying PA design

A PA change event should answer who changed it, which role and tenant, which permissions were added/removed, why, approval, and before/after versions. For example:

```text
event_type=ROLE_PERMISSION_ASSIGNMENT_CHANGED
actor_id=admin-14
tenant_id=tenant-A
role_id=COURSE_EDITOR
added_permission=course.archive
removed_permissions=[]
previous_policy_version=12
new_policy_version=13
approval_reference=approval-287
request_id=req-635
```

This is an illustrative log schema. Do not record credentials, tokens, or secrets in audits. Access to read and delete audit logs must also be controlled; someone allowed to edit PA is not automatically allowed to erase evidence of their changes.

Periodic reviews should examine both direct and effective permissions. A role that looks small in the PA table may receive many permissions via hierarchy. A role with few members can still be high-risk if it contains permissions to create credentials or edit policies.

During implementation, scenarios to verify include:

| Scenario | Expected outcome in illustrative policy |
| --- | --- |
| Role does not contain `course.publish`, no other grant path | Deny publishing |
| Has `course.update` in tenant A, resource belongs to B | Deny updating |
| Role assigned but not allowed active in session | Do not use that role as an access-granting path for the session |
| Senior role inherits a role with the permission | Effective permissions reflect the defined hierarchy |
| Remove permission from one role while another role still grants it | Permission may remain effective; do not report full revocation |
| Tenant admin requests editing a platform role | Deny if outside administrative scope |
| Permission ID does not exist in catalog | Reject PA change |
| Role change request uses an old version | Detect conflict under the designed concurrency mechanism |
| PA revoked while token/cache holds old snapshot | Behavior matches published and verified revocation limits |

Verification should cover decisions at the policy layer and final execution paths such as APIs, exports, or workers. Simply checking that a row exists in `iam_role_permission` does not prove real requests are allowed or denied properly.

## 14. Practical scenario

A platform has two tenants, A and B. Lan is assigned `COURSE_EDITOR` in A and `COURSE_VIEWER` in B. Minh is assigned `COURSE_REVIEWER` in A. Direct PA matches the matrix in Section 4 with no hierarchy.

First, determine Lan's functional permissions in each tenant and explain why you must not union permissions globally and use them across both tenants. Next, examine a proposal to add `course.publish` to `COURSE_EDITOR` in A:

1. Who gains additional publishing capability, directly or indirectly via current assignment mechanisms?
2. Does the change undermine the separation between editing and content review?
3. If only Lan needs the permission for 30 minutes, is modifying PA on a shared role the right scope?
4. Is the requester authorized to manage that permission on the target role, and who can approve?
5. Which sessions, tokens, and caches must see the new PA version?
6. If rolling back, is it guaranteed that other valid changes made afterward will not be overwritten?

Next, suppose `course.publish` is removed from `COURSE_REVIEWER`, yet Minh can still publish. Investigate layer by layer: does another role grant the same permission, is there hierarchy or supplemental grants, is the session using a stale snapshot, and does the endpoint actually check the permission or only check a role name?

Permission assignment governs the permission content of roles. Its value lies in linking responsibilities to clear permission sets, preserving scope when computing effective permissions, and controlling the impact every time a role changes.
