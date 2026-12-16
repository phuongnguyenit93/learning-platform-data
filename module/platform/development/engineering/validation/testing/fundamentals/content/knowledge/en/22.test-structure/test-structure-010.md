# Distinguishing Public Behavior from Changeable Implementation Details

A good test protects what users, callers, or dependent systems genuinely expect. However, tests can become brittle if they inspect too deeply how software is written: private function names, helper call ordering, loop structures, internal query counts, or specific intermediate classes. When a team refactors while preserving behavior, such tests still fail and create pointless test-fixing churn.

Conversely, checking outcomes too generically lets contract bugs or critical effects slip through. Testers therefore need to distinguish **observable/public behavior** from **implementation detail**, then select an observation level matching the requirements.

This lesson belongs to the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds software testing foundations from distinguishing error, defect, and failure to verification, validation, test levels, and test types. Learners practice designing test cases, preparing data and environments, choosing between manual and automated testing, logging defects, and evaluating risk-based coverage. This lesson focuses on resilient test structure: verifying meaningful contracts and outcomes while limiting coupling to internal choices that may change during refactoring.

After this lesson, learners can:

- Explain public behavior, contracts, and implementation details.
- Identify observation boundaries of a component across APIs, UI, events, data, or protocols.
- Distinguish black-box testing, white-box testing, and how to combine them.
- Write assertions around business outcomes rather than internal function names or structures.
- Recognize test coupling and signs a test depends too heavily on implementation.
- Evaluate whether a refactoring change ought to cause tests to fail.
- Identify when technical details become part of requirements, such as performance, security, event ordering, or protocols.
- Design tests across multiple layers to balance confidence, diagnosability, and maintenance cost.

## 1. Public Behavior and Implementation Details

### 1.1. What Is Public Behavior?

**Public behavior** is what an external actor can observe and rely upon when using a component. That actor may be a user, an API client, another service, an event consumer, or another component in the same system.

Public behavior is typically described through:

- Accepted inputs and rejected inputs.
- Return values and their meaning.
- Business state after the operation.
- Data created, updated, or left unchanged.
- Events, messages, or side effects per contract.
- Permissions and access conditions.
- Response times, resource limits, or availability levels if required.
- Observable errors and how the system recovers.

For example, a course enrollment contract may specify: eligible students when seats remain get enrolled; the enrollment has status CONFIRMED; only one seat is reserved; ineligible students receive the proper business error without altering capacity.

This is behavior meaningful to callers and the business, regardless of whether internally it uses one service, multiple helpers, a cache, or a SQL query.

### 1.2. What Is an Implementation Detail?

An **implementation detail** is an internal choice used to realize the behavior. Examples:

- Names and counts of private helpers.
- Loop structures or unspecified internal algorithms.
- Splitting one class into two or merging them.
- Using an internal map, list, set, or data structure.
- Call order of internal functions that does not affect observable outcomes.
- Variable names, filenames, or package layout.
- Using a cache vs. recomputing values if the contract does not specify it.
- Using one query vs. multiple queries when there is no query-count requirement.

These details can change during refactoring without changing public behavior.

### 1.3. Boundaries Do Not Always Align with Code Boundaries

A public method is not necessarily the entire contract. For instance, an API may return HTTP 202 while work continues asynchronously. Public behavior also covers emitted events or final states within promised deadlines.

Conversely, an internal class can become an important boundary if many other components rely on its interface. Contracts must be identified by dependency relationships and requirements, not solely by `public`/`private` keywords in a programming language.

## 2. Contracts as the Basis for Test Design

A contract describes what callers can expect and what obligations callers must fulfill. It may live in API documentation, schemas, acceptance criteria, interfaces, business rules, event schemas, or agreements between teams.

### 2.1. Common Elements in a Contract

| Element | Content to specify |
| --- | --- |
| Inputs | Required fields, types, value ranges, formats, and conditions. |
| Outputs | Return values, statuses, error codes, and meanings. |
| State | Which changes are permitted, which states must hold. |
| Side effects | Data, events, notifications, or resources affected. |
| Permissions | Who may invoke and within what scope. |
| Timing | Timeouts, deadlines, ordering, or eventual consistency guarantees if any. |
| Errors | Handling invalid inputs, dependency failures, and retries. |
| Non-functional limits | Performance, load, security, availability, and compatibility. |

