# Creating an `@ApplicationModuleTest` for a Business Module

In the **Store Modular Monolith** project, the `returns` module handles return requests. Business rules state: customers may request a return **within 30 days of delivery**, with day 30 still valid; each order may have only one recorded return request; upon acceptance, the module publishes `ReturnAccepted` so other modules can react later.

How do you prove these three rules **without booting the entire application, database, HTTP layer, and email module**? This is a hands-on exercise to build an **`@ApplicationModuleTest` for the business module itself**. The test must instantiate real beans belonging to `returns`, send a stimulus with isolated data, verify **outcome — state — event**, and **intentionally FAIL** when a developer breaks a rule.

This lesson belongs to the **Practice Project** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. We practice on a clear module, from package layout to Java/JUnit, `@RecordApplicationEvents`, `Scenario`, negative probes, and CI. `ApplicationModules.verify()` is kept as a complementary architecture gate, never confused with evidence that return business logic runs properly.

> **Target deliverable:** a `ReturnsModuleTest` using `@ApplicationModuleTest(mode = STANDALONE)` with assertions protecting the 30-day boundary, preventing duplicate processing, publishing no events on failure, and verifying the `ReturnAccepted` payload. Module tests must not depend on log details or test-method execution order.

## 1. Locking Down Scope and Acceptance Criteria

We need to test the **behavior of one application module**, not the entire fulfillment chain. Write invariants specific enough to be falsifiable:

| Code | Invariant | Expected JUnit Evidence |
| --- | --- | --- |
| **R1** | An order delivered **exactly 30 days ago** is still accepted | `ACCEPTED` result and a return ID |
| **R2** | An order delivered 31 days ago is rejected | `OUT_OF_WINDOW`, no state written, no `ReturnAccepted` published |
| **R3** | One order has at most one return ID in the ledger | Second attempt returns `ALREADY_REQUESTED`, original ID unchanged |
| **R4** | Only the first acceptance publishes one `ReturnAccepted` | `ApplicationEvents` filtered by `correlationId` with cardinality assertion |
| **R5** | Event carries exact `returnId`, `orderId`, `correlationId`, and days | Assertions on payload, not log lines |
| **R6** | Invalid input is rejected before modifying state | `IllegalArgumentException`, no event |
| **R7** | Spring instantiates and injects internal business beans | `@ApplicationModuleTest` bootstrap + `@Autowired` via API |
| **R8** | Another module cannot import `returns.internal` code | `ApplicationModules.verify()` in a **separate** architecture test |

**Model limitations:** `daysSinceDelivery` is passed by the caller for testing practice. A production application must compute it from a **trusted** delivery timestamp (typically from the database and a controlled `Clock`) rather than trusting a client-supplied day count. Return storage in this lesson is only an in-JVM `ConcurrentHashMap`: it **does not prove commit, durability across restarts, or multi-instance concurrency**. Those belong to DB/integration tests as the project expands.

### Choosing the Right Tool for Each Claim

- `@ApplicationModuleTest`: proves **business behavior and wiring within `returns`**.
- `@RecordApplicationEvents` / `ApplicationEvents`: proves events **were published in the test context** and counts them within test scope.
- `Scenario`: expresses **stimulus → matching event arrives**.
- `ApplicationModules.verify()`: proves **static dependencies obey module architecture**, not that the service executes properly.
- `@SpringBootTest` + DB: needed only when acceptance criteria shift to **multiple modules, after-commit transactions, persistent data, or consumer side effects**.

## 2. Structuring the Module So Spring Modulith Recognizes It Correctly

The application class sits in `com.example.store`. The `returns` module is a direct subpackage; implementations live in subpackage `returns.internal`; events are placed in `returns.events`. Do not put the test in the root package out of habit if the target is the `returns` module.

```text
src/main/java/com/example/store/
├── StoreApplication.java
└── returns/                              ← application module returns
    ├── ReturnService.java               ← business API called from outside
    ├── ReturnResult.java
    ├── ReturnStatus.java
    ├── ReturnQueries.java               ← state-reading API
    ├── events/
    │   ├── package-info.java           ← exposed event contract as needed
    │   └── ReturnAccepted.java
    └── internal/
        └── ReturnLedger.java            ← mutable state, not public module API

src/test/java/com/example/store/
├── ModulithArchitectureTest.java
└── returns/
    └── ReturnsModuleTest.java
```

