# What Evidence Is Needed to Say a Module Is Verified?

In a Spring Modulith application, the statement "the `orders` module has been verified" sounds clear, yet in reality **lacks enough information**. Verified against which criteria? On which code revision? Which tests ran? Did they check dependency boundaries, behavior, and integration, or merely confirm that the Spring context booted?

A meaningful conclusion must come with **reproducible evidence**: clear criteria, corresponding verifications, execution results on a specific code revision, environment scope, and uncovered risks. This lesson focuses on how to collect, read, and evaluate that evidence.

This lesson belongs to the **Introduction** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. In this topic, we build skills in verifying architectural boundaries with `ApplicationModules` and dependency rules, testing module behavior with `@ApplicationModuleTest`, testing events, databases, and integrations, and combining results into a **CI quality gate** to prevent invalid dependencies and regressions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **structural verification evidence** from **behavioral and integration testing evidence**.
2. Explain why a green test, a high coverage number, or a successful application startup is **not enough** to conclude an entire module is right.
3. Design a traceability table linking **requirement → risk → verification → result → limitations** for an application module.
4. Collect evidence from `ApplicationModules.of(...).verify()`, `@ApplicationModuleTest`, `PublishedEvents`, and related integration tests.
5. Determine when to add tests for transactions, databases, consumers, idempotency, or cross-module flows.
6. Put mandatory checks into CI and read results accurately: which tests ran, which were skipped, which code revision was tested, and which environment was used.

## 2. "Verified" Is a Scoped Statement

No single check can prove every property of a module. It is more accurate to state:

> At commit **X**, under test configuration **Y**, architectural rules **A** and behavioral/integration scenarios **B** executed and passed; scopes **C** have not yet been verified.

For example:

- "At the current commit, `ApplicationModules.verify()` confirms no cyclic dependencies, internal API references, or `allowedDependencies` violations under the detected module model."
- "`orders` publishes one `OrderPlaced` for valid orders and emits no event for invalid quantities, per the executed `@ApplicationModuleTest` cases."
- "Consumer `inventory` handles duplicate delivery of the same event without creating duplicate reservations, verified against test PostgreSQL and a unique constraint."
- "The HTTP ordering–inventory flow succeeded in the test context; production broker readiness is outside this verification scope."

These statements specify **targets, conditions, evidence, and limitations**. By contrast, "thoroughly tested," "95% coverage," or "green pipeline" does not reveal which properties of the module were actually proven.

### 2.1. Three States Not to Equate

| State | What can be asserted | What cannot yet be inferred |
|---|---|---|
| **Test exists** | Test code or test scenario description exists | That the test ran, can run, or checks the right requirement |
| **Test ran and passed** | Assertions executed in that run reported passing | That tests cover all critical cases or hold outside that environment |
| **Contract has solid evidence** | Clear link from requirement to test and result, with explicit scope | That every bug or future risk has been eliminated |

An empty test like the following can also turn green:

```java
@Test
void orderModuleIsCorrect() {
    // No assertions or verification actions.
}
```

Therefore, **green means something only when you know exactly what was verified**.

## 3. Five Evidence Groups to Examine

A typical module in a modular monolith carries multiple concurrent contracts:

| Evidence group | Primary question | Example result |
|---|---|---|
| **1. Module architecture** | Does the module honor API boundaries and dependency rules? | `ApplicationModules.verify()` passes on the right root package |
| **2. Internal behavior** | Do use cases handle valid inputs, invalid inputs, and edge cases properly? | Unit tests and `@ApplicationModuleTest` with concrete assertions |
| **3. Events and integration contracts** | Does the event carry the right payload, do producer/consumer handle it properly, and how are errors handled? | `PublishedEvents`, consumer tests, `Scenario`, or integration tests |
| **4. Data and infrastructure** | Do persistence, transactions, constraints, and concurrency meet requirements? | Integration tests with matching database, migrations, and config |
| **5. Automation and traceability** | Is evidence tied to tested code and enforced in CI? | Pipeline status, test reports, commit SHA, lists of run and skipped tests |

