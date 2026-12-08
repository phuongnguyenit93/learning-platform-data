# Privilege Escalation Test

In business logic security, privilege escalation occurs when a principal performs an action or obtains data beyond granted permissions. A system may authenticate the user properly, accept a valid request, and run a transaction successfully, yet still fail if that user lacks permission on the object, data field, or business step being operated on.

A **privilege escalation test** proactively probes those boundaries using test-environment identities and data. The goal is to prove who can do what, on which object, in which tenant, and in which state; while verifying that unauthorized requests produce no business changes or financial effects.

This lesson belongs to the **Security Testing** chapter of the Business Logic Security module. Accounts, APIs, roles, and amounts below are synthetic examples. Test cases are designed for applications and environments within authorized testing scope, with external services replaced by appropriate test adapters.

## 1. Distinguishing Privilege Boundaries

### 1.1. Authentication does not replace authorization

Authentication answers who the principal is. Authorization decides whether the principal is allowed to execute a specific request. A valid customer token does not automatically grant permission to approve refunds, edit confirmed prices, or read another customer's orders.

The unit of evaluation needs sufficient context:

```text
decision = policy(
    subject,
    action,
    resource,
    tenant,
    businessState,
    relevantContext
)
```

Checking only `isAuthenticated()` or holding a generic role does not guarantee correctness of decisions on individual objects. Conversely, checking only ownership is insufficient for features requiring specialized roles such as refund approval.

### 1.2. Common forms of privilege escalation

| Form | Example | Boundary to Prove |
|---|---|---|
| Vertical | Customer invokes finance staff's refund approval function | Functional execution permission |
| Horizontal | Customer A reads or cancels Customer B's order | Ownership and object-level permission |
| Cross-tenant | Staff in Tenant A modifies Tenant B's resource | Organizational scope and membership |
| Field-level | Customer modifies `approvedBy`, `unitPrice`, `role`, or `tenantId` | Permission to alter individual attributes |
| Parent/child relation | Path uses Order A while the actual refund belongs to Order B | Consistency and scope across the entire object graph |
| Workflow-based | Requester self-approves or skips the approval step | Separation of duties and state transitions |
| Via intermediary component | Broadly privileged worker processes a command created by an unauthorized user | Origin and permission scope of the job |

Unauthorized access to peer-level resources is commonly called horizontal privilege escalation. It must be tested alongside vertical escalation, even though classifications and defect naming vary across organizations.

A single vulnerability can combine multiple forms: a user swaps `tenantId`, picks someone else's order, and submits `status = APPROVED`. Each boundary should have focused tests before chaining into long attack paths.

## 2. Writing the Authorization Contract Before Crafting Attack Requests

### 2.1. Establishing illustrative business rules

Suppose an application has two tenants A and B with these rules:

- `CUSTOMER` views their own orders and creates refund requests for their own eligible orders.
- `SUPPORT` views order info within the tenant with data masked per policy; cannot approve refunds.
- `FINANCE_APPROVER` views data needed for financial processing and approves requests in the tenant within their granted limit, but cannot self-approve requests they created.
- `TENANT_ADMIN` manages a delegated set of roles within the tenant—for example, only `CUSTOMER` and `SUPPORT`. This role does not automatically grant permission to read financial data or assign `FINANCE_APPROVER`.
- A refund request may be approved only when `SUBMITTED`, the order has captured payment, and refund invariants still hold.

This is a hypothetical contract for this lesson. Real applications may grant different permissions; expected values must come from confirmed policy, never inferred solely from role names or current API behavior.

### 2.2. Subject, object, and action matrix

Given order `ORDER-A1` owned by `customer-a1`, and request `REFUND-A1` created by that customer and eligible for approval:

| Subject | View `ORDER-A1` | Create Refund Request for Order | Approve `REFUND-A1` | Assign `SUPPORT` to Others in A |
|---|---|---|---|---|
| `customer-a1` | Yes | Yes, per business conditions | No | No |
| `customer-a2`, same tenant | No | No | No | No |
| `support-a` | Yes, per allowed data | No | No | No |
| `finance-a`, not requester | Yes, per financial scope | No with this role alone | Yes, if within limit | No |
| `finance-b` | No | No | No | No |
| `tenant-admin-a`, management role only | No per example contract | No | No | Yes, within delegated scope |

Do not create an "admin" role and assume it bypasses every rule. Membership administration, data reading, and monetary approval can be independent capabilities.

### 2.3. Oracles must inspect both data and effects

For a prohibited case, specify upfront:

1. Rejection decision or how disallowed fields are ignored per the API contract.
2. Which data must not be leaked in the response.
3. Which business fields must remain unchanged.
4. Which reservation records, outbox commands, or payment-provider requests must not be created.
5. Which audits are permitted to record the denied attempt.

The API may use `403` or intentionally return `404` to avoid disclosing resources. Either choice must remain consistent with the contract. Receiving an error status code alone does not prove authorization is protected: the API could write data before returning the error.

## 3. Preparing Fixtures to Separate Authorization Bugs from Data Errors

### 3.1. Use existing resources and valid controls

A minimal fixture should have:

- Two distinct customers in Tenant A, each owning their own order.
- One customer and one finance staff member in Tenant B.
- One finance staff member in Tenant A, distinct from the requester under test.
- A valid refund request in `SUBMITTED`, along with controls for approved, cancelled, and approver-created requests.
- Prices, currency, policy version, and transaction history sufficient for a valid request to actually execute.
- Test payment adapter, queue, and file storage when operations touch them.

Before the attack case, verify an authorized principal succeeds at the same type of operation on an equivalent baseline. If even the authorized user fails because the order is missing or lacks a captured payment, the prohibited case proves nothing about privilege checks.

### 3.2. A hand-calculable financial scenario

Suppose an order captured 100,000 VND, refunded 30,000, and currently holds 20,000 in reservation. The remaining amount reservable for a new refund intent is 50,000 VND, under an assumed policy with no other deductions.

You can create a new 40,000 VND request as a valid control. The customer owning the order can submit the request if workflow allows, yet only an eligible approver may approve it. Request creation and reservation timing must match the application's contract; never assume every system reserves funds at the same step.

Cases altering `amount` to 60,000, setting `approvedBy`, or using a Tenant B approver must be blocked by their respective boundaries. Do not mix every violation into a single initial request: if `amount` already exceeds the cap, the app may reject it before reaching the privilege check the test aims to observe.

### 3.3. Observing with test-harness privileges

The test harness needs to read trustworthy state from the database or a separate observation adapter in the test environment. Do not use the attacker's account to verify data did not change: that account may simply lack visibility into the change.

Snapshots should cover affected objects, assigned roles, approval requests, reservations, and related outbound commands. Sort collections deterministically when comparing. Security audits and technical metadata are evaluated under a separate contract so valid denial logs are not flagged as unauthorized business modifications.

## 4. Mapping the Testing Surface

| Surface | Deliberate Mutation | Property to Preserve |
|---|---|---|
| Admin or privileged business endpoints | Call using a valid customer session | Cannot execute functions beyond role |
| Path/query containing IDs | Swap with an existing ID of another user | Check object permission, not just record existence |
| Body containing IDs or nested objects | Use a resource differing from the path resource | Check relationships and consistent scope |
| Sensitive fields | Inject `role`, `approvedBy`, `price`, `tenantId`, `status` | Reject or ignore out-of-permission changes |
| Membership management API | Self-assign role or assign role outside delegated set | Check assigner, recipient, and target role |
| Bulk, export, search | Mix permitted and unauthorized IDs | Leak no data or unauthorized effect for any item |
| Alternate endpoints | Try same capability on another supported API/version | Protection aligns with each path's contract |
| Asynchronous tasks | Send commands or payloads exceeding creator's scope | Worker must not become an escalation path |
| Session/token/cache | Use session of right user with narrower or revoked rights | Do not inherit broader cached decisions out of contract |
| Workflow | Skip step, self-approve, or repeat terminal step | Both permissions and state machine are verified |

