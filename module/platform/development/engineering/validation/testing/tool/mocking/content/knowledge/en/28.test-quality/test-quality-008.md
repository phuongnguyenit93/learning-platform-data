# Name Tests to Express Condition, Action, and Outcome

## 1. The Test Name Is the First Diagnostic Message

When a test fails in CI, readers usually look at **the test name first**, before opening the stack trace and code. A name like `testReserve1` does not tell you which data caused the failure, what the service did, or what the expected outcome was. A name like `reserve_whenStockIsInsufficient_returnsEmptyWithoutPublishingEvent` immediately reveals the scenario under test.

A good test name should answer three questions:

1. **Condition:** what state or input data is set up?
2. **Action:** what public behavior is executed?
3. **Expected result:** what outcome does the caller observe?

~~~text
                 TEST NAME
                    |
        +-----------+-----------+
        |           |           |
        v           v           v
   CONDITION     ACTION      OUTCOME
   stock < qty   reserve()   returns empty,
                             does not publish event
        \           |           /
         \          |          /
          +---------+---------+
                    |
                    v
    reserve_whenStockIsInsufficient_returnsEmpty
    WithoutPublishingEvent
~~~

In the example above, the test describes a concrete business scenario: **when inventory is insufficient, reserving returns an empty result and does not publish a success event**.

In the **Test Quality** chapter of the test doubles and Mockito practice module, this lesson focuses on naming tests so they are readable, searchable, and helpful for diagnostics. Clear test names help readers understand **the contract being protected**, while avoiding tying tests to implementation details that may change during refactoring.

## 2. An Easy-to-Apply Naming Structure

A common Java convention is:

~~~text
<methodUnderTest>_when<condition>_<expectedOutcome>
~~~

Example:

| Part | Value | Meaning |
| --- | --- | --- |
| Action | `reserve` | Public method under test. |
| Condition | `whenStockIsInsufficient` | Available stock is less than requested quantity. |
| Outcome | `returnsEmptyWithoutPublishingEvent` | Creates no reservation and emits no event. |

Combined:

~~~java
void reserve_whenStockIsInsufficient_returnsEmptyWithoutPublishingEvent()
~~~

The name can be longer than a production method name because its job is **describing a test scenario**. Still, you do not need to cram every variable, setup step, and assertion into the name.

### Several Valid Variants

| Convention | Example | Strength |
| --- | --- | --- |
| Method – condition – result | `reserve_whenStockIsInsufficient_returnsEmpty` | Clearly shows action, condition, and outcome in order. |
| Should – behavior – when condition | `shouldReturnEmpty_whenStockIsInsufficient` | Reads close to natural English. |
| Given – when – then | `givenInsufficientStock_whenReserving_thenReturnsEmpty` | Emphasizes BDD structure. |
| Condition – action – result | `insufficientStock_reserve_returnsEmpty` | Concise; fits certain project conventions. |

No single structure is mandatory across every codebase. **Pick one convention and use it consistently** within a module/project. Do not mix styles arbitrarily:

~~~java
void testReserve1() {}
void shouldReserve() {}
void reserve_whenStockIsInsufficient_returnsEmpty() {}
void givenStock_whenReserve_thenOk() {}
~~~

When test names follow unrelated styles, readers must re-learn the naming convention in every class.

## 3. How Specific Should the Three Parts Be?

### 3.1. Condition: State What Differs in This Scenario

Good conditions point to data or state that changes the business branch:

- `whenStockIsInsufficient`
- `whenRequestedQuantityIsZero`
- `whenCustomerIsNotEligible`
- `whenPaymentGatewayTimesOut`
- `whenProductDoesNotExist`

Weak or vague conditions:

- `whenInvalid`
- `whenError`
- `whenSomethingHappens`
- `whenDataIsWrong`

For example, `whenInvalid` does not tell you what is invalid: blank SKU, negative quantity, or invalid order state? A failed test will be harder to locate.

