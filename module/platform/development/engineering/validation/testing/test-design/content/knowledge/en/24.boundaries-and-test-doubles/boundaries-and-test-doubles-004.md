# When Call Count, Call Order, or Arguments Are Requirements

## Objectives and Scope

When testing a component that interacts with external systems or collaborators, the final outcome alone is sometimes not enough to prove correct behavior. An operation might return success while sending two payment charges, emitting events out of order, calling an external service with the wrong tenant, or writing sensitive data to logs. In such cases, call counts, call order, or arguments passed across a boundary are part of the contract that must be tested.

However, not every internal call is a requirement. If a function is called twice instead of once while users, persisted data, and integrated systems observe no difference, asserting the call count locks the test to an implementation detail. When the team restructures code, the test breaks even though product behavior remains right. Interaction testing should focus on meaningful boundary interactions: API calls, payment commands, queue messages, queries with performance bounds, emitted events, or collaborator calls mandated by a contract.

Within **VALIDATION_TESTING_TEST_DESIGN**, this lesson focuses on deciding when call count, call order, and arguments are testable requirements; how to use test doubles to observe interactions; and how to verify them without over-coupling to internal structure. Always start from requirements, API contracts, protocols, SLAs, security policies, or business decisions. If the source specifies only the outcome without dictating how it is achieved, do not invent expectations about internal call counts or ordering.

After this lesson, learners will be able to:

- Distinguish state/outcome testing from interaction testing.
- Identify which calls cross a boundary with business or technical significance.
- Distinguish exact, minimum, maximum, zero, and per-item call counts.
- Clearly distinguish an attempt, a request, a delivery, and a business transaction.
- Test call ordering for total sequences or partial happens-before relationships.
- Test asynchronous event ordering without assuming unguaranteed ordering.
- Verify exact arguments, semantically equivalent arguments, and fields to ignore.
- Choose stubs, fakes, spies, or mocks fitting the goal.
- Design tests for retries, idempotency, batching, timeouts, and error handling.
- Avoid verifying internal calls that do not belong to the contract.
- Handle asynchronous tests and avoid assertions tied to arbitrary wait durations.
- Document requirement sources, interaction evidence, and verification scope.

## 1. Interaction Testing at Boundaries

### 1.1. What Is a Boundary?

A boundary is where a component exchanges data, commands, or events with another component. A boundary can be:

- HTTP API or RPC between two services.
- An adapter calling a payment gateway.
- A repository accessing a database.
- A publisher sending messages to a broker.
- A client calling an email or SMS service.
- An adapter reading/writing files or object storage.
- A job queue between workers.
- An interface between a domain service and an identity system.

A boundary does not have to be a separate process or server. An internal interface can also be a test boundary if it is a stable contract relied upon by multiple components.

### 1.2. State Testing vs. Interaction Testing

State testing checks observable state or outputs after an operation:

- Order transitions from PENDING to PAID.
- Balance decreases by the exact amount.
- Record is persisted in a valid state.
- API returns the contract-specified status code.

Interaction testing checks how a component communicated with its collaborators:

- Payment gateway receives the right amount and currency.
- Publisher emits an event after the transaction commits.
- Shipping service is called only when the address is valid.
- Repository does not execute repeated queries per item.
- Retries reuse the same idempotency key.

Both approaches complement each other. One test may check both state and interactions if both are requirements. There is no need to verify every internal call when state/output already proves the behavior.

### 1.3. Example: A Payment Operation

A payment use case may:

1. Validate the request.
2. Check the order.
3. Create a payment request through an adapter.
4. Receive the result from the provider.
5. Update order state.
6. Emit a PaymentSucceeded event.

Testable requirements:

- Invalid order: do not call the payment gateway.
- Valid order: send the exact amount and currency.
- One payment operation must not create two charge transactions.
- Success event is emitted only after state is persisted.
- On provider timeout, handle according to the approved retry policy.

A test checking only a 200 response can miss double-charging. Conversely, a test verifying that an internal `validateOrder` function was called once adds no value if the contract does not require it.

## 2. When Do Interactions Become Requirements?

Call counts, ordering, and arguments are requirements when they affect committed behavior, correctness, safety, cost, or interoperability between components.

### 2.1. Interactions with Business Impact

Verify when a call produces a side effect:

- Charging or refunding money.
- Sending customer notifications.
- Creating shipping orders.
- Granting or revoking permissions.
- Recording transactions.
- Emitting events that trigger state changes in other systems.

For instance, a checkout request must create at most one charge request for a single business operation. This is a side-effect and idempotency expectation, not merely a mock detail.

### 2.2. Interactions with Security Impact

Verify when arguments or ordering affect permissions and data protection:

- Sending the right tenant or organization ID.
- Using the right principal and scope.
- Never calling sensitive services before authentication/authorization.
- Never writing passwords, access tokens, or secrets into logs.
- Never letting the caller override a trusted user ID with a request-supplied value.
- Passing the right audience or resource when minting tokens.

For instance, a user in tenant A must not cause an adapter to query tenant B resources. Checking only a 403 response may miss a bug where the system still queries the repository for the wrong tenant before rejecting.

### 2.3. Interactions with Protocol or Integration Contract Impact

Verify when the receiver requires:

- Specific protocol step ordering.
- Mandatory headers.
- Idempotency keys.
- Correlation IDs.
- Signatures or timestamps.
- A message sent only after commit.
- Subsequent requests depending on a token or handle returned by a prior request.

