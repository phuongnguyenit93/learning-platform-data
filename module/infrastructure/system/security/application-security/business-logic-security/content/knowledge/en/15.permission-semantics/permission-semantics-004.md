# Permission intersection

A business action is often constrained by multiple layers at once. A user may be permitted to create refund requests, yet the token allows only reading; a calling service may operate in one tenant, yet the order belongs to another tenant. Permission from one layer is not enough to bypass the remaining boundaries.

**Permission intersection** is the method of determining the set of actions still permitted after applying all mandatory constraints simultaneously. An action may execute only when it lies within every relevant permission set defined by the policy contract.

This lesson belongs to the **Permission Semantics** chapter in business logic security. The focus is on permission-combination semantics: which layers take intersection, which layers take union, how object scope and accompanying conditions are preserved, and how decisions are enforced without bypassing state machines, transactions, or idempotency.

## 1. The meaning of permission intersection

Given two permission sets:

```text
User's permissions:
    {REFUND_VIEW, REFUND_REQUEST_CREATE}

Token's action scope:
    {REFUND_VIEW}

Intersection:
    {REFUND_VIEW}
```

The user cannot create a refund request using this token, even though their account holds that permission in another session.

In a simple model:

```text
EffectivePermissions = UserPermissions ∩ TokenBoundary
```

With additional restrictions:

```text
Effective =
    UserGrants
    ∩ TokenBoundary
    ∩ ServiceBoundary
    ∩ TenantBoundary
    ∩ ResourceBoundary
    ∩ ContextBoundary
```

Each set must have a clear meaning. One layer may represent user capabilities; another represents the permission ceiling of a token, service, or execution session. Do not treat them as interchangeable independent grant sources.

### 1.1. Permissions are more than action names

An actual permission may include:

```text
tenant + action + resource + input conditions + context
```

Example:

```text
Allowed to create a refund request
for orders of the HCM branch in tenant A,
with an amount not exceeding the limit,
when the caller and session meet conditions.
```

If only the name `REFUND_REQUEST_CREATE` is kept, the system can lose tenant, branch, or amount restrictions.

Each element of the permission space can be viewed as a complete operation:

```text
x = (subject, tenant, action, resource, input, context)
```

Intersection answers whether that exact operation `x` lies within every mandatory boundary. This is usually a more accurate formulation than intersecting a few lists of action strings.

### 1.2. Authorization decisions and business validity

Even when `x` lies within the effective permission set, the operation still must satisfy business invariants:

- The order is in a state that allows requesting a refund.
- The requested amount is valid and does not exceed the remaining refundable amount.
- Critical content has not been altered out of workflow.
- Required approvals exist or will be obtained at the proper step.
- Concurrency and retries do not produce duplicate results.

Having permission to request a refund does not automatically create permission to approve or disburse funds. Action names must reflect the exact business step.

## 2. Distinguishing grant union from boundary intersection

A common mistake is applying a single combination operator to every permission source.

### 2.1. Alternative grants within the same layer may take union

Suppose a user can read a record because they are the owner **or** because they are assigned to handle it:

```text
UserGrants =
    OwnerGrant
    ∪ AssignmentGrant
    ∪ ExplicitShareGrant
```

If policy defines these three grant paths as alternatives, the user needs only one matching grant.

Similarly, multiple roles can typically contribute additive grants. You should not automatically intersect all roles and require the user to be granted the same action by every individual role.

A role not granting an action does not necessarily mean a veto over all other grants. You must distinguish "no matching grant" from an explicit denial decision.

### 2.2. Mandatory boundaries take intersection

After computing the user's grant set, tokens and services may further constrain it:

```text
Effective =
    (OwnerGrant ∪ AssignmentGrant ∪ ExplicitShareGrant)
    ∩ TokenBoundary
    ∩ ServiceBoundary
    ∩ TenantBoundary
    ∩ ResourceBoundary
```

If a service is read-only, the user's write grant does not expand the service's capabilities. If a token applies only to tenant A, the user's permission in tenant B does not make that token valid for B.

### 2.3. There is no universal default combination rule for every policy

A system may define explicit deny rules, precedence, or other combining algorithms. These must be documented as a contract.

