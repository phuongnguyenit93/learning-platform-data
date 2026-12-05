# Avoiding Coverage Optimization with Low-Value Tests

## 1. The Right Optimization Target: Protect Contracts, Not “Polish” Percentages

In the **Module Coverage** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**, the goal is to verify Spring Modulith architectural boundaries with `ApplicationModules`, protect behavior via `@ApplicationModuleTest`, events, databases, and integration tests, and maintain CI quality gates against illegal dependencies and regressions. In this lesson, **“Avoiding coverage optimization with low-value tests”**, the central question is: **When production code is altered erroneously, does the testcase fail the pipeline specifically because the contract broke?**

A module can hit **95% line coverage** if the suite calls methods merely to “touch” lines of code. Yet if assertions consist only of `assertNotNull(...)`, `assertDoesNotThrow(...)`, or checking static outputs, the suite may fail to catch changes in **dependency call counts, persisted data, event payloads, or rejection branches**. Conversely, a small test guarding the 20,000-gram threshold of a shipping policy can be worth far more than 30 tests that omit postconditions.

**Distinguishing signal types:**

| Signal | Answers the Question | Does Not Answer on Its Own |
| --- | --- | --- |
| JaCoCo instruction/line coverage | Which bytecode was **executed**? | Which contracts were verified accurately? |
| Branch coverage | Which bytecode branches were traversed? | Whether near-threshold values and outcomes were asserted |
| JUnit test count | How many methods/invocations ran? | Whether assertions are meaningful or merely invoke functions |
| Mutation testing | Did tests catch a set of **controlled faulty changes**? | Whether all failure modes, infra, and business requirements are covered |
| Contract evidence | Which postconditions have fail-closed tests at the right observation tier? | Cannot be generated from a coverage percentage |
| Architecture verification | Do module dependencies obey declared rules? | Whether business outcomes or external event deliveries are right |

**A better criterion than “high percentage”:** For **every critical contract**, have an appropriate stimulus, an observation result at the right tier, a genuinely fail-capable assertion, and a faulty-change test (*red-control*) proving the test catches that regression.

```mermaid
flowchart LR
    A["Coverage report increases"] --> B{Does test have a contract-accurate oracle?}
    B -->|No| C["False confidence: much code touched without protection"]
    B -->|Yes| D{Does a broken change turn the test red?}
    D -->|No| E["Review fixtures, assertions, branches, and CI selection"]
    D -->|Yes| F["Valuable evidence, include in quality gate"]
```

A single test does not need dozens of assertions; **fewer assertions on the exact postconditions** are usually easier to maintain than a giant test that locks down implementation details while missing the public contract.

## 2. Ways of “Boosting Coverage” That Create False Confidence

| Anti-Pattern | Example | Why It Lacks Value | Better Alternative |
| --- | --- | --- | --- |
| Only **booting the context** | `@SpringBootTest void contextLoads() {}` | Verifies no business logic | Behavioral tests and separate architecture gate |
| Calling commands **without assertions** | `service.dispatch(...)` | Passes if no exception is thrown even with wrong results | Assert return/state/events/boundaries |
| `assertDoesNotThrow(...)` on happy paths | “No exception” | Misses skipped saves/publishes or wrong payloads | Assert the exact protected outcome |
| Asserting only **non-null** | `assertThat(receipt).isNotNull()` | Receipt with wrong status/tracking is still non-null | Assert meaningful fields |
| Mocking **the subject under test itself** | `@Mock ShippingService` | Tests stubbing defined by the test, not production behavior | Inject real service, mock external ports |
| Stubbing and thinking it's verified | `given(port.book(...)).willReturn(...)` | Stubbing does not prove the port was called | `then(port).should().book(...)` when interaction is contracted |
| Filtering events without asserting | `events.ofType(...).matching(...)` | Selects data only, sets no expectation | `hasSize(1)`, `singleElement().satisfies(...)` |
| Callback running only if present | `optional.ifPresent(record -> assert...)` | If Optional is empty, zero assertions run | Assert presence first, `hasValueSatisfying(...)` |
| Piling inputs onto **the same branch** | 100 values all below threshold | Increases invocation count without guarding the threshold | Below – at – above threshold |
| Asserting **internal details** over public contracts | `verify(privateMapper).map(...)` | Valid refactors break tests while wrong behavior slips past | Observe real outputs/state/messages |
| Skipping hard-to-run tests | `@Disabled` or CI running fast tags only | Coverage from remaining tests hides integration gaps | Track executed/skipped counts and required gates |
| Testing only mock repositories | `verify(repository).save(...)` | Unknown whether SQL/transactions commit properly | Use real repository/DB in persistence tests |

### A Classic “False-Green” Test

```java
@Test
void dispatchRunsWithoutException() {
    UUID id = UUID.randomUUID();

    assertDoesNotThrow(() ->
            service.dispatch(id, "12 Main St", 1_000));
    // Unknown whether carrier was called, shipment saved, or event published.
}
```

This is an **illustrative snippet missing an oracle**, not recommended code. If the production service returns `null`, skips saving state, and emits no event without throwing, the test stays green. Even adding `assertNotNull(...)` is insufficient if it only blocks returning `null` without guarding status or tracking codes.

### A Test Can Also Turn Red for the Wrong Target

Chasing coverage sometimes couples tests to **private method call order**, **internal helper invocation counts**, or **every DTO getter**. Those break CI during valid refactors that preserve behavior. Tests are not meant to **freeze implementation details**; prioritize external contracts:

- Cross-module ports called with the right arguments when contracted.
- Public/repository state accurate after the action.
- Events match type, cardinality, correlation ID, and payload.
- Negative paths **create zero prohibited side effects**.

For pure helpers carrying complex algorithms, direct unit tests make sense; never execute generated getters/setters merely to bump ratios.

## 3. Select Tests by Risk and **Ability to Separate Right from Wrong Behavior**

Before writing tests, translate requirements into **claim → stimulus → oracle → mutation**. This counters “coverage theatre” during pull request reviews.

For example, module `shipping` uses `carrier`'s public port to book shipments:

| Claim | Minimum Stimulus | Oracle That Must Be Checked | Intentional Faulty Change |
| --- | --- | --- | --- |
| Invalid weights are rejected | `weight=0/-1` | Exception, **carrier not called**, no state/event | Remove validation |
| Up to 20,000 g dispatches automatically | `weight=20_000` | Carrier called, receipt/status/event match | Change `> 20_000` to `>=` |
| Weights above threshold require review | `weight=20_001` | Carrier not called; REVIEW status saved, review event | Always call carrier |
| Carrier reports failure | Port throws exception | DISPATCHED not saved, no dispatch event | Swallow exception and return success |
| Valid tracking code | Port returns code | Receipt/store/event use the exact same code | Publish wrong code or accept blank |
| Sequential duplicate command ID | Send same ID twice | Carrier called once, event not duplicated | Remove duplicate guard |
| Consumer handles event after commit | Consumer module/real infra | `Scenario` awaits resulting state/event | Listener never runs |
| Architectural dependencies valid | `ApplicationModules` model | `verify()` must fail on internal package import | Access `carrier.internal` |

**Not every claim belongs at the same test tier.** Validation/thresholds belong in fast unit tests; service–port–store–publication coordination uses `@ApplicationModuleTest`; database commits and event consumers need real infrastructure or transactional scenarios. Mocking the entire app and claiming “integration protected” is another form of misguided coverage inflation.

### Rules for Picking the Right Verification Level

| Risk If Claim Breaks | Minimum Valuable Test | Additional Layer When Needed |
| --- | --- | --- |
| Wrong business branch chosen | Parameterized boundary unit test | Module behavior test when side effects differ |
| Wrong cross-module port call | Module test mocking **at boundary only** | Contract test with real implementation |
| Missing source event | `PublishedEvents` + cardinality/payload assertions | `Scenario` when consumers must act |
| Broken SQL rollback | Real JDBC/JPA test with real transactions | Production-like DB engine or Testcontainers |
| Broken external message | Externalization mapping/JSON contract | Broker integration, replay/idempotency |

**Do not optimize for tests/LOC.** Optimize for the number of **high-risk postconditions protected** and how clearly failures pinpoint a broken postcondition.

## 4. Sample Application: One “Easy-Green” Branch with Many Hard Contracts

The example uses **Java 17+, Spring Boot 3.4/3.5, Spring Framework 6.2, Spring Modulith 1.4, and JUnit Jupiter 5** with compatible BOMs. `@MockitoBean` is a Spring Framework 6.2 API; older Boot versions require the corresponding mock mechanism. We use an in-memory store to focus on **the value of test assertions**, without claiming JDBC/transaction integration.

```text
src/main/java/com/example/shop/
  ShopApplication.java
  carrier/CarrierBookingPort.java
  shipping/
    ShippingDecision.java
    ShippingPolicy.java
    ShipmentStatus.java
    ShipmentRecord.java
    DispatchReceipt.java
    ShipmentDispatched.java
    ShipmentReviewRequested.java
    ShipmentStore.java
    ShippingService.java
src/test/java/com/example/shop/
  shipping/ShippingPolicyTests.java
  shipping/ShippingEvidenceTests.java
  ModuleArchitectureTests.java
```

### Maven dependencies

Add to a POM already managing Spring Boot/Modulith versions; this is **not** a standalone POM:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

`src/main/java/com/example/shop/ShopApplication.java`:

```java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

### Public port to module `carrier`

`src/main/java/com/example/shop/carrier/CarrierBookingPort.java`:

```java
package com.example.shop.carrier;

import java.util.UUID;

public interface CarrierBookingPort {
    String book(UUID shipmentId, String destination, int weightGrams);
}
```

`shipping` imports this **public interface**, never `carrier.internal.*`. In `shipping`'s module test, `@MockitoBean CarrierBookingPort` mocks right at the **boundary**. Running the **full application** outside tests requires a real port implementation (and separate adapter/provider verification).

### Policy with a sharp boundary

`src/main/java/com/example/shop/shipping/ShippingDecision.java`:

```java
package com.example.shop.shipping;

public enum ShippingDecision {
    AUTO, REVIEW
}
```

`src/main/java/com/example/shop/shipping/ShippingPolicy.java`:

```java
package com.example.shop.shipping;

import org.springframework.stereotype.Component;

@Component
public class ShippingPolicy {

    public ShippingDecision decide(int weightGrams) {
        if (weightGrams <= 0) {
            throw new IllegalArgumentException("INVALID_WEIGHT");
        }
        return weightGrams > 20_000
                ? ShippingDecision.REVIEW
                : ShippingDecision.AUTO;
    }
}
```

Three inputs—**19,999, 20,000, 20,001**—carry far more value than many inputs in 1,000–10,000: they isolate the **threshold** deciding whether a real carrier is called or manual review triggers.

### State snapshot and domain events

`src/main/java/com/example/shop/shipping/ShipmentStatus.java`:

```java
package com.example.shop.shipping;

public enum ShipmentStatus {
    DISPATCHED, REVIEW_REQUIRED
}
```

`src/main/java/com/example/shop/shipping/ShipmentRecord.java`:

```java
package com.example.shop.shipping;

import java.util.UUID;

public record ShipmentRecord(
        UUID shipmentId,
        int weightGrams,
        ShipmentStatus status,
        String trackingCode) {
}
```

`src/main/java/com/example/shop/shipping/DispatchReceipt.java`:

```java
package com.example.shop.shipping;

import java.util.UUID;

public record DispatchReceipt(
        UUID shipmentId,
        ShipmentStatus status,
        String trackingCode) {
}
```

`src/main/java/com/example/shop/shipping/ShipmentDispatched.java`:

```java
package com.example.shop.shipping;

import java.util.UUID;

public record ShipmentDispatched(
        UUID shipmentId, int weightGrams, String trackingCode) {
}
```

`src/main/java/com/example/shop/shipping/ShipmentReviewRequested.java`:

```java
package com.example.shop.shipping;

import java.util.UUID;

public record ShipmentReviewRequested(UUID shipmentId, int weightGrams) {}
```

`src/main/java/com/example/shop/shipping/ShipmentStore.java`:

```java
package com.example.shop.shipping;

