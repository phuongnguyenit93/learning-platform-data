# Criteria for Choosing Tools Based on Design, Maintainability, and Environment

When isolating dependencies in Java unit tests, the first question should not be "is Mockito or EasyMock better?" but rather **"Which contract needs verification, which dependencies must be replaced, and what limits does the test execution environment impose?"** A test can use mocks skillfully yet fail to catch business bugs if it only verifies internal calls. Conversely, a simple fake may be enough to test outcomes across multiple scenarios without any mocking framework.

In greenfield projects, Mockito fits many Java unit tests well. However, legacy projects may already use EasyMock, PowerMock, JMockit, custom fakes, or tests booting a Spring context. Switching tools merely because one syntax looks shorter can raise maintenance costs and compatibility risks. This lesson proposes a decision approach grounded in **code design, maintainability, test-evidence requirements, and execution environment**.

> Core principle: **Choose the test boundary first, the test-double type second, and the library last.** Tools are a means to test contracts, not the goal of the test.

## 1. Learning Objectives

After this lesson, you can:

1. Separate decisions about **test level**, **test-double type**, and **mocking framework**.
2. Evaluate a tool using design criteria, assertion clarity, coupling, maintenance cost, and environmental constraints.
3. Choose among mocks, stubs, fakes, spies, real adapters, HTTP stubs, and integration environments for each boundary.
4. Compare Mockito, EasyMock, and selected legacy tools without treating line count as the sole metric.
5. Identify when static/constructor mocking is merely a temporary bridge while dependency injection is the sustainable direction.
6. Recognize compatibility risks with JUnit 4/5, Spring, Java runtimes, instrumentation, CI, and native images.
7. Write Java 17/JUnit Jupiter unit tests with Mockito, and rewrite a scenario using a fake or EasyMock.
8. Use a weighted decision matrix without turning subjective scores into "technical truth."
9. Plan incremental replacement of legacy tools while preserving protected business behavior.
10. Produce a testing decision that can be explained, verified, and updated when architecture or environments evolve.

## 2. Three Decisions That Must Stay Separate

These decisions are frequently conflated by mistake:

| Decision | Question to Answer | Examples |
| --- | --- | --- |
| **Test level** | What are we trying to prove? | Service logic, HTTP contract, real SQL, end-to-end flow |
| **Test double** | Which dependencies must be substituted and with what behavior? | Stub returning values, mock verifying interactions, stateful fake |
| **Tool** | Which technique/library implements it? | Mockito, EasyMock, Java fake, HTTP stub server, Testcontainers |

For example, a service validating customer IDs and adding fees does not need a real database to verify arithmetic. Mockito or a lambda stub works fine there. Yet if you need to prove SQL queries, transactions, or migrations work, mocking the repository **cannot answer that question**; you need an integration test against a compatible database.

Asking "Mockito or Testcontainers?" therefore **compares two different layers**: Mockito simulates collaborators, whereas Testcontainers runs real dependency environments in containers. The two tools **complement** each other rather than compete.

## 3. Distinguish Test Double Types Before Choosing a Library

| Type | Purpose | Illustration | Risk If Chosen Wrongly |
| --- | --- | --- | --- |
| Dummy | Fills unused parameter slots | Object merely passed through constructor | Called unexpectedly and throws |
| Stub | Returns predefined responses | `when(port.find("A")).thenReturn(...)` | Supplies overly convenient data, hiding mapping bugs |
| Fake | Working simplified implementation with state | Repository backed by `Map` | Semantics diverge from real database |
| Mock | Sets expectations on calls/side effects | `verify(mail).send(...)` | Locks tests to ordering and internal details |
| Spy | Mostly executes real methods; select calls stubbed | `spy(realObject)` | Real side effects trigger unexpectedly |

In Mockito, **a mock object can also act as a stub** when configured with `thenReturn(...)`. The terms "mock" and "stub" describe test roles, not necessarily two distinct Java types.

Good tests typically combine:

- **Real business objects** as the *System Under Test* (SUT).
- **One or a few test doubles** at I/O boundaries.
- **Assertions on outcomes**, followed by verification of meaningful interactions.

If every object in a test is a mock, the test probably is not exercising the logic it aims to protect.

## 4. Start from Design: Are Dependency Boundaries Clear?

Suppose a service calls a legacy API:

```java
long rate = LegacyWarehouseSdk.reserve(sku, quantity);
```

Because the service directly knows the SDK's static API, tests might need static mocking. Yet if extracted behind:

```java
interface InventoryPort {
    java.util.Optional<String> reserve(
            String sku, int quantity, String requestId);
}
```

and injected via `InventoryPort` in the constructor, tests can pick Mockito, EasyMock, lambda stubs, or fakes **independently of how the SDK works**.

```mermaid
flowchart LR
    T["JUnit test"] --> S["Real ReservationService"]
    S --> P["InventoryPort"]
    P -. "Unit test" .-> M["Mockito mock or fake"]
    P -. "Production" .-> A["LegacyInventoryAdapter"]
    A --> SDK["SDK / HTTP / Database"]
```

**Design takeaway:** substituting a dependency at a **top-level port** produces more resilient tests than mocking a chain like `client.session().warehouse().reserve(...)`. Deep stubs or construction mocking may cut boilerplate, yet **they do not fix architectural boundaries**.

## 5. Tool Selection Criteria Set

| Criterion | Evaluation Question | Healthy Signal |
| --- | --- | --- |
| **Design** | Can dependencies be injected? | SUT takes explicit ports/interfaces |
| **Reliability** | Which bugs does the test catch? | Asserts outputs, errors, critical side effects |
| **Coupling** | How many internal details does the test know? | Independent of helper names or arbitrary call order |
| **Maintainability** | How many tests break on a harmless refactor? | Low fixture duplication, clear error messages |
| **Compatibility** | Which Java/JUnit/Spring/`MockMaker` versions are active? | Tool verified on the exact stack |
| **Environment** | Does CI allow JVM agents, Docker, network, attach permissions? | Tests execute cleanly on real runners |
| **Speed** | Does the test need to boot contexts/containers? | Spends resources only for required evidence |
| **Isolation** | Are state, threads, clocks, filesystems, or real networks involved? | Resources close on time; tests run independently |
| **Diagnosability** | On failure, is it clear which input/expectation broke? | Specific assertions, no overly broad matchers |
| **Organizational risk** | Can the team maintain the tool long-term? | Clear owner, documentation, upgrade path |