In this lesson, the illustrative model specifies:

1. Alternative grants are unioned within the user-grant layer.
2. Every mandatory boundary must permit the operation under evaluation.
3. Explicit deny rules within scope are handled as a veto per the chosen policy.
4. Missing allow evidence at a mandatory boundary does not create permission.

Do not infer that every policy engine or IAM system uses this exact model. What must be protected are the semantics committed to by the application.

## 3. Preserving the link between action, object, and conditions

Suppose a user has two grants:

| Grant | Action | Scope |
|---|---|---|
| G1 | `REFUND_REQUEST_CREATE` | HCM branch orders |
| G2 | `REFUND_VIEW` | HN branch orders |

If decomposed into:

```text
actions   = {REFUND_REQUEST_CREATE, REFUND_VIEW}
resources = {HCM orders, HN orders}
```

and every action–resource pair is treated as valid, the system accidentally permits creating refund requests for HN orders.

Grants must preserve their bindings:

```text
G1 = {(REFUND_REQUEST_CREATE, orders in HCM, conditions of G1)}
G2 = {(REFUND_VIEW, orders in HN, conditions of G2)}
```

During evaluation, use the exact current resource and input to find matching grants. Do not drop predicates when normalizing or caching permissions.

### 3.1. Example of intersecting boundaries on a single operation

Consider the operation:

```text
User U creates a refund request
for order O in tenant A, HCM branch,
amount 400,000 VND.
```

| Boundary | Applicable condition | Result |
|---|---|---|
| User grant | Allowed to create requests for HCM, max 1,000,000 VND | Allow |
| Token | Matching action, tenant A, max 500,000 VND | Allow |
| Service | Allowed to process this action, max 700,000 VND | Allow |
| Resource | O belongs to tenant A and granted branch scope | Allow |
| Context | Membership and session satisfy policy | Allow |

Under the same conditions, a 600,000 VND request is blocked by the token even though both the user and the service have higher limits.

### 3.2. When is taking the minimum of limits valid?

If the layers all constrain the same action, the same amount type, the same currency, and the same context:

```text
EffectiveLimit = min(1,000,000, 500,000, 700,000)
               = 500,000 VND
```

Do not mechanically take `min` across:

- Per-transaction limits and daily aggregate limits.
- Two currencies without conversion rules.
- Grants applying to different branches.
- Request-creation limits and approval limits.
- Conditions belonging to unevaluated alternative grant branches.

Numeric computation is only a shorthand after verifying that the conditions share the same meaning. Limits on aggregate usage also require database and transaction mechanisms to protect the aggregated scope.

## 4. Empty sets, missing data, and wildcards

### 4.1. An empty set does not mean unrestricted

If a mandatory boundary permits the empty set:

```text
P ∩ ∅ = ∅
```

You must not skip that layer and continue using `P`.

Distinguish clearly:

| Case | Semantics to handle |
|---|---|
| Determined empty permission set | No operations are permitted by that layer |
| No boundary because policy explicitly exempts this flow | Use the explicitly defined neutral semantics |
| Unable to load policy | Unknown what permissions exist; never infer unrestricted |
| Configuration missing a mandatory boundary | Configuration error or insufficient basis to allow |
| Inapplicable result from one alternative grant | Other grants in the same layer may be checked per contract |

For example, a direct call without delegation might not need a delegation boundary. Omitting that layer must be determined by server-side policy. A request missing delegation fields does not by itself prove the layer is unnecessary.

### 4.2. Avoiding the empty-policy-list check trap

```java
boolean allowed = boundaries.stream()
        .allMatch(boundary -> boundary.allows(context));
```

With an empty list, `allMatch` returns `true`. If configuration or policy selection fails, the system may allow without checking anything.

Confirm an evaluation plan that covers all mandatory boundaries. Checking only that the list is non-empty is still insufficient if `TenantBoundary` or `ResourceBoundary` is missing.

### 4.3. Wildcards must have scope

A symbol like `*` may mean "every resource in tenant A" or "every action in a defined group." It does not implicitly mean every tenant and every future action.

Wildcards must be normalized according to the contract and authoritative sources. Never let a client send `resource=*` and treat that as proof of access to everything.