This is behavior that integration partners observe and depend on.

### 2.4. Interactions with Performance or Cost Impact

Some contracts include bounds or targets on call counts:

- At most one query per batch.
- No external service calls inside a loop.
- Cache hits do not touch the origin data source.
- One request does not trigger N+1 queries.
- Provider calls do not exceed quota.
- No retries beyond the specified limit.

If a requirement only states "respond within 200 ms," query count may be a diagnostic check rather than a contract. If the requirement states "at most two queries per batch of 100 records," query count is a direct acceptance criterion.

### 2.5. Interactions with Consistency and Ordering Impact

Verify when ordering determines correctness:

- Persist state before emitting events.
- Write audit records in the same transaction as business changes.
- Authenticate before calling external services.
- Create an inventory reservation before confirming shipment.
- Confirm commit before dispatching messages in a transactional outbox.
- Never send success notifications before the transaction completes.

If ordering is merely the sequence of private method calls with no effect on observable behavior, do not lock tests to that ordering.

### 2.6. Decision Table

| Question | If yes | Testing approach |
|---|---|---|
| Does the call cause an irreversible side effect? | Yes | Verify call count and idempotency |
| Does the receiver depend on call order? | Yes | Verify sequence or happens-before relationship |
| Do arguments affect tenant, permissions, money, or identity? | Yes | Verify arguments and data provenance |
| Are there quota, retry, or cost limits? | Yes | Verify count/bounds |
| Does the requirement specify only the final outcome? | Yes | Prefer state/output; verify interactions only as needed |
| Is the call purely an implementation detail? | Yes | Avoid mocking/verifying that call |

## 3. Identifying Exactly What Is Being Counted

A common mistake is writing "call only once" without defining what "once" means. In distributed systems, a single user action can produce multiple requests, retries, or deliveries.

### 3.1. Different Counting Units

Distinguish between:

- **User action:** the user's interaction.
- **Application command:** the business command inside the application.
- **Adapter invocation:** call from the application to the adapter.
- **Network request:** request actually sent over the wire.
- **Provider attempt:** request received or processed by the provider.
- **Business transaction:** uniquely identified business transaction.
- **Message publication:** publisher's send call.
- **Message delivery:** broker's delivery to a consumer.
- **Consumer processing:** consumer's execution of message handling.

One adapter invocation may be retried by an HTTP library into multiple network requests. One published message may be delivered multiple times by a broker. Tests must measure at the layer specified by the requirement.

### 3.2. Exactly Once, At Least Once, At Most Once

These three terms are not equivalent:

- **Exactly once:** precisely one time within the stated scope and definition.
- **At least once:** one or more times; the system must handle duplicates safely.
- **At most once:** no more than once; may not happen at all.
- **Zero times:** must not be called under specific conditions.
- **Bounded count:** count stays within a limit.
- **Per item:** count evaluated per element or per group.

In distributed systems, "exactly once" must clarify whether it means exactly-once effect, exactly-once processing, or exactly-once delivery. Exactly-once delivery is often hard to guarantee across retries and network failures. Many real systems combine at-least-once delivery with idempotent processing to achieve an exactly-once business effect.

### 3.3. Counting by Scope

For example, "each order creates only one payment intent" must clarify:

- Within one HTTP request?
- Within one use-case execution?
- Across the entire order lifecycle?
- Under the same idempotency key?
- When the request is resent after a timeout?
- When the user deliberately retries payment after a declined transaction?

Without specifying scope, two tests can count differently and reach opposite conclusions.

### 3.4. Example Distinguishing Counts

Suppose a client sends one request, the application calls the adapter once, the HTTP client retries twice, and the provider records one transaction via the idempotency key.

| Layer | Count |
|---|---:|
| User action | 1 |
| Adapter invocation | 1 |
| Network request | 3 |
| Business payment effect | 1 |

If the requirement caps network requests at two, this behavior fails. If the requirement only demands one payment effect, it may pass. Never use a mocked adapter to claim a single network call if the test does not observe the HTTP layer.

## 4. Testing Call Counts

### 4.1. Zero Calls

A zero-call expectation is often critical on rejected branches or where side effects must be prevented:

- Unauthorized request: do not call the service reading sensitive data.
- Cancelled order: do not call the charge gateway.
- Malformed input: do not forward downstream.
- Cache hit: do not query the origin data source if the contract guarantees cache hits avoid origin calls.
- Validation failure: do not emit success-path messages or audit side effects.

Example:

~~~python
def test_invalid_order_does_not_charge():
    gateway = Mock()
    service = OrderService(gateway)

    result = service.pay(order_with_invalid_total())

    assert result.error == "INVALID_ORDER"
    gateway.charge.assert_not_called()
~~~

This expectation is valid if the requirement prohibits charging on invalid orders. If a valid implementation may call a fraud-check service prior to validation, do not assert overly broadly that "no collaborator was called at all."

### 4.2. Exactly One Invocation

Use when the contract mandates a specific operation exactly once within a clear scope:

- One capture command per payment command.
- One PaymentSucceeded event per successful state transition.
- One audit record written per accepted change.
- One verification request per protocol rule.

~~~python
def test_successful_payment_creates_one_capture():
    gateway = Mock()
    gateway.capture.return_value = approved()
    service = PaymentService(gateway)

    service.capture(command_id="CMD-1", amount=50000)

    gateway.capture.assert_called_once()
~~~

