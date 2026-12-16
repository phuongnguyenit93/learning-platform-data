# Improving Assertions for Helpful Diff Messages

When a test fails, the assertion message is the starting point of an investigation. A message like "expected true but was false" only tells you a boolean condition failed; readers still have to trace back through tests, helpers, and logs to find which object was wrong, which value was expected, and which business rule was violated. A good assertion must clarify expected, actual, and enough context for readers to understand the discrepancy right where the test failed.

Improving assertions does not mean stuffing verbose prose into every message. Choose comparisons suited to the data type, let the framework render structured diffs, add domain descriptions when needed, and keep the contract under test intact. For collections, objects, JSON, decimals, or timestamps, specialized comparisons are far more helpful than converting everything to strings and comparing them.

This lesson explains how to design high-diagnostic assertions with JUnit Jupiter and AssertJ, handle multiple related assertions, build custom assertions, avoid noisy messages, and protect sensitive data in failure outputs.

The code snippets below omit packages and imports to focus on assertion usage; add the corresponding static imports for JUnit, AssertJ, Awaitility, or JsonUnit in real projects.

## Learning Outcomes

After this lesson, learners can:

- Explain the roles of expected, actual, and context in an assertion.
- Choose type-appropriate assertions so the framework renders understandable diffs.
- Write messages with relevant domain names, IDs, and states without exposing sensitive data.
- Improve assertions for primitives, strings, objects, collections, maps, and JSON.
- Compare floating-point numbers, BigDecimal, and time values per contract.
- Use JUnit assertAll and AssertJ SoftAssertions for independent conditions.
- Write custom assertions with clear failure messages.
- Avoid vague boolean assertions, hand-built string comparisons, and messages duplicating expected/actual.
- Verify failure message quality by intentionally triggering a controlled failure.

## 1. What Should a Useful Assertion Communicate?

An assertion typically has three parts:

1. **Expected:** the value or condition expected by the contract.
2. **Actual:** the real value retrieved from the system or execution result.
3. **Context:** details helping locate the subject and condition being verified.

Example:

~~~java
assertEquals(OrderStatus.PAID, order.status());
~~~

This assertion has expected and actual values, yet does not indicate which order was checked. When a suite has many orders, adding context helps pinpoint the failure:

~~~java
assertEquals(
    OrderStatus.PAID,
    order.status(),
    () -> "Order " + order.id() + " should be paid after an approved payment"
);
~~~

JUnit evaluates the message supplier only when the assertion fails, avoiding unnecessary string construction on passing runs.

With AssertJ:

~~~java
assertThat(order.status())
    .as("status of order %s after approved payment", order.id())
    .isEqualTo(OrderStatus.PAID);
~~~

AssertJ usually displays expected and actual automatically. The as(...) clause supplies context that the comparison itself does not know.

### 1.1. Expected and Actual Must Be in the Right Order

JUnit assertEquals takes expected first, actual second:

~~~java
assertEquals(expectedStatus, actualStatus);
~~~

Swapping the two arguments may still fail the test, yet the message causes readers to misread the condition. Follow the convention consistently and name variables expected.../actual... when expressions are complex.

### 1.2. Context Should Help Locate Failures

Useful context often includes:

- Entity or request ID.
- Test scenario or initial state.
- Name of the field/property under check.
- Relevant business condition.
- Element index or key when comparing structures.

There is no need to dump the entire fixture or object into the message. Excess information lengthens output, hurts readability, and can leak sensitive data.

### 1.3. Let the Framework Produce Diffs

Prefer specialized JUnit/AssertJ assertions rather than manually building messages like:

~~~java
assertTrue(expected.toString().equals(actual.toString()),
    "Expected " + expected + " but got " + actual);
~~~

Comparing toString() can bypass equality semantics, produce unstructured messages, and depend on debug formatting. Use type-appropriate comparisons so the framework can highlight differing fields or elements.

## 2. Choose Explicit Assertions Over Vague Booleans

A boolean condition often compresses too much meaning into a single true/false outcome.

### 2.1. From Generic Booleans to Named Conditions

Unclear:

~~~java
assertTrue(result);
assertFalse(response.isEmpty());
assertNotNull(value);
~~~

Clearer:

~~~java
assertThat(result)
    .as("payment authorization result")
    .isNotNull();

assertThat(response.items())
    .as("items returned for customer %s", customerId)
    .isNotEmpty();
~~~

