# When Invocation Order Is Part of the Business Contract

## 1. Making the right calls is not enough: sometimes order itself is behavior

In the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module, we use test doubles and Mockito to isolate dependencies when testing Java code. Tools such as `when(...).thenReturn(...)`, `verify(...)`, argument matchers, and `ArgumentCaptor` help answer **which collaborators an object called, with what data, and how many times**. However, some requirements need an additional dimension of observation: **which call must happen before which call?**

Consider an account deletion system:

1. Check whether the operator has permission to delete the account.
2. Only when permitted, request account deletion.
3. Only after the deletion operation reports no error, publish the `AccountDeleted` event.

If the system invokes deletion **before checking permission**, that is a security bug even if it eventually throws an exception. If it publishes the event **before requesting deletion**, another system might process an event about an account that has not yet been deleted. Both calls may have occurred **exactly once**, yet the workflow is still wrong.

Mockito supports `InOrder` to verify the recorded order across one or more mocks:

~~~java
InOrder ordered = inOrder(accessPolicy, accounts, eventPublisher);

ordered.verify(accessPolicy).mayDelete("operator", "ACC-42");
ordered.verify(accounts).deleteById("ACC-42");
ordered.verify(eventPublisher).publishDeleted("ACC-42");
~~~

However, `InOrder` **should not appear in every unit test**. If two independent calculations or data reads can swap positions without changing the business outcome, locking down their order only turns the test into a recording of implementation details and makes it brittle during refactoring.

### Learning outcomes

After this lesson, you will be able to:

- Recognize when invocation order belongs to the **business contract, security boundary, or interaction protocol**.
- Distinguish regular `verify` from `InOrder.verify` across multiple mocks.
- Write JUnit Jupiter + Mockito tests for the **permission check → delete → publish event** sequence.
- Test the denied branch and error branch where downstream actions **must not occur**.
- Understand that `InOrder` checks the order of **selected invocations**, not the entire history by default.
- Choose between `InOrder`, `never()`, `verifyNoInteractions(...)`, state assertions, and integration tests.
- Avoid verifying the order of getters, helpers, and independent queries that are not part of the contract.

> The examples use **Java 17+**, **JUnit Jupiter**, and **Mockito**. Tests run the real service class with mocks at the boundary; there is no need to start a Spring context or connect to a database/message broker.

## 2. How to determine whether order is part of the contract

Before writing `InOrder`, ask: **if two steps are swapped and the return value still looks the same, is an observable commitment violated?**

| Scenario | Does order matter? | Why? |
| --- | --- | --- |
| Check permission before deleting data | **Yes** | Deleting first and rejecting afterward is a safety/security violation |
| Validate input before requesting payment capture | **Yes** | Side effects must not be created on invalid input |
| Send receipt only after payment is accepted | **Yes** | Avoid falsely confirming an unsuccessful transaction |
| Publish an event after completing a contracted write operation | **Yes** | Consumers should not see an event for a change that has not been made |
| Call `getTaxRate()` then `getShippingRate()`, both independent | Usually **no** | Swapping positions does not change the final result |
| Call two pure helpers to compute a sum and normalize data | Usually **no** | This is an algorithmic organization detail |
| Record a metric before or after a calculation when the contract does not specify | Usually **no** | Tests that lock telemetry order break unnecessarily |
| Protocol sequence `begin → write → commit` | **Yes**, if it is the defined port protocol | Reordering makes the operation invalid |

**Not every order present in code is a contracted order.** A good test expresses the rule the business needs to protect; it does not force every refactoring to preserve the exact order of every statement.

Three strong indicators for treating order as part of the contract:

1. **Irreversible or hard-to-reverse side effects:** deleting data, charging money, sending notifications, publishing events.
2. **Mandatory preconditions:** checking permissions, existence, state, or approval results before performing a dangerous action.
3. **Inter-collaborator protocols:** a resource must be created before it is used; state must be saved before emitting a signal that depends on that state.

Conversely, for pure logic, you should usually check **return values** instead of helper invocation order.

## 3. Three different forms of verification—do not mix their goals

Clearly distinguish the goal and the tool:

| What the test asks | Appropriate tool | What must not be inferred |
| --- | --- | --- |
| Was method A called with the right data? | `verify(mock).A(args)` | Does not prove A happened before B |
| Must A happen **before** B across mocks? | `InOrder` | Does not automatically forbid all other calls |
| On an error branch, must B never be called at all? | `verifyNoInteractions(mockB)` or appropriately scoped `never()` | Does not prove rollback or real data state |
| Must the service return a specific result? | `assertEquals`, `assertThrows` | Does not prove side effects outside the system |
| Did the database commit or did the broker receive the message? | Appropriate integration/contract test | Mockito only sees invocations on test doubles |

### Why regular verify is not enough

Suppose in real code the following happens:

~~~text
1. eventPublisher.publishDeleted("ACC-42")
2. accounts.deleteById("ACC-42")
~~~

After Act, these two checks can still succeed:

~~~java
verify(accounts).deleteById("ACC-42");
verify(eventPublisher).publishDeleted("ACC-42");
~~~

Mockito only verifies that each call **occurred** with the right arguments; it does not know whether the test intends to constrain their order. Writing `verify(accounts)` before `verify(eventPublisher)` in **test code** does not make Mockito enforce that order on the runtime history.

Same scenario using `InOrder`:

~~~java
InOrder sequence = inOrder(accounts, eventPublisher);
sequence.verify(accounts).deleteById("ACC-42");
sequence.verify(eventPublisher).publishDeleted("ACC-42");
~~~

If the application calls the publisher before the repository, the check for the expected order will fail. **This is where `InOrder` solves a real gap in regular `verify`.**

## 4. Application code: check permission, delete, then publish event

Suppose the business API is `AccountDeletionService.deleteAccount(actorId, accountId)`. Contract for the example:

1. Operator ID and account ID must not be null/blank.
2. Query `AccessPolicy` before producing any side effects.
3. If forbidden, throw `DeletionForbiddenException` and **do not** call the repository or publisher.
4. If permitted, call `AccountRepository.deleteById(accountId)`.
5. Only after `deleteById` completes **without throwing an exception**, call `DeletionEventPublisher.publishDeleted(accountId)`.

The types below can be placed in package `example.account`. We use simple interfaces to observe business boundaries.

~~~java
package example.account;

interface AccessPolicy {
    boolean mayDelete(String actorId, String accountId);
}

interface AccountRepository {
    void deleteById(String accountId);
}

interface DeletionEventPublisher {
    void publishDeleted(String accountId);
}

final class DeletionForbiddenException extends RuntimeException {
    DeletionForbiddenException(String accountId) {
        super("Deletion forbidden: " + accountId);
    }
}

final class AccountStorageException extends RuntimeException {
    AccountStorageException(String message) {
        super(message);
    }
}
~~~

Real implementation under test:

~~~java
package example.account;

final class AccountDeletionService {
    private final AccessPolicy access;
    private final AccountRepository accounts;
    private final DeletionEventPublisher events;

    AccountDeletionService(
        AccessPolicy access,
        AccountRepository accounts,
        DeletionEventPublisher events
    ) {
        this.access = access;
        this.accounts = accounts;
        this.events = events;
    }

    void deleteAccount(String actorId, String accountId) {
        if (actorId == null || actorId.isBlank()
                || accountId == null || accountId.isBlank()) {
            throw new IllegalArgumentException(
                "Actor and account are required"
            );
        }

        if (!access.mayDelete(actorId, accountId)) {
            throw new DeletionForbiddenException(accountId);
        }

        accounts.deleteById(accountId);
        events.publishDeleted(accountId);
    }
}
~~~

### Contract interaction diagram

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant S as Real AccountDeletionService
    participant A as AccessPolicy mock
    participant R as AccountRepository mock
    participant E as DeletionEventPublisher mock
    T->>A: stub mayDelete(actor, account) = true
    T->>S: deleteAccount(actor, account)
    S->>A: mayDelete(actor, account)
    A-->>S: true
    S->>R: deleteById(account)
    R-->>S: Completes without error
    S->>E: publishDeleted(account)
    S-->>T: void
    T->>T: InOrder.verify(A), verify(R), verify(E)
~~~

**Important note:** in this unit test, `deleteById` is a `void` method on a **mock**, so returning normally only indicates that the invocation was not stubbed to throw an error. It **does not prove that a real database deleted/committed**. Similarly, calling `publishDeleted` on a mock does not prove that a broker received the event. To protect commitments across real boundaries (especially transactions and outbox), integration tests are needed.

