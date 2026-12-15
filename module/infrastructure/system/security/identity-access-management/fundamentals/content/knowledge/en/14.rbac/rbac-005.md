# Static separation of duties — Static separation of duties in RBAC

## 1. Should one person both create and approve a payment order?

A payment system has two roles:

```text
PAYMENT_MAKER     → creates payment orders
PAYMENT_APPROVER  → approves payment orders
```

If one person is assigned both roles, that person has the capability to both create and approve orders. Each permission individually serves a legitimate task, yet their combination can break the control mechanism the organization wants.

**Static separation of duties**, abbreviated **SSD**, places constraints on role assignment: a user cannot simultaneously be authorized for a combination of roles defined as conflicting. The check runs when authorization state is created or modified, before the user executes business operations.

NIST describes separation of duty as the principle of dividing capabilities so that one person does not possess enough privilege to misuse the system on their own. SSD is one way to implement that principle in RBAC. [NIST — Separation of Duty](https://csrc.nist.gov/glossary/term/separation_of_duty).

In the example above, the identity management system must reject a request to assign `PAYMENT_APPROVER` to an account that already has `PAYMENT_MAKER`, if both roles fall within the same scope where the SSD policy applies.

In this lesson, you will learn how to describe SSD constraints, account for inherited roles, control grant paths, and keep constraints valid under concurrent updates. The examples are illustrative designs for an IAM application; they are not a mandatory role list for every organization.

## 2. "Static" refers to constraints on role assignment

### 2.1. Three states to distinguish

A user can have:

| Concept | Meaning |
| --- | --- |
| Directly assigned roles | Roles directly linked to the account |
| Authorized roles, including inheritance | Roles the account has through direct assignment and role hierarchy relationships |
| Currently activated roles | Set of roles actively in use within a session per the system's mechanism |

SSD concerns the set of roles a user is authorized for within policy scope. Which role the user is currently activating does not make a conflicting role combination valid.

For example:

```text
Lan is assigned:
  PAYMENT_MAKER
  PAYMENT_APPROVER

Current session only activates:
  PAYMENT_MAKER
```

If the two roles are constrained by SSD, Lan's assignment state is already in violation. A promise that "Lan will not use both roles at the same time" does not satisfy this requirement.

### 2.2. SSD differs from session-level and transaction-level checks

NIST distinguishes SSD on the role assignment relation from dynamic separation of duties, often written DSD, on role activation within a session. [NIST — RBAC FAQ, Component summary](https://csrc.nist.gov/projects/role-based-access-control/faqs).

Three independent requirements can be compared:

| Requirement | Primary enforcement point | Data needed | Meaning |
| --- | --- | --- | --- |
| Cannot simultaneously hold maker and approver roles | When granting or changing permissions | Authorized role set | SSD |
| May be assigned both roles, but cannot activate both in the same session | When activating roles | Active roles in session | Session-based DSD |
| Cannot approve the exact order one created | When approving a specific order | Creator and approver identities, object history | Object-level or history-based business constraint |

General literature sometimes uses the term dynamic SoD more broadly than RBAC's session-based DSD. When designing, state explicitly whether you are blocking an assigned combination, an activated combination, or one person participating in multiple steps on the same object.

A `creatorId != approverId` check does not replace SSD if policy requires the two functions to belong to separate user populations. Conversely, SSD on current state does not by itself satisfy every transaction-history requirement.

### 2.3. Static does not mean immutable configuration

Roles, groups, and organizations still change. "Static" does not mean checking only once when creating an account and ignoring every subsequent change.

SSD must remain valid after operations that can alter the authorized role set: assigning roles, adding group members, modifying role hierarchy, syncing identity sources, or editing SSD constraints themselves.

## 3. Identifying conflicting duty combinations

Not every pair of distinct roles needs separation. One person can legitimately hold both `PROFILE_READER` and `PROFILE_EDITOR`. Conflicts must arise from concrete workflows and risks.

Some illustrative scenarios:

| Workflow | Functions to consider separating | Risk when controlled by the same subject |
| --- | --- | --- |
| Payments | Creating orders and approving orders | Self-creating and self-approving transactions |
| Vendor management | Changing payout bank account and issuing payment | Redirecting funds to an unauthorized account |
| Access administration | Requesting access and approving privileged grants | Self-granting unauthorized privilege combinations |
| Operations and audit | System administration and audit evidence administration | Tampering with operations and altering trails |
| Software release | Authoring changes and approving release | Lack of independent review prior to deployment |

The table lists risks for analysis; it does not dictate that every role pair must have global SSD. Some organizations require strictly separated staff groups; others allow staff to perform both functions on different objects.

Before writing policy, confirm:

1. Which duties create potential harm when combined?
2. Must they be separated within the same tenant, the same system, or across multiple systems?
3. Must separation be by account or by the human person behind accounts?
4. Must holding the roles simultaneously be forbidden, or only handling two steps of the same transaction?
5. Who is the business owner accountable for approving this boundary?

If a workflow only requires "do not approve orders you created," an SSD rule forbidding any employee from holding both roles can be overly restrictive. Conversely, if the requirement is two independent departments, checking only the creator/approver of each order may be insufficient.

## 4. Expressing SSD via role sets and exclusion thresholds

### 4.1. Simple case: a mutually exclusive role pair

Let:

```text
S = {PAYMENT_MAKER, PAYMENT_APPROVER}
n = 2
```

Meaning: a user may not be authorized for two or more roles in set `S`.

Let `A(u)` be the set of authorized roles for user `u`. The state is valid when:

```text
|A(u) ∩ S| < n
```

For a two-role set and `n = 2`, a user may hold zero roles or one role; holding both is a violation.

Representing SSD as a pair `(role set, n)`, forbidding a user from holding `n` or more roles from that set, is presented in the Proposed NIST Standard for Role-Based Access Control. This lesson uses this notation to explain the model, without claiming every IAM product uses the same configuration schema. [Ferraiolo et al. — Proposed NIST Standard for Role-Based Access Control](https://www.comp.nus.edu.sg/~tankl/cs5322/readings/nistrbac.pdf).

### 4.2. The forbidden threshold is not the maximum allowed count

Suppose a workflow has three roles:

```text
S = {
  VENDOR_MAINTAINER,
  PAYMENT_MAKER,
  PAYMENT_RELEASER
}
```

The following two policies have different meanings:

| Policy | Allowed roles in S | Example |
| --- | --- | --- |
| n = 2 | At most 1 | Holding MAKER means cannot also hold MAINTAINER or RELEASER |
| n = 3 | At most 2 | May hold any two roles; cannot hold all three |

In this lesson's notation, `n` is the count at which exclusion begins. If a product's API uses `maxAllowedRoles`, the equivalent value in the example would be `n - 1`. Read field definitions carefully to avoid off-by-one mistakes.

When `n = 3`, replacing the policy with three mutually exclusive pairs makes the policy stricter: it forbids two-role combinations that were meant to be allowed. A set-based constraint cannot always be converted into pairwise exclusions with the same meaning.

### 4.3. One person can be subject to multiple constraints

Independent examples:

```text
SSD-PAYMENT:
  S = {PAYMENT_MAKER, PAYMENT_APPROVER}
  n = 2

SSD-END-TO-END:
  S = {VENDOR_MAINTAINER, PAYMENT_MAKER, PAYMENT_RELEASER}
  n = 3
```

The assignment state must satisfy both. Someone holding `PAYMENT_MAKER` and `VENDOR_MAINTAINER` has not yet violated either rule. Adding `PAYMENT_APPROVER` violates the first rule; adding `PAYMENT_RELEASER` violates the second.

The SSD threshold counts conflicting roles for one user. It differs from cardinality limits on how many people may be assigned a role, such as "only three people may be administrators." Both constraints involve counts, yet govern different relationships.

## 5. Role hierarchy can introduce indirect conflicts

### 5.1. Post-inheritance role set must be checked

Suppose inheritance is defined as follows:

```text
FINANCE_MANAGER
       │ inherits permissions of
       ▼
PAYMENT_APPROVER
```

Lan is directly assigned:

```text
PAYMENT_MAKER
FINANCE_MANAGER
```

Even without a direct assignment row for `PAYMENT_APPROVER`, Lan is still authorized for that role's capabilities under the hierarchy in question. The role set used for SSD checks must include inherited roles:

```text
Direct assignments:
  {PAYMENT_MAKER, FINANCE_MANAGER}

After hierarchy expansion:
  {PAYMENT_MAKER, FINANCE_MANAGER, PAYMENT_APPROVER}

Intersection with conflict set:
  {PAYMENT_MAKER, PAYMENT_APPROVER}

Result:
  2 >= 2 → violation
```

The NIST model points out that SSD constraints must be evaluated together with inheritance relations so that a senior role does not bring along a conflicting role. [Sandhu, Ferraiolo, and Kuhn — The NIST Model for Role-Based Access Control, Section 5.1](https://tsapps.nist.gov/publication/get_pdf.cfm?pub_id=916402).

The arrow direction in the example represents "source role inherits target role." A product might display hierarchy in the opposite direction; verify semantics rather than guessing from diagram layout.

### 5.2. A composite role can itself carry a forbidden combination

Consider a new role:

```text
PAYMENT_SUPERUSER
  ├── inherits PAYMENT_MAKER
  └── inherits PAYMENT_APPROVER
```

If policy forbids one person from having both MAKER and APPROVER, assigning `PAYMENT_SUPERUSER` alone already creates a conflict.

This role design can be caught during catalog review. If the system still allows that role to exist as an unused configuration, any request to assign it within the applicable SSD scope must be blocked. One cannot conclude "the user only has one role, so it is valid."

### 5.3. Changing hierarchy is also changing permissions

An administrator adds an inheritance edge to a role already held by many users. No new per-user assignment occurred, yet their authorized role sets still changed.

Therefore, hierarchy changes must identify affected users and check projected states before applying. For large trees or graphs, compute the affected population; checking only the administrator performing the change does not protect the remaining members.

Hierarchies must be checked for cycles. Cyclic inheritance both confuses the model and can cause non-terminating role expansion algorithms if implementations lack guards.

## 6. Identifying the right identity and policy scope

### 6.1. One person with multiple accounts

Suppose the system only checks by `userId`:

```text
account-lan-a → PAYMENT_MAKER
account-lan-b → PAYMENT_APPROVER
```

Each account individually does not violate the rule, yet both are controlled by Lan. If the goal is separating two humans, this result fails the business objective.

User-based role assignment must connect to trustworthy identity management. A human-person identifier may be needed to evaluate multiple linked accounts. This is a scope extension per organizational policy, not an automatic feature gained merely by declaring two conflicting roles.

Accounts should not be linked solely by display name or unverified email. Wrong linkage can both miss conflicts and falsely block different people.

### 6.2. Conflict within one tenant or organization-wide?

The following two assignments can be valid or conflicting depending on policy:

```text
Lan → tenant-A / PAYMENT_MAKER
Lan → tenant-B / PAYMENT_APPROVER
```

If the two tenants are independent business domains and separation is only required within each tenant, evaluate by `(subject, tenant)`.

If workflows transfer funds or data across tenants, the control boundary may be broader. Do not automatically treat tenants as independent domains simply because the database has a `tenant_id` column.

A role assignment must clearly locate:

```text
subject + role + scope + grant source
```

The grant source may be direct, group, HR system, or delegation. The checked role set must reflect every source the application actually uses to grant access.

### 6.3. Shared credentials undermine separation

Two employees with different roles sharing a privileged account can bypass designed boundaries. Similarly, if one person holds credentials for both accounts, separating account names does not create two independent subjects.

For workloads, determine who or which component controls that identity. Someone permitted to modify code running under a service account can control the operations that service account is permitted to perform.

Role-based SSD is one piece of the control system. It must be paired with credential management, real-identity attribution, and protection of delegation paths.

## 7. Enforcing at authorization-change time

A proper role assignment flow must evaluate the **post-change state**:

```mermaid
flowchart TD
    A["Receive role change request"] --> B["Verify caller is authorized to administer right scope"]
    B --> C["Read assignments and policy consistently"]
    C --> D["Build projected role set after all changes"]
    D --> E["Expand inherited roles"]
    E --> F{"Satisfies all SSD constraints?"}
    F -- "No" --> G["Reject, keep old state, log reason"]
    F -- "Yes" --> H["Write changes atomically"]
    H --> I["Update sessions, caches, and audit evidence per design"]
```

The two checks here serve different purposes:

- Administrative authorization determines whether the caller is allowed to change this subject's assignments.
- SSD determines whether the authorization state they want to create is valid.

An administrator authorized to assign roles does not automatically have authority to bypass SSD.

### 7.1. Validate the entire batch

A batch may add multiple roles or remove an old role while adding a new one. Apply the entire delta to a projected state and then validate that state.

For example, transitioning Lan from MAKER to APPROVER:

```text
Old state:           {PAYMENT_MAKER}
Proposed change:     remove MAKER, add APPROVER
Final state:         {PAYMENT_APPROVER}
```

If policy allows this duty transition, the change can be applied atomically. No intermediate state containing both roles should be exposed. Requirements regarding orders Lan created earlier must still be handled via business history.

Conversely, a batch simultaneously adding MAKER and APPROVER to someone with no roles must be rejected. Checking each item only against the initial snapshot could let the final combination slip through.

### 7.2. Cover every grant path

If the admin UI checks SSD while the import API, sync job, or emergency tool skips it, the constraint is no longer preserved.

Paths that must be brought under the same control mechanism or equivalent checks include:

```text
Direct assignment via UI/API
Adding or modifying group membership
Syncing roles from external sources
Bulk imports
Changing role hierarchy
Modifying SSD set definitions or thresholds
Delegation or activating temporary privileges that can create the same capability
```

For external sources that cannot be controlled atomically, the target system needs clear rules on accepting assignments. Do not immediately grant conflicting combinations and merely send an alert to clean up later.

## 8. Java example: validating a projected role assignment state

The following code uses Java 17 or later and illustrates a pure in-memory SSD checker. It performs three tasks:

1. Captures the hierarchy catalog and rules as immutable data.
2. Expands assigned roles into authorized roles, with cycle detection.
3. Rejects states where the number of roles matching a rule reaches the forbidden threshold.

Role and rule names are lesson examples. The code does not connect to a database, does not authorize the caller's admin rights, and does not replace transactional mechanisms.

```java
import java.util.EnumMap;
import java.util.EnumSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

enum Role {
    PAYMENT_MAKER,
    PAYMENT_APPROVER,
    PAYMENT_RELEASER,
    VENDOR_MAINTAINER,
    PAYMENT_SUPERVISOR,
    FINANCE_MANAGER,
    AUDITOR
}

record SsdRule(
        String id,
        Set<Role> roles,
        int forbiddenCount
) {
    SsdRule {
        Objects.requireNonNull(id);
        if (id.isBlank()) {
            throw new IllegalArgumentException("Rule id is required");
        }

        roles = Set.copyOf(roles);

        if (forbiddenCount < 2 || forbiddenCount > roles.size()) {
            throw new IllegalArgumentException("Invalid SSD threshold");
        }
    }
}

final class SsdViolationException extends RuntimeException {
    SsdViolationException(String ruleId, Set<Role> matchedRoles) {
        super("SSD violated: " + ruleId + "; roles=" + matchedRoles);
    }
}

final class SsdChecker {
    private final Map<Role, Set<Role>> juniorRoles;
    private final List<SsdRule> rules;

    SsdChecker(
            Map<Role, Set<Role>> juniorRoles,
            List<SsdRule> rules
    ) {
        Objects.requireNonNull(juniorRoles);

        var snapshot = new EnumMap<Role, Set<Role>>(Role.class);
        for (Role role : Role.values()) {
            snapshot.put(
                    role,
                    Set.copyOf(juniorRoles.getOrDefault(role, Set.of()))
            );
        }

        this.juniorRoles = Map.copyOf(snapshot);
        this.rules = List.copyOf(rules);

        // Validate the entire hierarchy, including roles not yet assigned.
        authorizedRoles(EnumSet.allOf(Role.class));
    }

    Set<Role> authorizedRoles(Set<Role> assignedRoles) {
        Set<Role> closure = EnumSet.noneOf(Role.class);
        Set<Role> visiting = EnumSet.noneOf(Role.class);

        for (Role role : Set.copyOf(assignedRoles)) {
            expand(role, closure, visiting);
        }

        return Set.copyOf(closure);
    }

    private void expand(
            Role role,
            Set<Role> closure,
            Set<Role> visiting
    ) {
        if (visiting.contains(role)) {
            throw new IllegalArgumentException("Cyclic role hierarchy");
        }

        if (closure.contains(role)) {
            return;
        }

        visiting.add(role);

        for (Role junior : juniorRoles.get(role)) {
            expand(junior, closure, visiting);
        }

        visiting.remove(role);
        closure.add(role);
    }

    void validate(Set<Role> candidateAssignedRoles) {
        Set<Role> authorized = authorizedRoles(candidateAssignedRoles);

        for (SsdRule rule : rules) {
            Set<Role> matched = EnumSet.noneOf(Role.class);
            matched.addAll(authorized);
            matched.retainAll(rule.roles());

            if (matched.size() >= rule.forbiddenCount()) {
                throw new SsdViolationException(
                        rule.id(),
                        Set.copyOf(matched)
                );
            }
        }
    }
}
```

### 8.1. Initializing hierarchy and rules

```java
SsdChecker checker = new SsdChecker(
        Map.of(
                Role.FINANCE_MANAGER,
                Set.of(Role.PAYMENT_APPROVER),
                Role.PAYMENT_SUPERVISOR,
                Set.of(Role.PAYMENT_MAKER)
        ),
        List.of(
                new SsdRule(
                        "SSD-PAYMENT",
                        Set.of(
                                Role.PAYMENT_MAKER,
                                Role.PAYMENT_APPROVER
                        ),
                        2
                ),
                new SsdRule(
                        "SSD-END-TO-END",
                        Set.of(
                                Role.VENDOR_MAINTAINER,
                                Role.PAYMENT_MAKER,
                                Role.PAYMENT_RELEASER
                        ),
                        3
                )
        )
);

// Valid with respect to the two rules above.
checker.validate(Set.of(Role.FINANCE_MANAGER));

// Rejected: FINANCE_MANAGER also authorizes PAYMENT_APPROVER.
checker.validate(Set.of(
        Role.PAYMENT_MAKER,
        Role.FINANCE_MANAGER
));
```

The final call throws `SsdViolationException`. The application must handle this result as a rejected authorization-change request and preserve the old assignments.

### 8.2. Key points of the algorithm

The role collection uses a set structure so a role inherited via two paths is still counted only once. SSD counts distinct roles in the conflict set, not the number of paths in the graph.

The expansion algorithm traverses all inheritance edges before adding the role to the completed set. The `visiting` set detects when a role reappears on the current path, indicating a cycle.

The catalog copies both the map and its inner sets. This prevents another thread from mutating a subset after the checker has been initialized. However, in-memory immutability does not guarantee that assignment data and catalog data in the database were read in the same version.

A rule with `forbiddenCount = 3` is violated as soon as three roles in its set are present. Using `matched.size() > forbiddenCount` would let the exact threshold case slip through; the condition must be `>=`.

### 8.3. Boundaries of the example

`candidateAssignedRoles` must be built from all effective role sources within the scope under check. If a caller only passes direct roles and omits roles from groups, the algorithm cannot detect the missing data on its own.

The example uses an enum to simplify the catalog. For roles stored by ID in a database, verify ID existence, valid scope, and that mappings are not mixed across tenants. Unrecognized roles must not be silently ignored as if they carry no permissions.

The code does not read business history, merge multiple accounts belonging to one person, or revoke tokens. Those responsibilities must be designed in the appropriate layers.

The error message includes the rule ID and role names for internal handling. Admin APIs should control who can see these details rather than exposing the permission catalog to arbitrary callers.

## 9. Correct checks can still fail under concurrent updates

Suppose Lan has no roles yet. Two administrators send two requests at the same time:

```text
Request A: assign PAYMENT_MAKER
Request B: assign PAYMENT_APPROVER
```

If checking and writing are two unprotected steps, the execution sequence can be:

| Step | Request A | Request B |
| --- | --- | --- |
| 1 | Reads empty role set | |
| 2 | | Reads empty role set |
| 3 | Checks adding MAKER: valid | |
| 4 | | Checks adding APPROVER: valid |
| 5 | Writes MAKER assignment | |
| 6 | | Writes APPROVER assignment |

The final state contains both roles. Each individual check was valid against the snapshot it read, yet the combined result violates SSD.

### 9.1. Protecting the unit of change

An illustrative update protocol:

```text
BEGIN

  Verify caller's administrative permissions
  Lock the assignment unit for (subject, scope)
  Read current assignments and valid policy version
  Apply full delta to projected state
  Expand roles and check all SSD rules
  Write assignments along with change version
  Write audit event under consistent mechanism

COMMIT
```

This is pseudocode, not transaction syntax for a specific product.

It can be implemented using appropriate locks, version control, or isolation levels meeting the requirements. The essential point is preventing two changes based on the same old state from both being accepted in a way that creates a forbidden combination.

If using optimistic locking, the write must verify the read version. On conflict, re-read and re-run the SSD check; merely retrying the write while skipping the check will not solve the problem.

### 9.2. Do not lock only existing role rows

Someone with no roles yet may have no rows in the assignments table. A design that only locks existing rows may fail to protect this case.

A lock unit or versioning mechanism covering the subject and scope being updated is needed. A unique constraint such as `(user_id, role_id, scope_id)` only prevents duplicate assignments; it does not forbid two distinct yet conflicting roles.

### 9.3. Policy and hierarchy changes must also be consistent

Locking Lan's assignments is insufficient if another process concurrently alters the hierarchy or SSD thresholds. The checker could accept a state under the old policy while the system has already moved to a new policy.

Workflows must determine which policy version a transaction uses and how it coordinates with publishing new versions. For example, catalog changes may need to wait on an update barrier, validate affected subjects, and be released under a consistent protocol.

A distributed system cannot rely on an in-process lock within one process to protect all other processes. Coordination mechanisms must live at a layer every write path must obey.

## 10. Changing policies on a running system

### 10.1. A new rule can conflict with old assignments

Suppose previously users were allowed to hold both MAKER and APPROVER. The organization decides to enforce SSD starting next operational period.

Adding the rule to the catalog does not automatically fix accounts already holding that combination. Before enforcing, assess existing users and define a transition plan.

An illustrative plan:

1. Finalize rule scope and business owner.
2. Compute current authorized role sets for subjects in scope.
3. Build the conflict list, including direct and indirect grant sources.
4. Decide which role to retain or replace based on actual duties.
5. Apply permission changes along with session and cache handling.
6. Verify the target state before declaring the constraint fully enforced.

During an observe-only phase, the system can detect projected conflicts. Clearly distinguish "detecting" from "preventing": an alert report does not remove existing permissions.

### 10.2. Changing role permissions can break business objectives

A rule forbids a user from simultaneously holding `PAYMENT_MAKER` and `PAYMENT_APPROVER`. Later, someone adds the approval permission directly into the MAKER role.

Formally, the user holds only one role and might not violate an SSD predicate over role names. Yet the objective of separating creation and approval has been broken.

Therefore, design must also protect permission-role mappings. When editing a role's permissions, check whether that role is turning into a bundle containing functions that must remain separated.

A `SUPER_ADMIN` role that does not inherit MAKER or APPROVER yet holds equivalent permissions must also be examined. The limits of a rule over role IDs must be understood clearly, avoiding treating it as sufficient proof covering every business execution path.

### 10.3. Deleting one assignment may not end the permission

If the same role arrives from two sources, deleting one source can still leave the permission intact:

```text
Direct source:           PAYMENT_MAKER
Group finance-legacy:    PAYMENT_MAKER
```

When transitioning a user to APPROVER, evaluate the role set after merging all sources. Do not report success merely because one direct row was deleted.

For asynchronous sync jobs, handle rejected assignments, quarantine states, or remediation workflows explicitly. The system must not silently drop a conflicting role and still report that all requested permissions were synced completely.

## 11. Limitations of SSD that require supplemental design

### 11.1. SSD does not remember who performed a prior step

Lan used to be MAKER and created order `PAY-731`. After transferring departments, Lan has MAKER removed and APPROVER assigned. Current role state has only APPROVER, so it does not violate the role-pair rule.

If Lan goes on to approve `PAY-731` itself, the requirement "creator cannot approve the same order" is still violated.

The approval flow must check subject history on the object, for example:

```text
Approver has permission to approve this order
AND approver is not the person who created the order
AND order is in an approvable state
AND other business conditions are satisfied
```

These conditions must be evaluated at the business execution point. They cannot be inferred solely from current assignments.

### 11.2. SSD does not guarantee enough staff to operate

A combination-ban rule can be satisfied even if no one left in the entire organization has approval rights. Assignment validity and workflow operability are two separate requirements.

Plan ahead for backups, handovers, leave coverage, and incident response per approved procedures. If every staffing shortage leads to granting both roles to the same account, the organization is running an operational path counter to SSD's goal.

### 11.3. SSD does not prevent collusion between multiple subjects

Separating duties reduces the chance that one person completes an entire sensitive chain alone. Two people in two roles can still collude to act improperly.

Business controls, traceability, reviews, and audit evidence protection remain necessary. SSD should not be described as a mechanism that eliminates fraud entirely.

### 11.4. Stale tokens and caches can preserve capabilities of removed roles

When transitioning Lan from MAKER to APPROVER, old tokens may still carry MAKER claims if services rely solely on issued data.

Assignments at the source have only one role, yet real access paths may still accept both old and new capabilities for a window of time.

Determine how to update or invalidate sessions, check permission versions, refresh caches, or bound token lifetimes according to the architecture. If requirements forbid an overlap window, the transition workflow must ensure the old capability is terminated before the new capability is used.

Short lifetimes limit how long stale permissions persist; they do not prove that revocation takes effect immediately.

## 12. Governing the SSD constraints themselves

### 12.1. Who is allowed to edit rules?

If an assignment administrator can delete an SSD rule and then assign conflicting roles, the control boundary depends on that policy-editing permission itself.

Depending on the governance model, it may be necessary to separate policy change requesters, policy approvers, and deployers. Editing hierarchies, permission-role mappings, and group sources must also be placed under matching governance scopes.

This does not mean every organization needs the same number of approval layers. The goal is determining who can alter the conditions protecting separation of duties and how those changes are traced.

### 12.2. Exceptions must reflect true control status

An urgent need may require handling outside normal workflow. If an organization allows SSD exceptions, explicitly define scope, accountable owner, duration, and compensating controls.

Do not accept a forbidden combination and still report that the rule was enforced normally. When an exception is approved, it is a distinct risk-management decision that must remain identifiable.

Temporary permissions must also be examined under policy semantics. If an identity can use temporary permissions to combine two forbidden functions, the fact that the grant later expires does not make the current combination valid.

### 12.3. Audit data must be able to explain decisions

An illustrative rejection record:

```json
{
  "event": "role_assignment_rejected",
  "actor": "iam-admin-12",
  "subject": "user-lan",
  "scope": "tenant-acme",
  "requestedRole": "PAYMENT_APPROVER",
  "reason": "SSD_VIOLATION",
  "ruleId": "SSD-PAYMENT",
  "matchedRoles": [
    "PAYMENT_MAKER",
    "PAYMENT_APPROVER"
  ],
  "policyVersion": "rbac-policy-v12",
  "requestId": "req-731"
}
```

Key fields include the actor making the change, target subject, scope, rule, policy version, and write outcome. Logs must clearly distinguish rejected requests from assignments actually saved.

If partial success within a batch is allowed by the administrative contract, report each item's outcome clearly and ensure no accepted state violates SSD. An atomic batch must preserve the old state when the entire request is rejected.

Authorization information is also data requiring access control. Logs must not contain passwords, access tokens, or credentials used for administration.

## 13. Applied scenario: granting a finance management role

Suppose the system has:

```text
FINANCE_MANAGER inherits PAYMENT_APPROVER
PAYMENT_SUPERVISOR inherits PAYMENT_MAKER

SSD-PAYMENT:
  roles = {PAYMENT_MAKER, PAYMENT_APPROVER}
  forbiddenCount = 2
```

User Minh is currently assigned `PAYMENT_SUPERVISOR` via group `payment-ops`. An administrator wants to add `FINANCE_MANAGER`.

Reading only direct assignments might suggest Minh has no payment role and allow the grant. Comparing only the two senior role names can likewise miss the conflict.

Full evaluation:

```text
Role from group:
  PAYMENT_SUPERVISOR

New role:
  FINANCE_MANAGER

After inheritance:
  PAYMENT_SUPERVISOR
  PAYMENT_MAKER
  FINANCE_MANAGER
  PAYMENT_APPROVER

Intersection with SSD set:
  PAYMENT_MAKER
  PAYMENT_APPROVER

Result:
  reject request to add FINANCE_MANAGER
```

If Minh genuinely moves to the new function, the workflow must determine removal from the old group, other MAKER sources, active sessions, and orders Minh created. Deleting only a direct role does not handle roles coming from a group.

Scenarios to demonstrate during implementation:

| Scenario | Expected outcome |
| --- | --- |
| User with no roles is assigned MAKER alone | Accepted if other administrative conditions are valid |
| User holding MAKER is assigned APPROVER in the same scope | Rejected |
| User holding PAYMENT_SUPERVISOR is assigned FINANCE_MANAGER | Rejected after evaluating inheritance |
| Assigning a role that inherits two forbidden roles is requested | Rejected |
| A role appears along two inheritance paths | Counted only once |
| Batch adding two conflicting roles | Rejected per atomic contract |
| Two concurrent requests adding two conflicting roles | Must not combine into a violating final state |
| Adding hierarchy edge causes existing users to conflict | Change must go through affected-population check |
| Switching MAKER to APPROVER while old tokens remain | Must handle old capabilities per revocation requirements |
| Person who once created orders now holds APPROVER | Approval flow still checks creator if business rules require |

The table describes design boundaries; it is not test run output from a specific application.

## 14. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| SSD means not using two roles at once | SSD blocks authorized role combinations; role activation belongs to a different mechanism |
| Having MFA means holding both roles is fine | MFA verifies identity; it does not resolve duty conflicts |
| Checking directly assigned roles is enough | Must check roles authorized through inheritance and all actual grant sources |
| forbiddenCount = 2 means holding two roles is allowed | In this lesson's model, two or more roles is already forbidden |
| Every set-based rule can be replaced by mutually exclusive pairs | A rule allowing two of three roles has different semantics than pairwise bans |
| Having a user-role unique constraint is enough | It only prevents duplicate rows, not conflicting role combinations |
| Removing old role and granting new role prevents self-approval | Still must check transaction history and old capabilities in sessions/tokens |
| Adding an SSD rule automatically fixes old data | Existing assignments must be assessed and remediated |
| A single role is always safe | A role can inherit or bundle capabilities that need separation |
| Sync jobs only need to alert after granting | Alerting after grant is not equivalent to preventing conflicting states |

## 15. Key takeaways

SSD sets limits on combinations of roles a user is authorized to hold within policy scope. A constraint must specify the conflicting role set, the forbidden threshold, and the subject and scope being evaluated.

Authorization-granting decisions must use the post-change state, including inherited roles and all relevant grant sources. Check correctness is preserved only when reads, checks, and writes coordinate consistently with assignment, hierarchy, and policy updates.

SSD supports separation of duties, yet still requires transaction history controls, tracking human identities across multiple accounts, workload capability controls, and effective revocation at enforcement points. These boundaries determine whether the system truly separates subject capabilities as business rules demand.

## References

- [NIST CSRC — Separation of Duty](https://csrc.nist.gov/glossary/term/separation_of_duty): general definition of separation of duty.
- [NIST CSRC — RBAC FAQ](https://csrc.nist.gov/projects/role-based-access-control/faqs): RBAC components and the distinction between SSD and DSD.
- [Sandhu, Ferraiolo, and Kuhn — The NIST Model for Role-Based Access Control: Towards a Unified Standard](https://tsapps.nist.gov/publication/get_pdf.cfm?pub_id=916402): constraint model and relationship to role hierarchy.
- [Ferraiolo et al. — Proposed NIST Standard for Role-Based Access Control](https://www.comp.nus.edu.sg/~tankl/cs5322/readings/nistrbac.pdf): paper describing SSD in terms of role sets, thresholds, and related administrative functions.
