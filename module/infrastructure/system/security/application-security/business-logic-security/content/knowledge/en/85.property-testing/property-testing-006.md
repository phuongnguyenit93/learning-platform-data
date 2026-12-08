# Authorization monotonicity property

In business logic protection, an operation is valid only for the right actor, the right target object, the right scope, and the right state. Property testing helps verify relationships across many permission configurations rather than confirming only a few allow or deny examples.

**Authorization monotonicity** is the property describing how authorization decisions change when granted capabilities change according to a defined ordering relation. Under an appropriate additive-grant policy, adding permissions must not revoke already held access; viewed from the narrowing direction, removing permissions must not open up previously forbidden operations.

The qualifier "appropriate policy" is critical. Deny rules, separation of duties, session constraints, and dynamic conditions can cause raw role sets to be non-monotonic. This lesson teaches how to specify the right relation, generate meaningful pairs of data, and verify both decisions and business effects.

## 1. Expressing the property via allowed operation sets

### 1.1. Components that must be separated

Notation:

- `s`: subject identity and attributes held constant during comparison.
- `G`: granted permission configuration per contract, such as an additive role set.
- `q`: specific request, consisting of an action and an actually existing resource.
- `c`: evaluation context, including tenant, resource state, time, policy version, and relevant data.
- `allow(s, G, q, c)`: the system's authorization decision.
- `A(s, G, c)`: set of permitted requests within the domain under consideration.

Suppose the relation `G_low ⪯ G_high` is specified to mean configuration `low` has capabilities no greater than `high`. The property to test is:

```text
G_low ⪯ G_high
    ⇒ A(s, G_low, c) ⊆ A(s, G_high, c)
```

For a specific request, this can be written:

```text
allow(s, G_low, q, c) ⇒ allow(s, G_high, q, c)
```

Equivalent form in the safe narrowing direction:

```text
deny(s, G_high, q, c) ⇒ deny(s, G_low, q, c)
```

The property does **not** state that if `high` is denied on one request, `high` must be denied on every other request. Action, resource, and context must remain identical across the compared pair.

### 1.2. Ordering relations must come from the contract

In purely additive-grant RBAC, you can choose `G_low ⊆ G_high` over role sets. For example, `EDITOR` grants view and edit, while `APPROVER` grants view and approve; adding roles only adds grants.

In other systems, roles are capability bundles with hierarchy, scopes, or denies. Names like `ADMIN`, `MANAGER`, and `CUSTOMER` do not by themselves prove which role is larger than another. The relation must come from the permission contract, not by ordering role names or using the results the implementation currently returns.

If you define `low ⪯ high` by calling the system and selecting pairs whose actual permission sets happen to nest, the test becomes a self-confirming loop. Generators must construct pairs from an independent model; the system under test must prove it respects that relation.

### 1.3. Variables that must be held fixed

When comparing only the effect of adding roles, hold constant at least:

- User ID, active tenant, and baseline membership.
- Resource ID, owner, requester, and business state.
- Timestamp, policy version, and relevant feature flags.
- Data version used for the decision, if the test requires a consistent snapshot.

If the first evaluation checks a `DRAFT` order while the second checks a `PAID` order, the decision can change because of the state machine. That is not a counterexample to role monotonicity.

## 2. Choosing the right monotonicity direction for each policy type

| Change | Relation to specify | Expectation when applicability conditions hold |
|---|---|---|
| Add grants in an additive model | Old grants are a subset of new grants | Set of allowed operations does not shrink |
| Remove grants or narrow scope | New capabilities lie within old capabilities | No new allowed operations appear |
| Add denies in a deny-overrides model | Deny set grows while grants and context stay fixed | Set of allowed operations does not grow |
| Narrow delegated resource set | Child scope is a subset of parent scope | Delegated permissions never exceed parent scope |
| Shorten capability validity window | Child interval lies within parent interval; same evaluation time | Child capability never permits where parent capability denies |
| Switch tenant from A to B | Two scopes are generally incomparable by inclusion | Check tenant isolation per policy; do not assume monotonicity |
| Change owner or identity | Subject/context changed | Use dedicated object-level authorization properties |
| Change policy version | Decision function changed | Test compatibility or migration under a separate contract |

A useful property always has an applicability domain and explicit assumptions. Do not turn a rule true for additive grants into a universal law for every ABAC, RBAC, or capability system.