**Include only the decisive condition in the name.** Do not describe every fixture value:

~~~java
// Too detailed; turns the test name into a copy of setup:
void reserve_whenSkuIsSKU123AndQuantityIs2AndStockIs1_returnsEmpty()
~~~

Better name:

~~~java
void reserve_whenStockIsInsufficient_returnsEmpty()
~~~

Concrete values belong in Arrange and failure messages.

### 3.2. Action: Identify the API or Operation Under Test

The name should tell readers which service/API is being exercised:

~~~java
reserve_whenStockIsSufficient_returnsReservation()
cancel_whenReservationExists_marksItCancelled()
publish_whenEventIsValid_sendsEvent()
~~~

If a test class targets a single class/method, the method under test usually suffices for the action. If a test spans multiple business steps, use a phrase describing the main operation rather than listing every internal helper.

Do not name tests after private methods:

~~~java
// Brittle on refactor:
void buildReservationKey_whenSkuHasSpaces_trimsBeforeConcatenating()
~~~

If the contract to protect is that the reservation service accepts SKUs with surrounding spaces and handles them cleanly, a name targeting public behavior is more durable:

~~~java
void reserve_whenSkuContainsOuterSpaces_usesNormalizedSku()
~~~

### 3.3. Outcome: State What the Caller Can Observe

Good outcomes are concrete and verifiable:

- `returnsEmpty`
- `returnsReservation`
- `throwsIllegalArgumentException`
- `publishesReservationEvent`
- `doesNotPublishEvent`
- `preservesExistingBalance`

Weak outcomes:

- `works`
- `success`
- `correct`
- `doesTheRightThing`
- `passes`

The name `reserve_whenStockIsSufficient_works` does not indicate whether the service returns a reservation, persists data, or emits an event. State the key outcome instead of saying "works."

## 4. Test Names Should Describe Contracts, Not Implementations

A good test protects behavior meaningful to callers. It does not need to describe every statement the service executes.

| Brittle Name | Behavior-Focused Name | Why the Second Name Is More Resilient |
| --- | --- | --- |
| `reserve_callsRepositoryFindOnceAndThenSaveOnce` | `reserve_whenStockIsSufficient_returnsReservation` | States business outcome; implementation may change read/save mechanics. |
| `reserve_usesHashMapCache` | `reserve_whenSkuWasPreviouslyLoaded_usesAvailableStock` | Does not lock into a data structure. |
| `reserve_invokesPrivateValidateMethod` | `reserve_whenQuantityIsZero_throwsIllegalArgumentException` | Describes public input rule. |
| `reserve_createsExactlyOneHelperObject` | `reserve_whenStockIsSufficient_publishesReservation` | Does not demand internal object counts unless contractual. |
| `reserve_callsPublisherAfterSaveMethod` | `reserve_whenStockIsSufficient_persistsBeforePublishing` | States ordering only if that ordering has business meaning. |

### When May a Test Name Mention Interactions?

In the test doubles and Mockito module, some interactions **are part of the contract**:

- Do not send notifications when payment fails.
- Do not write data when input is invalid.
- Save reservation before publishing the event if the system requires that order.

In those cases, names can state it clearly:

~~~java
reserve_whenStockIsInsufficient_doesNotPublishEvent()
save_whenValidationFails_doesNotCallRepository()
pay_whenGatewayDeclines_doesNotEmitPaymentSucceededEvent()
~~~

Yet avoid turning names into lists of every Mockito call:

~~~java
// Overly tied to implementation:
reserve_callsFind_thenCallsSave_thenCallsMapper_thenCallsPublisher()
~~~

If a refactor adds a mapper or replaces a repository with another port without changing the contract, the test should not need renaming just because the internal call chain changed.

## 5. JUnit 5 and Mockito Example: Names Expressing Condition, Action, Outcome

