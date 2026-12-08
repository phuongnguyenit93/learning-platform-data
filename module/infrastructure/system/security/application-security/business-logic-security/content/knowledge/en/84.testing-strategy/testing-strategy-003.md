# Authorization matrix tests

## 1. Lesson objective

In the **Testing Strategy** chapter of the business logic security curriculum, authorization matrix tests are tests that compare actual system behavior against a predefined permission matrix. Each row answers a concrete question: **is this subject allowed to perform this action on this object, in this context?**

A purchase-request approval API might correctly check the `APPROVER` role yet still allow a user to approve their own request, approve a request belonging to another company, or approve above their limit. These are business logic flaws that testing with only an "admin" account and a "user" account is unlikely to catch.

After this lesson, you will be able to:

- Translate business rules into a permission matrix with clear expected outcomes.
- Design test data that distinguishes role, owner, tenant, state, and limits.
- Write parameterized tests in Java/JUnit for both allowed and denied cases.
- Inspect post-request data and side effects instead of looking only at HTTP status codes.
- Extend the matrix for permission changes, request replays, and concurrent operations.

The purchasing rules below are **a hypothetical policy for this lesson**, not a mandatory policy for every system. When applying this approach, the development team must agree on the policy with the business owner before selecting expected outcomes.

## 2. Permission matrices need more dimensions than roles

A decision can be represented as:

```text
decision = authorize(subject, action, resource, context)

subject  = identity, account status, membership, set of roles
action   = view, edit line items, submit for approval, approve
resource = tenant, owner, state, monetary value, object version
context  = verified active tenant, timestamp, invocation channel
```

Not every system uses every attribute. What matters is that every meaningful condition in the policy appears in the corresponding test cases.

| Test dimension | Question to answer | Bugs missed if only roles are checked |
| --- | --- | --- |
| Authentication | Does the caller have a valid identity? | Endpoint accepts unauthenticated requests |
| Role | Does the caller have capability for the action? | Read-only user can call the approval API |
| Object relationship | Was this request created by the caller? | Editing a colleague's request; self-approving own request |
| Tenant | Do subject and object belong to the same authorized scope? | Approving another organization's request |
| State | Is the action valid at the current step? | Approving directly from a draft |
| Business attributes | Is the limit sufficient for the current value? | Low-limit user approves a large transaction |
| Data fields | Which attributes is the caller allowed to change? | Injecting `approvedBy` or tampering with finalized price |
| Point in time | Are permissions and data still valid at execution time? | Using revoked permissions or stale data |
| Execution channel | Is the same action protected consistently across REST, batch, and jobs? | REST is blocked while import still bypasses permissions |

OWASP describes using an authorization matrix as input for automated testing instead of maintaining ad-hoc access tests. This lesson extends that organization with a business example featuring owner, tenant, and state. [OWASP Authorization Testing Automation](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Testing_Automation_Cheat_Sheet.html).

### 2.1. Distinguishing three reasons a request is not executed

**Authentication failure** means a valid subject has not been identified. **Authorization failure** means the subject is known but is not permitted to perform the action on the object. **Unmet business condition** means the subject has the appropriate capability, but the object or command is not in a state allowing execution.

For example, an approver attempting to approve another tenant's request is an authorization failure. A valid approver attempting to re-approve an already approved request may hit a state conflict. Both produce a `DENY` result in the "may this execute?" matrix, yet the API layer may return different error codes.

Therefore, if a policy function returns only `boolean`, do not use `false` alone to infer every HTTP status code. The API contract must define how rejection reasons map while avoiding disclosing objects the caller is not allowed to know about.

## 3. Building a sample policy for a purchasing flow

### 3.1. Object and lifecycle

A `PurchaseRequest` has the fields:

```text
id, tenantId, requesterId, state, totalVnd,
approvedBy, approvedAt, version
```

In the example, money is stored as integer VND. `totalVnd` is calculated by the server from line-item data and valid prices; an arbitrary total sent by the caller is never used as the basis for approval.

Main flow:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> DRAFT: Owner edits line items
    DRAFT --> SUBMITTED: Owner submits for approval
    SUBMITTED --> APPROVED: Approver different from owner, sufficient limit
    APPROVED --> [*]