If you only need to verify one adapter call in a single execution, `assert_called_once` suffices. If the requirement specifies one payment effect across repeated requests, you need integration or persistence-layer idempotency tests; a mock call count in one instance does not prove that.

### 4.3. At Most N Calls

Use when bounded limits apply:

- At most three attempts, including the initial attempt and two retries.
- At most one fallback call.
- At most one query per batch.
- At most five polls within a time window.

Explicitly state whether N includes the initial attempt or counts retries only. For example, `maxAttempts = 3` typically means three total attempts at most, but always follow the actual contract.

### 4.4. At Least One Call

Use when an action must occur, though retries or duplicate deliveries are permitted:

- Event published after commit.
- Notification enqueued.
- Audit record created.
- Consumer eventually processes the message.

If at-least-once is the requirement, tests should check that at least one emission occurs and the system tolerates duplicates. Do not assert exactly once if the architecture permits retries.

### 4.5. Per-Item or Per-Batch Calls

A test can verify:

- One request per batch.
- One permission check per resource.
- No separate per-item repository calls when a bulk API exists.
- One event per confirmed order.
- No message emitted for excluded items.

Define how counts behave for empty batches, chunked batches due to size limits, or failing elements. The requirement may be `ceil(N / batchSize)` rather than a fixed number.

### 4.6. Call Count Is Not Always Effect Count

An adapter may be called multiple times while idempotency ensures a single effect. Conversely, one call may trigger multiple side effects on the provider side. Pick the observation layer matching the requirement.

## 5. Testing Call Order

### 5.1. Total Order

Total order requires every operation to fall into one strict sequence:

~~~text
authenticate
    -> authorize
        -> reserve_inventory
            -> charge_payment
                -> confirm_order
~~~

Tests can assert the exact sequence if the contract requires all steps in that order. However, many flows only mandate certain happens-before relationships, not an ordering between every pair of operations.

### 5.2. Partial Order

Examples:

- Authentication must complete before accessing data.
- Inventory reservation must succeed before payment capture.
- Writing the order and outbox record must occur in the same transaction.
- Sending email and updating analytics can run concurrently after commit.

Required relationships:

~~~text
authenticate < read_sensitive_data
reserve_inventory < capture_payment
commit_order_and_outbox < publish_event
~~~

Do not enforce that email must be sent before analytics if the contract does not specify it. Overly tight tests can fail when the implementation switches to parallel execution even though behavior remains right.

### 5.3. Recording an Interaction Trace

Spies or fakes can record a trace:

~~~python
trace = []

inventory.reserve = Spy(trace, "reserve")
gateway.capture = Spy(trace, "capture")
publisher.publish = Spy(trace, "publish")

service.place_order(command)

assert trace.index("reserve") < trace.index("capture")
assert trace.index("capture") < trace.index("publish")
~~~

This is illustrative pseudocode. For concurrent calls, traces need correlation IDs or sequence markers to avoid mixing calls across simultaneous requests.

### 5.4. Assert Required Order, Not Incidental Order

If the requirement only states reserve must precede capture, assert that relationship. Avoid asserting the entire trace against an exact list if valid auxiliary calls can occur.

For example, do not require:

~~~text
[validate, load_config, reserve, write_metric, capture, log, publish]
~~~

if the ordering of `load_config`, `write_metric`, and `log` is not a requirement. Assert meaningful relationships:

~~~text
validate before reserve
reserve before capture
commit before publish
~~~

### 5.5. Ordering and Transactions

With databases and event publishing, watch commit boundaries:

- Publishing before commit can cause consumers to read uncommitted/non-existent data.
- Committing successfully while publishing fails can drop events.
- Updating the database and publishing independently can leave inconsistent state.

If the system uses a transactional outbox, the requirement may be writing both the business record and the outbox record in the same transaction, with a publisher reading the outbox afterward. Tests should check database atomicity and re-publishing capability rather than just asserting an immediate `publish` call inside the use case.

### 5.6. Ordering in Asynchronous Systems

Calling enqueue does not mean the consumer has finished processing. Distinguish:

- Send message command.
- Broker acknowledgement of receipt.
- Broker delivery.
- Consumer processing start.
- Consumer result commit.
- Message acknowledgement.

If a contract guarantees FIFO only within a partition, do not assert global FIFO across multiple partitions. If a broker permits redelivery, delivery order can differ under certain failure scenarios. Tests must reflect the platform's actual guarantees.

## 6. Testing Arguments Passed Across Boundaries

### 6.1. Arguments as Part of the Contract

Verify arguments whenever wrong values alter behavior:

- Amount and currency.
- Resource ID and tenant ID.
- User ID or principal.
- Idempotency key.
- Correlation ID.
- Timeout or deadline.
- Page size and cursor.
- Locale or timezone.
- Scope and audience.
- Retry policy.
- Version or content type.

Do not check only that a method was called. Calling the right number of times with the wrong amount or tenant is still a critical defect.

### 6.2. Exact Argument Matching

Use exact matching when the contract mandates specific values:

- Amount in minor units.
- Currency code.
- Order ID.
- HTTP method and path.
- Event type.
- Tenant ID.
- Idempotency key.
- Maximum page size.

Example:

~~~python
gateway.capture.assert_called_once_with(
    payment_id="PAY-100",
    amount_minor=125000,
    currency="VND",
    idempotency_key="ORDER-42-CAPTURE"
)
~~~

Do not use binary floating-point numbers for money if the contract specifies decimals or minor units. Check types, scale, and rounding rules.

