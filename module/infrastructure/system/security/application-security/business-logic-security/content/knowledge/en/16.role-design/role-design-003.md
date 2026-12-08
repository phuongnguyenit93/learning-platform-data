# Role composition: combining roles while preserving permission boundaries

In the **Role Design** chapter, role composition is the practice of combining roles or capability sets to fulfill a job function rather than creating one giant role containing every permission. Composition can live inside the definition of a composite role or emerge when a subject is assigned multiple roles.

In the business logic security module, the key question is which permissions are actually effective on an object, within what scope, and under what conditions. If the system lumps role names, departments, and limits into separate disconnected sets, a user can end up with a combination of permissions that no single grant source actually authorized.

This lesson uses a purchase-request workflow to explain how to compose roles alongside object-level permissions, state machines, business invariants, transactions, and testing for workflow-bypass behavior.

After this lesson, you will be able to:

- Distinguish composite roles, role inheritance, and multiple role assignments.
- Combine permissions while preserving their corresponding scope, limits, duration, and provenance.
- Prevent permission combinations that enable self-approval or single-handed execution of an entire workflow.
- Control changes to role definitions and their impact on assigned users.
- Test unintended emergent permissions when multiple roles coexist.

## 1. Multiple roles can create unintended permissions

Suppose An has two role assignments:

```text
G1: approver in department A, max 20 million VND per request
G2: approver in department B, max 100 million VND per request
```

An incorrect implementation might aggregate the data into:

```text
roles       = {APPROVER}
departments = {A, B}
maxLimit    = 100 million
```

Then the code only checks whether the user has an approver role, the request belongs to a department in the set, and the amount does not exceed `maxLimit`. An would be able to approve 80 million in department A, even though G1 only allows 20 million.

The bug is not that An holds multiple roles. The bug is detaching conditions from the grant source that bound them.

Another scenario is when a request-creation role and an approval role are assigned to the same person. The system must still block that person from approving requests they created if separation-of-duties rules require it. Two roles do not turn into two independent people.

## 2. Concepts to distinguish

| Concept | Meaning | Example |
| --- | --- | --- |
| Permission or capability | A type of action recognized by the system | `purchase.approve` |
| Role | A set of capabilities serving a responsibility | `PURCHASE_APPROVER` |
| Composite role | A role referencing multiple components to form a capability set | A case-handler role comprising basic read and internal notes |
| Role inheritance | A configured relation allowing a role to receive capabilities from another role | An oversight role inherits case-viewing permissions |
| Role assignment | A link between a principal and a role, with scope or conditions | An is an approver in department A until a specified date |
| Effective permission | Result of evaluating grant sources and policies for a specific action | An may approve request X worth 15 million in A |

Job titles do not automatically establish inheritance relations. A role named `MANAGER` does not inherently inherit every role that sounds lower. Relationships must be explicitly defined and checked in the system.

Roles also do not necessarily map one-to-one to endpoints. A permission should represent a business-meaningful action; multiple call paths for the same action must enforce the same required conditions.

## 3. Designing components around business responsibilities

In the procurement example, we can start from permissions:

```text
purchase.read.basic
purchase.edit_draft
purchase.submit
purchase.comment.internal
purchase.approve
purchase.issue_order
purchase.read.audit
identity.assign_role
```

Then group them into roles:

| Role | Main capabilities | Still must be checked on use |
| --- | --- | --- |
| `BASIC_READER` | Read basic information | Tenant, object scope, and readable fields |
| `REQUEST_AUTHOR` | Read, edit draft, submit | Creator relationship, state, and valid content |
| `INTERNAL_COMMENTER` | Add internal notes | Record scope and permissions on note fields |
| `PURCHASE_APPROVER` | Read and approve | Department, limit, content, and no self-approval |
| `ORDER_ISSUER` | Read and issue orders | Valid approval, snapshot, and no duplicate issuance |
| `AUDIT_READER` | Read audit data within scope | Sensitive-data viewing permission and export limits |
| `ROLE_ASSIGNMENT_ADMIN` | Manage permitted assignments | Tenant, managed role catalog, and conflict constraints |