## 5. Building an evaluation plan with explicit boundaries

Before computing the intersection, know which layers are mandatory for the specific flow being handled.

A plan for an on-behalf-of user call might consist of:

```text
UserGrantBoundary
TokenBoundary
CallingServiceBoundary
TenantBoundary
ResourceBoundary
DelegationBoundary
ContextBoundary
```

Direct calls may differ, yet any difference must be chosen by the server based on authentication type and contract. Never let the client choose which layers to skip.

### 5.1. Every layer must evaluate the exact same operation

An immutable context may include:

```text
PermissionContext:
    actual calling actor
    represented business subject, if any
    verified tenant
    specific action
    loaded resource and revision
    inputs affecting authorization
    verified token and service details
    timestamp or policy version to apply
```

Do not let the token layer check order A, the ownership layer check order B, and the handler operate on order C.

Similarly, if one layer checks amount 100,000 while the handler reads amount 900,000 from a different field, `ALLOW` decisions no longer prove the actual operation is authorized.

### 5.2. Evaluation outcomes need distinct semantics

You can represent:

| Outcome | Meaning |
|---|---|
| `ALLOW` | This layer permits the operation under evaluation, possibly with obligations to enforce |
| `DENY` | This layer forbids it under defined semantics |
| `NOT_APPLICABLE` | Policy produces no grant or decision applicable to this context |
| `ERROR` | Cannot be evaluated reliably |

In the illustrative intersection, every boundary designated as mandatory must return `ALLOW`. A `NOT_APPLICABLE` result at a mandatory layer cannot be ignored as if it allowed.

Inside `UserGrantBoundary`, one inapplicable grant may lead to checking the next grant. Those are two different combination levels.

If a policy source is unavailable, the system may return a transient error per contract rather than a normal permission-denied error. Regardless of the response, no new action may execute without sufficient authorization basis.

### 5.3. Evaluation order and information disclosure

In set theory, intersection is commutative. In implementation, evaluation order also affects which data is loaded, cost, and what information can leak.

Verify caller identity and tenant scope before disclosing resource details. You can short-circuit on a blocking boundary while recording an appropriate internal reason.

If multiple reasons are collected for diagnostics, do not automatically return the full trace to the client. An out-of-scope caller should not learn an object's owner name, balance, or policy structure merely because the engine evaluated them.

## 6. Java example: intersecting mandatory boundaries

This is Java-syntax pseudocode focusing on combination semantics. Types, policy stores, and condition-enforcement mechanisms must be implemented per the real contract.

```java
enum BoundaryEffect {
    ALLOW, DENY, NOT_APPLICABLE, ERROR
}

record BoundaryResult(
        BoundaryEffect effect,
        String safeReasonCode,
        String policyVersion,
        List<Obligation> obligations) {}

interface PermissionBoundary {
    String name();
    BoundaryResult evaluate(PermissionContext context);
}

PermissionEvaluation evaluateIntersection(PermissionContext context) {
    EvaluationPlan plan = planProvider.requiredFor(context);

    if (!plan.hasAllRequiredBoundaries()
            || plan.boundaries().isEmpty()) {
        return PermissionEvaluation.denied(
                "INCOMPLETE_AUTHORIZATION_PLAN");
    }

    List<BoundaryEvidence> evidence = new ArrayList<>();
    List<Obligation> obligations = new ArrayList<>();

    for (PermissionBoundary boundary : plan.boundaries()) {
        BoundaryResult result;

        try {
            result = boundary.evaluate(context);
        } catch (PolicyUnavailable unavailable) {
            return PermissionEvaluation.unavailable(
                    "AUTHORIZATION_SOURCE_UNAVAILABLE");
        }

        if (result == null) {
            return PermissionEvaluation.unavailable(
                    "INVALID_BOUNDARY_RESULT");
        }

        evidence.add(BoundaryEvidence.from(boundary, result));

        if (result.effect() != BoundaryEffect.ALLOW) {
            return PermissionEvaluation.notAuthorized(
                    result.effect(), result.safeReasonCode());
        }

        obligations.addAll(result.obligations());
    }

    ObligationPlan obligationPlan =
            obligationComposer.requireCompatible(context, obligations);

    return PermissionEvaluation.authorized(
            context.identity(),
            obligationPlan,
            evidence);
}
```