Not every contract needs every item. Include only what is genuinely required or necessary for callers to use the component safely.

### 2.2. Turning Contracts into Test Cases

For each clause:

1. Identify the actor and boundary under test.
2. Prepare valid, invalid, and boundary inputs.
3. Determine expected results from an independent source.
4. Choose appropriate observation sources.
5. Verify both required effects and prohibited effects.
6. Record environment conditions and evidence limits.

For example, the clause "each student has at most one active enrollment per course" requires testing initial enrollment, duplicate submission, two concurrent requests, and checking final persisted data. No need to inspect a private helper named `checkDuplicate` if external behavior is already verified.

### 2.3. Contracts Exist in Many Forms

- **API contract:** endpoint, method, request/response, status, and error schema.
- **UI behavior contract:** content, interactions, navigation, and user-visible states.
- **Domain contract:** business rules and invariants.
- **Event contract:** schema, version, keys, ordering, and event semantics.
- **Persistence contract:** data requiring durable storage and constraints.
- **Operational contract:** performance, load limits, timeouts, and resilience.

A test suite can verify these contracts across multiple levels. Avoid mistaking an existing internal interface for an agreed public commitment.

## 3. Black-Box and White-Box Testing

These two approaches differ in the level of information used to design tests. They complement each other.

### 3.1. Black-Box Testing

Black-box testing designs tests from requirements, contracts, or observable behavior without relying on internal implementation structure.

For example, an order API test can send a valid request and verify:

- Response has the right status.
- Order has the right ID and status.
- Total amount matches.
- Unauthorized users are rejected.
- No order is created when data violates rules.

The test remains valid if the internal service swaps algorithms or restructures packages, provided the contract stays unchanged.

### 3.2. White-Box Testing

White-box testing uses knowledge of internal structure to pick paths or assess coverage. Examples:

- Statement coverage.
- Branch coverage.
- Condition coverage.
- Paths through error branches.
- Exception handling and cleanup checks.
- Detecting unreachable code.

White-box helps locate unexecuted code regions or untested critical branches. However, executing a line of code does not prove business outcomes are correct.

### 3.3. Combining Both Approaches

Example with a fee calculation feature:

- Black-box: verify results against pricing tables, customer tiers, and free-shipping thresholds.
- White-box: confirm tax, discount, and shipping branches executed.
- Mutation testing: flip operators at boundaries to see if assertions catch them.

Black-box answers "does behavior conform to the contract?". White-box helps answer "which parts of logic executed and what branches remain untested?". Do not treat code coverage as a substitute for behavioral assertions.

## 4. Observable Behavior: What Can Be Observed?

Public behavior must translate into collectible signals. Observation sources depend on component type and claim.

### 4.1. APIs and Protocols

Observable:

- HTTP status or protocol result codes.
- Response bodies and headers.
- Required fields, enums, and data types.
- Error codes and messages per contract.
- Auth headers, correlation IDs, or idempotency keys if specified.
- Side effects created after the request.

For example, clients do not need to know how many helpers an API calls. Clients need to know valid requests are accepted, invalid requests are rejected per contract, and data is handled consistently.

### 4.2. UI

Observable:

- Displayed content and state.
- Actions the user can perform.
- Disabled/enabled states.
- Validation messages.
- Navigation and post-action outcomes.
- Accessibility roles and accessible names.

Resilient UI tests typically locate elements by role, label, or meaningful content. Selectors tied to deep DOM positions or internal class names break easily when UI layouts change.

### 4.3. Data and Persistence

Observable:

- Created or updated records.
- States and relationships between fields.
- Constraints and uniqueness.
- Transaction commits or rollbacks.
- Whether data can be read back after process restart if that is part of the claim.

Checking only the response is insufficient if requirements demand durable storage.

### 4.4. Events and Side Effects

Observable:

- Events created matching schema.
- Events carrying the right aggregate or correlation ID.
- Events emitted only when business conditions hold.
- Consumers processing events and producing expected states.
- No duplicate side effects outside the contract.