Example composite role for handling cases:

```text
CASE_HANDLER
  ├─ BASIC_READER
  └─ INTERNAL_COMMENTER
```

This composition grants the exact two capability groups needed without having to add approval or order-issuance permissions. If the job changes, adjust the components under control rather than turning `CASE_HANDLER` into an all-powerful role.

Permission to manage role assignments does not inherently include purchase-approval permission. That is a separate administrative responsibility and must have its own bounds.

## 4. Combining permission sets while preserving grant context

In a model with only allow permissions and the same scope, composition can use permission set union:

```text
permissions(CASE_HANDLER)
  = permissions(BASIC_READER) ∪ permissions(INTERNAL_COMMENTER)
```

A permission appearing through two components is still the same single capability. It must not be counted as two approval votes, two executions, or two new limit quotas.

When assignments span different scopes, their data tuples must stay together:

```text
grant source = (
  principal,
  role and version,
  permission,
  tenant and object scope,
  limit,
  validity period,
  inheritance or composition provenance
)
```

For an action using a single grant basis, the allow condition typically takes the form:

```text
there exists a valid grant path G such that:
  G belongs to principal and active context
  AND G provides the required permission
  AND the object falls within G's scope
  AND all conditions of G itself hold

while all mandatory policies of the action must still hold
```

Do not replace this condition with three independent checks—“has permission somewhere,” “has this department somewhere,” and “has a large enough limit somewhere.” They might come from three different sources that do not jointly authorize the action.

If the business requires combining multiple bases with AND semantics, specify what permission each basis needs and which object it applies to. Do not assume all permissions can be freely mixed to bypass one another's conditions.

## 5. How are scope and limits combined?

Consider An's assignments:

| Source | Permission | Department | Per-request limit |
| --- | --- | --- | --- |
| G1 | `purchase.approve` | A | 20 million VND |
| G2 | `purchase.approve` | B | 100 million VND |
| G3 | `purchase.read.basic` | C | Not an approval permission |

Results:

- Approve 15 million in A: can use G1 if other guards hold.
- Approve 80 million in A: no matching basis among the three sources.
- Approve 80 million in B: can use G2 if other guards hold.
- Approve 5 million in C: G3 only grants read, not approve.

If An receives an additional grant to approve 30 million in A, a 25-million request can be valid under that grant in a normal allow model. Do not automatically pick the smallest limit across all grants unless policy stipulates so.

Conversely, two grants capped at 20 million and 30 million do not automatically become permission to approve 50 million at once. Summing limits is valid only when the business explicitly defines an additive allocation mechanism backed by data protecting the corresponding invariant.

Along an inheritance path with multiple restrictions, the effective scope must not exceed what is permitted across the links. For instance, an assignment restricted to department A does not become tenant-wide simply because a component role is reused elsewhere.

A system-wide administrative permission may be incompatible with a department-scoped assignment. The system must check the scope types a permission supports; do not ignore scope simply because a role name contains `ADMIN`.

## 6. Composite roles do not replace the state machine

Suppose someone holds both `purchase.submit` and `purchase.issue_order`. That does not allow them to issue an order from an unapproved draft.

```text
has required permission
AND has object-level permission
AND valid state and valid state transition
AND has approval evidence for current content
AND does not violate separation of duties
AND produces no duplicate side effects
```

These conditions participate together in the decision. Role composition solves only one part—capability provenance; it does not establish that prior business steps have completed.

The order issuer does not need an approver role to prove the order was approved. That evidence comes from an authorized person's decision on the exact snapshot, not from the executor also holding approval permission.