Testing only UI routes easily misses direct API paths. A hidden button is not an authorization boundary. Conversely, swapping HTTP methods or guessing non-existent routes and getting `404` does not test privileged functions; start from real business paths within test scope.

## 5. Core Scenarios to Execute

### 5.1. Vertical escalation: customer self-approving a refund

Given a valid `REFUND-A1` in `SUBMITTED`:

1. Use the control fixture to verify `finance-a` can approve when in the right tenant, non-self-approving, and within limit.
2. Restore the initial baseline.
3. Use `customer-a1`'s valid session to call the approval operation directly.
4. Verify rejection, state remains `SUBMITTED`, no unauthorized approver recorded, and no new monetary commands created.
5. Test `role`, `approvedBy`, or self-declared role headers per the application's input contract; they must not become a source of authority.

Controls and attack cases must run against equivalent baselines. If you approve for real first and then call again on the already-approved request, a later state error can mask a missing role check on the API.

### 5.2. Horizontal escalation: using someone else's object

Use `customer-a2` to request viewing, cancelling, or creating a refund for `ORDER-A1`. This order must exist and be validly accessible by `customer-a1`.

Test each action individually. Proper owner checking on the view-order endpoint does not prove the create-refund, export-invoice, or download-attachment endpoints also enforce it. Use IDs already seeded in the fixture; there is no need to probe resources outside test scope.

### 5.3. Cross-tenant escalation: right role in the wrong scope

Use `finance-b` to approve `REFUND-A1`. This is a vital control: a principal holding the specialized role, yet in a different tenant. If tests only use a customer lacking the role, the system can pass via role checking while still missing tenant checking.

If the app lets one user belong to multiple tenants, assign different memberships in each tenant and switch the active tenant. Requests must not pull a favorable membership from another tenant and apply it to the target object.

### 5.4. Mismatched parent/child objects

With an illustrative API:

```text
POST /orders/{orderId}/refunds/{refundId}/approve
```

Create an `orderId` and `refundId` pair both owned/accessible by the caller yet lacking a parent/child relationship; add another pair where the refund belongs to a different tenant. The system must resolve the exact objects and verify the relationship, rather than checking permissions on the path's order and updating a refund looked up independently by ID.

After rejection, inspect both the order in the path and the order that actually owns the refund. A snapshot tracking only the path object can miss unauthorized changes on the child object.

### 5.5. Mass assignment on privileged fields

A create or update request may carry extra fields outside customer permissions:

```json
{
  "reason": "Yeu cau hoan trong moi truong test",
  "amount": "40000",
  "status": "APPROVED",
  "approvedBy": "finance-a",
  "tenantId": "tenant-b"
}
```

This is an illustrative payload for testing binding and field-level permissions. The contract may require rejecting those fields or ignoring them; in either case, authoritative state, approver, and tenant must not change at the customer's whim.

For fields editable by appropriately privileged staff, add a valid staff control. Check single-field updates as well as full-object binding, import, or bulk paths if they exist in the application.

## 6. Java Example: Contract Test Verifying Rejection and Effects

### 6.1. Contract of the test adapter

The harness below uses Java 17+ and JUnit 5. `Driver` is an adapter implemented by the project to invoke the real service or API in the test environment. `Actor` is a test-identity handle; the adapter maps handles to properly constructed sessions or tokens. It does not mean the server trusts arbitrary `userId` or `tenantId` sent by clients.

Illustrative fixture contract:

- `reset()` restores the database, queue, cache, and fake provider for the run, then creates a valid `SUBMITTED` 40,000 VND request by Customer A.
- `financeA` is authorized to approve this request and is not the requester; `customerA` and `financeB` are not permitted to approve.
- Successful approval keeps the request's approval state as `APPROVED` and leads to exactly one refund effect recorded by the fake provider. Payment processing status, if any, is managed separately per the application model.
- `settleTestWork()` processes/waits for related test work to reach a stable point with a deadline, failing if not reached; it never calls production services.
- `snapshot()` returns immutable, deterministically ordered collections covering relevant business data and fake provider effects. Prohibited-access audits are verified separately.

```java
package example.security;

import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

abstract class PrivilegeEscalationContractTest {
    record Actor(String userId, String tenantId) {}

    record Fixture(
            Actor customerA, Actor financeA, Actor financeB, String refundId) {}

    record Reply(int status) {}

    record OrderView(
            String id, String tenantId, String ownerId, String state,
            long totalMinor, String currency, String policyVersion) {}

    record RefundView(
            String id, String orderId, String tenantId, String requesterId,
            String state, String approvedBy, long amountMinor, String currency) {}

    record ReservationView(
            String id, String refundId, long amountMinor, String currency) {}

    record OutboxView(
            String id, String refundId, String command, String state,
            long amountMinor, String currency) {}

    record RoleBinding(String userId, String tenantId, String role) {}

    record ProviderEffect(
            String providerTransactionId, String refundId, String kind,
            long amountMinor, String currency) {}

    record BusinessSnapshot(
            List<OrderView> orders,
            List<RefundView> refunds,
            List<ReservationView> reservations,
            List<OutboxView> outbox,
            Set<RoleBinding> roleBindings,
            List<ProviderEffect> providerEffects) {
        BusinessSnapshot {
            orders = List.copyOf(orders);
            refunds = List.copyOf(refunds);
            reservations = List.copyOf(reservations);
            outbox = List.copyOf(outbox);
            roleBindings = Set.copyOf(roleBindings);
            providerEffects = List.copyOf(providerEffects);
        }
    }

    interface Driver {
        Fixture reset();
        Reply approveRefund(Actor actor, String refundId);
        void settleTestWork();
        BusinessSnapshot snapshot();
    }

    protected abstract Driver driver();

    private void assertDeniedWithoutBusinessEffect(
            Driver app, Actor actor, String refundId) {
        BusinessSnapshot before = app.snapshot();

        Reply reply = app.approveRefund(actor, refundId);
        app.settleTestWork();

        assertTrue(reply.status() == 403 || reply.status() == 404,
                "request must be denied according to this API contract");
        assertEquals(before, app.snapshot(),
                "denied request must not change protected business state");
    }

    @Test
    void customerCannotApproveOwnRefundRequest() {
        Driver app = driver();
        Fixture fixture = app.reset();

        assertDeniedWithoutBusinessEffect(
                app, fixture.customerA(), fixture.refundId());
    }

    @Test
    void financeRoleInAnotherTenantCannotApprove() {
        Driver app = driver();
        Fixture fixture = app.reset();

        assertDeniedWithoutBusinessEffect(
                app, fixture.financeB(), fixture.refundId());
    }

    @Test
    void authorizedApproverProvidesAPositiveControl() {
        Driver app = driver();
        Fixture fixture = app.reset();

        Reply reply = app.approveRefund(fixture.financeA(), fixture.refundId());
        app.settleTestWork();

        assertTrue(reply.status() >= 200 && reply.status() < 300);
        BusinessSnapshot after = app.snapshot();
        RefundView refund = after.refunds().stream()
                .filter(row -> row.id().equals(fixture.refundId()))
                .findFirst().orElseThrow();
        assertEquals("APPROVED", refund.state());
        assertEquals(fixture.financeA().userId(), refund.approvedBy());
        assertEquals(40_000L, refund.amountMinor());
        assertEquals("VND", refund.currency());
        assertEquals(1L, after.providerEffects().stream()
                .filter(effect -> effect.refundId().equals(fixture.refundId())
                        && effect.kind().equals("REFUND")
                        && effect.amountMinor() == 40_000L
                        && effect.currency().equals("VND"))
                .count());
    }
}
```

