# Permission scope: defining the exact scope of a permission

## 1. Lesson objectives

In the **Permission Semantics** chapter of the **Business Logic Security** module (service code: SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY), **permission scope** is the boundary within which a permission is effective.

A permission only has complete meaning when we know:

> Which subject may perform what action, on which set of objects, within what limits and conditions?

For example, "allowed to approve refunds" may apply only to one branch within one tenant and up to a specific amount limit. It does not automatically permit approving every request that the person can view.

After this lesson, you will be able to:

- Describe scope using verifiable object sets or predicates.
- Distinguish tenant, organizational unit, relationship, individual object, and field-level scopes.
- Combine multiple grants without accidentally pairing an action with another grant's scope or limit.
- Apply scope consistently across reads, creates, updates, object transfers, batches, and data queries.
- Protect scope against ownership changes, organizational changes, delegation, caching, and concurrency.
- Test permission boundaries that could be abused to bypass business authorization.

## 2. Knowing the permission name is not enough to know the scope

The following statements lack semantics:

~~~text
Lan has READ permission.
Hung has APPROVE permission.
The support team can manage refunds.
~~~

We still need to answer:

- READ which object types and which fields?
- APPROVE in which tenant, branch, or project?
- Does "manage" include create, edit, cancel, approve, or export data?
- Does the permission apply to all objects or only assigned objects?
- Is scope computed from creator, current owner, or another relationship?
- Does the permission carry an amount limit, validity period, or delegation condition?

If layers interpret these differently, the UI might display only one branch while the API allows operating across the entire tenant.

| Scope mismatch | How it gets abused |
|---|---|
| API checks only role, not the object | Changing `objectId` to operate outside scope |
| `ALL` without stating tenant boundary | Organization-wide permission interpreted as platform-wide |
| Tenant-wide `READ` mixed with single-branch `APPROVE` | Approving any object that the actor can read |
| `OWN` has no definition | Actor changes owner or creates on someone else's behalf to expand scope |
| Empty filter query drops scope condition | Having no permissions turns into viewing everything |
| Inheritance from parent object unspecified | Being able to view an order interpreted as editing all related refunds |
| Cache ignores tenant/action | Permission decision from one context reused in another |

Unpredictable identifiers do not replace scope. UUIDs must still undergo authorization checks before reading or modifying an object.

## 3. A grant must preserve the link between action and scope

An allow grant can be modeled as:

~~~text
Grant =
    subject
    + actions
    + resourceType
    + targetScope
    + conditions
    + validity
~~~

Where:

- `subject`: person or group receiving the permission.
- `actions`: granted actions.
- `resourceType`: resource type.
- `targetScope`: target set or predicate determining which objects are in scope.
- `conditions`: additional limits such as amount or field set.
- `validity`: validity period and active status.

Conceptual data example, not a specific product's configuration:

~~~json
{
  "grantId": "grant-approve-branch-a",
  "subject": "person-17",
  "actions": ["REFUND_APPROVE"],
  "resourceType": "REFUND",
  "scope": {
    "kind": "BRANCH",
    "tenantId": "tenant-1",
    "branchIds": ["branch-a"]
  },
  "conditions": {
    "currency": "VND",
    "maxAmount": 20000000
  }
}
~~~

The permission above does not automatically apply to `branch-b`, `tenant-2`, payments, or the `REFUND_EXECUTE` action. The 20 million limit is meaningful only with the defined currency and policy.

### 3.1. Scope is a set or predicate, not necessarily an ID list

A scope may be:

~~~text
Explicit ID set:
  resource.id in {r-1, r-2}

By attributes:
  resource.tenantId = tenant-1
  and resource.branchId in {branch-a, branch-b}

By relationship:
  resource is assigned to actor
  or actor belongs to the responsible group

By hierarchy:
  resource belongs to unit X or inheritable child units
~~~

Predicates must use authoritative data and agreed-upon semantics. "Belongs to group" could mean current member, member at creation time, or locked responsible person; each produces a different set.

### 3.2. Distinguishing scope from related constraints

In this lesson, `targetScope` answers which objects are within scope. Amount limits, time windows, field sets, and states are represented as additional constraints to simplify analysis.