Let us test a reservation service. The service receives a SKU and quantity; if inputs are valid and stock is sufficient, it saves the reservation, publishes an event, and returns the reservation. If stock is insufficient, it returns `Optional.empty()` and publishes no event.

Dependencies:

- `InventoryPort`: queries available stock and saves reservations.
- `ReservationEvents`: publishes business events.
- `ReservationService`: real logic under test.

### 5.1. Illustrative Maven Dependencies

For Java 17, JUnit Jupiter, and Mockito:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.mockito</groupId>
        <artifactId>mockito-junit-jupiter</artifactId>
        <version>5.15.2</version>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

The versions above are pinned examples for this lesson, **not claims of the latest releases**. Projects need compatible JUnit Platform/Surefire versions. The example requires no Spring or real database.

### 5.2. Self-Contained Test File

Create `src/test/java/demo/ReservationServiceTest.java`:

~~~java
package demo;

import java.util.Optional;
import java.util.concurrent.CompletableFuture;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.mockito.ArgumentCaptor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class ReservationServiceTest {

    record Reservation(String sku, int quantity) {}
    record ReservationCreated(String sku, int quantity) {}

    interface InventoryPort {
        int available(String sku);
        void save(Reservation reservation);
    }

    interface ReservationEvents {
        void publish(ReservationCreated event);
    }

    static final class ReservationService {
        private final InventoryPort inventory;
        private final ReservationEvents events;

        ReservationService(
                InventoryPort inventory,
                ReservationEvents events) {
            this.inventory = inventory;
            this.events = events;
        }

        Optional<Reservation> reserve(String sku, int quantity) {
            if (sku == null || sku.isBlank() || quantity <= 0) {
                throw new IllegalArgumentException(
                    "SKU hoặc số lượng không hợp lệ");
            }

            int available = inventory.available(sku);
            if (available < quantity) {
                return Optional.empty();
            }

            Reservation reservation =
                new Reservation(sku, quantity);
            inventory.save(reservation);
            events.publish(
                new ReservationCreated(sku, quantity));

            return Optional.of(reservation);
        }
    }

    @Mock
    InventoryPort inventory;

    @Mock
    ReservationEvents events;

    @InjectMocks
    ReservationService service;

    @Test
    void reserve_whenStockCoversQuantity_returnsReservationAndPublishesEvent() {
        // Arrange
        when(inventory.available("SKU-1")).thenReturn(5);
        ArgumentCaptor<ReservationCreated> eventCaptor =
            ArgumentCaptor.forClass(ReservationCreated.class);

        // Act
        Optional<Reservation> result =
            service.reserve("SKU-1", 2);

        // Assert
        assertEquals(
            Optional.of(new Reservation("SKU-1", 2)),
            result);
        verify(inventory).available("SKU-1");
        verify(inventory).save(
            new Reservation("SKU-1", 2));
        verify(events).publish(eventCaptor.capture());

        assertEquals(
            new ReservationCreated("SKU-1", 2),
            eventCaptor.getValue());
    }

    @Test
    void reserve_whenStockIsInsufficient_returnsEmptyWithoutSavingOrPublishingEvent() {
        // Arrange
        when(inventory.available("SKU-2")).thenReturn(1);

        // Act
        Optional<Reservation> result =
            service.reserve("SKU-2", 3);

        // Assert
        assertTrue(result.isEmpty());
        verify(inventory).available("SKU-2");
        verify(inventory, never()).save(any());
        verifyNoInteractions(events);
    }

    @Test
    void reserve_whenQuantityIsZero_throwsIllegalArgumentExceptionWithoutCallingDependencies() {
        // Act + Assert
        assertThrows(
            IllegalArgumentException.class,
            () -> service.reserve("SKU-3", 0));

        verifyNoInteractions(inventory, events);
    }

    @Test
    void reserve_whenSkuIsBlank_throwsIllegalArgumentExceptionWithoutCallingDependencies() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.reserve("   ", 1));

        verifyNoInteractions(inventory, events);
    }

    @Test
    void reserve_whenInventoryLookupFails_propagatesFailureWithoutPublishingEvent() {
        IllegalStateException failure =
            new IllegalStateException("inventory unavailable");
        when(inventory.available("SKU-4"))
            .thenThrow(failure);

        IllegalStateException actual = assertThrows(
            IllegalStateException.class,
            () -> service.reserve("SKU-4", 1));

        assertSame(failure, actual);
        verify(inventory).available("SKU-4");
        verifyNoInteractions(events);
    }

    @ParameterizedTest(
        name = "[{index}] quantity={0}, stock={1} -> reserved={2}")
    @CsvSource({
        "1, 1, true",
        "2, 5, true",
        "5, 4, false"
    })
    void reserve_whenStockAndQuantityVary_returnsExpectedOutcome(
            int quantity, int stock, boolean expectedReserved) {
        when(inventory.available("SKU-P")).thenReturn(stock);

        Optional<Reservation> result =
            service.reserve("SKU-P", quantity);

        assertEquals(expectedReserved, result.isPresent());
        if (expectedReserved) {
            verify(inventory).save(
                new Reservation("SKU-P", quantity));
            verify(events).publish(
                new ReservationCreated("SKU-P", quantity));
        } else {
            verify(inventory, never()).save(any());
            verifyNoInteractions(events);
        }
    }
}
~~~