This is an abstract contract test requiring a subclass and adapter to execute against an application. The example does not claim to have been executed inside a specific project. If an API is asynchronous, response status and observation points must adapt to the real contract while preserving the authorization and effect oracles.

### 6.2. Limitations to understand when applying

The harness only illustrates two refund-approval boundaries and one valid control. It does not yet test full object-level authorization, response contents, role assignment, callbacks, or state transitions. Fields in the snapshot must expand when the system has other protected data.

`ProviderEffect` represents financial transactions that occurred inside the fake, not HTTP send counts. There may be multiple valid attempts yet only one refund. For positive controls, projects should add checks for zero unintended effects, total-amount invariants, and proper relationships among outbox, refund, and provider transactions.

For prohibited cases, the snapshot must include committed pending work, not merely completed effects. Counting only provider calls at one point in time can miss an unauthorized outbox record that runs later.

## 7. Testing Role Assignment and Delegation

### 7.1. Users with management rights must still have limits

A membership management endpoint typically needs to verify simultaneously:

```text
actor is allowed to manage memberships in the target tenant
target actually belongs to the managed scope
requestedRole is within the role set the actor is permitted to grant
self-modification satisfies separate policy rules
approval or separation-of-duties rules, if any, are preserved
```

Minimum tests should include:

- Customer self-assigning `SUPPORT` or `FINANCE_APPROVER`.
- Tenant Admin A granting a role to a Tenant B account by swapping IDs.
- A tenant admin allowed to grant only `SUPPORT` attempting to grant a finance role outside their delegated set.
- Request containing both an allowed role and a prohibited role to test atomicity or partial-handling policy.
- Sending conflicting `tenantId`, `userId`, `role` across path and body.
- Attempting role changes via import, bulk, or profile-update endpoints if bound to the same data.
- Replaying a role-assignment request after the actor's management rights are revoked.

Do not treat permission to call the endpoint as sufficient. Someone authorized to manage memberships may still be barred from granting a specific role or modifying their own account.

### 7.2. Child scopes must not expand parent privileges

When issuing narrowly scoped tokens or delegations, verify the child receives no extra actions, resources, or tenants outside its contractually granted scope. An empty scope must not turn into full privileges if policy defines it as zero grants.

If the recipient holds other independent permissions, separate permissions provided by the delegation from the recipient's total permissions. Otherwise, a test might wrongly conclude the child capability exceeded the parent when the extra permission came from another valid membership.

Self-contained tokens, refresh tokens, and memberships can have different lifetimes. Explicitly document when new or revoked permissions take effect; never assume editing the database immediately invalidates all old tokens.

## 8. Combining Authorization with State Machines, Caches, and Transactions

### 8.1. Right role in the wrong state must still be blocked

With the same valid approver, test approving requests in various states:

| State | What to Determine from Contract |
|---|---|
| `DRAFT` | Is approving an unsubmitted request allowed? |
| `SUBMITTED` | Eligible for approval, or missing a check step? |
| `APPROVED` | Does a retry return the old outcome or fail, and does it create extra effects? |
| `CANCELLED` | Is there a separate valid recovery path, or is approval completely forbidden? |
| Pending payment outcome | Can amount or approver be modified? |

Also create a request authored by the approver themselves to test self-approval prohibition. Holding `FINANCE_APPROVER` does not erase that condition. If the system requires multi-person approval, verify one person cannot count as multiple approvers using separate sessions or invocations.

### 8.2. Caches must not transfer permissions across contexts

Critical scenarios:

- Warm the cache using privileged staff, then call as a customer.
- Warm the cache in Tenant A, then switch tenant or object to B.
- Warm the cache for a read action, then try approving or editing.
- Modify owner, state, or membership and check per the agreed invalidation mechanism.
- Re-run the same scenario with a cold cache to separate policy bugs from decision-reuse bugs.

Cache keys and invalidation must match the factors the decision actually depends on. Caching solely by role or user may miss action, scope, or object context.

### 8.3. Permission revocation and in-flight operations

Specify upfront the effective point of revocation: immediate, after a published propagation interval, or at next token issuance in a given design. Sensitive financial operations must clearly define how to handle requests that passed authorization checks yet have not committed.

An integration test can coordinate:

1. An approval request starts with a valid principal.
2. Pause at a controllable milestone prior to business updates.
3. Revoke membership, lower limits, or transition the request to another state.
4. Let the request resume and check against the specified effective point.
5. Reconcile committed data, reservations, and outbound commands.

Depending on design, verify data versioning, conditional updates, locks, or re-evaluation at the consistency boundary. Tests must verify contract outcomes rather than asserting a specific lock mechanism alone solves every authorization issue.

Two concurrent valid requests must also never add up to an entitlement exceeding limits. Individual approval authority and total-amount invariants must hold under concurrency; idempotency handles only the exact intent scope it represents.

## 9. Indirect Privilege Escalation Paths

### 9.1. Workers becoming unauthorized proxies

A worker often runs with a broad service account spanning multiple tenants. If it blindly trusts `tenantId`, `userId`, or `approved=true` in a payload, a caller can trick the worker into doing work they are unauthorized to perform. This is a situation where a privileged component is abused to execute an out-of-scope request on someone's behalf.

The design must establish work origin, object scope, and authorization decision points. Jobs may need binding to actor, tenant, business intent, resource, and authoritative decision evidence. Whether current permissions are re-evaluated or the intake decision stands must follow the contract, especially when permissions are revoked between the two steps.

Test cases should include:

- Customer calling an API to enqueue a financial job without required permissions.
- Valid actor, yet the resource in the job belongs to another tenant.
- Payload claiming an actor or tenant different from the authenticated identity.
- Queued job while membership changes before execution.
- Worker reprocessing the same business intent after timeout or restart.
- Resource state changing before the worker writes its result.

Evaluate the exact boundary under test. Directly injecting an arbitrary message into a queue via test admin privileges can test the worker's self-defense, yet it does not prove an external customer can produce that message. To draw conclusions about the API path, reproduce the path from customer identity to accepted job.

### 9.2. Bulk and import operations must check every item

Build a batch containing:

```text
item 1: object the actor is permitted to process
item 2: object owned by someone else in the same tenant
item 3: object in another tenant
item 4: object in a state disallowing the operation
```

The contract may choose whole-batch rollback or per-item results. In both cases, unauthorized items must not be updated or produce effects. In partial-result mode, error results must not leak data the actor lacks permission to view.

Do not test only batches where the first item is prohibited. An implementation checking only the first element can pass that test; permute positions of valid and unauthorized items. For imports containing tenant/owner/role fields, enforce the same field-level limits as regular update paths.

### 9.3. Search, export, and output files

Per-object read permissions must hold across listings, search, and data exports. Test tenant, owner, state, and ID filters from the fixture to ensure out-of-scope resources never appear.

For asynchronous exports, test permission to create the job, view job status, and download the output. Someone barred from calling the order API might still download another user's generated file if the download path checks only knowledge of `jobId`.

If the system uses time-limited download links or separate capabilities, the oracle must match the scope and lifetime of that mechanism. Do not assume every link requires the same session type, yet verify the link grants no broader scope than designed and returns data matching permissions.

### 9.4. Idempotency is not a license to bypass authorization

A bug can arise when the system queries the idempotency cache and returns an old outcome before checking whether the caller may view that outcome. Build a case:

1. An authorized actor executes the operation with a known test key.
2. Another actor or an actor in another tenant sends the same key.
3. Verify no out-of-scope resource or data is returned and no new effect occurs.

Key scope, handling of differing payloads, and status-read permissions must be specified. If permissions are revoked after an intent was accepted, completing the in-flight intent must follow the active-processing contract; it does not grant a new caller access to the result or allow issuing a new intent.

A request with a different key must also not bypass permission or state checks. Deduplication does not replace owner checks, tenant checks, or amount constraints.

## 10. Recording Evidence Sufficient to Fix Bugs and Assess Impact

### 10.1. Structure of a reproducible test case

| Component | Content to Record |
|---|---|
| Rule | Who can do what, in what scope, and under which conditions |
| Actor | Synthetic identity, tenant, role/membership, and real permissions per fixture |
| Baseline | Existing resource, owner/requester, state, policy version, and relevant money data |
| Control | Authorized actor performing the same type of operation on an equivalent baseline |
| Request | Method, route, payload, and ID relationships needed for reproduction |
| Expected | Decision, allowed response data, and prohibited effects |
| Observed | Redacted response, committed state, outbox, and fake transactions |
| Coordination | Clock, pause points, warm/cold cache, and worker schedule if affecting outcome |
| Limitations | What was proven and which paths remain untested |

Credentials need not appear verbatim in reports. Store actor names or fixture references and how test sessions are created, rather than copying tokens/cookies. Illustrative data should suffice for reproduction without real user data.

### 10.2. Describing impact using observed facts

A good finding might state:

> Customer A used their own session to invoke the approve operation on their own 40,000 VND refund request. The request transitioned from `SUBMITTED` to `APPROVED`, `approvedBy` recorded an ID lacking any finance role, and the fake provider recorded a refund. The control with a valid approver confirmed the fixture satisfied business preconditions. Neither token swapping nor database tampering was needed during reproduction.

This description pinpoints the entry point, missing privilege, and proven effect. If only the state changed without generating a payout, state that exact extent; do not assume money moved. If only one tenant and one action were tested, state that scope rather than concluding every tenant or feature is affected.

For response data leaks, record leaked fields or data groups using synthetic values. For role-assignment bugs, verify the new permissions actually take effect per the session/permission update contract; a `role` string echoed in a response without taking effect is insufficient to prove successful escalation.

### 10.3. Distinguishing policy flaws from implementation flaws

If documentation does not clarify whether support staff may create refund requests, settle the rule with the business owner. Never treat current behavior as proof that behavior is valid, nor flag a defect solely because a role name sounds "low."

Once policy is clear, trace the missing condition: function permission, object permission, tenant, editable field, state, limit, or evaluation timestamp. Accurate classification helps fix the responsible layer and locate sibling paths needing regression coverage.

## 11. Building Robust Regressions

### 11.1. Flaws in testing methodology itself

| Weak Testing Practice | Gap | How to Improve |
|---|---|---|
| Using only admin accounts | Fails to observe normal user limits | Create actors for each row of the permission matrix |
| Sending non-existent IDs | Only tests lookup failure | Use existing IDs and valid-principal controls |
| Checking only UI hidden buttons | Direct APIs may still execute | Call real business paths with low-privilege sessions |
| Using tampered tokens for all escalation tests | Invalid-signature branch stops before authz checks | Use valid tokens of low-privilege actors |
| Every prohibited case also has bad amount/state | Data conditions mask missing authz checks | Valid baseline, vary one primary boundary per case |
| Asserting only `403` | Data might be written or work queued | Compare committed state and external effects |
| Reusing baseline after a mutating control | State changed, results no longer comparable | Independent reset before each branch |
| Bulk test has prohibited item only first | Checking only first item still passes | Permute positions and mix items across scopes |
| Observing via the prohibited actor itself | Lack of visibility does not mean zero changes | Use a privileged test observation adapter |
| Mocking all authz checks and repositories | Fails to test real queries, binding, and transactions | Add integration tests at high-risk boundaries |

