# Role hierarchy — Designing safe role hierarchies

## 1. Role hierarchy is a capability model, not a job-title chart

A system may have multiple roles that need to share a subset of permissions. Both a payment preparer and a payment approver need to read records, but creation responsibility and approval responsibility must be controlled independently. Role hierarchy helps reuse shared permissions without repeating the entire configuration.

**Role hierarchy** is a relationship declaring that one role receives the permissions of another role according to semantics defined by the system.

It is not inherently an organizational chart. A department manager does not necessarily need permission to edit every employee transaction. An account administrator also does not inherently need permission to approve or execute payments.

In protecting business logic, a good hierarchy must help answer:

- Which capabilities does this role have, including indirectly received permissions?
- Within which object scope are those capabilities granted?
- Does it let a single subject control multiple conflicting steps in the same workflow?
- Changing an inheritance edge will grant or revoke permissions for whom?
- What prevents someone authorized to edit the hierarchy from using it to elevate their own privileges?

If roles are simply ordered into levels like `USER < MANAGER < ADMIN`, the system easily turns a convenience model into a bypass around object-level permissions, approval steps, and business invariants.

## 2. Semantics of a hierarchy relationship

### 2.1. Direction convention

In this lesson:

```text
ROLE_SENIOR → ROLE_BASE
```

means `ROLE_SENIOR` receives the permissions of `ROLE_BASE`.

For example:

```text
REPORT_EXPORTER → REPORT_READER
```

A person assigned `REPORT_EXPORTER` can receive read permissions from `REPORT_READER` along with separately declared report-export permissions. A person with only `REPORT_READER` does not traverse the relationship in reverse to receive export permissions.

The word “senior” here describes a capability relationship in the model; it does not assert that the role holder has a higher job title or may manage everyone holding the base role.

### 2.2. Effective permissions of a role

For a role graph with no conditions on edges, this can be expressed as:

```text
EffectivePermissions(role) =
    DirectPermissions(role)
    union direct permissions of every role from which that role inherits
```

The relationship is transitive: if A receives from B and B receives from C, then A can receive C's permissions. A role always has its own direct permissions; there is no need to store a self-loop edge to represent that.

The hierarchy is designed as a partial order: not every pair of roles must be comparable. A preparer role and an auditor role can both receive read permissions without either role needing to subsume the other.

Two roles that happen to have the same permission set do not automatically become the same role or create a bidirectional relationship. They may differ in governance purpose, owner, or grant workflow.

### 2.3. A hierarchy can be a DAG

A role can receive permissions from multiple base roles. Therefore, the appropriate model is usually a directed acyclic graph rather than necessarily a tree with only one parent per node.

```mermaid
flowchart TD
    P[PAYMENT_PREPARER] -->|inherits permissions from| E[PAYMENT_DRAFT_EDITOR]
    P -->|inherits permissions from| S[PAYMENT_SUBMITTER]
    E -->|inherits permissions from| R[PAYMENT_READER]
    S -->|inherits permissions from| R
    A[PAYMENT_APPROVER] -->|inherits permissions from| R
    U[PAYMENT_AUDITOR] -->|inherits permissions from| R
```

In this diamond branch, `PAYMENT_PREPARER` reaches `PAYMENT_READER` via two paths. That does not create double read permission, double limits, or two independent people.

## 3. Separating four commonly confused models

| Model | What it represents | What it does not imply |
| --- | --- | --- |
| Organizational structure | Units, managers, reporting lines | Org managers may use all operational permissions of subordinates |
| Role hierarchy | Which role receives capabilities from which role | Encompassing role may bypass business conditions |
| Resource or scope tree | Which tenant, unit, or data region an object belongs to | Having permission in one region implies permission in another |
| Permission administration | Who may assign roles, edit roles, or edit hierarchy | Role grantor may use the business permissions of that role |

A permission administrator may be allowed to grant `PAYMENT_APPROVER` to others through a workflow, yet not be allowed to self-approve payment orders. This is why all administrative permissions should not be forced into a single “highest” role that inherits all operational permissions.