If the contract promises an event is emitted after commit, that ordering is behavior to test even if implementation uses an outbox, transaction hook, or another mechanism.

### 4.5. Performance and Resources

Response time, connection counts, memory usage, or throughput limits can be public behavior when non-functional requirements exist. In such cases, those metrics are no longer arbitrary details.

For example, if an API must respond within 300 ms under defined load, tests need to measure latency in an appropriate environment and load condition. Do not assert private helper call counts in place of performance requirements.

## 5. Identifying Implementation-Dependent Tests

Test coupling is the degree to which a test depends on the product's structure or implementation approach. Some coupling can be useful in unit tests, yet high coupling makes tests fragile during refactoring.

### 5.1. Common Signs

- Tests invoke or patch many private functions.
- Tests assert class names, internal variables, or object structures outside the contract.
- Tests require a specific helper call order even when outcomes do not depend on that order.
- Tests assert internal query counts without performance or resource requirements.
- Tests snapshot entire internal structures.
- Behavior-preserving refactoring causes many tests to fail.
- Tests need updating whenever frameworks, ORMs, or module layouts change.

### 5.2. Example Checking Implementation Details

~~~python
def test_discount_calls_helpers_in_order(mocker):
    mock_validate = mocker.patch("checkout._validate")
    mock_load = mocker.patch("checkout._load_customer")
    mock_calculate = mocker.patch("checkout._calculate")

    checkout.apply_discount(order)

    assert mock_validate.call_count == 1
    assert mock_load.call_count == 1
    assert mock_calculate.call_count == 1
    assert mock_validate.call_args_list[0] < mock_load.call_args_list[0]
~~~

This test verifies an internal interaction sequence. If the implementation merges validation into a domain object or loads the customer earlier for optimization, the test fails even though discount calculation remains right. Moreover, comparing order across separate call lists like this is not a suitable ordering assertion in many frameworks.

### 5.3. Example Checking Behavior

~~~python
def test_eligible_order_receives_discount():
    order = given_eligible_order()

    result = checkout.apply_discount(order)

    assert result.discount_amount == 20_000
    assert result.grand_total == 180_000
    assert result.status == "READY"
~~~

This test verifies outcomes the caller cares about. It continues to Pass if the implementation shifts from multiple helpers to another algorithm while preserving the contract.

Values in the example are illustrative data; real expected results must be calculated per confirmed pricing and rounding rules.

## 6. Example: Testing an API by Contract

Suppose an order creation API has this contract:

- Callers may create orders when their account is active.
- Requests require a product list and shipping address.
- Successful responses return an order ID and status NEW.
- Total amount is calculated server-side.
- If a product is out of stock, the request is rejected without creating a confirmed order.

### 6.1. Controller-Detail-Dependent Test

A test might directly invoke a controller's private method, mock internal services, and verify the controller calls one specific helper. That test may help for one unit, yet fails to prove routes, middleware, serialization, or the HTTP contract.

### 6.2. API Behavior Test

~~~python
def test_create_order_returns_new_order(api_client, active_customer):
    payload = {
        "items": [{"productId": "P-101", "quantity": 2}],
        "shippingAddressId": "ADDR-7"
    }

    response = api_client.post(
        "/orders",
        json=payload,
        headers=auth_header(active_customer)
    )

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "NEW"
    assert body["orderId"]
    assert body["total"] == 200_000
~~~

The test verifies the HTTP contract and public outcomes. In an integration test, it can also read the order back from the database and verify persisted data. If the test uses a fake service, reports must state clearly that real persistence was not tested.

### 6.3. Checking Invalid Input

~~~python
def test_create_order_rejects_inactive_customer(api_client, inactive_customer):
    response = api_client.post(
        "/orders",
        json=valid_order_payload(),
        headers=auth_header(inactive_customer)
    )

    assert response.status_code == 403
    assert response.json()["errorCode"] == "CUSTOMER_INACTIVE"
~~~

Status and error code must match the real contract. The test may also need to verify no order was created and no inventory was reserved.

## 7. Example: Resilient UI Tests Across Interface Changes