import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.springframework.stereotype.Repository;

@Repository
public class ShipmentStore {

    private final ConcurrentMap<UUID, ShipmentRecord> records =
            new ConcurrentHashMap<>();

    public void save(ShipmentRecord record) {
        if (records.putIfAbsent(record.shipmentId(), record) != null) {
            throw new IllegalStateException("DUPLICATE_SHIPMENT");
        }
    }

    public Optional<ShipmentRecord> findById(UUID id) {
        return Optional.ofNullable(records.get(id));
    }

    public void deleteById(UUID id) {
        records.remove(id);
    }
}
```

`ShipmentStore` is a singleton bean retaining state across test executions when Spring caches contexts. Use **unique UUIDs and `finally` cleanup**; never treat map-based tests as proof of DB rollback, unique constraints, or durability across restarts.

### Service with three distinct execution paths

`src/main/java/com/example/shop/shipping/ShippingService.java`:

```java
package com.example.shop.shipping;

import java.util.UUID;
import com.example.shop.carrier.CarrierBookingPort;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class ShippingService {

    private final ShippingPolicy policy;
    private final CarrierBookingPort carrier;
    private final ShipmentStore store;
    private final ApplicationEventPublisher events;

    public ShippingService(
            ShippingPolicy policy,
            CarrierBookingPort carrier,
            ShipmentStore store,
            ApplicationEventPublisher events) {
        this.policy = policy;
        this.carrier = carrier;
        this.store = store;
        this.events = events;
    }

    public DispatchReceipt dispatch(
            UUID id, String destination, int weightGrams) {

        if (id == null || destination == null
                || destination.isBlank()) {
            throw new IllegalArgumentException("INVALID_DESTINATION");
        }

        ShippingDecision decision = policy.decide(weightGrams);

        if (store.findById(id).isPresent()) {
            throw new IllegalStateException("DUPLICATE_SHIPMENT");
        }

        if (decision == ShippingDecision.REVIEW) {
            store.save(new ShipmentRecord(
                    id, weightGrams, ShipmentStatus.REVIEW_REQUIRED, null));
            events.publishEvent(
                    new ShipmentReviewRequested(id, weightGrams));
            return new DispatchReceipt(
                    id, ShipmentStatus.REVIEW_REQUIRED, null);
        }

        String tracking = carrier.book(id, destination, weightGrams);
        if (tracking == null || tracking.isBlank()) {
            throw new IllegalStateException("EMPTY_TRACKING");
        }

        store.save(new ShipmentRecord(
                id, weightGrams, ShipmentStatus.DISPATCHED, tracking));
        events.publishEvent(new ShipmentDispatched(
                id, weightGrams, tracking));
        return new DispatchReceipt(
                id, ShipmentStatus.DISPATCHED, tracking);
    }
}
```

**Production limitations to state explicitly:** `findById → carrier.book → save` is not atomic. Two **concurrent** requests with the same ID can call the provider twice before one thread gets rejected by `putIfAbsent`. Moreover, map `save` cannot roll back an already-succeeded booking at the carrier. Sequential tests later only prove sequential ordering; durable idempotency + transactions/compensation and dedicated integration tests are needed for concurrency and lost-ACK cases.

The example has substantial production code, yet for tests to add value they must verify **distinct outcomes of each branch**, rather than merely traversing all three branches to boost JaCoCo.

## 5. Contrasting “Many Weak Tests” with Tests Having Strong Oracles

### Pattern 1: Testing your own stubbing

```java
// NOT recommended: does not execute the real ShippingService implementation.
UUID id = UUID.randomUUID();
ShippingService service = mock(ShippingService.class);

when(service.dispatch(id, "A Street", 1_000))
        .thenReturn(new DispatchReceipt(
                id, ShipmentStatus.DISPATCHED, "TRACK-1"));

assertThat(service.dispatch(id, "A Street", 1_000))
        .isEqualTo(new DispatchReceipt(
                id, ShipmentStatus.DISPATCHED, "TRACK-1"));
```

This is an **illustrative snippet** in a test with Mockito/AssertJ imports. It only confirms Mockito returns the value we programmed. Even if the production body of `ShippingService.dispatch(...)` is deleted entirely, the test stays green because the **real method never runs**. Never count this test as evidence of dispatch behavior.

### Pattern 2: 20 calls on one branch asserting only non-null

```java
// ANTI-PATTERN: example inside a class with service, carrier, and store.
for (int weight : new int[]{500, 1_000, 2_000, 5_000}) {
    UUID id = UUID.randomUUID();
    given(carrier.book(id, "A Street", weight))
            .willReturn("TRACK-" + weight);

    try {
        DispatchReceipt receipt =
                service.dispatch(id, "A Street", weight);
        assertThat(receipt).isNotNull();
    } finally {
        store.deleteById(id);
    }
}
```

Every input falls in the **AUTO** branch; the test still passes if the service emits the wrong event, saves the wrong tracking code, or calls the carrier multiple times. To cover the review branch, supply a stimulus **above 20,000 g** and assert **the carrier is not called**.

### Pattern 3: Many assertions all reading one source

```java
assertThat(receipt).isNotNull();
assertThat(receipt.shipmentId()).isNotNull();
assertThat(receipt.status()).isNotNull();
assertThat(receipt.trackingCode()).isNotNull();
```

Many assertions **do not equal independent evidence**. If order A's tracking code is accidentally returned for order B, all four lines stay green. Replace with cross-checking the **same correlation ID and tracking code** across receipt, store, and domain event:

```java
assertThat(receipt)
        .isEqualTo(new DispatchReceipt(
                id, ShipmentStatus.DISPATCHED, "TRACK-42"));
assertThat(store.findById(id))
        .contains(new ShipmentRecord(
                id, 20_000, ShipmentStatus.DISPATCHED, "TRACK-42"));
```

These two assertions guard two distinct observation sources, while port and event checks are still needed when part of the use-case contract. **You don't always have to assert everything**; assert the evidence capable of catching a scenario's critical regressions.

### One pure JUnit test protects boundaries better than lots of happy-path calls

`src/test/java/com/example/shop/shipping/ShippingPolicyTests.java`:

```java
package com.example.shop.shipping;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrowsExactly;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.params.provider.ValueSource;