If the condition represents a domain rule, name a helper:

~~~java
assertThat(order).isEligibleForShipment();
~~~

Helpers should be used only if their messages explain why the order was ineligible and display the relevant fields.

### 2.2. Avoid Combining Multiple Conditions into One Boolean

Hard to diagnose:

~~~java
assertTrue(order != null && order.isPaid() && order.total().signum() > 0);
~~~

Readers cannot tell which condition failed. When conditions are independent and all important:

~~~java
assertThat(order).as("created order").isNotNull();
assertThat(order.status()).isEqualTo(OrderStatus.PAID);
assertThat(order.total()).isPositive();
~~~

If order can be null, the first assertion stops the test and prevents null dereferences in subsequent assertions. If you want to collect multiple errors at once, ensure later assertions do not dereference a null value.

### 2.3. Do Not Use Messages to Compensate for Weak Assertions

A long message does not make a weak comparison strong. assertTrue(actual != null, "Order should be valid") still checks only non-nullity. Define the exact contract first, then add context messages.

## 3. Assertions for Primitives, Enums, and Single Values

For single values, use direct comparisons and let the framework render expected/actual.

### 3.1. Primitives and Wrappers

~~~java
assertEquals(3, actualRetryCount, "retry count after one transient failure");
assertThat(actualEnabled).isTrue();
assertThat(actualName).isEqualTo("checkout-api");
~~~

For nullable wrappers, check for null before unboxing. Avoid actualCount == expectedCount when both variables are object wrappers and risk comparing identity instead of value.

### 3.2. Enums

~~~java
assertThat(actualStatus)
    .as("order status for order %s", orderId)
    .isEqualTo(OrderStatus.CONFIRMED);
~~~

Enums usually fit exact comparison well. If a test checks state transitions, the message should name the prior state and the triggering action.

### 3.3. Strings

~~~java
assertThat(actualErrorCode)
    .as("error code returned for expired order %s", orderId)
    .isEqualTo("ORDER_EXPIRED");
~~~

If only part of a string belongs to the contract, use contains, startsWith, or purposeful regexes. Do not use overly broad substring checks that allow multiple distinct messages to pass.

For multiline content, equality assertions usually give better diffs than custom concatenated messages. Normalize line endings or whitespace only if the contract permits such differences.

## 4. Assertions for Objects and Domain Models

Comparing objects can be very helpful, yet you need to understand what the class's equality checks.

### 4.1. When to Compare Entire Objects

Use assertEquals(expected, actual) or AssertJ isEqualTo when:

- Equality is clearly defined by the domain.
- All contracted fields need verification.
- The object does not contain out-of-scope changing values like auto-generated timestamps or internal IDs.
- Failure output identifies differences clearly enough.

If equals() compares only IDs while the test must check status and total, equality assertion is too weak. If equals() compares all audit fields, it may be too strict.

### 4.2. Comparing Important Properties

~~~java
assertThat(actualOrder.status()).isEqualTo(OrderStatus.PAID);
assertThat(actualOrder.total()).isEqualByComparingTo("125.00");
assertThat(actualOrder.customerId()).isEqualTo(expectedCustomerId);
~~~

These assertions state explicitly which contract the test protects. You can add context per field or group related assertions inside a scope.

### 4.3. Recursive Comparison

AssertJ supports recursive comparison of object graphs:

~~~java
assertThat(actualOrder)
    .usingRecursiveComparison()
    .ignoringFields("createdAt", "updatedAt")
    .isEqualTo(expectedOrder);
~~~

Ignore a field only when it truly sits outside the test's contract. If status, total, or customerId is ignored, the test could pass despite broken business behavior. Document why fields are ignored and avoid global ignore configurations shared across all tests.

### 4.4. Do Not Rely on Object toString

toString() is usually for debugging, not a comparison contract. Its output can change when fields are added or libraries change. Do not use toString() in place of equality or serialize objects for comparison when that format is not a public output.

## 5. Assertions for Collections, Arrays, and Maps

Collections must reveal missing, extra, wrong-value, or misordered elements. Assertions checking only size or non-emptiness are usually insufficient.

### 5.1. Ordered Comparisons

~~~java
assertThat(actualIds)
    .as("product IDs in the featured list")
    .containsExactly("P-10", "P-20", "P-30");
~~~

containsExactly verifies both contents and order. If order is not part of the contract:

~~~java
assertThat(actualIds)
    .containsExactlyInAnyOrder("P-10", "P-20", "P-30");
~~~

Do not switch to unordered comparisons just to make a test pass. Verify whether the API or business rule promises ordering.

### 5.2. Checking Elements by Property

~~~java
assertThat(actualOrders)
    .extracting(Order::status)
    .containsOnly(OrderStatus.PAID);
~~~

When you need to know which element failed, use filteredOn, singleElement, element(index), or extract appropriate tuples. Context can add customer ID, order ID, or index.

### 5.3. Checking Maps by Key/Value

~~~java
assertThat(actualHeaders)
    .containsEntry("content-type", "application/json")
    .containsKey("x-request-id");
~~~

If a map contains tokens or secrets, do not print the entire map in messages. Assert only non-sensitive keys and redact values as needed.

### 5.4. Arrays

For arrays, use JUnit assertArrayEquals or AssertJ array assertions to show differing indices:

~~~java
assertArrayEquals(expectedBytes, actualBytes, "serialized payload bytes");
~~~

If an array holds large binary data, messages should specify payload type, length, and checksum rather than printing all bytes.

### 5.5. Distinguish Lists and Sets

If the contract is an unordered set, use a set or unordered assertion. If the contract is an ordered list, keep a list and assert order. Do not convert collections to sets arbitrarily, as that drops duplicates and can hide bugs.

## 6. Assertions for JSON and API Responses

JSON typically has nested objects, arrays, and optional fields. Comparing raw JSON strings easily produces noisy diffs due to key ordering, whitespace, or formatting.

### 6.1. Parse and Compare Structurally

When key order is not part of the contract, parse JSON into a tree/object and compare structurally. Example with JsonUnit:

~~~java
assertThatJson(actualJson)
    .when(Option.IGNORING_ARRAY_ORDER)
    .isEqualTo(expectedJson);
~~~

Use the ignore-array-order option only if array order is not part of the contract. Object key order is normally insignificant in JSON, whereas array order may matter.

### 6.2. Assert Important Fields

~~~java
assertThatJson(actualJson)
    .inPath("$.status")
    .isEqualTo("PAID");

assertThatJson(actualJson)
    .inPath("$.payment.errorCode")
    .isAbsent();
~~~

Checking specific fields focuses failures on the contract of interest. If a test verifies an entire schema, still perform schema validation or sufficiently broad comparison; do not assert one field and conclude the whole response is valid.

### 6.3. Separate Status, Headers, and Body

API assertions should normally verify separately:

- HTTP status.
- Content-Type or contracted headers.
- Key body fields.
- Error codes and error structures.
- Business side effects if required by the scenario.

Example:

~~~java
assertThat(response.statusCode()).isEqualTo(201);
assertThat(response.header("Content-Type"))
    .contains("application/json");
assertThat(response.jsonPath().getString("status"))
    .isEqualTo("CREATED");
~~~

Each assertion should carry enough context to distinguish endpoints or requests when suites run in parallel.

## 7. Assertions for Numbers and Precision

Computer arithmetic can introduce differences from binary representation, scale, or rounding. Assertions must reflect the domain's arithmetic rules.

### 7.1. Floating Point

Do not compare doubles with exact equality when values come from calculations with representation error:

~~~java
assertEquals(0.3, actual, 0.000001);
~~~

The delta must be chosen based on allowed business precision, not arbitrarily to make the test pass. With AssertJ:

~~~java
assertThat(actualRate)
    .isCloseTo(expectedRate, within(0.000001));
~~~

If the contract requires exact precision, use an appropriate representation or verify the prescribed rounding behavior.

### 7.2. BigDecimal

BigDecimal.equals considers both value and scale; new BigDecimal("10.0") is not equal to new BigDecimal("10.00"). When the business rule cares only about numeric value:

~~~java
assertThat(actualTotal).isEqualByComparingTo("10.00");
~~~

If scale is part of the contract, use exact equality and state the expected scale explicitly. Do not ignore scale when currency formatting or storage rules mandate a specific scale.

### 7.3. Clarify Units

An assertion assertEquals(5000, actual) does not tell whether the value is currency, milliseconds, or quantity. Use variable names and context with units:

~~~java
assertThat(actualDurationMs)
    .as("payment request duration in milliseconds")
    .isLessThanOrEqualTo(2_000);
~~~

## 8. Assertions for Time and Dates

Time often causes confusing failures due to timezones, different clocks, and system precision.

