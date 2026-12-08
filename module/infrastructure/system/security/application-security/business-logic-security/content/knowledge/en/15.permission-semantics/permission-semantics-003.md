# Permission inheritance — Permission inheritance and effective permission semantics

## 1. What problem does permission inheritance solve?

A system with many roles, groups, and resources becomes hard to manage if every permission must be assigned directly to every person on every object. Inheritance enables policy reuse: a role receives the permissions of another role, child-group members inherit certain permissions of a parent group, or a child resource inherits permissions from ancestor resources.

However, inheritance also introduces indirect permission-granting paths that administrators easily overlook. A small change to a group, role, or resource location can expand the permissions of many subjects without adding a single direct grant record.

In business logic protection, the critical question is:

> Through which grant paths, and under what still-valid conditions, does a subject have permission to perform this action on this object?

Without a clear answer, systems easily suffer from flaws such as:

- Reversing the inheritance direction so a basic role receives administrative permissions.
- Losing tenant or organizational-unit scope when expanding roles.
- Revoking one source while the permission remains active through another group.
- Combining one source's limit with another source's scope to fabricate a permission never granted.
- Allowing resource moves so an object inherits permissions from a target folder.
- Using a parent role to accidentally bypass separation of duties or approval steps.

This lesson models inheritance types, effective-permission evaluation, denial handling, revocation, and testing indirect grant paths.

## 2. Distinguishing relationship types

Do not use a single `parentId` field or one `inherits()` function for every kind of relationship without stating its semantics.

| Relationship type | What is propagated | Example |
| --- | --- | --- |
| Role inheritance | Set of permissions or capabilities received by a role | Supervisor role inherits view permissions of analyst role |
| Nested groups | Membership used to receive related grants | Child-group members receive grants assigned to parent group per policy |
| Resource inheritance | An ancestor grant applies down to child resources | Permission to view a case folder propagates to cases inside |
| Action implication | One permission entails another if explicitly defined | Permission to edit a draft may entail permission to read the draft |
| Delegation | One subject grants bounded execution rights to another subject | A manager delegates processing rights while on leave |

Delegation is not synonymous with role inheritance. It has its own grantor, grantee, limits, duration, and revocability. Action implication does not automatically exist merely because permission names look related either.

For example, `EDIT_REQUEST` does not implicitly include `APPROVE_REQUEST`, `CHANGE_OWNER`, or `CHANGE_PERMISSION`. These are distinct business actions that must be defined separately.

## 3. Defining inheritance direction clearly

### 3.1. Roles receiving permissions from other roles

In this lesson, the convention:

```text
SUPERVISOR → ANALYST
```

means `SUPERVISOR` receives the permissions of `ANALYST`.

When a person is assigned `SUPERVISOR`, the resolver follows the edge to `ANALYST` to gather additional permissions. Someone holding only `ANALYST` does not traverse the edge backward to receive `SUPERVISOR`'s permissions.

```mermaid
flowchart LR
    U[Subject] -->|assigned| S[SUPERVISOR]
    S -->|inherits permissions from| A[ANALYST]
    A -->|grants| R[REPORT_READ]
    S -->|directly grants| E[REPORT_EXPORT]
```

In the diagram, someone with `SUPERVISOR` can receive both report reading and exporting within the grant's scope. Someone with `ANALYST` receives only read permission unless another grant source exists.

Titles such as "senior", "manager", or a higher job title do not automatically determine inheritance edges. An HR manager does not need all financial transaction permissions of employees simply because of title.

### 3.2. Child groups as members of parent groups

Suppose:

```text
User is a member of TEAM_A.
TEAM_A is a member of FINANCE_ALL.
FINANCE_ALL is granted REPORT_READ in unit X.
```

If the system supports this nested-group semantics, the user can receive read permission in X. Someone belonging only to `FINANCE_ALL` does not automatically become a member of `TEAM_A`.

Do not assume every platform supports nested groups or the same propagation direction. You must verify the semantics in the implemented model.