Not every module needs the exact same test count. A pure computation module may not use a database or events. A module coordinating financial transactions may require additional transaction, timeout, and retry tests. What matters is **documenting why each verification is included or omitted based on the module's responsibilities and risks**.

## 4. First Evidence: Module Model and Valid Dependency Boundaries

### 4.1. You Must Identify Which Module Is Being Verified

Suppose a Spring Boot application has this layout:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderService.java
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderPlaced.java
│   └── internal
│       └── OrderRepository.java
├── inventory
│   ├── package-info.java
│   ├── InventoryStatus.java
│   └── internal
│       └── ReservationRepository.java
└── payments
    ├── PaymentService.java
    └── internal
        └── PaymentRepository.java
```

Under default detection, direct subpackages beneath `com.acme.shop` are candidate application modules. Types in each module's root package form its conventional public API; types in subpackages such as `orders.internal` are internal unless exposed via a named interface or corresponding configuration.

Trustworthy **architectural evidence** must confirm:

- The application's root package is specified properly and expected modules are actually detected.
- Types/APIs are exposed intentionally; internal implementations are not directly used by consumers.
- Desired dependency rules are modeled, for example via `allowedDependencies`.
- Verification runs against current code and yields traceable results.

Do not look at a green `verify()` run and assume every expected package was detected as a module. If the model is misconfigured, part of the codebase may fall outside verification scope while the team believes it is protected.

### 4.2. Mandatory Baseline Test

In package `com.acme.shop`:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesDeclaredModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.of(ShopApplication.class)` builds the application's module model; `verify()` enforces the architectural rules supported by Spring Modulith. Typical violations to catch include cyclic dependencies, references to internal types, and violations of `allowedDependencies`.

Example dependency-direction declaration in `inventory/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.acme.shop.inventory;
```

And exposing the `events` named interface of `orders`, in `orders/events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

Thus `inventory` is designed to reference contracts belonging to `orders::events`; it must not arbitrarily call `orders.internal.OrderRepository`.

### 4.3. Evidence to Record After Running

A concise record giving reviewers full context:

| Property | Content to record |
|---|---|
| Verification input | `ShopApplication.class`, module detection config, and dependency policy |
| Verification test | `ModuleArchitectureTests.verifiesDeclaredModuleBoundaries` |
| Code revision | Commit SHA or CI run revision |
| Outcome | PASS/FAIL, plus detailed report if violations were found |
| Scope | Boundaries and type relationships within Spring Modulith's analyzed model |
| Limitations | Does not confirm beans run, data committed, or all dynamic dependencies checked |

During gate setup, you can introduce an intentional violation to confirm the mechanism genuinely catches faults: have a class in `inventory` reference a `public` type in `orders.internal` via a field or constructor parameter. Java may compile, yet `verify()` must report a boundary violation. Once the reference is removed, the gate must return to passing.

**Never leave an intentional violation on the main branch.** The purpose is to validate check effectiveness during initial setup or when suspecting a test is not running.

### 4.4. Green Architecture Results Do Not Prove Behavior

`verify()` can pass even if `OrderService` miscalculates prices, `OrderPlaced` omits fields, or a listener fails to update the database. Verification speaks only to the **structural properties** it is designed to evaluate. Business contracts need separate evidence.

## 5. Second Evidence: Behavior of Use Cases Inside a Module

### 5.1. Define the Contract Before Writing Tests

For the `orders` module, suppose the `place(productId, quantity)` use case has this contract:

1. `productId` must not be `null`.
2. `quantity` must be greater than 0.
3. For valid inputs, return an `orderId` and emit exactly one `OrderPlaced` containing matching data.
4. For invalid inputs, throw an appropriate exception and emit no `OrderPlaced`.

This is an **illustrative request-handling contract** without order persistence or transactions yet. If real business rules define "order placed" as post-commit, add persistence and align event semantics accordingly.

Public event definition in `orders.events`:

```java
package com.acme.shop.orders.events;