## 5. First unit test using InOrder across three mocks

We use `@ExtendWith(MockitoExtension.class)`, create three mocks, and instantiate the **real service**. Place the test in `src/test/java/example/account/AccountDeletionServiceTest.java`:

~~~java
package example.account;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class AccountDeletionServiceTest {
    @Mock
    AccessPolicy access;

    @Mock
    AccountRepository accounts;

    @Mock
    DeletionEventPublisher events;

    private AccountDeletionService service;

    @BeforeEach
    void setUp() {
        service = new AccountDeletionService(
            access, accounts, events
        );
    }

    @Test
    void checksPermissionBeforeDeletingAndPublishing() {
        when(access.mayDelete("operator", "ACC-42"))
            .thenReturn(true);

        // Act: run real code, not manual mock calls.
        service.deleteAccount("operator", "ACC-42");

        // Assert/Verify: three milestones in business order.
        InOrder sequence = inOrder(access, accounts, events);

        sequence.verify(access)
            .mayDelete("operator", "ACC-42");
        sequence.verify(accounts)
            .deleteById("ACC-42");
        sequence.verify(events)
            .publishDeleted("ACC-42");
    }
}
~~~

How to read this:

- `when(access.mayDelete(...)).thenReturn(true)` is **stubbing**: decides the permitted branch for the test.
- `service.deleteAccount(...)` is the **Act** step, where real code invokes the three mocks.
- `inOrder(access, accounts, events)` creates a verification object **following chronological invocation order** across the specified mocks. **The order in which mocks are listed in `inOrder(...)` is not itself the expected order**; the subsequent `sequence.verify(...)` calls define the order to check.
- `sequence.verify(access)...` verifies the permission check came first.
- `sequence.verify(accounts)...` verifies the deletion request came after the permission check.
- `sequence.verify(events)...` verifies the event publication request came after deletion.

**A maintainability technique:** name the test after the contract `checksPermissionBeforeDeletingAndPublishing` rather than `callsFirstMethodSecondMethodThirdMethod`. The first name explains why `InOrder` is needed.

### Why does this test verify enough without verifying too much?

It only checks **three business-meaningful boundaries**. If later the service introduces a value object, calls an ID normalization function, or records a metric in between, the test will not needlessly force updates to helper ordering because the contract has not changed.

If the system has an independent rule such as "must not delete twice", add a dedicated invocation-count check; `InOrder` does not automatically guarantee there are no calls beyond the selected ones.

## 6. Swapping the order to see what InOrder actually catches

Imagine the implementation is accidentally altered:

~~~java
// Bug illustration: publishing the event before requesting deletion.
events.publishDeleted(accountId);
accounts.deleteById(accountId);
~~~

In that case:

~~~java
verify(accounts).deleteById("ACC-42");
verify(events).publishDeleted("ACC-42");
~~~

can still **pass** because both calls exist.

However, the test snippet:

~~~java
InOrder order = inOrder(accounts, events);
order.verify(accounts).deleteById("ACC-42");
order.verify(events).publishDeleted("ACC-42");
~~~

will **fail** if the event was sent before the deletion request. That is the incorrect ordering change the test needs to detect.

Another more serious bug:

~~~java
// Bug illustration: deleting first, checking permission afterward.
accounts.deleteById(accountId);
if (!access.mayDelete(actorId, accountId)) {
    throw new DeletionForbiddenException(accountId);
}
events.publishDeleted(accountId);
~~~

If the actor is permitted, a test that only verifies all three methods were called may stay green. `InOrder` catches `deleteById` occurring before `mayDelete`. However, to protect **behavior when denied**, a separate test in the next section is still needed; a test running only the permitted branch does not by itself prove the denied branch is safe.

## 7. Denied branch: sometimes "must not be called" matters more than order

For an unauthorized operator, the service must throw an exception and **not** delete or publish the event:

~~~java
@Test
void deniedActorCannotDeleteOrPublish() {
    when(access.mayDelete("visitor", "ACC-42"))
        .thenReturn(false);

    DeletionForbiddenException thrown = assertThrows(
        DeletionForbiddenException.class,
        () -> service.deleteAccount("visitor", "ACC-42")
    );

    assertEquals(
        "Deletion forbidden: ACC-42", thrown.getMessage()
    );
    verify(access).mayDelete("visitor", "ACC-42");
    verifyNoInteractions(accounts, events);
}
~~~