Similarly, a manager of unit A may need permission to view aggregated reports for A without needing permission to edit individual transactions. Design around actual tasks rather than copying an org chart verbatim into inheritance edges.

## 4. Starting from business actions

Before creating roles, list the meaningful actions in the state machine.

For a payment order:

```text
DRAFT → PENDING_APPROVAL → APPROVED → EXECUTING → PAID
```

Permissions may include:

| Permission | Business intent |
| --- | --- |
| `PAYMENT_READ_SUMMARY` | Read summary information within permitted scope |
| `PAYMENT_CREATE_DRAFT` | Create a draft |
| `PAYMENT_EDIT_DRAFT` | Edit editable content of a draft |
| `PAYMENT_SUBMIT` | Submit the exact content version for approval |
| `PAYMENT_APPROVE` | Record approval decision under approval conditions |
| `PAYMENT_REJECT` | Record rejection decision |
| `PAYMENT_REQUEST_EXECUTION` | Request execution claim for an eligible order |
| `PAYMENT_EXECUTE_ACCEPTED_COMMAND` | Service processes an accepted valid command |
| `PAYMENT_AUDIT_READ` | Read inspection evidence within scope |
| `PAYMENT_RECORD_FINDING` | Record an inspection finding |
| `ROLE_ASSIGN`, `ROLE_REVOKE`, `ROLE_HIERARCHY_CHANGE` | Separate permission-administration actions |

Do not use a single `PAYMENT_UPDATE` permission for editing amount, approving, unlocking, changing recipient, and marking as paid. Those actions have different preconditions, authorities, and effects.

A hierarchy can only reuse a permission model that already has clear semantics. If base permissions are overly broad, adding more role layers will not make them safer.

## 5. Building roles around explainable responsibilities

An illustrative role set:

| Role | Notable direct permissions | Inherits permissions from |
| --- | --- | --- |
| `PAYMENT_READER` | Read summary | None |
| `PAYMENT_DRAFT_EDITOR` | Create and edit draft | `PAYMENT_READER` |
| `PAYMENT_SUBMITTER` | Submit for approval | `PAYMENT_READER` |
| `PAYMENT_PREPARER` | Not necessarily additional direct permissions | Draft editor and submitter |
| `PAYMENT_APPROVER` | Approve and reject | `PAYMENT_READER` |
| `PAYMENT_RELEASER` | Request execution | `PAYMENT_READER` |
| `PAYMENT_AUDITOR` | Read evidence, record findings | `PAYMENT_READER` |
| `PAYMENT_EXECUTION_WORKER` | Process accepted command | Does not inherit human roles by default |
| `ROLE_ADMINISTRATOR` | Bounded permission-administration actions | Does not inherit payment permissions by default |

Splitting draft editor and submitter is only useful if they have real assignment or reuse needs. Do not create extra roles just to make the graph look symmetrical.

A role should have an owner, task description, intended usage scope, and grant/revocation workflow. A name like `POWER_USER` or `SUPER_FINANCE` does not give reviewers enough information to understand the risk level.

### 5.1. Base roles should be stable and narrow

If many roles need to read summaries, using a read role as a base can make sense. Do not put approval or recipient-modification permissions into a read role just to reduce repeated configuration.

The lower a permission is placed in the hierarchy, the more likely it is to propagate to inheriting roles. Therefore, changing a base role must be treated as a permission change for the entire affected user set.

### 5.2. One role does not need to subsume every branch

A hierarchy having multiple independent tops is normal. There does not always need to be a `SUPER_ADMIN` sitting above operations, audit, permission administration, and key management.

If emergency access exists, it should be managed as a special mechanism with appropriate scope, duration, usage evidence, and independent oversight. Do not turn it into a default role that gives every feature a check-bypass path.

## 6. Scope belongs to the assignment and must not be dropped during inheritance

An assignment typically needs more than `user_id` and `role_id`:

```text
RoleAssignment = {
    canonical_subject_id,
    role_id,
    tenant_id,
    scope,
    not_before,
    not_after,
    assignment_conditions,
    granted_by,
    grant_reference
}
```

A person holding `PAYMENT_APPROVER` in unit A receives read and approve permissions scoped to A. The base role `PAYMENT_READER` does not make read access tenant-wide if the assignment does not allow it.

If that person has another assignment in B with a different limit, both sources must preserve their own condition bundles. Do not take scope A from one source and combine it with the higher limit of source B.

### 6.1. Avoiding role explosion

If every unit, limit, shift, and date range creates a separate role, the number of roles grows rapidly:

```text
APPROVER_A_10M_MORNING
APPROVER_A_20M_MORNING
APPROVER_B_10M_TEMPORARY
...
```

A cleaner design is to keep roles aligned to business capabilities, while unit, limit, or duration are attributes on the assignment and context policy. Configurable attributes and the sources allowed to grant them must be bounded.

Do not swing to the opposite extreme with a single `EMPLOYEE` role full of hundreds of hidden exceptions. A role must still describe a meaningful responsibility.

### 6.2. Overlapping scopes must be understood accurately

Two assignments do not conflict only when their `scope_id` strings are equal. Permission over all of unit A can cover a subgroup A1. Separation checks must consider intersecting scopes according to the resource model, not merely compare two IDs.

## 7. Separation of duties must be checked on effective permissions

### 7.1. Do not hide conflicting permissions inside a composite role

Suppose we have:

```text
PAYMENT_MANAGER → PAYMENT_PREPARER
PAYMENT_MANAGER → PAYMENT_APPROVER
```

If policy forbids a subject from holding preparation and approval capabilities within the same scope, assigning just one `PAYMENT_MANAGER` role does not eliminate the conflict.

Effective permissions or duty groups must be checked after expanding the hierarchy. Checking only directly assigned role names will miss this case.

Duty groups such as maker, checker, and auditor must be defined from actions with clear semantics. Do not let a new role bypass checks simply because its creator forgot to attach an arbitrary descriptive label.

### 7.2. Static and dynamic separation

| Control | What does it evaluate? | Example |
| --- | --- | --- |
| Static separation | Incompatible capability combinations cannot be granted together within scope | Do not grant both maker and checker in the same unit |
| Dynamic separation | Can the subject perform the action on the specific object? | Order creator cannot approve that same order |
| Session activation limits | Which roles can be used within one session under policy | Activate only one of two conflicting capabilities |

Session limits do not create an additional independent person. Using two sessions or two accounts belonging to the same subject must not bypass the no-self-approval rule.

A static separation policy may conservatively evaluate capabilities reachable through the hierarchy, rather than relying on a temporary deny to tolerate a conflicting structure. Such a policy must be stated clearly so administrators understand why a change is blocked.

### 7.3. Higher roles do not bypass the state machine

Holding `PAYMENT_APPROVE` still requires checking that the record is awaiting approval, in the right round, on the exact content, within validity, and free of subject conflicts.

Holding permission to request execution still requires ensuring the approval remains usable and the same payment intent does not create two disbursements. The hierarchy determines capability origin; transactions, idempotency, and business invariants protect the use of that capability.

## 8. Permission to use a role differs from permission to manage roles

Do not infer the following without dedicated administrative rules:

- Having role A allows assigning A to others.
- Inheriting permissions from role B allows editing B.
- Being allowed to assign base roles allows assigning all roles that inherit from them.
- Being allowed to edit a local role allows connecting it to any administrative role.

Permission administration needs its own permitted scope, such as:

```text
Which roles may be assigned?
To which subjects?
In which units?
With what maximum limits and duration?
Is self-assignment allowed?
Which changes require an independent approver?
```

A permission grantor does not necessarily have permission to exercise every capability they grant. What matters is that they hold administrative authority within a controlled scope, rather than treating their own operational permissions as the sole template for granting.