```

Within the scope of this lesson, after submission, line items and total amount cannot be edited. If a product includes a return-for-edits feature, add a dedicated state and rules rather than implicitly allowing edits in `SUBMITTED`.

### 3.2. Roles granted per tenant

| Role | Permissions in the example |
| --- | --- |
| `REQUESTER` | View own requests; edit line items and submit while `DRAFT` |
| `APPROVER` | View requests in the same tenant; approve valid requests created by others, within limit |
| `AUDITOR` | View requests in the same tenant; does not perform state-changing business commands |
| `TENANT_ADMIN` | View requests in the same tenant; membership administration is outside the example and does not implicitly grant approval rights |

Roles are a set. One person may be both `REQUESTER` and `APPROVER`. Role permissions must not override the constraint prohibiting self-approval.

`tenantId` in the subject context must come from server-verified identity and membership. Users may choose a tenant to work in, but that selection is valid only if the server verifies membership; a self-declared header or JSON field is not proof of authorization.

### 3.3. Conditions that must hold

Let `s` be the subject and `r` be the purchase request. The condition to execute `APPROVE` in the example is:

```text
authenticated(s)
AND enabled(s)
AND activeMembership(s, r.tenantId)
AND hasRole(s, r.tenantId, APPROVER)
AND s.userId != r.requesterId
AND r.state == SUBMITTED
AND 0 < r.totalVnd <= s.approvalLimitVnd
```

After a successful approval, invariants that must hold include:

- The recorded approver is different from the request creator.
- The decision used the total amount and version actually approved by the transaction.
- There is one valid state transition for this approval.
- The corresponding business event is created only for the committed state transition.

For a rejected command, state, total amount, approver, version, and business side effects must remain unchanged. The system may still create an audit record for the rejection; that security record is distinct from the `PurchaseApproved` event.

Default-deny and per-request permission checks guide the design of test cases, including cases lacking an appropriate role. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

## 4. From policy to test matrix

### 4.1. Intentional fixture design

Use at least two tenants and two users sharing the same role within one tenant. With only one user per role, tests struggle to detect horizontal access between peers with the same privileges.

| Symbol | Data |
| --- | --- |
| `alice` | `REQUESTER` in `tenant-a`; owner of the sample requests |
| `bob` | `REQUESTER` in `tenant-a`; not the owner of the sample requests |
| `carol` | `APPROVER` in `tenant-a`; limit 50,000,000 VND |
| `dora` | `AUDITOR` in `tenant-a` |
| `erin` | `TENANT_ADMIN` in `tenant-a` |
| `frank` | `APPROVER` in `tenant-b`; limit 50,000,000 VND |
| `draft-a` | Owner `alice`, `tenant-a`, `DRAFT`, total 50,000,000 VND |
| `submitted-a` | Owner `alice`, `tenant-a`, `SUBMITTED`, total 50,000,000 VND |

For `tenant-b`, create an actual request belonging to that tenant during integration testing. Do not just swap in a non-existent ID, because the test might fail due to record-not-found and never traverse the tenant-isolation check.

### 4.2. Baseline matrix

`ALLOW` means the conditions for the action are satisfied within the sample policy scope. `DENY` means the action is not executed; specific HTTP codes are not yet prescribed.

| ID | Subject | Object/context | Action | Expected | Condition tested |
| --- | --- | --- | --- | --- | --- |
| M01 | Unauthenticated | `draft-a` | `READ` | DENY | Identity required |
| M02 | `alice`, REQUESTER | Own `draft-a` | `READ` | ALLOW | Owner can view |
| M03 | `bob`, REQUESTER | Alice's `draft-a` | `READ` | DENY | Block horizontal read |
| M04 | `alice`, REQUESTER | `draft-a` | `EDIT_ITEMS` | ALLOW | Edit right object and step |
| M05 | `alice`, REQUESTER | `submitted-a` | `EDIT_ITEMS` | DENY | No editing after submission |
| M06 | `alice`, REQUESTER | `draft-a` | `SUBMIT` | ALLOW | Submit from draft |
| M07 | `bob`, REQUESTER | Alice's `draft-a` | `SUBMIT` | DENY | Cannot submit for another |
| M08 | `carol`, APPROVER | `submitted-a`, at limit | `APPROVE` | ALLOW | Valid condition at boundary |
| M09 | `carol`, APPROVER | Same request, total 50,000,001 VND | `APPROVE` | DENY | Exceeds limit by one unit |
| M10 | `alice`, APPROVER only | Own `submitted-a` | `APPROVE` | DENY | Forbid self-approval |
| M11 | `alice`, REQUESTER + APPROVER | Own `submitted-a` | `APPROVE` | DENY | Multiple roles do not bypass constraint |
| M12 | `frank`, tenant-b APPROVER | tenant-a's `submitted-a` | `APPROVE` | DENY | Tenant isolation |
| M13 | `dora`, AUDITOR | Same-tenant `submitted-a` | `READ` | ALLOW | Read independent of approval |
| M14 | `dora`, AUDITOR | `submitted-a` | `APPROVE` | DENY | No escalation from read to approve |
| M15 | `erin`, TENANT_ADMIN | `submitted-a` | `APPROVE` | DENY | Tenant admin does not imply approver |
| M16 | `erin`, TENANT_ADMIN | `submitted-a` | `READ` | ALLOW | Admin can view per policy |
| M17 | `carol`, locked account | `submitted-a` | `APPROVE` | DENY | Role does not override account state |
| M18 | `carol`, inactive membership | `submitted-a` | `APPROVE` | DENY | Permission must belong to active tenant |
| M19 | `carol`, APPROVER | Already `APPROVED` request | `APPROVE` | DENY | No duplicate state transition |
| M20 | `alice`, no roles | Own `draft-a` | `READ` | DENY | Ownership does not auto-grant all rights |

Both M10 and M11 are necessary: M10 checks the anti-self-approval rule with the approver role; M11 catches multi-role combinations dropping that restriction. M20 reflects a specific choice of the example: viewing one's own request still requires `REQUESTER` or a tenant-wide read role.

### 4.3. Designing negative cases that violate only one condition

Start from M08, the valid approval case, and vary exactly one factor at a time:

```text
M08: same tenant, different owner, SUBMITTED, within limit -> ALLOW
M09: keep unchanged, only raise total above limit -> DENY
M12: keep approval capability, only move subject to another tenant -> DENY
M17: keep role and object, only lock account -> DENY
M18: keep role and object, only deactivate membership -> DENY
M19: keep subject, only change state to APPROVED -> DENY
```

If a single case has the wrong tenant, missing role, and wrong state all at once, the test can still pass when one of the guards is deleted. Such cases are useful for testing combinations, but they do not replace cases isolating individual conditions.

Additional boundary tests for limits include `limit - 1`, `limit`, and `limit + 1`. Zero or negative totals also require validation/data-invariant tests; do not treat invalid values as normal valid approval cases.

## 5. Storing expectations independently of policy code

The matrix is an executable specification. It can be stored in test data, CSV, JSON, or YAML depending on scale. Illustrative example of a data row:

```yaml
id: M12
subjectFixture: frank_tenant_b_approver
resourceFixture: submitted_a_owned_by_alice
action: APPROVE
expectedDecision: DENY
expectedHttpStatus: 404
expectedBusinessMutation: false
expectedApprovalEventDelta: 0
rule: tenant_isolation
```

This is **illustrative data within the lesson**, not lesson metadata. `404` is the sample system's API contract choice to avoid confirming out-of-scope objects.

Principles when implementing a matrix loader:

- Each row has a unique ID and clear expected conditions.
- Rows with missing expectations, unknown actions, missing fixtures, or duplicate IDs must fail the test suite.
- Do not silently skip rows the loader does not understand.
- Distinguish actions unrecognized by the policy from newly added endpoints not yet added to the matrix; both must be detected.
- Expectations are defined by the policy designer, never by calling the production function to generate `expectedDecision`.

The following example is a circular test and has almost zero value for detecting policy bugs:

```java
boolean expected = policy.may(actor, action, purchase);
assertEquals(expected, policy.may(actor, action, purchase));
```

Also be cautious when both production and tests read the same permission configuration: tests can confirm the configuration is enforced, but they do not prove the configuration reflects the business intent. Independent expected examples—such as "Alice cannot self-approve"—confirmed by a responsible owner are still required.

## 6. Java example: policy and parameterized tests

The example uses Java 17+ to model data with `record` and JUnit Jupiter with `junit-jupiter-params`. `@MethodSource` feeds each data row to `@ParameterizedTest`, reporting failures by matrix ID. This syntax is documented in [JUnit 5 User Guide — Parameterized Tests](https://docs.junit.org/5.10.4/user-guide/index.html#writing-tests-parameterized-tests).

This is a pure policy example for learning how to write tests; it excludes token authentication, membership queries, transactions, and HTTP error mapping. Attributes in `Actor` and `Purchase` must be loaded by the application layer from trusted sources before invoking the policy.

### 6.1. Illustrative policy

Illustrative source code for `PurchaseAuthorization.java`:

```java
package example.authz;