**Why is `InOrder` not needed here?** Only one interaction is allowed (`AccessPolicy`), while the repository and publisher **must not be called at all**. `verifyNoInteractions(accounts, events)` expresses this requirement accurately. Writing `InOrder` across three mocks in a denied test provides no more useful information than forbidding side effects.

**Do not rely implicitly on a mock's default `false` value.** Here, `thenReturn(false)` shows that the test is intentionally constructing a *denied* case rather than accidentally forgetting to stub.

If a collaborator has both permitted calls and forbidden actions, choose `never()` with a sufficiently broad matcher to forbid **the specific dangerous action**. `verifyNoInteractions(mock)` is only appropriate when that mock must receive zero calls whatsoever.

## 8. Repository error branch: event must not be published

Suppose permission was granted, but the repository reports an error during deletion. We want to ensure the publisher **is not called after a failed deletion**.

Because `AccountRepository.deleteById(...)` returns `void`, use `doThrow(...)`:

~~~java
@Test
void storageFailureDoesNotPublishDeletionEvent() {
    when(access.mayDelete("operator", "ACC-42"))
        .thenReturn(true);

    doThrow(new AccountStorageException("database unavailable"))
        .when(accounts).deleteById("ACC-42");

    AccountStorageException thrown = assertThrows(
        AccountStorageException.class,
        () -> service.deleteAccount("operator", "ACC-42")
    );

    assertEquals("database unavailable", thrown.getMessage());

    InOrder order = inOrder(access, accounts);
    order.verify(access)
        .mayDelete("operator", "ACC-42");
    order.verify(accounts)
        .deleteById("ACC-42");

    verifyNoInteractions(events);
}
~~~

Here:

- `doThrow(...).when(accounts).deleteById(...)` simulates an error from a `void` method. Do not use `when(accounts.deleteById(...))` because a void call has no return value to pass to `when`.
- When the service calls `deleteById(...)`, Mockito records the invocation and then throws the exception; therefore, that call can still be verified.
- `assertThrows(...)` shows that the exception is propagated to the caller per the example contract.
- `verifyNoInteractions(events)` directly protects the rule: **do not emit `AccountDeleted` if the deletion request errors**.

**Remember to distinguish:** a mock returning without error does not guarantee the database committed, and an exception does not prove the real database remained completely unchanged. Post-commit failure cases or atomicity between database and message broker must be tested at the integration/transaction-design level.

## 9. Invalid input: no dependencies may be called

A precondition more important than ordering is **performing no side effects when input is invalid**:

~~~java
@Test
void rejectsInvalidIdentifiersBeforeAnyDependencyCall() {
    assertThrows(
        IllegalArgumentException.class,
        () -> service.deleteAccount(" ", "ACC-42")
    );

    verifyNoInteractions(access, accounts, events);
}
~~~

In this case, there is no need to stub any mock because the code must stop before calling `AccessPolicy`. If you stub `mayDelete` without using it, `MockitoExtension` under strict stubbing may report an unused setup.

This test should coexist with the success-path ordering test. A single test with `InOrder` on the valid branch **does not replace** tests protecting failure boundaries.

## 10. InOrder checks relative order, not a complete transcript

Mockito designed `InOrder` to allow verifying **selected invocations of interest**, without forcing you to verify every single interaction.

Suppose an object has these methods:

~~~java
interface Reporter {
    void debug();
    void markStarted();
    void markCompleted();
}
~~~

An interaction history:

~~~java
Reporter reporter = mock(Reporter.class);

reporter.debug();         // May just be telemetry
reporter.markStarted();   // Contract milestone
reporter.markCompleted(); // Contract milestone

InOrder order = inOrder(reporter);
order.verify(reporter).markStarted();
order.verify(reporter).markCompleted();
~~~

This snippet **passes**, even though `debug()` occurred before `markStarted()`. Because `debug` is not part of the ordering relationship the test needs to protect, we do not have to verify it.

**Note, however:** `InOrder` is not a proof that **no other calls occurred** or that **all calls occurred exactly once**. If the system truly forbids a certain action, add an explicit check for that action. Do not use `InOrder` in place of `verifyNoInteractions` or state assertions.