### 8.1. Editing the hierarchy is a permission-granting path

A person who cannot directly assign `ROLE_ADMINISTRATOR` but can edit a role they hold to inherit from it can still escalate their privileges.

Controls must protect the set of editable roles, the set of referenceable roles, and the extent of effective permission expansion. Checking only the role name at one end of an edge is insufficient.

For role templates shared across multiple tenants, permission to edit templates must be separated from local role administration. An administrator of tenant A must not be able to use a template change to affect tenant B.

## 9. What constraints does a valid graph need?

### 9.1. No cycles

```text
ROLE_A → ROLE_B → ROLE_C → ROLE_A
```

The model in this lesson rejects cycles and self-loop edges. Cycles destroy hierarchy semantics, make attribution hard to trace, and can cause permission-expansion algorithms to loop infinitely or return incomplete results.

Even if set union could be defined over a cyclic graph, that is no reason to silently accept a configuration that violates the published governance model.

### 9.2. Edges must belong to the right catalog and node types

A role edge must not point to a group, resource, or role in another tenant merely because IDs share the same format.

The database should enforce appropriate referential and uniqueness constraints, such as disallowing duplicate identical edges within a catalog. Application checks and data constraints should express the same model.

### 9.3. The graph must have operational bounds

Bounds on the number of roles, edges, or depth can help control resolution time and reviewability. If bounds are exceeded or data is corrupt, do not return permissions from a partially traversed graph as a complete result.

For a catalog purely about permission sets, the graph can be validated and compiled by revision before use. Action-handling paths must still know whether the active snapshot is valid under the revocation contract.

### 9.4. Redundant edges and alternative paths

If A inherits B, B inherits C, and A also inherits C directly, the edge A → C may add no new permissions yet still remain an existing governance path.

Removing the direct edge A → C does not revoke C's permissions if the path through B remains. Change-analysis tools must distinguish structural changes from effective-permission changes.

## 10. Computing a role's permission set: Java example

The following snippet applies only to a catalog where role edges carry no per-path scope, duration, or conditions. Scope and assignment conditions are applied separately when authorizing on an object.

```java
public Set<Permission> permissionsForOneRole(
        RoleId assignedRole,
        CompiledRoleGraph graph) {

    graph.requireValidAndComplete();
    graph.requireContainsActiveRole(assignedRole);

    Set<RoleId> visited = new HashSet<>();
    Set<Permission> permissions = new HashSet<>();
    Deque<RoleId> pending = new ArrayDeque<>();
    pending.push(assignedRole);

    while (!pending.isEmpty()) {
        RoleId role = pending.pop();
        if (!visited.add(role)) {
            continue;
        }

        permissions.addAll(graph.directPermissions(role));
        for (RoleId inherited : graph.inheritedRoles(role)) {
            pending.push(inherited);
        }
    }

    return Set.copyOf(permissions);
}
```

Data types and imports must be implemented in the concrete application. `requireValidAndComplete()` assumes the catalog has been verified for correct scope, acyclicity, and absence of broken references; the `visited` set does not replace input data validation.

In this pure model, reaching the same role via two paths yields the same permissions and adds no per-path conditions, so deduplicating by role ID is safe.

If edges or paths carry distinct limits, an algorithm that merely marks roles as visited can lose semantics. In that case, a resolver that preserves condition bundles and permission provenance is needed, rather than reusing this function as a complete authorization engine.

The function's output is also not the final answer to “may this person approve this order.” Valid assignment, tenant, scope, object, context conditions, and action invariants must still be verified.

## 11. Impact analysis before editing the hierarchy

Suppose we add the edge:

```text
ROLE_X → PAYMENT_APPROVER
```

The affected set does not consist only of users assigned `ROLE_X`. Every role inheriting from `ROLE_X`, along with users receiving those roles via assignments or groups, can also gain approval permissions.

An impact analysis should identify:

- Which effective permissions are added or removed on each affected role.
- Which new conflicting duty combinations emerge.
- Which assignments and subject scopes are impacted.
- Whether sensitive or administrative permissions are introduced into regular roles.
- Whether protected roles or catalog boundaries are crossed.
- Which caches, tokens, or projections might still hold stale permissions.

If the change requires approval, approval evidence must bind to the exact change content and base revision. Do not reuse an old change approval for a different new graph revision.

### 11.1. Role refactoring can accidentally grant extra permissions

For example, before the change:

```text
PAYMENT_READER: READ
PAYMENT_APPROVER: APPROVE, inherits READ from PAYMENT_READER
```

Moving `APPROVE` down into `PAYMENT_READER` to reduce duplicate configuration turns every reader into someone with approval capability. That is a privilege expansion, even if the editor describes the change as “configuration cleanup.”

When refactoring, compare effective permissions before and after rather than checking only that role names or edge counts look similar.

## 12. Updating the hierarchy inside a transaction

### 12.1. Cycle-creation race

```text
Initially, no edge exists between A and B.
T1 checks that adding A → B is valid.
T2 checks that adding B → A is valid.
T1 and T2 both commit.
```

If two transactions merely read the graph and write separate edges without a synchronization protocol, the result can contain a cycle even though each check individually saw a safe state.

A simple design is to lock the catalog head record before modifying the graph. All graph, permission, and local assignment changes affecting the checked invariants must follow the corresponding protocol.

This is coarse synchronization with a throughput cost. It is useful for clarifying correctness; larger systems may choose another mechanism while still protecting the same invariants.

### 12.2. Java service example

The example below manages a tenant-local catalog. It does not automatically update global role templates and does not form a shared transaction with an external IAM system.

Repositories, analyzers, and data types are illustrative components to be implemented. Constructor injection is omitted.

```java
@Service
public class RoleHierarchyManagementService {
    private final RoleCatalogRepository catalogs;
    private final RoleGraphRepository graphs;
    private final AssignmentRepository assignments;
    private final HierarchyImpactAnalyzer impactAnalyzer;
    private final HierarchyAdministrationPolicy administration;
    private final HierarchyChangeApproval changeApprovals;
    private final IdempotencyRepository idempotency;
    private final SecurityAuditRepository audits;
    private final OutboxRepository outbox;
    private final CommandFingerprint fingerprints;

    @Transactional(rollbackFor = Exception.class)
    public HierarchyChangeReceipt addInheritance(
            VerifiedActor actor,
            AddRoleInheritanceCommand command) {

        actor.requireAuthenticated();
        command.validateSyntaxAndLimits();

        RoleCatalogHead head = catalogs.lockForUpdate(actor.tenantId());
        administration.requireHierarchyManagement(actor, head);

        CommandScope scope = new CommandScope(
                actor.tenantId(), head.catalogId(),
                actor.canonicalSubjectId(),
                "ADD_ROLE_INHERITANCE", command.idempotencyKey());
        String fingerprint = fingerprints.forHierarchyChange(command);

        var previous = idempotency.find(scope);
        if (previous.isPresent()) {
            if (!previous.get().fingerprint().equals(fingerprint)) {
                throw new IdempotencyConflictException();
            }
            return previous.get().receipt();
        }

        if (head.revision() != command.expectedRevision()) {
            throw new StaleRoleCatalogException();
        }

        RoleGraph before = graphs.loadCurrentGraph(head.catalogId());
        before.requireValidAndComplete();
        before.requireActiveRolesInCatalog(
                command.receivingRoleId(), command.inheritedRoleId());

        if (command.receivingRoleId().equals(command.inheritedRoleId())) {
            throw new SelfInheritanceNotAllowedException();
        }
        if (before.hasDirectEdge(
                command.receivingRoleId(), command.inheritedRoleId())) {
            throw new InheritanceEdgeAlreadyExistsException();
        }

        RoleGraph after = before.withInheritance(
                command.receivingRoleId(), command.inheritedRoleId());
        after.requireAcyclicAndWithinLimits();

        var assignmentSnapshot = assignments.loadUnderCatalogGuard(
                head.catalogId());
        HierarchyImpact impact = impactAnalyzer.analyze(
                before, after, assignmentSnapshot);

        administration.requireChangeWithinDelegatedAuthority(
                actor, command, impact);
        administration.requireNoForbiddenDutyCombinations(impact);
        changeApprovals.requireSatisfiedWhenNeeded(
                actor, command.approvalReference(),
                head.revision(), impact.digest());

        graphs.insertInheritance(
                head.catalogId(),
                command.receivingRoleId(), command.inheritedRoleId());

        long newRevision = Math.addExact(head.revision(), 1);
        int changed = catalogs.advanceRevision(
                head.catalogId(), head.revision(), newRevision);
        if (changed != 1) {
            throw new ConcurrentRoleCatalogChangeException();
        }

        audits.appendHierarchyChanged(
                actor, command, impact, head.revision(), newRevision);
        outbox.appendRoleCatalogChanged(
                UUID.randomUUID(), actor.tenantId(),
                head.catalogId(), newRevision);

        HierarchyChangeReceipt receipt = new HierarchyChangeReceipt(
                head.catalogId(), newRevision, impact.digest());
        idempotency.insert(scope, fingerprint, receipt);
        return receipt;
    }
}
```