import java.util.UUID;

public record OrderPlaced(
    UUID orderId,
    UUID productId,
    int quantity
) {}
```

Illustrative use case:

```java
package com.acme.shop.orders;

import com.acme.shop.orders.events.OrderPlaced;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final ApplicationEventPublisher events;

    public OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    public UUID place(UUID productId, int quantity) {
        if (productId == null || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order item");
        }

        UUID orderId = UUID.randomUUID();
        events.publishEvent(
            new OrderPlaced(orderId, productId, quantity)
        );
        return orderId;
    }
}
```

### 5.2. Producing Evidence with @ApplicationModuleTest

Place the test in package `com.acme.shop.orders`:

```java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.acme.shop.orders.events.OrderPlaced;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderModuleTests {

    @Autowired OrderService orders;

    @Test
    void publishesExpectedEvent(PublishedEvents events) {
        UUID productId = UUID.randomUUID();

        UUID orderId = orders.place(productId, 2);

        assertThat(events.ofType(OrderPlaced.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.orderId()).isEqualTo(orderId);
                assertThat(event.productId()).isEqualTo(productId);
                assertThat(event.quantity()).isEqualTo(2);
            });
    }

    @Test
    void rejectsNonPositiveQuantity(PublishedEvents events) {
        assertThatThrownBy(
            () -> orders.place(UUID.randomUUID(), 0)
        ).isInstanceOf(IllegalArgumentException.class);

        assertThat(events.ofType(OrderPlaced.class)).isEmpty();
    }

    @Test
    void rejectsMissingProductId(PublishedEvents events) {
        assertThatThrownBy(() -> orders.place(null, 2))
            .isInstanceOf(IllegalArgumentException.class);

        assertThat(events.ofType(OrderPlaced.class)).isEmpty();
    }
}
```

These tests contain **concrete assertions**: matching ID, matching product, matching quantity, and zero events on invalid inputs. `@ApplicationModuleTest` boots a Spring TestContext focused on `orders`, while `PublishedEvents` lets us observe events published during the test.

To read the evidence accurately, state explicitly:

- **Verified:** Spring can construct relevant beans in test scope, the use cases above behave as asserted, and the producer emits expected events.
- **Not verified:** order database persistence, transactions, whether consumers processed the event, or whether delivery recovers after failure.

### 5.3. Criteria for Evaluating the Quality of the Test Itself

| Evaluation question | Weak test | Test producing stronger evidence |
|---|---|---|
| Does it observe outputs? | Calls `orders.place(...)` with no assertions | Asserts `orderId`, payload, and event count |
| Does it test failure cases? | Happy path only | Covers `null`, invalid quantity, and zero emitted events |
| Does it use stable data? | Relies on records from previous runs | Generates isolated IDs/fixtures per test |
| Do assertions actually execute? | `@Disabled` test or unreachable branch | Test report shows executed and unskipped |
| Does it confuse test goals? | Infers consumer success from producer test | Adds separate consumer/integration tests |

A test that only autowires `OrderService` and checks `assertThat(orders).isNotNull()` proves **the context has the bean**, not that the use case implements business rules properly.

## 6. Third Evidence: Event Contracts Between Producer and Consumer

In Spring Modulith, events are a common coordination mechanism between modules. Yet three verification stages must be distinguished:

```mermaid
flowchart LR
    P["1. Producer published<br/>the right event"] --> D["2. Consumer received<br/>and processed it"]
    D --> C["3. Persisted outcome<br/>committed properly"]
