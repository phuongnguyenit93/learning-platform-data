# Workflow integration tests

## 1. Lesson objective

In the **Testing Strategy** chapter of the business logic security module, workflow integration tests are integration tests that execute a sequence of business operations across multiple components to verify that the system produces only valid outcomes. The focus is on the relationships between steps: who may perform an action, on which object, when, with which approved data, and how many times.

For example, testing a payment endpoint in isolation may prove that the JSON is well-formed and the caller is authenticated. Workflow testing must additionally prove that the order was approved by an authorized person, the price was not modified after approval, and a retry does not create an extra charge.

OWASP describes testing workflow circumvention by attempting to skip steps, reorder actions, or repeat operations to reach outcomes outside the intended process. This lesson uses that approach to design integration cases backed by evidence in data and side effects. See [OWASP WSTG — Circumvention of Work Flows](https://wstg.owasp.org/latest/4-Web_Application_Security_Testing/10-Business_Logic/06-Circumvention_of_Work_Flows/).

After this lesson, you will be able to:

- Translate business rules into testable invariants.
- Design test cases for valid flows, abused flows, and the intersections between them.
- Verify object-level permissions, transaction atomicity, and approval validity.
- Test duplicate requests, concurrent execution, and mid-step failures.
- Choose evidence strong enough to detect cases where an API returns an error yet the system still records funds or dispatches commands.

## 2. Distinguishing testing scopes

| Test type | Primary question | Example |
| --- | --- | --- |
| Unit test | Is a single rule or state transition function correct? | An order creator cannot self-approve |
| Single-operation integration test | Do endpoint, security, service, and database work together properly? | Approval command stores the right approver and content version |
| Workflow integration test | Does a sequence of operations preserve invariants across boundaries? | Approve order, edit price, then attempt payment using stale approval |
| End-to-end test | Does the journey through the entire deployed system work? | User interacts via browser, pays through sandbox, and receives notification |

Terminology may vary across teams. In this lesson, a workflow integration test goes through the application's real API, authentication and authorization mechanisms, business services, transactions, and real test-environment database. External services may be replaced by a stateful simulator.

There is no need to involve a browser in every case. An HTTP request calling the final step directly often tests UI bypass more clearly. A few end-to-end cases remain useful to verify that deployment configuration and real integrations match the tested contract.

## 3. Lock down a concrete business contract before writing tests

Consider an internal purchasing system for multiple organizations. Each order belongs to a tenant, is created by a requester, and is approved by an eligible approver. The creator cannot self-approve. The approver must belong to the same tenant and have an approval limit sufficient for the order total.

This is the **lesson's example contract**, not a default rule for every system:

1. A requester may create, submit for approval, and pay for their own order in the current tenant.
2. The server computes the total from authorized pricing data and applicable policies; a client-sent total is not authoritative.
3. Approval is bound to the order content and amount at the time of approval.
4. Editing data affecting the amount or beneficiary after submission must return the order to draft and invalidate any prior approval.
5. Only a validly approved order may initiate payment.
6. Each order has at most one successful charge. Retrying the same operation is allowed, but must not collect additional charges.
7. An order currently in payment cannot have its content edited or be cancelled immediately as if it had not been sent to the payment gateway.
8. Total successfully refunded amount plus reserved refund amounts must not exceed the captured amount.

### 3.1. Minimal state model

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: Submit for approval
    SUBMITTED --> APPROVED: Valid approval
    SUBMITTED --> DRAFT: Edit protected content
    APPROVED --> DRAFT: Edit protected content
    APPROVED --> PAYMENT_PENDING: Create payment operation
    PAYMENT_PENDING --> PAID: Confirm capture
    PAYMENT_PENDING --> APPROVED: Confirm final failure
    DRAFT --> CANCELLED: Cancel
    SUBMITTED --> CANCELLED: Cancel
    APPROVED --> CANCELLED: Cancel
```

Arrows indicate possible state transitions, not the complete set of enabling conditions. Each transition must also satisfy permissions, tenant scope, content version, and monetary constraints.

A timeout does not prove payment failure. If it is unknown whether the payment gateway has captured funds, the order remains in a pending state or a reconciliation state per design. Only the branch with a confirmed final failure may return to `APPROVED`.

The model above does not depict expiration, rejection, or refund states in full. When a product has those states, include them in the model and test the related branches instead of extrapolating from a simplified diagram.

### 3.2. Separating content version and row version

Distinguish two concepts when expressing the test contract:

- `contentVersion`: increments when data requiring approval changes, such as quantity, applicable price, currency, or beneficiary.
- `rowVersion`: used for optimistic concurrency conflict detection; may increment when the state transitions from approved to payment pending.

For example, an approval stores `approvedContentVersion = 7` and `approvedAmount = 1_000_000 VND`. Payment must use content version 7 with the same amount and currency. Avoid accidentally invalidating an approval just because a technical update incremented `rowVersion`.

Conversely, if a quantity change advances `contentVersion` to 8, a signature or approval token for version 7 must no longer be accepted.

## 4. Write invariants before writing scenarios

An invariant is a property that must hold across all observable states under the contract, especially after transaction commits and after asynchronous processing converges.

| ID | Invariant to protect | Observable evidence |
| --- | --- | --- |
| I1 | Only authorized principals act on orders in the matching tenant | Order, tenant, actor, and authorization decision |
| I2 | No payment operation created without a valid approval | State, approval record, operations table, and outbox |
| I3 | Payment content and amount match the approved content | `contentVersion`, amount, currency, and pricing inputs |
| I4 | An order has at most one successful charge | Transaction ledger and charge ledger of the payment gateway simulator |
| I5 | Retries create no additional business effects for the same operation | Idempotency record, operation ID, and charge count |
| I6 | A business change and its corresponding event intent commit or roll back together | Order, operation record, and outbox in the database |
| I7 | Total refunded plus total reserved refunds does not exceed captured amount | Refund ledger and refund requests in pending states |
| I8 | Allow decisions rely on data still valid at the defined decision point | Order version, permission policy, and change history |

A rejected request may create a security audit record or increment monitoring counters. Therefore, "no changes" should be understood as **no forbidden business mutations**, not that the database must write absolutely nothing.

With asynchronous processing, there can be a window where the payment gateway has captured funds while the order is still `PAYMENT_PENDING`. This intermediate state must have corresponding operation and reconciliation data; do not require two independent systems to update instantaneously as a single transaction.

## 5. Choosing an integration boundary that catches real bugs

An appropriate test setup includes:

```text
HTTP test client
    -> real authentication and authorization filters
    -> real controllers and application services
    -> real domain policies and transactions
    -> database using real migrations
    -> real outbox worker
    -> payment simulator with a charge ledger
```

The test database should be the same database engine as production, especially when tests involve locks, unique constraints, isolation levels, or engine-specific queries. In-memory databases can behave differently in these areas.

Keep the components protecting invariants real: authorization policies, tenant-filtered queries, idempotency mechanisms, transactions, data constraints, and event processors within the test case's scope. If you mock the business service to always return "approved", the test no longer proves that approval is checked.

The payment simulator should support:

- Recording the number of received requests separately from the number of successful charges.
- Binding charges to merchant, operation ID, amount, and currency.
- Simulating receiving and capturing funds while dropping the response.
- Returning deterministic failure or indeterminate outcomes.
- Redelivering webhooks, delivering out of order, and reusing the same event ID.
- Honoring the idempotency contract of the simulated service.

The simulator's behavior must adhere closely to the integration contract. A mock that always returns `200 OK` is insufficient to test recovery after a timeout. Dedicated contract cases or a sandbox help detect discrepancies between the simulator and the real provider.

## 6. Build a matrix instead of merely listing endpoints

Each test case should specify at least: initial state, actor, object, action sequence, abuse variant, and invariant to verify.

| Case | Sequence or variant | Expected business outcome |
| --- | --- | --- |
| Standard flow | Create → submit → another user approves → pay | One charge matching the approved amount |
| Skip step | Create → call pay directly | Rejected; no payment operation or capture command |
| Out-of-order | Approve while order is still draft | No effective approval recorded |
| Self-approval | Requester also holds approver role and approves own order | Still rejected per separation-of-duties rule |
| Wrong object | Same-tenant user swaps ID to another user's order | Cannot pay for an order outside their scope |
| Wrong tenant | Approver in tenant A approves tenant B's order | No order mutation or unauthorized data disclosure |
| Stale approval | Approve → edit quantity → pay | Old approval is no longer usable |
| Price tampering via payload | Inject `total`, `approvedAmount`, or `status` into request | Does not use client-dictated price or status |
| Replay | Resend same key and same content | Creates no extra charge |
| Key conflict | Reuse key with different content | Handled per conflict contract; does not mistakenly return old result |
| Two keys | Send two payment requests for the same order using two different keys | Still at most one charge |
| Permission revocation | Submit → revoke approver permission → attempt approval | Decided per published permission-validity policy |
| Expiration | Pay just before, at, and after approval deadline | Satisfies defined time-boundary convention |
| Cancel vs. pay | Two concurrent operations on an approved order | Only outcomes compatible with a valid ordering are accepted |
| Concurrent refunds | Two individually valid refund requests whose sum exceeds captured amount | Refunded plus reserved total stays within limit |
| Fake callback | Callback for wrong order, wrong amount, or unauthenticated | Order is not marked paid |
| Duplicate callback | Re-process the same payment confirmation | Does not duplicate ledger entries or fulfillment commands |

There is no need to execute the full Cartesian product of every variable. Prioritize combinations capable of breaking invariants, especially actor switches, state transitions, content changes, and communication with external systems.

Object-level permissions must be checked at the operation using the object; permission to invoke a feature is not enough to prove permission on every ID. This is the focus of [OWASP API1:2023 — Broken Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/).

## 7. Creating fixtures along proper security boundaries

A minimal dataset can include:

| Subject | Tenant | Permissions and relationships |
| --- | --- | --- |
| Alice | A | Requester, owns order A1 |
| Bob | A | Approver with sufficient limit, not the creator of A1 |
| Carol | A | Another requester, has no permission to pay for A1 |
| Dave | B | Requester, owns order B1 |
| Erin | B | Approver with sufficient limit for B1 |

Initializing accounts, tenants, and product catalogs with infrastructure fixtures is reasonable. For cases proving a normal flow, create the order and advance it to the required state using real application commands.

If you directly insert a row with `status = APPROVED`, the test might overlook that the system fails to store the approver or approved version. Direct fixtures remain useful for reproducing legacy data, corrupted data, or migration scenarios, but that distinct purpose must be documented explicitly.

When calling APIs, use the authentication mechanism that the application actually verifies: test-environment accounts or tokens signed by a test issuer trusted by the test configuration. Do not assume adding an `X-Role: ADMIN` header is equivalent to an authenticated principal.

Each test needs distinct IDs for tenant, order, idempotency key, and correlation ID. Isolate database data as well as queues, payment simulator state, and background jobs. Rolling back only the test thread's transaction does not clean up data committed by an HTTP server or worker running on another thread.

## 8. Java examples: verifying action sequences and postconditions

The snippets below are **illustrative JUnit-style code** using a project-provided testing DSL. They are not a copy-paste-ready runnable class.

DSL conventions:

- `flow.draftOwnedBy` and `flow.approvedOwnedBy` invoke real APIs in valid order.
- `api` is an HTTP client to the test server; the passed identity is converted into valid authentication credentials.
- `probe` reads committed data over a separate connection; it does not use ORM entities sitting in a stale persistence context.
- `gateway` queries the payment simulator's charge ledger.
- `businessSnapshot` captures only the business fields and records to protect, excluding security audit logs allowed on rejection.
- `awaitPaid` waits with a timeout and returns once the state and related evidence have converged.

In this illustrative API contract, invalid state returns `409 STATE_CONFLICT`, hidden object access returns `404`, and an accepted new payment request returns `202`. Products may choose different codes; tests must follow the product contract and always verify postconditions.

### 8.1. Cannot pay when skipping the approval step

```java
@Test
void paymentCannotSkipApproval() {
    var order = flow.draftOwnedBy(alice, "SKU-A", 1);
    var before = probe.businessSnapshot(order.id());

    var response = api.pay(
        alice, order.id(), "pay-skip-approval",
        new PayRequest("test-payment-method")
    );

    assertEquals(409, response.status());
    assertEquals("STATE_CONFLICT", response.errorCode());
    assertEquals(before, probe.businessSnapshot(order.id()));
    assertEquals(0, probe.paymentOperationCount(order.id()));
    assertEquals(0, probe.paymentOutboxCount(order.id()));
    assertEquals(0, gateway.successfulChargeCount(order.id()));
}
```

Checking for zero payment operations or payment outbox rows helps prove no charge command was scheduled. If the system also has a direct call path to the payment gateway or another queue mechanism, add corresponding observations; do not infer "no charge" from a single empty table.

### 8.2. Editing data invalidates prior approval

```java
@Test
void changedContentRequiresFreshApproval() {
    var order = flow.approvedOwnedBy(alice, bob, "SKU-A", 1);
    long approvedVersion = probe.order(order.id()).contentVersion();

    api.changeQuantity(alice, order.id(), "SKU-A", 2)
        .expectStatus(200);

    var changed = probe.order(order.id());
    assertEquals("DRAFT", changed.state());
    assertTrue(changed.contentVersion() > approvedVersion);
    assertFalse(probe.hasEffectiveApproval(order.id()));

    api.pay(
        alice, order.id(), "pay-with-old-approval",
        new PayRequest("test-payment-method")
    ).expectError(409, "STATE_CONFLICT");

    assertEquals(0, probe.paymentOperationCount(order.id()));
    assertEquals(0, gateway.successfulChargeCount(order.id()));

    api.submit(alice, order.id()).expectStatus(200);
    api.approve(bob, order.id()).expectStatus(200);

    var approval = probe.effectiveApproval(order.id());
    assertEquals(changed.contentVersion(), approval.contentVersion());
    assertEquals(changed.totalVnd(), approval.approvedAmountVnd());

    api.pay(
        alice, order.id(), "pay-after-new-approval",
        new PayRequest("test-payment-method")
    ).expectStatus(202);

    flow.awaitPaid(order.id(), Duration.ofSeconds(5));

    assertEquals(1, gateway.successfulChargeCount(order.id()));
    assertEquals(
        changed.totalVnd(),
        gateway.onlySuccessfulCharge(order.id()).amountVnd()
    );
    assertEquals("VND", gateway.onlySuccessfulCharge(order.id()).currency());
}
```

This case both proves the attack path is blocked and verifies the user can continue the valid flow after re-approval. It also verifies that the actual captured amount matches the new content.

If the product chooses to forbid editing an order after approval, the expected outcome must change to "the edit request is rejected and the old version remains intact". Do not impose a revert-to-draft policy when the actual contract does not allow it.

### 8.3. Right role in the wrong tenant must still be blocked

```java
@Test
void approverCannotApproveAnotherTenantsOrder() {
    var foreignOrder = flow.submittedOwnedBy(dave, "SKU-B", 1);
    var before = probe.businessSnapshot(foreignOrder.id());

    api.approve(bob, foreignOrder.id()).expectStatus(404);

    assertEquals(before, probe.businessSnapshot(foreignOrder.id()));
    assertFalse(probe.hasEffectiveApproval(foreignOrder.id()));
    assertEquals(0, probe.paymentOutboxCount(foreignOrder.id()));

    // Control case: the truly authorized actor can still approve.
    api.approve(erin, foreignOrder.id()).expectStatus(200);
}
```

The valid control case distinguishes "the system protects correctly" from "every call fails due to a broken fixture or authentication". Same-tenant cases are also needed, because a tenant-filtered query alone does not prove ownership or object-level permission checks.

## 9. Testing idempotency by business effect

Idempotency is the ability to handle retries without repeating protected effects. Distinguish:

- The same request resent because the client did not receive a response.
- Two requests with different keys both attempting to collect money for the same order.
- Same key with modified content.
- Another user attempting to use a known key to read back results outside their permission.

| Scenario | What to verify |
| --- | --- |
| Same key, same content, sequential execution | Returns the same operation ID per contract; only one charge |
| Same key, same content, concurrent submission | May report in-progress or return existing result; does not create two independent operations |
| Same key, different meaningful content | Does not mistakenly return old result as if new content was processed |
| Different key, same already-paid order | Business constraints still prevent a second charge |
| Client timeout after server committed | Retry traces back to the old operation and creates no new charge |
| Provider captured funds but response was lost | Reconciliation or retry with stable operation ID; does not arbitrarily create a new transaction |
| Unauthorized actor replays another's valid key | Receives no sensitive result and causes no business effect |
| Key retention expires | Paid order remains protected by state and business constraints |

Key scope must be declared, such as by tenant, principal, and operation type. If the contract allows multiple actors to retry an authorized operation, the scope must reflect that policy. Also test the case where two tenants use identical key strings.

The request fingerprint must reflect meaningful fields per contract, such as target object, payment method, or currency when allowed. Avoid treating JSON property reordering as a business change if the API considers both payloads equivalent.

Finding a result in the idempotency store must not automatically skip current access permission checks. Test retrying after an actor's permissions are revoked or object access is lost, with expectations based on the defined validity policy.

For payment gateways, the number of HTTP calls can exceed one while the number of charges remains one. Counting mock calls and requiring it to always equal one can break tests when legitimate retry logic is working properly.

## 10. Concurrency testing with independent requests

A typical bug:

```text
Request A reads APPROVED order
Request B reads APPROVED order
Request A creates payment operation
Request B creates payment operation
Both operations are sent to the payment gateway
```

Sequential tests rarely expose this bug. Run two requests across two independent transactions and verify the final state along with all side effects.

The following snippet synchronizes the start time on the client side:

```java
@Test
void differentKeysCannotChargeOneOrderTwice() throws Exception {
    var order = flow.approvedOwnedBy(alice, bob, "SKU-A", 1);
    var ready = new CountDownLatch(2);
    var start = new CountDownLatch(1);
    var pool = Executors.newFixedThreadPool(2);

    try {
        Callable<ApiResponse> first = () -> {
            ready.countDown();
            if (!start.await(5, TimeUnit.SECONDS)) {
                throw new AssertionError("Start gate timed out");
            }
            return api.pay(
                alice, order.id(), "parallel-key-1",
                new PayRequest("test-payment-method")
            );
        };

        Callable<ApiResponse> second = () -> {
            ready.countDown();
            if (!start.await(5, TimeUnit.SECONDS)) {
                throw new AssertionError("Start gate timed out");
            }
            return api.pay(
                alice, order.id(), "parallel-key-2",
                new PayRequest("test-payment-method")
            );
        };

        var resultA = pool.submit(first);
        var resultB = pool.submit(second);
        assertTrue(ready.await(5, TimeUnit.SECONDS));
        start.countDown();

        var responseA = resultA.get(10, TimeUnit.SECONDS);
        var responseB = resultB.get(10, TimeUnit.SECONDS);
        assertions.assertAllowedConcurrentPaymentResponses(
            responseA, responseB
        );

        flow.awaitPaid(order.id(), Duration.ofSeconds(5));

        assertEquals(1, probe.successfulCaptureCount(order.id()));
        assertEquals(1, gateway.successfulChargeCount(order.id()));
        assertEquals(
            probe.effectiveApproval(order.id()).approvedAmountVnd(),
            gateway.onlySuccessfulCharge(order.id()).amountVnd()
        );
    } finally {
        start.countDown();
        pool.shutdownNow();
        assertTrue(pool.awaitTermination(5, TimeUnit.SECONDS));
    }
}
```

The HTTP client in the example must be thread-safe or create a separate session per request. Connection pool and server settings must also allow both requests to actually progress concurrently.

The `assertAllowedConcurrentPaymentResponses` helper must check against the concrete contract. For instance, one request receives `202` and the other receives `409 ALREADY_PROCESSING`; another system might return the same operation ID to both. Do not arbitrarily accept any error code just to make the test green.

### 10.1. A start gate does not prove the exact bug window was hit

Two requests starting close together may still execute sequentially. To reproduce an important race more deterministically, place a controllable test hook at the appropriate server boundary:

- For optimistic concurrency designs, let both transactions read the initial version before allowing either to write.
- For pessimistic locking designs, observe the second transaction waiting on the lock and verify it re-reads conditions after the first transaction commits.
- Do not place a barrier requiring both requests to enter past an exclusive lock acquisition; the second request may never reach the barrier.

Hooks only coordinate execution scheduling; they must not alter policies or bypass transactions. If fault injection is needed, enable that configuration only in the test environment.

Beyond two payments, test operation pairs with business conflicts: payment vs. cancel, approval vs. content edit, two coupon applications, and two refund requests. Outcomes must correspond to a valid execution order permitted by the contract.

## 11. Testing transactions and mid-step failures

Testing only when every component succeeds misses many logic bugs. Place failure points at boundaries where data or side effects begin to change.

| Intentionally injected failure point | What to verify after failure or recovery |
| --- | --- |
| Failure before commit after editing order but before writing outbox | Order mutation, payment operation, and outbox all roll back together |
| Database committed but server has not returned HTTP response | Retry identifies the existing operation; no new payment operation created |
| Outbox committed but worker has not picked it up | Once worker resumes, command is processed and remains tied to the old operation |
| Worker dispatches successfully then crashes before marking sent | Redelivery does not create duplicate charges or business effects |
| Payment gateway captured funds but returned timeout | Order remains in an appropriate indeterminate state; reconciliation finds the charge |
| Callback processed then ACK lost | Redelivery does not add capture ledger entries or fulfillment commands |
| Callback reports capture for wrong amount or wrong currency | Order does not transition to validly paid; recorded for reconciliation |
| Post-processing step fails after capture | Do not claim the charge can be rolled back; run retry or compensation flow per design |

Suppose the system must atomically save an order state transition and a payment intent in the outbox. Rollback tests must read both after the transaction fails. Simply verifying that the service throws an exception does not prove rollback occurred.

A database transaction cannot automatically roll back a charge already executed at an external provider. Therefore, do not design an oracle assuming "any exception restores all systems to their prior state". Verify the pending-reconciliation state, stable operation identity, and defined compensation behavior.

With an outbox, messages may be redelivered. The goal to prove is that redelivery does not duplicate business effects. Do not infer system-wide "exactly once" guarantees from a single test with one message.

### 11.1. A complete recovery scenario

```text
Given: approved order, no charges yet
And: simulator will capture funds then drop the response
When: requester submits payment command
Then: simulator records exactly one charge
And: application does not prematurely treat timeout as a final failure

When: client retries and worker performs reconciliation
Then: application finds the same payment operation
And: order eventually transitions to PAID
And: capture ledger has exactly one successful record
And: simulator still has only one charge matching the approved amount
And: all remaining pending commands for the order are processed or validly closed
```

If the application uses status polling on retry instead of a reconciliation worker, adjust the execution step to match the architecture. The invariants on charge count and amount remain the same.

## 12. Asynchronous processing: choosing the right time to assert

In queued systems, `202 Accepted` usually indicates only that work was accepted. Do not use it as proof that funds were captured.

A good wait condition consists of a maximum deadline and an observable business condition. For instance, for an order:

1. The order reaches the expected final state.
2. Related payment operations have finished or reached a pending state allowed by the contract.
3. Outbox and consumers within the test scope have finished processing related work.
4. The external charge ledger and internal ledger reconcile with matching amount, currency, and operation ID.

In the Java examples, `awaitPaid` should implement the corresponding convergence condition in the controlled test environment. If the helper only waits to see `state = PAID`, add a step to wait for any remaining commands before asserting there are no duplicate charges.

Do not use `Thread.sleep(3000)` as a completion condition. It can be too short on a busy machine and too long when everything has already finished. Use bounded polling or a completion signal, and output diagnostics about pending operations and messages upon timeout.

For negative claims such as "no charge command issued", seeing a count of 0 immediately after the response is insufficient if a worker can still create the command afterward. Depending on architecture, either prove no payment intent was created in the transaction or let related work drain before checking again.

A finite wait cannot prove an event will never happen in the future. Confidence comes from controlled work modeling, constraints protecting invariants, and observations at the appropriate execution boundaries.

## 13. Testing time, sessions, and permission changes

A workflow may span minutes or days. Do not hold all assumptions from the first step constant for later steps.

### 13.1. Approval expiration

If the contract requires `now < approval.expiresAt`, test:

- Just before expiration: proceeds when other conditions are valid.
- Exactly at expiration: rejected.
- After expiration: rejected and creates no payment operation.
- Approval already expired, yet client resends an old timestamp or approval token: does not alter server-side time.

Use a controllable clock in the test environment instead of waiting for wall-clock time. If time is obtained from the database or another service, control or seed data according to that time source; swapping a `Clock` inside one service may not affect the rest of the system.

Also lock down when validity is evaluated: at command intake, at operation creation, or when a background job executes. When a request starts before expiration but processes after expiration, tests must follow the published rule.

### 13.2. Permission changes between steps

For example: Bob can view the order, then has his limit lowered or loses the approver role before submitting the approval command. Tests must verify that the decision point reads the effective permission source as designed.

Self-contained tokens may carry claims valid until expiry if the system has no early revocation mechanism. Do not write tests assuming a database permission update immediately invalidates every old token when the product provides no such guarantee. Instead, state the validity policy and accepted risk clearly, and test the re-authentication or permission-lookup mechanism the design actually provides.

For sensitive operations, distinguish the permissions of the user initiating the command from those of the service account running the worker. The fact that a worker has technical permission to call a provider does not make a command created by an unauthorized user valid.

## 14. Testing refunds as a budgeted workflow

Refunds clearly illustrate how individually valid requests can still break an aggregate invariant.

Suppose `100_000 VND` has been captured. Two concurrent refund requests, each for `60_000 VND`, are both smaller than the captured amount if checked independently. However, accepting both exceeds the refund budget.

An integration case needs to:

1. Create a successful capture via the valid flow.
2. Submit two refund requests concurrently using two different keys.
3. Verify that reserving the refund budget happens safely inside transactions.
4. Let workers process the accepted requests.
5. Reconcile the refunded amount at the simulator against the refund ledger.

The primary oracle is:

```text
successfulRefundAmount + reservedPendingRefundAmount
    <= capturedAmount
```

When a refund moves from reserved to succeeded, it must not be counted twice. When an outcome is still indeterminate due to a timeout, do not release the reservation as if it had definitively failed.

After confirming a final failure and releasing the reservation, a new valid request must be able to proceed. Test this recovery capability as well to catch permanent-reservation bugs that cause the system to block legitimate actions.

## 15. Expanding with model-based testing

Some bugs only appear after long sequences of operations:

```text
create -> submit -> approve -> edit -> resubmit
-> re-approve -> pay -> retry -> duplicate callback
```

You can build a small reference model holding state, owner, tenant, content version, active approval, and monetary budget. A command generator produces both valid operations and operations that should be rejected.

After each committed step or defined convergence point, compare the system's outcome with the model and verify invariants. On failure, save the seed, command sequence, actors, simulated time, and injected fault points for replay.

The model should be independent of the implementation. Reusing the production policy function to compute expected answers risks reproducing the exact same bug in both the system and the oracle.

Separate two groups:

- Sequential chains to verify ordering, versioning, and permission validity.
- Controlled concurrent schedules to verify interactions between transactions.

Shrinking failing sequences turns a random finding into a short regression case. Cap sequence length and variant counts according to execution cost, then expand deliberately for high-risk invariants.

## 16. Organizing test suites and failure evidence

In CI, tests can be split by speed and risk level:

| Group | Typical content | Usage |
| --- | --- | --- |
| Stable core suite | Standard flow, step skipping, self-approval, cross-tenant, post-approval edit, replay | Run on changes affecting workflows |
| Deep integration suite | Transaction contention, post-capture timeout, crashes, and message redelivery | Run on changes to related mechanisms and in periodic project checks |
| Extended suite | Model-generated sequences, multiple schedules, and multiple fault points | Discover new scenarios; save minimal cases as regressions |

When a case fails, collect structured evidence:

- Test case ID, seed, correlation ID, and operation ID.
- Actor and tenant using test identifiers.
- Request sequence, response codes, and business errors.
- Order state, content version, and approved version.
- Amount, currency, capture ledger, refund ledger, and reservations.
- Outbox messages, consumer states, and simulator operation ledger.
- Activated fault points and which waiter timed out.

Never write real authentication tokens, real payment data, or provider secrets into test logs. Use synthetic data and test-environment tokens.

For race bugs, preserve evidence of the execution schedule or test hooks reached. Re-running repeatedly until the failure disappears is no substitute for understanding the invariant-breaking condition.

## 17. Mistakes that make tests green without protecting workflows

| Mistake | Why bugs slip through | Better design |
| --- | --- | --- |
| Checking only HTTP status codes | Error responses can occur after partial data writes | Verify committed state and side effects |
| Using only the highest-privilege actor | Never exercises separation of duties or object-level permissions | Create actors with different roles, owners, and tenants |
| Mocking all business logic | The rules under test were replaced by canned values | Keep invariant-protecting components real |
| Seeding every order in approved state | Fails to check the link between approval and content | Build state via real APIs for normal flows |
| Retrying only the same key | Fails to test the "one order charged at most once" constraint | Also test multiple keys for the same business action |
| Counting HTTP calls instead of charges | Legitimate retries may make multiple calls | Distinguish attempt count from successful effects |
| Wrapping the entire test in one transaction | Masks commits, contention, and worker behavior | Use independent requests and connections |
| Waiting a fixed duration | Does not prove work completed | Wait on business conditions with timeout and diagnostics |
| Testing only the primary UI flow | Secondary APIs, bulk actions, or callbacks may take another path | Map all write paths to the same invariants |
| Testing only blocked attacks | May end up blocking valid follow-up flows too | Add control cases and verify legitimate continuation |

In particular, inspect data-modification paths such as `PUT`, `PATCH`, bulk operations, administrative features, or internal commands that the system actually provides. A quantity-update path that skips invalidating approval can break every guarantee of the main update path.

Callback endpoints are also workflow inputs. Test callback authentication, relationships among merchant, payment operation, and order, amount, currency, event ID, and transition validity. Do not trust a `status = SUCCESS` field solely because the payload is well-formed.

## 18. Checklist for completing test design

A workflow integration test suite is well-grounded when it can answer the following questions:

- Which invariants are being protected, and which test cases cover each invariant?
- Are there valid paths proving that fixtures, authentication, and business flows work?
- Have step skipping, reordering, post-approval editing, and direct calls to the final step been tested?
- Have same-tenant wrong-object, wrong-tenant, and self-approval cases been tested?
- Is the approved content version distinguished from the row version used for concurrency?
- Have duplicate keys, conflicting keys, and multiple keys for one action been tested?
- Are there concurrent requests across independent transactions with evidence that the target bug window was exercised?
- Have failures before commit, after commit, and after external effects been tested?
- Are ledgers, outbox, state, and external side-effect logs reconciled after convergence?
- Are refunds or equivalent aggregate limits tested when the business includes those features?
- Can a failure be reproduced using the saved data, seed, and execution schedule?

The goal is to turn "users must follow the process" into measurable properties at real system boundaries. When a syntactically valid sequence of requests attempts to bypass permissions, reuse a stale approval, or duplicate effects, the test suite should pinpoint which invariant is threatened and what evidence shows it remains intact.