The example has **six test methods**, including one `@ParameterizedTest` running three data sets. Each test name follows:

~~~text
reserve
  _whenStockCoversQuantity
  _returnsReservationAndPublishesEvent
~~~

The other names clearly state conditions and outcomes too:

- `reserve_whenStockIsInsufficient_returnsEmptyWithoutSavingOrPublishingEvent`
- `reserve_whenQuantityIsZero_throwsIllegalArgumentExceptionWithoutCallingDependencies`
- `reserve_whenSkuIsBlank_throwsIllegalArgumentExceptionWithoutCallingDependencies`
- `reserve_whenInventoryLookupFails_propagatesFailureWithoutPublishingEvent`
- `reserve_whenStockAndQuantityVary_returnsExpectedOutcome`

Can be run in a Maven project configured with Surefire/JUnit Platform:

~~~powershell
mvn -Dtest=ReservationServiceTest test
~~~

The **expected** result is `8 test executions, 0 failures, 0 errors` (five regular tests and three parameterized runs). That is an expected result for the example, **not an executed build result** in this workspace.

## 6. Reading Test Names as Scenario Descriptions

### 6.1. Success Test

`reserve_whenStockCoversQuantity_returnsReservationAndPublishesEvent`:

- **Action:** `reserve`.
- **Condition:** `StockCoversQuantity` — stock covers requested quantity.
- **Outcome:** `returnsReservationAndPublishesEvent` — returns reservation and emits event.

When this test fails, the name immediately isolates the bug to the success branch. Readers then inspect assertions to see which field is off.

### 6.2. Insufficient-Stock Test

`reserve_whenStockIsInsufficient_returnsEmptyWithoutSavingOrPublishingEvent` describes:

- **Condition:** available stock is below requested quantity.
- **Action:** call `reserve`.
- **Outcome:** returns empty, does not save, and does not emit an event.

Rather than saying "returns false" or "fails," this name expresses that **this is a normal business outcome**, not an exception.

### 6.3. Invalid-Input Tests

Two tests:

~~~java
reserve_whenQuantityIsZero_throwsIllegalArgumentExceptionWithoutCallingDependencies()
reserve_whenSkuIsBlank_throwsIllegalArgumentExceptionWithoutCallingDependencies()
~~~

are kept separate because they describe **two distinct conditions**. Merging them into `reserve_whenInputIsInvalid_throwsException` forces readers to open code on failure just to learn which case broke.

When multiple cases follow one rule, `@ParameterizedTest` can help, yet invocation/display names should show which data ran. Two tests having the same outcome do not automatically have to be merged.