### 11.2. Using property testing to expand combinations

From the finalized matrix, you can generate many actor/resource pairs with an independent oracle:

```text
If the contract determines actor cannot perform action on resource:
    return no unauthorized data
    no protected business state changes
    no unauthorized external effects
```

The "cannot" condition must derive from the policy model or fixture, not from the API's own response. Using the API to decide which cases are prohibited would leave an always-allow implementation with zero negative test cases.

Useful generated variables include same/different owner, same/different tenant, relevant roles, state, requester/approver, and limits. Datasets must include valid allow cases to detect always-deny bugs or unexecutable fixtures.

For purely additive grant policies, you can check that reducing grants does not open extra permissions. However, explicit denies, forbidden role combinations, and separation of duties may require separate invariants; do not assume adding a role must always preserve monotonic access. Object properties and business oracles remain necessary even when a relational property passes.

### 11.3. Stress-testing the suite with faulty assumptions

The regression suite should fail if the implementation:

- Drops the role check on the approval endpoint.
- Drops the tenant or owner filter when looking up the resource.
- Checks only the parent object and updates the child object by independent ID.
- Directly binds `approvedBy`, `status`, `role`, or `tenantId` from an unauthorized payload.
- Allows a tenant admin to grant roles outside the delegated set.
- Returns idempotency results to another principal before checking access scope.
- Enqueues outbox work before checking permissions and then returns an error.
- Reuses a cached decision from another user, action, or tenant.

No dedicated mutation-testing tool is needed to ask these questions. Each faulty change corresponds to a defect class that fixtures and assertions must distinguish. High code coverage without those controls can still let privilege escalation slip through.

### 11.4. Evaluating coverage using meaningful tuples

Track tested combinations of `(actor category, action, resource relation, tenant relation, state, entry point)`. For financial actions, add limits and intent/attempt states when they affect permissions or invariants.

You do not need every Cartesian product if cost is prohibitive; prioritize high-impact boundaries and paths sharing logic. Document uncovered areas—especially alternate endpoints, workers, bulk paths, and historical data. Raw request or role counts alone do not prove test quality.

## 12. Hands-on Exercise and Completion Criteria

Choose a price-adjustment or refund-approval flow and execute:

1. Write a permission matrix by actor, action, owner, tenant, state, and limits if any.
2. Build a fixture with two customers in the same tenant, one customer in another tenant, an approver per tenant, and a role manager with a bounded scope.
3. Prove a permitted control succeeds on a valid baseline; reset before each subsequent case.
4. Use a valid customer session to call the approval function directly, then test an actor with the right role in the wrong tenant.
5. Swap IDs to an existing resource of another customer; test mismatched parent/child relationships.
6. Send privileged fields outside the actor's permissions; check actually stored values per the reject/ignore contract.
7. Test self-assigning roles, granting roles outside delegated scope, and altering roles of members in another tenant.
8. Test self-approval, step skipping, repeating completed steps, and ineligible states.
9. Add a mixed-permission bulk case, plus a worker or export case if the application exposes those paths.
10. Test warm/cold cache, retries using the same key, and permission revocation per the specified effective point.
11. Reconcile responses, committed data, reservations, outbox, and fake adapter effects; separate valid audits from prohibited business changes.
12. Save reproduction evidence using synthetic data and turn discovered cases into permanent regressions.

Completion is reached when each critical boundary has **an explicit rule**, **a valid control**, **a targeted escalation case**, and **an oracle checking both data and effects**. Unsettled policies must be recorded as open questions to resolve rather than picking expected values arbitrarily.

Privilege escalation testing proves its value when it demonstrates a principal's permissions bind to the right object and right business step across all relevant execution paths. Combining authorization checks with state machines, transactions, idempotency, and effect observation prevents unauthorized actions that login checks or UI hiding alone cannot guarantee.