### 8.1. Avoid Exact Timestamp Comparisons Unless Necessary

Do not require two timestamps generated across different layers to match down to the nanosecond when the system only guarantees millisecond precision. Define appropriate tolerances or temporal relationships:

~~~java
assertThat(actualCreatedAt)
    .isAfterOrEqualTo(requestStartedAt)
    .isBeforeOrEqualTo(requestFinishedAt);
~~~

### 8.2. Use a Fixed Clock in Unit Tests

~~~java
Clock fixedClock = Clock.fixed(
    Instant.parse("2026-12-11T08:00:00Z"),
    ZoneOffset.UTC
);
~~~

Inject the clock into business code so tests do not depend on wall-clock execution time. Integration tests should still include some checks against a real clock at system boundaries.

### 8.3. Verify Timezone and Data Type

Distinguish Instant, LocalDate, LocalDateTime, and ZonedDateTime. If the contract is an absolute point in time, prefer Instant or offset-aware timestamps. If the contract is a business calendar date in a timezone, verify against the specified ZoneId.

Do not convert timestamps to strings and compare unless formatting itself is the contract. Assertions on temporal types express before/after relationships more clearly.

## 9. Multiple Related Assertions: assertAll and Soft Assertions

Sometimes a test must verify multiple independent properties of the same result. If the first assertion fails and stops subsequent checks, readers see only the first discrepancy.

### 9.1. JUnit assertAll

~~~java
assertAll(
    "created order response",
    () -> assertEquals(expectedOrderId, response.orderId(),
        "order ID"),
    () -> assertEquals(OrderStatus.CREATED, response.status(),
        "order status"),
    () -> assertEquals(new BigDecimal("125.00"), response.total(),
        "order total")
);
~~~

JUnit assertAll executes all assertions in the group and reports failures together. Use it for independent conditions that can be evaluated safely. Do not place assertions depending on a possibly null prior value inside the same group if that would throw an exception instead of producing a clear failure.

### 9.2. AssertJ SoftAssertions

~~~java
SoftAssertions.assertSoftly(softly -> {
    softly.assertThat(response.status())
        .as("HTTP status")
        .isEqualTo(201);
    softly.assertThat(response.body().status())
        .as("business status")
        .isEqualTo("CREATED");
    softly.assertThat(response.body().items())
        .as("created items")
        .hasSize(2);
});
~~~

Soft assertions collect multiple failures until the end of the scope. Ensure accesses like response.body().status() are safe; if body can be null, check for null beforehand or split groups so one exception does not hide other diagnostics.

### 9.3. Do Not Dump Everything into One assertAll

Group only assertions sharing one goal. If a test verifies multiple independent workflows, assertAll does not replace splitting tests. Grouping too many unrelated conditions makes output long and obscures which failure matters.

## 10. Custom Assertions with Domain-Specific Messages

When the same rule is checked in multiple places, custom assertions can provide domain names and consistent messages.

Helper example:

~~~java
static void assertPaymentApproved(Payment payment, String orderId) {
    assertNotNull(payment, "payment for order " + orderId);
    assertEquals(
        PaymentStatus.APPROVED,
        payment.status(),
        () -> "Payment " + payment.id()
            + " for order " + orderId
            + " should be APPROVED"
    );
}
~~~

This helper is short and purposeful. If amount, currency, and provider reference must also be checked, create a dedicated assertion object or method, ensuring failure messages name the differing field.

### 10.1. Criteria for Custom Assertions

- Name expresses a domain rule.
- Expected/actual values stay clear.
- Message identifies the relevant entity or request.
- Failures pinpoint the violated field or invariant.
- Does not print secrets or sensitive payloads.
- Has no side effects.
- Does not catch and swallow AssertionError.

### 10.2. Do Not Hide the Original Diff

Custom assertions should not catch all errors and throw AssertionError("something failed"). Let the assertion framework generate the diff or forward the underlying cause/useful message. If a custom comparator has complex logic, describe the fields and expected/actual safely.

### 10.3. When Custom Assertions Are Unnecessary

If a simple assertion appears only once, use the framework API directly. A new abstraction is worth creating only when it clarifies the domain, cuts meaningful duplication, or improves messages consistently.

## 11. Failure Messages for Exceptions and Asynchronous Operations

### 11.1. Verifying Specific Exceptions

JUnit:

~~~java
PaymentRejectedException error = assertThrows(
    PaymentRejectedException.class,
    () -> paymentService.pay(orderId)
);

assertEquals("CARD_DECLINED", error.code(),
    "payment rejection code");
~~~

AssertJ:

~~~java
assertThatThrownBy(() -> paymentService.pay(orderId))
    .isInstanceOf(PaymentRejectedException.class)
    .hasMessageContaining("CARD_DECLINED");
~~~

Verify exception messages only when the wording is part of the contract or carries stable diagnostic value. For APIs, error codes are usually more stable than user-facing prose.

### 11.2. Timeouts Must Name the Wait Condition

A message like "condition was not met" is insufficient when a test has multiple waits. State the status, ID, and deadline explicitly:

~~~java
await()
    .alias("order " + orderId + " to reach SHIPPED status")
    .atMost(Duration.ofSeconds(10))
    .until(() -> orderRepository.statusOf(orderId) == OrderStatus.SHIPPED);
~~~

If the framework does not support aliases, wrap the wait in a helper with a clear message while preserving the original exception.

### 11.3. Distinguish Test Timeouts from System Timeouts

A test runner timeout can trigger before an HTTP client or service timeout. Specify the layer and timeout value. Do not use a generic message like "operation timed out" when you can identify a test deadline, HTTP read timeout, or database connection timeout.

## 12. Security and Length of Failure Output

Assertion messages are printed to consoles, reports, and CI artifacts. Therefore, context must be sufficient for investigation without exposing sensitive data.

Never include in messages:

- Passwords, access tokens, refresh tokens, or API keys.
- Cookies, session IDs, or authorization headers.
- Payment card numbers or real personal data.
- Full request/response bodies if they may contain secrets.
- Database records containing unneeded sensitive fields.

Prefer synthetic IDs, error codes, non-sensitive fields, and redacted data. If debugging a large payload is necessary, store an access-controlled artifact instead of embedding everything in an assertion message.

### 12.1. Avoid Overly Long Messages

A good message usually answers:

- Which object?
- Which field/condition?
- What were expected and actual?
- Which scenario or request?

Do not print entire object graphs, repeated stack traces, or full fixtures. Let the framework render diffs and link/reference detailed artifacts by ID when needed.

### 12.2. Avoid Locale-Dependent Messages

If an assertion checks a displayed error message, pin the test's locale. If the contract is an error code or status, prefer verifying the stable field rather than translated prose.

## 13. Anti-Patterns in Assertions

| Anti-Pattern | Problem | Improvement |
|---|---|---|
| assertTrue(result) | Unclear what result represents | Assert domain property or rule |
| Comparing toString() | Coupled to debug formatting | Use type-appropriate equality/comparators |
| Combining expected and actual into one string | Loses structured diff | Pass expected and actual separately |
| One boolean with multiple conditions | Unclear which branch failed | Split into meaningful assertions |
| Asserting whole objects unnecessarily | Sensitive to non-contract fields | Compare key fields or controlled recursive comparison |
| Ignoring too many fields | Can hide defects | Ignore fields with narrow scope and justification |
| Using overly large deltas | Allows unreasonable discrepancies | Pick tolerance per contract |
| Exact comparison on doubles | Representation error causes false failures | Use appropriate tolerance |
| Comparing BigDecimal with equals when scale is irrelevant | 10.0 differs from 10.00 | isEqualByComparingTo |
| Asserting only collection is non-empty | Fails to check expected elements | Assert contents, keys, size, and order per contract |
| Soft asserting on nullable objects | Exceptions mask other failures | Check null first or split groups |
| Custom assertion swallowing cause | Loses original diff | Preserve cause and describe specific fields |
| Message printing full payload | Noisy output and risk of data leak | Record minimal redacted context only |

## 14. Process for Improving Assertions in an Existing Test

1. Read the test and identify the contract being protected.
2. Trigger a controlled failure or inspect an existing failure.
3. Check whether the current message includes expected, actual, and context.
4. Pick assertions suited to the data types.
5. Split vague booleans into named conditions.
6. Add domain context such as entity ID or request ID.
7. Use structural diffs for objects, collections, and JSON.
8. Configure tolerance, timezone, or ordering according to the contract.
9. Group independent assertions with assertAll/SoftAssertions if it aids diagnosis.
10. Redact sensitive data and limit message length.
11. Run the test to confirm it passes without altering behavior.
12. Intentionally create a mismatch to inspect the failure output.
13. Run tests sharing custom assertions/helpers to spot side effects.