### 3.3. Resource permissions propagate from ancestors down to children

In a resource tree, the resolver typically walks up from the target resource to ancestors to find grants, whereas a grant's applicability propagates downward from ancestors.

```text
Unit X
└── November Case Bundle
    └── Case P-123
```

Permissions on Case P-123 do not automatically grant permissions on sibling cases or on the parent bundle. Ancestor permissions also propagate downward only when the grant and policy permit it—having a parent–child relationship does not automatically propagate every action.

## 4. A grant must retain its meaning across inheritance

A permission grant record should be understood as a complete structure:

```text
Grant = {
    grant_id,
    subject_or_role,
    effect,
    action,
    resource_type,
    scope,
    conditions,
    not_before,
    not_after,
    propagation_rule,
    policy_revision
}
```

Inheritance must not drop the tenant, unit scope, amount limit, or validity window of the original grant.

Example:

```text
Employee has SUPERVISOR in unit A.
SUPERVISOR inherits REPORT_READ from ANALYST.
```

The result is read permission scoped to unit A, not permission to read every report system-wide simply because `ANALYST` is defined as a shared role template.

If global role templates are used, templates must be applied within a bound grant scope. Do not turn role-definition reuse into an edge that leaks across tenants.

### 4.1. Conditions along a grant path

A grant path may consist of:

```text
subject → child group → parent group → role → inherited role → grant
```

That path supports permission only when every required element remains valid:

```text
valid(path, request) =
    membership_is_active
    AND inheritance_edges_are_allowed
    AND grant_is_active
    AND matching_action_and_resource_type
    AND object_within_scope
    AND all_conditions_along_path_satisfied
```

If elements carry time windows, the path's effective validity window is the intersection of those windows:

```text
effective_not_before = max(all not_before)
effective_not_after  = min(all not_after)
```

If the intersection is empty, the path grants no permission. An unexpired grant does not keep a permission alive when a required membership or delegation has expired.

### 4.2. Do not widen conditions during propagation

Along a normal grant path, scopes and conditions combine conjunctively—all must be satisfied together. For example, if a grant applies to A and a grant edge restricts to a subset of A, the outcome cannot exceed that subset.

If monetary limits of the same kind and unit appear along a path, the allowed amount cannot exceed the strictest limit applying along that path. Do not compare limits in different currencies or for different action types as numbers with the same meaning.

Any intentional privilege expansion must be expressed via a dedicated grant or policy, not hidden under the label of "inheritance."

## 5. Multiple grant paths: do not mix conditions into new permissions

A subject may receive the same action from multiple sources:

```text
Source 1: allowed to process in unit A, up to 1 million per order.
Source 2: allowed to process in unit B, up to 100 million per order.
```

A dangerous bug is computing:

```text
scope = A or B
limit = max(1 million, 100 million)
```

and thereby allowing 100 million to be processed in A. Neither source ever granted that permission.

Instead, each source must keep its condition bundle intact:

```text
allowed =
    (object_in_A AND amount <= 1_million)
    OR
    (object_in_B AND amount <= 100_million)
```

When selecting an allow source, select the complete evidence and conditions of that single source. Do not take scope from one path, validity from another, and authentication level from a third to synthesize a permission never granted.

### 5.1. Multiple sources do not necessarily stack independently

Two grants each allowing refunds up to 10 million do not automatically sum to a 20 million limit. Summing limits, picking the highest limit, or requiring multiple conditions together must be explicitly defined by policy.

Similarly, one person holding two reviewer roles must not be counted as two independent approvers. Permission inheritance does not create an extra subject.

### 5.2. Obligations also belong to the supporting path

If one path requires additional approval or mandatory auditing, do not drop that obligation when relying on that path's permission.

If another path genuinely grants permission under different conditions, the system must apply the defined path-selection policy. If a requirement such as step-up authentication must apply regardless of source, make it a common mandatory guard rather than attaching it to only one role and letting another role bypass it.