## 3. Policies that may not be monotonic over raw role sets

### 3.1. Explicit deny

Suppose `EDITOR` grants edit permission, while `SUSPENDED` denies all edits. We have:

```text
{EDITOR}                  → edit allowed
{EDITOR, SUSPENDED}       → edit denied
```

Adding an element to the role set removed access, as intended by deny-overrides policy. A test assuming every role addition preserves access will report a false failure.

In such models, you can test two separate directions: increasing grants while denies stay fixed, and increasing denies while grants stay fixed. If `SUSPENDED` is actually an account status, model it as an explicit semantic attribute rather than mixing all conditions into an undifferentiated role set.

### 3.2. Separation of duties

The rule "the requester cannot self-approve their own request" depends on identity and target object. It can still hold when adding roles: even with `APPROVER`, the subject still cannot self-approve. That check is compatible with additive grants as long as the prohibition condition remains identical across the compared pair.

Another rule forbids the role combination `REQUESTER + APPROVER` or restricts active roles per session. Adding a role can then create an invalid configuration or intentionally reduce access. Tests must define the domain of valid configurations and verify rejection of forbidden combinations with a separate property.

Do not exclude a pair from the generator merely because it causes a test failure. Exclusion conditions must be justified from policy before observing implementation outcomes.

### 3.3. Dynamic limits and conditional policies

Permissions can depend on authentication strength, device posture, remaining quota, or risk signals. "Adding a role" must not simultaneously alter those attributes within the same comparison.

Constrained attributes often form a **partial order**: some configurations are comparable, others are not. A scope allowing edits on order A and a scope allowing edits on order B may have neither containing the other. Forcing them onto a linear "low privilege → high privilege" ladder strips away security meaning.

## 4. Why this property is useful against logic attacks

### 4.1. Reducing information must not open a path to privilege

Bugs that allow lower privilege to access more include:

- An empty role set is interpreted as "unrestricted", instead of no grants.
- A missing scope defaults to all objects.
- A parser checks only the first role; collection order changes outcomes.
- When membership is not found, code falls into a default admin branch.
- An endpoint checks `!roles.contains(BLOCKED)` without requiring the necessary grant.
- Low-privilege configurations route through a code path missing owner or tenant checks.

Property tests can uncover counterexamples that familiar role-by-role tests miss. It is especially valuable when multiple roles combine or permissions narrow via tokens, delegation, and scopes.

### 4.2. Only authoritative data may participate in decisions

In service tests, you can construct mock principals to explore the permission model. In the real API, clients cannot simply send `roles=[ADMIN]` and be trusted. Fetching memberships, verifying tokens, and resolving scopes are separate boundaries that must be tested independently.

In particular, a deny attribute attached to an account must not vanish merely because a request omits that field. Clearly distinguish authoritatively assigned roles, session-activated roles, and attenuable scopes. These cases may follow different rules.

Properties on valid data and properties rejecting forged data complement each other. Tampering with token payloads without re-signing usually tests only the invalid-signature branch; it does not prove the system handles a valid token with a narrower scope properly.

## 5. Java example: an additive policy with object-level conditions

The following Java 17+ example intentionally uses a small, completely understandable policy:

- `READER`, `EDITOR`, and `APPROVER` all grant view access within the same tenant.
- `EDITOR` may edit their own draft orders.
- `APPROVER` may approve pending orders created by someone else.
- Inactive accounts or cross-tenant actors are always denied.
- In this minimal model, owner is also requester; real applications may separate those two attributes.

Tenant, ownership, and status conditions do not change when roles are added, so the model is monotonic under role inclusion. It contains no denies triggered by role combinations.

```java
package example.security;

import java.util.Set;

public final class OrderAuthorization {
    public enum Role { READER, EDITOR, APPROVER }
    public enum Action { VIEW, EDIT, APPROVE }
    public enum State { DRAFT, SUBMITTED, APPROVED }

    public record Subject(
            String id,
            String tenantId,
            boolean enabled,
            Set<Role> roles) {
        public Subject {
            roles = Set.copyOf(roles);
        }
    }

    public record Order(
            String id,
            String tenantId,
            String ownerId,
            State state) {}

    public static boolean allowed(Subject subject, Action action, Order order) {
        if (!subject.enabled()
                || !subject.tenantId().equals(order.tenantId())) {
            return false;
        }

        boolean owner = subject.id().equals(order.ownerId());
        return switch (action) {
            case VIEW -> !subject.roles().isEmpty();
            case EDIT -> subject.roles().contains(Role.EDITOR)
                    && owner && order.state() == State.DRAFT;
            case APPROVE -> subject.roles().contains(Role.APPROVER)
                    && !owner && order.state() == State.SUBMITTED;
        };
    }
}
```