```

`PublishedEvents` provides evidence for the **publish** stage. Consumer or integration tests verify the **processing** stage. Confirming the **commit** stage usually requires database and transaction tests.

### 6.1. Evidence from the Producer

Verify that:

- The event has the right type and suitable business meaning.
- The payload carries accurate IDs, data fields, and boundary values.
- Emission count matches each use case.
- No event is emitted when the operation must be rejected.
- Publication timing matches business semantics (before or after commit, if relevant).

The `OrderPlaced` example in Section 5 only shows that the illustrative use case accepted input and published an object. Do not treat that test as proof of a **durably saved order** when the sample code has no transactions.

### 6.2. Evidence from the Consumer

Suppose `inventory` listens to `OrderPlaced` and reserves product quantities. A consumer test must verify **business outcomes**, such as:

1. With 10 items in stock, an event requesting 2 items creates a corresponding reservation.
2. With insufficient stock, the system responds per agreed rules: reject, pend, or emit a result event.
3. On redelivery with the same `eventId` or idempotency key, no unintended extra reservation is created.
4. On a mid-processing failure, state and retry behavior satisfy consistency requirements.

A test checking only "the listener has a method accepting `OrderPlaced`" is insufficient. Tests must observe **record counts**, **stock quantities**, **outcome events**, or appropriate external state.

### 6.3. Asynchrony and Observation Timing

When listeners run asynchronously or post-commit, the producer can finish before the consumer does. Tests must await an observable state or resulting event; `Scenario` in Spring Modulith Test expresses stimulus, wait, and outcome verification.

The snippet below is **illustrative pattern code** because it assumes `OrderAccepted`, `StockReserved`, and matching listeners already exist:

```java
@Autowired Scenario scenario;
@Autowired ApplicationEventPublisher publisher;