A system may use the word "scope" for more dimensions. What matters is that the contract specifies those dimensions, data sources, and combination rules, rather than relying on a generic label string.

A valid scope also does not prove the operation is valid in business terms. An actor may be allowed to approve a refund, yet the refund is already canceled or total refunded amount has hit its cap. Both authorization and invariants must be checked.

## 4. Scope types and questions that must be settled

| Scope | Possible chosen meaning | Points to clarify |
|---|---|---|
| TENANT | Objects within one organization | Which specific tenant, which active membership |
| BRANCH/DEPARTMENT | Objects of one organizational unit | Does it include child units; current unit or snapshot |
| PROJECT | Objects related to a project | Who verifies project membership; cross-unit sharing allowed? |
| CREATED_BY_ACTOR | Objects created by the actor | Actual human creator or technical account |
| OWNED_BY_ACTOR | Objects currently owned by the actor | Who can transfer owner; what permissions ownership grants |
| ASSIGNED_TO_ACTOR | Objects currently assigned to the actor | Which assignment, still active, which actions allowed |
| TEAM | Objects handled by a team | Which team, membership relation, and team scope |
| EXPLICIT_OBJECTS | A specific set of objects | Validity, revocation, and tenant binding of each object |
| ALL_WITHIN_TENANT | All objects of that type in the bound tenant | Must not auto-expand to all tenants |
| PLATFORM | Explicitly granted platform scope | Allowed actions, tenant set, and operational conditions |

These scopes do not form a single nested chain. A project may span units; assignment is a mutable relationship; the owner may differ from the creator.

### 4.1. Avoiding an ambiguous OWN value

Suppose the customer is the beneficiary, Lan created the refund on the customer's behalf, and Hung is processing it.

"Own refund" could be interpreted as:

~~~text
refund.createdBy = actor
refund.customerId = actor.customerId
refund.ownerId = actor
refund.assigneeId = actor
~~~

Four different predicates. Use names and descriptions that reflect the exact relationship. Lan creating on behalf of the customer does not automatically give the customer approval rights; Hung being assigned to process it does not automatically give disbursement rights.

### 4.2. ALL always needs an explicit boundary

A role assigned in `tenant-1` with scope `ALL` should be expressed as "all REFUNDs in tenant-1" if that is the intent.

Do not use a `null` tenant or empty `branchIds` to implicitly signify system-wide permission. Have an explicit scope kind and validate its structure accordingly.

Example convention:

~~~text
kind = BRANCH, branchIds = []:
    empty target set or invalid configuration

kind = ALL_WITHIN_TENANT, tenantId = tenant-1:
    all matching resources in tenant-1

missing or unrecognized kind:
    insufficient basis to grant permission
~~~

Specific conventions may vary, but missing data must never accidentally widen scope.

### 4.3. Inheritance must specify both relationships and actions

Permission to view an order does not by default permit editing invoices or approving refunds for that order.

If inheritance exists, define:

- Which parent–child relationships are used.
- Which actions are inherited.
- Which constraints remain in effect.
- Conditions for blocking or revoking.
- How object reparenting or unit transfers are handled.

A resource tree does not automatically create a permission tree for every action.

## 5. Combining multiple grants without creating unintended permissions

### 5.1. Cross-product bug between actions and scopes

The actor has:

~~~text
G1: REFUND_READ    across all of tenant-1
G2: REFUND_APPROVE on branch-a of tenant-1, max 20 million
~~~

Incorrect aggregation:

~~~text
actions = union(actions of all grants)
scope   = union(scopes of all grants)

If action in actions and resource in scope:
    permit
~~~

The result is `APPROVE` getting paired with `READ`'s tenant-wide scope. The system has invented a permission that no grant actually issued.

### 5.2. The same single grant must satisfy all corresponding conditions

For a single action request, the baseline model is:

~~~text
permit =
    mandatoryBoundariesSatisfied
    ∧ there exists an active grant g such that:
         g applies to subject
         ∧ action in g.actions
         ∧ resource matches g.resourceType
         ∧ resource in g.targetScope
         ∧ parameters satisfy g.conditions
~~~

In this illustrative policy, mandatory restrictions still apply even if the actor holds multiple grants.

If the system has explicit deny, define how deny and permit combine. Do not assume every product or policy engine shares the same precedence order.