A registration form has a "Submit Registration" button. The team redesigns the page from two columns to one column and moves the button into a shared component.

Position-based test:

~~~javascript
await page.locator("div.form > div:nth-child(4) > button.primary").click();
~~~

This selector is tied to DOM structure and CSS classes. When layout changes, the test can fail even though users still see and use the button properly.

Behavior-based test:

~~~javascript
await page.getByRole("button", { name: "Submit Registration" }).click();
await expect(page.getByText("Registration received")).toBeVisible();
~~~

The second test binds to the role and user-visible name. If the button still exists and behavior is unchanged, layout adjustments should not fail the test.

However, if requirements mandate that the button sit inside a specific region for accessibility or approved design reasons, placement may be part of the criteria and warrant a separate test.

## 8. Example: Domain Logic and Internal Boundaries

A domain service calculates shipping fees. Current implementation:

1. Reads delivery zone.
2. Looks up rate table.
3. Calculates fee by weight.
4. Applies free shipping by membership tier.

Refactoring might extract steps into a policy object or cache rate tables. If contract outcomes do not change, business tests should not fail simply because internal call ordering changed.

### 8.1. Behaviors to Test

- Supported zones receive accurate rates.
- Unsupported zones are rejected per contract.
- Boundary weights are handled properly.
- Eligible members receive free shipping.
- Ineligible members pay the fee.
- Total fee is rounded accurately.

### 8.2. Details Testable in Unit Tests

Inside a unit test for the policy object, specific branches or algorithms can be verified to validate logic. That fits when the test focuses on that policy itself.

However, high-level service tests do not need to verify which constructor created the policy, which helpers it called, or how it caches data if those are not part of the contract.

## 9. When Do Technical Details Become Requirements?

Do not apply "test only public behavior" mechanically. A technical detail must be tested when it directly impacts requirements, safety, compatibility, or risk.

### 9.1. Performance and Resource Limits

If requirements specify:

- At most 20 queries per operation.
- API p95 latency under 300 ms at defined load.
- Memory stays within threshold during a workload.
- Do not exceed allowed database connections.

Then query count, latency, or resource usage becomes observable criteria. Verify at boundaries or with suitable measurement tools, rather than relying on arbitrary helper call counts.

### 9.2. Security

Certain technical properties are security requirements:

- Passwords must never be stored in plaintext.
- Tokens must have signatures verified.
- Sensitive data must not appear in logs.
- Queries must prevent injection.
- Secrets must never appear in responses or artifacts.
- Authorization must be enforced server-side.

Tests may need to inspect configurations, headers, logs, storage, or encryption mechanisms. This verifies security requirements, not gratuitous implementation coupling.

### 9.3. Protocols and Compatibility

If clients depend on a specific format, schemas or protocols are contracts. Examples:

- JSON fields and enums.
- Event versions.
- Encoding and character sets.
- Idempotency headers.
- Webhook signatures and timestamps.
- Retry rules or message ordering.

Incompatible changes must fail contract tests even if internal interfaces still run.

### 9.4. Resilience and Operations

Requirements for timeouts, retries, circuit breakers, backpressure, durability, and failover may demand checking technical mechanisms. Write tests around operational behaviors to achieve, such as "requests are retried at most twice" or "committed messages are not lost across restarts," when those are confirmed clauses.

## 10. Multi-Layered Test Structure

No single test type protects every claim. Organize tests across layers so each test has clear scope and reasonable cost.

### 10.1. Unit Tests

Unit tests verify small logic with controlled dependencies. Stubs or mocks can trigger branches.

Should:

- Verify unit outputs and rules.
- Use test doubles at suitable boundaries.
- Stay fast and isolated.
- Avoid inspecting private helpers of other units.

### 10.2. Component Tests

Component tests verify a component through its interface, possibly spanning multiple internal classes and some real dependencies.

Clearly define the component boundary, which dependencies are real, which are replaced, and what claim is supported.

### 10.3. Contract Tests

Contract tests verify both sides of communication adhere to agreed schemas and semantics. They protect boundaries between consumers and providers when internal implementations change.

### 10.4. Integration Tests