Root class:

```java
// src/main/java/com/example/store/StoreApplication.java
package com.example.store;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class StoreApplication {

    public static void main(String[] args) {
        SpringApplication.run(StoreApplication.class, args);
    }
}
```

With Spring Modulith's default module detection, `returns` is discovered from the package under `StoreApplication`. If a repository uses **custom module detection**, inspect the actual discovered model; do not infer module scope merely because a directory was created.

### Minimal Dependencies for the Example

The `build.gradle` snippet below assumes the project already configures the Spring Boot plugin, Java, and **compatible BOM/version management**; it is not a complete build file:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter'
    implementation 'org.springframework.modulith:spring-modulith-starter-core'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

The project uses Java 17+ (records and Java syntax in the lesson), JUnit Jupiter, AssertJ, and the Spring Modulith test starter. You do **not** need a database, broker, Testcontainers, or a web server for a `STANDALONE` test of this module. If a project has auto-configurations requiring other infrastructure, create a test profile or choose an appropriate module context rather than falling back to a full-app `@SpringBootTest` to paper over an unanalyzed scoping issue.

## 3. Defining the Business Contract That Tests Will Protect

### 3.1. Return Statuses with Clear Semantics

```java
// returns/ReturnStatus.java
package com.example.store.returns;

public enum ReturnStatus {
    ACCEPTED,
    OUT_OF_WINDOW,
    ALREADY_REQUESTED
}
```

```java
// returns/ReturnResult.java
package com.example.store.returns;

import java.util.Objects;
import java.util.Optional;
import java.util.UUID;

public record ReturnResult(
        UUID orderId,
        ReturnStatus status,
        Optional<UUID> returnId
) {
    public ReturnResult {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(status, "status");
        Objects.requireNonNull(returnId, "returnId");

        if ((status == ReturnStatus.ACCEPTED)
                != returnId.isPresent()) {
            throw new IllegalArgumentException(
                    "Only accepted returns carry a new returnId"
            );
        }
    }
}
```

Chosen convention: `ACCEPTED` carries a new `returnId`; `OUT_OF_WINDOW` and `ALREADY_REQUESTED` return `Optional.empty()`. An order's existing return ID remains readable through `ReturnQueries`. This is a **consistent** illustrative contract, not a mandatory API standard.

### 3.2. State-Reading API for Tests Without Leaking Implementation

```java
// returns/ReturnQueries.java
package com.example.store.returns;

import java.util.Optional;
import java.util.UUID;

public interface ReturnQueries {

    Optional<UUID> findReturnId(UUID orderId);
}
```

Why create `ReturnQueries` when the test could inject `ReturnLedger` directly? Because tests should observe **business state through the module API**, instead of exposing internal maps to tests or inspecting storage structures directly. When replacing the ledger with JPA, most assertions can remain intact.

### 3.3. The Module's Event Contract

File `returns/events/package-info.java`:

```java
/**
 * Event contract of the returns module for permitted consumer modules.
 * Implementation and storage of returns are not part of this contract.
 */
@org.springframework.modulith.NamedInterface("events")
package com.example.store.returns.events;
```

Event type:

```java
// returns/events/ReturnAccepted.java
package com.example.store.returns.events;

import java.util.Objects;
import java.util.UUID;

public record ReturnAccepted(
        UUID returnId,
        UUID orderId,
        UUID correlationId,
        int daysSinceDelivery
) {
    public ReturnAccepted {
        Objects.requireNonNull(returnId, "returnId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(correlationId, "correlationId");

        if (daysSinceDelivery < 0 || daysSinceDelivery > 30) {
            throw new IllegalArgumentException(
                    "Accepted return must be within 30 days"
            );
        }
    }
}
```

`returnId` identifies the accepted return request; `orderId` identifies the order; `correlationId` ties the event to a **specific stimulus**. Never reuse a single UUID across all ID fields. Tests will filter events by a **test-generated** correlation ID to avoid false PASSes when multiple events of the same type exist.

**Note:** Declaring the named interface here supports extensibility if another module consumes events later. The `returns` test does not need to build another consumer just to verify **publishing `ReturnAccepted`**.

## 4. Implementing the Internal Collaborator and Real Use Case

### 4.1. Thread-Safe In-JVM Ledger

