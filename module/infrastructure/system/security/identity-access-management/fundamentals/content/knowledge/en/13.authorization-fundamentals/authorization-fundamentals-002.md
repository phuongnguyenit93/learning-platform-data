# Permission — Authority to Perform an Operation on a Resource

## 1. What is a permission?

A **permission** describes an operation allowed to be performed on a resource according to an access policy. In an application, a permission is often represented by a business-meaningful code, such as `invoice:read`, `invoice:approve`, or `user:disable`.

For example, an employee may read invoices but not approve invoices. Those two capabilities must be distinguished even though they appear on the same screen and relate to the same data type.

A permission code does not by itself describe the entire access decision. Someone holding `invoice:approve` in tenant A may not be allowed to approve every invoice, approve tenant B's invoices, or approve an invoice they created themselves. Scope, resource attributes, and business conditions continue to restrict how the permission may be used.

In IAM, permission is the component that bridges an authenticated identity to an authorization decision. MFA, SSO, or OAuth/OIDC provide relevant proof and context, but do not by themselves decide which resources a subject may operate on.

After this lesson, learners can:

- Describe a permission in terms of action and resource.
- Distinguish a permission from a role, grant, OAuth scope, and access decision.
- Design the naming and granularity of a permission catalog.
- Enforce permissions on the backend with resource scope and current conditions.
- Manage granting, revocation, auditing, and verification of permissions under least privilege.

## 2. From permission to access decision

### 2.1. Components of a request

An access request can be described by:

```text
Subject   : who or which workload is requesting?
Action    : wants to read, edit, approve, or grant permission?
Resource  : what type and which specific object?
Context   : tenant, time, session state, device, or relevant relationships?
Policy    : which rules allow or block the action?
```

Example:

```text
subject  = employee-17
action   = approve
resource = invoice-204 belonging to tenant-a
context  = active session, authentication satisfies requirements
```

The backend must determine whether the subject has approval permission in the appropriate scope and whether the invoice satisfies applicable conditions. It must not merely check that the string `invoice:approve` appears in a list and ignore the rest.

### 2.2. Permission, assignment, and effective authority

| Concept | Example | Role |
| --- | --- | --- |
| Permission definition | `invoice:approve` | Identifies a business capability |
| Assignment or grant | Accountant approver role has that permission in tenant A | Shows the source and scope of the granted permission |
| Policy condition | Do not approve an invoice created by oneself | Restricts when the permission can be used |
| Effective permissions | Set of capabilities currently valid after accounting for sources and constraints | Input to the decision at access time |
| Access decision | Allow employee-17 to approve invoice-204 right now | Outcome of applying policy to a specific request |

Having a permission in the catalog does not mean anyone has been granted it. Likewise, assignment data remaining in a cache does not prove the permission is still effective after revocation.

## 3. How does permission differ from role, attribute, and OAuth scope?

### 3.1. Roles group responsibilities

A role such as `ACCOUNTANT_APPROVER` can be assigned the permissions `invoice:read` and `invoice:approve`. Users are assigned roles within an appropriate scope, and the system determines allowed permissions from there.