### Single or multiple mocks?

- `inOrder(oneMock)`: useful when **two different operations on the same collaborator** must follow a sequence, such as `begin() → commit()`.
- `inOrder(firstMock, secondMock)`: useful when **order across different boundaries** is the contract, for example repository deletes then event publisher publishes.
- `inOrder(access, accounts, events)`: should only include collaborators whose milestones belong to the contract.

There is no need to pass every mock in the test to `inOrder(...)`. If a mock is only used to read configuration or record telemetry and its order is irrelevant, it can usually be omitted from order verification.

## 11. How does InOrder.verifyNoMoreInteractions differ from verifyNoMoreInteractions?

Two easily confused APIs:

- `Mockito.verifyNoMoreInteractions(mock)`: checks that **there are no unverified calls remaining on the mock** (within the scope of the passed mocks).
- `InOrder.verifyNoMoreInteractions()`: checks that **there are no unverified calls after the last verified position** in the ordered sequence; it **does not necessarily detect calls appearing before the verified calls**.

Illustrative example:

~~~java
Reporter reporter = mock(Reporter.class);

reporter.debug();         // Call 1
reporter.markStarted();   // Call 2
reporter.markCompleted(); // Call 3

InOrder order = inOrder(reporter);
order.verify(reporter).markStarted();
order.verify(reporter).markCompleted();

// May pass: no remaining calls after markCompleted().
order.verifyNoMoreInteractions();

// But checking for no unverified interactions across the whole mock
// will fail because debug() has not been verified:
// Mockito.verifyNoMoreInteractions(reporter);
~~~