Criteria can conflict. A stateful fake reads cleanly in multi-step tests yet costs maintenance effort; a Mockito mock is fast to set up yet heavy `verify(...)` use can become brittle. An HTTP stub server is slower than mocking an interface yet yields stronger evidence of serialization and HTTP mapping.

## 6. Decision Flow by Testing Goal

```mermaid
flowchart TD
    A["What needs proof?"] --> B{"Real protocol or infrastructure needed?"}
    B -- "Yes: HTTP/SQL/transaction" --> C["Contract or integration test"]
    C --> D{"Can infra run in CI?"}
    D -- "Yes" --> E["HTTP stub / container / appropriate sandbox"]
    D -- "No" --> F["Separate suite, design alternative tests, document gaps"]
    B -- "No: business logic" --> G{"Does SUT support DI?"}
    G -- "Yes" --> H{"Need interaction check or state?"}
    H -- "Meaningful interactions" --> I["Mockito / EasyMock mock"]
    H -- "Stateful multi-step behavior" --> J["Hand-written fake or stub"]
    G -- "No: hardcoded static/new" --> K{"Allowed to refactor?"}
    K -- "Yes" --> L["Add port/adapter/factory then test"]
    K -- "Not yet" --> M["Temporary scoped static/construction mock, characterization test"]
```

This diagram is a **questioning aid**, not a rigid law. For instance, HTTP-mocking adapter tests and container-backed system tests often coexist. What matters is stating clearly **what evidence each test provides and what it does not**.

## 7. Tool Matrix by Scope and Risk

| Tool / Technique | Best Fit | Strengths | What to Check |
| --- | --- | --- | --- |
| **Mockito** | Java unit tests with DI | Stubbing, matchers, `verify`, captors; smooth JUnit Jupiter integration | Strictness, `MockMaker` version, Java agent when instrumentation is needed |
| **EasyMock** | Projects with clear existing record/replay suites | Explicit call and count expectations | Learning cost of record/replay/verify lifecycle; migration cost |
| **Java/lambda stub** | Small ports, simple responses | Zero extra framework; readable | Awkward for complex interaction history |
| **In-memory fake** | Multi-operation stateful flows | Natural business-flow tests, less scattered stubbing | Must maintain semantics and thread safety |
| **Spy** | Hard-to-split legacy code | Runs real behavior except stubbed calls | Side effects, real state, coupling to internal methods |
| **Scoped static/construction mocking** | Intercepting static/`new` in uneditable code | Enables quick characterization tests | Tied to instrumentation/thread scope; preserves coupling |
| **PowerMock/JMockit and legacy instrumenters** | Legacy suites with specialized requirements | Handles constructs difficult for standard seams | Must verify execution on exact JDK/JUnit/`MockMaker`/modules |
| **HTTP stub server** (WireMock/MockWebServer) | HTTP adapters, request/response mapping | Checks URLs, headers, bodies, and statuses | Does not prove the real service honors the stub |
| **Testcontainers** | DB/message-broker integration tests | Tests closer to production infra than mocks | Container runtime, CI permissions, speed, and images |
| **Spring TestContext / slices** | Bean wiring, MVC, configuration | Tests framework wiring and bean integration | Context caching, speed, version-accurate annotations |

This is not a ranking of "good vs. bad" tools. Each row **answers a different kind of question**. Do not spin up Testcontainers just to assert an addition; nor claim a Mockito repository mock proves real transactions commit.

## 8. Java 17 Example: Clean Boundaries Make Tool Swapping Easy

Let's build a simple inventory reservation service. Its logic has three key outcomes: invalid input, insufficient stock, and successful reservation with an event.

### 8.1. Models and Ports

```java
import java.util.Optional;

record ReservationRequest(
        String sku,
        int quantity,
        String requestId) {
}

record ReservationReceipt(
        String requestId,
        String reservationCode,
        boolean reserved) {
}

interface InventoryPort {
    Optional<String> reserve(
            String sku, int quantity, String requestId);
}

interface ReservationEvents {
    void created(String requestId, String reservationCode);
}
```

`InventoryPort` may be implemented by an HTTP SDK, real repository, or fake. `ReservationEvents` is the event-publishing boundary. In unit tests, neither should touch external infrastructure.

### 8.2. Real System Under Test

```java
import java.util.Objects;
import java.util.Optional;

final class ReservationService {
    private final InventoryPort inventory;
    private final ReservationEvents events;

    ReservationService(
            InventoryPort inventory,
            ReservationEvents events) {
        this.inventory = Objects.requireNonNull(inventory);
        this.events = Objects.requireNonNull(events);
    }

    ReservationReceipt reserve(ReservationRequest request) {
        if (request == null
                || request.sku() == null || request.sku().isBlank()
                || request.quantity() <= 0
                || request.requestId() == null
                || request.requestId().isBlank()) {
            throw new IllegalArgumentException(
                    "Invalid reservation request");
        }

        Optional<String> code = inventory.reserve(
                request.sku(),
                request.quantity(),
                request.requestId());

        if (code == null) {
            throw new IllegalStateException(
                    "InventoryPort must return non-null Optional");
        }

        if (code.isEmpty()) {
            return new ReservationReceipt(
                    request.requestId(), null, false);
        }

        String reservationCode = code.orElseThrow();
        if (reservationCode.isBlank()) {
            throw new IllegalStateException(
                    "Invalid reservation code");
        }

        events.created(request.requestId(), reservationCode);

        return new ReservationReceipt(
                request.requestId(), reservationCode, true);
    }
}
```

**Illustrative contract:**

1. Invalid inputs must be rejected **before calling any port**.
2. Port returning `Optional.empty()` means reservation failed; do not emit a success event.
3. Port returning a valid code makes the service emit the right event and return `reserved = true`.
4. Port returning `null` instead of `Optional`, or a blank code, is a contract violation—never silently treated as "out of stock."
5. If the port throws an exception, the service propagates it; no success event is emitted.