### 5.3. Do not mix one grant's scope with another grant's limit

Suppose:

~~~text
G1: APPROVE at branch-a, max 20 million
G2: APPROVE at branch-b, max 100 million
~~~

A 70 million refund in `branch-a` must not be allowed merely because the actor holds a 100 million grant elsewhere.

Each grant's condition bundle must stay intact. Effective permission is the union of complete permitted cases, not an arbitrary combination of the most favorable components.

## 6. Scope must be bound to authoritative data

### 6.1. Callers do not self-declare allowed scope

The client may send `tenantId`, `branchId`, or `ownerId` as command data. The server must verify them; never use those values themselves as proof that the caller has permission.

Incorrect example:

~~~text
Client sends allowedBranchIds = [branch-a, branch-b].
Repository uses allowedBranchIds to filter.
~~~

That is only a user-requested filter, not a granted scope.

Effective query scope must lie within the actor's permissions:

~~~text
effectiveTargets =
    targetsRequestedByClient
    ∩ targetsAllowedForThisAction
    ∩ mandatoryTenantBoundary
~~~

The client can narrow the target set. Requesting a wider set never expands permissions.

### 6.2. Roles also have an assignment context

A person may be `FINANCE_APPROVER` in `tenant-1` but only `READER` in `tenant-2`.

Do not load all of that person's roles and apply them to whichever tenant the client selects. Grants or role assignments must preserve their relationship to the tenant, unit, and scope where the permission is effective.

Similarly, a role assigned at a branch does not automatically become a tenant-wide role just because the role name is the same.

### 6.3. Parent–child links must be verified

With the path:

~~~text
/tenants/t-1/orders/o-1/refunds/r-1
~~~

Do not just check that the actor can access `o-1` and then load `r-1` by a global ID. Verify that `r-1` actually belongs to `o-1` and within the same tenant boundary.

New linkage data must also be checked. An actor allowed to create refunds in `branch-a` cannot point `paymentId` to an out-of-scope payment to refund from another transaction.

If IDs are unique only per tenant, queries and foreign references must reflect that semantics; do not accidentally treat a local ID as a global identifier.

### 6.4. Creation still has a scope

At `CREATE`, the object does not exist yet, yet there is still a target scope: parent payment, project, folder, budget, or tenant.

Check:

- The actor is allowed to create that object type in the target scope.
- Created links belong to the permitted scope.
- The receiving subject or unit is valid.
- Input values do not widen permissions beyond intent.

Do not wait until after creation to check permission on the newly created object, because reservations, notifications, or jobs may already have been emitted.

## 7. Applying scope to queries and commands

### 7.1. Query scope must match the exact action

The list of objects a user can view and the list they can approve may differ.

A "pending my approval" page must use the `APPROVE` scope and related conditions, not tenant-wide `READ` and then render approve buttons on every row.

Even when a list is already filtered, the approve endpoint must still re-check the current object. A URL, checkbox, or stale search result is not proof that the permission is still effective.

### 7.2. Queries must preserve each grant's structure

Suppose the actor has exactly two `APPROVE` grants:

~~~text
branch-a: max 20 million VND
branch-b: max 100 million VND
~~~

A conceptual condition could be:

~~~sql
SELECT r.*
FROM refund r
WHERE r.tenant_id = :trusted_tenant
  AND r.currency = 'VND'
  AND (
       (r.branch_id = :branch_a AND r.amount <= :limit_a)
    OR (r.branch_id = :branch_b AND r.amount <= :limit_b)
  );
~~~

Scope and limit parameters come from authoritative grants, not from a client-supplied allowed list.

Do not turn it into:

~~~sql
WHERE tenant_id = :trusted_tenant
  AND branch_id IN (:branch_a, :branch_b)
  AND amount <= :largest_limit
~~~

The latter condition leaks `branch-b`'s limit into `branch-a`.

Also preserve parentheses properly. An `OR` branch escaping the tenant predicate can break isolation even if each branch looks reasonable in isolation.

The SQL above only illustrates two grants with the same currency. Real policies may also involve assignment, delegation, state, explicit deny, or other conditions that must be enforced.

### 7.3. An empty set must not turn into no filter

A common bug in query-building code:

~~~text
If allowedIds is not empty:
    add WHERE id IN allowedIds
If allowedIds is empty:
    omit that WHERE clause
~~~

If `allowedIds` is empty because there is no permission, omitting the filter returns every object within the remaining boundary.

Distinguish clearly:

~~~text
No granted targets:
    empty result or denial per contract

Has tenant-wide grant:
    use an explicit corresponding scope
~~~

Never use the same empty value for both meanings.

### 7.4. A query is an enforcement layer, not an implicit permission for commands

Scope conditions can constrain `SELECT`/`UPDATE`, combined with domain checks on the protected object.

For conditional `UPDATE`, check the affected row count. Do not change state or emit follow-up outbox events if the guarded update affected zero rows.

For lists, search, counts, totals, and pagination, scope must be applied before publishing results. Fetching a broad page and filtering in memory can yield short pages, leak totals, or omit valid objects.

If a policy cannot be fully expressed in a query, a safe narrowing query can be combined with a more exact evaluation step. Pagination, aggregation, and performance must be designed appropriately; do not assume a preliminary filter already grants full permission.

## 8. Scope evaluators should keep grants intact

The following Java code is an authorization-decision sketch, not a complete library. Grants and facts are fetched by the server from authoritative sources. The example uses a set of allow grants; mandatory restrictions are checked separately per the chosen policy.

~~~java
Decision evaluate(
        Subject subject,
        Action action,
        Resource resource,
        ActionParameters parameters,
        PolicyFacts facts,
        List<PermitGrant> grants) {

    facts.requireTrustedAndSufficient();

    if (!boundaries.allow(subject, resource, facts)) {
        return Decision.deny("OUTSIDE_MANDATORY_BOUNDARY");
    }
    if (restrictions.forbid(
            subject, action, resource, parameters, facts)) {
        return Decision.deny("MANDATORY_RESTRICTION");
    }

    for (var grant : grants) {
        if (!grant.isEffectiveAt(facts.now())) continue;
        if (!grant.appliesTo(subject, facts)) continue;
        if (!grant.actions().contains(action)) continue;
        if (!grant.resourceType().equals(resource.type())) continue;
        if (!grant.scope().matches(resource, facts)) continue;
        if (!grant.conditions().matches(
                resource, parameters, facts)) continue;

        return Decision.permit(
                grant.id(),
                facts.policyVersion(),
                resource.version());
    }

    return Decision.deny("NO_MATCHING_GRANT");
}
~~~

The key point is that action, resource type, scope, and conditions are all checked on the **same grant**.

If facts are missing or evaluation fails, the enforcement layer must not turn exceptions into permit. You can represent `Indeterminate` separately and return an error or wait per the contract.

The evaluator alone does not guarantee the object cannot change after evaluation. The command handler must bind the decision to the exact version and required facts.

If the system has multiple grants contributing to field-level permissions, specify the combination rule separately. Only union fields from grants that actually match the exact object/context under evaluation; do not union all columns the actor has ever viewed elsewhere.

### 8.1. Permit grants and mandatory boundaries are two layers

A safe model can be expressed as:

~~~text
Effective scope =
    union of complete permitted grant cases
    ∩ mandatory session/tenant/policy boundaries
~~~

For example, a grant mistakenly saved with the wrong tenant must not cross the tenant boundary within which the actor is currently allowed to operate.

If cross-tenant operational permissions exist, they require a dedicated permission type and explicitly granted context, rather than dropping boundaries whenever an actor holds a role named `ADMIN`.

### 8.2. Store matching grant evidence to explain decisions

Audits can record the `grantId`, scope kind, policy version, and resource version used. This helps distinguish:

~~~text
Actor was allowed to approve because of a specific grant at branch-a.
~~~

from a hard-to-verify message:

~~~text
Actor has the finance role.
~~~

Decision evidence must reflect the permission actually used, rather than merely listing every permission the actor possesses.

## 9. Scope can change during operations

### 9.1. Modifying the very attribute used to determine scope

If an actor can edit an object because it belongs to `branch-a`, should they be able to move it to `branch-b`?

This is a permission-affecting operation. You must specify permissions on:

- The source containing the object.
- The destination receiving the object.
- The transfer action itself.
- Relationships and assignments that will change.
- Validity of existing approvals.