## 6. Allow permissions and deny permissions

There is no universal rule that direct permissions always beat inherited permissions, or that specific resources always beat ancestors. The combination semantics used by the system must be explicitly published.

In this lesson's model, the chosen semantics are:

1. Mandatory safeguards such as tenant, business state, and separation of duties must be satisfied.
2. If an applicable valid `DENY` exists, deny.
3. If there is no `DENY` and at least one complete `ALLOW` path exists, allow together with corresponding obligations.
4. If there is no allow path, deny.
5. If required data is undetermined or resolution is incomplete, do not execute the action requiring that decision.

| Scenario | Result under this model |
| --- | --- |
| Only `ALLOW` from parent role via valid path | May allow |
| No applicable grant | Deny due to lack of permission |
| Direct `ALLOW` and applicable inherited `DENY` | Deny |
| Inherited `ALLOW` and applicable direct `DENY` | Deny |
| `DENY` present but wrong action or scope | Not treated as a denial for this request |
| `ALLOW` present but part of mandatory policy unresolved | Insufficient basis to execute |

A system may choose different semantics, such as prioritizing the rule closest to the resource. In that case, conflict cases must be documented and tested specifically; do not borrow the names `ALLOW` and `DENY` and assume the same behavior as the model above.

### 6.1. Lack of permission differs from explicit denial

Lack of an `ALLOW` can be resolved by issuing a valid new grant. An active `DENY` may continue to block even if allow grants are added.

This distinction matters when explaining why adding a role did not unlock a permission, or why an administrative role cannot override a prohibition policy.

## 7. Inheritance on resource trees and propagation boundaries

### 7.1. Grants must state whether they propagate downward

Examples of propagation modes:

```text
SELF_ONLY
DIRECT_CHILDREN
DESCENDANTS_OF_ALLOWED_TYPE
```

Exact names depend on the model, yet you must know whether a permission applies to the node itself, direct children, or all descendants, and to which resource types.

Permission to view a folder does not necessarily mean permission to download every document inside. Permission to manage a case also does not implicitly grant permission to manage that case's ACL.

### 7.2. Breaking inheritance must have precise semantics

A "break inheritance" feature can drastically alter who has access. It is therefore a permission-management operation, not an attribute that someone with content-edit permission can toggle freely.

In the example model, a resource boundary blocks optional inherited `ALLOW` grants from ancestors. `DENY` rules are still evaluated according to their defined applicability scope; this boundary does not automatically erase an active prohibition.

Mandatory tenant-level or business-level safeguards lie outside this optional allow-inheritance mechanism. A case owner cannot break inheritance to disable separation of duties or allow editing a locked case.

If a product chooses to let breaking inheritance also suppress certain optional deny rules, it must clearly classify which rules may be severed and who is authorized to do so. Do not let an ambiguous UI toggle accidentally disable mandatory protection policies.

### 7.3. Moving a resource is a permission change

When a case moves from bundle A to bundle B:

- Grants from ancestors of A may cease to apply.
- Grants from ancestors of B may begin to apply.
- Descendants of the case may also be affected if they inherit through it.
- Caches and materialized effective-permission copies may become stale.

A move operation must check permissions on the object, source, and destination per policy. Do not let someone with case-edit rights set `parentId` to a location they administer in order to gain ACL management rights or move the case out of a restricted scope.

Moving to another tenant usually requires a dedicated transfer workflow, not merely editing a parent–child edge. Cycles in the resource tree must also be blocked.

## 8. Inheritance does not replace business rules

Suppose `PAYMENT_SUPERVISOR` inherits request-creation rights from `PAYMENT_REQUESTER` and has its own approval permission. That does not mean a single subject can self-approve a request they created.

Two layers of conditions must be preserved:

```text
has_APPROVE_PAYMENT_permission_from_a_valid_source
AND approver_does_not_conflict_with_creator
AND request_is_in_valid_state
AND approval_round_and_content_match
AND other_business_conditions
```