### 6.3. Semantic Matching

Some arguments may differ in representation while being semantically equivalent:

- Timestamps with different offsets representing the same instant.
- Case-insensitive headers per HTTP semantics.
- Query parameters in different order if the API treats them as a set.
- JSON objects with different key order.
- Filters equivalent after normalization.

Use matchers aligned with contract semantics instead of strict string/object equality, while preserving strict checks where duplicates, order, or multiplicity matter.

### 6.4. Partial Matching

When a request contains volatile fields like timestamps, trace IDs, or generated UUIDs, a test may verify only contract-relevant fields:

~~~python
request = gateway.capture.call_args.kwargs

assert request["amount_minor"] == 125000
assert request["currency"] == "VND"
assert request["tenant_id"] == "TENANT-A"
assert request["idempotency_key"] == "ORDER-42-CAPTURE"
assert request["correlation_id"] is not None
~~~

Do not compare whole objects if some fields may vary and are outside the goal. Conversely, do not omit tenant, currency, or security context fields just because they complicate setup.

### 6.5. Forbidden Arguments

Some expectations are negative assertions:

- Do not send passwords in query strings.
- Do not log access tokens.
- Do not forward client-supplied tenant IDs when the server must derive them from the principal.
- Do not send card security codes to persistent storage.
- Do not include personal data in events that do not require it.

Inspect requests, serialized payloads, and logs at the respective boundaries. Do not verify only that required fields are present; verify forbidden fields are absent.

### 6.6. Arguments Derived from Trusted Sources

If `tenant_id` must come from the authenticated principal, tests should create scenarios like:

- Principal belongs to TENANT-A.
- Request body attempts to pass TENANT-B.
- Adapter must be called with TENANT-A, or the operation must be rejected.
- TENANT-B from the payload must never be used.

This tests data provenance, not just equality.

## 7. Test Doubles and How Interactions Are Observed

A test double substitutes for a real collaborator in a test. Different double types serve different purposes.

### 7.1. Dummy

A dummy is passed to satisfy signatures and is never used. For example, an empty context for a branch that sends no notification. Do not use dummies when verifying interactions.

### 7.2. Stub

A stub returns predefined data or errors:

~~~python
gateway = Stub()
gateway.authorize_result = approved()
~~~

Stubs control scenarios to test component logic. They do not necessarily record call counts or ordering.

### 7.3. Fake

A fake is a simple implementation with realistic behavior at the required level, such as:

- In-memory repository.
- Fake message queue.
- Fake clock.
- Fake payment provider storing transactions in memory.

Fakes suit testing state and small-scope integration flows. Avoid fakes that diverge noticeably from the real system's contract.

### 7.4. Spy

A spy records calls, arguments, and timing:

- Call count.
- Arguments.
- Order.
- Return values.
- Exceptions.
- Timestamps or sequence numbers.

Spies are useful when observing interactions while retaining real or fake behavior.

### 7.5. Mock

A mock is a test double with pre-declared interaction expectations. The test fails if interactions do not match expectations.

Example:

~~~python
gateway.expect_capture(
    times=1,
    amount_minor=125000,
    currency="VND"
)
~~~

Mocks fit when the interaction itself is the behavior under verification. Mocking every collaborator and every call turns tests into mirrors of the implementation.

### 7.6. Comparison Table

| Test double | Primary behavior | Use when |
|---|---|---|
| Dummy | Fills unused parameter slots | Collaborator is unused |
| Stub | Returns predefined results | Steering execution branches |
| Fake | Simulates simple realistic behavior | Testing state and flows |
| Spy | Records interactions | Observing count, order, and args |
| Mock | Verifies interaction expectations | Call contract is the test objective |

Frameworks may name these capabilities differently; what matters is distinguishing roles, not API names.

## 8. When Should Mock Expectations Be Used?

### 8.1. Interactions Are the Outcome to Verify

Use mocks when requirements explicitly state:

- Must call an adapter with specific arguments.
- Must not call when preconditions fail.
- Must not exceed retry limits.
- Must emit an event after a condition.
- Must call collaborators in protocol sequence.

For example, if an unauthorized request must be rejected before reading sensitive data, verifying `repository.read_sensitive_data` was never called carries security significance.

### 8.2. When Stubs or Fakes Suffice

If the goal is purely testing outcome-handling logic:

- Gateway returns approved -> order becomes PAID.
- Gateway returns declined -> order stays unpaid.
- Repository returns a list -> service computes the right result.
- Simulated queue receives a message -> consumer processes it properly.

Do not verify counts or ordering unless they are explicit criteria.

### 8.3. Do Not Mock Everything

Over-mocking yields brittle tests:

- Renaming or extracting functions breaks tests.
- Swapping one adapter for another breaks tests despite unchanged contracts.
- Tests only verify the code calls the exact functions the test assumed.
- Real serialization and protocols go untested.
- Mismatches between fakes and real systems go undetected.

Maintain integration/contract tests with real adapters or compatible test environments to validate boundaries.

### 8.4. Avoid Mocking Private Implementation

Do not verify:

- A private method was called exactly once.
- Helper A ran before helper B without a contract requirement.
- An internal variable was read a specific number of times.
- Logger calls at specific points when logging is not a requirement.
- Temporary internal object structures.

Exceptions may exist when internal performance or side effects become explicit requirements. In those cases, express the requirement at a behavioral level and pick a stable observation point.

## 9. Example: Payment, Retries, and Idempotency