This is a pure decider for valid inputs. An application also needs principal authentication, object existence and validity checks, authoritative policy evaluation, and transactional enforcement of updates.

Do not infer from the name `APPROVER` that they can edit every order, or assume same-tenant users can view orders in every system. These permissions are purely the stated illustrative contract and must be replaced with the real contract when applied.

## 6. Testing the property across permission pairs

### 6.1. Exhaustively checking a small domain with JUnit 5

Three roles have 8 subsets. There are 27 ordered pairs `(low, high)` satisfying `low ⊆ high`: for each role, it can be in neither set, only in `high`, or in both sets. This domain can be checked exhaustively rather than sampled randomly.

The example below uses JUnit 5 in the same package as `OrderAuthorization`. Test objects span 2 tenants, 2 owners, and 3 states, totaling 12 resource contexts. The property checks 27 role pairs × 2 account states × 12 resources × 3 actions, or 1,944 comparisons in this small model.

```java
package example.security;

import example.security.OrderAuthorization.Action;
import example.security.OrderAuthorization.Order;
import example.security.OrderAuthorization.Role;
import example.security.OrderAuthorization.State;
import example.security.OrderAuthorization.Subject;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.EnumSet;
import java.util.List;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class OrderAuthorizationPropertyTest {
    private static Subject subject(Set<Role> roles, boolean enabled) {
        return new Subject("alice", "tenant-a", enabled, roles);
    }

    private static List<Set<Role>> roleSets() {
        var result = new ArrayList<Set<Role>>();
        Role[] roles = Role.values();
        for (int mask = 0; mask < (1 << roles.length); mask++) {
            var set = EnumSet.noneOf(Role.class);
            for (int bit = 0; bit < roles.length; bit++) {
                if ((mask & (1 << bit)) != 0) {
                    set.add(roles[bit]);
                }
            }
            result.add(Set.copyOf(set));
        }
        return result;
    }

    private static List<Order> orders() {
        var result = new ArrayList<Order>();
        int number = 0;
        for (String tenant : List.of("tenant-a", "tenant-b")) {
            for (String owner : List.of("alice", "bob")) {
                for (State state : State.values()) {
                    result.add(new Order("order-" + number++, tenant, owner, state));
                }
            }
        }
        return result;
    }

    @Test
    void addingRolesPreservesEveryAlreadyAllowedRequest() {
        List<Set<Role>> sets = roleSets();
        List<Order> resources = orders();
        for (Set<Role> lower : sets) {
            for (Set<Role> upper : sets) {
                if (!upper.containsAll(lower)) {
                    continue;
                }
                for (boolean enabled : new boolean[] {true, false}) {
                    Subject low = subject(lower, enabled);
                    Subject high = subject(upper, enabled);
                    for (Order order : resources) {
                        for (Action action : Action.values()) {
                            boolean allowedLow =
                                    OrderAuthorization.allowed(low, action, order);
                            boolean allowedHigh =
                                    OrderAuthorization.allowed(high, action, order);

                            assertTrue(!allowedLow || allowedHigh,
                                    () -> "monotonicity violated: lower=" + lower
                                            + ", upper=" + upper
                                            + ", enabled=" + enabled
                                            + ", action=" + action
                                            + ", order=" + order);
                        }
                    }
                }
            }
        }
    }

    @Test
    void independentExamplesAnchorThePolicyMeaning() {
        var ownDraft = new Order("own-draft", "tenant-a", "alice", State.DRAFT);
        var otherDraft = new Order("other-draft", "tenant-a", "bob", State.DRAFT);
        var ownSubmitted = new Order(
                "own-submitted", "tenant-a", "alice", State.SUBMITTED);
        var otherSubmitted = new Order(
                "other-submitted", "tenant-a", "bob", State.SUBMITTED);
        var foreign = new Order("foreign", "tenant-b", "bob", State.SUBMITTED);

        assertTrue(OrderAuthorization.allowed(
                subject(Set.of(Role.READER), true), Action.VIEW, ownDraft));
        assertTrue(OrderAuthorization.allowed(
                subject(Set.of(Role.EDITOR), true), Action.EDIT, ownDraft));
        assertFalse(OrderAuthorization.allowed(
                subject(Set.of(Role.EDITOR), true), Action.EDIT, otherDraft));
        assertTrue(OrderAuthorization.allowed(
                subject(Set.of(Role.APPROVER), true), Action.APPROVE, otherSubmitted));
        assertFalse(OrderAuthorization.allowed(
                subject(Set.of(Role.APPROVER), true), Action.APPROVE, ownSubmitted));

        for (Action action : Action.values()) {
            assertFalse(OrderAuthorization.allowed(
                    subject(Set.of(), true), action, ownDraft));
            assertFalse(OrderAuthorization.allowed(
                    subject(EnumSet.allOf(Role.class), true), action, foreign));
            assertFalse(OrderAuthorization.allowed(
                    subject(EnumSet.allOf(Role.class), false), action, ownDraft));
        }
    }
}
```

