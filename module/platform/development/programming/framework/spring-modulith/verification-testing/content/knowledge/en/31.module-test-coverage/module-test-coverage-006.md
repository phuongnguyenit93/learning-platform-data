# State and Business-Path Coverage

In the **Module Coverage** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**, *state coverage* and *business-path coverage* answer a deeper question than how many lines ran: **which exact states, transitions, and business outcomes did the application pass through?** For a Spring Modulith application, we must trace behavior inside each application module, cross-module interactions via APIs/events, state persisted in the database, and transaction consistency. Boundary verification via `ApplicationModules` and CI quality gates remain essential; this lesson focuses on **selecting, implementing, and measuring business scenarios**.

Throughout the lesson we use an **orders** module processing orders and interacting with **inventory**; examples assume Java 17+, Spring Boot 3, Spring Modulith, and JUnit Jupiter. Rules such as “confirmed orders cannot be cancelled” are contracts **of the example only** and must be replaced by real contracts when applied.

## 1. Distinguishing State, Transition, and Business-Path Coverage

These three levels are measured against an agreed-upon business model, never inferred directly from line coverage ratios:

| Type | Target to Verify | Example with `orders` | Blind Spot |
| --- | --- | --- | --- |
| **State coverage** | Which valid states were reached and verified | `CREATED`, `RESERVED`, `CONFIRMED`, `CANCELLED`, `REJECTED` | State observed, yet no certainty how it was reached |
| **Transition coverage** | Which valid edges and forbidden transitions are tested | `RESERVED → CANCELLED` | Edge tested, yet command sequence and side effects untested |
| **Business-path coverage** | Step sequences from creation to outcome, including guards and consequences | Create → reserve → confirm; reserve → cancel → release stock | Final state matches, yet events, money, or stock are wrong |

A test traversing `CREATED → RESERVED → CONFIRMED` does not verify **cancellation after reservation**. A test initializing an object directly in `CANCELLED` does not prove transitioning from `CREATED` or `RESERVED` into that state is valid. Moreover, with retries, loops, and repeated operations, total path counts can explode or become infinite; never claim “100% of all paths.” Instead, **define a mandatory set of business journeys and an approved denominator**.

## 2. Lock Down the State Model, Invariants, and Terminal States

| State | Meaning | Invariant to Uphold |
| --- | --- | --- |
| `CREATED` | Order created, stock not yet reserved | Not yet confirmed for fulfillment |
| `RESERVED` | Stock reservation succeeded | Active reservation exists |
| `CONFIRMED` | Order finalized | Rejects cancel commands in the sample workflow |
| `CANCELLED` | Order validly cancelled | If stock was reserved, release was requested exactly once |
| `REJECTED` | Order ineligible | Never transitions to confirmed |

In this model, `CONFIRMED`, `CANCELLED`, and `REJECTED` are terminal states:

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> RESERVED: RESERVE
    CREATED --> CANCELLED: CANCEL
    CREATED --> REJECTED: REJECT
    RESERVED --> CONFIRMED: CONFIRM
    RESERVED --> CANCELLED: CANCEL
    CONFIRMED --> [*]
    CANCELLED --> [*]
    REJECTED --> [*]
~~~

**Invariants** must be checked at observable boundaries: for `RESERVED`, verify the reservation in `inventory`; for `CANCELLED`, verify the reservation is released if one existed; for `CONFIRMED`, verify preconditions. Comparing a status enum alone is insufficient if side effects mismatch.

## 3. Build the State-Transition Matrix Before Writing Code

Instead of writing tests around branches already present in the implementation, take the business contract as input. Given four commands `RESERVE`, `CONFIRM`, `CANCEL`, `REJECT`:

| Current State | `RESERVE` | `CONFIRM` | `CANCEL` | `REJECT` |
| --- | --- | --- | --- | --- |
| `CREATED` | `RESERVED` | **Forbidden** | `CANCELLED` | `REJECTED` |
| `RESERVED` | **Forbidden** | `CONFIRMED` | `CANCELLED` | **Forbidden** |
| `CONFIRMED` | **Forbidden** | **Forbidden** | **Forbidden** | **Forbidden** |
| `CANCELLED` | **Forbidden** | **Forbidden** | **Forbidden** | **Forbidden** |
| `REJECTED` | **Forbidden** | **Forbidden** | **Forbidden** | **Forbidden** |

