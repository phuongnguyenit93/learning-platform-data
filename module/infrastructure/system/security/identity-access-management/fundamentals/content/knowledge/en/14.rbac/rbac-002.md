# Role assignment

## 1. Role assignment is an authorization decision

In an invoice management application, Lan needs to create drafts and submit payment requests. Minh needs to review and approve those requests. Rather than adding individual permissions directly to each person, the system defines roles such as `INVOICE_PREPARER` and `INVOICE_APPROVER`, and then assigns the appropriate roles to each identity.

**Role assignment** is the establishment of a relationship between a subject and a role. This relationship indicates that the subject receives the permissions represented by the role, within the scope and conditions defined by the system.

Assigning a role is not a decorative profile operation. A new record can enable a user to read additional data, approve transactions, or alter system configuration. Therefore, assignments must have a business justification, granting authority, resource scope, and a way to terminate validity.

In NIST's foundational RBAC documentation, the user–role relationship and the role–permission relationship are two separate components. The model also distinguishes assigned roles from roles activated within a session. [NIST — RBAC FAQs](https://csrc.nist.gov/projects/role-based-access-control/faqs).

Within IAM scope, a subject can be a human or a workload identity if supported by the system. Technical accounts also need roles assigned according to the workload's job; they should not automatically receive administrative permissions merely for running inside an internal network.

## 2. Distinguishing role assignment, role definition, and permission usage

The following three relationships have different responsibilities:

```text
Subject --assigned--> Role --contains--> Permission
                        |
                        +--> used within allowed scope
```

For example:

```text
Lan  -> INVOICE_PREPARER -> invoice:read
                         -> invoice:create
                         -> invoice:submit

Minh -> INVOICE_APPROVER -> invoice:read
                         -> invoice:approve
```

| Operation | What changes | Scope of impact |
| --- | --- | --- |
| Assigning `INVOICE_PREPARER` to Lan | Subject–role relationship | Permissions Lan receives through this assignment |
| Adding `invoice:delete` to `INVOICE_PREPARER` | Role definition | May affect everyone currently receiving the role |
| Activating an allowed role | Active role set in a session or activation window | Operations of the corresponding session |
| Allowing Lan to read invoice I-42 | Authorization decision for a request | The action and resource being evaluated |
| Revoking Lan's assignment | Terminating a role source | Permissions received through that source, once the change is enforced |

A person can be assigned multiple roles. A role can be assigned to multiple people. In common notation:

```text
U: set of subjects
R: set of roles
P: set of permissions

UA ⊆ U × R: subject–role assignment relation
PA ⊆ P × R: permission–role assignment relation
```

Resource scope, validity period, and grant source are implementation attributes commonly added to an assignment. They do not necessarily appear under the same schema or carry the same names across all RBAC products.

Holding a role is an input to authorization. It does not by itself prove the user may operate on every record: access can still be constrained by tenant, project, resource state, or business constraints.

## 3. What questions must an assignment answer?

Consider an illustrative record:

```yaml
assignmentId: ra-1042
subjectId: user-lan
roleId: invoice-preparer
scope:
  tenantId: tenant-a
  projectId: project-p
grantState: GRANTED
validFrom: '2026-12-01T01:00:00Z'
validUntil: '2027-03-01T01:00:00Z'
sourceType: DIRECT
requestId: access-request-281
approvedBy: user-manager
createdBy: access-workflow-service
reason: Responsible for preparing payment requests for project P
```

This is a teaching schema, not a configuration from a specific product. It shows that an assignment should not simply be a `role = ADMIN` column on the users table.

### 3.1. The right identity

`subjectId` should be a stable identifier within the appropriate identity domain. Display names and email addresses can change or be reused, making them unsuitable as the sole basis for a long-term entitlement.

When federating identities from multiple providers, the issuing domain and subject identifier must both be fully identified. Two accounts sharing a name string or email are not necessarily the same system-trusted identity.

Assignment must check subject status and type: departed employees, locked accounts, or decommissioned workloads should not continue receiving permissions via a flow that only checks whether an ID exists.

### 3.2. The right role