This is an example of property testing by exhaustively checking a finite domain. When the domain grows larger, a property testing framework can generate pairs and shrink counterexamples while keeping the contract and assertions intact. The illustrative code does not claim the test suite was executed in a specific project.

### 6.2. Why independent anchor examples are necessary

An implementation that always returns `true` satisfies `allow(low) ⇒ allow(high)`. An implementation that always returns `false` also satisfies that relation. Checking monotonicity alone does not prove authorization is correct.

Anchor examples must come from the contract: a definitely allowed request, a definitely denied request, and critical boundaries such as tenant, ownership, self-approval, and disabled accounts. Expected values must never be obtained from a production authorization helper.

The example above exhaustively checks the modeled combinations, yet has not tested every user, tenant, resource, schema, or policy in the application. Exhaustiveness within a finite model does not automatically constitute complete proof for the live system.

### 6.3. Moving to real-system testing

Keep the generators and contract independent, then replace calls to the illustrative decider with an adapter calling the real service or policy engine. If the service reads permissions from a database, each branch must be provisioned with corresponding authoritative data and use the exact same initial business context.

For mutating operations, do not call `low` and then call `high` on the same already mutated object. You can evaluate a pure decision endpoint, or restore two equivalent baselines before each branch. If the first branch transitions the order to a different status, the second branch is no longer a comparison under the same `c`.

## 7. Generators and shrinking must preserve the relation between branches

### 7.1. Generating valid pairs from the start

In an additive-role model, a generator can do:

```text
context := generate a valid context
lower := generate role set within policy domain
extra := generate additional role set
upper := lower ∪ extra

lowSubject  := same identity, tenant, enabled; roles = lower
highSubject := same identity, tenant, enabled; roles = upper

verify allow(lowSubject, request, context)
       ⇒ allow(highSubject, request, context)
```

There is no need to generate two independent sets and discard nearly all pairs lacking inclusion. For domains with role constraints, generators must construct valid configurations per contract; forbidden combinations are tested in a separate rejection group.

Purposefully include the following data classes:

- Empty set, full set, single role, and multiple roles.
- Equal pairs to test stability and strict inclusion pairs to genuinely vary capabilities.
- Valid requests in the same tenant and actually existing objects in another tenant.
- Order owner and non-owner; draft, pending-approval, and completed orders.
- Roles with overlapping grants, roles irrelevant to the action under test, and multi-level hierarchies if policy supports them.
- Exact scope, scope covering a resource group, and empty scope per agreed semantics.

Monitor how many cases have `allow(low) = true`. If every `low` is denied, the implication can always pass without testing capability preservation. Also include `deny(high)` cases to test the narrowing direction and anchor examples to rule out an always-allow system.

### 7.2. Do not compare scopes via string syntax

`order:1` does not imply inclusion of `order:10`, and a shorter string is not automatically a narrower scope. Wildcards, paths, resource groups, and role hierarchies must be interpreted according to the contract.

When the resource domain is small, the reference model can expand scopes into concrete ID sets and test set inclusion. When symbolic scopes are more complex, an independent oracle accurate for the generated patterns is required. Avoid using the production parser/matcher both to construct inclusion relations and to test the implementation.

### 7.3. Shrinking counterexamples without losing meaning