### 6.4. Dependency-Error Test

`reserve_whenInventoryLookupFails_propagatesFailureWithoutPublishingEvent` states:

- **Condition:** inventory lookup fails.
- **Action:** call `reserve`.
- **Outcome:** failure propagates and no success event is published.

The name does not say `whenMockitoThenThrow` or `whenRepositoryMockFails`, because Mockito is just the test harness. Conditions should describe **events at business boundaries**, not test-double syntax.

## 7. Given – When – Then and Test Names

Given–When–Then is a way to structure test bodies:

~~~java
@Test
void reserve_whenStockIsInsufficient_returnsEmpty() {
    // Given: stock is below the requested quantity.
    when(inventory.available("SKU-2")).thenReturn(1);

    // When: caller requests reserving three items.
    Optional<Reservation> result =
        service.reserve("SKU-2", 3);

    // Then: no reservation is created.
    assertTrue(result.isEmpty());
    verify(inventory, never()).save(any());
}
~~~

The three parts play distinct roles:

| Part | Question | Example |
| --- | --- | --- |
| **Given** | What is the initial condition? | `available("SKU-2")` returns 1. |
| **When** | What action is performed? | `service.reserve("SKU-2", 3)`. |
| **Then** | What is the observable outcome? | Result is empty; nothing saved. |

The test name can mirror all three:

~~~java
givenInsufficientStock_whenReserving_thenReturnsEmpty()
~~~

Or use `method_whenCondition_expectedResult` as in the main example. **Do not write both a huge test name and Given/When/Then comments repeating every word.** Comments should add data context or explain non-obvious conditions, not translate the method name verbatim.

## 8. Test Names in JUnit Jupiter: Java Identifiers and Display Names

Java method names must be valid identifiers without spaces. JUnit Jupiter lets you display readable names with `@DisplayName`:

~~~java
@Test
@DisplayName(
    "Khi tồn kho không đủ, giữ hàng trả kết quả rỗng")
void reserve_whenStockIsInsufficient_returnsEmpty() {
    // ...
}
~~~

In this example:

- `reserve_whenStockIsInsufficient_returnsEmpty` is the method name in source code, stack traces, and IDEs.
- The `@DisplayName` string is the friendly label that can appear in JUnit reports.

Another option:

~~~java
@DisplayNameGeneration(
    DisplayNameGenerator.ReplaceUnderscores.class)
class ReservationServiceTest {

    @Test
    void reserve_whenStockIsInsufficient_returnsEmpty() {
        // ...
    }
}
~~~

JUnit converts underscores in method names into spaces for display names. Requires importing `org.junit.jupiter.api.DisplayNameGeneration` and `org.junit.jupiter.api.DisplayNameGenerator`.

**Note:** `@DisplayName` overrides generated display names. Consider both method name and display name; if they contradict or duplicate too much, readers get confused.

### Vietnamese or English?

Test names are technical documentation sitting next to code. Follow the project's language:

- If APIs, domain models, and other tests use English, consistent English is usually easier to search and review.
- If a team uses Vietnamese for domain terms, you can put Vietnamese in `@DisplayName` while keeping identifiers aligned with codebase conventions.
- Avoid arbitrarily mixing English, Vietnamese, and ad-hoc abbreviations inside a single name.
- Do not translate Java/Mockito API names into invented terms that prevent readers from finding real symbols.

Example:

~~~java
@DisplayName(
    "Khi tồn kho không đủ, giữ hàng không phát sự kiện")
void reserve_whenStockIsInsufficient_doesNotPublishEvent() {
    // ...
}
~~~

## 9. Naming Parameterized Tests and Multi-Scenario Tests

A `@ParameterizedTest` runs multiple datasets. The method name must describe the **general rule**, while each invocation's display name points out the **concrete data**:

~~~java
@ParameterizedTest(
    name = "[{index}] quantity={0}, stock={1} -> reserved={2}")