A role inheriting permissions across multiple levels must still obey state, limits, approval validity, and financial invariants. Never add an `if ADMIN then skip all checks` branch merely to simplify inheritance handling.

### 8.1. Permission conflicts must be evaluated over effective permissions

Checking only directly assigned roles can miss conflicts:

```text
User has ROLE_X.
ROLE_X inherits MAKER via one branch.
ROLE_X inherits AUDITOR via another branch.
```

If `MAKER` and `AUDITOR` conflict in that scope, the composite role still causes a conflict even though its name does not appear in a direct exclusion list.

When changing inheritance edges or adding permissions to a role, evaluate the impact on indirect recipients, not just direct holders of the edited role.

## 9. Graph model and configuration validation

### 9.1. Identifiers must be typed and scoped

A node should be identified with sufficient disambiguation, for example:

```text
(tenant_id, node_type, node_id)
```

Do not let a group's ID accidentally collide with a role ID and be treated as the same node type. Cross-tenant edges must never appear merely because an expansion query forgot a tenant filter.

Shared role templates may be a distinct policy node type, yet applying a template must still preserve the tenant's grant scope. This must be an explicitly designed relationship, not an assumed exception during resolution.

### 9.2. Preventing cycles

```text
ROLE_A → ROLE_B → ROLE_C → ROLE_A
```

In a simple set-union model, a fixed point might be defined for a cycle. However, cycles make provenance explanation, validity windows, revocation, and complexity control difficult.

The model in this lesson requires an acyclic role-inheritance graph. Check when adding edges and maintain defenses when reading corrupted or imported data.

Do not handle cycles merely by skipping visited nodes and treating the partial permissions collected so far as complete. If configuration is invalid or resolution aborts, the execution path must know the result is not trustworthy.

### 9.3. Depth and node limits

Deeply nested groups or roles increase load and create hard-to-investigate bugs. Depth, edge count, and evidence size may be bounded per configuration policy.

If limits are exceeded during evaluation, do not return `PERMIT` from a partially traversed graph. An unread branch could contain a prohibition or alter permission-source semantics. Return an incomplete-evaluation result and record an appropriate error.

### 9.4. A visited-node set alone may not suffice

The same role may be reachable via two paths with different scopes or validity periods. If an algorithm marks "role already processed" and discards all other paths, it may drop a valid source or mix conditions.

The resolver must preserve the necessary semantic path state, or use a compiled policy representation that keeps conditions intact. Do not copy a naive graph-traversal algorithm and assume it computes effective permissions accurately.

## 10. Computing effective permissions step by step

A general workflow:

1. Authenticate the subject and determine the trusted tenant.
2. Load the target object together with ownership and ancestor metadata from authoritative sources.
3. Obtain a consistent snapshot of required assignments, groups, roles, grants, and policy revision.
4. Validate configuration, edge types, cycles, and snapshot completeness.
5. Resolve source paths while preserving scope, validity, conditions, and provenance.
6. Check mandatory safeguards that cannot be bypassed by inheritance.
7. Evaluate deny rules and allow sources under the chosen semantics.
8. If allowed, select a complete supporting source and determine required obligations.
9. Apply the decision at the action entry point still protected by an appropriate transaction or version.
10. Record sufficient evidence to explain the decision.

Here, `provenance` means traceability metadata: which original grant, assignment, group, role edge, or resource ancestor contributed to the permission. It need not be returned in full to the client; it may be restricted to audits and authorized admin tools.

## 11. Java example: evaluating permission sources without dropping conditions

### 11.1. Example scope

The snippet below illustrates a pure-logic evaluator. It does not fetch data from IAM, manage transactions, or perform business updates.

Assumed components:

- `PolicySnapshot` is an immutable, complete, versioned snapshot for the request.
- `PermissionPathResolver` preserves each path's conditions, not merely a set of permission names.
- `FrozenAuthorizationContext` holds trusted-source context and the chosen gate timestamp.
- `RequiredGuards` checks mandatory conditions such as tenant, state, or separation of duties.
- `PathEvaluator` evaluates a full path, returning `MATCH`, `NO_MATCH`, or `INDETERMINATE`.
- `SupportSelector` chooses one complete supporting allow source along with corresponding obligations.