This matrix yields **5 reachable states** from `CREATED`, **5 valid edges**, and **15 forbidden state–command pairs** out of `5 × 4 = 20` total pairs. These are automatically checkable denominators. A business path is more than a single edge: it requires a scenario list approved by the product owner/BA.

Distinguish **forbidden by ordering** (e.g., `CONFIRM` before reserving stock) from **ineligible** (out of stock, so it must `REJECT`). The state machine blocks the first category; guards/policies select the business branch in the second category.

## 4. Extract Pure Java Transition Rules

A DB-independent state machine lets JUnit exhaustively test every state–command pair quickly:

~~~java
// src/main/java/com/example/shop/orders/OrderWorkflow.java
package com.example.shop.orders;

import java.util.Objects;

public final class OrderWorkflow {

    public enum Status {
        CREATED, RESERVED, CONFIRMED, CANCELLED, REJECTED
    }

    public enum Command {
        RESERVE, CONFIRM, CANCEL, REJECT
    }

    private OrderWorkflow() {
    }

    public static Status next(Status current, Command command) {
        Objects.requireNonNull(current, "current");
        Objects.requireNonNull(command, "command");

        return switch (current) {
            case CREATED -> switch (command) {
                case RESERVE -> Status.RESERVED;
                case CANCEL -> Status.CANCELLED;
                case REJECT -> Status.REJECTED;
                default -> invalid(current, command);
            };
            case RESERVED -> switch (command) {
                case CONFIRM -> Status.CONFIRMED;
                case CANCEL -> Status.CANCELLED;
                default -> invalid(current, command);
            };
            case CONFIRMED, CANCELLED, REJECTED -> invalid(current, command);
        };
    }

    private static Status invalid(Status current, Command command) {
        throw new IllegalStateException(
                "Cannot " + command + " from " + current);
    }
}
~~~

**Design note:** `next(...)` accepts all inputs needed to decide the next state; it does not emit events, write to the DB, or call beans in other modules. Those responsibilities belong to the application service. Disallowing nulls is an explicit contract and is tested directly. When `orders` needs to check stock, it calls the **exposed** API of `inventory` via a service/policy; the architecture test `ApplicationModules.of(...).verify()` must still run independently to detect coupling through internal packages.

## 5. Use JUnit 5 to Cover All 5 Legal Edges and 15 Forbidden Pairs

Each data case must assert the **exact target outcome**, and every forbidden edge must be rejected. The expected list in the test acts as an independent contract for reviewers to compare against the matrix:

~~~java
// src/test/java/com/example/shop/orders/OrderWorkflowTests.java
package com.example.shop.orders;

import static com.example.shop.orders.OrderWorkflow.Command.*;
import static com.example.shop.orders.OrderWorkflow.Status.*;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.params.provider.Arguments.arguments;

import java.util.Arrays;
import java.util.Set;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import com.example.shop.orders.OrderWorkflow.Command;
import com.example.shop.orders.OrderWorkflow.Status;

class OrderWorkflowTests {

    @ParameterizedTest(name = "{0} + {1} -> {2}")
    @MethodSource("allowedEdges")
    void acceptsEachAllowedEdge(
            Status current, Command command, Status expected) {
        assertEquals(expected, OrderWorkflow.next(current, command));
    }

    static Stream<Arguments> allowedEdges() {
        return Stream.of(
                arguments(CREATED, RESERVE, RESERVED),
                arguments(CREATED, CANCEL, CANCELLED),
                arguments(CREATED, REJECT, REJECTED),
                arguments(RESERVED, CONFIRM, CONFIRMED),
                arguments(RESERVED, CANCEL, CANCELLED));
    }

    @ParameterizedTest(name = "{0} + {1} is forbidden")
    @MethodSource("forbiddenPairs")
    void rejectsForbiddenPair(Status current, Command command) {
        assertThrows(IllegalStateException.class,
                () -> OrderWorkflow.next(current, command));
    }

    static Stream<Arguments> forbiddenPairs() {
        Set<String> allowed = Set.of(
                "CREATED:RESERVE",
                "CREATED:CANCEL",
                "CREATED:REJECT",
                "RESERVED:CONFIRM",
                "RESERVED:CANCEL");
        return Arrays.stream(Status.values())
                .flatMap(current -> Arrays.stream(Command.values())
                        .filter(command -> !allowed.contains(
                                current.name() + ":" + command.name()))
                        .map(command -> arguments(current, command)));
    }