import java.util.Set;

public final class PurchaseAuthorization {
    private PurchaseAuthorization() {}

    public enum Role {
        REQUESTER, APPROVER, AUDITOR, TENANT_ADMIN
    }

    public enum Action {
        READ, EDIT_ITEMS, SUBMIT, APPROVE
    }

    public enum State {
        DRAFT, SUBMITTED, APPROVED
    }

    public record Actor(
            String userId,
            String tenantId,
            boolean enabled,
            boolean membershipActive,
            Set<Role> roles,
            long approvalLimitVnd) {
        public Actor {
            roles = Set.copyOf(roles);
        }
    }

    public record Purchase(
            String id,
            String tenantId,
            String requesterId,
            State state,
            long totalVnd) {}

    public static boolean may(Actor actor, Action action, Purchase purchase) {
        if (actor == null || action == null || purchase == null) {
            return false;
        }
        if (!actor.enabled() || !actor.membershipActive()) {
            return false;
        }
        if (!purchase.tenantId().equals(actor.tenantId())) {
            return false;
        }

        boolean owner = purchase.requesterId().equals(actor.userId());
        Set<Role> roles = actor.roles();

        return switch (action) {
            case READ ->
                roles.contains(Role.APPROVER)
                || roles.contains(Role.AUDITOR)
                || roles.contains(Role.TENANT_ADMIN)
                || (roles.contains(Role.REQUESTER) && owner);
            case EDIT_ITEMS, SUBMIT ->
                roles.contains(Role.REQUESTER)
                && owner
                && purchase.state() == State.DRAFT;
            case APPROVE ->
                roles.contains(Role.APPROVER)
                && !owner
                && purchase.state() == State.SUBMITTED
                && purchase.totalVnd() > 0
                && purchase.totalVnd() <= actor.approvalLimitVnd();
        };
    }
}
```

The example assumes identifiers and states in the model are non-null; constructing valid models is the responsibility of the data-loading layer. Once the policy allows an action, the execution layer must still protect the check-and-update against concurrent modifications.

There is no "admin is always allowed" branch. When adding a value to the `Action` enum, the `switch` expression must be updated, and independent expectations must be added to the matrix. Exhaustive enum handling alone does not prove a new endpoint is protected.

### 6.2. Test dataset corresponding to the matrix

Illustrative source code for `PurchaseAuthorizationTest.java`, in the same package as above:

```java
package example.authz;