```java
// returns/internal/ReturnLedger.java
package com.example.store.returns.internal;

import com.example.store.returns.ReturnQueries;
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.springframework.stereotype.Component;

@Component
public class ReturnLedger implements ReturnQueries {

    private final ConcurrentMap<UUID, UUID> byOrderId =
            new ConcurrentHashMap<>();

    public Optional<UUID> createIfAbsent(UUID orderId) {
        UUID candidate = UUID.randomUUID();
        UUID existing = byOrderId.putIfAbsent(
                orderId, candidate
        );

        return existing == null
                ? Optional.of(candidate)
                : Optional.empty();
    }

    @Override
    public Optional<UUID> findReturnId(UUID orderId) {
        return Optional.ofNullable(byOrderId.get(orderId));
    }
}
```

With `putIfAbsent`, **only one thread within the same JVM** can record the first return ID per order ID. This is a useful simulation for testing duplicate requests; it is **not an exactly-once guarantee across multiple instances or durable across restarts**.

`ReturnLedger` is Java `public` because `ReturnService` in the `returns` package calls a method in `returns.internal`. It still belongs **inside the same application module**; external modules must not import it. To restrict Java visibility further, you could put an appropriate facade/package contract inside the internal package and expose the service at the root; in this lesson, Spring Modulith boundaries are the primary focus.

### 4.2. Service: Validation → Decision → State Write → Event Publish

```java
// returns/ReturnService.java
package com.example.store.returns;

import com.example.store.returns.events.ReturnAccepted;
import com.example.store.returns.internal.ReturnLedger;
import java.util.Objects;
import java.util.Optional;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class ReturnService {

    private final ReturnLedger ledger;
    private final ApplicationEventPublisher events;

    public ReturnService(
            ReturnLedger ledger,
            ApplicationEventPublisher events) {
        this.ledger = ledger;
        this.events = events;
    }

    public ReturnResult request(
            UUID orderId,
            int daysSinceDelivery,
            UUID correlationId) {

        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(
                correlationId, "correlationId");

        if (daysSinceDelivery < 0) {
            throw new IllegalArgumentException(
                    "Delivery age must not be negative"
            );
        }

        if (daysSinceDelivery > 30) {
            return new ReturnResult(
                    orderId,
                    ReturnStatus.OUT_OF_WINDOW,
                    Optional.empty()
            );
        }

        Optional<UUID> created =
                ledger.createIfAbsent(orderId);

        if (created.isEmpty()) {
            return new ReturnResult(
                    orderId,
                    ReturnStatus.ALREADY_REQUESTED,
                    Optional.empty()
            );
        }

        UUID returnId = created.orElseThrow();

        events.publishEvent(new ReturnAccepted(
                returnId,
                orderId,
                correlationId,
                daysSinceDelivery
        ));

        return new ReturnResult(
                orderId,
                ReturnStatus.ACCEPTED,
                Optional.of(returnId)
        );
    }
}
```

This is the **concrete business logic** `ReturnsModuleTest` must protect. A successful request writes one record to the ledger and publishes an event. A request past 30 days writes no record. An order that already has a return ID is rejected **without publishing a new acceptance event**.

One semantic choice worth calling out explicitly: the service checks **expiration before checking for an existing request**. Consequently, if an order was previously accepted and the caller retries after day 30, the result is `OUT_OF_WINDOW` rather than `ALREADY_REQUESTED`. Later tests deliberately use in-window days when checking duplicates so the two rules are not conflated. If the product prefers reporting "already requested" in all cases, update **the contract and then the tests** rather than changing it silently.

**Do not assume transactional events:** the baseline uses only an in-memory map and `ApplicationEventPublisher`; there is no `@Transactional` or database. When moving to production, ledger writes and event publication must have explicit consistency guarantees, likely requiring transactional event publication/backend support. A passing module test here does not prove event recovery after a JVM crash.

## 5. Writing `@ApplicationModuleTest(STANDALONE)` with Complete Assertions

Place the test in **the module's package**: `com.example.store.returns`. `@ApplicationModuleTest` bootstraps along module boundaries, letting you inject `ReturnService` and `ReturnQueries` from **real Spring beans of the `returns` module**.