In the RBAC model, user-to-role assignment and permission-to-role assignment are foundational relationships. Reference [NIST — Role Based Access Control FAQs](https://csrc.nist.gov/projects/role-based-access-control/faqs).

Illustrative mapping for a hypothetical application:

| Role | Permissions in catalog |
| --- | --- |
| `INVOICE_VIEWER` | `invoice:read` |
| `INVOICE_EDITOR` | `invoice:read`, `invoice:update` |
| `ACCOUNTANT_APPROVER` | `invoice:read`, `invoice:approve` |
| `IDENTITY_OPERATOR` | `user:read`, `user:disable` within delegated scope |

Role names do not automatically create a hierarchy. In this model, an editor does not automatically have approve permission, and an identity operator does not automatically have permission to approve invoices. If role inheritance is needed, it must be explicitly defined and its impact evaluated.

### 3.2. Attributes and relationships add conditions

ABAC can evaluate subject, resource, and environmental attributes. Relationship-based policies can evaluate whether the subject is the owner, a project member, or someone with whom the resource was shared.

For example, `invoice:read` applies only when the subject is a valid member of the tenant containing the invoice. Owning a resource may be a condition that grants access, but it is not a universal default rule for every system. A locked invoice or one under control workflows may restrict even its creator.

### 3.3. OAuth scope limits a token-based access context

OAuth scopes are strings defined by the authorization server to describe the access scope requested and granted for a token. There is no universal rule forcing a scope to share the same name as an internal permission. See [RFC 6749 — Access Token Scope](https://www.rfc-editor.org/rfc/rfc6749.html#section-3.3).

For example, the `invoice.approve` scope can be mapped by the application to the ability to invoke the approval feature group. The backend must still check the specific invoice, tenant, current permissions, and authorization model conditions.

For requests on behalf of a user, clarify the limits applied to the user, calling application, and token. For autonomous workloads, the principal may be a machine identity. Do not mistakenly apply a user's or client's permissions to every request simply because the token verified successfully.

## 4. Designing a permission catalog

### 4.1. Naming by business capability

A simple convention is:

```text
<resource-type>:<action>
```

Examples:

```text
invoice:read
invoice:update
invoice:approve
invoice:export
user:disable
permission:grant
```

This convention is an application choice, not a mandatory standard. What matters is that the same code has the same meaning where permissions are granted and where they are enforced.

Permission names should describe stable actions rather than depending on button position or screen numbers. A permission like `screen-7-button-2` makes UI changes easily break policy mappings.

One endpoint can perform multiple actions, and one action can be invoked through multiple endpoints. Therefore, HTTP paths are not always the right unit of permission.

### 4.2. Choosing granularity by risk and responsibility

| Design | Potential issue | Analysis direction |
| --- | --- | --- |
| A single `admin` permission for all features | Someone needing one operation receives excessive privileges | Intentionally separate sensitive responsibilities |
| A single `invoice:manage` covering all actions | Hard to grant edit without granting approve or delete | Identify actions that need independent granting |
| A separate permission per record ID | Catalog grows with data and becomes hard to manage | Use resource scopes, ACLs, or appropriate relationships |
| One permission per UI detail | Policy depends on frontend structure | Name after business behavior |
| A read permission that includes bulk export | Large-scale copying capability may exceed need | Evaluate a separate export permission and export limits |

Not every tiny operation needs its own permission. Split when there are significant differences in who receives it, risk, approval workflow, or data scope.

### 4.3. Avoid inferring meaning from characters in names

`invoice:read` does not implicitly imply `invoice:export`. The `*` in `invoice:*` also has no automatic meaning unless the policy engine defines wildcards. Likewise, naming hierarchies with dots or colons do not automatically create inheritance.

Case sensitivity, normalization, and mapping rules must be consistent. Renaming a permission code changes the contract between granting and checking components; a migration plan is needed to avoid accidentally losing or expanding permissions.

## 5. Scope and conditions of permissions

### 5.1. Data scope

A grant can be tied to a tenant, project, department, set of resources, or a specific object. “Has read permission” must be paired with the question “read which resources?”.

Illustrative model:

```yaml
permissionDefinition:
  code: invoice:approve
  resourceType: invoice
  action: approve

assignment:
  principalType: role
  principalId: accountant-approver
  permissionCode: invoice:approve
  resourceScope:
    tenantId: tenant-a
  status: ACTIVE

policyConstraints:
  requireActiveTenantMembership: true
  denyApprovalOfOwnInvoice: true
  requireSubmittedInvoice: true
```

This is a schema invented for the lesson, not configuration data of an IAM product. It separates the permission definition, the assignment, and the decision constraints.

If a role has the same permission in tenant A and tenant B, the two scopes must be handled explicitly. Do not use a single account-wide boolean and forget to bind the accessed resource.

### 5.2. Validity conditions

Beyond scope, the system may evaluate grant expiration, account status, current organizational relationships, or re-authentication requirements. These conditions must come from trustworthy sources.

For example, a temporary support permission expires after an approved window. A cleanup job may run later, but the backend should not continue allowing the permission merely because the expired record has not been deleted.

Strong MFA or a very fresh session does not replace an expired grant. Conversely, an unexpired grant does not bypass step-up requirements for privileged actions.

### 5.3. Combining multiple permission sources

A subject can receive permissions from multiple roles, groups, direct grants, or resource relationships. The system must define how to combine them and resolve conflicts.

There is no automatic “deny always wins” rule across all policy engines. If a design chooses explicit deny overriding allow, that combining behavior must be properly expressed and verified. It is also necessary to distinguish explicit deny, no applicable rule, and unable to evaluate due to missing data.

At the enforcement boundary, missing allow proof must not become access. OWASP recommends least privilege, deny by default, and checking permissions on every request. Reference [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

## 6. Enforcing permissions on the backend

### 6.1. Decision flow

```mermaid
flowchart TD
    A[Receive request] --> B[Identify principal from trusted source]
    B --> C[Identify action and resource]
    C --> D[Load grants, scope, and policy data]
    D --> E[Check current conditions]
    E --> F{Valid allow decision?}
    F -->|No| G[Deny safely]
    F -->|Yes| H[Execute within permitted scope]
    H --> I[Record outcome and required trace]
```

A client can send the target resource ID to access, but must not self-declare the principal, effective permission list, or “already authorized” conclusion. The backend must retrieve trusted values from the authentication context and appropriate policy sources.

### 6.2. Functional checks and object checks

Checking `invoice:approve` answers whether the subject can perform that type of operation. Checking that invoice-204 belongs to the right tenant and meets conditions answers the object-scope part.

Both layers must work together. Checking only the functional permission lets someone authorized in one tenant change IDs to affect another tenant's resources. Checking only the same tenant lets someone with read-only permission edit or approve.

An illustrative scope-limiting query:

```sql
SELECT id, tenant_id, owner_id, status, version
FROM invoices
WHERE id = :invoice_id
  AND tenant_id = :authorized_tenant_id;
```

`authorized_tenant_id` must be determined after verifying the subject and access context, not merely by renaming a client-sent parameter. This query limits the tenant; it does not by itself check the approve permission, non-self-approval rule, or invoice status.

### 6.3. Data fields and derived actions

Permission to update a resource does not necessarily allow editing every field. For instance, someone editing an invoice description should not be able to pass `approved=true` if approval is a separate operation.

The backend must map updatable fields and check changes with privileged impact. Do not bind the entire client JSON directly onto sensitive data objects while checking only a generic permission.

For lists, record counts, searches, and exports, scope must be applied consistently. Filtering permissions after pagination can produce wrong results and leak information about unauthorized resources.

## 7. Java example with Spring Security

### 7.1. Enabling method security

Spring Security supports method-level permission checks. The corresponding mechanism, such as `@EnableMethodSecurity`, must be enabled before using annotations like `@PreAuthorize`. Reference [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html).

Configuration example:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
```

Once authorities have been mapped from a trusted source, a functional check can be placed:

```java
@PreAuthorize("hasAuthority('invoice:approve')")
public void approveInvoice(UUID invoiceId) {
    invoiceApprovalService.approveForCurrentSubject(invoiceId);
}
```

This method snippet is an integration example, with dependencies provided by the application. `approveForCurrentSubject` must still resolve the invoice, tenant, object-level permission, and business conditions before persisting changes.

### 7.2. An authority is not a complete policy by itself

An authority string must be issued and mapped under control. Do not accept an authority list from a login request body or an unverified JWT and place it into the security context.

In Spring Security's standard configuration, `hasAuthority` checks the authority value, whereas `hasRole` uses the framework's role prefix convention. Therefore, do not arbitrarily swap `hasAuthority('invoice:approve')` with `hasRole('invoice:approve')` assuming the same meaning.

Annotation checks only take effect on call paths intercepted by method security. With standard proxy mechanisms, watch out for self-invocation or code not going through a managed bean. Also verify whether other endpoints, jobs, or message consumers invoke the same logic via a path that bypasses the decision.

### 7.3. Checking permissions at the business mutation boundary

A service sequence can be described in pseudocode:

```text
principal = requireTrustedPrincipal()
invoice = loadInvoiceInAuthorizedScope(principal, invoiceId)

requireEffectivePermission(principal, "invoice:approve", invoice)
require(invoice.status == SUBMITTED)
require(invoice.ownerId != principal.subjectId)

applyApprovalWithCurrentStateCheck(invoice, principal)
recordDecisionAndOutcome()
```

This sequence is the example's model. In real systems, conditions may be enforced via a policy engine, constrained queries, or other components, but must hold with equal effect at the business boundary.

## 8. Granting, revoking, and managing privileged permissions

### 8.1. Who is allowed to grant permissions?

`permission:grant` or role-management authority is a sensitive capability. Someone permitted to approve invoices is not automatically permitted to grant approval rights to others. Similarly, viewing users does not automatically include assigning admin roles.

Even when allowed to manage permissions, define which permissions a manager can grant, to which subjects, and in which scope. A tenant A administrator should not assign system-wide permissions or permissions in tenant B merely by changing a parameter.

This is the problem of bounding administrative and delegation authority. Approval, separation of duties, or re-authentication may be needed depending on the action's sensitivity.

### 8.2. Tracking grant sources

If a user receives `invoice:read` through two roles, removing one role may not remove read permission. The system needs to know the remaining sources, rather than clearing a single flag and reporting the permission as completely revoked.

A grant record may need an identifier, principal, permission, scope, grant source, grantor, reason, and expiration. Specific fields depend on the model; the goal is to explain why a permission is effective.

### 8.3. Caches, tokens, and revocation latency

When permissions reside in tokens or caches, data can become stale after a change. Define the window during which stale permissions remain acceptable and mechanisms to reduce or eliminate that window when needed.

Options can include short-lived tokens, checking current state, permission versioning, or change notifications. Adding a version column in the database only works if the decision point actually checks it.

Do not assume re-login is the only condition for new permissions to take effect or old permissions to be revoked. Processes must match practical system requirements and action sensitivity.

## 9. Changing state, batch processing, and workload identities

### 9.1. Time of check and time of use may differ

A request may pass permission checks while an invoice belongs to tenant A, yet before writing data, the resource state or subject's permissions change. For sensitive actions, state verification mechanisms are needed at the appropriate write boundary.

For example, conditional updates by version prevent approving a record modified since it was read. However, the invoice version does not automatically track permission changes; the system must determine which conditions must be re-evaluated.

### 9.2. Batches and background jobs

A bulk approve endpoint must not check permission on the first record and apply it to the entire list. Clearly define handling per resource, batch-wide scope, and behavior when an element is unauthorized.

For exports or deferred jobs, permissions at submission time and execution time may differ. Policy must state under which delegated authority the job runs, whether re-checks are needed, and whether the user is allowed to download results if permissions changed.

### 9.3. Workload permissions

A service account also needs function-scoped permissions. An invoice sync job may need to read and update certain fields, without needing to assign roles or administer identities.

If a workload accepts requests on behalf of users, protect the delegation context and avoid using the service's broad permissions to execute every client request. The executing subject, delegating subject, and calling application must be distinguished in decisions and audit trails.

## 10. Auditing and verifying decisions

### 10.1. Explaining effective permissions

An illustrative event:

```text
event_type: AUTHORIZATION_DECISION
subject_id: employee-17
principal_type: HUMAN
action: invoice:approve
resource_reference: invoice-204
tenant_id: tenant-a
decision: DENY
reason: SELF_APPROVAL_NOT_ALLOWED
policy_version: invoice-policy-v2
correlation_id: opaque-request-reference
```

The format is the lesson's model. Depending on audit goals, grant sources or delegation details can be added as needed. Do not log tokens, cookies, or full sensitive resource contents just to explain permissions.

Distinguish the authorization decision from the business outcome. An operation can be allowed yet fail due to data conflict; it can also be denied before writing. Conflating these states makes investigation harder.

### 10.2. Scenarios to verify

The table below lists design and integration test criteria, not a test report of an application:

| Scenario | Condition to verify |
| --- | --- |
| Unassigned permission | Does not receive permission simply from logging in |
| Has read but not approve | Cannot approve via API or other execution paths |
| Has permission in tenant A | Cannot affect tenant B's resources |
| Resource created by the subject | Separation-of-duties rule is enforced if required by policy |
| Expired grant whose record is uncleaned | Expired permission cannot continue to be used |
| Permission from multiple sources | Revoking one source yields results matching remaining sources |
| Client self-declares role or permission | Not treated as a trustworthy authority |
| Token has scope but resource is out of scope | Resource checks are not bypassed |
| Modifying sensitive fields in update payload | Does not bypass permissions dedicated to separate actions |
| Lists, counts, and exports | Consistently enforce appropriate data restrictions |
| Batch containing unauthorized resources | Batch-wide and per-item behavior matches contract |
| Permission revoked while request is in flight | Sensitive actions obey designed check boundaries |
| Calling method outside protection mechanism | No backend path bypasses the decision |
| Policy engine error or missing mandatory data | Errors are not turned into allow |
| Permission manager swaps target principal or tenant | Cannot exceed administrative delegation bounds |

Hiding a button in the UI is a UX aid. Verification must call backend paths and observe actual data or side effects, not just confirm the button disappeared.

## 11. Self-check questions and exercise

**Is a permission a role?** A permission describes the ability to perform an action; a role typically groups responsibilities and related permissions. Assignment and scope must still be defined.

**Does having `invoice:approve` allow approving every invoice?** This cannot be concluded without examining scope, resource, status, and policy conditions.

**Does successful MFA permit an operation lacking authorization?** No. Authentication proof and authorization decisions are distinct requirements.

**Does removing a role definitely revoke a permission?** Remaining grant sources and how tokens or caches are updated must be examined.

**Can a token scope replace all permission checks?** Only if the model and integration contract truly describe all conditions and the backend enforces them; never assume a scope string covers all resources and constraints.

### Design exercise

An employee holds an invoice-approver role in tenant A and read permission for invoices of a specific project in tenant B. An API accepts a list of invoice IDs for bulk approval. The frontend shows the approve button whenever it sees the `invoice:approve` authority. While a job is queued to run, the employee's approver role in tenant A is revoked.

Describe the permission catalog, grant sources, and effective scopes. Then design per-invoice decisions, the non-self-approval rule, behavior when an element belongs to tenant B, and handling of permission changes before job execution. State the audit events and verification checks proving the backend enforces the decision properly.

A useful permission model must clarify who can do what, on which resources, and under which conditions. Its value lies in consistently enforced access decisions, not merely in the list of permission codes appearing in the UI or token.