@CsvSource({
    "1, 1, true",
    "2, 5, true",
    "5, 4, false"
})
void reserve_whenStockAndQuantityVary_returnsExpectedOutcome(
        int quantity, int stock, boolean expected) {
    // ...
}
~~~

The method name `reserve_whenStockAndQuantityVary_returnsExpectedOutcome` states the general rule. The display name identifies which run used `quantity=5` and `stock=4`.

If invocation names show only `[1]`, `[2]`, `[3]`, readers must open source code to see which data failed. Include meaningful values without stuffing the entire fixture into the display name.

### When Should You Keep Separate Tests?

Split tests if:

- Each condition represents a distinct business rule.
- Expected outcomes differ significantly.
- Each case requires different setup/verification.
- When one case fails, readers need to know that exact case without inferring from an index.

Use parameterized tests if:

- The exact same rule applies across multiple datasets.
- Setup and assertions are identical.
- Only input values and matching expected outputs vary.

Do not merge tests just to save lines. **Diagnostic clarity and scenario meaning matter more than method count.**

## 10. Naming Tests for Exceptions and Mockito Interactions

### 10.1. Exceptions: State the Failure Condition and Outcome Type

The name:

~~~java
reserve_whenQuantityIsZero_throwsIllegalArgumentException()
~~~

states:

- Input has quantity zero.
- Action is reserving.
- Outcome is `IllegalArgumentException`.

If the exception type is meaningful to callers, name that exact exception. Avoid generic `throwsException` when the test protects a specific error type.

### 10.2. Interactions: State Permitted or Forbidden Effects

The name:

~~~java
reserve_whenStockIsInsufficient_doesNotPublishEvent()
~~~

states that no event is published when stock is short. Mockito assertions can be:

~~~java
verifyNoInteractions(events);
~~~

Or:

~~~java
verify(events, never()).publish(any());
~~~

Choose verification matching the contract. `verifyNoInteractions(events)` is stronger because it forbids **all interactions** on the mock; `never().publish(any())` forbids only `publish`. Do not choose a name claiming "no interactions" and then verify only one method if the collaborator has other permitted interactions.

### 10.3. Ordering: Mention Only If Ordering Is a Requirement

~~~java
reserve_whenStockIsSufficient_persistsBeforePublishingEvent()
~~~

This name makes sense if the contract requires saving the reservation before emitting the event. `InOrder` can express that condition:

~~~java
InOrder order = inOrder(inventory, events);
order.verify(inventory).save(
    new Reservation("SKU-1", 2));
order.verify(events).publish(
    new ReservationCreated("SKU-1", 2));
~~~

If collaborator call ordering does not matter to callers and can validly change during refactoring, keep it out of both the test name and assertions.

## 11. Common Weak Test Names and How to Improve Them

| Weak Name | Problem | Clearer Name |
| --- | --- | --- |
| `test1` | No condition, action, or outcome. | `reserve_whenStockIsSufficient_returnsReservation` |
| `testSuccess` | "Success" does not tell which scenario. | `reserve_whenStockCoversQuantity_returnsReservation` |
| `testInvalidInput` | Unclear which input is invalid and what happens. | `reserve_whenQuantityIsZero_throwsIllegalArgumentException` |
| `testException` | Unclear where the exception originates. | `reserve_whenInventoryLookupFails_propagatesFailure` |
| `shouldWork` | Unobservable outcome. | `reserve_whenStockIsInsufficient_returnsEmpty` |
| `repositoryIsCalled` | Missing method, condition, and business meaning. | `reserve_whenStockIsSufficient_persistsReservation` |
| `verifyPublishNever` | Names Mockito assertion; lacks action/condition. | `reserve_whenStockIsInsufficient_doesNotPublishEvent` |
| `testReserveWithSkuAQuantity2Stock1` | Copies fixture into name; hard to maintain. | `reserve_whenStockIsInsufficient_returnsEmpty` |
| `reserve_callsFindThenSaveThenPublish` | Tightly couples to implementation order. | `reserve_whenStockIsSufficient_persistsReservationAndPublishesEvent` |
| `reserve_usesInventoryMock` | Names test tool, not behavior. | `reserve_whenStockIsSufficient_returnsReservation` |
| `reserve_whenError_returnsFalse` | "Error" is vague; false could be business result or fallback. | `reserve_whenInventoryLookupFails_propagatesFailure` |
| `reserve_whenStockIsInsufficient_shouldReturnEmptyAndNotSaveAndNotPublishAndNotSendEmail` | Too many details; may mix multiple collaborators/behaviors. | Split into separate tests if each effect is an independent contract. |