A counterexample for an additive-grant property has the form:

```text
lower ⊆ upper
same subject identity, request and context
allow(lower) = true
allow(upper) = false
```

The shrinker must preserve these preconditions while searching for a smaller case. It can try removing a role from both sets, or removing a role present only in `upper`, provided inclusion still holds and the failure persists. Removing a role from `upper` while leaving it in `lower` renders the pair invalid.

For scopes, you can shrink resource and action sets while keeping the offending resource and parent/child relation intact. For signed APIs, changing claims requires re-issuing a valid token via the appropriate test mechanism; truncating a token string and getting a signature error is not the same class of counterexample.

When saving a failure, record seed, generator version, policy version, clock, `lower`, `upper`, request, and resource data. For integration bugs, also capture data versions, caches, and event histories needed to reproduce. After investigation, add the minimal counterexample as a fixed regression test.

## 8. Applying to delegation and scope attenuation

### 8.1. Attenuating delegated capabilities

Suppose a parent capability grants access to a set of actions and resources within a tenant and validity window. A child capability issued through attenuation must obey corresponding constraints:

```text
actions_child ⊆ actions_parent
resources_child ⊆ resources_parent
validity_child ⊆ validity_parent
tenant/audience matches policy-permitted relation
```

In a model where child permissions are always evaluated together with the parent's current validity at evaluation time, the property can be:

```text
allow(child, action, resource, now)
    ⇒ allow(parent, action, resource, now)
```

Clarify whether parent checks are dynamic or snapshot-based at issuance. For standalone tokens valid until expiry per contract, parent revocation after issuance may require dedicated revocation or propagation SLAs. Issuance tests must prove the child does not exceed delegable capability at issuance time; revocation tests must verify the chosen revocation contract.

When the recipient also holds independent grants, compare **only the capabilities originating from the delegation chain under test**. The recipient's total permissions may be broader than the parent capability due to valid independent grants; that is not itself an attenuation bug.

### 8.2. Test pairs that must be covered

| Parent and child | Request to test | Expectation |
|---|---|---|
| Parent allows view/edit; child allows view only | Child calls edit | Denied |
| Parent allows orders A/B; child allows A only | Child calls operation on B | Denied |
| Parent valid until `T2`; child until `T1 < T2` | Evaluate at `T1` and around boundary per contract | Child permission does not extend beyond child window |
| Parent tenant A; request child for tenant B | Issue or use out-of-scope token | Denied per agreed tenant relation |
| Empty child scope | Call a protected action | Empty scope must not become a wildcard |
| Valid child token; request supplies broader role/scope | Call API with client-expanded fields | No extra capability granted |

Audience is part of token semantics; two different audiences are usually not comparable by a simple ordering. Explicitly specify when delegation across audiences is allowed instead of assuming every audience set is additive.

## 9. Testing at APIs and services with business effects

### 9.1. Comparing two worlds with the same baseline

An integration property for approval or refund operations can be structured as follows:

1. Create an existing resource, valid payload, and historical data meeting the business conditions under test.
2. Select a related permission pair from the contract; fix identity, tenant, resource, policy, and clock.
3. Set up the first baseline with `low` permissions, mint a valid test session/token per system mechanism, and call the endpoint.
4. Rebuild an equivalent baseline with `high` permissions and invoke the same operation. Ensure caches, sessions, and data retain no state from the first branch.
5. Classify outcomes into allow/deny decisions and business results. Do not treat every HTTP error as a permission denial.
6. Check monotonicity alongside independent oracles for permissions, state, and effects.

Two accounts with different IDs are not automatically equivalent baselines: changing identity can alter ownership or self-approval rules. If tests use two environments/copies, map consistently so each branch represents the exact same logical identity and object relationship in the model.

Invalid payloads, missing resources, or over-limit amounts can cause both branches to fail before authorization checks. Those cases need separate tests; they cannot substitute for eligible data when observing authorization decisions.

### 9.2. Denial must protect effects, not only responses

For a forbidden request, verify according to the operation's scope:

| Operation | Data/effects to protect |
|---|---|
| Edit price | Price, quote version, order total, and business adjustment history |
| Approve | Status, approver, and separation-of-duties conditions |
| Refund | Reservations, refund intents, outbox, and provider requests |
| Transfer ownership | Owner and permissions derived from the new relationship |
| View data | Returned body and sensitive data leaked in error responses |

