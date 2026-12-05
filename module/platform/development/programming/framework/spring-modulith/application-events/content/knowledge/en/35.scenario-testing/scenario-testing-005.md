# Expect state

In asynchronous event testing, confirming that an event was published is not enough to prove that a listener completed the business work. A useful test waits for the state observed by users or other modules to change to the expected value. Spring Modulith provides the `Scenario` API with `andWaitForStateChange(…)` and `andExpect(…)` to express this testing style.

For example, the confirm-order use case publishes `OrderConfirmed`. A projection module's listener updates `OrderSummary` after commit. The test triggers the use case, waits for the read model query result to change, and then asserts that the final status is `CONFIRMED`. This tests asynchronous effects at the business boundary instead of relying on thread timing.

## 1. Distinguishing event arrival and state expectation

An event flow has several milestones:

1. The use case calls `ApplicationEventPublisher.publishEvent(…)`.
2. The source transaction commits.
3. Transaction-bound listeners are triggered.
4. The listener performs business or read model updates.
5. The listener's transaction commits.
6. The new state becomes queryable from a repository or query service.

The two expectation styles check different milestones:

| Verification style | What it confirms | What it does not prove on its own |
| --- | --- | --- |
| `andWaitForEventOfType(…).toArrive()` | An event of the expected type was published in the scenario. | That the listener processed it successfully or business state changed. |
| `andWaitForStateChange(…).andExpect(…)` | The observable result changed and satisfied assertions. | That the tested event was the sole cause if another flow also updates that state. |

When the goal is verifying the publishing contract, wait for the event to arrive. When the goal is verifying that the listener updates data, wait for a state change. For critical flows, combine both: verify the right event was emitted and the final state reflects the expected effect.

## 2. Scenario API in Spring Modulith

`@ApplicationModuleTest` boots a module scope to test a module's behavior and configured interactions. The `Scenario` parameter is supplied by Spring Modulith in tests to trigger actions, wait for events, or wait for state changes.

A simple example:

```java
@ApplicationModuleTest
class OrderProjectionScenarioTests {

    @Autowired ConfirmOrderService confirmOrder;
    @Autowired OrderSummaryRepository summaries;

    @Test
    void projectsConfirmedOrder(Scenario scenario) {
        UUID orderId = createPendingOrder();

        scenario.stimulate(() -> confirmOrder.confirm(orderId))
                .andWaitForStateChange(() -> summaries.findById(orderId))
                .andExpect(actual -> {
                    assertThat(actual).isPresent();
                    assertThat(actual.orElseThrow().status())
                            .isEqualTo(OrderStatus.CONFIRMED);
                });
    }
}
```

In the example, `stimulate(…)` invokes the use case as the triggering action. `andWaitForStateChange(…)` accepts a `Supplier` to read the state under observation. When the read result changes, `andExpect(…)` verifies the obtained value. `OrderSummaryRepository`, `ConfirmOrderService`, and `createPendingOrder()` are illustrative application components.

The Scenario API includes a bounded waiting mechanism. You can configure a maximum wait time using the API provided by your Spring Modulith version, such as `andWaitAtMost(Duration.ofSeconds(5))` on a state expectation if supported by your version. Use the exact packages and methods from your project's dependency; do not replace them with manual loops or `Thread.sleep()`.

## 3. Initial condition must differ from target state

`andWaitForStateChange(…)` must be able to observe a change from the initial state. Therefore, fixture data should establish a clear starting state.

For example:

| Timing | `OrderSummary` status |
| --- | --- |
| Before triggering | `PENDING` |
| After listener processes | `CONFIRMED` |

If the fixture is already `CONFIRMED` before invoking the use case, the test fails to prove that the listener updated the state. Similarly, if the supplier always returns an unchanging value or does not reflect fresh database data, Scenario cannot properly observe the transition.

Create fixtures with unique IDs per test, verify the initial state before triggering, and then run the scenario. This prevents leftover data from an earlier test or another listener from accidentally making the assertion pass.

## 4. Supplier must read fresh state

The supplier passed to `andWaitForStateChange(…)` is called to fetch the observed state. The supplier should execute a fresh query and return an easily comparable value, such as `Optional<OrderSummary>`, a snapshot record, or a status enum.

Avoid returning a mutable entity held in an existing persistence context while expecting the test to see updates from another transaction. The entity may be the same object reference or cached in the first-level cache. Query through a repository/query service with a fresh read transaction and return an immutable DTO if needed.