Similarly, a read-only role does not automatically act as a write-deny condition when the user simultaneously holds a write role. If the product needs a mandatory lock mode or blanket write ban, model that condition explicitly and define policy precedence.

## 7. Separation of duties must consider both combinations and action history

In our example, the system chooses two rules:

1. Creation and approval roles may be assigned to the same person, but they cannot approve requests they themselves created.
2. Approval and order-issuance roles cannot both be assigned to the same individual across intersecting department scopes.

The first rule must be evaluated when operating on the object. The second rule can be blocked right at role assignment or composite definition change time.

| Constraint type | Check point | Example |
| --- | --- | --- |
| Assignment conflict | When creating or editing related assignments and roles | Cannot be both approver and issuer in the same scope |
| Activation conflict | When choosing the session's active role set | Cannot activate a role pair forbidden together in one session |
| Transaction conflict | When performing an action on an object | Cannot self-approve a created request |
| Participant conflict | When checking step evidence | Executor must differ from approver if workflow requires |

Switching sessions or changing active roles does not erase the history of having created or approved a request. Transaction-level checks must rely on persisted identities and evidence.

Two accounts belonging to the same individual also do not automatically satisfy independence requirements. Reliable identity linking and a policy stating who counts as the same person are required.

If delegation or exception paths exist, the execution gate must still check mandatory independence constraints. A rule blocking ordinary assignments does not prove all other paths are conflict-free.

## 8. Representing composite roles with a controlled graph

Role definitions can be modeled as a directed graph:

```mermaid
flowchart TD
    H["CASE_HANDLER"] --> R["BASIC_READER"]
    H --> C["INTERNAL_COMMENTER"]
    A["PURCHASE_APPROVER"] --> R
    A --> P["purchase.approve"]
    R --> RP["purchase.read.basic"]
    C --> CP["purchase.comment.internal"]
```

In this lesson's inheritance model, the graph is acyclic. A relationship like `A → B → C → A` must be rejected when publishing the definition rather than waiting for live requests to fail.

A basic capability-expansion algorithm:

```text
expand(roleRef, visiting, memo):
  if roleRef is in visiting: raise cycle error
  if exact version result exists in memo: return that result
  load exact definition of roleRef
  mark roleRef as visiting
  result = direct permission set
  for each component role:
    result = result union expand(component, visiting, memo)
  unmark visiting
  store result with version and provenance
  return result
```

This union algorithm is sufficient for listing capabilities only when components do not carry distinct restrictions that would be lost. If edges or child roles carry conditions, derivation paths and corresponding conditions must be preserved in the evaluation output.

Missing definitions, invalid versions, or invalid graphs must never turn into “grant all permissions to avoid disruption.” Reject publication or block affected actions according to the system's failure policy.

## 9. Java illustration: preserving conditions per grant path

The following snippet checks purchase-request approval permission in VND. `GrantPath` is the server-side result after expanding roles and preserving the limits applicable to one grant path. The client must never supply this permission set or limit. The example uses Java 16+ records.