    @Test
    void rejectsNullInput() {
        assertThrows(NullPointerException.class,
                () -> OrderWorkflow.next(null, RESERVE));
        assertThrows(NullPointerException.class,
                () -> OrderWorkflow.next(CREATED, null));
    }
}
~~~

The suite generates **5 legal cases**, **15 forbidden cases**, and **2 null cases**. When adding an enum value, the forbidden-pair check expands automatically, whereas adding a valid edge requires updating both `allowedEdges()` and the `allowed` set. If forgotten, the test intentionally fails to force reviewing the change. At the module layer, forbidden cases must also prove **no DB writes and no events emitted**.

## 6. Test Business Paths with Checkpoints at Every Step

Checking individual matrix edges does not prove command ordering, intermediate invariants, or final outcomes:

| Code | Scenario | State Sequence | Side Effects in Integration Tests |
| --- | --- | --- | --- |
| `P1` | Successful order | `CREATED → RESERVED → CONFIRMED` | Stock reserved and confirmed once |
| `P2` | Cancel before reservation | `CREATED → CANCELLED` | No stock reserved |
| `P3` | Cancel after reservation | `CREATED → RESERVED → CANCELLED` | Reservation released |
| `P4` | Rejected | `CREATED → REJECTED` | Order not confirmed |
| `P5` | Premature confirmation | `CREATED → CONFIRM` blocked | State unchanged, no event emitted |
| `P6` | Duplicate confirmation callback | Receiving `CONFIRM` again after `CONFIRMED` | Blocked or idempotent per contract, no double side effect |

JUnit parameterized test for **four valid journeys** with assertions after every step:

~~~java
// src/test/java/com/example/shop/orders/OrderJourneyTests.java
package com.example.shop.orders;

import static com.example.shop.orders.OrderWorkflow.Command.*;
import static com.example.shop.orders.OrderWorkflow.Status.*;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.params.provider.Arguments.arguments;

import java.util.ArrayList;
import java.util.List;
import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import com.example.shop.orders.OrderWorkflow.Command;
import com.example.shop.orders.OrderWorkflow.Status;

class OrderJourneyTests {

    @ParameterizedTest(name = "{0}")
    @MethodSource("journeys")
    void observesEachCheckpoint(
            String name, List<Command> commands, List<Status> expected) {
        Status current = CREATED;
        List<Status> observed = new ArrayList<>();
        observed.add(current);

        for (Command command : commands) {
            current = OrderWorkflow.next(current, command);
            observed.add(current);
        }

        assertEquals(expected, observed);
    }

    static Stream<Arguments> journeys() {
        return Stream.of(
                arguments("P1 confirm",
                        List.of(RESERVE, CONFIRM),
                        List.of(CREATED, RESERVED, CONFIRMED)),
                arguments("P2 cancel early",
                        List.of(CANCEL),
                        List.of(CREATED, CANCELLED)),
                arguments("P3 cancel reserved",
                        List.of(RESERVE, CANCEL),
                        List.of(CREATED, RESERVED, CANCELLED)),
                arguments("P4 reject",
                        List.of(REJECT),
                        List.of(CREATED, REJECTED)));
    }
}
~~~

`P5` and `P6` require rejection or idempotency tests matching the contract, **asserting state and side effects after failure**. Pure Java journey tests only prove the state sequence. Module/integration tests must repeat critical checkpoints over persisted data, events, and changes in the `inventory` module.

## 7. Guard Coverage: Condition Combinations, Boundaries, and Dependency Failures

Not every valid edge should fire for all inputs. For instance, stock reservation happens only when stock is available **and** payment is approved. Extract guards into independently testable policies:

~~~java
// src/main/java/com/example/shop/orders/ReservationPolicy.java
package com.example.shop.orders;

import com.example.shop.orders.OrderWorkflow.Command;

public final class ReservationPolicy {

    private ReservationPolicy() {
    }

    public static Command choose(
            boolean stockAvailable, boolean paymentApproved) {
        return stockAvailable && paymentApproved
                ? Command.RESERVE
                : Command.REJECT;
    }
}
~~~

~~~java
// src/test/java/com/example/shop/orders/ReservationPolicyTests.java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import com.example.shop.orders.OrderWorkflow.Command;

class ReservationPolicyTests {

