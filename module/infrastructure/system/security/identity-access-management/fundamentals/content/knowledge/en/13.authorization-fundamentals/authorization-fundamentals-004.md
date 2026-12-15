# Role — Roles in Authorization

## 1. A role is a unit for organizing permissions

A role represents a group of permissions tied to a responsibility in a system. Rather than granting individual permissions to each account, the system defines roles such as profile viewer, work-info editor, or identity administrator, and assigns appropriate roles to subjects.

In the RBAC model, two foundational relationships are assigning users to roles and assigning permissions to roles. The model also includes the concept of activating roles within a session. These concepts are presented in NIST's RBAC model documentation; the project page is now archived for historical reference rather than current product documentation. [Source: NIST, Role Based Access Control FAQs](https://csrc.nist.gov/projects/role-based-access-control/faqs).

For example, an HR specialist needs to read profiles and edit work information. If 50 people share that responsibility, assigning an approved role helps the IAM team manage access more consistently than manually picking dozens of permissions per person.

A role does not prove a user's identity. Authentication establishes the subject context; authorization uses roles along with other conditions to decide what the subject may do. Logging in with MFA also does not automatically grant an administrative role.

## 2. How does a role differ from permission, group, and scope?

| Concept | Question to answer | Example |
| --- | --- | --- |
| Subject | Who or which workload is requesting? | Account `u-104`, HR sync service |
| Permission | Which action is allowed? | `profile:work-info:update` |
| Role | Which permissions go with a responsibility? | `HR_EDITOR` |
| Group | Which subjects are grouped by a criterion? | Southern branch HR group |
| Assignment scope | Where is the role effective? | Tenant A, department D1, or a project |
| Policy or constraint | What other conditions must hold? | Cannot self-approve one's own request |

A group can be mapped to a role, but the two concepts are not identical. A directory group “HR Department” describes a set of people; the `HR_EDITOR` role describes permissions tied to an application responsibility. Not every member of HR needs permission to edit the same kinds of data.

Similarly, an organizational job title like “department head” is organizational data, not a fixed technical permission set across all services. The application must explicitly define which titles or organizational relationships lead to which permissions and in which scope.

In this lesson, “assignment scope” is the resource scope applied to a role assignment. It does not implicitly mean the same thing as an OAuth `scope` parameter. Even if an OAuth token carries a scope to access an API, the system must still understand the subject, permissions, and resource scope per the service's contract.

## 3. The Subject → Role → Permission model

The basic relationship can be represented as follows:

```text
An ── assigned ──> HR_EDITOR
                     ├── profile:basic:read
                     └── profile:work-info:update

Binh ─ assigned ──> HR_VIEWER
                     └── profile:basic:read
```

One role can be assigned to many subjects. One subject can also be assigned many roles. A role name is an identifier for a policy-defined permission set, not a keyword with innate power.

If an application only stores the string `ADMIN` without defining what it can do, that role does not yet form a verifiable authorization model. Likewise, naming a role `SUPER_ADMIN` does not make the framework automatically understand that it inherits all permissions.

Conceptual data model:

```text
role
  id
  code
  description
  owner
  status
  policy_version

role_permission
  role_id
  permission_code

subject_role_assignment
  subject_id
  role_id
  scope
  valid_from
  valid_until
  status
  approved_by
```

These fields illustrate management responsibilities, not a mandatory schema. Distinguish editing a role definition from assigning a role to a person: adding a permission to a role can change the rights of all subjects currently assigned that role.

## 4. Role design example for an HR portal

A hypothetical HR portal has the following responsibilities. “Yes” indicates the permission belongs to the role; every decision remains subject to scope and relevant conditions.

| Role | Read basic profile | Edit work info | View payroll data | Manage role assignments |
| --- | --- | --- | --- | --- |
| `EMPLOYEE` | Yes, within self scope | No | Not via this permission | No |
| `HR_VIEWER` | Yes, within granted scope | No | No | No |
| `HR_EDITOR` | Yes, within granted scope | Yes, within granted scope | No | No |
| `PAYROLL_VIEWER` | Per separately approved permission | No | Yes, within granted scope | No |
| `IAM_ADMIN` | Not implicitly granted | No | No | Yes, within delegation bounds |

This example intentionally separates identity administration from payroll data access. Someone assisting with granting permissions does not necessarily need to read all data of the people they support.

The `EMPLOYEE` role here does not include every self-service feature a real product might offer. If editing contact addresses or viewing one's own payslips is needed, the design team adds appropriate permissions and rules; do not infer from the name “employee” that all such permissions already exist.

`IAM_ADMIN` is also not permitted to assign any role to anyone. Assignment management must know which tenants the administrator may manage, which roles they may assign, and whether approval is required. An overly broad administrative permission can become a self-escalation path.

## 5. Role assignments must be scoped

Consider two assignments:

```text
An → HR_EDITOR → tenant A, department D1
An → HR_VIEWER → tenant A, department D2
```

An can edit work information in D1 and only view granted profiles in D2. You must not flatten all of An's roles into an unscoped set and conclude An has permission to edit every profile in tenant A.