**Scope limit:** this code does not perform real stock locking, contention prevention, or database idempotency. Do not treat a mock returning `"R-77"` as proof inventory is safely locked. Those belong to contract/integration tests and system design.

## 9. Option A — Mockito for Outcome and Interaction Unit Tests

Example using `MockitoExtension` with JUnit Jupiter. The service is instantiated **for real** via constructor; both ports are mocks.

```java
import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class ReservationServiceMockitoTest {
    @Mock InventoryPort inventory;
    @Mock ReservationEvents events;

    ReservationService service;

    @BeforeEach
    void setUp() {
        service = new ReservationService(inventory, events);
    }

    @Test
    void sufficientStockPublishesEventAndReturnsReceipt() {
        when(inventory.reserve("SKU-1", 2, "op-1"))
                .thenReturn(Optional.of("R-77"));

        ReservationReceipt result = service.reserve(
                new ReservationRequest("SKU-1", 2, "op-1"));

        assertEquals(
                new ReservationReceipt("op-1", "R-77", true),
                result);
        verify(inventory).reserve("SKU-1", 2, "op-1");
        verify(events).created("op-1", "R-77");
    }

    @Test
    void outOfStockDoesNotPublishEvent() {
        when(inventory.reserve("SKU-1", 2, "op-1"))
                .thenReturn(Optional.empty());

        ReservationReceipt result = service.reserve(
                new ReservationRequest("SKU-1", 2, "op-1"));

        assertEquals(
                new ReservationReceipt("op-1", null, false),
                result);
        verifyNoInteractions(events);
    }

    @Test
    void invalidQuantityDoesNotTouchDependencies() {
        assertThrows(IllegalArgumentException.class,
                () -> service.reserve(
                        new ReservationRequest("SKU-1", 0, "op-1")));

        verifyNoInteractions(inventory, events);
    }

    @Test
    void blankReservationCodeDoesNotPublishEvent() {
        when(inventory.reserve("SKU-1", 2, "op-1"))
                .thenReturn(Optional.of(""));

        assertThrows(IllegalStateException.class,
                () -> service.reserve(
                        new ReservationRequest("SKU-1", 2, "op-1")));

        verifyNoInteractions(events);
    }

    @Test
    void inventoryErrorDoesNotPublishEvent() {
        when(inventory.reserve("SKU-1", 2, "op-1"))
                .thenThrow(new IllegalStateException("Warehouse down"));

        assertThrows(IllegalStateException.class,
                () -> service.reserve(
                        new ReservationRequest("SKU-1", 2, "op-1")));

        verifyNoInteractions(events);
    }
}
```

### Why Does Mockito Fit Here?

- There are **two ports** to isolate and one side effect to verify.
- Each test needs only a single specific response rather than a stateful fake.
- Tests assert the **real receipt**, not merely that methods were called.
- `MockitoExtension` provides clean lifecycle integration with JUnit Jupiter.
- The SUT takes interfaces, so no static, constructor, or deep-stub mocking is needed.

**Do not add `verifyNoMoreInteractions(...)` to every test.** Verify only genuinely important prohibitions such as "no event emitted when out of stock." Locking down every internal call breaks tests whenever non-contractual metrics or helper logic are added.

## 10. Option B — Hand-Written Lambda Stubs: Sufficient for Small Ports

Both `InventoryPort` and `ReservationEvents` are single-abstract-method interfaces, so lambdas work cleanly:

```java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicReference;

InventoryPort inventory = (sku, quantity, requestId) ->
        Optional.of("R-77");

AtomicReference<String> event = new AtomicReference<>();
ReservationEvents events = (requestId, code) ->
        event.set(requestId + ":" + code);

ReservationService service =
        new ReservationService(inventory, events);

ReservationReceipt actual = service.reserve(
        new ReservationRequest("SKU-1", 2, "op-1"));

assertEquals(
        new ReservationReceipt("op-1", "R-77", true),
        actual);
assertEquals("op-1:R-77", event.get());
```

This snippet uses JUnit 5's static `assertEquals` and fits directly inside a `@Test`. No Mockito or EasyMock is needed to prove the core logic.

**Pros:** short, self-contained, zero mocking-framework dependency, easy to read for simple ports.

**Limitation:** the first lambda returns `"R-77"` for **any SKU or quantity**, so it does not check arguments sent to inventory. When the contract must guard quantities or request IDs, enforce conditions inside the stub:

```java
InventoryPort checkedInventory = (sku, quantity, requestId) -> {
    assertEquals("SKU-1", sku);
    assertEquals(2, quantity);
    assertEquals("op-1", requestId);
    return Optional.of("R-77");
};
```

If a port has multiple methods or a test needs complex call-count/ordering checks, Mockito or a fake is clearer than cramming state and assertions into lambdas.

## 11. Option C — Stateful Fake for Multi-Step Scenarios

A fake shines when a test sets initial stock, performs multiple reservations, and inspects remaining stock. Example:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class InMemoryInventory implements InventoryPort {
    private final Map<String, Integer> stock = new HashMap<>();

    void setStock(String sku, int units) {
        if (units < 0) throw new IllegalArgumentException();
        stock.put(sku, units);
    }

    int remaining(String sku) {
        return stock.getOrDefault(sku, 0);
    }

    @Override
    public Optional<String> reserve(
            String sku, int quantity, String requestId) {
        int available = remaining(sku);
        if (available < quantity) {
            return Optional.empty();
        }

        stock.put(sku, available - quantity);
        return Optional.of("R-" + requestId);
    }
}
```

A test using the fake:

```java
import java.util.ArrayList;
import java.util.List;

InMemoryInventory inventory = new InMemoryInventory();
inventory.setStock("SKU-1", 3);

List<String> eventsSent = new ArrayList<>();
ReservationEvents events =
        (requestId, code) -> eventsSent.add(requestId + ":" + code);

ReservationService service =
        new ReservationService(inventory, events);

ReservationReceipt first = service.reserve(
        new ReservationRequest("SKU-1", 2, "op-1"));
ReservationReceipt second = service.reserve(
        new ReservationRequest("SKU-1", 2, "op-2"));