This difference is documented directly in the [Javadoc for `InOrder.verifyNoMoreInteractions()`](https://javadoc.io/static/org.mockito/mockito-core/5.24.0/org.mockito/org/mockito/InOrder.html).

**Do not add both just to "be sure."** "No more interactions" checks are only useful when **the number and scope of extra interactions** are genuinely forbidden by the contract. If adding a valid logging step causes the test to fail, the test may be over-constraining implementation details unnecessarily.

### Verification modes for invocation counts

`order.verify(mock).method()` defaults to verifying once under the default verification mode. When there is an explicit count requirement, you can use:

~~~java
InOrder order = inOrder(reporter);
order.verify(reporter, times(1)).markStarted();
order.verify(reporter, times(1)).markCompleted();
~~~

However, `times(1)` within an ordered sequence does not automatically replace a constraint on the "total number of calls to the method across the entire history" if there are calls outside the verified portion. If each deletion must occur only once, combine appropriate count/scope checks rather than assuming all extra calls were caught by `InOrder`.

## 12. Counterexample lesson: independent reads do not need order locking

Consider a service calculating a selling price from two information sources:

- `TaxRateClient` provides the tax amount.
- `DeliveryPriceClient` provides the shipping fee.

Suppose the two reads are **independent**: neither mutates state, and there is no requirement to query source A before source B.

~~~java
interface TaxRateClient {
    long taxCents(String region);
}

interface DeliveryPriceClient {
    long deliveryCents(String postalCode);
}

final class TotalCalculator {
    private final TaxRateClient tax;
    private final DeliveryPriceClient delivery;

    TotalCalculator(TaxRateClient tax, DeliveryPriceClient delivery) {
        this.tax = tax;
        this.delivery = delivery;
    }

    long total(
        String region, String postalCode, long subtotalCents
    ) {
        long taxAmount = tax.taxCents(region);
        long shippingAmount = delivery.deliveryCents(postalCode);
        return Math.addExact(
            subtotalCents,
            Math.addExact(taxAmount, shippingAmount)
        );
    }
}
~~~

Appropriate test:

~~~java
@Test
void computesTotalFromTwoIndependentSources() {
    TaxRateClient tax = mock(TaxRateClient.class);
    DeliveryPriceClient delivery =
        mock(DeliveryPriceClient.class);

    when(tax.taxCents("VN")).thenReturn(1_000L);
    when(delivery.deliveryCents("700000"))
        .thenReturn(2_000L);

    TotalCalculator calculator =
        new TotalCalculator(tax, delivery);

    long total = calculator.total("VN", "700000", 10_000L);

    assertEquals(13_000L, total);
}
~~~

If the implementation changes to fetch the delivery fee **before** fetching tax, the result is still 13,000 cents; from the described contract's perspective, behavior has not changed. Therefore, the test **does not need**:

~~~java
// Do not lock order when there is no business constraint:
InOrder order = inOrder(tax, delivery);
order.verify(tax).taxCents("VN");
order.verify(delivery).deliveryCents("700000");
~~~

If each port must be called exactly once due to service-fee or caching limits, you can verify **invocation count** with `verify(...)` without constraining **order**. These are two different requirements.

The `TotalCalculator` examples in this section are standalone illustrations; do not place these methods directly into `AccountDeletionServiceTest` without creating the corresponding types/imports.

## 13. "Needs sorting" differs from "needs InOrder verification"

Not every requirement containing the words "before" or "after" should be tested with interaction order.

### Data ordering

For example, "products must be sorted by ascending price" is a requirement about **the order of elements in the result**. If a service returns a sorted `List<Product>`, assert the resulting list:

~~~java
assertEquals(expectedSortedProducts, actualProducts);
~~~

There is no need to use `InOrder` to verify the service called `sort()` before `map()`. Users care about the final list, not which helpers the internal algorithm used.

### Order between external side effects

For example, "do not send a deletion notification when the deletion request has not completed" is a requirement about **call order across ports with side effects**. This is a case where `InOrder` makes sense in a unit test. However, if you need to guarantee the notification only appears after a successful database **commit**, `InOrder` is only one small part of the test suite; integration tests and proper design are required.

### Protocol or transaction order

If an adapter must call `begin → write → commit` on a protocol interface, `InOrder` can verify the API sequence. However, that test should live at the layer responsible for **protocol orchestration**, rather than spreading such verification into every service that happens to use the adapter.

## 14. Known limitations of InOrder

### 14.1. An InOrder check does not prove a real transaction or commit

~~~java
sequence.verify(accounts).deleteById("ACC-42");
sequence.verify(events).publishDeleted("ACC-42");
~~~

Only states that the mock repository received the `deleteById` call **before** the mock publisher received the `publishDeleted` call. It does not tell you:

- Whether the database committed or the transaction rolled back.
- Whether the event reached the message broker or consumers.
- Whether an outbox mechanism wrote the message atomically with the data record.
- Whether another execution could encounter a race condition.

Real systems should consider transactions/outbox or appropriate consistency mechanisms, plus integration tests. Never treat the call order of two mocks as proof of atomicity across two distributed systems.

### 14.2. Asynchronous calls make order verification more complex

If a service fires and forgets an event on a separate thread, a `verify` running immediately after the service method may arrive too early. Even if `InOrder` records the order in which invocations were issued, it does not automatically ensure asynchronous tasks **have completed**.

When an API can return a `CompletionStage` or `CompletableFuture`, the test should wait for completion in a controlled manner before verifying. With real event systems, the contract might only promise dispatch order, not consumer receipt/completion order. You need to identify which **point in time** the business actually requires.

Avoid arbitrary `Thread.sleep(...)` calls to let tests pass "by luck"; CI machine latencies can differ from development machines.

### 14.3. Adding a valid helper should not turn tests red

If a `metrics.record("deletion_attempt")` call is added before or between steps, a test checking only the three key milestones should continue to pass. When a telemetry step is validly added, that should not force changes to business tests.

The same applies to `logger.debug(...)`, getters, mappers, or internal formatters. These do not automatically become part of the contract just because `InOrder` could observe some of them.

### 14.4. Choose the right mocks and instances

`InOrder` only sees interactions on **the exact mocks passed into it**. If you verify mock `accounts` while the service was constructed with a different repository instance, the test may report "wanted but not invoked". Check constructor injection, `@Mock`/`@InjectMocks`, and test boundaries.

In this lesson, we deliberately construct `AccountDeletionService` directly to make clear which three mocks are used; there is no need to `spy` or mock the service class itself.

## 15. Common mistakes when verifying order

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Two separate `verify` calls pass even when the workflow order is reversed | Regular `verify` does not check chronological order | Use `InOrder` for the two boundaries whose order belongs to the contract |
| `InOrder` fails after swapping two independent reads | Test locks down implementation details | Remove `InOrder`; assert results/invocation counts where needed |
| Denied deletion test still triggers an event | Only asserted the exception without forbidding side effects | Add `verifyNoInteractions(events)` or appropriate negative verification |
| Test fails when valid logging is added | `verifyNoMoreInteractions` is too broad | Only verify milestones and forbidden interactions |
| Verifying the order of a dozen helpers | Failure to distinguish contract from implementation | Keep only critical boundaries: permission, deletion, event |
| Order of mocks in `inOrder(a, b)` mistaken for the expectation | Parameter list only selects participating mocks | The expectation lies in the order of `order.verify(...)` calls |
| `order.verifyNoMoreInteractions()` passes despite an earlier unverified call | Only checks for no remaining calls after the last verified position | Use the API matching the goal; do not treat the two modes as equivalent |
| `Wanted but not invoked` | Wrong mock or wrong arguments | Check injected objects and actual arguments |
| Async test passes sometimes and fails sometimes | Verified before task completion or non-deterministic order | Await completion/synchronization protocol, verify the exact milestone to protect |
| `InOrder` passes but event does not appear on broker | Mock only records local calls | Integration test adapter, outbox, transaction, and broker |
| Fails to catch a second deletion call | Only checked one matching call in the sequence | Add count/extra-interaction constraints where business-meaningful |

Read Mockito failure messages with three questions in mind: **is it the right mock instance, are the arguments right, and is the expected order truly a system commitment?** Do not fix a failure by reversing the `order.verify(...)` lines just to turn the test green if the production code has violated the workflow.

## 16. Workflow for designing just-enough order tests

A short practical workflow helps avoid unnecessary order locking:

1. **State the requirement:** "Delete only when permitted; emit the event only after deletion succeeds without error."
2. **List boundaries with side effects:** `AccessPolicy`, `AccountRepository`, and `DeletionEventPublisher`.
3. **Select the ordering relationships that must be protected:** `mayDelete → deleteById → publishDeleted`.
4. **Stub minimally for branch conditions:** `mayDelete(...)=true` for the permitted flow; no need to stub the two default void methods.
5. **Act exactly once:** call `service.deleteAccount(...)`.
6. **Verify meaningful order:** `InOrder` for the milestones.
7. **Add negative-branch tests:** when forbidden or deletion errors, publisher/repository must not be called per the contract.
8. **Do not lock secondary order:** logging, metrics, getters, and independent reads.
9. **Evaluate boundaries:** if the requirement truly speaks to commits, transactions, or consumers, have corresponding integration tests.

### Tool selection matrix

| Risk to protect against | Recommended check |
| --- | --- |
| Deleting before checking permission | `InOrder(access, accounts)` |
| Event before deletion request | `InOrder(accounts, events)` |
| Deleting without permission | `verifyNoInteractions(accounts, events)` |
| Deletion throws an error yet event is still published | `assertThrows` + `verifyNoInteractions(events)` |
| Calling repository twice causing duplicate side effects | `verify(accounts, times(1))` with appropriate arguments and needed extra-interaction checks |
| Wrong total amount / output list | State/result assertions, not `InOrder` |
| Uncommitted data write while event is already on broker | Integration/transaction/outbox test; an `InOrder` unit test is not enough |

## 17. Practice exercises

**Exercise A — Identify the contract:** Among the action pairs "permission check/deletion", "get tax/get shipping fee", "save order/emit event", and "read two independent configs", choose which pairs have mandatory order under typical requirements. Explain the consequence if the order is reversed.

**Exercise B — Basic InOrder:** With `AccountDeletionService`, create three mocks and stub `mayDelete("operator", "ACC-42")` to return `true`. Write a test checking permission first, deletion second, and event emission last.

**Exercise C — Introduce a bug by swapping code:** In the service, swap `deleteById` and `publishDeleted`. Predict the outcome of two separate `verify` calls and the outcome of `InOrder.verify`. Explain why one approach misses the business bug.

**Exercise D — Denied branch:** `AccessPolicy` returns `false`. Write a test with `assertThrows(DeletionForbiddenException.class, ...)` and verify the repository/publisher are not called. Is `InOrder` needed for this branch?

**Exercise E — Repository failure:** Use `doThrow` to make `accounts.deleteById("ACC-42")` throw `AccountStorageException`. Write a test verifying the publisher is not called. Why can a void operation that threw an error still be verified with `verify`?

**Exercise F — InOrder.verifyNoMoreInteractions:** Given a `Reporter` mock receiving `debug → markStarted → markCompleted`, verify only `markStarted` and `markCompleted` with `InOrder`. Do `order.verifyNoMoreInteractions()` and `Mockito.verifyNoMoreInteractions(reporter)` produce the same result? Why?

**Exercise G — Brittle test:** A team wants to check `normalizeId → readConfig → mayDelete → mapDto → deleteById → metrics → publishDeleted` with `InOrder`. Select **at least three milestones** that truly belong to the contract and remove unnecessary implementation-detail constraints.

**Exercise H — Asynchronous execution:** `publishDeleted` is scheduled via an async queue. `deleteAccount` returns before the worker invokes the publisher. What needs to be added to the API/test so order verification does not depend on machine execution speed? Which test level verifies the event was received by the broker?

**Exercise I — Order and idempotency:** A deletion accidentally invokes `deleteById` twice while publishing the event only once. Can an `InOrder` test verifying the three milestones reliably catch the duplicate deletion bug? Propose additional contract-based checks.

### Guidance answers

| Exercise | Expected content |
| --- | --- |
| A | Checking permission before deletion and deleting/saving before event are business order; two independent reads usually are not |
| B | `InOrder order = inOrder(access, accounts, events)` followed by `order.verify(...)` for the three milestones |
| C | Separate verifications may pass; `InOrder` catches the event occurring before deletion |
| D | `assertThrows` + `verifyNoInteractions(accounts, events)`, no `InOrder` needed when only one interaction is permitted |
| E | `doThrow(...).when(accounts).deleteById(...)`; verifiable because Mockito still records the invocation |
| F | `InOrder` can pass since no calls follow `markCompleted`; whole-mock check fails because `debug` is unverified |
| G | Core milestones: `mayDelete → deleteById → publishDeleted`; helpers/metrics are not automatically part of the contract |
| H | Wait for `CompletionStage`/controlled completion signal; real adapter/broker requires integration tests |
| I | Not by default; add invocation-count or extra-interaction checks and idempotency tests at real boundaries |

## 18. Checklist before adding InOrder to a test

- [ ] I can explain the **business consequence** if the order of the two calls is reversed.
- [ ] The calls to verify belong to meaningful boundaries: security, side effects, or protocol.
- [ ] I know regular `verify` **does not** check invocation order.
- [ ] I create `InOrder` only for the relevant mocks, without adding every helper just for completeness.
- [ ] I understand the order in the `inOrder(a, b)` list **does not itself set the expected order**.
- [ ] I only `verify` necessary milestones, avoiding forcing tests to match every internal step.
- [ ] Denied branches verify **no side effects occurred** rather than only checking the exception.
- [ ] If deletion or an external call throws an error, I verify subsequent actions are not triggered.
- [ ] I do not confuse `InOrder.verifyNoMoreInteractions` with checking every unverified interaction.
- [ ] If invocation count carries risk (duplicate deletion/charge), I verified the **count** per the contract.
- [ ] I do not treat `InOrder` as proof of transaction commit, rollback, or broker delivery.
- [ ] For asynchronous processing, tests synchronize at the appropriate completion milestone.
- [ ] A refactoring that changes helpers while preserving business milestones will not break the test.
- [ ] Tests assert outputs/state when that is what users care about.

### References

- [Mockito Javadoc — `InOrder` and `verifyNoMoreInteractions()`](https://javadoc.io/static/org.mockito/mockito-core/5.24.0/org.mockito/org/mockito/InOrder.html)
- [Mockito Javadoc — `inOrder(...)`, `verify(...)`, and verification modes](https://javadoc.io/static/org.mockito/mockito-core/5.22.0/org.mockito/org/mockito/Mockito.html)
- [Mockito — stubbing and verification overview](https://site.mockito.org/)
- [JUnit Jupiter User Guide — exceptions, assertions, and test lifecycle](https://docs.junit.org/current/user-guide/)

---

**Key takeaway:** Only use `InOrder` when **interaction order is a pass/fail condition of the contract**: checking permission before creating side effects, completing a mandatory step before sending the next signal, or adhering to a protocol. Pick a few meaningful milestones, combine with `verifyNoInteractions` on error branches, and do not lock the order of independent helpers or queries. Unit tests with Mockito verify **call order on mocks**, not real commits or delivery across external systems.