Example query method:

```java
public Optional<OrderSummarySnapshot> findSnapshot(UUID orderId) {
    return summaries.findById(orderId)
            .map(summary -> new OrderSummarySnapshot(
                    summary.getId(),
                    summary.getStatus(),
                    summary.getVersion()
            ));
}

public record OrderSummarySnapshot(
        UUID orderId,
        OrderStatus status,
        long version
) {}
```

An immutable snapshot lets equality comparisons detect that `PENDING` transitioned to `CONFIRMED` or that the version incremented. If using a `Supplier<Boolean>`, make sure the initial value and post-processing value genuinely differ; a full snapshot is usually easier to diagnose than a bare boolean.

## 5. Verifying business state, not just existence

Assertions should express the business condition the listener is required to establish. Simply checking that a record exists is often too weak: the record could have existed already, been created with the wrong status, or be missing key fields.

Example asserting multiple fields:

```java
scenario.stimulate(() -> confirmOrder.confirm(orderId))
        .andWaitForStateChange(() -> summaries.findById(orderId))
        .andExpect(actual -> {
            OrderSummary summary = actual.orElseThrow();

            assertThat(summary.getStatus())
                    .isEqualTo(OrderStatus.CONFIRMED);
            assertThat(summary.getOrderId()).isEqualTo(orderId);
            assertThat(summary.getTotalAmount())
                    .isEqualByComparingTo("125.00");
            assertThat(summary.getVersion()).isPositive();
        });
```

Assertions should follow the read model contract. Do not assert every technical column if it is unrelated to behavior. If a listener is only responsible for updating status, avoid coupling the test to internal timestamps or repository call order.

## 6. Combining event expectation and state expectation

Event expectation and state expectation answer two different questions. You can split them into two focused tests to separate publisher errors from listener errors, or combine them in one scenario chain if supported by your Scenario API version while still invoking the use case only once.

Test verifying event arrival:

```java
@ApplicationModuleTest
class OrderEventPublicationTests {

    @Autowired ConfirmOrderService confirmOrder;

    @Test
    void publishesOrderConfirmed(Scenario scenario) {
        UUID orderId = createPendingOrder();

        scenario.stimulate(() -> confirmOrder.confirm(orderId))
                .andWaitForEventOfType(OrderConfirmed.class)
                .toArrive();
    }
}
```

Test verifying projection state after the same business action, in a separate test:

```java
@ApplicationModuleTest
class OrderProjectionStateTests {

    @Autowired ConfirmOrderService confirmOrder;
    @Autowired OrderSummaryRepository summaries;

    @Test
    void projectsConfirmedOrder(Scenario scenario) {
        UUID orderId = createPendingOrder();

        scenario.stimulate(() -> confirmOrder.confirm(orderId))
                .andWaitForStateChange(() -> summaries.findById(orderId))
                .andExpect(actual -> assertThat(actual)
                        .hasValueSatisfying(summary ->
                                assertThat(summary.getStatus())
                                        .isEqualTo(OrderStatus.CONFIRMED)));
    }
}
```

Both tests use independent fixtures and each invokes the command only once. If you want to verify both the event and the state in the same test, use the chaining capabilities documented for your exact version; never invoke the command a second time just for a second assertion, as repeating the command can produce duplicate side effects or events.

## 7. Testing listeners that run after commit

`@ApplicationModuleListener` is designed for asynchronous inter-module communication and runs in the post-commit transaction phase. State expectation tests should let the source transaction actually commit before waiting on projection state.

A common mistake is annotating the test method with `@Transactional`. Spring Test normally rolls back the test transaction when it finishes; an `AFTER_COMMIT` listener will not run as expected. Let the use case open and commit its own transaction, or control transactions explicitly using `TransactionTemplate`/`TestTransaction` when testing commit and rollback.

Example testing rollback:

```java
@SpringBootTest
class OrderRollbackScenarioTests {

    @Autowired PlatformTransactionManager transactionManager;
    @Autowired ApplicationEventPublisher events;
    @Autowired OrderSummaryRepository summaries;

    @Test
    void doesNotProjectAnEventFromRolledBackTransaction() {
        UUID orderId = UUID.randomUUID();
        TransactionTemplate transaction =
                new TransactionTemplate(transactionManager);

        transaction.executeWithoutResult(status -> {
            events.publishEvent(new OrderConfirmed(
                    UUID.randomUUID(), orderId, 1L,
                    new BigDecimal("125.00"), Instant.now()
            ));
            status.setRollbackOnly();
        });

        assertThat(summaries.findById(orderId)).isEmpty();
    }
}
```