### 9.1. Illustrative Requirements

Suppose an approved contract specifies:

- A valid request creates one payment command.
- At most three network attempts, comprising the initial attempt and two retries.
- Every attempt uses the same idempotency key.
- Retries apply only to timeouts and classified transient errors.
- Business payment declines are not retried.
- One payment command produces at most one charge effect.
- If the outcome remains indeterminate, status stays `PENDING_RECONCILIATION` per policy.

This is a hypothetical example; actual retry counts and error classifications must come from the real system contract.

### 9.2. Interaction Expectation Matrix

| Scenario | Attempt count | Arguments | Outcome |
|---|---:|---|---|
| Succeeds on first attempt | 1 | Key K, amount A | PAID |
| Timeout then succeeds | 2 | Same key K and amount A | PAID, one charge effect |
| Times out all three times | 3 | Same key K | Per reconciliation rule |
| Declined | 1 | Key K | No retry |
| Duplicate request for same command | Per idempotency contract | Same key K | No second charge effect |
| New valid command | New command/key | Different key | Handled as a new transaction |

### 9.3. Testing Call Counts and Order

~~~python
def test_retry_uses_same_key_and_stops_at_limit():
    gateway = Mock()
    gateway.charge.side_effect = [
        TimeoutError(),
        TimeoutError(),
        approved()
    ]

    service = PaymentService(gateway, max_attempts=3)
    result = service.pay(command(key="K-1", amount=50000))

    assert result.status == "PAID"
    assert gateway.charge.call_count == 3

    keys = [
        call.kwargs["idempotency_key"]
        for call in gateway.charge.call_args_list
    ]
    assert keys == ["K-1", "K-1", "K-1"]
~~~

This test verifies adapter invocation counts and the key argument at the service layer. It does not prove real network attempts equal three if the HTTP client has its own retry logic. Separate adapter or transport tests are needed for that layer.

### 9.4. Testing Non-Retry of Business Errors

~~~python
def test_declined_payment_is_not_retried():
    gateway = Mock()
    gateway.charge.return_value = declined()

    service = PaymentService(gateway, max_attempts=3)
    result = service.pay(command(key="K-2", amount=50000))

    assert result.status == "DECLINED"
    gateway.charge.assert_called_once()
~~~

If a decline is a non-retryable business error per policy, a call count of one is a requirement. If the provider has distinct temporary decline codes eligible for retry, classify by error code instead of treating all declines identically.

### 9.5. Where Should Idempotency Be Tested?

Mock call counts in a single run do not prove idempotency across requests, restarts, or multiple workers. Integration tests with persistence/fake providers or provider sandboxes are required to check:

- Same key and same payload return the same contract result.
- Same key with a different payload follows rejection rules.
- Two concurrent requests do not produce two effects.
- Retrying after a timeout does not create a duplicate capture.
- Key expiration or key scoping is enforced accurately.

## 10. Example: Authentication and Authorization Before Sensitive Calls

Suppose an API reading financial profiles allows only users with scope `finance:read` in the matching tenant.

### 10.1. Requirements

- No valid token: do not access the repository.
- Valid token missing scope: do not access the repository.
- Principal tenant is A: repository is queried only for tenant A.
- Request body sending tenant B must never override the principal's tenant.

### 10.2. Zero-Call and Argument Tests

~~~python
def test_missing_scope_does_not_read_financial_data():
    repo = Mock()
    service = FinancialProfileService(repo)

    result = service.get_profile(
        principal=user(tenant="A", scopes=[]),
        profile_id="P-1"
    )

    assert result.status == "FORBIDDEN"
    repo.read_for_tenant.assert_not_called()


def test_repository_uses_trusted_tenant():
    repo = Mock()
    repo.read_for_tenant.return_value = profile()
    service = FinancialProfileService(repo)

    service.get_profile(
        principal=user(tenant="A", scopes=["finance:read"]),
        profile_id="P-1",
        requested_tenant="B"
    )

    repo.read_for_tenant.assert_called_once_with("A", "P-1")
~~~

The first test checks boundary logic ordering via zero calls. The second checks the provenance of the tenant ID. Additional integration tests are needed to verify auth middleware and real token mapping.

## 11. Example: Batching and Query Count

Suppose an API fetches details for 100 products. A performance requirement states that the repository supports bulk lookup and a batch of up to 100 IDs is served in a single query.

### 11.1. Expectations

- Batch of 100 IDs: one bulk query.
- Empty batch: zero queries.
- Batch of 101 IDs: chunked per rules, e.g., two queries when chunk size is 100.
- Duplicate IDs: preserved or deduplicated per contract.
- Missing ID: report missing items per contract without dropping others.

### 11.2. Count Tests

~~~python
def test_empty_batch_does_not_query_repository():
    repo = Mock()
    service = ProductService(repo)

    result = service.get_many([])

    assert result == []
    repo.fetch_many.assert_not_called()


def test_batch_of_100_uses_one_bulk_query():
    repo = Mock()
    repo.fetch_many.return_value = products(100)
    service = ProductService(repo, chunk_size=100)

    service.get_many(list_of_100_ids())

    repo.fetch_many.assert_called_once()
~~~

If the requirement sets only a latency target without specifying query count, query count may be a diagnostic assertion in performance tests rather than an acceptance criterion. When query count is guaranteed, specify the repository layer and how queries are counted.

## 12. Testing Asynchronous Calls

### 12.1. Calling an Async Function Does Not Mean Completion