@Tag("unit")
@Tag("shipping")
class ShippingPolicyTests {

    private final ShippingPolicy policy = new ShippingPolicy();

    @ParameterizedTest(name = "{0} gram => {1}")
    @CsvSource({
        "19999, AUTO",
        "20000, AUTO",
        "20001, REVIEW",
        "30000, REVIEW"
    })
    void thresholdIsPartOfTheBusinessContract(
            int weightGrams, ShippingDecision expected) {
        assertThat(policy.decide(weightGrams)).isEqualTo(expected);
    }

    @ParameterizedTest
    @ValueSource(ints = {0, -1})
    void rejectsInvalidWeight(int weightGrams) {
        var error = assertThrowsExactly(
                IllegalArgumentException.class,
                () -> policy.decide(weightGrams));

        assertThat(error).hasMessage("INVALID_WEIGHT");
    }
}
```

**Red-control:** Change `weightGrams > 20_000` to `weightGrams >= 20_000`. Test `20000, AUTO` must **fail**; change it to `> 30_000` and `20001, REVIEW` must fail. This proves **the test is sensitive to business rules**, far better than a line coverage percentage showing only that the method body executed.

## 6. Valuable Module Tests: One Stimulus, Multiple Postconditions on One Contract

In `@ApplicationModuleTest`, do not mock `ShippingService` or `ShipmentStore`—those are the subjects under verification. Mock only `CarrierBookingPort` from another module to control responses, while service, policy, store, and event publication use real implementations inside `shipping`.

File `src/test/java/com/example/shop/shipping/ShippingEvidenceTests.java`:

```java
package com.example.shop.shipping;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertThrowsExactly;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verifyNoInteractions;

import java.util.UUID;
import com.example.shop.carrier.CarrierBookingPort;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@Tag("module")
@Tag("shipping")
@DisplayName("Shipping — verify outcomes instead of optimizing coverage")
@ApplicationModuleTest
class ShippingEvidenceTests {

    @Autowired ShippingService service;
    @Autowired ShipmentStore store;
    @MockitoBean CarrierBookingPort carrier;

    @Test
    void eligibleShipmentBooksExactlyOnceAndPublishesCorrectEvent(
            PublishedEvents events) {

        UUID id = UUID.randomUUID();
        String destination = "A Street";
        int weight = 20_000;

        given(carrier.book(id, destination, weight))
                .willReturn("TRACK-42");

        try {
            // ACT exactly once.
            DispatchReceipt receipt =
                    service.dispatch(id, destination, weight);

            var published = events.ofType(ShipmentDispatched.class)
                    .matching(ShipmentDispatched::shipmentId, id);

            assertAll("A valid shipment yields a consistent outcome",
                () -> assertThat(receipt)
                        .isEqualTo(new DispatchReceipt(
                                id, ShipmentStatus.DISPATCHED, "TRACK-42")),
                () -> then(carrier).should(times(1))
                        .book(id, destination, weight),
                () -> assertThat(store.findById(id))
                        .contains(new ShipmentRecord(
                                id, weight, ShipmentStatus.DISPATCHED,
                                "TRACK-42")),
                () -> assertThat(published)
                        .as("Exactly one event for shipmentId=%s", id)
                        .singleElement()
                        .satisfies(event -> assertAll(
                            () -> assertThat(event.trackingCode())
                                    .isEqualTo("TRACK-42"),
                            () -> assertThat(event.weightGrams())
                                    .isEqualTo(weight)
                        )),
                () -> assertThat(events.ofType(
                        ShipmentReviewRequested.class)
                        .matching(ShipmentReviewRequested::shipmentId, id))
                        .isEmpty()
            );
        } finally {
            store.deleteById(id);
        }
    }

    @Test
    void heavyShipmentRequestsReviewWithoutBookingCarrier(
            PublishedEvents events) {

        UUID id = UUID.randomUUID();
        int weight = 20_001;

        try {
            DispatchReceipt receipt =
                    service.dispatch(id, "A Street", weight);

            assertAll("Over threshold: review only, no booking",
                () -> assertThat(receipt)
                        .isEqualTo(new DispatchReceipt(
                                id, ShipmentStatus.REVIEW_REQUIRED, null)),
                () -> verifyNoInteractions(carrier),
                () -> assertThat(store.findById(id))
                        .contains(new ShipmentRecord(
                                id, weight, ShipmentStatus.REVIEW_REQUIRED,
                                null)),
                () -> assertThat(events.ofType(
                        ShipmentReviewRequested.class)
                        .matching(ShipmentReviewRequested::shipmentId, id))
                        .singleElement()
                        .satisfies(event ->
                            assertThat(event.weightGrams())
                                    .isEqualTo(weight)),
                () -> assertThat(events.ofType(ShipmentDispatched.class)
                        .matching(ShipmentDispatched::shipmentId, id))
                        .isEmpty()
            );
        } finally {
            store.deleteById(id);
        }
    }

    // Negative-path tests in the same class are presented in section 7.
}
```

### Why Are These Assertions Meaningful?

Everything is correlated by **one `shipmentId`**: returned outcome, saved state, and event must describe **the exact same shipment**, weight, and tracking code. `times(1)` prevents double-booking in the single-shipment scenario. `verifyNoInteractions(carrier)` in the review branch enforces **absence of a prohibited side effect**—a dangerous regression missed if asserting only the receipt.

This is a **module contract test**: `@ApplicationModuleTest` infers the module from the test package, and `@MockitoBean` stands in for the unbootstrapped `carrier` bean. `PublishedEvents` proves the **Spring application event was published**, not that another listener handled it or a message broker received it. The test establishes *explicit postconditions*; do not label it an end-to-end delivery test.

**Import note:** Imports needed by the methods in section 7 are already at the top of the class. When assembling the source file, place section 7's methods **before the closing `}` of `ShippingEvidenceTests`**, replacing the placeholder comment.

## 7. Negative Paths: Replace “Executed Error Branch” with “No Bad Side Effects”

A familiar anti-pattern for provider failures is testing only:

```java
assertThatThrownBy(() -> service.dispatch(id, destination, weight))
        .isInstanceOf(RuntimeException.class);
