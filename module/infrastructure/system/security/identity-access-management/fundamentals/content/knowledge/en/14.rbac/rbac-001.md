# Role-Based Access Control

## 1. What problem does RBAC solve?

A document management application has thousands of users. Each person may need to read, create, edit, or archive documents. If an administrator had to assign individual permissions directly to each person, onboarding new employees, handling role transfers, and revoking permissions would become hard to track. Two people doing the same job could also easily end up with different permission sets due to manual operations.

**Role-Based Access Control — RBAC** is an access control model in which permissions are organized around roles. The system assigns permissions to a role, and then assigns the appropriate role to users. For example:

```text
Lan  → DOCUMENT_EDITOR → document.read, document.update
Minh → DOCUMENT_VIEWER → document.read
```

A role acts as an intermediary between an identity and a set of permissions. When responsibilities change, an administrator can change the assigned role; when the function of a role changes, the role's permission set is updated in a controlled manner.

RBAC belongs to the **authorization** problem. Authentication answers who the caller is; RBAC helps determine the permissions the caller receives from their roles. A successful sign-in, even through SSO and MFA, does not automatically grant permission to read every document or administer the system.

This way of organizing users, roles, and permissions is the foundation of the RBAC model described by NIST. Variants may add sessions, hierarchies, and constraints. [Reference: NIST — Role Based Access Control](https://csrc.nist.gov/projects/role-based-access-control).

## 2. Core components

### 2.1. User or principal

In the RBAC model, a user is an identity that is assigned roles. In IAM implementations, the entity receiving a role may be a human user, a service account, or a workload identity supported by the platform.

The application needs a stable identifier for this entity. Display names, department names, or email addresses should not be used arbitrarily as proof of permissions. For federated identities, the identity issued by a trusted provider must be mapped accurately to an application principal before resolving roles.

### 2.2. Permission

A permission represents the authority to perform an action on an object or a scope of objects. Common naming conventions in applications look like:

```text
document.read
document.create
document.update
document.archive
document.share
```

Permission names must be clear enough for policy designers to know what they allow. `document.update` might only allow editing regular content; it should not implicitly include transferring ownership, changing the organization, or modifying access control lists.

A string like `write` can be too broad if multiple operations have different levels of impact. Conversely, creating a permission for every UI detail often becomes unmanageable. The right boundary lies at each business action that needs independent control.

### 2.3. Role

A role is a named set of permissions serving a meaningful responsibility. For example:

| Role | Intended responsibility | Illustrative permission set |
|---|---|---|
| `DOCUMENT_VIEWER` | Reading documents | `document.read` |
| `DOCUMENT_EDITOR` | Editing content | `document.read`, `document.update` |
| `DOCUMENT_MANAGER` | Managing documents | Editor permissions, plus `document.archive`, `document.share` |

This is a sample policy for the application in this lesson. The name `MANAGER` carries no inherent security meaning beyond the permissions actually configured for it.

A role also does not necessarily match an HR job title. Someone with the title "Team Lead" does not therefore get to read payroll or manage encryption keys. If a system wants to map job titles to roles, the mapping rules and approval workflow must be explicitly defined.

### 2.4. Two assignment relationships

There are two distinct relationships:

```text
User Assignment       : user → role
Permission Assignment : role → permission
```

A user can be assigned multiple roles; a role can be assigned to multiple users. Likewise, multiple roles can contain the same permission.

These two relationships should not be collapsed into an unwieldy string column in the users table. Separating them allows answering both "who currently holds this role?" and "what actions does this role currently allow?".

```mermaid
flowchart LR
    U1[Lan] --> B1[Role binding in org-a]
    U2[Minh] --> B2[Role binding in org-a]
    B1 --> E[DOCUMENT_EDITOR]
    B2 --> V[DOCUMENT_VIEWER]
    E --> R[document.read]
    E --> W[document.update]
    V --> R
```

The role binding in the diagram is a scoped role assignment record. This is the implementation choice made for the multi-organization application in this lesson; the RBAC model does not require every product to use this exact table name or record structure.

## 3. From roles to an allow decision

In a simple model without hierarchy, the system can take the union of permissions from the roles currently in use:

```text
effectivePermissions = union of permissions of activeRoles

RBAC allows the action if:
  there exists an active role
  and that role contains the corresponding permission.
```

For example, Lan has two roles:

```text
DOCUMENT_VIEWER → {document.read}
DOCUMENT_EDITOR → {document.read, document.update}
```

The combined permission set is `{document.read, document.update}`. Adding a role that does not contain `document.update` does not remove the update permission provided by the editor role.

This is the union-based granting semantics used in the example. Adding a permission named `DENY_UPDATE` does not automatically create a negation mechanism. If a product supports explicit deny rules, how allow, deny, and constraints are combined must be defined separately; precedence must never be inferred from role names.

### RBAC checks must be tied to a resource

Suppose Lan is an editor in `org-a`. The conclusion "Lan has `document.update`" still needs to be placed in scope:

```text
subject  = Lan
resource = document doc-18 belonging to org-a
action   = document.update
```

If the resource changes to a document in `org-b`, the role in `org-a` must not be used to grant permission. If documents in `org-a` also have privacy rules by project or owner, those conditions must be checked as well.

An illustrative expression for an application with additional conditions is:

```text
allow = account_active
        AND role_binding_effective
        AND role_binding_in_scope
        AND role_grants_permission
        AND resource_conditions_satisfied
```

RBAC contributes the role-based portion of authorization. Other conditions must be explicitly enforced if required by business logic; they do not appear automatically just because the system has a roles table.

## 4. Assigned roles and active roles in a session

Roles assigned to a user do not necessarily have to be activated simultaneously in every session. A person may hold both regular operational permissions and administrative permissions, yet choose to use only the day-to-day permission set during a working session.

For example:

```text
assignedRoles(Lan) = {EMPLOYEE, PRIVILEGED_OPERATOR}

Session A: activeRoles = {EMPLOYEE}
Session B: activeRoles = {PRIVILEGED_OPERATOR}
```

In the basic model, activated roles must belong to the set of roles the user is authorized to use. If there is a role hierarchy, the system must also resolve roles authorized through the hierarchy according to the chosen rules.

When activating high privileges, the application may require an additional authentication step, a business justification, or a short duration. These are mechanisms added around role usage, not automatic consequences of RBAC.

A valid session must also not retain a recently revoked role indefinitely. The processing mechanism must consult current role assignment data or apply appropriate expiration, invalidation, and session update policies.

The concepts of role assignment, role activation, and authorization are explained in NIST's RBAC FAQs. [Reference: NIST — RBAC FAQs](https://csrc.nist.gov/Projects/role-based-access-control/faqs).

## 5. Role hierarchy and constraints

### 5.1. Role hierarchy

If a policy specifies that `DOCUMENT_MANAGER` inherits the permissions of `DOCUMENT_EDITOR`, and editor inherits viewer, it can be expressed as:

```text
DOCUMENT_MANAGER
  inherits permissions of DOCUMENT_EDITOR
    inherits permissions of DOCUMENT_VIEWER
```

In this example, the manager receives read and update permissions through inheritance. The inheritance direction must be stated clearly; a diagram with arrows but no direction explanation easily leads implementers to interpret it backward.

A permission hierarchy is not a mandatory mirror of an organizational chart. A director does not necessarily need all technical permissions of a database administrator. Creating a role above all other roles merely to reflect rank can grant far more permissions than the job requires.

The system also needs cycle detection in the hierarchy and full transitive permission evaluation. Checking only directly attached permissions while ignoring inherited ones can produce inconsistent results across components.

### 5.2. Separation of duties

Suppose a payment workflow has two roles:

```text
PAYMENT_PREPARER → creates payment requests
PAYMENT_APPROVER → approves payment requests
```

A static constraint can forbid assigning both roles to the same person simultaneously. A dynamic constraint can allow the person to be assigned both, while forbidding simultaneous activation within a single session according to the chosen model.

However, forbidding simultaneous activation is not enough to guarantee "the creator cannot approve their own request." That person could switch sessions or switch roles between the two steps. A per-request rule needs to compare the creator identity and the approver identity on the business object itself.

This shows that role constraints and transaction constraints address different aspects. When the requirement is two independent people, it cannot be replaced by two role names used alternately by one person.

### 5.3. Limits and time bounds on role assignments

An application can add limits on how many people may hold a role, validity periods, or approval conditions. For example, a privileged operations role is only valid during an on-call shift and must be granted by an authorized person.

These conditions must be stored and enforced. An `expiresAt` field in the database has no effect on revoking permissions if every authorization query ignores it.

## 6. Designing scoped roles in a multi-organization system

A multi-organization SaaS application should not store only:

```text
Lan → DOCUMENT_EDITOR
```

Because that record does not indicate where the role takes effect. A clearer scoped structure is:

```text
principal = Lan
role      = DOCUMENT_EDITOR
scopeType = ORGANIZATION
scopeId   = org-a
```

Lan can simultaneously be an editor in `org-a` and a viewer in `org-b`:

| Principal | Role | Scope |
|---|---|---|
| Lan | `DOCUMENT_EDITOR` | `org-a` |
| Lan | `DOCUMENT_VIEWER` | `org-b` |

When Lan edits a document, the service must retrieve the document's organization from authoritative data and then find matching role bindings. Do not use an editor role from just any organization to authorize every document.

A `tenantId` parameter in the URL or header may indicate the scope the caller wants to use, but it does not prove they are allowed to use that scope. The document metadata, role binding, and verified context must be consistent.

A scope can also be a project, workspace, or another resource collection. If there is a parent–child relationship between scopes, it must be defined whether permissions at the parent scope apply down to children. Do not automatically treat every organization-level role as a role across every project.

### A conceptual storage model

| Data group | Illustrative key fields | Purpose |
|---|---|---|
| Role catalogue | `roleId`, `roleKey`, description | Defines the meaning of a role |
| Role permissions | `roleId`, `permissionId` | Determines which actions the role grants |
| Role bindings | `principalId`, `roleId`, `scopeType`, `scopeId` | Assigns a role to the right identity in the right scope |
| Lifecycle data | status, expiration, approver | Determines whether a role assignment record is still effective |

Foreign keys and unique constraints need to prevent orphaned records or unwanted duplicate assignments. If organizations can define custom roles, both the role ownership scope and the set of permissions that role may contain must be protected.

## 7. Java illustration: organization-scoped RBAC

The following code uses Java 17 syntax with no framework dependencies. It illustrates a simple policy: within the same organization, a viewer can read; an editor can read and update; a manager additionally gets share and archive permissions.

In the example, `currentBindings` are the effective role bindings the server has resolved for the principal. All of these bindings are used during evaluation. The example does not yet implement session-based active role selection, hierarchy, or separation of duties.

```java
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

public final class TenantRbac {
    public enum Permission {
        DOCUMENT_READ,
        DOCUMENT_UPDATE,
        DOCUMENT_SHARE,
        DOCUMENT_ARCHIVE
    }

    public enum Role {
        DOCUMENT_VIEWER,
        DOCUMENT_EDITOR,
        DOCUMENT_MANAGER
    }

    public record RoleBinding(UUID tenantId, Role role) {
        public RoleBinding {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(role);
        }
    }

    public record Principal(
            UUID id,
            boolean accountActive,
            Set<RoleBinding> currentBindings) {
        public Principal {
            Objects.requireNonNull(id);
            currentBindings = Set.copyOf(currentBindings);
        }
    }

    public record DocumentFacts(UUID id, UUID tenantId) {
        public DocumentFacts {
            Objects.requireNonNull(id);
            Objects.requireNonNull(tenantId);
        }
    }

    private static final Map<Role, Set<Permission>> GRANTS = Map.of(
            Role.DOCUMENT_VIEWER,
            Set.of(Permission.DOCUMENT_READ),
            Role.DOCUMENT_EDITOR,
            Set.of(Permission.DOCUMENT_READ,
                    Permission.DOCUMENT_UPDATE),
            Role.DOCUMENT_MANAGER,
            Set.of(Permission.DOCUMENT_READ,
                    Permission.DOCUMENT_UPDATE,
                    Permission.DOCUMENT_SHARE,
                    Permission.DOCUMENT_ARCHIVE)
    );

    public static boolean permits(
            Principal principal,
            DocumentFacts document,
            Permission required) {
        if (principal == null || document == null || required == null) {
            return false;
        }
        if (!principal.accountActive()) {
            return false;
        }

        return principal.currentBindings().stream()
                .filter(binding -> binding.tenantId()
                        .equals(document.tenantId()))
                .anyMatch(binding -> GRANTS
                        .getOrDefault(binding.role(), Set.of())
                        .contains(required));
    }
}
```

The decision point lies in filtering bindings by the document's organization before looking up permissions. The same principal holding roles across multiple organizations is still evaluated separately for each resource.

`DOCUMENT_MANAGER` is declared with its full set of permissions in the map. The code does not implement an inheritance tree; the manager containing the editor's permissions here is the result of explicit configuration.

Immutable structures help prevent a piece of code from accidentally mutating a permission set after object creation. They do not validate the data source. The server must still construct `Principal` from an authenticated identity and authoritative role bindings; `DocumentFacts` must come from the resource store, not be accepted verbatim from client JSON.

The required permission is determined by the server's business logic. If a service branch is archiving a document, it must require `DOCUMENT_ARCHIVE`, even if the client sends a field carrying the value `DOCUMENT_READ`.

The code only illustrates an organization-scoped RBAC decision. If an organization has private documents, this policy currently lets a viewer read every document in that organization; object-level conditions must be added if actual requirements are narrower.

## 8. Role administration is a privileged surface

### 8.1. Assigning roles is also an action that must be authorized

You should not protect business APIs while leaving an admin endpoint that updates roles based on client-supplied data. Someone permitted to edit their profile name must not be able to add `DOCUMENT_MANAGER` to their own account.

For a role assignment request, you must determine:

```text
who is assigning;
to which principal;
which role is being assigned;
in which scope the role is effective;
which roles the assigner is allowed to grant in that scope;
whether approval, expiration, or conflict-of-duty checks are needed.
```

Someone authorized to manage members of `org-a` is not automatically allowed to grant platform-wide admin roles. Being able to use a role also does not mean having the right to assign that role to others.

If the application supports delegated administration, the exact set of grantable roles must be defined separately. Do not merely check a generic flag like `canManageUsers` and then allow the caller to pick any role in the catalogue.

### 8.2. Modifying a role definition affects many people

Assigning a role to one user changes that user's permissions. Adding a permission to a role can change the permissions of everyone holding that role, as well as any roles that inherit from it.

For example, adding `document.share` to `DOCUMENT_VIEWER` gives all viewers within the applicable scope a new action. The role name remains viewer, so an admin UI or auditor might fail to notice the privilege increase if they only look at the name.

Therefore, changes to role definitions should support inspecting before-and-after permission sets, assessing affected identities, and recording an approval trail when required. The role catalogue is part of the security policy, not just display data.

### 8.3. Mapping groups or claims to roles

An application can map groups in an identity system to internal roles. For example:

```text
verified group: finance-document-editors
  → internal role: DOCUMENT_EDITOR
  → configured scope: org-a
```

Mapping rules must specify the identity source, group meaning, and scope. Do not automatically treat any claim named `admin` from any issuer as an application administrator.

If multiple services have roles with the same name, the application or permission domain context must be preserved. `ADMIN` of a reporting application does not automatically become `ADMIN` of the account management system.

## 9. Role lifecycle and revocability

RBAC helps standardize permission granting, but it is only useful when personnel and responsibility changes are reflected in permission data.

| Event | What needs to be determined in the application |
|---|---|
| Member onboarding | Minimal role, right organization, approver |
| Role transfer | New roles to add and old roles to remove |
| Temporary assignment | Expiration, end conditions, supplemental permissions |
| Leaving the organization | Revoking bindings, handling active sessions and pending tasks |
| Modifying a role | Affected identities and resulting inherited permissions |
| Periodic review | Whether permissions are still needed, bindings lacking a business owner |

A common operational mistake is that when a user transfers positions, the system only adds new roles without removing old ones. After several team transfers, the permission set becomes the union of many jobs the user no longer performs.

Revoking a role also does not guarantee revoking a permission. If that permission is still granted through another role or through hierarchy, the user can still perform the action. Reviews should trace the effective sources of permissions, not only look at a single recently deleted binding.

### Tokens and caches can hold stale state

If the application embeds a role list in a token or caches authorization results, database changes may not be reflected immediately on the next request. The system needs clear targets: within how long must revoked permissions stop taking effect, and by what mechanism?

Options may include short lifetimes, permission version checks, session invalidation, or live lookups on sensitive operations. The choice depends on architecture and revocation requirements; one cannot infer that "deleting a role in the database" means every old token immediately stops working.

Decision caches must also not be keyed solely by `principalId`. Permissions also depend on the resource, action, scope, and permission data version. Caching the result of a read request in `org-a` and reusing it for a share operation in `org-b` is wrong even though the principal has not changed.

For background tasks, it must be defined whether execution runs under a workload identity or on behalf of a user, and whether permissions are evaluated at submission time or execution time. A workload's strong role should not accidentally bypass the limits of the represented user.

## 10. Where should RBAC be enforced?

Policies must be enforced along the execution path that can read data or cause side effects. Hiding a button in the UI helps users understand what they can do, but it does not block requests sent directly.

A gateway can block access to a group of endpoints. Services typically still need to check specific resources, organizations, and business rules. In particular, the same action may be invoked from a REST API, a consumer, or a scheduled job; every entry point must be subject to appropriate controls.

Role strings should not be scattered across the codebase:

```java
// Illustrates a check style that easily becomes hard to maintain.
if (roles.contains("EDITOR") || roles.contains("MANAGER")) {
    // perform a business operation
}
```

If multiple endpoints independently list accepted roles, adding a new role easily causes one place to lack permissions while another has too many. A policy layer using business permissions can centralize the role–permission mapping and keep checks consistent.

Centralizing policy does not mean every request only needs to check roles once at login. Each operation must be evaluated against the relevant resource and facts at the time of use.

If permission data is unreachable, do not treat that as an unrestricted permission list. When authorization cannot be confirmed, the operation should be blocked; logs can distinguish an operational error from a normal deny decision.

OWASP recommends applying least privilege, deny by default, and checking permissions on every request that needs protection. These principles must still be enforced when an application uses RBAC. [Reference: OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

## 11. When RBAC needs to be combined with other models

RBAC fits well when many people share relatively stable responsibilities: reader, editor, manager, intake staff, or reviewer.

Difficulty arises when trying to express every combination of conditions as a separate role:

```text
EDITOR_ORG_A_PROJECT_17_OWNER_ONLY_WORK_HOURS
EDITOR_ORG_A_PROJECT_18_OWNER_ONLY_WORK_HOURS
EDITOR_ORG_B_PROJECT_21_OWNER_ONLY_WORK_HOURS
```

The number of roles can grow by the cross-product of organizations, projects, data types, and environmental conditions. Administrators then struggle to understand the differences, and changing one condition requires editing a slew of roles.

You can keep roles at the responsibility level and express other boundaries via binding scopes, attributes, or relationships:

| Requirement | Policy component that can be used |
|---|---|
| Who may perform the edit action? | Role granting `document.update` |
| In which organization is the role effective? | Role binding scope |
| Does the document belong to a project the caller participates in? | Project membership relationship |
| Is the document frozen? | Resource state attribute |
| Did the session satisfy step-up authentication? | Access request context |

This is the division chosen for the example, not a mandatory formula for every product. One RBAC system may model permissions at the specific-object level; another may use ABAC or a relationship-based model to express the same requirement more effectively.

When combining models, you must specify which conditions are mandatory. If a user must have both the permission and project membership, the combination operator is `AND`. Using `OR` would allow someone meeting only one of the two conditions to pass the check.

## 12. Auditing and policy verification

### 12.1. Recording the reason for granting access

To investigate a decision, you should be able to answer:

```text
which principal made the request;
which resource was accessed;
which action or permission was checked;
which role binding and scope granted the permission;
which version of the policy or role definition was applied;
whether the result was allow, deny, or evaluation error.
```

There is no need to log access tokens, secrets, or full document contents to explain an RBAC decision. Authorization audit trails must also be protected because they can reveal organizational structure and privileged identities.

In addition to access decision logs, administrative changes must be tracked: who assigned a role, who revoked it, who edited a role's permissions, which scopes were affected, and why. The two log types serve different questions.

### 12.2. Verification matrix for the Java example

Suppose Lan is an editor in `org-a` and a viewer in `org-b`. The following scenarios help verify permission mapping and scoping:

| Request | Expected result per example |
|---|---|
| Read a document in `org-a` | Allow |
| Update a document in `org-a` | Allow |
| Share a document in `org-a` | Deny because editor lacks share permission |
| Read a document in `org-b` | Allow |
| Update a document in `org-b` | Deny; editor in `org-a` does not apply |
| Read a document in `org-c` | Deny because there is no matching binding |
| Lan's account is disabled | Deny even though bindings remain |
| No role bindings present | Deny |

If the application adds hierarchy or session-based role selection, verification must also cover transitive permissions, inactive roles, and conflict constraints. If there is object-level private data, add scenarios with the same role and same organization but different documents.

A role definition change should be compared against the agreed permission matrix. If adding a permission enables multiple groups of people to perform a new action, that outcome must be an intentional change.

## 13. Applied exercise

Design permissions for a payment request management application involving three responsibilities: preparer, approver, and auditor. Each request belongs to an organization. Preparers can create and edit drafts; approvers can approve eligible requests; auditors only read history.

Perform the following tasks:

1. Name business-aligned permissions and build a role–permission table.
2. Represent a person being a preparer in `org-a` but only an auditor in `org-b`.
3. Choose how to enforce the requirement "cannot self-approve a request one created."
4. Describe what happens to an existing session when an approver has their role revoked.
5. Determine who is permitted to grant the approver role and within what scope.

When analyzing, note that permission to edit a draft does not imply permission to edit an approved request. A role grants a business capability; the object's state can still restrict when that capability may be used.

For the no-self-approval requirement, splitting into two roles is not enough if one person can hold both. An appropriate identity-based rule per request or a stronger constraint matching the organization's exact requirement is needed.

The resulting design should allow tracing a permission from the action to be performed, through the permission and role, to the binding for the right identity in the right scope. That traceability supports verifiable granting, revocation, and auditing based on concrete data.