### Do Not Name Tests by Execution Order

~~~java
void step1_loadInventory() {}
void step2_reserveProduct() {}
void step3_publishEvent() {}
~~~

JUnit does not guarantee test methods run in declaration order unless explicitly configured. One test must not be "the next step" after another test. Every test must set up its own conditions and run independently.

## 12. Test Names and Appropriate Level of Detail

A good test name is **specific enough to distinguish scenarios, short enough to scan quickly**. There is no mandatory word count. Consider:

| Case | Appropriate Detail |
| --- | --- |
| Simple single-branch rule | Short method + condition + result. |
| Multiple conditions affecting outcome | State the primary distinguishing condition; put remaining data in setup. |
| Exception | State triggering condition and exception type. |
| Forbidden side effect | Explicitly state the key side effect that does not happen. |
| Parameterized test | Method name describes the rule; display name shows each dataset. |
| Multi-step workflow | State the overall business operation and final result; use Given/When/Then inside the body. |

If a name spans well over a line, check:

1. Are you stuffing all fixture values into the identifier?
2. Are you listing multiple non-contractual interactions?
3. Can the outcome be phrased more concisely?
4. Are you repeating class or method names in both `@DisplayName` and the identifier?

Do not shorten to the point of losing meaning. `reserve_whenInvalid_returnsError` is short yet too vague. `reserve_whenQuantityIsNegative_throwsIllegalArgumentException` is longer yet has real diagnostic value.

## 13. Test Names in Large Projects: Organizing by Class and Domain

Class names usually tell readers **which object or unit of behavior is under test**:

~~~java
class ReservationServiceTest {}
class PaymentPolicyTest {}
class InventoryAdapterTest {}
~~~

Method names do not need to repeat the class name:

~~~java
class ReservationServiceTest {
    @Test
    void reserve_whenStockIsInsufficient_returnsEmpty() {}
}
~~~

Writing:

~~~java
void reservationService_reserve_whenStockIsInsufficient_returnsEmpty() {}
~~~

makes `reservationService` redundant since it is already in the class name. However, in certain flat test reports or multilingual test suites, repeating part of the name can help. Follow your repo's standard.

### `@Nested` to Group Scenarios

JUnit Jupiter supports test grouping:

~~~java
@Nested
class WhenStockIsInsufficient {

    @Test
    void reserve_returnsEmptyAndDoesNotPublishEvent() {
        // ...
    }
}
~~~

Within this group, the condition is already expressed by the nested class name. Methods can be shorter because the structure provides context:

~~~text
ReservationServiceTest
  └── WhenStockIsInsufficient
        └── reserve_returnsEmptyAndDoesNotPublishEvent
~~~

No need to repeat `whenStockIsInsufficient` in both nested class and method if test reports render the full hierarchy. Make sure context remains discoverable when a method name appears alone in logs.

### Avoid Deeply Nested Hierarchies

Nesting 3–4 levels deep creates very long, hard-to-search full names. Group only by **meaningful condition groups or business rules**, not a nested class for every input value.

## 14. Test Names Are Living Documentation, Not Replacements for Test Bodies

The name:

~~~java
reserve_whenStockIsInsufficient_returnsEmptyWithoutPublishingEvent()
~~~