This is design code; types and dependencies must be implemented for the specific system.

```java
public final class InheritedPermissionEvaluator {
    private final PermissionPathResolver resolver;
    private final RequiredGuards requiredGuards;
    private final PathEvaluator pathEvaluator;
    private final SupportSelector supportSelector;

    // Constructor initializing dependencies omitted.

    public AuthorizationDecision evaluate(
            VerifiedActor actor,
            BusinessAction action,
            ResourceSnapshot resource,
            FrozenAuthorizationContext context,
            PolicySnapshot snapshot) {

        actor.requireAuthenticated();

        if (!snapshot.isCompleteFor(actor, action, resource)
                || !snapshot.isStructurallyValid()) {
            return AuthorizationDecision.indeterminate(
                    "POLICY_SNAPSHOT_UNUSABLE");
        }

        GuardResult guard = requiredGuards.evaluate(
                actor, action, resource, context, snapshot);
        if (guard.isDenied()) {
            return AuthorizationDecision.deny(guard.safeReasonCode());
        }
        if (guard.isIndeterminate()) {
            return AuthorizationDecision.indeterminate(
                    "REQUIRED_GUARD_UNRESOLVED");
        }

        Resolution resolution = resolver.resolve(
                actor, action, resource, snapshot);
        if (!resolution.isComplete()) {
            return AuthorizationDecision.indeterminate(
                    "INHERITANCE_RESOLUTION_INCOMPLETE");
        }

        List<GrantSupport> allows = new ArrayList<>();
        boolean unresolved = false;

        for (PermissionPath path : resolution.paths()) {
            PathEvaluation evaluation = pathEvaluator.evaluate(
                    path, actor, action, resource, context);

            if (evaluation.outcome() == PathOutcome.INDETERMINATE) {
                unresolved = true;
                continue;
            }
            if (evaluation.outcome() == PathOutcome.NO_MATCH) {
                continue;
            }

            if (path.effect() == GrantEffect.DENY) {
                return AuthorizationDecision.deny(
                        "APPLICABLE_DENY", evaluation.proof());
            }

            allows.add(evaluation.wholeGrantSupport());
        }

        if (unresolved) {
            return AuthorizationDecision.indeterminate(
                    "REQUIRED_PATH_EVALUATION_UNRESOLVED");
        }

        var selected = supportSelector.selectWholeSupport(
                allows, context, snapshot.requiredObligations());

        if (selected.isEmpty()) {
            return AuthorizationDecision.deny(
                    "NO_ENFORCEABLE_ALLOW_SUPPORT");
        }

        return AuthorizationDecision.permit(
                selected.get(), snapshot.revision());
    }
}
```

Under this model, a single matching deny rule suffices to deny immediately. If no definite deny occurred yet a required evaluation remained indeterminate, the outcome must not be promoted to allow simply because an `ALLOW` was found on another branch.

`wholeGrantSupport()` must preserve the exact condition bundle and evidence of the evaluated path. `selectWholeSupport()` must not synthesize a new grant by mixing favorable parts from multiple sources.

If an action requires multiple permissions simultaneously—such as reading a source and writing a target—the policy layer for that action must require all corresponding decisions. The example only illustrates selecting one complete supporting source for a single permission request, not solving every business combination automatically.

### 11.2. Enforcement point still requires concurrency protection

A business service may be structured as:

```text
BEGIN
  acquire permission snapshot under an appropriate versioning or locking protocol
  lock the object and necessary business data
  construct current context
  evaluate inherited permissions
  fulfill obligations and perform conditional business update
  record mandatory audit and outbox
COMMIT
```

Locking order and snapshot retention depend on design. Every path changing permissions and related data must follow a compatible protocol; merely placing `@Transactional` around an external IAM call does not produce a cross-system consistent snapshot.