A profile update request must evaluate at minimum the following relationships:

```text
subject is active
    AND assignment is valid
    AND role has permission for the action
    AND assignment covers the target tenant and resource
    AND business constraints are satisfied
```

The resource's tenant and department must come from trustworthy data. If the client sends `departmentId=D1` while the actual profile belongs to D2, the backend must not use the client's claim to allow the update.

A tenant A admin role does not automatically become a tenant B admin role. When the same person participates in multiple organizations, assignments must preserve the binding between subject, role, and corresponding scope.

Scope is also not merely a UI filter. Detail read, update, export, search, and bulk-processing APIs all need appropriate scoping. One overlooked endpoint can let someone with a legitimate role access the wrong data.

## 6. Multiple roles, inheritance, and conflicts

In a simple model with only allow permissions, valid roles can contribute permissions via set union. However, when scope, conditions, or deny rules exist, you cannot simply merge permission strings and discard the rest.

For example, An holds `HR_EDITOR` in D1 and `HR_VIEWER` in D2. Merging permissions globally loses the fact that one permission applies only in D1. Decisions must preserve the assignment source or an effective-permission representation carrying the same meaning.

A role hierarchy is an explicitly defined permission-inheritance relationship. In the HR portal, one might choose `HR_EDITOR` to inherit read rights from `HR_VIEWER`, but its impact and scope must be verified. Do not infer hierarchies from job titles or org charts.

If a product has explicit deny, policy combining rules must be defined: does deny take precedence, what scope applies, and how are conflicts resolved? Basic RBAC does not define a universal precedence rule across all systems that have allow and deny.

Do not resolve conflicts by picking the “highest” role alphabetically. Effective permissions must derive from relationships and policies, not string sorting.

## 7. Separation of duties and privilege activation

Not every set of roles should be freely combinable. For example, someone submitting a permission request should not self-approve that request. Some organizations also prohibit the same person from simultaneously holding two conflicting roles.

Distinguish between:

- Assignment-time constraints: preventing simultaneous assignment of roles not permitted to coexist on one subject.
- Activation- or usage-time constraints: a person holding multiple roles must still choose a role or satisfy conditions for a specific session or transaction.

NIST's RBAC documentation distinguishes static separation of duty and dynamic separation of duty, as well as activating a subset of assigned roles in a session. [Source: NIST, RBAC Model Components](https://csrc.nist.gov/projects/role-based-access-control/faqs).

For privileged roles, an assignment alone may be insufficient for immediate use. Policy may require time-bounded activation, business justification, approval, or sufficiently fresh MFA. These conditions must be checked by the backend, not merely documented in user guides.

Successful re-authentication does not create an unassigned role. Conversely, holding a privileged role does not automatically satisfy required MFA levels across all of a subject's sessions. Authorization and authentication assurance are two dimensions that must work together.

## 8. Where are roles checked in a request?

A processing flow might proceed as follows:

```text
Verify credentials or session
        ↓
Identify valid subject and tenant
        ↓
Retrieve effective assignments and role definitions
        ↓
Determine actual resource, action, and scope
        ↓
Evaluate permissions and constraints
        ↓
Allow or deny before reading or modifying protected data
```