assertTrue(first.reserved());
assertFalse(second.reserved());
assertEquals(1, inventory.remaining("SKU-1"));
assertEquals(List.of("op-1:R-op-1"), eventsSent);
```

This snippet requires JUnit static imports such as `assertTrue`, `assertFalse`, and `assertEquals`. For multi-step use cases, fakes express system state far more cleanly than chained sequential stubbing.

### Important Limits of This Fake

- `HashMap` is not thread-safe; use only in sequential tests or add synchronization.
- The fake **does not** implement idempotency: repeating the same `requestId` deducts stock twice.
- The fake has no transactions, database locks, rollbacks, or retry logic.
- Passing with this fake cannot be used to claim the real SQL/HTTP adapter shares identical semantics.

**Choose a fake when state makes the test clearer**, not because fakes are automatically "more production-like" than mocks.

## 12. Option D — EasyMock When a Project Already Has Clear Record/Replay Suites

EasyMock fits well when the existing suite already uses **record → replay → verify** expectations and maintainers are comfortable with it.

The same happy-path scenario:

```java
import java.util.Optional;
import org.junit.jupiter.api.Test;

import static org.easymock.EasyMock.*;
import static org.junit.jupiter.api.Assertions.*;

class ReservationServiceEasyMockTest {
    @Test
    void sufficientStockPublishesEvent() {
        InventoryPort inventory = mock(InventoryPort.class);
        ReservationEvents events = mock(ReservationEvents.class);

        // RECORD call returning a value.
        expect(inventory.reserve("SKU-1", 2, "op-1"))
                .andReturn(Optional.of("R-77"));

        // RECORD void call; do not wrap in expect(...).
        events.created("op-1", "R-77");

        // REPLAY before calling the real SUT.
        replay(inventory, events);

        ReservationService service =
                new ReservationService(inventory, events);
        ReservationReceipt actual = service.reserve(
                new ReservationRequest("SKU-1", 2, "op-1"));

        assertEquals(
                new ReservationReceipt("op-1", "R-77", true),
                actual);
        verify(inventory, events);
    }
}
```

Never mix `org.easymock.EasyMock.*` and `org.mockito.Mockito.*` static imports in the same test: colliding method names such as `mock`, `verify`, and `eq` create confusion. The examples in section 9 and section 12 are **two independent ways** to test the same SUT.

### Is Converting from EasyMock to Mockito Mandatory?

**No.** If the suite is stable, maintainers understand the expectations, and the EasyMock version fits the stack, rewriting solely to change style can yield less value than fixing brittle tests or strengthening assertions.

Migration is worth considering when:

- The project has standardized on Mockito and only a small EasyMock island remains with few maintainers familiar with it.
- Reducing onboarding and maintenance overhead from mixed frameworks is needed.
- Concrete version, tooling, or JUnit integration blockers exist.
- A module is being refactored anyway, allowing test doubles to match **new boundaries**.

Judge migration by **business-protection value**, not raw count of rewritten tests.

## 13. Option E — Testing HTTP Adapters with an HTTP Stub Instead of Mocking the Protocol

Suppose the production adapter sends:

```text
POST /inventory/reservations
Content-Type: application/json
Idempotency-Key: op-1

{"sku":"SKU-1","quantity":2}
```

A Mockito unit test on `InventoryPort` proves `ReservationService` passes the right parameters, yet **never tests** whether the adapter:

- Constructs the right URL, HTTP method, and JSON fields.
- Sends the right idempotency header.
- Handles 409/429/503 statuses per contract.
- Parses responses with missing fields safely.
- Maps timeouts to an uncertain-outcome error properly.

For that layer, use an **HTTP stub server** (such as WireMock or MockWebServer) against the adapter:

```mermaid
flowchart LR
    T["Adapter test"] --> A["Real InventoryHttpAdapter"]
    A --> HTTP["Real HTTP client"]
    HTTP --> S["Local HTTP stub server"]
    S --> R["Test-configured JSON/status response"]
```

HTTP stubs verify **request/response formatting and status handling** without hitting production services. They still **do not prove** the real provider behaves identically to the stub; critical scenarios require separate contract/integration tests.

### When Is Mockito Still the Right Choice?

When testing **logic inside `ReservationService`**, Mockito on `InventoryPort` is faster and clearer than booting an HTTP server. When testing **`InventoryHttpAdapter`**, mocking `InventoryPort` makes no sense because the adapter itself is the SUT; test its real HTTP layer against a controlled endpoint.

Never use an HTTP stub merely to simulate an addition or a method unrelated to serialization/protocols.

## 14. Option F — Integration Tests with Databases/Brokers

If you want to know whether a repository:

- Executes valid SQL.
- Uses proper transaction isolation.
- Enforces unique constraints and rollbacks accurately.
- Runs schema migrations cleanly.
- Maps date/time and monetary types accurately.

an `@Mock Repository` cannot answer. You need the **real adapter/repository** and a backing system close enough to the target environment.

Testcontainers is one way to provision test dependencies in containers. For example, an integration test against a PostgreSQL test container catches SQL bugs that H2 in-memory or mocked repositories miss.

**Environmental prerequisites to check first:**

1. Does the CI runner have a compatible container runtime?
2. Does it have permission to pull images, reach registries, or use approved image caches?
3. Are security policies satisfied for containers, networking, and secrets?
4. Does container startup time fit the suite's runtime budget?
5. How is data reset or isolated between tests?
6. Are results reproducible under parallel CI runs?

Do not treat "runs in a container" as an absolute production guarantee; versions, configs, topology, and transaction boundaries may still differ. Yet it offers **much stronger evidence** than mocks for adapter behavior and real storage engines.

## 15. Spring Tests: Distinguish Fixture Mocks from Context Mock Beans

In a unit test:

```java
@ExtendWith(MockitoExtension.class)
class ServiceTest {
    @Mock InventoryPort inventory;