Do not authorize only on the before-snapshot and then allow changing `tenantId`, `branchId`, `projectId`, or `ownerId` freely.

Similarly, if "assigned to me" grants approval permission, an actor must not be able to edit `assigneeId` to bring arbitrary objects into their own scope.

### 9.2. Ownership does not erase business history

A scope may depend on the current owner, whereas a self-approval ban may depend on historical creators or editors.

Transferring ownership must not by default clear a separation-of-duties conflict. Those are two different conditions with different data sources.

### 9.3. Avoid acting on decisions made over stale data

Example:

~~~text
T1: refund belongs to branch-a, actor has scope to approve.
T2: a valid command transfers the refund or changes assignment.
T1: approves without checking that facts have changed.
~~~

Locks, versions, or conditional updates are needed to protect attributes that affect authorization decisions. Every relevant write path must participate in the same protocol.

If scope relies on membership or an org tree in another service, a local transaction does not automatically protect that data. Freshness and revocation/verification mechanisms must be defined to meet requirements.

You may need to track resource version, entitlement version, and hierarchy version; bumping only the refund's version will not detect changes in external data.

### 9.4. Batches need per-target scope and a clear result contract

A batch may contain objects across multiple branches. Each item must be matched against an appropriate grant; do not reuse the first item's authorization for the entire list.

Choose a clear contract:

- Either the entire batch is accepted or no item produces an effect.
- Or return per-item results in a manner permitted by the product.

Do not silently skip out-of-scope objects and report overall success. At the same time, do not use detailed error messages to disclose objects the actor is not authorized to know exist.

Per-object permission alone still does not guarantee batch-wide total limits; aggregate constraints, if any, must be evaluated and protected separately.

## 10. Scope also affects what data is returned

### 10.1. Row scope and field scope

Someone may be allowed to view basic refund info across the entire tenant, yet view sensitive info only for the branch they oversee.

Example:

~~~text
G1: READ_BASIC, all of tenant-1
    fields = id, status, amount

G2: READ_SENSITIVE, branch-a in tenant-1
    fields = beneficiaryAccountDetails
~~~

Do not union all fields upfront and return sensitive info for every row covered by G1. Field permissions must be evaluated on each corresponding object/context.

Serialization, projections, or response builders must enforce the policy properly. Hiding a column in the UI does not prevent the API from returning it.

### 10.2. Filters must accompany all read paths

Scope must apply to:

- Detail endpoints.
- Lists, search, and autocomplete.
- Counts and aggregations.
- Reports, exports, and file-generation jobs.
- Attachments, download links, and joined objects.
- Receipts or stored job results.

A list API that filters properly can still leak out-of-scope documents if the attachment download endpoint checks only `attachmentId`.

If time-limited download links are used, check permission when generating the link and specify access validity/revocation rules while the link remains usable. Do not assume an unguessable URL automatically enforces current permissions.

### 10.3. Aggregates also have scope

Tenant-wide total refund amounts can leak information beyond the authority of someone allowed to view only one branch.

Do not filter table rows while calling an unscoped statistics endpoint. Counts, sums, and dashboard figures must be computed within the permitted scope or under a separate policy-granted aggregation permission.

## 11. Delegation, tokens, and caches must not widen scope

### 11.1. Being able to use a permission does not mean being able to grant it

Someone allowed to approve at `branch-a` does not automatically have permission to create grants for others. Permission-management or delegation actions require separate authorization with appropriate conditions.

If delegation is allowed, effective scope must stay within the source authority and delegation policy:

~~~text
DelegatedAuthority ⊆ SourceAuthority ∩ DelegationPolicy
~~~

Here, authority should be understood as the set of complete action requests: action, object, parameters, and time. Do not compare only a scope label while dropping amount limits or tenant boundaries.

Example:

~~~text
Source:
  APPROVE branch-a, max 20 million, until time T

Delegation cannot become:
  APPROVE entire tenant, max 100 million, never expires
~~~

If the source grant is revoked or expires, dependent delegations must not remain active as orphaned permissions unless policy explicitly provides another governed independent grant mechanism.

### 11.2. There is no simple linear broad–narrow ordering for all scopes

`SELF`, `TEAM`, `PROJECT`, and `BRANCH` cannot always be arranged in a linear hierarchy.