```java
// src/test/java/com/example/store/returns/ReturnsModuleTest.java
package com.example.store.returns;

import com.example.store.returns.events.ReturnAccepted;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;
import org.springframework.test.context.event.ApplicationEvents;
import org.springframework.test.context.event.RecordApplicationEvents;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@ApplicationModuleTest(mode = BootstrapMode.STANDALONE)
@RecordApplicationEvents
class ReturnsModuleTest {

    @Autowired
    ReturnService returns;

    @Autowired
    ReturnQueries queries;

    @Autowired
    ApplicationEvents recordedEvents;

    @Test
    void dayThirtyIsAcceptedAndPublishesMatchingEvent() {
        UUID orderId = UUID.randomUUID();
        UUID correlationId = UUID.randomUUID();

        ReturnResult result = returns.request(
                orderId, 30, correlationId
        );

        assertThat(result.status())
                .isEqualTo(ReturnStatus.ACCEPTED);
        assertThat(result.orderId()).isEqualTo(orderId);
        assertThat(result.returnId()).isPresent();

        assertThat(queries.findReturnId(orderId))
                .isEqualTo(result.returnId());

        var matching = recordedEvents.stream(
                    ReturnAccepted.class)
                .filter(event ->
                        correlationId.equals(event.correlationId()))
                .toList();

        assertThat(matching).hasSize(1);

        ReturnAccepted event = matching.get(0);
        assertThat(event.returnId())
                .isEqualTo(result.returnId().orElseThrow());
        assertThat(event.orderId()).isEqualTo(orderId);
        assertThat(event.daysSinceDelivery()).isEqualTo(30);
    }

    @Test
    void dayThirtyOneIsRejectedWithoutStateOrEvent() {
        UUID orderId = UUID.randomUUID();
        UUID correlationId = UUID.randomUUID();

        ReturnResult result = returns.request(
                orderId, 31, correlationId
        );

        assertThat(result.status())
                .isEqualTo(ReturnStatus.OUT_OF_WINDOW);
        assertThat(result.returnId()).isEmpty();
        assertThat(queries.findReturnId(orderId)).isEmpty();
        assertThat(eventCountFor(correlationId)).isZero();
    }

    @Test
    void duplicateRequestKeepsTheOriginalReturnId() {
        UUID orderId = UUID.randomUUID();
        UUID firstCorrelation = UUID.randomUUID();
        UUID secondCorrelation = UUID.randomUUID();

        ReturnResult first = returns.request(
                orderId, 4, firstCorrelation);
        ReturnResult second = returns.request(
                orderId, 5, secondCorrelation);

        assertThat(first.status())
                .isEqualTo(ReturnStatus.ACCEPTED);
        assertThat(second.status())
                .isEqualTo(ReturnStatus.ALREADY_REQUESTED);
        assertThat(second.returnId()).isEmpty();
        assertThat(queries.findReturnId(orderId))
                .isEqualTo(first.returnId());

        assertThat(eventCountFor(firstCorrelation))
                .isEqualTo(1L);
        assertThat(eventCountFor(secondCorrelation))
                .isZero();
    }

    @Test
    void invalidInputDoesNotChangeStateOrPublish() {
        UUID orderId = UUID.randomUUID();
        UUID correlationId = UUID.randomUUID();

        assertThatThrownBy(() ->
                returns.request(orderId, -1, correlationId))
                .isInstanceOf(IllegalArgumentException.class);

        assertThatThrownBy(() ->
                returns.request(null, 1, correlationId))
                .isInstanceOf(NullPointerException.class);

        assertThatThrownBy(() ->
                returns.request(orderId, 1, null))
                .isInstanceOf(NullPointerException.class);

        assertThat(queries.findReturnId(orderId)).isEmpty();
        assertThat(eventCountFor(correlationId)).isZero();
    }

    @Test
    void dayZeroIsAValidBoundary() {
        UUID orderId = UUID.randomUUID();
        UUID correlationId = UUID.randomUUID();

        ReturnResult result = returns.request(
                orderId, 0, correlationId);

        assertThat(result.status())
                .isEqualTo(ReturnStatus.ACCEPTED);
        assertThat(result.returnId()).isPresent();
        assertThat(eventCountFor(correlationId)).isEqualTo(1L);
    }

    private long eventCountFor(UUID correlationId) {
        return recordedEvents.stream(ReturnAccepted.class)
                .filter(event ->
                        correlationId.equals(event.correlationId()))
                .count();
    }
}
```

### Why Is the Test Placed in This Package?

`@ApplicationModuleTest` determines which module the test class belongs to; placing it in `com.example.store.returns` establishes an unambiguous scope. Moving the test class up to `com.example.store` removes it from the intended `returns` application module and may cause module resolution to fail immediately.