    @Test
    void example() {
        ReservationEvents events = mock(ReservationEvents.class);
        ReservationService service =
                new ReservationService(inventory, events);
        // Call real service and assert.
    }
}
```

In a Spring context test, Spring typically creates and injects beans into the service. An `@Mock InventoryPort inventory` field in the test fixture **does not automatically replace** a bean injected by Spring.

In Spring versions supporting the newer API:

```java
// Spring Framework 6.2+:
@MockitoBean InventoryPort inventory;
```

In many older Spring Boot 3.x projects, the corresponding annotation is `@MockBean`. **Spring Boot 3.4** deprecated `@MockBean`/`@SpyBean`; **Boot 4.0** removed those older Boot annotations in favor of `@MockitoBean`/`@MockitoSpyBean` from Spring Framework.

These illustrate **two different versions**; never place both side-by-side in the same test class. When migrating, verify imports, bean-lookup/override semantics, and exact Spring versions rather than just renaming annotations. Pure service tests do not need to boot a Spring context unless testing configuration or bean wiring.

## 16. Legacy Static and Constructor Code: Tooling or Design Change?

An old class might call a static SDK or construct a client inside a method:

```java
final class LegacyCheckoutService {
    void checkout(String orderId) {
        String token = LegacySdk.currentToken();
        LegacyClient client = new LegacyClient(token);
        client.send(orderId);
    }
}
```

This uses **hypothetical SDK names**, not an existing Java API. The code is hard to unit-test because tests cannot inject external dependencies. There are three strategies:

| Situation | Path | Trade-off |
| --- | --- | --- |
| Allowed to modify production | Extract `AuthPort` and `CheckoutClientPort`/factory; constructor-inject | Requires refactoring yet lowers long-term coupling |
| Cannot edit yet; need characterization test | Scoped static/constructor mocking if Mockito/JDK supports it | Fast test coverage yet retains implementation coupling |
| External system contract exists | Test adapter with HTTP stub/integration test | Protects protocol; needs infra setup |

### Example of a Scoped Static Mock

```java
final class LegacyTaxApi {
    static long taxPercent(String region) {
        throw new UnsupportedOperationException(
                "Illustrates legacy adapter only");
    }
}

final class LegacyTaxCalculator {
    long taxMinor(String region, long amountMinor) {
        return Math.multiplyExact(
                amountMinor, LegacyTaxApi.taxPercent(region)) / 100;
    }
}
```

Mockito test when the environment supports static mocking:

```java
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;
import org.mockito.Mockito;

import static org.junit.jupiter.api.Assertions.assertEquals;

class LegacyTaxCalculatorTest {
    @Test
    void calculatesTaxWithMockedStaticSdk() {
        try (MockedStatic<LegacyTaxApi> api =
                     Mockito.mockStatic(LegacyTaxApi.class)) {

            api.when(() -> LegacyTaxApi.taxPercent("VN"))
                    .thenReturn(10L);

            assertEquals(
                    100L,
                    new LegacyTaxCalculator()
                            .taxMinor("VN", 1_000L));
            api.verify(() -> LegacyTaxApi.taxPercent("VN"));
        }
    }
}
```

`try-with-resources` closes the mock scope. **Mockito's scoped static mocking is thread-bound**, so never assume it remains active when production runs static calls on another worker thread.

If refactoring is possible, prefer:

```java
interface TaxRatePort {
    long taxPercent(String region);
}

final class TaxCalculator {
    private final TaxRatePort rates;

    TaxCalculator(TaxRatePort rates) {
        this.rates = java.util.Objects.requireNonNull(rates);
    }

    long taxMinor(String region, long amountMinor) {
        return Math.multiplyExact(
                amountMinor, rates.taxPercent(region)) / 100;
    }
}
```

Now tests stub `TaxRatePort` with Mockito or a lambda; the static SDK lives solely inside the adapter. **Business results stay identical while tests no longer know the static method's name.**

## 17. PowerMock, JMockit, and Legacy Instrumentation Tools

A multi-year-old project may use PowerMock or JMockit to mock statics, finals, constructors, or behaviors hard to swap through ordinary seams. Never judge those tools simply as "old so delete them."

**Questions to answer before keeping or replacing:**

1. How many tests genuinely rely on capabilities Mockito/DI cannot yet satisfy?
2. Does the tool work on the project's **exact JDK, JUnit runner, and `MockMaker`**?
3. Does it require `-javaagent`, the attach API, custom classloaders, or module opens?
4. Does the stack include JaCoCo, Spring AOP, Byte Buddy, JPMS, or native images that interact uniquely with it?
5. Does the suite run reliably on CI and developer machines, or only on a pinned older JDK?
6. If the tool is removed, can ports/adapters and new tests preserve the same business protection?

**Never state categorically that a legacy tool "works" or "does not work" on all modern Java.** Compatibility depends on the **exact versions** of frameworks and build environments. Before deciding, run a small proof-of-concept on the same stack as CI.

Do not add heavy instrumentation tools to a test just "in case" static mocking is needed. Classloader/agent complexity often outweighs creating a tiny interface.

## 18. How Java Runtime and `MockMaker` Affect Choices

Mocking `final` classes, `static` methods, or constructors depends on the tool and active **`MockMaker`**. Mockito uses Byte Buddy/instrumentation for advanced capabilities; settings and defaults vary across versions. For example, **Mockito 5** defaults to the inline mock maker in standard distributions, yet you still must verify your exact dependencies and runtime.

Scenarios needing empirical verification:

| Environment | Risk / Verification Point |
| --- | --- |
| Java 17 + JUnit Jupiter | Do Mockito/EasyMock versions support Java 17 and the active engine? |
| Java 21+ | Dynamic agent loading has new warnings/restrictions; check official instrumentation docs |
| JPMS `module-info.java` | Are packages blocked from reflective access by module encapsulation? |
| CI forbids agent attach | Can static/final inline mocking initialize? |
| JaCoCo or multiple agents | Does instrumentation conflict or alter class transformation? |
| Native image / AOT | Runtime bytecode generation/attach may not work; need a different strategy |
| Virtual threads or worker threads | Does the scoped mock apply to the right thread? Is a mock used after its scope closes? |

**Java 21** introduced changes and warnings around dynamic agent loading (including JEP 451), though exact behaviors vary by JDK, vendor, and flags. Never assume "one VM flag solves every version." Read Mockito/Byte Buddy/JDK docs for your **deployed version**, preferring officially supported agent configurations whenever needed.

If an environment locks down instrumentation tightly, **ports plus plain-Java stubs/fakes** sharply reduce reliance on advanced mocking mechanics.

## 19. CI Environment: Do Tests Run Where They Must Run?

When choosing tools, **"green on my laptop" is not enough**. CI runners can differ in:

- JDK version/vendor and JVM flags.
- Process permissions, agent attachment, or container execution.
- OS and filesystem case sensitivity.
- Network access, proxies, and DNS.
- Timezone, locale, and system clock.
- CPU contention, parallel test execution, and timeout policies.
- Secret permissions and ability to pull dependencies/images from registries.

Good tests must be **independent of or explicitly control** these differences.

For example:

```java
Clock fixed = Clock.fixed(
        Instant.parse("2026-01-01T00:00:00Z"),
        ZoneOffset.UTC);