For instance, someone may own objects across multiple projects while their team covers only a small subset within one branch. Comparing scope enums or names does not prove a delegation target set is a subset of the source set.

You may need to:

- Check subsumption based on supported scope structures.
- Restrict delegation types so subsumption is verifiable.
- Or always evaluate both the source predicate and delegation predicate simultaneously at use time.

Never relax permissions when scope validity cannot be proven.

### 11.3. Permission strings in tokens need clear semantics

A token containing `refund.approve` may express only a baseline capability. It does not by itself state which refunds may be approved.

If the system intentionally embeds tenant or resource scope in tokens, verify the issuer, audience, expiration, and those constraints according to the designed protocol. Handlers still need business data to prevent using permissions on modified content.

Do not treat every use of the word "scope" in tokens, admin UIs, and the domain model as the same concept without an explicit mapping.

### 11.4. Caches must reflect facts that change the target set

A decision may depend on:

~~~text
subject and active tenant
action and resource type
resourceId, version, and scope attributes
grant/entitlement version
policy version
membership, assignment, or hierarchy version
parameters and time conditions
~~~

You do not necessarily need to cram every fact into a giant cache key. You can cache authoritative permission sources with proper invalidation and then compute the final decision. Still, the design must prove that stale decisions are never reused in a different context.

Do not cache an "assigned to me" ID list indefinitely if assignments can change. After an object changes branch, old caches or scope indexes must also be handled per the validity SLA.

A TTL only sets a design bound on staleness; it does not by itself guarantee immediate revocation.

## 12. Testing scope with data that distinguishes bugs

### 12.1. Illustrative test dataset

Hung has three grants:

~~~text
G1: READ entire tenant-1
G2: APPROVE branch-a of tenant-1, max 20 million VND
G3: APPROVE branch-b of tenant-1, max 100 million VND
~~~

Other conditions such as state, separation of duties, and business limits are set up validly so testing focuses on scope.

| Object | Attributes | READ | APPROVE |
|---|---|---|---|
| R1 | tenant-1, branch-a, 10 million | Allow | Allow via G2 |
| R2 | tenant-1, branch-a, 70 million | Allow | Deny |
| R3 | tenant-1, branch-b, 70 million | Allow | Allow via G3 |
| R4 | tenant-1, branch-c, 10 million | Allow | Deny |
| R5 | tenant-2, branch-a, 10 million | Deny | Deny |

R2 catches the bug of taking the largest limit across all grants. R4 catches the bug of using `READ` scope for `APPROVE`. R5 catches missing tenant boundaries or treating `branchId` alone as sufficient.

A test containing only valid R1 and R3 cases will miss both critical grant-combination bugs.

### 12.2. Additional test matrix

| Scenario | Behavior to verify |
|---|---|
| Actor changes `objectId` to another object in the same tenant outside scope | Cannot read/edit/approve outside scope |
| Actor changes tenant in URL or body | Does not self-enable membership or reuse another tenant's role |
| Refund does not belong to order stated in URL | Rejects forged relationship |
| `CREATE` links an out-of-scope payment | Does not create object or related side effects |
| No matching grant | Denies or returns empty set per contract |
| `BRANCH` scope has an empty list | Does not drop filter and return all branches |
| Missing or unrecognized scope kind | Does not default to `ALL` |
| Has `ALL_WITHIN_TENANT` | Cannot access other tenants |
| Has permission on parent | Inherits only policy-specified actions/relationships |
| Changing owner/assignee to bring object into own scope | Requires permission for the change; does not auto-unlock action rights |
| Moving object from permitted branch to unpermitted branch | Checks transfer, source, and destination permissions per contract |
| Scope and limit from different grants | Does not synthesize unintended permission combinations |
| Batch mixing in-scope and out-of-scope objects | Honors all-or-nothing/per-item contract; never silently skips checks |
| Broad `READ_BASIC`, narrow `READ_SENSITIVE` | Sensitive fields appear only on rows matching sensitive scope |
| Out-of-scope count/export/attachment | Does not leak through alternative read paths |
| Delegation source grant revoked | Dependent permissions do not persist beyond policy |
| Cache populated for another tenant/action | Not misapplied |
| Membership or hierarchy changes | Permissions update per validity commitment |
| Scope changes concurrently with command | Does not act on stale facts to cause unauthorized effects |