## 12. Revoking permissions when multiple sources exist

Suppose a person receives report-viewing permission via:

```text
Path 1: direct assignment of role ANALYST.
Path 2: membership TEAM_A → FINANCE_ALL → ANALYST.
```

Deleting the direct assignment removes only Path 1. The permission remains active if Path 2 is valid.

Therefore, "grant deleted" and "subject lost effective permission" are two different conclusions. Admin tools need to show remaining sources so revokers do not draw wrong conclusions.

### 12.1. Revoking one source or revoking effective access?

Two intents must be separated:

- Removing a specific assignment or membership.
- Ensuring the subject can no longer perform the action within a given scope.

The second intent may require removing multiple sources or adding an appropriate deny rule if the model allows it. Deny rules also require administrative authorization, clear scope, justification, and revocability; do not use an overly broad deny as a hasty patch for an unexamined permission source.

### 12.2. Materialized permission tables must track sources

If the system stores `effective_permission` for speed, it must know which assignments, groups, role edges, grants, resource ancestors, and policy revisions that result depends on.

A boolean `has_permission=true` flag is insufficient when one source expires while another remains active. Simply counting paths is also insufficient if paths carry different scopes or conditions, have cycles, or have expiration times.

### 12.3. Old tokens may still carry stale roles or permissions

Revoking in the database does not automatically modify already issued tokens. If the execution path trusts permission lists inside a token until TTL expires, revocation experiences latency matching that contract.

Choose an appropriate mechanism: checking permission version, querying current state, or another revocation mechanism the system genuinely supports. Do not claim immediate revocation while still accepting an unverified stale copy of permissions.

## 13. Caches and graph versioning

### 13.1. Changes that can invalidate caches

- Adding or removing membership.
- Changing role or group inheritance edges.
- Editing a base role's permissions.
- Expiration of a grant or conditional edge.
- Adding a `DENY` or changing a resource inheritance boundary.
- Moving a resource to another ancestor.
- Changing policy revision or identity links used for separation of duties.

Do not invalidate only the caches of direct holders of the modified role. Inheriting roles, nested groups, and indirect subjects can also be affected.

### 13.2. Do not mix versions

A result can be wrong if it uses pre-change membership, post-change role graph, and a different version of the resource tree. Define snapshots or version checks sufficient to know decisions rely on a valid combination.

Scoped versions or epochs can invalidate aggregated results. The specific mechanism must balance update cost against revocation requirements, while covering every dependency capable of altering permissions.

### 13.3. TTL does not replace revocation handling

A cache entry should not outlive the time limit of the supporting source being used. Even an accurate TTL does not handle early revocation or newly added denies without a proper verification mechanism.

UI display caches may have different requirements than caches used for sensitive data mutations. A button still appearing in the UI is not proof that the server must allow the action.

## 14. Governing graph changes as permission changes

### 14.1. Adding a permission to a base role can expand access widely

Suppose many managerial roles inherit from `ANALYST`. Adding `EXPORT_SENSITIVE_DATA` to `ANALYST` can unlock data export for all inheriting roles and all associated subjects.

Do not inspect only direct members of `ANALYST`. Assess effective-permission impact before and after the change across the scopes requiring protection.

### 14.2. Graph-editing permission is not content-editing permission

Actions such as changing a parent role, modifying group nesting, breaking inheritance, or moving into a broad grant region must have dedicated administrative authorization.

If someone allowed only to edit a case can alter edges that determine permissions on that very case, they can escalate privileges even without a direct `grantPermission` endpoint.

### 14.3. Audits must retain historical versions

To explain a past decision, you need the graph and policy revision from that time. Keeping only current configuration makes it hard to prove after a role edit why an operation was once permitted.

Change audits should include the actor, scope, before/after edges or grants, reason, revision, and approval details if required by workflow.

Do not send the entire sensitive permission graph to arbitrary users just to explain an error. Tracing tools need proper read permissions and scoped output.