```

Injecting `Clock` instead of calling `Instant.now()` directly stabilizes time handling. This snippet requires imports for `java.time.Clock`, `Instant`, and `ZoneOffset`.

For async services, inject an `Executor` or call `Future.get(timeout)`; do not keep raising `Thread.sleep(...)` until CI happens to pass. For container-based tests, verify real CI runtime/container permissions rather than relying on one developer's laptop.

## 20. Stability: Separating Flaky Tests from Real Regressions

A failing test does not necessarily mean a bug in the mocking framework. Common causes:

| Issue | Symptom | Root-Cause Fix |
| --- | --- | --- |
| Verify too early | Intermittent "Wanted but not invoked" | Wait on future/latch/completion signal |
| Shared state | Passes solo, fails in suite | Per-test fixtures, reset/recreate fakes |
| Static mock on wrong thread | Test thread stubs while worker calls real code | DI or scoped mock on the right thread |
| Strict stubbing flags extras | `UnnecessaryStubbingException` | Move stubs to the tests that actually use them |
| Real method runs on spy | Unexpected HTTP/file I/O | Mock a port or use `doReturn` where needed |
| Time/timezone drift | Fails only around midnight/DST | Inject `Clock` with fixed timestamps |
| Slow container startup | CI timeouts | Isolate integration suite with proper timeouts |
| HTTP stub not ready | Connection refused | Wait on startup readiness signal, not guessed sleep |
| Order-dependent tests | Changing run order triggers failures | Isolate state; avoid mutable static fixtures |

**The goal is not "make every test green" via `lenient`, `any()`, or longer timeouts.** The goal is tests that **fail on meaningful bugs**, pass on right behavior, and do not depend on chance.

## 21. Maintenance Cost: What Makes a Suite Expensive?

A test can run in 10 ms yet cost hours to fix on every refactor. Consider total cost:

```text
Total cost =
  Initial authoring cost
  + Refactor maintenance cost
  + False-positive / false-negative debugging cost
  + CI execution time
  + JDK / framework upgrade cost
  + Test dependency operational cost
```

Signs of **high coupling**:

- Stubbing `client.a().b().c().d()` across many service tests.
- Verifying every getter, logger call, or non-contractual call sequence.
- Mocking the service itself and asserting the mock's own methods.
- Booting a Spring context for pure calculations.
- Using `niceMock`/`lenient`/broad `any()` to mask broken tests.
- Every JDK upgrade demanding more agents or module opens nobody on the team understands.
- Sharing mocks, fakes, or static state across parallel tests.

**Lowering coupling** usually delivers far greater payoff than switching Mockito for another mocking DSL.

## 22. Weighted Scoring Matrix: A Discussion Aid

When a team needs an explainable decision, evaluate per **specific use case**. Example scoring scale:

| Score | Meaning |
| --- | --- |
| 0 | Fails criterion or hits a hard blocker |
| 1 | Usable yet high risk/extra effort |
| 2 | Meets criterion with caveats |
| 3 | Fits the evaluated stack well |

Illustrative criteria and weights:

| Criterion | Weight |
| --- | ---: |
| Right level of evidence needed | 30% |
| Maintainability during refactoring | 25% |
| Compatibility with Java/JUnit/CI | 20% |
| Speed and stability | 15% |
| Team skill / operational cost | 10% |

For a **DI-enabled service unit test with one response and one event**, a team might assign hypothetical scores:

| Option | Evidence (30) | Maintainability (25) | Compatibility (20) | Stability (15) | Team (10) | Weighted Score / 3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Mockito mock | 3 | 3 | 3 | 3 | 3 | 3.00 |
| In-memory fake | 3 | 2 | 3 | 3 | 2 | 2.65 |
| EasyMock when team is unfamiliar | 3 | 2 | 3 | 3 | 1 | 2.55 |
| HTTP stub server for simple logic | 2 | 2 | 2 | 2 | 2 | 2.00 |

<small>**Scores are hypothetical illustrations of the method**, not benchmarks or universal verdicts on libraries.</small>

Formula:

```text
Score = Σ (criterion score on 0..3 scale × weight)
```

Fake example calculation: `3×0.30 + 2×0.25 + 3×0.20 + 3×0.15 + 2×0.10 = 2.65`.

**Important:** if an option **fails a mandatory constraint** (e.g., CI cannot run containers), disqualify it from feasible options **before scoring**. Never let high scores on other criteria compensate for a security or execution blocker.

If the use case changes to **testing an adapter's JSON/HTTP status handling**, HTTP stubs would move ahead because evidence suitability jumps from 2 to 3, whereas mocking an interface with Mockito cannot verify wire format. A matrix is a **discussion framework** to be updated with real measurements.

## 23. Four Typical Cases and Appropriate Options

*(Note: heading corresponds to the four cases A–D below)*

### Case A — Real Service with Constructor Injection

**Problem:** fee calculation, inventory check, notification decision.

**Option:** Mockito or lambda stubs; fake if multi-step state exists.

**Why:** need to run real logic, control dependency responses, and assert outputs plus a couple of critical side effects. No Spring context, HTTP server, or dedicated JVM agent needed for the basic case.

### Case B — Legacy Service Calling a Static SDK

**Problem:** production code cannot be edited yet, with complex logic needing characterization tests before refactoring.

**Short-term option:** scoped static/construction mocking **if the stack supports it**; never let mock directives escape test scope.

**Long-term option:** extract adapter and port, inject into service, retain behavior tests; gradually remove static mocking when no longer needed.

**Why:** tests at a clean port boundary remain stable even when the SDK changes how clients are initialized.

### Case C — Repository/Database with Transaction Requirements

**Problem:** verifying unique constraints, rollbacks, or SQL mappings.

**Option:** integration test with a real DB or close-enough semantics; containers work well if CI supports them.

**Why:** `Map` fakes or Mockito repositories only test how the service reacts to simulated responses; they never execute SQL or transactions.

### Case D — HTTP Adapters and Status Codes

**Problem:** JSON parsing, auth headers, idempotency keys, retries/timeouts.

**Option:** HTTP stub server in adapter tests, plus contract/sandbox tests against real services where appropriate.

**Why:** Mockito protects request DTOs at the port level, yet cannot verify the HTTP client puts the right bytes/headers on the wire.

## 24. Migrating from Legacy Tools: Prioritize Changing Boundaries Over Mass Rewrites

A pragmatic roadmap:

1. **Isolate legacy tests** with high business-protection value: identify asserted outputs, errors, and side effects.
2. **Document the active stack**: Java, JUnit, mocking library, agents, Spring, JaCoCo, CI images.
3. **Run the baseline** and separate pre-existing failures, flaky tests, and obsolete tests.
4. **Add small seams** around static SDKs, constructors, or global state (ports/factories/adapters).
5. **Write an equivalent behavior test** at the new boundary with Mockito, a fake, or a stub.
6. **Compare evidence**, not just test counts: does the new test catch the bugs the old test protected?
7. **Refactor production in small steps** so services receive dependencies explicitly.
8. **Migrate tests incrementally**, avoiding mixing multiple mocking frameworks in one test class.
9. **Keep separate adapter/integration tests** for volatile SDK/HTTP/DB structures.
10. **Remove legacy dependencies/agents** only after verifying zero tests or build configs still require them.

```mermaid
flowchart LR
    A["Running legacy tests"] --> B["Select core behavior to protect"]
    B --> C["Create seam via port/adapter"]
    C --> D["Write new test at boundary"]
    D --> E["Refactor SUT incrementally"]
    E --> F["Compare behavior and verify CI"]
    F --> G["Clean up obsolete legacy tests/deps"]