```

It sees the exception yet **does not protect consequences**. A refactor could save `DISPATCHED` state and emit `ShipmentDispatched` **before** the provider throws. The test still passes the exception check while a severe business bug slips through.

Add the following methods **to the same `ShippingEvidenceTests` class** declared in section 6:

```java
@Test
void carrierFailureCannotAppearAsSuccessfulDispatch(
        PublishedEvents events) {
    UUID id = UUID.randomUUID();
    String destination = "A Street";
    int weight = 1_000;

    given(carrier.book(id, destination, weight))
            .willThrow(new IllegalStateException("CARRIER_UNAVAILABLE"));

    try {
        assertThatThrownBy(() ->
                service.dispatch(id, destination, weight))
                .isInstanceOf(IllegalStateException.class)
                .hasMessage("CARRIER_UNAVAILABLE");

        assertAll("Carrier failed: no fake success outcome",
            () -> then(carrier).should(times(1))
                    .book(id, destination, weight),
            () -> assertThat(store.findById(id)).isEmpty(),
            () -> assertThat(events.ofType(ShipmentDispatched.class)
                    .matching(ShipmentDispatched::shipmentId, id))
                    .isEmpty(),
            () -> assertThat(events.ofType(
                    ShipmentReviewRequested.class)
                    .matching(ShipmentReviewRequested::shipmentId, id))
                    .isEmpty()
        );
    } finally {
        store.deleteById(id);
    }
}

@Test
void emptyTrackingCodeIsNotAValidDispatch(
        PublishedEvents events) {
    UUID id = UUID.randomUUID();
    String destination = "A Street";
    int weight = 2_000;

    given(carrier.book(id, destination, weight)).willReturn(" ");

    try {
        var error = assertThrowsExactly(
                IllegalStateException.class,
                () -> service.dispatch(id, destination, weight));

        assertAll("Blank tracking is rejected",
            () -> assertThat(error).hasMessage("EMPTY_TRACKING"),
            () -> then(carrier).should(times(1))
                    .book(id, destination, weight),
            () -> assertThat(store.findById(id)).isEmpty(),
            () -> assertThat(events.ofType(ShipmentDispatched.class)
                    .matching(ShipmentDispatched::shipmentId, id))
                    .isEmpty()
        );
    } finally {
        store.deleteById(id);
    }
}

@ParameterizedTest
@ValueSource(ints = {0, -1})
void invalidWeightStopsBeforeCarrier(
        int weight, PublishedEvents events) {
    UUID id = UUID.randomUUID();

    try {
        var error = assertThrowsExactly(
                IllegalArgumentException.class,
                () -> service.dispatch(id, "A Street", weight));

        assertAll("Validation happens before any side effect",
            () -> assertThat(error).hasMessage("INVALID_WEIGHT"),
            () -> verifyNoInteractions(carrier),
            () -> assertThat(store.findById(id)).isEmpty(),
            () -> assertThat(events.ofType(ShipmentDispatched.class)
                    .matching(ShipmentDispatched::shipmentId, id))
                    .isEmpty(),
            () -> assertThat(events.ofType(
                    ShipmentReviewRequested.class)
                    .matching(ShipmentReviewRequested::shipmentId, id))
                    .isEmpty()
        );
    } finally {
        store.deleteById(id);
    }
}