### 12.3. Post-denial checks must inspect durable state

For R2 or R4 where approve is denied, read back in a new transaction and verify:

~~~text
refund state unchanged
no new approval decision
no increase in payment reservation
no disbursement/approval outbox from the blocked attempt
no background job continuing execution on caller's behalf
~~~

A security log of the blocked attempt may be written. It is not a record of a successful approval.

Do not just assert the HTTP response or verify that `scope.matches` was called. Observe end-to-end behavior from the real entry point through committed data.

### 12.4. Concurrency testing with scope changes

Set up an actor allowed to approve only `branch-a`, and a refund currently in `branch-a`.

Run two commands in two independent transactions:

~~~text
A: approve refund at current version.
B: transfer refund to branch-b using a valid transfer permission,
   if state allows.
~~~

Coordinate so the two commands race at the point protecting scope attributes.

The outcome must correspond to a valid serialization order or detected conflict. An approval evaluated for `branch-a` must never apply to a revision already moved to `branch-b`.

If approval renders the object ineligible for direct transfer, flow B must respect that state. If B wins, A must observe the new facts or be rejected due to stale version.

### 12.5. Testing delegation against actual source scope

Given a source grant of `APPROVE branch-a` max 20 million. Attempt to create or use delegations:

~~~text
branch-a, 10 million:
    may be valid if delegation is permitted

branch-a, 30 million:
    must not exceed source

branch-b, 10 million:
    must not exceed source

entire tenant-1:
    must not expand from branch-a

branch-a after source expires/revoked:
    no longer valid per chosen dependency rule
~~~

Test both at delegation creation time and at use time. Checking only at creation misses subsequent revocation of the source permission.

## 13. Audits must explain the scope actually applied

Information that may be needed includes:

~~~text
actor/account and business identity
active tenant
action, resource type, resourceId
resource version and key scope attributes
matching grantId or authority source
relevant policy/entitlement/hierarchy versions
decision and reason code
command/transitionId, commit outcome
delegation or exception if any
~~~

There is no need to copy entire directories or sensitive records into logs. Select evidence sufficient to explain the decision under retention and access-control policies.

A denial may be recorded internally as `OUTSIDE_BRANCH_SCOPE`, while the external response does not disclose branch names or data about objects the actor is not permitted to know.

Patterns worth monitoring include probing many `objectId`s, rapidly switching tenants, using empty scopes, changing owners before sensitive operations, or sudden spikes in broad grants/delegations. Evaluate in context rather than treating every denial as an attack.

## 14. Specification template for a permission scope

Before naming a permission in code, complete:

~~~text
Action and resource type:
Context in which subject/role assignment applies:

Mandatory tenant boundary:
Target scope and relationship semantics:
Authoritative data sources determining scope:
Is there inheritance; which actions are inherited:
Semantics of ALL, NONE, missing data, and empty values:

Parameter, field, and time constraints:
How multiple grants combine:
How explicit deny is handled if present:
Delegation and non-escalation rules:

Rules for creation and changing owner/unit/parent object:
Consistency mechanism and revocation effectiveness:
Mapping to queries, detail views, batches, exports, and jobs:
Auditing and boundary-crossing cases to test:
~~~

## 15. Self-check questions

1. Why does tenant-wide `READ` plus single-branch `APPROVE` not produce tenant-wide `APPROVE`?
2. Why can't we take the largest limit across all grants for every object?
3. In your product, does `OWN` mean creator, owner, beneficiary, or assignee?
4. How are empty scope, missing scope, and tenant-wide scope represented differently?
5. When creating an object that does not yet exist, where is target scope checked?
6. Changing a branch or owner can alter permissions for whom?
7. Which data sources besides resource version affect scope decisions?
8. Do count queries, file exports, and attachments enforce the same data boundary?
9. How do you prove a delegation is not broader than its source authority?
10. Which tests in your suite catch cross-product bugs across action, scope, and limit?

A well-defined scope must be able to answer with data: **does this object belong to the exact scope of the grant authorizing this action?** Every permission aggregation, query builder, cache, and command execution path must preserve that relationship.