```

**Do not convert an entire suite in one commit merely for stylistic uniformity**, especially if old tools have classloader/agent behaviors that newer mocks do not replicate 1:1. Prioritize observability and clear rollback paths.

## 25. Debuggability and Failure Messages Are Key Criteria

Two tests may catch the same bug yet differ sharply in diagnosability:

```java
// Broad: tells you only that some call happened.
verify(inventory).reserve(anyString(), anyInt(), anyString());
```

```java
// Specific: catches wrong SKU, quantity, or requestId.
verify(inventory).reserve("SKU-1", 2, "op-1");
```

If the goal is ensuring the port receives exact data, the second approach is far more valuable. Yet if another test already asserts output and exact `requestId` does not belong to the current test's contract, over-verification clutters the suite.

For large DTOs, Mockito's `ArgumentCaptor` or EasyMock's `Capture` lets you assert fields clearly **after the SUT runs**, instead of writing long custom matchers with cryptic mismatch output.

**An easy-to-debug test should answer:**

- What were the inputs?
- Which dependencies were stubbed and why?
- What did the SUT return or throw?
- Which side effects were required or forbidden?
- Did we wait for proper synchronization before verifying?

If those cannot be answered, swapping frameworks alone will not fix the root issue.

## 26. Security and Compliance in the Test Environment

Tool selection also faces constraints that feature tables never show:

- **Never send real sensitive data** to external services just to test a branch.
- Mock tokens/secrets and avoid printing them in verification failure logs.
- Avoid tests relying on production networks, personal cloud accounts, or unmanaged payment sandboxes.
- If pulling container images, comply with registry, licensing, image-scanning, and provenance policies.
- Instrumentation/agents and module opens must comply with organizational code-execution policies.
- Test data per suite must be isolated to avoid unintentionally deleting or altering shared data.

**Easy to install does not mean safe to run.** A tool requiring elevated privileges or broad network access may be unfit for unit tests running on every pull request. Factor these constraints in from the start.

## 27. How to Validate a Tool Before Standardizing on It for the Team

Before writing "all tests must use X" into internal guidelines, run a small **proof-of-concept** on your actual stack:

| Check | Outcome to Record |
| --- | --- |
| Simple interface mock | Output assertions and interactions succeed |
| Final/static mock if genuinely needed | Runs on JDK/CI? Which agents required? |
| Exception tests and strictness | Are error messages helpful for debugging? |
| JUnit Jupiter lifecycle | Are mocks created/reset/closed at the right times? |
| Spring bean overrides if context used | Annotations/bean selection match active version? |
| Parallel execution | Any global/static state leaks or races? |
| Clean CI | Can dependencies/containers/images be pulled? |
| Repeated runs | Any flakiness or abnormal timeouts? |
| Sample minor-version upgrade | Does it require widespread config changes? |

These results are **evidence in your team's real environment**, far better than gut comparisons from blog examples. If a feature needs an agent or native access disallowed by CI, record the blocker and choose seams/adapters or suitable test architecture.

## 28. Anti-Patterns to Avoid

| Anti-Pattern | Consequence | Better Alternative |
| --- | --- | --- |
| Picking a tool first and forcing every test onto it | Wrong test level | Choose contract and boundaries first |
| Mocking the SUT itself | Zero business logic runs | Instantiate the real SUT |
| Deep-stubbing long SDK chains in service tests | Coupled to SDK internals | Adapter + first-level port |
| Using real spies for HTTP/DB | Risks hitting external infra | Mock port or controlled HTTP stub/integration |
| `verifyNoMoreInteractions` in every test | Locks harmless implementations | Verify contractual side effects only |
| `any()` for all parameters | Hides passing wrong data | Specific matchers or captors |
| Treating a `Map` fake as a database | Misses SQL/transactions/constraints | Contract/integration tests |
| Booting full Spring for every calculation | Slow and brittle to config | Plain unit tests with DI |
| Leaving JUnit 4/PowerMock unassessed indefinitely | JDK-upgrade and instrumentation risk | Proof-of-concept and incremental migration |
| Rewriting all EasyMock to Mockito purely for style | High cost, little new evidence | Prioritize test quality and planned alignment |
| Using `Thread.sleep` to "wait for mocks" | Flaky in CI | Futures/latches/conditions |
| Running integration tests on production endpoints | Data and security risk | Sandboxes or isolated test infra |
| Disabling strictness wholesale on red tests | Masks unused fixtures and mismatches | Fix stubbing per scenario |
| Not cleaning up static mocks, threads, servers, containers | Corrupts later tests | Scopes/`try-with-resources`/cleanup |
| Equating "green unit tests" with "real PSP/DB works" | Overclaiming evidence | Separate test layers by responsibility |

## 29. Practice Exercises: Evidence-Based Tool Selection

### Part A — Boundary Diagnosis

Given a service:

```java
final class OrderSummaryService {
    private final PricingPort prices;
    private final OrderRepository orders;