```java
import java.time.Instant;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

enum Permission {
    READ_BASIC, EDIT_DRAFT, SUBMIT, APPROVE, ISSUE_ORDER
}

enum RequestState {
    DRAFT, PENDING_APPROVAL, APPROVED, REJECTED, ORDERED
}

record Actor(
        UUID tenantId,
        UUID principalId,
        UUID personId,
        boolean enabled) {
}

record PurchaseRequestView(
        UUID tenantId,
        UUID departmentId,
        UUID createdByPersonId,
        long amountVnd,
        RequestState state) {
}

record GrantPath(
        UUID assignmentId,
        UUID principalId,
        UUID tenantId,
        UUID departmentId,
        Set<Permission> permissions,
        long approvalLimitVnd,
        Instant startsAt,
        Instant endsAt,
        boolean active) {
}

final class ComposedRolePolicy {
    private ComposedRolePolicy() {
    }

    static boolean canApprove(
            Actor actor,
            PurchaseRequestView request,
            List<GrantPath> paths,
            Instant now) {
        Objects.requireNonNull(actor);
        Objects.requireNonNull(request);
        Objects.requireNonNull(now);

        UUID tenant = Objects.requireNonNull(actor.tenantId());
        UUID principal = Objects.requireNonNull(actor.principalId());
        UUID person = Objects.requireNonNull(actor.personId());

        if (!actor.enabled()
                || !tenant.equals(request.tenantId())
                || request.state() != RequestState.PENDING_APPROVAL
                || request.amountVnd() <= 0
                || person.equals(request.createdByPersonId())) {
            return false;
        }

        for (GrantPath path : List.copyOf(paths)) {
            if (path.active()
                    && principal.equals(path.principalId())
                    && tenant.equals(path.tenantId())
                    && Objects.requireNonNull(path.departmentId())
                            .equals(request.departmentId())
                    && !now.isBefore(path.startsAt())
                    && now.isBefore(path.endsAt())
                    && path.permissions().contains(Permission.APPROVE)
                    && request.amountVnd() <= path.approvalLimitVnd()) {
                return true;
            }
        }
        return false;
    }
}
```

Permission, department, and limit conditions are checked on the same `path`. There is no step taking department from G1 and limit from G2.

The code distinguishes `principalId` (identifying the account granted permissions) from `personId` (used for the no-self-approval rule). Do not automatically merge permissions across accounts of the same person if policy allows using only the logged-in principal's permissions.

The example omits full record validation, versioning, revocation protocols, and transactions. Each `path` must originate from active assignments and role definitions, with context-activated role rules already applied if the system supports them. A `true` result still requires the remaining business guards before recording the decision.

In production implementations, the authorizing basis—such as the assignment and role path used—should be returned for audit purposes. If no valid basis exists or configuration data is indeterminate, never default to returning `true`.

## 10. Both role assignment and composition editing can cause privilege escalation

Someone assigned only `BASIC_READER` can receive administrative permissions if someone modifies the composite role containing it through an uncontrolled path. Therefore, protect all of the following:

- Who may assign or remove roles for which principals.
- Which roles an administrator is permitted to assign.
- Maximum assignment scope and duration.
- Who may create roles, edit permissions, or add inheritance components.
- Who may publish or upgrade the version of an in-use role.

An assignment administrator may be permitted to assign a role that they do not directly use themselves. That authority must come from an explicit administrative policy, rather than simply assuming a grantor must possess every permission in the role.

Conversely, a generic `canAssignRole` check that ignores the target role and its transitive expansion can let an administrator self-assign a composite containing stronger permissions than their delegated limit.

Dangerous combinations can also exist in administrative permissions: being able to both edit role definitions and assign roles to oneself or modify oversight groups. Conflict analysis must include capabilities that alter the authorization mechanism itself.

High-risk changes may require an independent approver, depending on product policy. Independence must be evaluated on the individual and specific change, not merely requiring the operator to switch to another account.

## 11. Checking conflicts across scopes and concurrent assignments

For a rule forbidding the same person from both approving and issuing within intersecting scopes, evaluate:

```text
person has APPROVE capability across expanded assignments and roles
person has ISSUE_ORDER capability across expanded assignments and roles
whether the two scopes intersect during their active periods
```

Comparing direct role names alone misses a `CUSTOM_MANAGER` containing `PURCHASE_APPROVER`. Comparing equal department IDs alone can miss cases where one grant covers the whole tenant while another covers a single department.

Two concurrent role-assignment requests can both check “no conflicting role yet” and both commit. Protect the relevant assignment set with locks, versioning, or an appropriate consistency mechanism when accepting changes.

An administrative flow may execute:

```text
BEGIN TRANSACTION
  protect the principal or assignment set under the chosen protocol
  load relevant role versions and scopes
  check administrative authority over principal and target role
  expand capabilities and evaluate conflicts on the post-change combination
  check overlapping time windows and scopes
  write assignment, version, audit, and permission-update events
COMMIT
```