The `final` dependencies must be initialized via a constructor. With standard Spring proxy-based transactions, the call must pass through a managed bean for the annotation to take effect. Involved repositories must use the same transaction manager as the example.

Locking the catalog head only holds meaning if every path modifying data on which the invariants depend follows the chosen protocol. An administrative SQL tool or an import path that skips the lock can break this guarantee.

The example performs impact analysis inside the protected region to keep the model clear. For large datasets, a plan can be prepared outside the transaction and then the revision and dependencies verified before commit; when concurrent changes occur, re-analyze rather than using a stale plan.

### 12.3. Role of outbox and audit

Audit records, edge changes, revision increments, and outbox entries must be written in the same local transaction. If writing any mandatory component fails, do not treat the hierarchy change as completed.

The outbox can notify caches or policy compilers, but delayed events do not automatically satisfy immediate-revocation requirements. The authorization path must have an explicit version or staleness contract.

Rejected attempts may need a separate audit path because a rolled-back change transaction will not retain records written inside that same transaction.

## 13. Revocation, role deletion, and alternative inheritance paths

### 13.1. Removing an edge does not equal losing permissions

If A inherits C through both B and D, removing A → B still leaves the path A → D → C. Administrative tools should display remaining permission sources rather than merely reporting that an edge was deleted.

Similarly, removing a direct assignment does not revoke permissions if the subject still receives the role through a group or another assignment.

### 13.2. Deleting a role requires handling references

Before deleting or retiring a role, know:

- Which roles inherit from it.
- Which assignments, groups, and workflows reference it.
- Whether accepted commands depend on historical grant evidence.
- Which revision will explain historical decisions.

Do not reuse an old role ID for a different task and reinterpret history. Retain a retired status or appropriate revision history rather than erasing the semantics that were used.

### 13.3. Expired/revoked roles and already-accepted commands

A new request after revocation must be evaluated against current permissions. A valid command accepted earlier may have its own continuation, cancellation, or re-evaluation contract.

Do not use stale role tokens to grant new permissions; likewise, do not automatically revert an in-flight payment with an unknown outcome to a state that allows re-disbursement merely because the role was revoked.

## 14. Tokens, caches, and hierarchy rollout

### 14.1. Role sets in tokens are snapshots

Adding or removing edges does not automatically alter already-issued tokens. If a service expands roles against a new catalog, its behavior may differ from a service trusting a pre-packaged permission set.

Identify the authoritative source for role assignments, hierarchy revisions, and check timing. If permission replicas are used, revocation delay bounds must be stated accurately for the actual mechanism.

### 14.2. Caches must cover indirect dependencies