For async APIs, tests must await or synchronize via explicit signals. Simply verifying a method was called may not prove the coroutine ran or side effects completed.

~~~python
async def test_event_is_published_after_commit():
    store = FakeTransactionalStore()
    publisher = SpyPublisher()
    service = OrderService(store, publisher)

    await service.confirm(order_id="O-1")

    assert store.order_is_committed("O-1")
    assert publisher.events == [OrderConfirmed("O-1")]
~~~

This example verifies committed state and emitted events after the use case finishes. If the publisher runs in the background, await an acknowledgement or bounded condition per contract.

### 12.2. Do Not Use Fixed Sleep for Synchronization

Tests like `sleep(1)` followed by checking a message can be flaky:

- Fast machines waste time.
- Slow machines still fail.
- You cannot tell whether the consumer finished processing.
- Real failures are masked by timing.

Prefer:

- Awaiting a future/task.
- Events or latches.
- Polling with a deadline and clear stop condition.
- Broker acknowledgements.
- Test hooks or deterministic schedulers.

Timeouts are safety bounds, not the sole synchronization mechanism.

### 12.3. Asynchronous Ordering

When two tasks may run in parallel, do not assert total ordering. Check:

- Each task was triggered.
- Preconditions were met before dependent tasks ran.
- Final state satisfies invariants.
- No duplicate side effects occurred.
- No races produced invalid state.

If the contract guarantees an ordering key or FIFO within a partition, test specifically within that key/partition scope.

## 13. Testing Call Order and Counts Under Errors

### 13.1. Does a Failed Call Count as One Attempt?

Typically, an attempt is counted when a request is sent or an adapter invocation begins; however, some contracts count by provider receipt. Clarify the start and end of an attempt.

Examples:

- Validation failure before sending: not a network attempt.
- DNS failure before the request leaves the client: may not count as a provider attempt.
- Timeout after the provider may have processed: indeterminate outcome.
- Provider returns 503: one attempt occurred.
- Retry resend: new attempt, potentially for the same business command.

### 13.2. Retry Only Eligible Errors

Design tests per error classification:

| Error | Retry? | Expectation |
|---|---|---|
| Validation error | No | Stop immediately |
| Authentication error | Per policy, usually no | Do not loop pointlessly |
| Rate limit | Potentially | Respect `Retry-After` |
| Timeout | Per policy | Reuse idempotency key |
| Connection reset | Per policy | Bound attempt count |
| Business decline | No if contract specifies | Return declined result |
| Server 5xx | Per policy | Backoff and attempt limit |

Do not apply a single blanket retry count to every exception.

### 13.3. Backoff and Jitter

If requirements specify backoff, tests can check:

- Delay grows according to rule.
- Upper cap is respected.
- Jitter stays within allowed bounds.
- No retry occurs earlier than permitted.
- Total deadline is not exceeded.

Do not assert an exact random delay if the contract specifies an interval. Use a fake clock or injected scheduler to test without waiting in real time.

### 13.4. Timeouts and Cancellation

When a timeout or cancellation occurs, verify:

- Cancellation is propagated to collaborators if the contract requires it.
- No further side effects run after the command is cancelled.
- No retries occur past the deadline.
- Success is never reported when the outcome is unknown.
- State is persisted in a reconcilable status.

Cancel call counts are requirements only if protocols or resources require proper release.

## 14. Testing Messages, Events, and Notifications

### 14.1. Event Publication

Expectations may include:

- Events emit only after commit.
- Events carry the exact type and schema version.
- Aggregate ID and correlation ID match.
- One transition produces one logical event per contract.
- No events emit for rejected operations.
- Events can be replayed while consumers process idempotently.

### 14.2. Publish Count vs. Delivery Count

Do not confuse publisher send counts with broker delivery counts:

- Publisher may call `publish` once.
- Broker may redeliver multiple times.
- Consumer may receive the same message multiple times.
- Consumer may retry processing after errors.

If the requirement is a single business effect, inspect consumer state or the idempotency store. Never use a mock publisher to prove exactly-once broker delivery.

### 14.3. Notifications

An operation may send emails, SMS, or push notifications. Clarify:

- Should one be sent?
- At most how many times?
- When is it sent?
- Where is the recipient sourced from?
- Which content and template version?
- Should it be sent if the transaction rolls back?
- Do retries produce duplicate notifications?

Do not enforce ordering between emails and analytics if they are independent tasks without a contract ordering rule.

## 15. Choosing Test Levels for Interaction Contracts

### 15.1. Unit Tests with Test Doubles

Suitable for verifying orchestration logic:

- Calls the right port.
- Passes the right arguments.
- Stops on error.
- Executes retries per policy.
- Respects required ordering.

Unit tests are fast, yet they only prove how the component interacts with the double.

### 15.2. Adapter Tests

Verify that the adapter translates calls into proper requests:

- HTTP method, path, headers, and body.
- Timeout and retry configuration.
- Serialization and deserialization.
- Error-code mapping.
- Authentication and signatures.

A local mock server or protocol test server can be used. Do not mock only the interface above the adapter if the goal is verifying actual requests.

### 15.3. Contract Tests

Contract tests verify that consumer and provider agree on the same protocol:

- Request fields.
- Response schemas.
- Error semantics.
- Versioning.
- Idempotency.
- Ordering or delivery guarantees when promised.

Contract tests can run via provider verification or a managed environment. A consumer-defined mock based solely on consumer assumptions does not prove the provider implements the contract.