If different accounts of the same individual fall under the rule's scope, concurrency control must protect the relationship at the appropriate level. Locking a single account alone does not prevent granting two conflicting roles across two accounts.

## 12. Role changes require transitive impact evaluation

Suppose:

```text
OPERATIONS_STAFF → CASE_HANDLER → BASIC_READER
```

Adding `purchase.approve` to `BASIC_READER` can affect every parent role referencing it, depending on the versioning model in use. A seemingly small edit can grant approval permissions to many people who previously only had read access.

Two common versioning strategies:

| Strategy | What must be managed |
| --- | --- |
| Assignments and components pin versions | Version bumps are explicit changes; old versions do not auto-receive fixes |
| References track current definition | Every change can have wide impact; evaluate and update effective permissions accordingly |

With pinned versions, a security fix in v2 does not automatically protect users still on v1. A policy for deprecation, revocation, or migrating old assignments is needed when required. With live references, impact cannot be ignored merely because assignments were not edited directly.

Before publishing, determine:

- Which parent roles are affected across all reference paths.
- Which principals, scopes, and assignment durations are impacted.
- New permissions, lost permissions, and changed limits.
- Newly emerging conflict combinations.
- How caches, tokens, or decisions generated from older versions must be handled.

Avoid open wildcards like `purchase.*` if adding a future permission would accidentally grant it to all legacy roles. If a product chooses wildcards, their meaning for future permissions must be an intentional, tested policy decision.

## 13. Revocation and role activation context

Removing one assignment does not guarantee the permission loses effect if another path provides the same capability. The system must be able to explain remaining sources and distinguish “removing this role” from “blocking this capability in this scope.”

For example:

```text
G1: An → PURCHASE_APPROVER in A
G2: An → COMPOSITE_REVIEW_TEAM in A → PURCHASE_APPROVER
```

Removing G1 still leaves permissions from G2 unless policy imposes another blocking condition. Effective-permission auditing should report that rather than concluding revocation failed without knowing the source.

If a session allows selecting active roles, only validly activated roles may be used per policy. However, restricting the activated set does not satisfy a person-wide assignment ban, nor does it erase transaction participation history.

Tokens or caches storing old role sets need versioning and appropriate validity rules. Modifying a component role is also a permission change, even if the user's direct role list has not changed.

With delegation, usable permissions must remain bounded by the grant, authority source, and mandatory constraints. Do not add a technical worker's role to a user's roles to make up for a lost permission.

## 14. Multiple roles do not multiply execution counts or limits

Suppose the same person holds order-issuance permission through two different composites. A single valid invocation still creates only one order according to the request's invariant.

Idempotency and business constraints must rely on intent, object, and the corresponding operation rather than solely on which role name was selected. If roles change between two retries, that does not automatically turn the same intent into a new issuance.

Similarly:

- A permission appearing twice is not two approval votes.
- One person holding two approval roles does not replace two individuals when the workflow requires two independent people.
- Switching roles does not automatically reset aggregate limits of the individual or object.
- Two paths granting the same action do not allow executing side effects twice.

If limits are bound per grant, the system needs a clear policy on source selection, allocation, and usage tracking. If the goal is an aggregate limit for a person or organization, placing limits only on individual roles is easily bypassed via multiple assignments.

The chosen grant path should be recorded with the decision when needed to explain quota usage or approval basis. Do not deduct quota from one grant while logging in audit that another grant was used.

## 15. Role composition test matrix