Changing a base role's permissions can affect many roles above it. Invalidating only by users directly assigned the base role will miss indirect holders.

Catalog revisions, dependency tracking, or another mechanism can be used. A short TTL reduces staleness duration but is not proof of immediate revocation.

### 14.3. Safe rollout of changes

A workflow may consist of:

1. Check graph structure, sensitive permissions, and separation of duties.
2. Compare effective permissions before and after across affected assignments.
3. Verify change approval bound to the exact revision and content.
4. Write the change and revision atomically.
5. Update the compiler or cache, and monitor usage of old revisions.
6. Verify actual decisions and prepare a configuration rollback plan.

A new evaluator can be run in shadow/parallel mode to compare decisions, without executing business operations twice. If configuration needs to be rolled back, that is a new audited permission change; do not erase the trace of the revision that was applied.

## 15. Typical design mistakes

### 15.1. Using role ordinals as permission levels

```java
// Dangerous model if every role is assumed to sit on a single axis.
if (userRole.ordinal() >= Role.MANAGER.ordinal()) {
    approvePayment();
}
```

Audit, operations, and permission-administration roles are usually not comparable on a single high–low axis. Enum order is a program detail, not business policy.

Require a specific action and evaluate the supporting roles, scope, and necessary conditions.

### 15.2. Management roles automatically inheriting all subordinate permissions

A manager may need to view summaries or assign work without needing to directly perform every sensitive operation. Automatic inheritance along HR reporting lines can break separation of duties.

### 15.3. Using a bundled role to bypass combination checks

If the system only forbids assigning two role names simultaneously, an administrator can create a new role inheriting both and assign it once. Policy must evaluate effective capabilities and impacted scope.

### 15.4. Modifying a base role to grant permissions in bulk

Someone authorized to edit a widely used role adds a sensitive permission to it, causing many subjects to receive it indirectly. Protect edit permissions on base roles and perform impact analysis before applying changes.

### 15.5. Relying on role names or prefixes

Rules like “any role starting with `ADMIN_` can do everything” create hidden semantics. If users can name or import roles, the name becomes a privilege escalation path.

Roles need stable IDs and explicitly declared permissions; name strings should serve only administrative identification or display as designed.

### 15.6. Protecting only the permission-granting UI

Imports, administrative APIs, IAM sync jobs, and operational scripts can all modify roles or assignments. Every mutation path must enforce the same invariants for catalog, acyclicity, scope, and separation of duties.

## 16. Testing the hierarchy and abuse paths

### 16.1. Structural and effective-permission tests

| Scenario | Outcome to prove |
| --- | --- |
| Role inherits from a base role | Has exact base permissions in the declared direction |
| Only assigned the base role | Does not inherit permissions from higher roles in reverse |
| Multi-level inheritance | Full transitive permissions without dropping assignment scope |
| Diamond graph with two paths to read role | Single read permission, no doubled limits or subjects |
| Two independent roles both inherit read permission | No automatic subsumption between the two roles |
| Adding self-loop or cycle | Rejected; graph and revision unchanged |
| Referencing role in another tenant or catalog | No cross-boundary edge created |
| Duplicate edge | Consistent behavior; no duplicate records or permissions |
| Graph exceeding bounds or incomplete | Does not grant permissions from partial resolution |

### 16.2. Scope and separation-of-duties tests

1. A person with an approval role in A cannot approve payments in B.
2. Limits from an assignment in B cannot be combined with scope A.
3. A composite role inheriting both maker and checker is handled properly under static conflict policy.
4. A person holding both creation and approval capabilities cannot self-approve their own record when dynamic policy forbids it.
5. Two accounts or two sessions of the same subject do not create two independent people.
6. An auditor role does not inherently grant permission to edit transactions to close findings.
7. A permission-administration role does not inherently grant payment-operation permissions.
8. Invalid state, expired approval, or duplicate command is still blocked even if the subject holds a highly inheriting role.

### 16.3. Hierarchy administration tests