## 15. Typical abuse scenarios

### 15.1. Parent role accumulates excessive permissions

A composite role is created for convenience yet inherits creation, approval, and reconciliation rights over the same scope. If the application trusts only the manager role name, a user can walk through the entire control chain.

Check effective permission combinations and subject-level separation rules, not just directly assigned role names.

### 15.2. Groups allowed to self-manage membership

If a user can add themselves to a child group that inherits financial permissions from a parent group, group membership management becomes a privilege-escalation path.

Group-management permissions must account for effective permissions that members will inherit, especially when groups serve both ordinary collaboration and sensitive authorization.

### 15.3. Moving objects to change who is authorized

A user moves a case to a branch with a favorable grant, alters permissions, and moves it back. The system checks only case-edit permission and ignores the authorization impact of changing the parent.

Protect resource-relationship changes and keep before/after audits. Permissions arising during the interim move must also be evaluated against the exact snapshot and object.

### 15.4. Abusing aliases or links instead of real parent relationships

A shortcut or display link is not necessarily a permission-inheritance edge. If the system mistakes every link for a parent, a user can create a shortcut under a folder they manage to access objects elsewhere.

Only relationships defined by the permission model may participate in permission calculation. Permissions on the link and permissions on the target must be checked according to the chosen semantics.

### 15.5. Using stale permission copies after revocation

A worker or secondary API uses precomputed permissions while the primary path has revoked them. The same business action then has two different protection levels.

Cover HTTP, queues, imports, batches, and admin tools alike. If a command validly accepted prior to revocation has a separate continuation contract, distinguish it from a new request relying on stale permissions.

## 16. Testing semantics and attack scenarios

### 16.1. Testing direction and scope

| Scenario | Outcome to prove |
| --- | --- |
| Assigning inheriting role | Receives exact source-role permissions within scope |
| Assigning only base source role | Does not inherit exclusive permissions of managerial role upward |
| Member of child group | Receives parent-group permissions only per supported relation |
| Member of parent group only | Does not automatically gain membership in all child groups |
| Grant in tenant A expanded via role template | Does not drop tenant or grant access in B |
| Grant on child resource | Does not automatically grant access on parent or siblings |
| `SELF_ONLY` grant on ancestor | Does not apply down to descendants |
| Same ID across different node types or tenants | Not merged inside the graph |

### 16.2. Testing source combination

| Scenario | Outcome to prove |
| --- | --- |
| Small limit in A, large limit in B | Cannot apply B's limit to objects in A |
| Two sources granting the same action | Neither sums limits nor counts as two approvers unless policy permits |
| One path expired, another still active | Permission retained or lost accurately based on remaining sources |
| Direct grant removed while indirect membership remains | Revocation tool and decisions reflect remaining active permission |
| Direct `ALLOW` meets applicable inherited `DENY` | Denied under this lesson's model |
| `DENY` in a different scope | Does not accidentally block objects outside deny scope |
| One policy branch unresolved | Does not permit from favorable partial results |
| Mandatory obligation unsupported or fails | Does not produce effects from an unfulfilled permit |

### 16.3. Testing state, SoD, and resource trees

1. A composite role inheriting both create and approve cannot self-approve a case by the same subject when policy forbids it.
2. Someone with content-edit permission does not automatically have ACL-edit or break-inheritance rights.
3. Moving a resource checks source, destination, and object permissions accurately.
4. Moving does not strip mandatory prohibitions or cross tenants.
5. Shortcuts do not automatically become permission-granting edges for target resources.
6. Locked resources cannot be edited solely due to inherited edit permission.
7. Changing parent or adding role permissions invalidates all affected caches accurately.

### 16.4. Testing malformed graphs and resource limits

Create configurations with cycles, invalid cross-type edges, depth exceeding limits, and multiple paths to the same role with differing conditions.

Outcomes must distinguish un-evaluatable configurations from normal insufficient-permission denials per the chosen operational contract. In all cases, never execute merely because traversal encountered an allow grant before hitting the error.