Integration tests verify real interactions between components such as service with database, broker, or adapter. They catch mapping, configuration, transaction, and serialization bugs that unit tests miss.

### 10.5. End-to-End Tests

E2E tests verify business flows across multiple components. Pick high-risk representative journeys; avoid E2E for every small variation due to cost and diagnostic difficulty.

### 10.6. Map of Claims and Test Levels

| Claim | Typically suitable test level |
| --- | --- |
| Fee calculation rules in policy | Unit |
| API returns right status and schema | Component/API contract |
| Consumer and provider agree on payload | Contract |
| Transaction saves order and details | Integration |
| Event delivered by broker and handled by consumer | Messaging integration |
| User completes checkout from UI to confirmation | End-to-end |

These are guidelines, not rigid rules. Final test levels depend on architecture, risk, and observability.

## 11. Refactoring and What a Failing Test Means

Refactoring alters code structure without intentionally changing public behavior. Tests protect behavior during this process, yet only when designed at appropriate boundaries.

### 11.1. Distinguish Meaningful Failures from Coupling Failures

When a test fails after refactoring, ask:

- Did the contract change?
- Did outcomes or side effects change?
- Did the test rely on a private method or internal structure?
- Did the assertion verify a real clause or just how code was implemented?
- Did the change violate NFRs or security?

If public behavior changed unintentionally, test failure is a helpful signal. If only a private helper was renamed, test failure may signal unnecessary coupling.

### 11.2. Do Not Fix Tests Mechanically

When a test fails after refactoring:

1. Read assertions and identify the claim.
2. Compare actual results with the contract.
3. Inspect test data and setup.
4. Determine whether the test checks behavior or implementation detail.
5. If the test had the wrong scope, rewrite it around public behavior.
6. If behavior genuinely changed, treat it as a defect or requirement change.

Never update expected values just to turn the suite green without business justification.

### 11.3. Internal Tests Still Have Value

Some white-box unit tests verify specific algorithms, data structures, or branches. They are valuable when the test objective is that algorithm or technical condition itself.

However, weigh maintenance cost and detail stability. If details change frequently without affecting requirements, reduce coupling in higher-level tests.

## 12. Choosing the Right Assertion Level

Assertions should be specific enough to catch bugs without depending on details outside the contract.

### 12.1. Overly Broad Assertions

~~~python
assert response is not None
~~~

This fails to distinguish many wrong outcomes. Verify status, core data, and needed side effects.

### 12.2. Assertions Coupled Too Tightly to Implementation

~~~python
assert internal_service._cache["P-101"] == expected
~~~

If the cache is an internal detail, assertions can fail when changing caching strategies even if callers still get the right value. If requirements genuinely mandate a specific cache state, document the NFR or technical criterion and verify at an appropriate boundary.

### 12.3. Contract-Based Assertions

~~~python
result = pricing_service.quote(order)

assert result.total == expected_total
assert result.currency == "VND"
assert result.delivery_method == "STANDARD"
~~~

This example verifies outcomes used by callers. Expected results must be independent, and if the claim covers persistence or events, corresponding assertions belong at the appropriate test level.

### 12.4. Snapshot Testing

Snapshots can help for complex outputs, yet snapshotting entire internal objects easily locks down implementation. Guidelines:

- Snapshot only public outputs or artifacts meant for comparison.
- Exclude volatile fields with clear justification.
- Review snapshot diffs rather than blindly accepting them.
- Never omit critical business fields.
- Use specific assertions for meaningful rules.

## 13. Building Resilient Test Cases

A test case can be structured around:

| Component | Question |
| --- | --- |
| Claim | Which behavior must be protected? |
| Boundary | Where does the caller interact with the component? |
| Preconditions | What are the initial state and data? |
| Action | Which operation does the actor perform? |
| Observation | From which source is the result read? |
| Assertion | Which conditions must hold or must not occur? |
| NFR | Are there performance, security, or operational limits? |
| Evidence | Which logs, responses, events, or records prove the result? |

### 13.1. Example: Cancel Order Before Shipping

**Claim:** a customer can cancel an order in NEW state; after cancellation, the order is CANCELLED and reserved inventory is released exactly once.