Key contracts:

- `requiredFor` selects the plan server-side and verifies every mandatory layer is present, rather than merely checking that at least one policy exists.
- All boundaries receive the same immutable context linking the exact actor, subject, tenant, action, resource, and input.
- `ERROR`, `NOT_APPLICABLE`, and `DENY` at a mandatory boundary all fail to produce an executable authorization result.
- `safeReasonCode` is a schema-controlled code; sensitive diagnostic data needs a separate handling path.
- Programming errors or source failures must never be converted into `ALLOW` in a fallback branch.
- `authorized` returns an execution plan with conditions; it does not invoke business logic itself. The caller must enforce all obligations prior to the effects they govern.
- Context identity binds the decision to the evaluated operation; it does not become a permission token that a client can modify and resend.

### 6.1. Unioning grants within a single layer

The logic of `UserGrantBoundary` can be expressed as:

```java
BoundaryResult evaluateUserGrants(PermissionContext context) {
    List<Grant> grants = grantStore.loadFor(
            context.tenantId(), context.subjectId());

    List<Grant> applicable = grants.stream()
            .filter(grant -> grant.matches(context))
            .toList();

    if (applicable.isEmpty()) {
        return deny("NO_APPLICABLE_USER_GRANT");
    }

    return grantAlternativeComposer.allowFromAlternatives(
            context, applicable);
}
```

Here `matches` must preserve the full action, resource, and conditions of each grant. A non-matching grant must not be treated as an explicit prohibition vetoing all other grants.

`allowFromAlternatives` must select or combine grant paths per defined semantics, preserving the conditions of the path used to allow. It must not take the action from one grant and unrelated resources or limits from another grant.

If explicit deny rules exist, they must be evaluated via a defined veto mechanism. Do not conflate "role does not grant action" with "policy forbids this action."

## 7. Decisions must remain bound to the data used

An intersection result that was accurate on stale data can still be misused if content changes before execution.

Example:

```text
Checked:
    order O, tenant A, HCM branch, amount 400,000

After check:
    object or amount modified

Executed:
    order O2 or amount 900,000
```

Bind the decision to the exact resource, revision, and input. Do not evaluate a DTO and then act on a different entity loaded via an unchecked ID.

### 7.1. Transaction boundaries

For a refund-request creation command, a flow might be:

1. Authenticate caller and verify required access scope.
2. Load order within verified tenant, holding appropriate concurrency control.
3. Detect command replay if any; protect prior results with current access permissions.
4. For new commands, construct context from order and normalized input.
5. Evaluate the intersection of permission boundaries.
6. Enforce obligations of the permission plan and check business invariants.
7. Write the request, required state or reservation, audit, and idempotency result.
8. Commit before announcing success; handle external integrations per a separate contract.

Sources such as membership, policy, or aggregate limits can change independently. Locking one order row does not automatically protect them. If strict consistency is required, coordinate the resources and decision sources properly.

An `ALLOW` result is not an indefinite license. Define the evaluation point, usage bounds, and handling when permissions are revoked or execution is delayed.

### 7.2. Distinguishing permission to view results from permission to execute new commands

After the first success, state and version may have changed. Retrying the exact same command should not be treated as a fresh creation that produces duplicate effects.

Conversely, knowing an idempotency key does not grant permission to read the result. Replay flows must check permissions appropriate for accessing existing results, across the mandatory boundaries for that action.

Do not blindly reuse a cached creation decision to guard view, edit, or replay operations. Each action requires its own semantics.

## 8. Combining conditions and obligations by exact kind

An authorization result can contain more than a boolean. A layer may allow subject to an amount limit, query filter, field set, or step-up confirmation.

Do not extract only `effect=ALLOW` and discard the rest of the conditions.

### 8.1. Each output datum type has its own combination rule