Diagram:

~~~mermaid
flowchart TD
    A["Test failure or hard-to-read assertion"] --> B["Identify contract"]
    B --> C["Check expected, actual, and context"]
    C --> D["Choose type-appropriate assertions"]
    D --> E["Add domain context and diffs"]
    E --> F["Check redaction and length"]
    F --> G["Run passing test"]
    G --> H["Trigger controlled mismatch"]
    H --> I{"Does failure message clearly show the discrepancy?"}
    I -->|No| D
    I -->|Yes| J["Run related tests and finish"]
~~~

## 15. End-to-End Example: Improving Assertions for an Order Creation API

Suppose the order-creation endpoint returns a JSON response. The old test checked only one boolean:

~~~java
assertTrue(response.statusCode() == 201
    && response.jsonPath().getString("status").equals("CREATED")
    && response.jsonPath().getList("items").size() == 2);
~~~

If it fails, readers cannot tell whether the status code, business status, or item count was wrong.

Refactored:

~~~java
assertThat(response.statusCode())
    .as("HTTP status for create order request %s", requestId)
    .isEqualTo(201);

assertThat(response.jsonPath().getString("status"))
    .as("business status for create order request %s", requestId)
    .isEqualTo("CREATED");

assertThat(response.jsonPath().getList("items"))
    .as("items returned for create order request %s", requestId)
    .hasSize(2);
~~~

If assertions are independent and the response body might be invalid, assertAll can be used, provided null safety is verified first. If the test needs to check the contents of both items, extract IDs or SKUs and compare them in the order defined by the contract.

### 15.1. When a Failure Occurs

Useful output should show:

- Request ID for finding logs/traces.
- Expected and actual HTTP status.
- Expected and actual business status.
- Expected and actual item count.

There is no need to print the full request body or access token. Request ID and artifact links are enough to locate detailed payloads in the evidence store.

## 16. Common Mistakes When Improving Assertions

- **Adding a message while keeping a vague boolean:** expected/actual remain no clearer.
- **Concatenating objects into strings:** loses structured diffs.
- **Swapping expected and actual:** messages mislead readers backwards.
- **Asserting too many non-contract details:** tests become brittle when implementations change.
- **Ignoring too many fields:** tests can miss business bugs.
- **Widening tolerances to stop failures:** may accept deviations beyond allowed limits.
- **Ignoring collection ordering:** hides ordering bugs when order is contracted.
- **Using null-unsafe soft assertions:** throws exceptions instead of collecting failures.
- **Overly generic custom assertions:** obscures which field differed.
- **Messages containing sensitive data:** leaks information in CI artifacts.
- **Overly long messages:** hard to read and adds noise.
- **Not testing a sample failure:** leaves uncertainty over whether messages are actually helpful.
- **Not running tests sharing helpers:** assertion edits can break other tests.

## Assertion Improvement Checklist

- [ ] Expected and actual are passed in the right order.
- [ ] Assertions reflect the exact business contract.
- [ ] Messages include enough context to locate entity/request/test when needed.
- [ ] Framework can produce diffs instead of hand-built string comparisons.
- [ ] Multi-condition booleans are split into explicit assertions.
- [ ] Object comparisons align with the equality definition.
- [ ] Collection/map assertions check contents and order per contract.
- [ ] JSON is compared structurally where appropriate.
- [ ] Numeric tolerances and BigDecimal scales reflect domain rules.
- [ ] Temporal assertions account for timezone, precision, and clock.
- [ ] assertAll/SoftAssertions group only independent, safe conditions.
- [ ] Custom assertions preserve expected/actual and causes.
- [ ] Messages contain no secrets or personal data.
- [ ] Messages are concise enough to read quickly and avoid repeating diffs.
- [ ] Failure output was inspected via a controlled mismatch.
- [ ] Tests sharing helpers/assertions have been re-run.

## Conclusion

Good assertions tell readers what was expected, what actually happened, and where the discrepancy lies. Use type-appropriate comparisons so frameworks generate diffs, add just enough domain context, and split independent conditions into named assertions. For objects, collections, JSON, numbers, and timestamps, pick semantics aligned with the contract rather than relaxing checks to make tests pass. Finally, trigger a controlled failure to inspect the real message, verify redaction, and re-run related tests. Clear failure output cuts investigation time while preserving the protective strength of the test suite.