| Scenario | Outcome to prove |
| --- | --- |
| Person only assigned a role tries to edit edges | Lacks corresponding administrative permission |
| Local administrator connects regular role to protected system role | Does not expand permissions beyond delegated scope |
| Self-adding edge so held role inherits administrative permissions | Blocked or requires independent workflow per policy |
| Change approval based on stale revision | Not applied to new unapproved impact |
| Adding sensitive permission to base role | Indirect impact detected and controlled |
| Renaming role to an admin prefix | Does not generate new permissions |

### 16.4. Concurrency tests

Use two independent transactions and a barrier or latch, rather than relying on `sleep` to hope a race reproduces.

```text
A. T1 adds A → B, T2 concurrently adds B → A.
   Outcome: cannot commit a cycle; the trailing transaction must validate
   against the valid revision after the competing change.

B. T1 edits hierarchy to add checker capability to role X.
   T2 concurrently assigns X to a person already holding maker in the same scope.
   Outcome: synchronization protocol prevents forbidden combination from co-committing.

C. T1 removes one inheritance path, T2 uses a remaining valid alternative path.
   Outcome: decision accurately reflects the truly remaining permission source.
```

If membership from an external source does not participate in the local locking protocol, tests and documentation must reflect that consistency limit. Do not use a single-database transaction model to claim immediate guarantees over external IAM.

### 16.5. Failure, retry, and cache tests

- Edge written but mandatory audit or outbox fails: entire transaction rolls back.
- Commit succeeds but response is lost: same key returns the original receipt without advancing revision again.
- Same key but changed source role, receiving role, or approval reference: conflict by fingerprint.
- Removing one edge while an indirect path remains: permissions remain per model; tools do not falsely report full revocation.
- Adding deny or revoking permission while stale cache exists: system satisfies version and revocation-delay contract.
- Consumer or batch uses stale token: creates no new permissions outside the defined contract.

Verify graph data, revision, affected assignments, audit logs, and actual decisions. Mocking a repository does not prove real database locking, unique constraints, or commit boundaries.

## 17. Design decision checklist

| Question | Sign of a clear design |
| --- | --- |
| What does a role edge mean? | Inheritance direction is documented and tested consistently |
| What responsibility does a role describe? | Has an explicit action list and concrete owner |
| Why is this inheritance relationship needed? | Reasonable capability reuse, not just job titles |
| Where is scope preserved? | Assignments and policies do not drop tenant or limits |
| How are conflicting permissions found? | Computed over effective capabilities and intersecting scopes |
| Who can edit the hierarchy? | Administrative permissions and referenceable role scopes are bounded |
| Who is affected by a change? | Impact analysis covers roles and subjects receiving indirect permissions |
| What keeps the graph valid under concurrency? | Locking protocol, versioning, or equivalent mechanism |
| When does revocation take effect? | Tokens, caches, and accepted commands have explicit contracts |
| Can historical decisions be explained? | Retains revision, permission provenance, and necessary audit |

## 18. Design exercise

Design a role hierarchy for a multi-unit payment-order workflow with responsibilities for reading, preparing, approving, requesting execution, processing commands, and auditing. There is a separate permission-administration team that must not inherently use payment permissions.

Describe:

1. Which role inherits permissions from which role, and why that relationship serves a real need?
2. Which roles should not have a subsumption relationship, even if real-world job titles have seniority levels?
3. How do assignments bound tenant, unit, limits, and duration?
4. How are maker–checker conflicts detected if introduced through a composite role?
5. Who may edit edges and what mechanism blocks self-escalation via the hierarchy?
6. When adding a permission to a base role, how is the entire set of affected subjects determined?
7. How are two competing changes prevented from creating a cycle or a forbidden duty combination?
8. How are tokens, caches, and accepted commands handled after removing an edge or revoking a role?

A satisfactory design must demonstrate that the hierarchy enables capability reuse while preserving clear scopes, independent responsibilities, and mandatory business conditions at the point of permission use.