**Preconditions:** customer owns the order; order is NEW; order holds one unit of stock.

**Action:** customer sends cancellation request via API.

**Observation and assertions:**

- API returns result per contract.
- Order has status CANCELLED.
- Inventory increases by exactly one unit.
- No shipping event emitted.
- Resending request releases no extra inventory outside idempotency policy.

The test does not need to know whether the system uses one `cancel` function or a workflow engine. If commit-and-event ordering is a technical clause, verify it in integration tests.

### 13.2. Example: Disallow Cancellation After Delivery

**Claim:** a DELIVERED order cannot transition back to CANCELLED through normal flow.

**Preconditions:** order is delivered, has delivery history.

**Action:** send cancellation request.

**Assertions:**

- Request is rejected per contract.
- Status remains DELIVERED.
- Delivery history is not deleted.
- No refund or inventory release occurs without a separate workflow.

Assertions focus on business outcomes and invariants.

## 14. Risk Assessment When Choosing What to Test

Not every detail can be tested at every layer. Prioritize by defect impact and caller dependency.

Prioritize testing:

- Public behavior relied upon by many callers.
- Rules involving money, permissions, personal data, and irreversible states.
- Contracts between teams or services.
- Side effects capable of creating duplicate data or transactions.
- Committed NFRs like latency, throughput, and durability.
- Error and recovery paths.

Reduce testing for:

- Private helper names.
- Internal ordering that does not affect outputs.
- Temporary object structures.
- Non-contract framework details.
- Helper call counts when there is no performance or resource objective.

Reducing checks does not mean skipping quality. Replace internal detail checks with more meaningful assertions at appropriate boundaries.

## 15. Common Mistakes

- **Confusing public methods with entire contracts:** missing events, persistence, or side effects.
- **Testing private helpers in high-level tests:** breaking tests on refactoring.
- **Checking only generic outputs:** failing to catch wrong data or states.
- **Using code coverage as behavioral proof:** lines execute while assertions stay weak.
- **Mocking all dependencies:** leaving no evidence of critical integration.
- **Asserting unnecessary internal ordering:** locking down implementation.
- **Ignoring NFRs:** treating latency, security, or durability as minor details despite commitments.
- **Updating expected values to match new implementations:** accidentally accepting regressions.
- **Overly broad snapshots:** every structural tweak creates huge diffs hard to review.
- **Not documenting boundaries:** readers cannot tell which parts of the system the test actually exercised.
- **Using one test for too many claims:** hard-to-diagnose failures and unclear conclusions.

## 16. Test Structure Review Checklist

### Contracts and Boundaries

- [ ] Claim ties to a specific requirement or risk.
- [ ] Boundary is defined by callers and dependencies.
- [ ] Public behavior is distinguished from internal details.
- [ ] Non-functional commitments are explicitly stated if present.

### Assertions and Observation

- [ ] Test observes from sources matching the claim.
- [ ] Assertions verify business outcomes and necessary side effects.
- [ ] Tests cover both important happy and error branches.
- [ ] Assertions do not depend on private helpers or unstable structures without reason.
- [ ] Expected results have an independent oracle.

### Test Levels and Maintainability

- [ ] Unit, component, contract, integration, and E2E are used in proper scope.
- [ ] Real dependencies and test doubles are clearly documented.
- [ ] Behavior-preserving refactoring does not break high-level tests needlessly.
- [ ] White-box tests have clear objectives regarding branches or structures under test.
- [ ] Performance, security, or protocol tests protect the right technical clauses.
- [ ] Failures are diagnosable and test data is reproducible.

## Conclusion

Public behavior is what callers, users, or dependent systems can observe and rely upon; implementation details are the internal choices made to produce that behavior. Resilient tests must start from contracts, verify meaningful business outcomes, states, data, and side effects, and avoid depending on private helpers, internal structures, or uncommitted internal ordering. Black-box and white-box complement each other: one verifies behavior, while the other guides path selection and execution assessment. When performance, security, protocols, or resilience are requirements, the corresponding technical properties must be tested explicitly. Choosing the right boundaries and test levels helps suites catch regressions while still enabling safe refactoring.