gives readers an initial expectation. Still, the test body must substantiate it:

~~~java
when(inventory.available("SKU-2")).thenReturn(1);

Optional<Reservation> result =
    service.reserve("SKU-2", 3);

assertTrue(result.isEmpty());
verifyNoInteractions(events);
~~~

If the name says "without publishing event" yet the body contains no assertion on `events`, the name **promises more than the test actually checks**. When renaming, verify Arrange–Act–Assert accurately backs up that message.

Conversely, do not cram every assertion into the name. A name is not a complete specification; it is a **quick pointer to the scenario**.

### Names Must Update When Contracts Change

If a business rule changes from "insufficient stock returns empty" to "insufficient stock throws `StockUnavailableException`," the test name must change too:

~~~java
reserve_whenStockIsInsufficient_throwsStockUnavailableException()
~~~

The old name no longer reflects behavior. An outdated test name can mislead reviewers about system behavior even after assertions were updated.

## 15. Practice Exercises

Use `ReservationServiceTest` and practice:

1. **Name from requirement:** for "when stock is sufficient, return reservation and emit event," write a test name in action–condition–outcome form.
2. **Fix vague names:** replace `testFailure` with a name specifying the condition and expected exception.
3. **Split conditions:** separate zero-quantity tests from blank-SKU tests. Write two distinct names and explain why they speed up fault localization.
4. **Avoid locking implementation:** rename `reserve_callsRepositoryFindThenSave` to a business-outcome-focused name.
5. **Meaningful interaction:** name a test confirming no event is emitted when stock is insufficient. Explain why that is an important contract.
6. **Conditional ordering:** if saving reservation before publishing is required, name it with `persistsBeforePublishing` and use `InOrder`. If ordering is not contractual, rewrite the name removing that detail.
7. **Parameterized test:** create three quantity/stock datasets; write a method name for the general rule and a display name showing each value set.
8. **Given–When–Then:** rewrite a name using `given..._when..._then...`, then compare with `method_whenCondition_result`. Pick one consistent convention.
9. **Display name:** add a Vietnamese `@DisplayName` to a test while keeping the identifier in English codebase convention.
10. **Nested class:** group insufficient-stock tests under `WhenStockIsInsufficient`; shorten method names while preserving key outcomes.
11. **Over-promising name:** write a name containing `withoutPublishingEvent` yet omit the event assertion; identify why name and body mismatch, then fix it.
12. **Review a real class:** read a list of test methods, mark names that fail to answer condition/action/outcome, and propose new names.

### Test Name Review Checklist

- **Action:** can readers tell which business method/API is under test?
- **Condition:** does the name state the key data branch or state?
- **Outcome:** can the primary assertion be predicted from the name?
- **Specificity:** are words like `invalid`, `error`, `success` clarified?
- **Contract:** does the name describe caller-observable behavior or internal helper/mock details?
- **Accuracy:** does the test body actually assert everything the name promises?
- **Consistency:** does it follow one convention within the class/module?
- **Searchability:** does the name contain clear domain keywords for IDE/CI search?
- **Conciseness:** are fixture values and full call sequences kept out of the identifier?
- **Parameterized:** do display names distinguish failing invocations?
- **Independence:** does the name accidentally describe "step 1/step 2" dependent on other tests?
- **Refactoring:** if internal structure changes while preserving behavior, does the name remain true?

**Completion criteria:** learners can write test names expressing **condition – action – outcome**, apply conventions like `method_whenCondition_expectedResult` or Given–When–Then consistently, configure display names for JUnit Jupiter and parameterized tests, and eliminate vague or implementation-coupled names.

**Key takeaway:** a good test name tells readers **when, what action, and what outcome is expected**. Write names like sentences describing business scenarios; let Arrange–Act–Assert supply the concrete proof. Clear names make CI reports readable, failures easy to pinpoint, and tests meaningful as implementations are refactored.