Rejected requests may record audits or security metrics by design. What must be proven is the absence of unauthorized changes to protected business data or external effects, not that the database writes zero bytes everywhere.

For instance, an API returning `403` after already creating a refund intent and outbox record is still a security failure. With asynchronous processing, inspect committed jobs and observe workers using an appropriate deadline, rather than checking state right before the worker executes.

### 9.3. Additional properties at representation boundaries

A permission set may pass through tokens, JSON, databases, and caches. Beyond set inclusion, include properties matching representation contracts:

- Reordering roles does not change permissions if roles represent a set.
- Duplicating the same role creates no extra permission or unintended precedence change.
- Adding unrelated metadata does not alter decisions.
- Omitting required claims, wrong claim types, or unknown roles are handled per contract without granting unintended defaults.
- Empty scope, missing scope, and wildcard are distinguished if they carry distinct semantics.
- Switching tenant in the request does not switch the token's permission scope.

Malformed-input properties do not necessarily mandate a single HTTP status code across every API. The oracle should specify what has security meaning: no unauthorized capabilities granted, no data leaked, and no unauthorized effects executed.

## 10. Caches, permission revocation, and time boundaries

### 10.1. Grants reduced, yet cache retains stale decisions

A pure decider can be right while the service misuses caching. For example, a cache keyed only by `userId` may reuse a decision from tenant A for tenant B, or from view action to edit action.

Scenarios to test include:

- Warm cache with broad permissions, then evaluate narrow scope.
- Warm cache in tenant A, then access a tenant B object.
- Warm cache for view action, then attempt approve action.
- Change membership or account status, then evaluate under the revocation contract.
- Change resource owner or state when policy depends on those attributes.
- Run the same property with cold cache and warm cache.

Cache keys or invalidation mechanisms must reflect every factor that actually determines authorization. There is no single universal field list for every system; tests should vary each meaningful factor and verify decisions are not reused in the wrong context.

### 10.2. Permission revocation needs a clear effective-time contract

"Removing permissions opens no new operations" is a relation across configurations within a fixed context. How a live system transitions from old permissions to new ones also depends on synchronization, token TTLs, and caching.

Specify at least:

- Do revoked permissions take effect immediately or within a published propagation window?
- Are self-contained tokens re-checked against current permissions, or do they carry a snapshot until a specific time?
- When is an operation considered authorized: at request receipt, policy evaluation, or commit boundary?
- Do in-flight requests during revocation continue, or must they be re-evaluated for sensitive actions?

If the contract mandates immediate effect, tests must confirm decisions after the effective revocation point do not use old grants. If the contract permits a propagation delay, use controllable clocks and synchronization points to verify that bound rather than asserting every immediate request fails.

These rules must be established upfront by security design. Never pick an arbitrary delay tolerance just to turn a failing revocation test green.

### 10.3. Permissions, state, and transactions must align

Suppose an order-edit request is checked while the user holds permission and the order is `DRAFT`, but before writing, the order transitions to `APPROVED` or the permission is revoked. Valid outcomes depend on the specified effective point and update protection.

Service-level property tests should be combined with integration tests having explicit interleavings. Depending on the system, object versioning, conditional updates, locking, or re-evaluating permissions at a consistent boundary may be required. A boolean `allowed=true` alone does not guarantee state at write time remains valid.

Do not use monotonicity to require that an action stay allowed forever once permitted. After approval completes, workflow rules may forbid re-approving; after funds are reserved, remaining balance shrinks. Those are state machine progressions and financial invariants that must be modeled by dedicated state properties.

## 11. Reading counterexamples and avoiding weak properties

### 11.1. Classifying comparison pair outcomes

For a valid pair `low ⪯ high` in an additive-grant model:

| `allow(low)` | `allow(high)` | Meaning |
|---|---|---|
| `false` | `false` | No monotonicity violation; still verify rejection reasons and ensure allowed branches exist |
| `false` | `true` | Potentially valid privilege expansion |
| `true` | `true` | Permission preserved for this pair; does not yet prove each decision is right |
| `true` | `false` | Monotonicity counterexample if all preconditions truly stayed fixed |

When encountering a counterexample, check in order: does the permission relation match the contract; did both branches share the exact same context; does the policy have denies or forbidden combinations; did cache/token state leak across; only then conclude a bug in the decider.