    @ParameterizedTest
    @CsvSource({
            "true,  true,  RESERVE",
            "true,  false, REJECT",
            "false, true,  REJECT",
            "false, false, REJECT"
    })
    void handlesInputCombinations(
            boolean inStock, boolean paymentApproved, Command expected) {
        assertEquals(expected,
                ReservationPolicy.choose(inStock, paymentApproved));
    }
}
~~~

Pairs `true/true` vs. `false/true`, and `true/true` vs. `true/false` also demonstrate that each condition independently affects the decision (*MC/DC* for the sample expression). In real flows, the “in stock” boolean typically comes from `inventory`; test boundaries such as `availableQuantity == requestedQuantity`, short by one unit, timeouts, system errors, and retries. Achieving both true/false outcomes for `A && B` does not guarantee combinations `A=false, B=true` and `A=true, B=false` were covered.

## 8. Covering Events and Paths Across Module Boundaries

`orders` can publish events on state transitions so `inventory` or other modules react. To measure a cross-module path, verify **the exact event payload, emit count, shared correlation ID, and consumer effect**. The example below illustrates **publication** inside a Spring test context:

~~~java
// src/main/java/com/example/shop/orders/OrderStateChanged.java
package com.example.shop.orders;

import java.util.UUID;
import com.example.shop.orders.OrderWorkflow.Status;

public record OrderStateChanged(
        UUID orderId, Status from, Status to) {
}
~~~

~~~java
// src/main/java/com/example/shop/orders/OrderTransitionService.java
package com.example.shop.orders;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import com.example.shop.orders.OrderWorkflow.Command;
import com.example.shop.orders.OrderWorkflow.Status;

@Service
public class OrderTransitionService {

    private final ApplicationEventPublisher publisher;

    public OrderTransitionService(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    public Status apply(UUID id, Status current, Command command) {
        Status next = OrderWorkflow.next(current, command);
        publisher.publishEvent(new OrderStateChanged(id, current, next));
        return next;
    }
}
~~~

~~~java
// src/test/java/com/example/shop/orders/OrderTransitionModuleTests.java
package com.example.shop.orders;

import static com.example.shop.orders.OrderWorkflow.Command.*;
import static com.example.shop.orders.OrderWorkflow.Status.*;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.event.ApplicationEvents;
import org.springframework.test.context.event.RecordApplicationEvents;

@ApplicationModuleTest
@RecordApplicationEvents
class OrderTransitionModuleTests {

    @Autowired
    OrderTransitionService transitions;

    @Autowired
    ApplicationEvents recordedEvents;

    @Test
    void publishesOneEventForValidEdge() {
        UUID id = UUID.randomUUID();

        assertEquals(RESERVED, transitions.apply(id, CREATED, RESERVE));

        var matching = recordedEvents.stream(OrderStateChanged.class)
                .filter(event -> event.orderId().equals(id))
                .toList();
        assertEquals(1, matching.size());
        assertEquals(CREATED, matching.get(0).from());
        assertEquals(RESERVED, matching.get(0).to());
    }