| Output datum | Combination across mandatory layers, when sharing semantics |
|---|---|
| Permitted action set | Take intersection |
| Resource scope or read predicate | Preserve all constraints, usually corresponding to logical `AND` |
| Modifiable fields | Take intersection of allowlists |
| Limits on the same quantity | Take the strictest limit, which may be `min` |
| Step-up confirmation requirements | Satisfy all compatible mandatory requirements |
| Mandatory approval steps | Retain all requirements, not just steps appearing in every policy |
| Conflicting or unenforceable conditions | Disallow the operation under that plan |

The word "intersection" describes narrowing the set of valid operations. It does not mean every output data field is processed with set intersection.

Example:

```text
Policy A requires: step-up confirmation
Policy B requires: independent approval

Result:
    both requirements must be satisfied if both are mandatory
```

If you took set intersection of the two obligation-name sets and got an empty set, the system would drop both conditions. That is a semantic bug even though the code accurately performed a data-structure set intersection.

### 8.2. Preserving parentheses when combining predicates

Suppose the user's permission is owner or shared, while also required to be inside the current tenant:

```text
TenantBoundary AND (OwnerGrant OR ShareGrant)
```

If rewritten into an improperly grouped expression:

```sql
-- Easily lets the shared branch escape the tenant condition.
WHERE tenant_id = :tenant_id
  AND owner_id = :subject_id
   OR shared_with_id = :subject_id
```

the meaning is no longer as intended.

The expression must keep its grouping:

```sql
WHERE tenant_id = :tenant_id
  AND (
        owner_id = :subject_id
        OR shared_with_id = :subject_id
      )
```

This is a simplified example. Real sharing relationships also require checking scope, action, and dedicated validity. Never construct query predicates from arbitrary strings supplied by the client or an unverified source.

### 8.3. Intersecting field-level permissions

Example:

```text
User grant allows editing: {reason, requestedAmount}
Token allows editing:      {reason}

Effective:                 {reason}
```

If the request still sends `requestedAmount`, the endpoint must handle it explicitly per contract, such as rejecting the disallowed field. Do not silently drop all changes while reporting the update succeeded as the user expected.

An empty allowed-field set does not mean all fields are editable. Critical fields such as tenant, owner, approval state, or server-computed prices must never open up merely because another layer carries a generic `UPDATE` action name.

For read responses, column restrictions or masking must also be applied accurately. One layer permitting reading the object does not automatically remove sensitive-data restrictions from another layer.

### 8.4. Conditions must be enforced at the right point

A plan may require pre-operation confirmation, audit logging within the commit, or awaiting approval before the next action. The caller must know and enforce the right checkpoint for each obligation.

If no component enforces a mandatory obligation, do not return an unconditional allow decision. Do not store conditions in a descriptive field and then proceed with business effects as though conditions were already met.

## 9. Preserving semantics across services, caches, and background jobs

### 9.1. On-behalf-of calls

When service S acts on behalf of user U, a bounding model can be:

```text
Effective(U via S) =
    UserGrants(U)
    ∩ ServiceBoundary(S)
    ∩ DelegationBoundary(U, S)
    ∩ TokenBoundary
    ∩ TenantBoundary
    ∩ ResourceBoundary
```

Do not use `UserGrants(U) ∪ ServicePermissions(S)` and let a powerful technical account make up for permissions U lacks.

Actor, subject, audience, or delegation metadata must be verified per the authentication contract. A `userId=U` header from an unauthorized caller does not suffice to establish a delegation context.

A job running under a dedicated system identity may follow a different policy, yet it must be an explicitly defined flow. Never fall back to a system identity when the user branch is denied.

### 9.2. Caches must retain sufficient context

A decision may depend on tenant, actor, subject, action, resource, input, and policy or relationship versions.

Caching solely by role name can reuse HCM refund-creation permissions for HN orders. Caching solely by resource can reuse person A's decision for B. Caching without amount can reuse a 100,000 decision to process 900,000.

Choose appropriate keys, version sources, and expiration mechanisms. Adding `policyVersion` to the key solves nothing if the version being used is itself stale without the system knowing.

When permissions are revoked or boundaries narrowed, stale entries must be handled per published guarantees. Asynchronous cache invalidation notices do not by themselves guarantee immediate effect.

### 9.3. Batches and resource lists