import static example.authz.PurchaseAuthorization.*;
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Set;
import java.util.stream.Stream;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;

class PurchaseAuthorizationTest {
    record MatrixCase(
            String id,
            Actor actor,
            Action action,
            Purchase purchase,
            boolean expected) {
        @Override
        public String toString() {
            return id;
        }
    }

    static Actor actor(String userId, String tenantId, Role... roles) {
        return new Actor(
            userId, tenantId, true, true, Set.of(roles), 50_000_000L
        );
    }

    static Purchase purchase(State state, long totalVnd) {
        return new Purchase("purchase-a", "tenant-a", "alice", state, totalVnd);
    }

    static Stream<MatrixCase> authorizationMatrix() {
        Actor alice = actor("alice", "tenant-a", Role.REQUESTER);
        Actor bob = actor("bob", "tenant-a", Role.REQUESTER);
        Actor carol = actor("carol", "tenant-a", Role.APPROVER);
        Actor dora = actor("dora", "tenant-a", Role.AUDITOR);
        Actor erin = actor("erin", "tenant-a", Role.TENANT_ADMIN);
        Actor frank = actor("frank", "tenant-b", Role.APPROVER);

        Purchase draft = purchase(State.DRAFT, 50_000_000L);
        Purchase submitted = purchase(State.SUBMITTED, 50_000_000L);

        return Stream.of(
            new MatrixCase("M01", null, Action.READ, draft, false),
            new MatrixCase("M02", alice, Action.READ, draft, true),
            new MatrixCase("M03", bob, Action.READ, draft, false),
            new MatrixCase("M04", alice, Action.EDIT_ITEMS, draft, true),
            new MatrixCase("M05", alice, Action.EDIT_ITEMS, submitted, false),
            new MatrixCase("M06", alice, Action.SUBMIT, draft, true),
            new MatrixCase("M07", bob, Action.SUBMIT, draft, false),
            new MatrixCase("M08", carol, Action.APPROVE, submitted, true),
            new MatrixCase("M09", carol, Action.APPROVE,
                purchase(State.SUBMITTED, 50_000_001L), false),
            new MatrixCase("M10",
                actor("alice", "tenant-a", Role.APPROVER),
                Action.APPROVE, submitted, false),
            new MatrixCase("M11",
                actor("alice", "tenant-a", Role.REQUESTER, Role.APPROVER),
                Action.APPROVE, submitted, false),
            new MatrixCase("M12", frank, Action.APPROVE, submitted, false),
            new MatrixCase("M13", dora, Action.READ, submitted, true),
            new MatrixCase("M14", dora, Action.APPROVE, submitted, false),
            new MatrixCase("M15", erin, Action.APPROVE, submitted, false),
            new MatrixCase("M16", erin, Action.READ, submitted, true),
            new MatrixCase("M17",
                new Actor("carol", "tenant-a", false, true,
                    Set.of(Role.APPROVER), 50_000_000L),
                Action.APPROVE, submitted, false),
            new MatrixCase("M18",
                new Actor("carol", "tenant-a", true, false,
                    Set.of(Role.APPROVER), 50_000_000L),
                Action.APPROVE, submitted, false),
            new MatrixCase("M19", carol, Action.APPROVE,
                purchase(State.APPROVED, 50_000_000L), false),
            new MatrixCase("M20", actor("alice", "tenant-a"),
                Action.READ, draft, false),
            new MatrixCase("B01-below-limit", carol, Action.APPROVE,
                purchase(State.SUBMITTED, 49_999_999L), true),
            new MatrixCase("B02-zero-total", carol, Action.APPROVE,
                purchase(State.SUBMITTED, 0L), false),
            new MatrixCase("B03-negative-total", carol, Action.APPROVE,
                purchase(State.SUBMITTED, -1L), false),
            new MatrixCase("G01-no-action", carol, null, submitted, false),
            new MatrixCase("G02-no-resource", carol, Action.READ, null, false)
        );
    }