### Do Not Assert Only Return Values

Look at `dayThirtyIsAcceptedAndPublishesMatchingEvent`: three **semantically independent** sources of evidence are checked.

| Evidence | What It Proves | A Bug It Catches |
| --- | --- | --- |
| `ReturnResult.status == ACCEPTED` | Use case decides accurately on day 30 | Using `>= 30` instead of `> 30` |
| `queries.findReturnId(orderId)` matches returned ID | Internal module state was updated | Service returns a result without writing to the ledger |
| `ReturnAccepted` has exact payload/correlation ID | Module publishes the right business event | Skipping publish, emitting wrong order/ID/day |

**No log string `"Return accepted"` appears in any assertion.** Logs help investigate failures, but they never replace verifiable contracts.

### Why Use Distinct UUIDs per Test?

Spring Test can cache the `ApplicationContext` across test methods. Because `ReturnLedger` is a singleton holding a `ConcurrentHashMap`, reusing the same `orderId` across methods would make independent tests order-dependent. Fresh UUIDs isolate each stimulus. `@RecordApplicationEvents` captures events within the test context, allowing filtering by a method-generated `correlationId`.

Do not assume unique UUIDs solve **every** isolation problem: once a real database or async listeners continuing after test execution are involved, stricter data/lifecycle isolation is required. For the synchronous baseline publisher/ledger, this approach fits cleanly.

## 6. When to Add `Scenario` for Stimulus → Event Flows

`ApplicationEvents` works great for **counting events** and asserting **no events** on error paths. If you want to express an event-driven scenario clearly, Spring Modulith provides `Scenario`:

```java
// Add to ReturnsModuleTest in section 5.
// Add imports: java.util.UUID, org.springframework.modulith.test.Scenario.

@Test
void scenarioObservesTheAcceptedReturn(Scenario scenario) {
    UUID orderId = UUID.randomUUID();
    UUID correlationId = UUID.randomUUID();

    scenario.stimulate(() ->
                returns.request(orderId, 0, correlationId))
            .andWaitForEventOfType(ReturnAccepted.class)
            .matching(event ->
                    correlationId.equals(event.correlationId())
                    && orderId.equals(event.orderId()))
            .toArriveAndVerify(event -> {
                assertThat(event.daysSinceDelivery()).isZero();
                assertThat(event.returnId()).isNotNull();
                assertThat(queries.findReturnId(orderId))
                        .contains(event.returnId());
            });
}
```

This is a **method addition** inside the JUnit class from section 5, not a standalone Java file. `Scenario` executes the stimulus, waits for an event **of the matching type and ID**, and verifies its payload. Tests should use a finite timeout via the DSL mechanisms supported by your Spring Modulith version.

**Clearly distinguish the two checks:**

- `Scenario` confirms **a matching `ReturnAccepted` arrived**.
- `ApplicationEvents` with `hasSize(1)` or a count confirms **the number of events observed by the recorder within test scope** for a synchronous stimulus.

A buggy producer can publish the same event twice: `Scenario` may still PASS upon receiving the first event. If an invariant requires **no duplicate publication**, keep a separate cardinality assertion; if it requires "consumers do not apply duplicate side effects on redelivery," write a consumer/database idempotency test rather than just counting publications.

### Three Milestones Never to Conflate

| Milestone | Appropriate Evidence |
| --- | --- |
| **E1 — Event published** | `ApplicationEvents` / `Scenario` in a module test |
| **E2 — Transaction committed** | DB/transaction test, only once the service has persistence |
| **E3 — Cross-module consumer completed** | Integration test containing the consumer, querying post-commit side effects |

Baseline `ReturnAccepted` has no transaction yet. If an `@ApplicationModuleListener` is later added in a `notifications` module, the standalone `returns` test **does not automatically boot `notifications`**; observing E1 does not prove E3. An Event Publication Registry, if configured, also has its own pending/completed lifecycle that cannot be inferred from the recorder.

## 7. Controlling Bootstrap Scope, Dependencies, and Test Configuration

### 7.1. Why Use `STANDALONE` for This Lesson?

`returns` holds `ReturnService`, `ReturnLedger`, and the read API `ReturnQueries` inside the same application module. The test needs no implementation from any other module:

```java
@ApplicationModuleTest(
        mode = ApplicationModuleTest.BootstrapMode.STANDALONE
)
class ReturnsModuleTest {
    // inject service, queries, and assert behavior
}
```

`STANDALONE` narrows the scope of **bootstrapped application modules**; it does not mean Spring Boot disables all infrastructure auto-configurations or beans. Context smoke tests have value, yet business assertions remain the centerpiece.

### 7.2. What If the Service Starts Needing an API from `orders`?

Suppose `returns` is later required to verify that **an order was delivered** via `orders::queries`:

```text
returns --(Java dependency)--> orders::queries
```

This is a **design variant**, not code present in the baseline; it requires adding a public query contract in `orders`, declaring a named interface, and setting `allowedDependencies`. Then two strategies apply:

| Goal | How to Write the Module Test |
| --- | --- |
| Test the 30-day rule in isolation, mocking delivery status | `STANDALONE` + test double for `orders`' query API |
| Test wiring with real `orders` beans and status responses | `DIRECT_DEPENDENCIES` to boot `returns` + its direct dependency |
| Test order → delivery → return → refund flow | `@SpringBootTest`/integration scope with all involved modules |
| Verify `returns` imports only `orders::queries` | `ApplicationModules.verify()` run separately |

Example **showing only how to declare the test double**, assuming interface `OrderDeliveryQuery` lives in an exposed package of `orders` and the **variant's** `returns` service injects it:

```java
// Variant test configuration snippet,
// do not paste verbatim into the baseline ReturnService.
@TestConfiguration(proxyBeanMethods = false)
static class DeliveredOrdersStub {

    @Bean
    OrderDeliveryQuery orderDeliveryQuery() {
        return orderId -> true;
    }
}
```

You must add `@Import(DeliveredOrdersStub.class)` on the test class, import `TestConfiguration`/`Bean`/`Import`, and have a real `OrderDeliveryQuery` contract defined in that variant. **Never declare a fake bean that the production service does not inject** and assume you tested the dependency.

### 7.3. `DIRECT_DEPENDENCIES` and `ALL_DEPENDENCIES` Do Not Mean "All Modules"

- `DIRECT_DEPENDENCIES`: the module under test plus application modules it **directly** depends on.
- `ALL_DEPENDENCIES`: the module under test plus **transitive** dependencies.
- A module **consuming events** from `returns` is not automatically a dependency of `returns`. To verify its side effects, write an integration test including the real consumer.

Choose the mode based on your **claim**, not merely because `STANDALONE` fails with a missing bean. Never loosen `allowedDependencies` just to make a test bootstrap succeed: architectural rules and supplying test dependencies are separate decisions.

## 8. Intentionally Breaking Business Rules: Tests Must Turn Red in the Right Place

A complete test suite must be able to FAIL when a rule is broken. On a **practice branch**, apply each mutation and **revert** before trying the next:

| Mutation in Production Code | Assertion That Must FAIL | What the Mutation Proves |
| --- | --- | --- |
| Change `daysSinceDelivery > 30` to `>= 30` | `dayThirtyIsAcceptedAndPublishesMatchingEvent` | Test protects the **day-30 boundary** |
| Omit `ledger.createIfAbsent(orderId)` yet still return `ACCEPTED` | `ReturnQueries.findReturnId` assertion | Doesn't trust a fabricated result object alone |
| Omit `events.publishEvent(...)` | Event count/payload assertions and `Scenario` | Test protects publication |
| Event carries `UUID.randomUUID()` instead of input correlation ID | Correlation ID filter finds zero matches | Won't mistake an event from another stimulus |
| Replace `putIfAbsent` with `put` and always return new ID | `duplicateRequestKeepsTheOriginalReturnId` | Test prevents creating a second return |
| Let day-31 request reach the ledger | `dayThirtyOneIsRejectedWithoutStateOrEvent` | Checks negative path with state assertion |
| Remove negative-day check | `invalidInputDoesNotChangeStateOrPublish` | Bad input blocked before side effects |
| Change `LOG.info` text/level while keeping logic | **No business test should FAIL** | Avoids brittle log coupling |
| Add unauthorized dependency to another module's internal package | Architecture `verify()` must FAIL | Behavior tests do not replace architectural rules |

**Ledger mutation note:** when intentionally "skipping state writes," do not write uncompilable Java and treat the compiler error as assertion proof. Replace it with a buggy implementation that **still has valid method/return types**, then run the exact JUnit test.