### 15.4. Integration Tests

Use when verifying interactions across multiple layers:

- Transactions and outbox.
- Persistence and idempotency.
- Queues and consumers.
- HTTP client retries.
- Real adapter configuration.

Integration tests take longer, yet they uncover cross-layer mismatches that mocked unit tests miss.

### 15.5. Test Level Selection Table

| Goal | Appropriate level |
|---|---|
| Service orchestration calls port with exact args | Unit + mock/spy |
| Adapter builds valid HTTP requests | Adapter test |
| Provider and consumer agree on schema | Contract test |
| Idempotency across multiple requests | Integration test |
| Broker redelivery and consumer effect | Integration/contract test |
| Query count per batch | Repository/integration or performance test |
| Ordering of commit and publish | Integration test |

## 16. Avoiding Over-Specification and Brittle Tests

### 16.1. Verify What Matters

A test can verify `gateway.charge` was called once with the right amount. It does not need to verify every internal helper, mapper, and logger was also called once.

Focus on:

- Behaviors stated in requirements.
- Boundaries observable by consumers/providers.
- Impactful side effects.
- Arguments affecting correctness or security.
- Committed performance limits.

### 16.2. Do Not Assert Full Call Traces When Only Relationships Matter

If the requirement is merely reserve before capture, check that relationship. Avoid forcing unrelated steps into fixed positions.

### 16.3. Avoid Checking Volatile Details

Do not hardcode comparisons against:

- Current timestamps.
- Random UUIDs.
- Trace IDs.
- Proxy-added headers.
- Non-semantic map/object key ordering.
- Exact processing times when only a threshold SLA exists.

Inject clocks/ID generators or use matchers to check format, provenance, and required relationships.

### 16.4. Tests Must Fail for the Right Reason

When a call-count verification fails, diagnostics should report:

- Expected count.
- Actual count.
- Boundary observed.
- Counting scope.
- Inputs and conditions.
- Requirement ID.

Avoid vague assertion errors like "mock called wrong" that hide which contract was violated.

## 17. Tracing Interaction Requirements

Every expectation should link to a source and scope.

### 17.1. Interaction Requirement Record

| Field | Content |
|---|---|
| Interaction ID | INT-001 |
| Requirement ID | REQ-PAY-04 |
| Boundary | PaymentGateway.capture |
| Trigger | Valid payment command |
| Count | One invocation per command |
| Order | After authorization and reservation |
| Arguments | Amount, currency, key |
| Forbidden interaction | No capture when validation fails |
| Observation layer | Service adapter |
| Evidence | Mock trace or adapter request log |
| Status | Approved / Clarify |

### 17.2. When Requirements Do Not Mention Interactions

Log clarifying questions rather than inventing expectations:

- Is there a call count limit?
- Do retries include the initial attempt?
- Is duplicate delivery permitted?
- Which ordering is mandatory?
- Which arguments must come from trusted sources?
- Which fields may be transformed?
- Which layer is authoritative for counting?

Until decided, test existing state/outputs and mark the interaction requirement as TBD.

### 17.3. Bidirectional Traceability

- Requirement -> interaction test: every rule has a test or a documented reason for deferral.
- Interaction test -> requirement: every mock expectation has a source.
- Test failure -> boundary trace: identifies which call and arguments failed.
- Requirement change -> impact: identifies which count/order/argument tests require review.

## 18. Process for Designing Interaction Tests

1. **Identify behavior:** start from use cases and business outcomes.
2. **List boundaries:** APIs, repositories, gateways, queues, notifications, or stable collaborators.
3. **Locate requirement sources:** requirements, protocols, SLAs, security policies, or provider contracts.
4. **Define counting scope:** action, command, invocation, network attempt, delivery, or business effect.
5. **Determine counts:** zero, exactly one, at least once, at most N, or per item/batch.
6. **Determine ordering:** total order, partial order, scoped FIFO, or unordered.
7. **Determine arguments:** exact, semantic, partial, or forbidden fields.
8. **Select test doubles:** stub, fake, spy, or mock by goal.
9. **Design positive and negative cases:** success, validation failure, permission failure, timeout, retry, and duplicate.
10. **Handle async:** await, acknowledgement, or bounded wait conditions.
11. **Add adapter/contract/integration tests:** verify guarantees at the right layer.
12. **Assess brittleness:** drop expectations not belonging to the contract.
13. **Capture evidence:** call traces, requests, events, state, and logs.
14. **Trace:** link tests to requirements and contract versions.
15. **Maintain:** review when policies, retries, providers, or architecture change.

## 19. Practical Templates

### 19.1. Interaction Contract Template

| Field | Content |
|---|---|
| Interaction ID | INT-001 |
| Requirement ID | REQ-001 |
| Source version | Requirement/contract version |
| Caller | Calling component |
| Receiver | Boundary/collaborator |
| Trigger | Triggering condition |
| Count rule | 0 / exactly 1 / at least 1 / at most N / per item |
| Count scope | Request / command / batch / business transaction |
| Order rule | Total / partial / FIFO / unordered |
| Required arguments | Mandatory arguments |
| Forbidden arguments | Arguments that must not be sent |
| Comparison | Exact / semantic / partial |
| Failure behavior | Retry / stop / compensate / reconcile |
| Evidence | Trace, request, state, or log |

### 19.2. Interaction Test Case Template