For a batch covering multiple orders, evaluate each operation or construct a predicate with proven equivalent semantics.

Do not check:

```text
at least one order in the batch is permitted
```

and then operate on all orders.

If the contract requires all-or-nothing, an unauthorized item must be handled without leaving partial mutations. If per-item outcomes are allowed, results must reflect that scope and must not leak details of blocked items.

Filters on list endpoints, document downloads, data exports, and sub-resources must also preserve boundary intersection. Protecting a detail endpoint does not automatically protect an aggregation endpoint.

### 9.4. Asynchronous processing and permission changes

Jobs must carry authoritative references to the command, subject, scope, and required decisions. Never treat a message containing `authorized=true` as enough to skip all checks at execution time.

Determine whether permission is checked only at intake or must also be re-checked before external effects. If using an execution previously authorized at an earlier checkpoint, preserve the corresponding limits, deadline, and revocation rules.

Message redelivery does not create additional permission and must not automatically authorize a new execution. Idempotency and business constraints must still protect execution.

## 10. Common permission-combination bugs

| Practice | Consequence | Fix direction |
|---|---|---|
| Unioning user permissions with token scope | Narrow tokens no longer constrain users | Intersect the two boundaries per contract |
| Intersecting all roles regardless of semantics | Additional roles can accidentally strip valid permissions | Union alternative grants in the proper layer |
| Treating a role without an action as a global prohibition | Valid grants from other branches get wrongly vetoed | Separate inapplicable, no-grant, and explicit veto |
| Splitting actions, resources, and conditions into independent sets | Creates ungranted permission combinations | Keep full linked tuples or predicates |
| Skipping layers that return an empty set | Escalates permissions when none should exist | Empty set at a mandatory layer must block |
| Policy error falls back to permitting from remaining data | Dependency failures become bypass paths | Do not execute when mandatory basis is missing |
| Running `allMatch` on an incomplete plan | Permits without evaluating all layers | Validate plan completeness server-side |
| Reading only boolean, dropping obligations | Drops confirmations, limits, or approval steps | Preserve plan and enforce conditions by kind |
| Cache omits tenant, input, or action | Reuses decisions across different operations | Bind decisions to complete context |
| Trusting broad worker service accounts | Tasks acting for users exceed scope | Preserve delegation relations and boundaries during execution |

### 10.1. Auditing intersection decisions

Audits can record action, resource, subject, tenant, applied boundaries, policy versions, combined outcome, and obligation references.

Do not log raw tokens, secret keys, or full sensitive payloads just to explain a decision. Internal traces require access control; caller-facing responses should expose only an appropriate level of detail.

Distinguish clearly:

```text
had sufficient authorization basis for the evaluated operation
fulfilled all additional conditions
accepted the business command
completed external side effects
```

An `ALLOW` trace alone does not prove the final transaction succeeded. During investigations, link authorization decisions with their corresponding commands, transactions, and execution outcomes.

## 11. Testing permission intersection semantics

### 11.1. Outcome table for mandatory boundaries

For two mandatory layers:

| Layer A | Layer B | Sufficient basis to allow? |
|---|---|---|
| ALLOW | ALLOW | Yes, still must enforce obligations and business guards |
| ALLOW | DENY | No |
| DENY | ALLOW | No |
| DENY | DENY | No |
| ALLOW | NOT_APPLICABLE | No under the mandatory-layer model |
| ALLOW | ERROR | No; may return transient error per contract |
| Missing required layer in plan | Any | No |

This table applies to mandatory boundaries, not mechanically to individual alternative grants inside a single boundary.

### 11.2. Business scenario matrix