This test confirms that an after-commit listener does not create a projection from a rolled-back transaction. It does not claim `publishEvent` was never called; the event may have been published inside the application context while the transaction-bound listener did not run after rollback.

## 8. Slow or missing state changes

If a state expectation times out, investigate across these exact checkpoints:

1. Was the use case triggered and did it complete?
2. Did the publisher emit the right event type and payload?
3. Did the source transaction commit?
4. Is the listener registered and did it receive the event?
5. Did the listener throw an exception or roll back its own transaction?
6. Is the repository queried by the supplier pointing to the right database and aggregate?
7. Is a cache, test transaction, or stale persistence context returning outdated reads?
8. Is the publication still incomplete in the Event Publication Registry?

A timeout signals that the expected condition was not observed within the allowed window. Do not increase the timeout indefinitely just to make the test pass. First determine whether the listener is slowed down by the executor, locks, database, or a dependency.

## 9. Avoiding false positives when waiting for state

A state expectation might succeed because another flow updated the same record. To prove that the event under test caused the change, isolate data and verify linking markers:

- Use a fresh aggregate ID for each test.
- Record the source event ID or source version in the projection if the model allows.
- Verify that the version incremented from its initial value.
- Pair event arrival with state assertions when the publisher also needs verification.
- Do not run parallel tests against the same fixture or business key.
- Clean up data between tests and do not depend on execution order.

If a projection is updated by multiple event types, assertions must verify that the expected event/command produced the right transition. Seeing `CONFIRMED` alone does not prove `OrderConfirmed` was published if the status can also be updated through another path.

## 10. Testing complex and multi-step state

A single event can update multiple fields or trigger multiple listeners. Instead of waiting on a single boolean, build a snapshot capturing the key parts of state:

```java
public record OrderWorkflowSnapshot(
        OrderStatus orderStatus,
        ReservationStatus reservationStatus,
        InvoiceStatus invoiceStatus,
        long orderVersion
) {}
```

A query service can return this snapshot, and Scenario then waits until all conditions hold:

```java
scenario.stimulate(() -> confirmOrder.confirm(orderId))
        .andWaitForStateChange(() -> workflowQueries.findSnapshot(orderId))
        .andExpect(actual -> {
            OrderWorkflowSnapshot state = actual.orElseThrow();
            assertThat(state.orderStatus()).isEqualTo(OrderStatus.CONFIRMED);
            assertThat(state.reservationStatus())
                    .isEqualTo(ReservationStatus.RESERVED);
            assertThat(state.invoiceStatus()).isEqualTo(InvoiceStatus.CREATED);
        });
```

Only use a composite snapshot when those states genuinely fall within the test's scope and can be queried safely. If Inventory and Billing are independent modules with different processing times, the test needs appropriate wait limits and partial-completion handling. Do not assume all listeners run in a fixed order unless the application is explicitly designed to guarantee that.

## 11. Testing negative state and unexpected events

Some tests must confirm that state remains unchanged when no event is published, a command is invalid, or a transaction rolls back. For negative conditions, clearly define the observation window. Reading state immediately after a command does not prove an asynchronous listener will not run later.

Appropriate ways to test:

- For synchronous validation branches: verify the command throws an error and no event is recorded within the test scope.
- For transaction rollbacks: control rollback explicitly and confirm after-commit listeners create no side effects.
- For unexpected asynchronous events: check publisher/recorded events and state after a supported bounded wait mechanism, rather than inferring from an immediate single read.
- For final state: verify values were not altered outside business policy while isolating fixtures from updates by other tests.

Do not use an "immediate no state change" assertion to claim a listener will never run. Asynchronous testing requires a meaningful observation window and a clearly defined completion condition.

## 12. Choosing the return type from Supplier

The simpler and more stable the supplier is, the easier the test is to understand:

| Return type | When appropriate | Notes |
| --- | --- | --- |
| `Optional<DTO>` | Waiting for a projection to be created. | Initially `empty`, then `present`. |
| Status enum | Waiting for a transition like `PENDING` to `CONFIRMED`. | Initial value must differ from target state. |
| Immutable record | Waiting for multiple fields to change together. | Create a fresh snapshot on each read. |
| Version number | Waiting for a projection to catch up with source version. | Assertion should verify the minimum expected version. |
| Boolean | Only when the condition has a simple meaning. | Easily loses context about initial state and cause. |