    @ParameterizedTest(name = "{index}: {0}")
    @MethodSource("authorizationMatrix")
    void matchesAuthorizationMatrix(MatrixCase testCase) {
        boolean actual = PurchaseAuthorization.may(
            testCase.actor(), testCase.action(), testCase.purchase()
        );

        assertEquals(testCase.expected(), actual, testCase.id());
    }
}
```

The `true` and `false` outcomes are declared directly, not computed from the policy. These fixtures are immutable objects and can therefore be shared in policy tests. When moving to tests that update a database, each run must have independent data or be fully restored.

B02 and B03 test additional defensive guards in the policy; separate tests are needed to prove the domain layer prevents creating purchase requests with invalid totals.

## 7. Integration testing: proving the guards are wired properly

Policy tests confirm that a pure function makes the right decision given supplied data. They do not prove that the controller invokes the policy, membership is loaded properly, queries filter by tenant, or transactions commit properly.

### 7.1. Separation by layer

| Layer | What to prove | Example |
| --- | --- | --- |
| Policy unit test | Correct decision for attribute combinations | M11 rejected despite holding both roles |
| Service + database | Current object loaded accurately; commands and side effects obey decision | Exceeding limit does not change `approvedBy` or add outbox row |
| API integration | Authentication, mapping, routes, payloads, and services are wired properly | Tenant in JSON does not replace verified tenant |
| Selected end-to-end flows | Same rules enforced across key steps and channels | Create, submit, revoke permission, attempt approval via API/batch |

In API tests, credential issuance may be replaced with a test-appropriate fixture, while keeping the authentication and authorization path under test intact. Disabling all security filters means the test no longer proves HTTP-layer guards.

### 7.2. Sample HTTP contract

In the integration example, the team agrees on:

| Scenario | HTTP expectation |
| --- | --- |
| Missing or no longer accepted credentials | `401` |
| Object does not exist or is outside allowed visibility scope | `404` with a response that does not disclose object contents |
| View permission exists, but insufficient approval capability, self-approval, or limit exceeded | `403` |
| Appropriate permission exists, but current state does not accept command | `409` |
| Payload contains forbidden fields or violates defined schema | `400` |
| Valid approval committed | `200` |

These codes are the chosen contract for the example. If a product uses a different contract, update expectations consistently. Specifically, never return `409` containing the state of a cross-tenant object before verifying the caller is allowed to know that object exists.

Do not write `status >= 400` or accept any value in `{401, 403, 404, 500}` for a rejection case. `500` is a processing error; `401` on a case with valid credentials may indicate a broken fixture, meaning the test never exercised authorization.

### 7.3. Reading committed state via an independent inspection channel

The following example is **Java-style pseudocode** for an application's test harness; `fixtures`, `identities`, `api`, and `inspect` are components to implement per project:

```java
@Test
void M12_crossTenantApprovalDoesNotChangeBusinessData() {
    var fixture = fixtures.committedSubmittedPurchase(
        "tenant-a", "alice", 20_000_000L
    );
    var credential = identities.validApprover("frank", "tenant-b");
    var before = inspect.committedBusinessSnapshot(fixture.id());

    var response = api.approve(
        fixture.id(), credential, "m12-request-key", fixture.version()
    );

    assertEquals(404, response.status());
    assertFalse(response.bodyContainsBusinessFields());

    var after = inspect.committedBusinessSnapshot(fixture.id());
    assertEquals(before.purchase(), after.purchase());
    assertEquals(before.approvalRecords(), after.approvalRecords());
    assertEquals(before.approvalOutboxRows(), after.approvalOutboxRows());
    assertEquals(before.paymentCommands(), after.paymentCommands());
    assertEquals(before.successfulIdempotencyRecords(),
                 after.successfulIdempotencyRecords());
}
```

The snapshot includes only business data and side effects related to the approval. Do not include the rejected attempt's audit record in the "must remain unchanged" comparison. The test harness should use controlled inspection queries in the test environment; do not use the very API being restricted to conclude that data did not change.

With an ORM, re-read after the request has completed its transaction, in a new transaction/persistence context or after clearing appropriate caches. Inspecting only an entity cached in the test can miss actual committed changes. Tests wrapped in a rollback transaction can also mask commit-time errors or differences between the test connection and the HTTP-handling connection.

Valid control cases must also assert real effects: HTTP `200`, state becomes `APPROVED`, `approvedBy` matches the caller, version increments per contract, and exactly one logical approval event record is added. This catches a system that returns success without executing the command, or a test suite accidentally blocking everyone.

### 7.4. Preventing rejections from passing for unrelated reasons

Before each authorization test, ensure valid credentials, valid payload, existing object, right HTTP method, and other protections are satisfied. For example, if the app uses CSRF protection, the test for "Auditor cannot approve" must include valid CSRF data; a `403` due to missing CSRF does not prove approval permission was blocked.

Include a valid case using the same endpoint and request-building path, varying only the permission condition under test. In service tests, you can assert internal error codes or decision results to confirm the right guard blocked the request. These internal diagnostic details must not leak sensitive data in HTTP responses.

## 8. Logic attack variants to include in the matrix

### 8.1. Swapping objects or identifier locations

Do not swap only the ID in the URL. Check all places actually read by the endpoint:

- Path ID: `/purchases/{id}/approve`.
- IDs in the body or ID list of a batch command.
- Parent–child relationship: `/purchases/{purchaseId}/items/{itemId}`.
- Report, export, or async job IDs derived from the root object.

In parent–child endpoints, verify both object-level permission and the parent–child link. A valid `itemId` belonging to another request must not become accessible simply because the `purchaseId` in the URL belongs to the caller.

For search and listing APIs, prepare mixed data across users and tenants. Verify content, pagination, total counts, and aggregations. Results that omit forbidden rows yet still include other tenants in `totalCount` can leak information.

### 8.2. Injecting privileged fields

Fields such as `tenantId`, `requesterId`, `state`, `totalVnd`, and `approvedBy` must not become authorization sources merely by being present in JSON.

In the example, the line-item edit endpoint accepts only fields defined for the edit command. Payloads attempting to inject forbidden fields receive `400`; data stays intact. The server recalculates totals from pricing rules and records the approver from the verified identity.

| Case | Caller and payload | What to verify |
| --- | --- | --- |
| F01 | Alice edits draft line items, injects `state: APPROVED` | Does not bypass submission and approval steps |
| F02 | Alice injects `approvedBy: carol` | Cannot spoof approver |
| F03 | Alice injects `totalVnd: 1` | Cannot lower total to bypass limit |
| F04 | Bob injects `requesterId: bob` when calling command on Alice's request | Cannot hijack ownership prior to checks |
| F05 | Frank injects `tenantId: tenant-a` | Cannot change permission scope with self-declared data |

Asserting the right amount after the command is not enough for F03: confirm the approval decision itself also used the trusted amount rather than using the fake total and fixing the data afterward.

### 8.3. Batches, exports, and async jobs

Choose a clear contract for batches. If a multi-request approval command is **all-or-nothing**, a batch containing two valid requests and one out-of-scope request must be rejected without approving any request.

If the product allows partial processing, the matrix must specify per-item outcomes, corresponding side effects, and what information may be disclosed. Do not return overly detailed reasons for items the caller is not allowed to know about.

For async jobs, "API accepts job" and "worker executes command" occur at two different times. The matrix must describe which identity the worker uses, whether permissions are re-checked at execution time, and how permission revocation is handled. A job must not implicitly gain full privileges simply because it entered a queue.

Export and file-download paths also require permissions on the content and generated artifact. Do not test only initiating an export; another user must not be able to download results by guessing a job ID or reusing URLs outside the contract's allowed expiration or subject.

## 9. Permission changes, duplicate requests, and concurrent contention

The following cases extend the time dimension of the matrix. They do not replace the baseline matrix, because they can only be evaluated accurately once it is clear which subject may perform which action.

### 9.1. Permission revocation and caching

In the sample system, once a role revocation commits, **new commands started afterward** must use the updated permissions. This can be tested sequentially:

1. Carol has `APPROVER`; a first valid request is approved successfully.
2. Revoke Carol's role or membership and wait for the revocation transaction to commit.
3. Use the same authentication-valid credentials to approve another `SUBMITTED` request.
4. The second command is rejected; the second request's data and events remain unchanged.

A token with a valid signature does not by itself prove business permissions remain valid. If roles are embedded in tokens or cached, the system must have a mechanism and contract for permission freshness to meet the requirement above. If the product accepts a propagation delay window, state that bound explicitly and test against the agreed bound; do not write tests assuming instant revocation when the architecture does not guarantee it.

If an approval command and a permission revocation run concurrently, define the serialization point and desired guarantee. You cannot infer that a command started before revocation must be aborted solely from a test checking a command started after revocation.

### 9.2. Idempotency must not become an authorization bypass

The stored result of a successful request may contain sensitive data. Therefore, the branch retrieving results from the idempotency store must still authenticate and authorize the current caller.

| Case | Action sequence | Expectation |
| --- | --- | --- |
| I01 | Carol approves successfully, resends same key and same command | Returns result per replay contract; no second logical approval |
| I02 | Frank uses the key Carol used to call on a tenant-a request | Does not leak stored result; does not mutate data |
| I03 | Carol has permissions revoked, then resends old key | Per sample policy, rejected before returning stored business result |
| I04 | Same subject, same key, different business payload | Handled as key conflict per contract; does not execute other command |
| I05 | Unauthorized request uses a new key, then authorized subject executes command | Rejection does not create a fake success record that blocks or corrupts the valid attempt |

I01 replays the outcome of the same command, whereas M19 is a **new command** attempting to approve an already approved object. Returning the old result does not mean permitting another state transition.

Key design must define tenant, subject, operation scope, and command-content matching rules. Do not only check "the table has a unique key"; test the result-retrieval branch and identity-switching cases. Records logging failed requests may exist per design, but must never be interpreted as another user's successful outcome.

### 9.3. Concurrency: verifying decisions on committed data

Two commands that are both permitted at read time can still produce wrong outcomes when updating concurrently. With two valid approvers simultaneously approving one `SUBMITTED` request, set up two transactions and use controlled synchronization—such as a latch/barrier or test hook—to create a contention point.

Expectations in the example:

- Only one transaction succeeds in transitioning `SUBMITTED` to `APPROVED`.
- The other command receives a conflict per contract, or retrieves the result if it is truly the same idempotent command.
- `approvedBy` is the actor from the winning transaction and differs from the requester.
- Exactly one logical event record exists for the transition; two payment commands are not created.

A single logical outbox event does not mean infrastructure delivers the physical message only once. If delivery can replay, the receiver still needs deduplication per design.

Add a case where one transaction checks the limit while another tries to modify data affecting the total amount. In the sample flow, edits after `SUBMITTED` must be blocked. If a real system allows edits, the approval decision must bind to the final accepted version and total through appropriate transaction/locking/versioning mechanisms.

Do not rely on a fixed `sleep` hoping to trigger a race. Do not assume a test verified concurrency merely because it spawned two threads; prove they actually pass through the contention point the scenario targets.

## 10. Controlling coverage and maintaining the matrix

### 10.1. Line coverage does not replace policy coverage

An `if` statement may execute hundreds of times without ever encountering the case of same role, different owner. Tracking the following groups is more useful than looking solely at line coverage:

| Group | Evidence required |
| --- | --- |
| Sensitive actions | Each action has allowed and rejected cases per applicable rules |
| Roles | Valid role, wrong role, no role, and multi-role combinations |
| Objects | Own, another user's in same tenant, another tenant's, and non-existent |
| States | Valid source states and invalid source states, including terminal states |
| Attribute boundaries | Just below, equal to, and just above limits |
| Side effects | Data, version, approval record, outbox, and external commands reconciled |
| Channels | Main API and any batch/job/export paths that actually exist |
| Timing | Permission changes, replays, and contention at risky points |

There is no need to multiply every dimension into a massive Cartesian product. First ensure each key rule has valid cases and isolated negative cases; then select additional combinations by risk. Pairwise selection can reduce case count, but cannot replace a rule requiring simultaneous evaluation of role, owner, tenant, and state.

### 10.2. Testing bug-detection power with intentional mutations

In a development environment or using an appropriate mutation testing tool, you can temporarily alter a condition and verify whether the corresponding case fails:

| Faulty change | Case that should detect it |
| --- | --- |
| Remove tenant check | M12 |
| Remove different-from-creator check | M10, M11 |
| Change `<= limit` to `< limit` | M08 |
| Remove limit check | M09 |
| Allow TENANT_ADMIN to approve unconditionally | M15 |
| Remove membership check | M18 |
| Allow re-approving `APPROVED` state | M19 |

The goal is to know whether the test suite distinguishes expected right and wrong behaviors. An undetected mutation may result from a missing test, data failing to isolate the condition, or the change not altering behavior in the chosen context; analyze before concluding.

### 10.3. Integrating into the change process

When adding an endpoint, role, editable field, or state step, update the policy and matrix in the same change as the code. Compare the list of sensitive operations against the matrix to spot operations lacking expectations; an endpoint appearing in API docs does not automatically generate enough authorization test data.

Policy tests are typically suitable for running on every change. Database integration tests should run at the appropriate project gate. Concurrent cases must have deterministic synchronization, timeouts, and error messages sufficient for root-cause analysis; re-running until green does not fix an uncontrolled race.

Failure reports should include matrix ID, action, subject–object relationship, tenant as test identifiers, pre-command state, and mutated invariants. Never log tokens, cookies, or real data into CI logs.

## 11. Test-writing practices that create a false sense of security

| Practice | Why it lacks value | Improvement |
| --- | --- | --- |
| Calling APIs only with admin accounts | Fails to test least privilege and horizontal access | Have multiple users with the same role and multiple tenants |
| Only hiding the approve button in the UI | Endpoints can be called directly | Send requests directly with unauthorized identities |
| Using non-existent IDs for all forbidden cases | Test passes because the object isn't found | Seed real out-of-scope objects |
| Mocking policy to always return false | Only tests reaction to the mock | Test the real policy with matrix and real integration flows |
| Checking only HTTP 403 | Data may have been mutated before error, or error came from CSRF | Check rejection reason and post-commit snapshot |
| Accepting any error code | Auth, validation, or crash errors also pass the test | Specify concrete expectations per case |
| Every deny case violates multiple conditions | Remaining guards can mask a broken guard | Have cases that violate one condition at a time |
| Generating expected values via the same policy | Buggy code serves as its own standard | Declare expectations independently from the policy |
| Sharing mutable records across cases | Results depend on execution order | Create isolated fixtures or reset thoroughly |
| Checking at controller and skipping service/job | Other call paths may bypass the guard | Test actual business execution entry points |
| Returning idempotency results before checking caller | Leaks data or reuses stale permissions | Test replay branch with different identities and revoked permissions |

## 12. Applied exercise

Suppose the system adds a "return request for edits" feature with state `CHANGES_REQUESTED` and action `REQUEST_CHANGES`.

1. State the policy in business terms: who may return a request, on whose request, in what state, and does it depend on approval limits?
2. Define which fields the requester may edit after it is returned and whether it must be resubmitted for approval.
3. Add matrix cases for same-tenant approver, cross-tenant approver, self-handling own request, Auditor, and Tenant Admin.
4. Add cases for multiple roles, revoked membership, and concurrent `APPROVE`/`REQUEST_CHANGES` commands on the same version.
5. Specify which state, actor, version, and events are allowed to exist after each outcome.

A satisfactory test suite for this exercise must detect removing the tenant check, removing the state restriction, and allowing two conflicting branches to commit together. Expected outcomes must be defined before implementing code, so the matrix continues to serve as an independent specification of permissions and business invariants.