OWASP recommends least privilege, deny by default, and checking permissions on every request. Successful login or knowing a resource identifier does not replace authorization checks. [Source: OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

A path like `/admin/**` can use roles to block access broadly, but specific resources still need permission checks at the appropriate layer. Someone holding an admin role for one scope must not pass through `/admin` and read every tenant.

Likewise, hiding an “Edit” button improves UX, but direct requests must still be denied when permissions are lacking. Do not use hard-to-guess UUIDs as a substitute for object-level authorization.

If another service or background job invokes the same business logic, clarify under which identity it acts and what permissions are delegated. Do not assume an internal call bypasses scope and privilege controls.

## 9. Example with Spring Security

In Spring Security, `hasRole('HR_EDITOR')` in the default configuration checks the authority `ROLE_HR_EDITOR`; `hasAuthority(...)` checks the exact provided authority value. To use method annotations, enable method security and invoke through a Spring-protected component. [Source: Spring Security, Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html).

Configuration example:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
```

An illustrative method can check the role broadly:

```java
@PreAuthorize("hasRole('HR_EDITOR')")
public void updateWorkInfo(UUID profileId, WorkInfoPatch patch) {
    workInfoService.updateWithinAuthorizedScope(profileId, patch);
}
```

This is an excerpt showing check placement, not a complete service. `workInfoService` must actually determine the current subject, read resource metadata from a trusted source, and verify that an assignment covers the action, tenant, and department. A method name does not create scope control.

Another design maps roles to permission authorities and uses expressions:

```java
@PreAuthorize("hasAuthority('profile:work-info:update')")
```

This approach still requires scope at the authorization decision layer. If an authority holds only the permission name without scope, do not assume the annotation provides object-level authorization.

The framework does not automatically load business role–permission relationships from role names alone. The component constructing `Authentication` or the authorization service must hold managed mappings. Also verify internal calls within beans and other endpoints so none inadvertently bypass configured protections.

## 10. Assignment lifecycle and permission changes

A role assignment should tie to a business need, have an accountable owner, and be revocable. In the HR portal, the lifecycle can look like:

```text
Request permission grant
    ↓
Check responsibility, scope, and duty conflicts
    ↓
Approve if required
    ↓
Assignment active for permitted duration
    ↓
Review, modify, or revoke when need ends
```

When a user transfers departments, evaluate old permissions before adding new ones. Only adding roles on each job change causes privilege accumulation.

An expired assignment must no longer count in permission decisions, even if a cleanup job has not deleted the record. Disabled roles or permissions removed from a role must also be reflected according to the system's update mechanism.

Changing a role definition has a different blast radius than revoking one person's role. Before adding a sensitive permission to a widely used role, identify which subjects and assignments will inherit the new capability.

Audit logs should record requester, approver, role, scope, timestamp, reason, and change. Do not log raw credentials or tokens just to prove an assignment action occurred.

## 11. Roles in sessions, tokens, and identity federation

A token or session may carry a snapshot of roles at issuance time. If an assignment is later revoked, the token's signature may remain cryptographically valid. That does not prove the old role is still permitted by the organization.

The system must decide how permissions update: query current state, use permission versioning, invalidate sessions or tokens where supported, or accept a defined latency window. Do not write “role revoked” in a database and assume every API immediately knows.

In SSO/OIDC, roles or groups sent by an IdP may be used only after verifying source and mapping contracts. A role named `admin` at the IdP is not implicitly an admin across the entire application. Examine issuer, target application, tenant, and allowed mappable values.

Do not trust roles in request bodies, self-edited cookies, or decoded-but-unverified token payloads. Also do not let self-service profile fields like display title become effective roles without an authorization process.

Workload identities can also be assigned roles. Workload assignments should reflect the service's tasks with appropriate scope, rather than using an employee's admin role or copying a user session to run automation.

## 12. Naming and avoiding role explosion

Role names should reflect stable responsibilities, while descriptions should state permissions, permitted scopes, and policy owners. Overly generic names like `POWER_USER`, `LEVEL_9`, or `ADMIN_2` make it hard for grantors to know what they are actually allowing.

Avoid creating a new role for every combination of user, department, and resource if it can be expressed with scoped assignments. Example:

```text
Hard to manage at scale:
HR_EDITOR_D1_TENANT_A
HR_EDITOR_D2_TENANT_A
HR_EDITOR_D1_TENANT_B
...

Another representation:
role = HR_EDITOR
assignment.scope = tenant A, department D1
```

This is a modeling choice, not a rule forbidding all specialized roles. A genuinely distinct responsibility or workflow may need a distinct role. The point is not to encode every independently changing detail into the role name.

When decisions also depend on resource relationships, profile state, or subject attributes, roles can combine with ABAC or relationship checks. For instance, “approve requests of employees on one's team” is not solved solely by every team lead holding the string `MANAGER`.

Do not view roles as a replacement for an entire policy. They are a useful unit for organizing permissions when responsibilities are clearly defined and the remaining conditions are not forgotten.

## 13. Design verification scenarios

| Scenario | Expected outcome |
| --- | --- |
| User has no matching assignment | Protected action denied by default |
| Holds `HR_VIEWER` but calls update API | Denied |
| Holds `HR_EDITOR` in D1 but edits D2 profile | Denied unless covered by another assignment |
| Holds role in tenant A but accesses tenant B | Role A cannot cross tenant scope |
| Client modifies role or department field | Creates no new permissions |
| Assignment expired but record uncleaned | No longer contributes permissions |
| Token still valid after role revocation | Applies designed refresh mechanism or latency bound |
| Admin assigns role beyond delegated limits | Denied |
| New role conflicts with existing duties | Handled per assignment or activation constraints |
| UI hides button but client calls API directly | Backend still enforces permission decision |
| Permission added to widely used role | Affected subjects and assignments can be identified and verified |
| Business logic invoked via job or another service | Uses appropriate identity and scope, cannot bypass policy |

Checking roles is not just checking whether someone may load a page. Check actions, objects, scope, timing, and all different call paths reaching the same business logic.

## 14. Applied exercise

An HR portal assigns `HR_EDITOR` to An in department D1 and `HR_VIEWER` in department D2. The API merges all of An's permissions into a global set and then checks `profile:work-info:update`. Support staff can also assign any role as long as they hold `IAM_ADMIN`; issued tokens are not re-evaluated when assignments change.

Redesign and explain:

1. Which relationships must be preserved so the update permission takes effect only within the granted scope?
2. Why does holding an assignment-management role not mean being able to assign every role?
3. How does adding a permission to a role definition differ from assigning a role to a person?
4. How should the backend enforce assignment changes for existing sessions and tokens?
5. When should a dedicated role be used, and when should scope or resource conditions be used?

A good role model helps grantors explain assigned responsibilities while helping the backend decide accurately on specific resources. Roles support least privilege only when their inner permissions, assignment scope, and usage lifecycle are all clearly managed.