A role needs a clear identifier and an explainable business meaning. Approvers must know which permissions the role contains, whether it inherits permissions from other roles, and whether it falls into a privileged group.

The name `MANAGER` is too generic if users and approvers interpret it differently. For an invoicing system, a capability-oriented name like `INVOICE_APPROVER` usually supports clearer communication, though a clear name must still be paired with clear permission definitions.

If a role's contents change after it was assigned, users can receive new permissions without any new assignment. Therefore, managing changes to role definitions is also part of access control.

### 3.3. The right scope

Lan holding the invoice preparer role in project P of tenant A does not mean Lan can prepare invoices in project Q or tenant B.

```text
(Lan, PREPARER, tenant A / project P)
is different from
(Lan, PREPARER, tenant A / project Q)
```

If the system supports parent–child scopes, it must explicitly define whether an assignment at the tenant level applies down to all projects. Do not assume that omitting `projectId` means all projects. Missing mandatory fields must be handled as invalid data unless the schema has an explicitly designed tenant-wide scope representation.

When a resource is moved to another project, an assignment scoped to the old project should not be carried over implicitly. Access must be evaluated based on the resource's effective location and scope.

### 3.4. The right time window and justification

Permissions granted for a short support stint should not become permanent because an end date was forgotten. Conversely, routine job permissions do not all need to be forced into short-lived grants if the system has an appropriate lifecycle management process.

An easy-to-verify convention is a half-open validity interval:

```text
validFrom <= evaluation time < validUntil
```

Exactly at `validUntil`, the assignment is no longer effective. This convention prevents two consecutive intervals from overlapping at the boundary. The timestamp must be taken from a trustworthy server clock and represented consistently, rather than accepting a client-supplied `now` value directly.

The reason, access request, and approver explain why the assignment exists. A free-text reason field with arbitrary content does not substitute for verifying actual need and authority.

## 4. Assigned roles vs. activated roles

A person may be allowed to hold both regular operational roles and incident-response roles. The system can allow activating only a subset of approved roles when needed.

```text
Roles approved for the user
             |
             +--> Select or request activation
                          |
                          +--> Roles currently in use for the current session/window
```

The activated role set must not exceed the set of roles the user is authorized to use. Selecting a role in the UI or sending `role=ADMIN` in a request does not create a valid assignment.

