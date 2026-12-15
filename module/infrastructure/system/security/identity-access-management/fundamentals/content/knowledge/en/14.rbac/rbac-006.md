# Dynamic separation of duties — Dynamic separation of duties in RBAC

## 1. The problem: one person has multiple capabilities but must not use all of them at once

An internal system has two roles:

- `PAYMENT_INITIATOR`: creates and submits payment orders.
- `PAYMENT_APPROVER`: reviews and approves submitted payment orders.

Lan is trained to perform both jobs, helping the operations team cover shifts during staffing shortages. However, the organization wants to control how these capabilities are used. Two requirements must be distinguished:

1. A single working session must not activate both roles simultaneously.
2. The creator of an order must not self-approve that same order, even by switching sessions or accounts.

The first requirement is an example of Dynamic Separation of Duties, abbreviated DSD, under an RBAC model based on roles activated in a session. The second requirement requires checking the relationship between the actor and each order's history. Both requirements can be implemented together, yet neither replaces the other.

NIST describes the DSD component of RBAC in terms of relations over roles activated within a session; the Static Separation of Duty component instead places relations on assigning roles to users. Source: [NIST RBAC — FAQs](https://csrc.nist.gov/projects/role-based-access-control/faqs).

DSD is useful when an organization wants the flexibility of assigning multiple duties to one person while still controlling combinations of permissions in active use. It must connect to session management, backend permission checks, role lifecycles, and auditing to be effective in practice.

## 2. Assigned roles differ from activated roles

### 2.1. Three datasets to keep separate

In this example:

```text
authorizedRoles(Lan) = {
    PAYMENT_INITIATOR,
    PAYMENT_APPROVER,
    PAYMENT_VIEWER
}

activeRoles(session-01) = {
    PAYMENT_INITIATOR,
    PAYMENT_VIEWER
}
```

`authorizedRoles` are the roles Lan is allowed to use within the defined scope. In a flat model, this set can come from directly assigned roles. If hierarchies, groups, or other grant mechanisms exist, how authorized roles are derived must be stated clearly.

`activeRoles` is the set of roles actually activated in a specific session. Having a role in the authorized set does not mean it is already activated.

Session permissions are derived from activated roles under the application's permission model. For example:

```text
PAYMENT_INITIATOR -> payment:create, payment:submit
PAYMENT_APPROVER  -> payment:approve
PAYMENT_VIEWER    -> payment:read
```

If Lan's session only activates INITIATOR and VIEWER, the backend must not permit `payment:approve` simply because APPROVER is in Lan's assigned role profile.

Foundational NIST literature explains role activation and requires operations to be authorized by an active role. Source: [Role-Based Access Control: Features and Motivations, Section 2.4](https://tsapps.nist.gov/publication/get_pdf.cfm?pub_id=916537).

### 2.2. Subset condition

A fundamental condition is:

```text
activeRoles(session) ⊆ authorizedRoles(user, scope)
```

In a multi-tenant application, `scope` must be stated explicitly. Lan may be an APPROVER in tenant A and only a VIEWER in tenant B. Do not use an identically named role in another tenant as evidence permitting activation.

A client sending `activeRole=PAYMENT_APPROVER` is merely a role-selection request. The backend must verify identity, permission to use the role, scope, and constraints before accepting.

### 2.3. DSD does not force every session to have only one role

A session can activate INITIATOR and VIEWER simultaneously if that combination is valid. DSD restricts combinations defined by policy as conflicting; it does not forbid all multi-role combinations by default.

If a product chooses a single-role-at-a-time design, that is a simplification of active state. The selected role and the actual permissions it confers still need checking.

## 3. Distinguishing SSD, session-based DSD, and per-transaction separation

| Mechanism | Target constrained | Lesson example | What it does not guarantee by itself |
| --- | --- | --- | --- |
| Static Separation of Duties, SSD | Whether a user may be assigned or authorized conflicting roles | Disallow granting both INITIATOR and APPROVER to the same user in a defined scope | Two accounts for one person bypassing if corresponding identity controls are missing |
| Session-based DSD in RBAC | Combination of roles activated in one session | May hold both roles, but cannot activate both at once in the same session | Does not automatically forbid using two sessions or switching roles over time |
| Per-transaction or history-based separation | Who performed which step on which object | Creator of payment-204 cannot approve payment-204 | Approver must still hold permissions and valid scope |
| Two-person rule | Distinctness between accountable actors | Order requires creator and approver to be two verified distinct people | Does not eliminate all possibility of collusion between two people |

In access control literature, the term dynamic SoD can also be used more broadly for access-time controls, including two-person rules and history-based constraints. NIST IR 7316 describes these forms. Therefore, when designing or purchasing a product, specify the exact scope rather than just writing "supports DSD." Source: [NIST IR 7316, Section 5.2.2](https://tsapps.nist.gov/publication/get_pdf.cfm?pub_id=50886).

This lesson uses "session-based DSD" for active-role constraints and "per-transaction separation" for conditions based on an object's history. This phrasing avoids confusing two different pieces of evidence.

### 3.1. A scenario beyond session-based DSD

```text
Lan's session S1:
    activeRoles = { PAYMENT_INITIATOR }
    Lan creates payment-204.

Lan's session S2:
    activeRoles = { PAYMENT_APPROVER }
    Lan requests approving payment-204.
```

Each session individually lacks a conflicting role pair. Thus, checking active roles per session alone will not catch Lan self-approving an order she created.

Even if Lan closes S1 and then uses S2, the issue remains. If the goal is two independent people, the backend must compare the current actor against the order creator or against the set of people excluded from the approval step.

One could add a constraint forbidding the same user from activating both duties across all open sessions. That is a broader control scope than per-session DSD, and still does not replace transaction history when a user performs steps at different times.

## 4. Representing DSD constraints

### 4.1. Role set and conflict threshold

A constraint can be written as a pair:

```text
(roleSet, threshold)
```

Where the number of active roles belonging to `roleSet` must be less than `threshold`:

```text
|activeRoles(session) ∩ roleSet| < threshold
```

The threshold is the count at which exclusion begins, not the maximum allowed role count. With a two-role set and threshold 2, a session can activate at most one role from that set.

This representation is based on the DSD definition in the proposed RBAC standard paper by Ferraiolo et al. Source: [Proposed NIST Standard for Role-Based Access Control, Definition 4](https://ecs.syr.edu/faculty/chin/assurance/readings/rbac/standard.pdf).

Example application policy:

```yaml
constraintId: payment-duty-conflict
roleSet:
  - PAYMENT_INITIATOR
  - PAYMENT_APPROVER
threshold: 2
scope: SESSION_WITHIN_TENANT
```

The YAML above merely illustrates an application configuration, not a mandatory standard schema from NIST or an IAM vendor.

| Active roles in session | Roles intersecting conflict set | Outcome |
| --- | --- | --- |
| No roles | 0 | Does not violate this constraint |
| INITIATOR | 1 | Valid |
| APPROVER | 1 | Valid |
| INITIATOR, VIEWER | 1 | Valid |
| INITIATOR, APPROVER | 2 | Violation |
| INITIATOR, APPROVER, VIEWER | 2 | Violation |

A session with no roles may not violate DSD yet still cannot perform operations requiring permissions. DSD checks and operational permission checks are two distinct conditions.

### 4.2. Not every constraint is pairwise mutual exclusion

Suppose a workflow has INITIATOR, REVIEWER, and RELEASER. The organization wants to forbid one session from having all three duties, while allowing any two-role combination.

```text
roleSet = { INITIATOR, REVIEWER, RELEASER }
threshold = 3
```

This policy permits `{INITIATOR, REVIEWER}`. Converting it into three pairwise exclusion rules would allow only one role from the trio, which is stricter than the original requirement.

Conversely, a threshold-3 constraint still allows one session to both initiate and review if those two roles are allowed active together. Configurations must be checked against specific control objectives.

### 4.3. Check all applicable constraints

One role can belong to multiple conflict sets. When activating roles, all constraints relevant to the scope and proposed state must be checked.

Do not stop at the first rule that looks valid. To accept a new active role set, every mandatory constraint must be satisfied.

Also distinguish "policy is validly configured and has no constraints" from "failed to load policy." A policy-loading failure must never silently turn into an empty list that allows every combination.

## 5. Activation and role-switching workflow

### 5.1. Activation is a change in authorization state

A conceptual flow:

```mermaid
flowchart TD
    A["Receive request to change active roles"] --> B["Verify actor, session, and tenant"]
    B --> C["Read authorized roles and applicable policy"]
    C --> D["Build proposed active role set"]
    D --> E{"Valid subset and satisfies all DSD?"}
    E -->|No| F["Reject, preserve old state, log result"]
    E -->|Yes| G["Save state and increment version consistently"]
    G --> H["Business requests use current effective role context"]
```

The backend needs to enforce which session belongs to which actor. A user must not pass another person's session ID and select roles for that session.

If a request replaces the entire active role set, validate the full replacement set. If a request only adds one role, construct the proposed set from current state plus the new role, and validate before saving.

### 5.2. Switching duties is not adding permissions

Suppose the current state is:

```text
{ PAYMENT_INITIATOR, PAYMENT_VIEWER }
```

Adding APPROVER would violate the constraint. If business rules allow duty switching, a replacement request can propose:

```text
{ PAYMENT_APPROVER, PAYMENT_VIEWER }
```

The backend evaluates and saves the entire new set as one consistent change. Do not implement this by activating APPROVER first and then planning to deactivate INITIATOR in a subsequent step that could fail.

Products may also require users to finish open work, enter a reason, or re-authenticate before switching to a sensitive duty. Supplemental conditions must be specified separately; DSD on its own does not dictate when MFA is mandatory.

### 5.3. The UI only reflects backend decisions

The UI can show the current duty and why a role cannot be activated. However, hiding an option does not replace API-level checks.

Two browser tabs can share the same session cookie. Selecting APPROVER in a second tab does not necessarily create an independent RBAC session. The design must define clearly how tabs, application sessions, and activation contexts are bound.

Do not use a JavaScript variable as the source of truth for active roles. Every protected request needs a role context verified by the backend under the system's mechanism.

## 6. Java example: validating a proposed active role set

The example below uses a flat role model. Role sets have already been resolved by the backend for the right user, tenant, and permission version. The function only checks subset validity and DSD constraints; it does not implement authentication, session storage, role hierarchy, or concurrent persistence.

```java
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class DsdPolicy {

    public record Constraint(
            String id,
            Set<String> roles,
            int threshold) {

        public Constraint {
            Objects.requireNonNull(id, "id");
            roles = Set.copyOf(roles);

            if (id.isBlank()
                    || threshold < 2
                    || threshold > roles.size()) {
                throw new IllegalArgumentException(
                        "Invalid DSD constraint");
            }
        }
    }

    public static Set<String> validate(
            Set<String> authorizedRoles,
            Set<String> proposedActiveRoles,
            List<Constraint> constraints) {

        Set<String> authorized = Set.copyOf(authorizedRoles);
        Set<String> proposed = Set.copyOf(proposedActiveRoles);
        List<Constraint> applicable = List.copyOf(constraints);

        if (!authorized.containsAll(proposed)) {
            throw new SecurityException(
                    "Role activation is not authorized");
        }

        for (Constraint constraint : applicable) {
            long activeCount = proposed.stream()
                    .filter(constraint.roles()::contains)
                    .count();

            if (activeCount >= constraint.threshold()) {
                throw new SecurityException(
                        "DSD constraint violated");
            }
        }

        return proposed;
    }
}
```

The code uses Java 17 records and returns an immutable set. Invalid configuration throws an error; callers must translate errors into denial behavior or appropriate service errors, never catching exceptions and proceeding with a client-sent role set.

Example declaration:

```java
var authorized = Set.of(
        "PAYMENT_INITIATOR",
        "PAYMENT_APPROVER",
        "PAYMENT_VIEWER");

var constraint = new DsdPolicy.Constraint(
        "payment-duty-conflict",
        Set.of("PAYMENT_INITIATOR", "PAYMENT_APPROVER"),
        2);

var accepted = DsdPolicy.validate(
        authorized,
        Set.of("PAYMENT_APPROVER", "PAYMENT_VIEWER"),
        List.of(constraint));
```

Expected results for the example data:

| Proposed set | Outcome |
| --- | --- |
| APPROVER, VIEWER | Returns immutable proposed set |
| INITIATOR, APPROVER | Rejected due to DSD violation |
| SECURITY_ADMIN | Rejected because not in authorizedRoles |
| No roles | Valid with respect to constraint, but has no business permissions from these roles |

### 6.1. Responsibility boundaries of the function

The function does not know whether `authorizedRoles` is still effective. The backend is responsible for fetching the right authoritative role set, not taking it from an unverified payload.

The function also does not know whether APPROVER was assigned in the current tenant. Do not pass a merged role set from all tenants and assume the subset check resolved scope.

If hierarchy is used, specify clearly whether constraints evaluate directly activated roles or a separately modeled effective set. Do not arbitrarily add inheritance closure to the code and call it the same policy.

### 6.2. A pure function does not make state persistence atomic

Two requests may call the function concurrently using stale session snapshots. Each call being valid against the data it saw does not guarantee the final state in the session store is valid.

A conceptual persistence flow:

```text
begin transaction or equivalent mechanism:

    session = loadSessionForUpdate(trustedSessionId)
    require session belongs to allowed actor and tenant
    require session is still valid
    require expectedVersion matches session.version

    authorization = loadRequiredRoleAuthorization(actor, tenant)
    policy = loadRequiredDsdPolicy(tenant)

    proposed = buildProposedState(session.activeRoles, request)
    accepted = DsdPolicy.validate(
        authorization.roles,
        proposed,
        policy.constraints
    )

    save session with:
        activeRoles = accepted
        version = version + 1
        policyRevision = policy.revision

commit
```

This is pseudocode, not a multi-system transaction implementation. If role assignments and policies live outside the session database, consistent mechanisms or bounded staleness controls are required for those sources.

Locks, compare-and-set, or version checks can be used depending on the session store's capabilities. Locking inside one JVM is insufficient if multiple instances write state concurrently. Every path updating active roles must obey the same invariant.

## 7. Race conditions, stale tokens, and in-flight requests

### 7.1. Two activations reading the same old state

Suppose a session has not yet activated conflicting roles:

```text
R1 reads activeRoles = {}
R2 reads activeRoles = {}

R1 checks adding INITIATOR: valid on R1's snapshot.
R2 checks adding APPROVER: valid on R2's snapshot.
```

If subsequent writes append roles without re-evaluating against the shared state, the session can end up with both INITIATOR and APPROVER.

If writes overwrite the entire set, a lost update may occur instead of both roles appearing. Thus the exact failure mode depends on storage mechanics; the common thread is that checks on stale snapshots cannot justify new states.

Version checks must force competing requests to re-read and re-evaluate, or return an error for the client to refresh. Do not retry by merely re-writing the old check result.

### 7.2. Tokens reflecting an earlier activation

Suppose the system issues token T1 containing INITIATOR. After switching duties, the backend issues T2 containing APPROVER. If T1 continues to be accepted independently until it expires, the user can keep sending requests with both permission contexts.

This does not automatically mean the same thing across all designs. If T1 and T2 are independent sessions and policy constrains each session individually, each session may still satisfy DSD. If both represent the same session where the product promises only one current active role set, accepting stale T1 can break that promise.

You can bind tokens to a checked session and activation version, use appropriate revocation mechanisms, or choose a different context model. Short-lived tokens only reduce a delay window; they do not automatically invalidate the old context immediately upon role switch.

Design examples must state clearly:

```text
Session S, version 17: INITIATOR
Duty switch succeeds.
Session S, version 18: APPROVER

Request carrying activationVersion 17:
    handle per published stale-context rule;
    if requirement demands current state only, it must be rejected.
```

Do not trust an activation version just because the client sends a number. It must be bound to a verified context and checked against the authoritative state source.

### 7.3. Switching roles does not undo already-permitted side effects

A request creating an order may already have been permitted before the session switched to APPROVER. Changing active roles does not automatically roll back in-flight requests or cancel committed effects.

If business requirements demand that no two sensitive duties execute concurrently, model execution boundaries, locks, or task conditions explicitly. Active role constraints at decision time do not automatically manage every running task.

For anti-self-approval requirements, transaction history must still be checked regardless of whether creation and approval requests run sequentially or concurrently.

## 8. Adding per-transaction separation of duties

### 8.1. Evaluating on the right order and right person

For payment-204, the system can store:

```text
payment_id: payment-204
tenant_id: tenant-a
created_by_person_id: person-lan
status: SUBMITTED
content_revision: 5
version: 12
```

When approving, illustrative conditions are:

```text
actor is authenticated
AND allowed tenant matches the order's tenant
AND active roles provide payment:approve
AND activation context is still accepted
AND status is SUBMITTED
AND actor.personId differs from createdByPersonId
AND order version satisfies write condition
```

The two-person rule is a form of SoD described by NIST: the person performing the later step must differ from the person who performed the earlier step per policy. Source: [NIST Glossary — Separation of Duty](https://csrc.nist.gov/glossary/term/separation_of_duty).

Here, `personId` is a system-managed internal identifier, not an arbitrary client-declared field. If policy only requires two distinct accounts, user ID may be the criterion. If policy requires two distinct humans, Lan's two accounts must be recognized as the same person via corresponding identity governance mechanisms.

### 8.2. Conditional writes

An illustrative SQL statement:

```sql
UPDATE payment_orders
SET status = 'APPROVED',
    approved_by_person_id = :verified_person_id,
    version = version + 1
WHERE id = :payment_id
  AND tenant_id = :authorized_tenant_id
  AND status = 'SUBMITTED'
  AND created_by_person_id <> :verified_person_id
  AND version = :expected_version;
```

Identity and tenant parameters must come from a verified context. This statement does not replace verifying permissions, active roles, or approval limits. It illustrates keeping certain object conditions at the write boundary.

Zero updated rows can happen for several reasons. The backend must respond according to the API contract without leaking information beyond authorized permissions.

If participation history is more complex than "creator"—for example, whoever edited the payout bank account cannot approve either—a suitable participant/history model is needed. A single `createdBy` comparison will not cover that requirement.

### 8.3. Approval must bind to the approved content

Suppose Minh approves an order with a specific amount and recipient. Then Lan edits the recipient. If the system keeps the old approval without checking conditions, two people participated in the workflow without necessarily agreeing on the same final content.

In the example design, approval decisions can be bound to content revision, invalidating related approvals when protected content changes. How resets or re-approval requests work must be defined by workflow policy.

Likewise, two approvals by the same person must not count as two independent people if the requirement is two distinct approvers. Prevent duplicate writes by actor and approval step while handling concurrent requests.

DSD managing role combinations does not replace recording this business evidence.

## 9. Hierarchy, direct permissions, and bypass paths

### 9.1. A composite role can bundle both duties

Suppose later there is a role:

```text
FINANCE_SUPERVISOR
    -> has payment:create
    -> has payment:submit
    -> has payment:approve
```

If constraints only list INITIATOR and APPROVER, a session activating FINANCE_SUPERVISOR alone might not violate role-name counting, yet still possess both capabilities the organization wants separated.

This is not evidence that the DSD formula is wrong. It shows role engineering and constraints fail to reflect duty objectives.

Choose an appropriate design: avoid conflicting composite roles, add constraints, define effective duties, or enforce constraints on transactions. Whichever option is chosen must also be checked together with permission inheritance and scope.

### 9.2. Do not use all assigned roles to compute session permissions

A classic implementation bug:

```text
UI displays active role = INITIATOR.

Backend fetches all roles from Lan's profile:
    INITIATOR + APPROVER + VIEWER.

Backend unions permissions of all three roles.
```

In that case, the role selector only changes the UI. DSD does not control the permission set actually used.

Enforcement points must receive the real activation context and compute permissions under the published model. If the application supports directly assigned permissions or another grant mechanism, explicitly define how they interact with duty constraints.

### 9.3. Internal endpoints and administrative accounts

Admin APIs, batch imports, or background jobs can inadvertently bypass controls if only user-facing controllers check separation of duties.

For instance, an "edit order status" endpoint allowing a direct switch to APPROVED defeats the approval workflow unless equivalent policy applies to that operation.

If an emergency mechanism exists, model it as a separate permission and workflow with explicit scope, conditions, and audit trails. Do not put an `if admin then allow` branch everywhere and still claim every order requires two people.

This is a product policy choice; control reports must state accurately which cases are enforced or exempted.

## 10. Permission lifecycle, workloads, and operations

### 10.1. Role revocation and constraint changes

When Lan has APPROVER revoked, not only the role list screen must change. Existing sessions, tokens, or activation contexts must be handled per defined validity requirements.

If a new policy forbids a combination currently activated in an existing session, the system needs rules for re-evaluation, dropping the role, closing the context, or rejecting related operations. Checking constraints only at session creation misses mid-lifecycle changes.

Required freshness and distribution mechanisms are architectural decisions. Measure committed limits; do not infer immediate effect solely from writing new data into the IAM store.

### 10.2. Workloads acting on behalf of users

A job may create an order at Lan's request, with the service account as the identity calling the database. If every order records the creator as the service account, checking "creator differs from approver" may fail to recognize Lan behind both steps.

Distinguish at minimum:

- Executing workload identity.
- Verified business actor or requester.
- Represented user, if delegated.
- Evidence or grant permitting task execution.

Policy must define which relationships count as conflicting. Do not automatically treat two different services as two independent humans. If the product accepts automated machine approval, label it accurately as an automated workflow with its own conditions.

### 10.3. DSD, temporary privileges, and MFA have different goals

Permissions granted for a short window reduce privilege lifetime. MFA strengthens authentication evidence. DSD controls combinations of duties used within the chosen scope.

A person can pass MFA and activate temporary privileges yet still be the creator of the order needing approval. Thus, those two mechanisms do not prove the two-person requirement has been met.

Conversely, a session satisfying DSD does not prove the user meets the authentication assurance level needed for a sensitive operation.

## 11. Auditing and verification matrix

### 11.1. Recording activation state and business decisions

Illustrative role-switch event:

```text
event_type: ACTIVE_ROLES_CHANGED
actor_id: internal-user-reference
person_id: internal-person-reference
session_reference: opaque-session-reference
tenant_id: tenant-a
previous_active_roles: [PAYMENT_INITIATOR, PAYMENT_VIEWER]
new_active_roles: [PAYMENT_APPROVER, PAYMENT_VIEWER]
previous_version: 17
new_version: 18
policy_revision: payment-dsd-v4
result: SUCCESS
correlation_id: request-reference
```

This is an illustrative schema. A session reference for correlation should not be a cookie or secret usable for session hijacking. Do not log access tokens, passwords, or sensitive order contents just to trace role activation.

Link activation events with approval decisions and order update outcomes when investigating. One successful APPROVER activation does not prove all subsequent orders were approved properly.

Rejections can use internal reason codes like `DSD_CONFLICT`, `ROLE_NOT_AUTHORIZED`, `STALE_ACTIVATION`, or `SAME_PERSON_AS_INITIATOR`. External error messages do not necessarily expose full policy details.

### 11.2. Scenarios to test

The table below gives verification criteria for future implementation, not a test report from a running application:

| Scenario | Outcome to prove |
| --- | --- |
| User holds both INITIATOR and APPROVER but activates only INITIATOR | Gets permissions of current duty, does not automatically get approval rights |
| Activate INITIATOR with VIEWER | Permitted if all applicable constraints are satisfied |
| Add APPROVER while INITIATOR is active | Blocked if proposed set contains both |
| Replace INITIATOR with APPROVER | State transitions under conditions, with no policy-violating intermediate state |
| Activate role outside authorized set | Denied |
| Activate role assigned in a different tenant | Does not bypass scope |
| Constraint with three roles and threshold 3 | Allows two, denies three per configuration |
| One role belongs to multiple constraints | All related constraints checked |
| Two concurrent activation requests | Persisted state and issued context preserve invariants |
| Token carries old activation version | Handled per context validity policy |
| Two tabs share one session | Does not assume two independent role states unless backend is designed for it |
| Same person creates and approves across two sessions | Blocked by transaction rule if two distinct humans required |
| Two accounts mapped to same personId | Not counted as two people under person-based policy |
| Composite role carries both permissions | Separation objective not bypassed merely via different role name |
| Role revoked or constraint changed | Existing sessions handled within required validity limits |
| Order content modified after approval | Old approval does not apply improperly to new content |
| Background job runs on behalf of user | Preserves actor and corresponding separation conditions |
| Required policy fails to load | Does not silently open all role activations |
| Admin endpoint changes status directly | Enforces designed permissions and workflow |

Testing policy functions verifies counting and subset logic. Integration tests across session stores, tokens, and APIs demonstrate end-to-end enforcement.

Positive cases are also needed to prove users can still complete legitimate work. A mechanism that always denies activation fails DSD's operational goal.

### 11.3. Limits of evidence

Two people with valid roles can still collude improperly. Separation of duties reduces the likelihood that one subject completes an entire sensitive chain alone within designed scope; it is not absolute proof that every business decision is sound.

Logs only support detection and investigation. If an API allows self-approval against policy, logging the event afterward does not replace the preventive control needed before the side effect.

## 12. Design exercise

A payment system currently allows users to hold multiple roles. On every login, the API bundles all of the user's permissions into a token. The UI has a toggle for "acting as initiator" or "acting as approver," but the selection is stored only in local storage.

The organization adds two requirements:

1. Within one session, initiator and approver duties must not be active simultaneously.
2. An order must be approved by someone different from the creator, even if the creator uses an admin account.

Redesign the following parts:

- Authorized role set, active role set, and tenant scope.
- DSD constraint, threshold meaning, and state-change API.
- Versioning mechanism and handling of two concurrent activation requests.
- How old tokens or contexts are invalidated per product requirements.
- Which identifier is used to know two accounts belong to the same person.
- Backend approval conditions, concurrent write control, and handling content changes.
- Actor recorded when a workload acts on a user's behalf.
- Audit events and test scenarios showing both requirements are enforced.

An adequate solution must identify both the active-role control point and the order-history control point. Simply adding a role-switch button does not produce effective DSD; merely forbidding two roles in one session does not prove the two-person rule on a transaction.