    OrderSummaryService(
            PricingPort prices,
            OrderRepository orders) {
        this.prices = prices;
        this.orders = orders;
    }

    // Business logic added during exercise.
}
```

Propose two test suites:

1. **Service unit tests:** mock/stub `PricingPort` and `OrderRepository`, assert totals and error branches.
2. **Repository integration tests:** use a real compatible repository/database to test unique constraints and transactions.

Explain why the two suites provide **different evidence** and why they are not competitors.

### Part B — Compare Three Ways to Test `ReservationService`

1. Rewrite the happy path in section 9 using a **lambda stub** for `InventoryPort`.
2. Rewrite it using **EasyMock** (`record → replay → verify`).
3. Use the **fake `InMemoryInventory`** to test two consecutive reservations.
4. For each approach, explain whether the test catches the service passing the wrong `requestId` or `quantity`.
5. Add a test where inventory returns `Optional.empty()` and assert **no success event is emitted**.
6. Add an invalid-input test and verify **no ports are called** when using mocks.

### Part C — Legacy Code and Environment

A Java 17 module uses JUnit 4, PowerMock, and a static SDK. The team wants to move to Java 21, JUnit Jupiter, and run on CI with restricted permissions.

1. List what **must be verified** before claiming PowerMock or Mockito inline fits.
2. Propose an `SdkPort` and adapter to separate the static SDK from the service.
3. Write a characterization test for existing behavior, **not just verifying the static method name**.
4. Incrementally convert one scenario to testing the real service with Mockito.
5. Note which tests must stay at the adapter/contract level.
6. Describe how to check CI with agent restrictions, JaCoCo, and JPMS.

### Part D — Selection Matrix

For each scenario below, pick **test level + test-double type + tool**:

| Scenario | Suggested Direction |
| --- | --- |
| Fee lookup from a pure port | Unit + stub/Mockito |
| Emit events in business order | Unit + mock and verify required ordering only |
| Real repository with complex SQL | Integration with compatible DB |
| HTTP adapter with retries and JSON schema | Adapter test + HTTP stub |
| Legacy static SDK not editable yet | Temporary scoped static mock; design seam |
| Multi-step stateful inventory operations | Stateful fake, plus integration test if needed |
| Spring controller asserting HTTP status | MVC slice, version-accurate mock service bean |
| Async worker calling external gateway | Inject port/executor, bounded completion signal |

After picking, score 0–3 using section 22 while **listing assumptions and real blockers**. Explain why an option was selected rather than just naming a library.

### Self-Check Questions

- Why shouldn't Mockito and Testcontainers be compared as competing libraries for the same goal?
- When does a fake make a test clearer than stubbing dozens of calls?
- Why don't deep stubs fix a design with multi-level SDK chains?
- Why should static mocking be scoped and thread-aware?
- What does a mocked repository prove about real SQL/transactions?
- When should EasyMock be kept instead of migrating immediately to Mockito?
- What causes a test to turn red during harmless refactoring?
- Why must tool selection inspect CI agent/container permissions?
- What constitutes sufficient evidence before deleting a legacy mocking dependency?
- Why should security or environmental blockers never be offset by high scores in other criteria?

## 30. Decision Checklist for a Java Module

Before finalizing a tool choice, check:

1. **Test goal:** is the main question business logic, interactions, HTTP contract, or SQL?
2. **Real SUT:** does the test execute the implementation needing protection?
3. **Dependency seams:** can the SUT accept injected ports or does it create dependencies secretly?
4. **Data:** can real records/DTOs be used instead of mocking data objects?
5. **Test double:** does a stub, fake, mock, or spy match the goal?
6. **Outcomes:** are there concrete outcome assertions before interaction checks?
7. **Interactions:** are only meaningful side effects/ordering verified?
8. **Depth:** do service tests know too much about SDK internals?
9. **Compatibility:** have JDK, JUnit, Spring, and mocking versions been verified empirically?
10. **Instrumentation:** are agents, attach APIs, or `--add-opens` required?
11. **Infrastructure:** does CI have suitable container/network runtimes, image registries, and permissions?
12. **Speed:** are contexts/containers genuinely necessary at this test level?
13. **Isolation:** are resources, state, threads, and clocks properly lifecycle-managed?
14. **Diagnostics:** do test failures clearly pinpoint wrong values or broken contracts?
15. **Maintainability:** will behavior-preserving refactors force editing dozens of tests?
16. **Ownership:** does the team have the skills and time to maintain the tool?
17. **Migration:** if using legacy tools, is there an incremental plan and rollback path?
18. **Coverage gaps:** do other tests cover what mocks cannot prove?

If a tool merely shortens **Arrange** while increasing coupling, demanding unavailable instrumentation privileges, or obscuring the contract, pretty syntax alone does not make it a good choice.

## 31. Summary

**Choosing a mocking tool must start from design and the type of test evidence needed.** Mockito fits many Java unit tests with dependency injection; EasyMock retains value in stable record/replay suites; simple Java stubs and in-memory fakes can beat both on maintainability. HTTP stub servers and Testcontainers address different testing levels and cannot be replaced entirely by mocking interfaces.

For legacy code, scoped static/constructor mocking or older instrumentation tools can help build short-term characterization tests, yet **adapters, ports, and constructor injection** usually deliver more durable business tests. Whenever Java/JUnit/Spring changes, verify compatibility in the **real CI environment**, especially regarding agents, modules, containers, and thread scopes.

The ultimate measure is not mock counts or lines of `when(...)`, but: **do tests catch business bugs on time, stay green on harmless refactors, run reliably in the target environment, and remain maintainable by the team long-term?**