@Test
void sequentialDuplicateDoesNotBookCarrierTwice(
        PublishedEvents events) {
    UUID id = UUID.randomUUID();
    String destination = "A Street";
    int weight = 1_000;

    given(carrier.book(id, destination, weight))
            .willReturn("TRACK-101");

    try {
        DispatchReceipt first =
                service.dispatch(id, destination, weight);

        // Two INTENTIONAL stimuli: this tests the idempotency contract
        // of sequential duplicate requests, not calling twice
        // just to inspect multiple fields of one output.
        assertThatThrownBy(() ->
                service.dispatch(id, destination, weight))
                .isInstanceOf(IllegalStateException.class)
                .hasMessage("DUPLICATE_SHIPMENT");

        assertAll("One shipmentId sequentially triggers one booking",
            () -> assertThat(first.trackingCode())
                    .isEqualTo("TRACK-101"),
            () -> then(carrier).should(times(1))
                    .book(id, destination, weight),
            () -> assertThat(store.findById(id))
                    .contains(new ShipmentRecord(
                            id, weight, ShipmentStatus.DISPATCHED,
                            "TRACK-101")),
            () -> assertThat(events.ofType(ShipmentDispatched.class)
                    .matching(ShipmentDispatched::shipmentId, id))
                    .hasSize(1)
        );
    } finally {
        store.deleteById(id);
    }
}
```

### Why Are These Negative Tests Not “Padding”?

They enforce **outcomes that must not happen**. When the carrier fails, the module must **not** record `DISPATCHED`; when tracking is blank, the module must **not** persist meaningless codes; on invalid weights, the carrier must **not** be called; on duplicate IDs, sequential calls must not re-book.

| If Only Testing Exception | Surviving Regression | Extra Assertion That Catches It |
| --- | --- | --- |
| Carrier failure throws | Still publishes `ShipmentDispatched` before throwing | `events.ofType(...).isEmpty()` |
| Empty tracking throws | Store persisted blank tracking record | `store.findById(id).isEmpty()` |
| Weight 0 throws | Called carrier before validation | `verifyNoInteractions(carrier)` |
| Duplicate request throws | Booked a second time before duplicate check | `then(carrier).should(times(1))` |

**Transparent limitation:** These tests govern a fake `carrier` port. They do not prove a real provider avoids double-booking on lost responses, nor prove H2/PostgreSQL rollback or downstream event consumer completion. When infra risks matter, add tests **at the right tier** instead of padding assertions inside module tests.

### Be Careful with Test-Instance and Mock Lifecycles

`@ApplicationModuleTest` in Spring Modulith 1.4 configures JUnit `@TestInstance(PER_CLASS)`, while Spring TestContext can reuse singleton contexts. Thus **never share a fixed UUID field** and never depend on state left by an earlier testcase. `@MockitoBean` is reset by Spring Test after each testcase under default settings; each invocation must still stub its own data and clean up business state untouched by mock resets.

In JUnit parameterized tests, `@ValueSource` arguments come **first**, while extension-resolved parameters like `PublishedEvents` go **at the end of the method signature**: `invalidWeightStopsBeforeCarrier(int weight, PublishedEvents events)`. This prevents mixing up dataset arguments and Spring Modulith/JUnit extension parameters.

## 8. Do Not “Compensate” Coverage by Testing the Wrong System Layer

A testcase can hold many assertions and still add zero value for the claim its test name announces. For example:

```java
@Test
void shipmentWasDeliveredToCustomer(PublishedEvents events) {
    UUID id = UUID.randomUUID();
    // ... given a succeeding carrier mock ...
    service.dispatch(id, "A Street", 1_000);
    assertThat(events.ofType(ShipmentDispatched.class)
            .matching(ShipmentDispatched::shipmentId, id))
            .hasSize(1);
}
```

**Misleading test scope:** `PublishedEvents` only proves a Spring application event was published inside the module test; it does **not** prove the carrier delivered the package or the customer received it. Name it accurately—e.g., `publishesShipmentDispatchedWhenBookingSucceeds`—and write a **separate integration test** when external partner delivery must be verified.

### Distinction Table to Avoid Mis-Labeling Claims Green

| Claim to Protect | Lowest Valuable Evidence | Cannot Be Replaced By |
| --- | --- | --- |
| Right `AUTO/REVIEW` choice | `ShippingPolicyTests` with 20,000/20,001 | 100 `assertNotNull` checks on receipt |
| Command calls carrier accurately | `@ApplicationModuleTest` real service + boundary mock + `then(...).should(...)` | Mocking `ShippingService` itself |
| Accurate source event | `PublishedEvents` type + ID + count + payload | `contextLoads()` or unasserted `ofType(...)` |
| Async consumer processed | Bootstrap real consumer, `Scenario` awaiting event/state + terminal verification | Presence of source event |
| Committed to DB | Real repository/JDBC, query after transaction completes | `verify(repository).save(...)` |
| Carrier/provider idempotency | Adapter integration, lost-ACK retry with same key, inspect target side effects | `verify(mock, times(1))` on a single call |
| No module boundary violations | `ApplicationModules.verify()` in dedicated gate | Code coverage even at 100% |

**Do not cram every piece of infrastructure into one module test.** Claims outside a test's scope should be marked **“not yet proven at this tier”** and delegated to the right integration test. That is far more trustworthy than renaming a module test “end-to-end” or adding Mockito verifications for false completeness.

### When Waiting for Completion, Do Not Assert State Immediately After Publish

For a `notification` consumer receiving `ShipmentDispatched` after commit or asynchronously, an extended scenario may be needed:

```java
// Blueprint: use only once a real notification module,
// NotificationRecorded(UUID shipmentId), transaction manager,
// and @ApplicationModuleTest(extraIncludes = "notification") exist.
scenario.publish(new ShipmentDispatched(id, 1_000, "TRACK-42"))
        .andWaitAtMost(Duration.ofSeconds(5))
        .forEventOfType(NotificationRecorded.class)
        .matching(e -> e.shipmentId().equals(id))
        .toArriveAndVerify(e ->
                assertThat(e.shipmentId()).isEqualTo(id));
```

This is an **integration blueprint** and cannot run with the minimal section 4 project alone. `Scenario.publish(...)` uses **an event as stimulus**, bypassing `ShippingService.dispatch(...)` logic; to verify the whole use case, use `scenario.stimulate(() -> service.dispatch(...))` with proper dependencies and transactions. `toArriveAndVerify(...)` is the terminal operation executing the scenario and failing if no matching event arrives; never stop at `forEventOfType(...)` assuming verification ran.

**Transaction caution:** `Scenario` executes stimuli in its own transaction to trigger transactional listeners. Side effects committed inside a scenario are not automatically rolled back with the test method, requiring explicit cleanup; async listeners may also outlive timeouts. This mechanism does not prove brokers/emails/carriers succeeded externally.

### When Tests Touch Databases

Never use a mock repository to push service line coverage up and claim rollback is tested. For the claim **“if DB write fails, no `ShipmentDispatched` is emitted”**, a properly tiered scenario requires:

```text
GIVEN: real JDBC/JPA repository, isolated test schema,
       fresh shipmentId, valid input
WHEN : service opens transaction, INSERTs, then hits rollback-forcing error
THEN : after transaction finishes, DB query finds no row
       AFTER_COMMIT listener does not execute
       no matching external message on broker (if claim includes it)