@Test
void waitsForStockReservationResult() {
    UUID orderId = UUID.randomUUID();

    scenario
        .stimulate(() -> publisher.publishEvent(
            new OrderAccepted(orderId)
        ))
        .andWaitForEventOfType(StockReserved.class)
        .matching(StockReserved::orderId, orderId)
        .toArriveAndVerify(event ->
            assertThat(event.orderId()).isEqualTo(orderId));
}
```

This provides evidence that **the outcome event arrived** when the test runs with the right configuration and observation criteria. It still must be paired with database checks if the contract requires committed reservations.

Do not replace condition-based waiting with arbitrary `Thread.sleep(...)`; sleep-based tests can pass or fail randomly depending on CI load.

### 6.4. Attention to Event Processing Reliability

If the application uses `@ApplicationModuleListener` to handle events post-commit in a separate transaction, write tests that explicitly reflect transaction boundaries. Spring Modulith also offers a configurable event publication registry to track and reprocess publications. However, do not treat an annotation or registry as an "exactly once" guarantee for every business side effect.

A reliable event contract must define **idempotency**, **retries**, **behavior on consumer failure**, and **final state**. Evidence for these requirements generally lives in integration tests, not solely in producer unit tests.

## 7. Fourth Evidence: Databases, Transactions, and Real Integration

Storage constraints are hard to prove with mocked repositories. For example, an inventory consumer might call `repository.save(...)` once in a unit test, yet production still inserts two reservations due to a missing unique constraint, or oversells stock due to a race condition.

### 7.1. Properties to Verify When a Module Owns Data

| Property | Risk if untested | Appropriate evidence |
|---|---|---|
| Mappings and migrations | Valid JPA class yet mismatched table/columns | Tests initializing schema and running CRUD against a test DB |
| Constraints | Duplicate or invalid rows still persist | Tests triggering unique/check/foreign-key constraints |
| Transactions | Mid-flow errors leave partial data | Commit/rollback tests matching real transaction boundaries |
| Concurrency | Concurrent orders oversell shared stock | Integration tests with concurrent transactions and locking/isolation |
| Durable idempotency | Replayed event creates duplicate reservations | DB replay tests, idempotency keys, and state assertions |
| Failure recovery | Producer commits while consumer fails | Tests of publication tracking, retries, and compensation policies |

### 7.2. Why Is Testcontainers Useful?

Testcontainers can spin up PostgreSQL, MySQL, or matching infrastructure for integration tests, testing SQL, transactions, constraints, and isolation far closer to production than fake repositories.

However, **using Testcontainers is not by itself quality evidence**. Tests still need to:

- Prepare proper schemas/migrations.
- Seed independent test data.
- Trigger behavior through the intended contract.
- Assert state **after observed transactions have completed**.
- Exercise at least one failure scenario tied to a critical risk.

For instance, if inventory must forbid two reservations for the same `orderId`, stronger evidence comes from a test attempting to insert two reservations with the same key and verifying only one valid reservation commits via the unique constraint or idempotency mechanism.

### 7.3. Do Not Confuse Test Transactions with Production Transactions

In Spring Test, `@Transactional` on a test method typically rolls back the test transaction when the test ends. A listener executing in a different transaction may not see uncommitted data or may execute at a different time.

Therefore, "test passed inside an enclosing transaction" is insufficient to confirm a **publish → commit → listener → commit** chain works in production. When commit boundaries are part of the contract, structure transactions and observation timing accordingly.

## 8. Fifth Evidence: An Externally Observable Integration Flow

Even when architecture and module tests pass, HTTP entry points or integration wiring can still fail:

- A controller maps the request incorrectly.
- Validation or serialization differs from the API contract.
- A security filter blocks a valid flow.
- Configuration misses a bean or activates the wrong profile.
- An event is emitted, yet the required consumer is absent from the context.
- An API returns "success" before the system reaches the state promised by the product.

In Spring Boot, combine `@SpringBootTest` with `MockMvc` to test an HTTP flow inside the JVM, or use `RANDOM_PORT` and an HTTP client to test over the test server's network stack.

What matters is **observing outputs outside module boundaries**: HTTP status codes, response payloads, data state, or resulting events of the ordering flow.

| Test example | What is actually proven | Limitations |
|---|---|---|
| `MockMvc` returns HTTP 200 | Spring MVC route/controller handles tested inputs | Does not guarantee consumers ran or data committed |
| `MockMvc` + reading reservation after request | HTTP flow and consumer in same test context yield asserted state | No real socket/network; DB may be in-memory |
| `RANDOM_PORT` + test DB | HTTP flow over server and persistence under test config | Does not guarantee identical production broker, cloud, or infra |
| End-to-end on staging | Behavior across deployed selected components | Reflects only that specific run's state and configuration |

Words like "system test" or "end-to-end test" in filenames do not make evidence stronger by themselves. Inspect **which components actually executed** and **which conditions were actually asserted**.

## 9. Test Execution Evidence: Tie Results to Code Revisions

To say "in this version the module is verified," you need at least:

- The commit or revision tested.
- Build tool, JDK, and Spring Boot/Spring Modulith versions per project configuration.
- Exact test commands or tasks executed by CI.
- Outcomes of mandatory architecture, module, and integration/system tests.
- Counts of executed tests, failures, skipped tests, and reasons for skipping.
- Test infrastructure config: database, profiles, broker, and migrations if applicable.
- Retrievable test reports/logs from that CI run.

Typical commands when projects use wrappers:

```bash
# Maven Wrapper: runs tests configured in the test phase
./mvnw test

# Maven verify: runs phases up through verify and configured plugins
./mvnw verify