### Interpreting Red Results Accurately

- **Context bootstrap FAILs before test methods:** likely a missing bean or bad test config; does not prove the 30-day rule failed.
- **`ReturnStatus` assertion FAILs:** business branching is likely wrong.
- **State assertion FAILs while result is right:** service likely returned a result without updating the ledger.
- **Event assertion FAILs while state is right:** issue with publication/payload; do not "fix" by adding logs.
- **`Scenario` timeout:** check whether the stimulus ran, event type, predicate, and context scope before raising timeouts.
- **`verify()` FAILs:** issue in dependency graph or API exposure; do not fix by changing business outputs.

### Concurrency Testing Limitation

`ConcurrentHashMap.putIfAbsent` executes atomically within **one process**, yet the current tests only send two **sequential** requests. If acceptance criteria include concurrency, write a concurrency test using `CountDownLatch`/an executor and assert only one request is `ACCEPTED`. When moving to a DB, add unique constraints/locking and run integration tests against the actual engine. Do not claim sequential duplicate tests prove multi-thread or multi-instance safety.

## 9. Adding the Architecture Gate and CI Without Losing Module Test Scope

### 9.1. Structural Verification Is a Separate JUnit Test

Even when `ReturnsModuleTest` PASSes, another class in the application can still import `returns.internal` or create a circular dependency. Keep the architecture test separate in the root package:

```java
// src/test/java/com/example/store/ModulithArchitectureTest.java
package com.example.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void applicationModuleBoundariesRemainValid() {
        ApplicationModules.of(StoreApplication.class).verify();
    }
}
```

With only the `returns` module in the baseline, the graph is trivial; once `orders`, `notifications`, or `refunds` are added, this test becomes the gate protecting the entire discovered application module model. It **does not replace** the business assertions in `ReturnsModuleTest`.

If another module later consumes `returns::events`, declare `allowedDependencies = "returns::events"` on that consumer and check its imports. Never let a consumer use `returns.internal.ReturnLedger` just because the Java class is `public`.

### 9.2. Selective Test Runs During Development

```bash
# Single-module behavior and event contract:
./gradlew test --tests 'com.example.store.returns.ReturnsModuleTest'

# Application module architectural rules:
./gradlew test --tests 'com.example.store.ModulithArchitectureTest'

# All tests in the test source set:
./gradlew test
```

These are **instructional commands**, not results executed while authoring this documentation. The `test` task runs only tests configured under that task; if a project separates `integrationTest`, invoke that suite explicitly. With Maven/Surefire configured, you can run `mvn -B test` and inspect report discovery.

### 9.3. GitHub Actions Quality Gate

```yaml
name: Modulith returns module gate

on:
  pull_request:

jobs:
  returns-contracts:
    runs-on: ubuntu-latest
    permissions:
      contents: read

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - uses: gradle/actions/setup-gradle@v4

      - name: Architecture and module behavior tests
        run: bash ./gradlew --no-daemon test

      - name: Preserve JUnit reports when a test fails
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: returns-module-test-reports
          path: |
            **/build/test-results/**/*.xml
            **/build/reports/tests/**
          if-no-files-found: warn
```

This is an **illustrative workflow** for a project with Gradle Wrapper, a `test` task, and JUnit Platform configured, not a workflow run against this lesson's repository. To block merges, configure **branch protection/rulesets requiring the `returns-contracts` job to succeed**. The upload step with `if: always()` preserves failure reports without altering the FAIL status.

### What CI Must Actually Prove

Do not look solely for `BUILD SUCCESSFUL` in the console. Inspect the JUnit report to verify **`ReturnsModuleTest` and `ModulithArchitectureTest` were discovered**, show the expected test counts, and confirm an intentional mutation turns the job FAIL. Never use `-x test`, `-DskipTests`, or filters excluding architecture tests and claim the module was verified.

## 10. Short Exercise, Acceptance Checklist, and Extension Path

### Practice Exercise

**Scenario:** a developer alters the return rule so `daysSinceDelivery >= 30` is rejected and omits publishing the event on the acceptance branch. A test doing only `assertThat(context).isNotNull()` would still PASS; your task is to build tests catching the exact bugs.

Follow in order:

1. Create `StoreApplication`, packages `returns`, `returns.internal`, and `returns.events` as in section 2.
2. Implement `ReturnStatus`, `ReturnResult`, and `ReturnQueries` per section 3's contract.
3. Build `ReturnLedger` using `ConcurrentHashMap.putIfAbsent`, keeping the map out of the public module API.
4. Write `ReturnService.request(...)` with validation, the `> 30` rule, duplicate handling, and `ReturnAccepted`.
5. Create `ReturnsModuleTest` inside the **`returns` package**, using `@ApplicationModuleTest(STANDALONE)` and `@RecordApplicationEvents`.
6. Write at least five test cases: day 30, day 31, duplicate request, negative/null day, and day 0.
7. For accepted requests, assert **status, return ID, state read via queries, and event payload** with the exact correlation ID.
8. Add a method using `Scenario` to wait for `ReturnAccepted` tied to the stimulus; do not infer from the event that a cross-module consumer processed it.
9. **Mutation A:** change `> 30` to `>= 30`. Confirm the boundary test **FAILs**; revert.
10. **Mutation B:** omit event publication. Confirm event assertions **FAIL** even though the ledger wrote state; revert.
11. **Mutation C:** overwrite the return ID instead of `putIfAbsent`. Confirm the duplicate test **FAILs**; revert.
12. Write `ModulithArchitectureTest` calling `verify()`. When adding a consumer later, test an internal import to watch the structural gate FAIL.
13. Wire the suite into CI, inspect JUnit reports, enable required checks, and document that database/concurrency/retry are not yet tested if absent.

### Expected Results Matrix

| Scenario | Result | State | Event | Architecture |
| --- | --- | --- | --- | --- |
| Baseline day 30 | `ACCEPTED` | Return ID present | One event with matching ID | PASS if model valid |
| Day 31 | `OUT_OF_WINDOW` | None | None | Unaffected |
| Two attempts same order in window | Second `ALREADY_REQUESTED` | First ID preserved | Published first time only | Unaffected |
| Wrong boundary rule `>= 30` | **FAILs** on day 30 | May be wrong | May be missing | May PASS |
| Omit event publication | Result may be right | State may be right | **FAILs** | May PASS |
| Overwrite return ID | Duplicate assertion **FAILs** | ID changes | Events may duplicate | May PASS |
| Use `returns.internal` from another module | Module test may PASS | May be right | May be right | **FAILs** on boundary |
| Fail to bootstrap `ReturnLedger` | **Context FAIL** | Cannot verify | Cannot verify | May PASS |
| External listener stops processing | Producer module test may PASS | Returns ledger may be right | E1 may be right | May PASS; needs E3 integration |

These statuses represent **design expectations for the exercise**, not results from running Gradle/JUnit in the workspace.

### Handover Checklist

- [ ] Test resides in the exact package of the `returns` business module.
- [ ] `@ApplicationModuleTest(mode = STANDALONE)` is used and Spring injects **real beans** of the module.
- [ ] Assertions cover **boundaries**, negative branches, duplicates, state, and event payloads.
- [ ] Events are filtered by a test-generated `correlationId`; never assert on "any" event.
- [ ] Invalid input leaves no state or event for that stimulus.
- [ ] Test data is isolated, independent of method execution order or fresh contexts per case.
- [ ] `Scenario` is used only to confirm stimulus → event, never over-interpreted as commit or consumer completion.
- [ ] No log strings, `Thread.sleep`, or "context loads" checks replace contract assertions.
- [ ] A separate `ApplicationModules.verify()` architecture test guards module boundaries.
- [ ] Probe mutations make the exact target tests FAIL and are reverted before merging.
- [ ] CI runs all required tests, archives JUnit reports, and enforces required checks.
- [ ] Limitations regarding in-memory storage, transactions, concurrency, persistence, and retries are explicitly documented.

### Remember

**Creating an `@ApplicationModuleTest` for a business module means testing the behavior and wiring of that module itself, not merely booting a Spring context.** For `returns`, a `STANDALONE` test must invoke the real `ReturnService`, read state through `ReturnQueries`, and verify `ReturnAccepted` via `ApplicationEvents` or `Scenario`. Day-30/31 boundaries, duplicates, and invalid inputs are the cases that force the test to FAIL on business regressions. When adding direct dependencies or persistence, choose test doubles/`DIRECT_DEPENDENCIES` or integration tests according to the new claim; keep `ApplicationModules.verify()` separate to block invalid static dependencies and enforce it with CI as a quality gate.

### References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Framework — TestContext Framework](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework.html)