```

Note that `@Transactional` placed directly on a test method usually rolls back the test-managed transaction; queries inside that transaction **do not prove real commits**. Never use `assertTimeoutPreemptively(...)` around tests needing test-managed transactions because it can run on another thread, breaking rollback expectations. Verify transactions where real code executes instead of inflating coverage with a transactionless mock.

## 9. Red-Control and Mutation: Checking **Test Sensitivity**

A practical way to separate valuable tests from “coverage padding” is intentionally breaking one postcondition, running the tests, and reverting. This is **red-control**, not a suggestion to ship bugs.

### Mutation Matrix for the `shipping` Example

| Intentional Mutation | Test That Must Turn Red | Why Red? |
| --- | --- | --- |
| `weightGrams > 20_000` → `>= 20_000` | `ShippingPolicyTests` case 20,000 | Wrong threshold |
| Remove `carrier.book(...)` and return static tracking | `eligibleShipmentBooksExactlyOnce...` | Port interaction never happens |
| Save `ShipmentRecord` as `REVIEW_REQUIRED` on AUTO branch | Positive module test | State and receipt/event inconsistent |
| Omit `ShipmentDispatched` | Positive module test | `singleElement()` fails due to missing event |
| Publish event with wrong tracking code | Positive module test | Event payload assertion fails |
| REVIEW branch still calls carrier | Heavy shipment test | `verifyNoInteractions(carrier)` fails |
| Catch and swallow `CARRIER_UNAVAILABLE` and return success | Carrier failure test | Wrong exception contract and side effects |
| Accept blank tracking | Empty-tracking test | `assertThrowsExactly` no longer matches |
| Remove `DUPLICATE_SHIPMENT` guard | Sequential duplicate test | Extra booking or wrong exception |

**Execution workflow:**

1. **Green:** Run the claim-protecting testcase and confirm it is **genuinely selected**, not skipped.
2. **Mutate:** Flip **one** condition/side effect (e.g., `>` to `>=`) on a test branch.
3. **Red:** The test must fail at the **claim-related assertion**, not merely fail Spring context startup.
4. **Restore:** Revert the change and re-run; it must stabilize green.
5. **Record:** Document claim, mutation, detecting test, outcome, and remaining untested scenarios in reviews or the evidence ledger.

If a mutation **survives** because it is semantically equivalent, do not automatically declare tests weak; classify *equivalent mutants* appropriately. If a mutation is “killed” only by context errors or random timeouts, never count it as strong business proof. Mutation score is a **secondary signal**, not a score to maximize regardless of semantics.

### Distinguishing Failure Types to Avoid Wrong Optimization

| Outcome When Mutating | Possible Meaning | Action |
| --- | --- | --- |
| Contract assertion fails | Test genuinely protects this claim | Keep testcase and mutation rationale |
| Compile failure | Mutation produced invalid code | Do not count as business oracle test |
| Spring context/bootstrap failure | Likely wiring/config issue, not outcome | Re-evaluate mutation and test setup |
| Unstable timeout | Likely flaky or async race | Fix synchronization, don't “score points” |
| Test stays green despite wrong behavior | **Evidence gap** | Add assertions/fixtures on the exact branch |
| Test stays green due to equivalent mutation | Not necessarily a gap | Classify as equivalent, skip ceremonial tests |

### Fewer Assertions with Stronger Fault-Catching Power

Suppose you only have time to add **one** testcase: testing `weight=20_001` requiring review **without calling the carrier** is usually far more valuable than 20 tests asserting `receipt != null` across valid weights. The reason is not “less test code,” but that the review test protects a **critical decision and external side effect**. That is how an engineering team optimizes its time without chasing arithmetic coverage.

## 10. CI Quality Gate: Coverage Metrics Are **Guardrails**, Not the Destination

A useful pipeline combines **multiple complementary evidence types**:

```mermaid
flowchart TD
    PR[Pull request] --> A["Architecture: ApplicationModules.verify()"]
    A --> U["Unit policy: threshold and validation"]
    U --> M["Module behavior: state, port, event, negative paths"]
    M --> I["Integration when real DB/provider/consumer exist"]
    I --> C["JaCoCo + JUnit XML + mutation/red-control evidence"]
    C --> Q{Do critical contracts have oracles?}
    Q -->|Missing| B["Add tests or record risk decision"]
    Q -->|Sufficient| R["Mandatory quality gates all green"]
```

### JaCoCo: Configure Properly, Interpret Accurately

With Gradle Kotlin DSL having Java enabled and running JUnit Platform, you can generate an **XML report** for CI aggregation alongside an **illustrative** branch coverage threshold:

```kotlin
plugins {
    java
    jacoco
}

tasks.test {
    useJUnitPlatform()
}

tasks.jacocoTestReport {
    dependsOn(tasks.test)
    reports {
        xml.required.set(true)
        html.required.set(true)
    }
}

tasks.jacocoTestCoverageVerification {
    dependsOn(tasks.test)
    violationRules {
        rule {
            limit {
                counter = "BRANCH"
                value = "COVEREDRATIO"
                minimum = "0.65".toBigDecimal()
            }
        }
    }
}

tasks.named("check") {
    dependsOn(
        tasks.jacocoTestReport,
        tasks.jacocoTestCoverageVerification
    )
}
```

**Important caveats:**

- `0.65` is purely an **example threshold**, not a universal standard or a score measured on any repo.
- The rule applies to the **entire class set read by the JaCoCo verification task**, not automatically **only module `shipping`**. For per-module quality gates, filter `classDirectories` or aggregate results using verified module mappings.
- `jacocoTestReport` and `jacocoTestCoverageVerification` are **not dependencies of `check` by default**: the snippet wires them explicitly.
- When using `integrationTest` or separate source sets, `test`'s default report **does not automatically include execution data from other tasks**. Never compare ratios across mismatched scopes.
- **Raising a threshold** from 65% to 90% does not turn weak tests into strong tests. It can incentivize meaningless cases if not paired with contract reviews.

### Architecture Gate Guards a Different Contract Class

File `src/test/java/com/example/shop/ModuleArchitectureTests.java`:

```java
package com.example.shop;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

@Tag("architecture")
class ModuleArchitectureTests {