# Gradle Wrapper: runs the configured test task
./gradlew test
```

Do not assume `./mvnw verify` or `./gradlew test` always runs every integration test: that depends on plugins, source sets, and task configuration. A quality gate has value only when **required tests actually execute**.

### 9.1. Green CI Lacking Evidence: Four Examples

1. **Architecture tests excluded:** pipeline passes while `ApplicationModules.verify()` never ran.
2. **Integration tests skipped:** no database provisioned, so the job runs unit tests only.
3. **Context-load-only tests:** Spring boots cleanly, yet no business contracts are asserted.
4. **Stale commit results:** pipeline passed on an earlier revision while the current pull request added a new dependency.

Therefore, green status must be cross-checked against executed test lists, commit revision, and environment scope.

### 9.2. Organizing Minimal CI Evidence

```mermaid
flowchart TD
    PR["Commit / Pull request"] --> A["Architecture test<br/>ApplicationModules.verify()"]
    PR --> M["Module test<br/>@ApplicationModuleTest"]
    PR --> I["Event / Database integration"]
    PR --> S["System / API test"]
    A --> G{"All required checks pass?"}
    M --> G
    I --> G
    S --> G
    G -->|Yes| R["Review results and scope"]
    G -->|No| F["Block merge; investigate"]
```

With GitHub Actions, GitLab CI, or other CI systems, teams can archive JUnit XML/test reports and build logs for reviewer inspection. Required checks must be enforced via branch protection or merge rules; if they only display statuses without blocking merges, they are merely signals, not an effective quality gate.

## 10. Traceability Matrix: From Contracts to Evidence

A **traceability matrix** prevents writing many tests while overlooking critical contracts. Below is a template for `orders` and `inventory`.

| ID | Contract / risk | Verification | Passing evidence | Limitations to note |
|---|---|---|---|---|
| ARCH-01 | Do not use other modules' internal packages | `ModuleArchitectureTests` | `verify()` PASS | Dynamic dependencies outside analysis scope |
| ARCH-02 | No module cycles; honor `allowedDependencies` | Same architecture test | PASS with accurate module model | Config/module detector must be accurate |
| ORD-01 | Reject quantity equal to 0 | `OrderModuleTests` | Exception thrown and zero events emitted | Database not yet verified |
| ORD-02 | Event carries right orderId/productId/quantity | `OrderModuleTests` + `PublishedEvents` | Single event with expected payload | Consumer not yet confirmed |
| INV-01 | Receiving `OrderPlaced` creates valid reservation | Consumer module/integration test | Correct stock/reservation state | Depends on storage type in test |
| INV-02 | Redelivery does not create duplicate reservation | DB integration test with idempotency key | Single durable effect after two deliveries | Concurrent delivery needs dedicated case |
| TX-01 | Failing consumer leaves no partial records | Transaction integration test | Commit/rollback follows rules | Tested on specified DB and config |
| API-01 | HTTP order placement produces required state | System/API test | Asserted response and state | Test environment may differ from production |
| CI-01 | All mandatory tests run on latest commit | CI pipeline + reports | Required checks pass with no unplanned skips | Must maintain branch protection and job config |

This table is a **verification plan template**, not a claim that these tests have already run in a real project. When using it, replace test names, reports, and outcomes with data from actual CI runs.

A strong matrix lets every major requirement trace back to test code, test execution, and outcome—while surfacing **unverified** items for prioritization.

## 11. Negative Evidence: Can You Prove Tests Will Catch Bugs?

A test suite can stay perpetually green because it never runs or its assertions are too weak. Beyond happy paths, try introducing **controlled fault injections** in a development environment:

| Intentional fault | Expected failing test | If still green, inspect what? |
|---|---|---|
| Make `inventory` reference `orders.internal.OrderRepository` | Architecture test | Module detector, type dependency scope, whether test actually ran |
| Change validation to accept quantity 0 | Module behavior test | Missing boundary cases, skipped tests, weak assertions |
| Emit `OrderPlaced` with wrong quantity | Producer event test | Does it assert payload or only event type? |
| Let consumer create duplicate reservation on replay | Idempotency integration test | Does it assert final records, unique constraints, counts? |
| Remove required listener configuration | Consumer/system test | Does the test actually load the consumer and observe results? |

This approach resembles **conceptual mutation testing**: if a defect is introduced and tests stay silent, evidence is missing. When practicing, make temporary violations only on a development branch or easily revertible change, and restore valid code before merging.

There is no need to apply automated mutation testing to every line of code. Prioritize architectural rules and high-risk business scenarios where a "false green" carries serious consequences.

## 12. Tailoring Evidence Depth to Module Risk

Modules carry different impact profiles, so verification intensity differs accordingly.

| Module type | Priority evidence | Rationale |
|---|---|---|
| Pure data-transformation module | Architecture tests + unit tests with thorough boundary cases | Risk lies in calculation rules and dependency direction |
| Event-publishing module | Architecture + `@ApplicationModuleTest` + payload/negative cases | Producer contracts affect many consumers |
| Async event-consuming module | Consumer/integration tests, retries, and idempotency | Behavior can execute after publisher and handle duplicates |
| Module owning critical data | Database transaction/constraint/concurrency tests | Bad commits or races corrupt data consistency |
| Cross-domain orchestrator module | Module tests + system tests for primary and error flows | Risks arise at coordination boundaries |
| Payment-related module | External contracts, idempotency, rollback/compensation, and audit checks | Financial impact and complex failure recovery |

Verification depth should follow **business contracts and failure impact**. For instance, a database-free module does not need artificial database tests just to tick all "five evidence types"; conversely, a stock-reserving module cannot rely solely on `PublishedEvents` to claim data consistency.

## 13. Module Acceptance Checklist

For each critical module, reviewers can ask:

- **Boundaries:** is the module detected properly; are public APIs, internals, and dependency policies explicit?
- **Architecture:** did `ApplicationModules.verify()` run on the target commit and report PASS?
- **Behavior:** do critical use cases have explicit assertions for valid, invalid, and edge cases?
- **Events:** has the producer been checked for type, payload, and emission count; has the consumer been checked for resulting state?
- **Data:** are commit/rollback, constraint, idempotency, and concurrency requirements tested on matching infrastructure?
- **Integration:** do critical cross-module or API flows have tests observing final outcomes?
- **Reproducibility:** can you pinpoint commit revision, test command, environment, results, skipped tests, and CI reports?
- **Limitations:** are untested risks documented with explicit acceptance or follow-up priority?

This checklist is an **evaluation framework**, not a mandate that every module have every test type. If an item does not apply, record why. If an item applies yet lacks evidence, do not declare "the module is fully verified."

## 14. Hands-on Exercise: Building an Evidence Dossier for orders

**Context:** use a Spring Boot application with `orders`, `inventory`, the `orders::events` named interface, and the dependency rules presented earlier. You are tasked with certifying that a change in `orders` is eligible to pass the quality gate.

### Part A — Catalog Contracts

1. List at least four contracts: one architectural rule, two ordering behaviors, and one event contract.
2. Identify the owning module for each contract and the risk if broken.
3. Write one verifiable assertion statement per contract, avoiding vague claims like "the module works well."

### Part B — Produce Structural and Module Evidence

1. Write `ModuleArchitectureTests` calling `ApplicationModules.of(ShopApplication.class).verify()`.
2. Confirm modules and named interfaces are detected as intended.
3. Write `OrderModuleTests` with `@ApplicationModuleTest` verifying event payloads and invalid inputs.
4. Record actual test outcomes, test method names, and tested code revision.
5. Temporarily introduce a dependency into `orders.internal` to prove the architecture test turns red; then revert it.

### Part C — Produce Integration Evidence

1. Write a consumer test for `inventory` verifying the event creates one valid reservation.
2. Add a duplicate-delivery case and check final state; if using a database, verify unique constraints or idempotency keys.
3. If the consumer uses an async listener, design a test awaiting an observable outcome event or state.
4. Explicitly record which cases use fake storage, which run on a real DB/Testcontainers, and the corresponding conclusions.

### Part D — Put Evidence into CI

1. Configure CI to run architecture tests, module tests, and required integration/system tests.
2. Inspect test reports to confirm which tests actually executed, how many skipped, and any errors.
3. Link the requirement–test matrix to the CI run for the target commit.
4. Write a final scoped conclusion based on evidence, for example:

> On the verified revision, `orders` and `inventory` boundaries pass `ApplicationModules.verify()`; the order-placement use case passed valid and invalid cases, and `OrderPlaced` matched the expected payload in `@ApplicationModuleTest`. Duplicate-event handling in `inventory` was verified in [describe environment]. Scenarios [untested] remain outside current coverage.

Brackets in the template are **placeholders to fill with real results**; never treat placeholders as existing evidence.

**Completion criteria:** someone else can open the tests and CI results, see exactly which modules and requirements were checked, review environment scope, and reproduce verification when needed.

## 15. Common Misconceptions About Evidence

**"100% code coverage means the module is fully verified."** No. Coverage only measures executed code per a metric; it does not ensure strong assertions, valid module boundaries, or concurrency testing.

**"A green build means `ApplicationModules.verify()` ran."** No. The test might be skipped, excluded, or outside the CI task/phase being executed.

**"If the application starts, modules don't violate boundaries."** No. Spring can wire beans through `public` types in internal packages even when that relationship breaks Spring Modulith rules.

**"A green producer test proves the consumer handled the event."** No. `PublishedEvents` shows the event was emitted; consumers and persisted data need dedicated tests.

**"Passing H2 tests are enough to prove production PostgreSQL works."** Not necessarily. SQL dialects, migrations, constraints, isolation, or locking may differ. Use test infrastructure matching the risk to prove.

**"Saving a screenshot of a green pipeline is enough."** Insufficient without commit SHA, test names, commands, reports, and configuration scope. Screenshots give a signal yet hinder reproducibility and traceability.

**"Until every conceivable scenario is tested, you can't say anything is verified."** No need to be that extreme. You can make **accurate scoped conclusions backed by evidence** while staying transparent about remaining gaps.

## 16. Review Questions and Suggested Answers

**1. Does a passing `@ApplicationModuleTest` prove there are no cyclic dependencies between modules?**

No. Asserted behaviors can be right while module relationships remain invalid. Architectural verification such as `ApplicationModules.verify()` is required.

**2. Beyond the test name, what is needed to prove `orders` emits one `OrderPlaced`?**

An executed test triggering the use case, assertions on event count and payload, and a PASS result tied to the inspected revision.

**3. When is `PublishedEvents` insufficient?**

When you need to prove consumers processed the event or outcomes committed; you must verify business side effects, data, and transactions under realistic configuration.

**4. Why must a PostgreSQL integration test still document environment configuration?**

Because schemas, migrations, database versions, isolation levels, transactions, and test data all affect outcomes. Without environment scope, others cannot reproduce conclusions.

**5. If CI is green yet a critical integration test was skipped, has the quality gate met requirements?**

Not yet. You must determine whether that test is mandatory and why it was skipped. A quality gate must execute and evaluate committed checks.

**6. What is negative evidence?**

Intentionally introducing a controlled fault—such as importing an internal type—to verify that the corresponding check catches and reports a failure, then restoring valid code.

**7. Does every module need the exact same test suite?**

No. Verification depth must align with responsibilities, contracts, and risks. A database-free module needs no artificial DB tests; a transaction-heavy module needs appropriate commit/rollback evidence.

## Conclusion

Saying **"a module is verified"** requires more than a `BUILD SUCCESS` line. Reliable evidence must identify **the module and contracts under review**, **the verification executed**, **actual assertions and results**, **revision and environment**, and **uncovered limitations**.

In Spring Modulith, `ApplicationModules.verify()` provides evidence for **architectural boundaries and dependencies**; `@ApplicationModuleTest` and `PublishedEvents` provide evidence for **module behavior and event publication**; consumer, database, and system integration tests provide evidence for **runtime coordination and state**. When all required checks are linked to requirements and executed in a **CI quality gate**, teams can draw evidence-based conclusions about module quality and catch invalid dependencies or regressions promptly.