Do not return streams, mutable entities, or objects whose `equals` does not reflect the business fields under verification. If the supplier throws an exception when a record does not yet exist, return `Optional.empty()` instead of treating "data not yet present" as a test error.

## 13. Timeouts, stability, and test performance

Wait durations should be long enough for the test environment yet short enough to expose real bugs. Pick timeouts based on the event path, listener count, transactions, and CI environment. Do not set timeouts so low that tests flake; do not set them so high that hung listeners are masked.

Principles:

- Use finite, consistent timeouts.
- Avoid fixed `Thread.sleep()`; it does not verify conditions and slows down tests.
- Keep the supplier lightweight, querying only necessary data.
- Do not call unrelated external services inside the supplier.
- Use isolated fixtures and clean up data after tests.
- On timeout, log the aggregate ID, event ID, and observed state for investigation.
- Ensure executors/listeners shut down properly when the test context closes.

Scenario waiting on a state change may invoke the supplier repeatedly during the wait window. Therefore, the supplier must be safe for repeated invocation and free of side effects. Never use the supplier to mutate data or publish events.

## 14. Event Publication Registry and state expectation

The Event Publication Registry tracks publications to transactional listeners and their completion status. If a listener fails, a publication may remain incomplete and be picked up for recovery according to configuration and the Spring Modulith version.

State expectations verify business/read model outcomes; the registry verifies publication delivery status. The two layers complement each other:

- A passing state expectation indicates the read data has reached the expected state.
- A completed publication indicates the corresponding listener was recorded as completed in the registry.
- An incomplete publication helps diagnose failed or interrupted listeners.

Do not query internal registry tables directly just to make a test pass. Use the public API of `EventPublicationRegistry` and supported Scenario APIs. If state changed while the publication remains incomplete, examine transaction commits, errors while updating the registry, or whether a listener committed side effects before the process stopped.

## 15. Common pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Waiting only for event arrival | Test passes even if listener failed to update data. | Wait for state change and assert final state. |
| Fixture already in target state | Fails to prove a transition occurred. | Establish an initial state different from the expected state. |
| Supplier returns mutable entity from stale persistence context | Updates from another transaction are not observed. | Issue a fresh query and return an immutable snapshot. |
| Using `Thread.sleep()` | Flaky and slow tests. | Use the Scenario API with a finite timeout. |
| Test transaction always rolls back | `AFTER_COMMIT` listeners do not run. | Let the use case commit or manage transactions explicitly. |
| Calling command twice to await state | May create duplicate side effects or events. | Trigger once and wait for that invocation's outcome. |
| Asserting only that record exists | Does not confirm business data is correct. | Assert status, version, and key fields. |
| Sharing fixtures across parallel tests | State changes from another test cause false positives. | Use dedicated IDs and isolate data. |

## 16. Checklist for `Expect state`

- [ ] Identify the observable state and the query service that owns it.
- [ ] Fixture has a clear initial state distinct from the target state.
- [ ] Use `@ApplicationModuleTest` and inject `Scenario` for the appropriate module flow.
- [ ] Trigger the use case exactly once with `stimulate(…)` or publish an intentional event.
- [ ] Use `andWaitForStateChange(…)` with a read-only supplier returning a stable snapshot.
- [ ] Use `andExpect(…)` to verify concrete business state.
- [ ] Configure a finite timeout using your Spring Modulith version's API.
- [ ] Do not use `Thread.sleep()` or suppliers with side effects.
- [ ] Ensure the source transaction commits when testing after-commit listeners.
- [ ] Distinguish event arrival, listener completion, and state change.
- [ ] Prevent false positives with isolated fixtures, event IDs, and versions where needed.
- [ ] Check the Event Publication Registry separately when verifying publication recovery.

`Expect state` focuses testing on the outcome actually observed by other modules or users after an event is processed. In Spring Modulith, `Scenario` triggers the action, `andWaitForStateChange(…)` waits for the read model to change, and `andExpect(…)` verifies the final state. With clear initial fixture state, fresh supplier reads, finite timeouts, and properly configured after-commit transactions, tests can verify asynchronous event flows without relying on sleeps or arbitrary timing.