| Test case | Expected outcome |
| --- | --- |
| Composite role with read and comment | Has only defined capabilities within the assignment scope |
| Two components repeating the same permission | Does not multiply votes, quota, or side effects |
| Permission in A, high limit in B | Cannot combine into high-limit permission in A |
| Read in C, approve in A | Cannot approve in C merely because object is readable |
| Two grants in same scope with 20M and 30M limits | Do not automatically sum into 50M at once |
| Role assigned in another tenant | Provides no permissions in the current tenant |
| Expired or not-yet-started assignment | Not usable as a valid grant path |
| Role disabled in activation context | Cannot be used if policy requires activation |
| Holds creation and approval roles, acts on self-created request | Blocked based on participant identity |
| Holds issue role but request is unapproved | Does not bypass workflow state and business evidence |
| Composite indirectly contains forbidden role pair | Detected at assignment or definition edit per policy |
| Role graph has a cycle or missing version | Must not expand into an arbitrary allow set |

Beyond happy-path cases, proactively construct combinations where every individual datum looks valid yet no single grant path authorizes the entire action.

Verify against an independent business table. If tests merely read the role configuration itself and assert those permissions exist, an erroneously added permission can leave every test green.

## 16. Testing changes, concurrency, and all execution paths

| Scenario | What to verify |
| --- | --- |
| Two requests concurrently assign two conflicting roles | Cannot both pass checks using a stale assignment snapshot |
| Editing child role creates conflict for parent role holders | Blocked or handled through defined change workflow |
| Removing one role while another inheritance path remains | Effective permissions and source reporting match policy |
| Token still holds old role after revocation | Behavior matches published validity semantics |
| Object changes department during approval | Old version's scope not applied to new object outside contract |
| Retry through a different role | Creates no extra decision or side effect for same operation |
| Bulk API mixing multiple departments | Each object evaluated against its own valid grant and conditions |
| Worker has stronger role than caller | Does not use technical permissions to bypass command business permissions |
| Import or CLI grants composite directly | Does not bypass conflict and administrative-scope checks |
| Admin allowed to assign only a subset of roles | Cannot bypass limit via composite containing disallowed role |

Inspect persisted data as well: decisions, assignments, versions, operations, audit, and outbox. An error response is insufficient if permissions or side effects were already written earlier.

Concurrency and transaction tests must use appropriate storage mechanisms. Mocking a role list or invoking two requests sequentially does not prove a concurrent-conflict prevention protocol works.

## 17. Audit and explainability of effective permissions

An allow decision should be traceable to:

```text
actor and principal actually exercising the permission
action, object, tenant, and scope
assignmentId and applicable validity window
role, version, and component chain providing the permission
limits such as department, amount cap, and activation context
version of the object and relevant policy
results of mandatory constraints, decision or operation identifier
```

For denied actions, the reason could be missing capability, wrong scope, exceeded limit, expired role, or duty conflict. Internal audit must be detailed enough to distinguish them; external responses reveal only information appropriate for the caller.

Monitor composites with anomalous privilege growth, the number of users affected by a change, redundant grant paths, and self-approval attempts. Never log tokens or credential secrets merely to prove a user held a role.

## 18. Applying role composition to your system

1. List business actions and required permissions; separate them from workflow state and evidence.
2. Create roles around clear responsibilities, then use composition where reuse is meaningful.
3. Keep assignments paired with their tenant, scope, limits, validity period, and provenance.
4. Define how allow permissions combine, mandatory blocking conditions, and cases requiring multiple simultaneous bases.
5. Check conflicts across both the expanded role graph and transaction participant history.
6. Protect role assignments and edits with appropriate administrative permissions, versioning, and transactions.
7. Choose a versioning strategy, evaluate transitive impact, and update caches or tokens per validity policy.
8. Keep duplicate-execution and quota invariants independent of role count or number of grant paths.
9. Test emergent permissions from mismatched scope combinations, component edits, concurrency, and direct admin paths.

Role composition is valuable when it enables responsibility reuse while keeping every effective permission explainable. Every action needs a grant basis matching the exact object and conditions under evaluation, alongside business constraints that are not invalidated by adding more roles to a user.