    @Test
    void modulesRespectDeclaredBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` checks architectural rules enforced by Spring Modulith (cycles, internal access, declared `allowedDependencies`). It cannot know `shipping` must choose REVIEW at 20,001 grams, that the carrier must receive the right destination, or that events need matching tracking codes. Therefore, **architecture gates and behavioral tests must run together**.

### Avoiding “Green Builds with 0 Tests”

A build can appear green when CI filters select an empty test group. For mandatory stages:

1. Inspect JUnit XML or test reports and require **executed testcase count > 0** for each planned critical group (unit/module/architecture/integration).
2. Track `skipped`, `aborted`, and `@Disabled` counts; never treat “discovered” as “executed.”
3. Ensure assertion failures cause **test task exit codes and required CI checks to fail**.
4. Keep failure logs and test names clear to pinpoint broken contracts rather than merely reporting “coverage dropped 1.2%.”
5. When using tags, understand how filters behave: a job running `shipping & !integration` will drop a test carrying **only** `@Tag("architecture")` unless a dedicated stage runs it.

Never assume every Gradle/Maven version fails automatically when a filter selects 0 testcases; **test-count guards must be built for the actual runner**.

### Focused Reporting Table

| CI Report Component | Example of Useful Content |
| --- | --- |
| Branch coverage | `shipping`: 78% across **unit + module tests** *(hypothetical)* |
| Protected critical claims | Validation, threshold, positive booking, carrier fail, review, tracking, sequential duplicate |
| Missing contracts | Concurrent same `shipmentId`; lost provider ACK; SQL rollback; async consumer |
| Red-control proof | Mutation `>` to `>=` caught by `ShippingPolicyTests` |
| Module architecture | `ApplicationModules.verify()` gate executed and passed |
| CI execution | Counts of executed, skipped, and test tasks in report scope |

This is an **illustrative report sample**, not results measured on a repository. Good reports always separate “proven” from “untested”; that prevents hiding high-risk side effects behind a single aggregate score.

## 11. Review Process, Exercises, and Checklist Against Meaningless Coverage

### Reviewing a Testcase with Six Questions

| Question | Passing Sign |
| --- | --- |
| **1. Which contract?** | Test name identifies a concrete behavior, threshold, or postcondition |
| **2. Right stimulus?** | Test invokes real service/policy, not just a stubbed mock of itself |
| **3. Which oracle?** | Assertions verify result/state/boundaries/events, not just `isNotNull()` |
| **4. Where does it fail if broken?** | Has a matching mutation/red-control and explainable failure |
| **5. Right scope?** | Module test does not pretend DB/broker/provider/consumer were verified |
| **6. Does CI execute it?** | Positive test count, not skipped, and failures block merges |

If **even one** of conditions 1–4 is missing, never mark “critical contract covered” just because JaCoCo rose. If conditions 5–6 are missing, local results may pass without actually protecting the system or pull requests as intended.

### Hands-On Exercises

1. **Coverage-padding tests:** Write 10 testcases calling `ShippingPolicy.decide(...)` with `weight=1000` and `notNull` assertions. Flip `>20_000` to `>=20_000`; explain why the suite still passes. Then replace them with threshold tests.
2. **Over-mocking:** Mock `ShippingService` directly and assert the stubbed return value. Delete production code on a test branch and observe why the mock test stays green.
3. **Broken events:** Remove `events.publishEvent(new ShipmentDispatched(...))`. Identify which `singleElement()` assertion fails; is calling `PublishedEvents.ofType(...)` alone sufficient?
4. **Mapping error:** Publish `trackingCode="WRONG"` even though the carrier returned `"TRACK-42"`. Compare a test checking only `hasSize(1)` against one asserting payload fields.
5. **Review branch:** Let `service.dispatch(...)` call `carrier.book(...)` for `weight=20_001`. Identify the `verifyNoInteractions` test that turns red.
6. **Carrier down:** Keep the right exception, yet save `DISPATCHED` before throwing. Does a test using only `assertThrows` catch the side-effect bug?
7. **Empty tracking:** Remove tracking validation. Confirm `emptyTrackingCodeIsNotAValidDispatch` fails and explain why `receipt!=null` is weak.
8. **Idempotency:** Fire two **concurrent** requests with the same ID using a barrier. Expose the race in `findById → carrier.book → save`, and propose durable dedup/idempotency keys/compensation. Never use sequential tests to claim concurrency is solved.
9. **Right layer:** Add a real transactional repository; verify rows after commit/rollback. Contrast assertions on mock `save(...)` against post-transaction database queries.
10. **Architecture:** Make `shipping` import a class in `carrier.internal` and run `ApplicationModules.verify()`. Why can `@MockitoBean` booking tests fail to catch this if CI filters out the architecture gate?
11. **CI zero-test:** Intentionally configure a nonexistent tag filter and inspect test counts in JUnit XML. Fix CI so pipelines never pass when critical tests are dropped.
12. **Real PR review:** For every new testcase, document **claim – stimulus – oracle – mutation – test tier**. Prune tests that merely repeat assertions without improving regression detection.

### Pre-Merge Checklist

| Criterion | Satisfied When |
| --- | --- |
| Not adding tests merely to inflate run counts | Every case guards a meaningful branch or claim |
| Subject under test is never mocked | Real service, mocks strictly at proper boundaries |
| Validation/boundaries verified | Below–at–above threshold inputs and negative paths |
| Test fails if command skips required side effects | Assertions on result/state/port/event by correlation ID |
| Test fails if prohibited side effects occur | `verifyNoInteractions`, zero state/events on rejection paths |
| Callbacks that might skip are guarded | Assert presence/cardinality before `ifPresent/forEach` |
| Independent test state | Unique UUIDs, clear fixtures, cleanup even on assertion failure |
| Mock-only tests never labeled integration | DB/broker/provider evidence comes from real infra tests |
| Meaningful mutations caught by tests | Red at exact assertion, green again after restore |
| JaCoCo scope explicitly stated | Clear which unit/module/integration tasks feed execution data |
| CI runs sufficient tests | Execution count > 0, no accidental skips |
| Architecture gate mandatory | `ApplicationModules.verify()` never dropped by tag filters |

**Remember:** *Coverage is a map of traversed code, not a certificate of behavioral correctness.* To avoid optimizing with low-value tests, tie each test to a **risk-bearing contract, observable postconditions, and a faulty-change probe that turns the test red**. Use `@ApplicationModuleTest` and `PublishedEvents` to verify modules at the right scope, add DB/consumer/provider integration when claims require it, and keep both the **architecture gate and test-execution guard** active in CI.

### References

- [JaCoCo — Coverage Counters and Limits of Each Metric](https://www.jacoco.org/jacoco/trunk/doc/counters.html)
- [Gradle — The JaCoCo Plugin, Reports, and Coverage Verification](https://docs.gradle.org/current/userguide/jacoco_plugin.html)
- [JUnit Jupiter — Parameterized Tests](https://docs.junit.org/current/writing-tests/parameterized-classes-and-tests.html)
- [JUnit Jupiter — Assertions.assertAll](https://docs.junit.org/current/api/org.junit.jupiter.api/org/junit/jupiter/api/Assertions.html)
- [Spring Modulith 1.4 — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/1.4/testing.html)
- [Spring Modulith 1.4 — Testing Published Events](https://docs.spring.io/spring-modulith/reference/1.4/events.html)
- [Spring Modulith 1.4 API — ApplicationModuleTest](https://docs.spring.io/spring-modulith/docs/1.4.0/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Framework — TestContext Transaction Management](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html)