| Field | Content |
|---|---|
| Test ID | TC-INT-001 |
| Requirement ID | REQ-001 |
| Preconditions | Initial state and data |
| Input | Request or command |
| Test double | Mock/Spy/Fake/Stub |
| Expected count | Count and scope |
| Expected order | Happens-before relationship |
| Expected arguments | Values or matchers |
| Forbidden calls | Calls that must not happen |
| Expected state | Post-operation state |
| Evidence | Interaction trace and output |
| Result | Pass / Fail / Blocked |

### 19.3. Call Trace Template

| Sequence | Boundary | Operation | Key arguments | Outcome |
|---:|---|---|---|---|
| 1 | AuthService | validate | principal P | Allowed |
| 2 | Inventory | reserve | order O, qty 2 | Reserved |
| 3 | PaymentGateway | capture | amount A, key K | Approved |
| 4 | Outbox | append | PaymentSucceeded | Committed |

This trace is illustrative data. In concurrent systems, sequence numbers should attach to trace/correlation IDs and must not assert causality solely from timestamps.

### 19.4. Mismatch Analysis Template

| Field | Content |
|---|---|
| Failure ID | INT-FAIL-001 |
| Requirement | REQ-PAY-04 |
| Expected | At most 3 network attempts |
| Actual | 4 network attempts |
| Observation layer | HTTP transport |
| Input/condition | Timeout on first attempt and 503 on subsequent ones |
| Suspected cause | Overlapping retry policies in client and adapter |
| Evidence | Request trace, timestamps, idempotency key |
| Impact | Quota or duplicate risk |
| Decision | Fix / Clarify contract / Invalid test |

### 19.5. Mock Expectation Review Template

| Question | Result |
|---|---|
| Does the expectation trace to a requirement? | Yes / No |
| Is the call at a stable boundary? | Yes / No |
| Is the count scope clear? | Yes / No |
| Is the ordering guaranteed or incidental? | Guarantee / Incidental |
| Do arguments include volatile fields? | Yes / No |
| Do matchers skip critical fields? | Yes / No |
| Does the test verify necessary state/output? | Yes / No |
| Are complementary adapter/integration tests present? | Yes / No |

## 20. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Verifying every internal call | Tests break easily during refactors | Verify only contracts at boundaries |
| Writing "call once" without defining the layer | Miscounts adapter, network, or business effects | Specify count scope |
| Assuming exactly-once delivery on at-least-once systems | False failures or unverified duplicate handling | Test actual guarantees and idempotency |
| Asserting total call order | Locks unrequired ordering | Test partial ordering |
| Ignoring tenant or currency arguments | Security/business bugs escape detection | Verify critical arguments |
| Matching full objects with timestamps/UUIDs | Flaky tests | Use intentional semantic/partial matchers |
| Ignoring forbidden fields | Risk of leaking secrets or sending wrong data | Assert absence of forbidden fields |
| Using mocks to prove the real provider | Protocol mismatches go unnoticed | Add contract/adapter tests |
| Using fixed sleep for async | Flaky and slow tests | Use await, acknowledgements, or conditions |
| Treating adapter invocations as network attempts | Misses transport-layer retries | Measure at the network/client layer |
| Retrying every exception | Repeats business or auth errors | Classify errors per policy |
| Verifying publish without checking commit | Events could emit before data commits | Integration test transactions/outbox |
| Mocking all collaborators | Tests merely mirror implementation | Combine fakes and integration tests |
| Not preserving traces on failure | Hard to tell which call failed | Capture interaction traces and scope |

## 21. Pre-Handoff Checklist

- [ ] Boundaries are identified and stable.
- [ ] Every count/order/argument expectation has a requirement source.
- [ ] State/output testing is distinguished from interaction testing.
- [ ] Counting units are clearly defined.
- [ ] Exactly once, at least once, and at most once are not conflated.
- [ ] Retry counts clarify whether the initial attempt is included.
- [ ] Zero-call expectations are tested on branches preventing side effects.
- [ ] Total vs. partial ordering is defined per contract.
- [ ] Ordering is not forced between independent tasks.
- [ ] Critical arguments for money, tenant, permissions, IDs, and idempotency are verified.
- [ ] Exact, semantic, and partial matching are chosen with justification.
- [ ] Forbidden fields or sensitive data do not appear at boundaries/logs.
- [ ] Test doubles suit their purpose.
- [ ] Private implementations are not mocked unless required.
- [ ] Async tests have explicit synchronization and timeouts.
- [ ] Retries, timeouts, cancellation, and duplicates are tested.
- [ ] Adapter/contract/integration tests observe the right verification layer.
- [ ] Tests also check state/outcomes when needed.
- [ ] Interaction traces are sufficient to investigate failures.
- [ ] Every expectation traces to a requirement and version.
- [ ] Assumptions or open items are flagged for confirmation.

## Conclusion

Call counts, call order, and arguments are requirements when they affect side effects, security, protocols, consistency, cost, or committed performance limits. Testing must pinpoint the right boundary and observation unit: one adapter call does not equal one network attempt, one publish does not equal one delivery, and one delivery does not necessarily create one business effect.

State count scope, ordering rules, required arguments, and forbidden fields explicitly. Use mocks or spies when interaction is the target, stubs or fakes when steering outcomes, and add adapter/contract/integration tests to verify the right layer. Verify only interactions grounded in requirements, and avoid locking tests to incidental internal calls. This way, tests catch invalid side effects and contract violations while withstanding refactors that preserve product behavior.