One product example is Microsoft Entra Privileged Identity Management, which distinguishes assignments eligible for activation from active assignments. Activation may require approval, MFA, or a justification depending on policy. [Microsoft Learn — Privileged Identity Management](https://learn.microsoft.com/en-us/entra/id-governance/privileged-identity-management/pim-configure).

Not every RBAC system has this mechanism. In a simple application, every valid assigned role may be usable immediately. Even then, assignment scope, time limits, and constraints must still be controlled.

Avoid mixing three dimensions of information into a single ambiguous status:

| Dimension | Examples | Question to answer |
| --- | --- | --- |
| Request progress | Pending approval, rejected, approved | Has the request been approved? |
| Assignment lifecycle | Granted, revoked | Does the role-grant relationship still exist effectively? |
| Usage conditions | Start time reached, not expired, activated | Can this role be used right now? |

An approved request whose provisioning failed does not mean the permission is ready. A recorded assignment whose start time is in the future cannot be used immediately. An assignment eligible for activation also does not mean the privilege is currently turned on.

## 5. Sources of role grants and effective permissions

### 5.1. Direct assignment

An assignment directly links a user to a role and scope. This is easy to explain for a specific exception, but can create many hard-to-manage records if used organization-wide without a review process.

```text
Lan -> PREPARER at project P
```

When revoking, you must specify which assignment is being revoked. If the user still receives the same role through a group, effective permissions may remain.

### 5.2. Group-based assignment

Groups collect identities; roles collect capabilities. A group can be linked to a role to grant permissions in bulk according to system configuration.

```text
Lan -> member of group Accounts-P
Accounts-P -> PREPARER at project P
```

At that point, changing group membership is a permission-granting path. Someone able to add members to a group can indirectly grant the roles that group receives. Thus, permissions to manage sensitive groups must be protected commensurately with assignment management permissions.

If nested groups exist, indirect membership calculation, cycles, depth, and sync latency must be clearly defined. Do not assume every product supports the same style of group inheritance.

### 5.3. Receiving permissions through role hierarchy

A role can receive additional permissions through a defined role hierarchy. This is a relationship between roles, distinct from groups containing users.

```text
Lan -> SENIOR_PREPARER
SENIOR_PREPARER -> includes permissions of PREPARER
```

In this model, revoking a direct assignment to `PREPARER` will not necessarily strip Lan of invoice preparation permissions, because the `SENIOR_PREPARER` assignment still grants the corresponding permissions.

Role hierarchy should not be inferred from an organizational chart. A department head does not necessarily inherit every operational permission of staff members, especially independent approval or control permissions.

### 5.4. Synchronization and mapping from external systems

A directory or IdP can serve as a source of groups and roles. The application needs to map external roles explicitly to internal roles, tied to the right application and tenant scope.

A self-asserted `admin` string sent by a client does not carry the weight of a role claim from a verified source. Even valid claims must be interpreted strictly under contract: an admin role of one application does not automatically become an admin role of another.

When a sync service manages assignments, the source of truth must be identified. If an administrator deletes a record in the target system while the source group still remains, the next sync may re-grant the permission. Revocation must address the true grant source and include a readback check at the enforcement point.

## 6. Who is permitted to assign roles?

Permission to use a business function and permission to grant that function to others are two different permissions.

Minh may be allowed to approve invoices without being allowed to appoint additional approvers. A permission administrator in tenant A may be allowed to grant `PREPARER` within A, without being allowed to assign roles to others in tenant B or grant system-wide admin roles.

A role assignment request should verify at minimum:

1. The operator's identity is verified and still permitted to perform access administration operations.
2. The operator has authority to grant the exact role in the exact scope, within delegated limits.
3. The target identity, role, and scope exist and are compatible with policy.
4. Required approvals exist; the approver has authority for this specific request.
5. Expiration, prerequisites, and role conflict constraints are satisfied.
6. The change is recorded securely, auditable, and propagated to enforcement points.

Avoid blanket rules such as "anyone who holds a role can grant that role." Being allowed to read a document does not mean being allowed to share read access; being allowed to approve invoices does not mean being allowed to grant approval authority.

### 6.1. Bounds on delegated authority

A delegation model may specify:

```text
Administrator: admin-a
Administered scope: tenant A / project P
Grantable roles: VIEWER, PREPARER
Maximum assignment duration: per project access policy
Not allowed to grant: APPROVER, ROLE_ADMIN, or system-wide roles
```

Limits must be enforced on the server. Hiding sensitive roles from a UI dropdown does not stop a user from sending a direct request with that role ID.

Approvals must also be bound to the approved object. If a request was approved for role `VIEWER` in project P, the client must not be able to alter the payload to `APPROVER` in project Q after approval. Immutable requests or request versioning can bind approved content to applied content.

### 6.2. Indirect privilege escalation paths

Even when the role assignment endpoint is protected, permissions can still be opened through other paths:

- Users editing group or role fields in their own profile.
- A narrow-scope administrator editing the contents of a role they are allowed to grant, adding administrative permissions, and then assigning that role.
- A group manager adding themselves to a group that receives privileged roles.
- An assignable role gaining a new inheritance edge leading to a sensitive role.
- A sync job falling back to an overly broad default role when a source group fails to map.

Controlling role assignments must therefore account for role definitions, mappings, group memberships, and administrative rights over related configurations.

## 7. Constraints on role assignment

### 7.1. Separation of duties

In the invoicing example, the organization may stipulate that one person cannot hold both `PREPARER` and `APPROVER` in the same project. This is a separation-of-duties choice at the role assignment level.

If holding both roles simultaneously is forbidden, the system must check at assignment grant time. If holding both is allowed while activating both in the same session is forbidden, control happens at activation time. These two options have different restriction levels and cannot be substituted arbitrarily.

Additionally, the rule "cannot approve an invoice one prepared" is a constraint on a specific transaction. A user might have created an invoice yesterday under one role, and switched to the approver role today. Looking only at today's roles is insufficient to prevent self-approval; the creator identity in transaction history must be checked.

### 7.2. Permissions from all sources must be checked

If Lan already received `PREPARER` through a group, a direct assignment flow for `APPROVER` that only checks the direct assignments table will miss the conflict.

The check set must reflect all sources capable of producing conflicting roles or capabilities, including inheritance and mappings supported by the application. The conflict scope must also be clear: same project, same tenant, or organization-wide.

For example, letting Lan prepare invoices in project P and approve in project Q is only valid if policy treats these two scopes as independent. If an invoice can move between projects, per-transaction constraints must also be evaluated.

### 7.3. Future assignments must also be considered

Two assignments may not be active right now, yet will conflict when they overlap in the future.

With half-open time intervals `[from, until)`, two intervals A and B overlap when:

```text
A.from < B.until AND B.from < A.until
```

If A ends at the exact instant B begins, the two intervals do not overlap under this convention. However, transaction-history constraints still need independent checking.

### 7.4. Cardinality limits and prerequisites

A system may cap how many people can hold a sensitive role in a scope or require training completion before receiving a role. These are supplemental policies, not intrinsic properties of every RBAC engine.

Checks must use authoritative data sources and appropriate validity periods. An expired certification should not count as satisfied merely because the user completed it once in the past.

If a condition can change after granting, the system must define what happens when it ceases to be met: revoke the assignment, disable activation, or re-check on every permission use.

## 8. Java example: validity windows, scope, and assignment conflicts

The following example uses Java 17 and models only direct assignments with exact tenant–project pair scopes, without role inheritance or groups. `PREPARER` and `APPROVER` are treated as conflicting if they share the same subject, same scope, and overlapping validity windows.

The code illustrates computing effective roles and detecting one class of conflict. It is not a complete authorization API: authenticating the administrator, approvals, checking user status, and transactional persistence must still be handled by the service layer.

```java
import java.time.Instant;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class RoleAssignmentDemo {
    enum Role {
        VIEWER, PREPARER, APPROVER
    }

    enum GrantState {
        GRANTED, REVOKED
    }

    private static String requireId(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing identifier");
        }
        return value;
    }

    record Scope(String tenantId, String projectId) {
        Scope {
            tenantId = requireId(tenantId);
            projectId = requireId(projectId);
        }
    }

    record Assignment(
            String id,
            String subjectId,
            Role role,
            Scope scope,
            Instant validFrom,
            Instant validUntil,
            GrantState state) {
        Assignment {
            id = requireId(id);
            subjectId = requireId(subjectId);
            Objects.requireNonNull(role);
            Objects.requireNonNull(scope);
            Objects.requireNonNull(validFrom);
            Objects.requireNonNull(validUntil);
            Objects.requireNonNull(state);
            if (!validFrom.isBefore(validUntil)) {
                throw new IllegalArgumentException("Invalid time window");
            }
        }

        boolean effectiveAt(Instant now) {
            Objects.requireNonNull(now);
            return state == GrantState.GRANTED
                    && !now.isBefore(validFrom)
                    && now.isBefore(validUntil);
        }
    }

    static Set<Role> effectiveRoles(String subjectId,
                                    Scope scope,
                                    Instant now,
                                    List<Assignment> assignments) {
        requireId(subjectId);
        Objects.requireNonNull(scope);
        Objects.requireNonNull(now);
        Objects.requireNonNull(assignments);

        Set<Role> roles = new HashSet<>();
        for (Assignment assignment : assignments) {
            if (assignment.subjectId().equals(subjectId)
                    && assignment.scope().equals(scope)
                    && assignment.effectiveAt(now)) {
                roles.add(assignment.role());
            }
        }
        return Set.copyOf(roles);
    }

    private static boolean incompatible(Role left, Role right) {
        return (left == Role.PREPARER && right == Role.APPROVER)
                || (left == Role.APPROVER && right == Role.PREPARER);
    }

    static boolean hasConflict(Assignment candidate,
                               List<Assignment> existing) {
        Objects.requireNonNull(candidate);
        Objects.requireNonNull(existing);

        if (candidate.state() != GrantState.GRANTED) {
            return false;
        }

        for (Assignment assignment : existing) {
            boolean sameSubjectAndScope =
                    assignment.subjectId().equals(candidate.subjectId())
                    && assignment.scope().equals(candidate.scope());
            boolean overlaps = assignment.validFrom()
                    .isBefore(candidate.validUntil())
                    && candidate.validFrom()
                    .isBefore(assignment.validUntil());

            if (assignment.state() == GrantState.GRANTED
                    && sameSubjectAndScope
                    && overlaps
                    && incompatible(assignment.role(), candidate.role())) {
                return true;
            }
        }
        return false;
    }

    public static void main(String[] args) {
        Scope projectP = new Scope("tenant-a", "project-p");
        Assignment preparer = new Assignment(
                "ra-1", "user-lan", Role.PREPARER, projectP,
                Instant.parse("2026-12-01T08:00:00Z"),
                Instant.parse("2026-12-01T09:00:00Z"),
                GrantState.GRANTED);
        List<Assignment> assignments = List.of(preparer);

        System.out.println(effectiveRoles(
                "user-lan", projectP,
                Instant.parse("2026-12-01T08:30:00Z"), assignments));
        System.out.println(effectiveRoles(
                "user-lan", projectP,
                Instant.parse("2026-12-01T09:00:00Z"), assignments));

        Assignment approver = new Assignment(
                "ra-2", "user-lan", Role.APPROVER, projectP,
                Instant.parse("2026-12-01T08:45:00Z"),
                Instant.parse("2026-12-01T09:30:00Z"),
                GrantState.GRANTED);
        System.out.println(hasConflict(approver, assignments));
    }
}
```

Expected output:

```text
[PREPARER]
[]
true
```

At exactly 09:00Z, assignment `ra-1` expires. The proposed assignment `ra-2` overlaps in time with `ra-1` from 08:45Z until before 09:00Z, so a conflict is detected.

`hasConflict` returning `false` only means the specific conflict type defined in the example was not found. That result does not mean the caller is authorized to grant the role. Nor should a client-declared assignment list be passed in; input data must be loaded from an authoritative entitlement source.

Another limitation is `Scope.equals`: the code only supports exact scope matches. If tenant-wide roles that apply down to projects are added, the logic must be replaced with containment or intersection across scopes, and conflict checks updated accordingly.

## 9. Writing assignments safely in real systems

### 9.1. Checks and writes must protect concurrency

Suppose two administrators simultaneously grant `PREPARER` and `APPROVER` to Lan. Both read the data when Lan has no roles, both see no conflict, and both write. The final state violates the rule even though each individual check passed.

The workflow needs to ensure consistency over the constrained assignment set. Depending on the storage engine, you can use an appropriate transaction isolation level, lock a coordination record keyed by subject–scope, or use constraint mechanisms capable of checking related time ranges.

Simply putting a unique constraint on `(subjectId, roleId, scopeId)` does not prevent conflicts between two different roles. Conflict checks must also be re-run when extending durations, changing scopes, or modifying role mappings, not only at creation time.

A conceptual flow:

```text
Receive authenticated request
  -> load approval content and current authority
  -> begin transaction with appropriate consistency mechanism
  -> read assignment set and related constraints
  -> validate scope, time window, conflicts, and grant limits
  -> write assignment and durable audit event
  -> commit
  -> synchronize changes to enforcement points
  -> verify status and enforcement latency
```

Transaction details must be chosen based on the actual database and constraint scope. The diagram above does not automatically guarantee safety merely by wrapping code in a transaction annotation.

### 9.2. Retries must not create unintended permissions

A request may be retried when a client times out. The system should use an idempotency key or request identifier to recognize an already-applied operation while verifying that repeated content matches the original request.

Repeated requests must not turn into infinite renewals or create unnecessary multiple assignment sources. If the role, scope, or time window changes, that is a permission change that must be handled under the corresponding policy.

### 9.3. Write success and taking effect are two distinct outcomes

An assignment may be written in the administration system without having reached the target application yet. If provisioning is asynchronous, the response should indicate that the change is pending application rather than asserting the user definitely has the permission already.

An outbox or durable event-publishing mechanism can help avoid situations where the database changed while the sync event was lost. Consumers must handle retries, duplicate events, and change ordering, especially when grant and revoke events arrive out of order.

An old event must not resurrect an assignment revoked by a newer version. Therefore, assignment identifiers, versions, and change sources must be designed clearly.

## 10. Revoking assignments and the limits of tokens

### 10.1. Revoking one source may not revoke all permissions

Before concluding Lan has lost approval permission, verify whether Lan still receives the permission through a group, another assignment, an inherited role, or an exception mechanism.

A helpful admin screen should display permission paths, for example:

```text
Permission invoice:approve in project P
  Source 1: direct assignment ra-15 -> APPROVER
  Source 2: group Finance-P -> assignment ga-9 -> APPROVER
```

If only `ra-15` is deleted, the second source remains. You must revoke the right source or update the appropriate membership while preserving history to explain the action.

### 10.2. Claims in tokens can be stale snapshots

Suppose an access token issued at 08:00 contains the `APPROVER` role, and the assignment is revoked at 08:10. If the application only validates self-contained tokens and lacks a mechanism to refresh permissions during the token's lifetime, the old role may continue to be accepted under the current design.

Immediate revocation cannot be promised simply because an assignment record was modified. Latency depends on token lifetime, caches, sessions, online checks, and how changes propagate to enforcement points.

Design choices may include appropriate token lifetimes, checking permission versions, server-side permission lookups, session invalidation, or platform-supported revocation mechanisms. Availability and system load must be weighed; no single measure fits every application.

### 10.3. Expiration must be enforced when permissions are used

A cleanup job for expired assignments is operationally useful, but permissions must not continue working just because a job runs late. The authorization evaluation point needs to check validity timestamps or use data guaranteed to still be effective.

Likewise, account status changes must have a way to affect effective permissions. Locking a user in the directory while keeping all privileged sessions and caches indefinitely creates a gap between administrative decisions and enforcement.

## 11. Role assignment across the identity lifecycle

### 11.1. At onboarding

Initial permissions should come from verified job duties and needed scope. Do not copy all roles from someone with the same job title without checking exceptions, temporary grants, or historical permissions that person holds.

A baseline permission set can be granted automatically if conditions are clear and source data is trustworthy. Sensitive roles may need separate approval. Automation does not remove accountability for explaining why an assignment was created.

### 11.2. On job or project transfer

Only adding new roles causes permission accumulation. Role transitions must check whether old roles are still needed, terminate assignments that no longer have a basis, and manage any handover period separately.

If old permissions must be kept briefly for handover, express that as a time-bound exception with an accountable owner. Do not rely on promises to "delete it later" in place of explicit termination conditions.

### 11.3. Upon departure or workload decommissioning

Accounts, assignments, groups, sessions, and related credentials must be processed according to the revocation workflow. Assignments must not continue granting permissions to a new identity merely because an old email or username is reused.

For workloads, replacing a service does not mean the new service automatically inherits all permissions of the old one. Grant based on the specific task and environment, and revoke unused identities and assignments.

### 11.4. During periodic reviews

Reviewers need to see the subject, role, associated permissions, scope, grant source, duration, justification, and recent usage if available. Showing only a list of role names without explaining permissions turns certification into rubber-stamping.

Lack of recent usage is a signal to investigate, not absolute proof a permission is unnecessary. Conversely, active usage of a permission does not prove it remains appropriate for the current job.

## 12. Auditing and permission explainability

A role grant event can contain:

```json
{
  "eventType": "ROLE_ASSIGNMENT_GRANTED",
  "assignmentId": "ra-1042",
  "subjectId": "user-lan",
  "roleId": "invoice-preparer",
  "tenantId": "tenant-a",
  "projectId": "project-p",
  "requestedBy": "user-lan",
  "approvedBy": "user-manager",
  "executedBy": "access-workflow-service",
  "requestId": "access-request-281",
  "validFrom": "2026-12-01T01:00:00Z",
  "validUntil": "2027-03-01T01:00:00Z",
  "assignmentVersion": 1
}
```

The requester, approver, and executing service can be three distinct identities. Recording only `createdBy=system` loses decision context if there is no link to the request and approval.

Scope changes, renewals, revocations, mappings, and role definition changes affecting permissions must also be logged. Logs must be protected appropriately; do not place tokens, secrets, or unnecessary personal data in events.

Two query directions must be supported:

- From a user: which roles do they currently receive, in which scopes, and through which sources?
- From a permission or role: who currently holds or will hold this permission, who granted it, and until when is it valid?

When investigating a past operation, current-state data may be insufficient. There needs to be a way to correlate the operation timestamp with the assignments, role versions, and conditions effective at that time.

## 13. Scenarios to test

| Scenario | Expected outcome |
| --- | --- |
| Authorized administrator grants a role within delegated scope | Creates the exact approved assignment |
| Regular user calls role assignment API directly | Blocked at the server |
| Project P administrator assigns a role in project Q | Blocked if lacking corresponding delegation |
| Approved request has role or scope altered before application | Content differing from approval is not applied |
| Assignment starting in the future | Does not grant usable permission in the present |
| Evaluated exactly at `validUntil` | Assignment is no longer effective |
| Granting two conflicting roles via two concurrent requests | Final state does not violate constraint |
| Conflicting role already present via group or inheritance | Not missed during check |
| Two future assignments with overlapping time ranges | Conflict detected per policy |
| Retrying same request with same content | Does not duplicate permission or auto-extend |
| Revoking one assignment while another source remains | Remaining permission is displayed and evaluated accurately |
| Old grant event arrives after newer revoke event | Does not resurrect old permission |
| Token or cache retains role after revocation | Behavior meets designed requirements and latency limits |
| Invoice preparer switches to approver role | Cannot self-approve own invoices if business rules forbid |
| Sync fails to map a source role | Does not automatically grant a broad fallback role |

Testing must observe final data state and effective permission outcomes, not just API status codes. A request returning an error that still created an assignment in the target system is an authorization failure. A revocation succeeding in the admin system while permissions remain active past committed limits also needs to be caught.

## 14. Case study exercise

Lan is assigned `PREPARER` in project P through the accounting group. Later, an administrator directly assigns `APPROVER` to Lan in the same project, taking effect next week. The new assignment flow only checks currently active direct assignments, so it accepts the request.

A month later, Lan moves to project Q. The system adds roles for Q without handling the old group membership. The administrator deletes the direct assignment and reports that Lan has lost permissions in P.

Identify what needs to be checked before concluding that permissions are correct.

### Analysis hints

First, the group source may already have produced a role conflicting with the direct assignment. The verification flow must account for all permission sources, the exact scope, and future time windows. If business rules use transaction-based constraints, the invoice creator's identity must also be stored and checked, rather than relying only on current roles.

Next, transferring projects requires reconciling old assignments and memberships against new duties. Deleting a direct assignment does not remove a group source. The system must verify effective permissions in project P after the change, while accounting for tokens, caches, and sync latency.

Finally, reviewers need to distinguish "deleted one record" from "all permission sources within the scope to be revoked have terminated and enforcement points have applied the change." A well-managed assignment must explain who receives the role, through which path, what they may do, in which scope, and until when.

## 15. References

- [NIST — Role Based Access Control FAQs](https://csrc.nist.gov/projects/role-based-access-control/faqs): foundational relationships, roles, and activation in the RBAC model. This is a conceptual source from NIST's archived project.
- [NIST — Role Based Access Control](https://csrc.nist.gov/projects/role-based-access-control): foundational documentation and research directions on role-based access management.
- [Microsoft Learn — What is Privileged Identity Management?](https://learn.microsoft.com/en-us/entra/id-governance/privileged-identity-management/pim-configure): example implementation of conditional and time-bound role assignment and activation in an IAM platform.