    @Test
    void publishesNothingForForbiddenEdge() {
        UUID id = UUID.randomUUID();

        assertThrows(IllegalStateException.class,
                () -> transitions.apply(id, CONFIRMED, CANCEL));

        assertEquals(0L, recordedEvents.stream(OrderStateChanged.class)
                .filter(event -> event.orderId().equals(id))
                .count());
    }
}
~~~

`@ApplicationModuleTest` resides in the **orders** package; `@RecordApplicationEvents` and `ApplicationEvents` belong to Spring Test. This test only proves the event **was published in the test context**. It does not guarantee `inventory` received and processed it successfully, that the transaction committed, or that a `@TransactionalEventListener(phase = AFTER_COMMIT)` listener ran. When testing cross-module paths, run integration tests with real transaction commits, tracing the same `orderId` from command → event → consumer → DB. For async listeners, use bounded condition waiting instead of assuming immediate callback execution.

## 9. Transactions, Databases, and State Contention

With JPA, state rules must hold **after flush/commit**, not only on in-memory entities. For example, an entity using optimistic locking to detect two concurrent transactions:

~~~java
// Entity snippet residing in the orders module
@Enumerated(EnumType.STRING)
@Column(nullable = false)
private OrderWorkflow.Status status = OrderWorkflow.Status.CREATED;

@Version
private long version;

public void apply(OrderWorkflow.Command command) {
    status = OrderWorkflow.next(status, command);
}
~~~

The integration test matrix should include:

1. **Success:** create an order, execute `RESERVE`, flush/commit, reload in a fresh persistence context; assert `RESERVED` and existing reservation.
2. **Invalid command:** attempt `CONFIRM` while `CREATED`; assert exception, rollback, and reloaded state remains `CREATED`; no success event emitted.
3. **Cancel after reservation:** after committing `CANCEL`, state is `CANCELLED`, reservation is released; if a consumer handles it via event, verify consumer outcome.
4. **Contention:** two independent transactions read the same version and both update; one commits validly, while the other detects a conflict or retries per contract. With JPA, conflicts surface on flush/commit and are translated by Spring to `ObjectOptimisticLockingFailureException`.
5. **Retries/duplicate callbacks:** do not double-reserve stock, double-charge, or duplicate events; use idempotency keys and unique constraints where needed.

Two sequential calls inside one transaction are **not** a concurrency test; create two independent transactions and synchronize their read/write points. Nor does `@Version` guarantee *exactly-once* semantics for a message broker. When using `AFTER_COMMIT` event handlers, auto-rolling-back tests cannot observe post-commit behavior: establish clear transaction boundaries and a DB environment close enough to production to test constraints, isolation, and migrations.

## 10. Reporting State/Path Coverage and Designing the CI Quality Gate

Maintain a **test–requirement matrix** to avoid counting redundant tests while overlooking a critical path:

| Metric | Denominator in Sample Model | Evidence |
| --- | --- | --- |
| State coverage | 5 reachable states | Journey checkpoints, DB state |
| Legal transition coverage | 5 valid edges | `allowedEdges()`, module tests |
| Forbidden transition coverage | 15 forbidden pairs | `forbiddenPairs()` |
| Required path coverage | 6 approved paths `P1–P6` | JUnit scenarios and side-effect tests |
| Side-effect coverage | Consequences listed in acceptance criteria | DB, inventory, events, transactions |

The path denominator is **not** the combinatorial number of all graph walks; it is the business-approved list updated on every contract change. For example, unit tests can pass 5/5 edges and 15/15 forbidden pairs while missing a test verifying `inventory` releases stock after cancellation. Never sum these metrics into a single “quality score.”

In CI, maintain separate gates: **JUnit contract** verifying legal/forbidden matrices; **journey tests** verifying `P1–P6` and side effects; **ApplicationModules verification** catching dependency violations; **JaCoCo** flagging under-tested code areas; and **integration tests** confirming post-commit events and database state. You can run:

~~~yaml
- name: Verify module boundaries, journeys and code coverage
  run: ./gradlew check jacocoTestReport
~~~

This command covers only tests/tasks **bound to `check`**. If the team has a dedicated task like `integrationTest`, add that task to the pipeline and aggregate relevant coverage; running only unit tests leaves cross-module paths unproven. Explicitly flag **untested** paths in the report rather than dropping them from the denominator to make ratios look prettier.

## 11. Acceptance Checklist and Hands-On Exercise

- [ ] List of states, terminal states, commands, and invariants reviewed against business requirements.
- [ ] Legal/forbidden matrix published; handling of duplicate commands explicitly decided.
- [ ] JUnit asserts **target** state, exceptions on forbidden edges, and absence of unintended side effects.
- [ ] Checkpoints exist for success, early cancel, cancel after reservation, rejection, and failure paths.
- [ ] Guards tested with condition combinations, boundary values, and dependency API errors.
- [ ] Events include `orderId`, verified for payload/emit count; consumer and commit tests added when needed.
- [ ] DB tests verify flush/commit/rollback, contention, and idempotency at transaction boundaries.
- [ ] State, transition, and path denominators are reviewable artifacts; JaCoCo does not replace them.
- [ ] `ApplicationModules.verify()` and module/integration tests run in the CI quality gate.
- [ ] Reports pinpoint which paths remain untested or are failing alongside linked requirements.

**Exercise:** extend the workflow to allow `RESERVED → REJECTED` when payment is revoked. Before editing code, update the diagram, matrix, and denominators; write the new legal-edge test and remove the pair from forbidden pairs; add path `CREATED → RESERVED → REJECTED` and a test verifying reservation release after commit. Deliberately inject a “publish event twice” bug to prove side-effect tests catch it even when the final state looks correct.

**Completion criteria:** determine coverage denominators from the state-machine contract, write JUnit parameterized tests for transitions, assert journey checkpoints, and separate domain evidence from event/DB/transaction evidence across Spring Modulith module boundaries.