If you discover the policy model is wrong, fix the specification and generators per the confirmed contract. If a valid pair is truly mishandled, keep the counterexample and fix the implementation. Never delete a role or scenario from test data just to make tests pass.

### 11.2. A small, easily explainable counterexample

Suppose the implementation accidentally grants edit permission only when the user has exactly one role:

```text
EDIT allowed when:
    has EDITOR and role count equals 1
    and is order owner and order is DRAFT
```

With the same user and the user's own draft order:

```text
lower = {EDITOR}          → edit allowed
upper = {EDITOR, READER}  → edit denied
```

This is a counterexample to the additive model. Shrinking can drop unrelated roles and resources to leave this exact small pair. The underlying bug might come from `size == 1`, checking only the first element, or an inconsistent fallback branch.

A severe bug in the narrowing direction occurs when an empty role set maps to full access, whereas a non-empty set lacking `EDITOR` is denied edits. The pair `{}` and `{READER}` on the edit action exposes how reducing roles actually widens access. An anchor example "no grants cannot edit" should also catch this bug.

### 11.3. Faults inside the test suite itself

| Test design flaw | Consequence | Fix |
|---|---|---|
| Asserting `allow(high) ⇒ allow(low)` for additive grants | Forbids valid privilege increases | Use the right direction or equivalent deny form |
| Generating only `low = high` | Mostly tests decision stability | Include strict inclusion pairs |
| Every request is cross-tenant | All denied; property trivially passes | Add same-tenant controls and actually permitted actions |
| Adding roles while also changing user or resource | No longer comparing the same context | Hold identity and object relationships equivalent |
| Calling a mutating operation twice on the same baseline | Second branch sees altered state | Restore baseline or use a pure decision endpoint |
| Dropping deny pairs after seeing failures | Masks model discrepancies or implementation bugs | Lock down domains and grant/deny properties upfront |
| Oracle reuses production permission helper | Same bug exists in both expected and actual | Use independent contract and anchor examples |
| Checking only boolean/HTTP status | Can miss unauthorized writes or provider calls | Inspect durable state and external effects |
| Shrinking tokens into invalid-signature strings | Turns authorization bugs into authentication errors | Re-mint valid test tokens after claim mutations |

### 11.4. Stress-testing the test suite with meaningful mutations

A test suite suited to the example should detect:

- Empty role sets falling into a full-access branch.
- Denying a user merely because an unrelated role was added.
- Missing tenant, owner, or self-approval checks.
- Treating an empty scope as a wildcard outside the contract.
- Reusing cache entries from a broad-permission configuration for a narrow one.
- Persisting business changes before checking permissions and then returning an error.

Not every bug in this list violates pure monotonicity. Omitting a tenant check might still preserve role inclusion while violating object-level authorization oracles. Therefore, combine relational properties with independent security invariants and anchor examples.

## 12. Practice assignment and completion criteria

Choose a price adjustment, request approval, or refund API in your application and perform the following:

1. Document subject, action, resource, and context attributes on which the decision depends.
2. Classify grants, denies, role hierarchies, scopes, and separation-of-duties rules. State precisely which direction is monotonic.
3. Define `low ⪯ high` from the contract independently of the implementation; list incomparable cases.
4. Generate related permission pairs holding identity and context fixed; cover empty sets, full sets, equal pairs, and strict inclusion pairs.
5. Add anchor examples with contract-derived outcomes: valid allowed, non-owner, cross-tenant, wrong state, and self-approval if applicable.
6. Verify sufficient cases satisfy `allow(low)` and sufficient cases satisfy `deny(high)`, rather than merely counting tries.
7. Introduce a synthetic bug where adding a role loses a grant; shrink and save the minimal counterexample.
8. Verify a child scope cannot open extra actions or resources relative to its parent under the delegation contract.
9. Run warm/cold cache variants and permission revocation at the specified effective point.
10. For rejected requests, verify no business updates, fund reservations, or unauthorized external commands occur.

Complete when you have evidence for the **specified permission relations**, **correctness of key decisions**, and **protection of business effects**. Document model limits, examined data domains, and policies that are non-monotonic under the same relation.

Authorization monotonicity is valuable when the ordering relation accurately reflects the system's permission semantics. Combining it with object-level checks, state machines, transactions, and independent oracles catches both role-combination bugs and abuse paths that no single property covers alone.