Also verify that unauthorized graph edits are blocked in APIs, imports, and admin tools, not just in the UI.

### 16.5. Testing concurrency, caching, and revocation

Use independent transactions or workers with barriers or latches to control scheduling rather than relying on `sleep`.

```text
A. Request is computing permissions when membership is revoked.
   Outcome: follows defined authoritative snapshot or gate,
   never uses an out-of-contract mixed-version combination.

B. Resource changes parent while a write request awaits a lock.
   Outcome: permissions checked against appropriate resource relations
   at the mutation point, or request rejected due to stale version.

C. Base role receives a new DENY while cache still holds ALLOW.
   Outcome: revocation and version mechanism meets committed latency SLA.

D. Two permission paths are removed in separate transactions.
   Outcome: materialized table and cache do not retain an unbacked permission.
```

Also check old tokens, queue consumers, and batch jobs. Do not conclude revocation is complete just because one main HTTP endpoint returns an error.

### 16.6. Property-based model tests

With a small manually verifiable dataset, confirm:

- Adding an identical `ALLOW` path does not yield a larger limit.
- Adding an inapplicable path to a request does not change the result.
- Removing one path does not remove access if another complete supporting source exists and no prohibition applies.
- An applicable `DENY` is not overridden by adding a direct `ALLOW` under the chosen model.
- Inheritance never widens the tenant, action type, or scope of the original grant.
- Explanation evidence matches the revision actually used.

These properties must align with published semantics. If a system adopts different combination rules, adjust expectations accordingly rather than treating this model's tests as a universal standard.

## 17. Design pitfalls to avoid

| Practice | Why it causes a logic flaw | Alternative direction |
| --- | --- | --- |
| Not specifying edge direction | Easily grants managerial rights backward | Explicit edge conventions and per-direction tests |
| Expanding roles while dropping assignment scope | Local permissions become global | Preserve scope and conditions across the entire path |
| Unioning scopes and picking max limit separately | Creates ungranted combinations | Evaluate complete condition bundles |
| Direct permissions always override everything | Can disable denies or mandatory safeguards | Clear, consistent combination semantics |
| Treating deleting one grant as losing access | Sources remain via groups or other roles | Trace all remaining supporting sources |
| Checking only directly assigned roles for SoD | Misses indirect permissions | Check effective permissions by scope and subject |
| Marking a role visited and skipping other paths | Can lose or mix conditions | Resolvers that preserve semantic state |
| Using partial results when traversal errors | May miss denies or mandatory guards | Do not execute when resolution is incomplete |
| Letting content edit include parent and ACL edits | Creates self-escalation paths | Separate permission-management and move actions |
| Treating cache TTL as instant revocation | Stale copies remain usable | Appropriate versioning, invalidation, and revocation contract |
| New graph completely overwrites history | Cannot explain past decisions | Reconcilable revisions and provenance |
| An internal service skips inheritance checks | Creates a weaker business path | Same semantics across all enforcement points |

## 18. Design exercise

Design a multi-tenant system with nested groups, shared role templates, and a case hierarchy. An employee receives case-processing permissions in unit A through a group, and higher-limit permissions in unit B through a direct assignment. Certain cases have a boundary blocking `ALLOW` from ancestors.

Describe:

1. What are the direction and type of each edge in the model?
2. How are scope, limits, and validity windows preserved across layers?
3. Why cannot the higher limit in B be applied to A?
4. How are `DENY`, direct permissions, and inherited permissions combined?
5. When a membership is removed, how does the system prove whether permission remains or is lost?
6. What permissions does moving a case or breaking inheritance require, and which caches are affected?
7. How does adding a permission to a base role impact indirect subjects?
8. Which tests prove there is no privilege escalation via cycles, shortcuts, multiple accounts, or stale-cache consumers?

A sound design must be able to trace permission provenance, preserve each source's conditions, and explain why an action was allowed or denied on the exact object at the enforcement point.