| Scenario | Behavior to verify |
|---|---|
| User has create permission, token allows only read | Request is not created |
| Token carries action, but user has no matching grant | Token does not supply missing user permission |
| One role grants read, another grants create in matching scope | User layer unions alternative grants with proper semantics |
| One grant does not match, another grant allows | Non-matching grant does not act as unintended veto |
| Applicable explicit veto per contract | Not overridden by an allow grant branch |
| Create permission in HCM and read permission in HN | Cannot create requests for HN |
| User, token, and service have different limits on the same quantity | All mandatory limits are enforced |
| Two limits in different currencies or different time windows | Not collapsed via `min` without valid common semantics |
| Missing `ResourceBoundary` while other layers allow | Detects incomplete plan |
| A boundary returns empty set or not applicable | Does not skip mandatory layer |
| Policy source errors or returns invalid data | Does not execute new action |
| Two layers require two different obligations | Retains and enforces both if compatible |
| Editable fields intersect down to `reason` | Cannot modify amount, tenant, or state via extra fields |
| Predicate contains shared branch | Does not let `OR` branch escape tenant filter |
| Powerful service calls on behalf of low-privilege user | Does not elevate user with service's technical rights |
| Batch contains an out-of-scope item | Follows exact contract; never borrows permission from another item |
| Input changes after evaluation | Does not reuse stale decision for new operation |
| Cache hit on same resource but different action or amount | Does not misapply stale decision |
| Replay of already committed command | Grants no new permission and creates no duplicate effect |

### 11.3. Properties that can be used for verification

**Narrowing a boundary must never increase permissions.**

If the remaining layers and context stay unchanged:

```text
B_new ⊆ B_old

then:
    Effective_new ⊆ Effective_old
```

For example, changing a token from allowing HCM and HN to allowing only HCM must never enable a user to create a request in a third branch.

**Adding a mandatory boundary must never increase permissions.**

```text
Effective_new = Effective_old ∩ AdditionalBoundary
```

If an implementation permits extra operations after this step, check for union bugs, empty-set handling bugs, or dropped conditions.

**Unrelated grants do not create new combinations.**

Adding a read grant in HN must not create write permission in HN by combining with a write grant in HCM.

**Adding an alternative grant does not automatically remove old grants in a pure union model.**

This property holds only when adding an allow grant without altering vetoes, separation-of-duties conditions, or other policies. If those rules change, evaluate against published semantics.

**Commuting order does not change authorization outcomes when boundaries are pure predicates over the same context.**

Order may change cost or which reason is recorded first, yet the intersection's permitted operation set must be equivalent. Do not apply this check to components with side effects or unmodeled semantics.

You can construct a finite set of sample operations and compare outcomes before and after each change. Tests must preserve tenant, resource, input, and conditions, not merely compare lists of action names.

### 11.4. Verifying what must never happen when blocked

For an unauthorized new command:

```text
no successful business request created
no version increment or partial state change
no limit reservation as if accepted successfully
no outbox event signaling acceptance
no external system call from the blocked branch
no fake audit claiming success
no dropping conditions to retry under a broader branch
no out-of-scope data returned in error messages
```

A denial can still produce a security trace per policy. That must remain distinct from creating a valid refund request.

### 11.5. Concurrency change testing

Cases worth testing include:

- Object scope or membership narrowed while command is in flight.
- Content modified after context construction yet before write.
- Aggregate limit consumed concurrently by two transactions.
- Cached decision still present after a policy change.
- Job starting execution after the specified validity or revocation cutoff.

Expectations must match the consistency boundary and evaluation checkpoint chosen by the system. A test calling only a boolean helper directly proves neither transactions nor distributed revocation.

## 12. Applied exercise

Design permission intersection for a refund-request creation API in a multi-tenant system where a support service calls on behalf of users.

1. Partition sources into alternative grants, mandatory boundaries, and explicit vetoes if any.
2. Write the combination formula with parentheses clearly showing which layers take union and which take intersection.
3. Design a context holding actor, subject, tenant, action, resource, amount, and currency.
4. Create two grants with different actions and branches; prove no unintended permission combination arises.
5. Specify behavior when a boundary is empty, not applicable, missing, or un-evaluatable.
6. Describe how limits, editable fields, and additional approval requirements combine.
7. Identify the evaluation checkpoint, transaction boundary, and handling of caches or async jobs.
8. Write test cases for token narrower than user, service stronger than user, and a failing policy source.
9. State the evidence needed to explain why a command was permitted by authorization yet still blocked by a business guard.

A sound design preserves the exact meaning of every permission source and permits only operations remaining valid across all mandatory boundaries. Grants, scopes, and conditions must travel together from evaluation to execution so one permitting layer never accidentally widens another layer's limits.
