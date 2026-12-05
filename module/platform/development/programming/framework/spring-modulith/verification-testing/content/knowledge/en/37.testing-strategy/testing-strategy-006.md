# Choosing Contract Tests for Public Module APIs

A team modifies the `inventory` module in a Spring Modulith application. The `AvailabilityApi` interface still exists and `ApplicationModules.verify()` still PASSES, yet after the refactor, the stock check method rejects requests **equal to the exact available quantity**. The `checkout` module can no longer let customers complete orders even though the dependency graph is completely valid.

This is a regression of a **public module API contract**: not merely Java signatures, but also **the semantics that consuming modules are entitled to rely on**. A test that only checks Spring creates the bean or that the service throws no exception does not protect that contract. Conversely, a test using only a mocked `AvailabilityApi` protects checkout's logic without proving **the real `inventory` implementation** still honors its promise.

In this **"Choosing Contract Tests for Public Module APIs"** lesson of the **Choosing a Testing Strategy** chapter in **SPRING_MODULITH_VERIFICATION_TESTING**, we will design an exposed interface via `@NamedInterface`, write **provider-side** contract tests, test how a **consumer** works with the real implementation, separate **API behavior** from **architectural rules**, and choose appropriate test scopes and CI quality gates. The emphasis is on changes that **compile cleanly yet break the behavior API consumers depend on**.

> **Selection rule:** Use **contract tests** when the claim is **"every implementation provided through the public module API must preserve its committed inputs, outputs, and semantics."** Use `ApplicationModules.verify()` to confirm **which module may reference which API**. If the contract also includes database commits, event delivery, or cross-module side effects, integration tests are required for those milestones — a simple facade test cannot prove all of them.

## 1. When Should You Choose Contract Tests for Public Module APIs?

In a modular monolith, a "public module API" is the surface a module **deliberately exposes** for other application modules to consume. It can be root-package types (the default API), a **named interface**, a facade/service, a query API, or an event contract. What is tested here is **usability and contract semantics**, not necessarily an HTTP API or networked service.

Match the goal before selecting the tool:

| Claim in pull request | Primary evidence source | Why |
| --- | --- | --- |
| `checkout` uses only `inventory::availability` | `ApplicationModules.verify()` | Rule on static dependencies and exposed APIs |
| `AvailabilityApi.check` returns right decision when stock **equals** demand | **Provider contract test** | Boundary-value rule of the public API |
| Unknown SKU is represented by stock `0` | **Provider contract test** | Semantics that consumers rely on |
| Input `quantity <= 0` is rejected with documented error type | **Provider contract test** | Public validation rule |
| `checkout` still collaborates with the real `inventory` implementation | **Consumer integration/contract test** | Catches wiring errors and real behavioral compatibility |
| `checkout` behaves right when inventory reports shortage | Consumer unit test with fake **or** module integration | Checks consumer logic; fakes do not prove the provider |
| `StockReserved` event published with right payload | Event contract test using `ApplicationEvents` / `Scenario` | Event APIs have their own semantics |
| Reservation genuinely commits to database | Module/DB integration test post-commit | Measures persistence, not just DTOs |
| No pending event publications remain | Registry/backend test when configured | Persistent state differs from facade calls |
| Binary Java API compatible with prior artifact version | Dedicated binary-compatibility check | Single-build source tests do not catch all binary breaks |

A good contract test has a **claim name**, **fixture/scenario**, **public assertions**, and **a broken mutation that makes it FAIL**. If a test method merely calls `assertThat(api).isNotNull()`, it is a smoke/wiring test, not semantic protection.

### How do contract tests differ from implementation unit tests?

Suppose inventory uses a `HashMap` today and a JPA repository tomorrow. Contract tests should continue calling:

```java
StockQuote result = api.check(
        new StockRequest("SKU-101", 5));
```

They should **not** require an internal service to have a method named `findStockBySku()`, a repository to run a specific SQL string, or a cache to hold a certain entry count. Those details can change while **the exposed semantics** stay intact.

This does not mean internal code is never tested; rather, **a contract suite has a distinct goal**: protecting what consumers are permitted to see, through the exact public API consumers use.

## 2. Writing Contracts with Example Tables and Invariants Before Writing Java

For example, the team designs `inventory::availability` as a **read-only stock lookup** API to decide whether a request can be fulfilled at check time. We **explicitly define** the semantics for this lesson:

- Input is `StockRequest(sku, requested)` with non-blank SKU and `requested > 0`.
- Output is `StockQuote(sku, requested, available, canFulfill)`.
- `canFulfill` is true when `available >= requested`, including the **equality boundary**.
- Unknown SKUs return `available = 0` and `canFulfill = false`.
- Invalid inputs are rejected with `IllegalArgumentException`.
- Reads do not reserve inventory, mutate stock, or **guarantee checkout will succeed under concurrency**.

A **contract table** serving as test specification:

| Input / condition | Committed result | What is protected |
| --- | --- | --- |
| `SKU-101` has 5, requests 3 | Quote: `available=5`, `canFulfill=true` | In-stock branch |
| `SKU-101` has 5, requests **5** | Quote: `canFulfill=true` | Boundary `>=` rather than `>` |
| `SKU-101` has 5, requests 6 | Quote: `canFulfill=false` | Rejects exceeding stock |
| Unknown SKU, requests 1 | Quote: `available=0`, `canFulfill=false` | Unknown-SKU convention |
| Blank or null SKU | `IllegalArgumentException` | Input validation |
| `requested=0` or negative | `IllegalArgumentException` | Valid quantity domain |
| `check(null)` | `IllegalArgumentException` | API null-input rule |
| Same request called twice on unchanged snapshot | Equal quotes | Read-only/deterministic fixture behavior |

**Key point:** the convention "unknown SKU → available=0" is **this example's API choice**, not a universal warehouse rule. Another system might return `UNKNOWN_PRODUCT` or a typed exception. Contract tests must protect **the rules actually exposed**, not guess generic domain defaults.

### Criteria for a contract that survives refactoring

A stable contract typically specifies:

1. **Public types** consumers may use.
2. **Input constraints** and error conventions.
3. **Meaning of each output field**, including boundary cases.
4. **State or side effects** if the API is a command.
5. **Observation timing and transactions** if the API is asynchronous or touches a database.
6. **Non-promises**, e.g., a stock quote is not a reservation lock.

Without (6), consumers may mistake a state-reading API for a guarantee of availability at checkout time. Two teams could then write "passing" tests under incompatible assumptions.

## 3. Exposing Contracts via Named Interfaces Instead of Making the Whole Module Public

The model has two application modules:

```text
com.example.shop
├── ShopApplication.java
├── inventory/                                ← API provider module
│   ├── availability/
│   │   ├── package-info.java                ← @NamedInterface("availability")
│   │   ├── AvailabilityApi.java
│   │   ├── StockRequest.java
│   │   └── StockQuote.java
│   └── internal/
│       ├── DemoStockLevels.java             ← demo data
│       └── InventoryAvailabilityService.java
└── checkout/                                 ← consumer module
    ├── package-info.java                    ← inventory::availability
    ├── CheckoutDecision.java
    └── CheckoutDecisionService.java
```

```mermaid
flowchart LR
    subgraph INV["inventory (closed module)"]
        API["availability: AvailabilityApi"]
        REQ["StockRequest / StockQuote"]
        IMPL["internal: InventoryAvailabilityService"]
        STOCK["internal: DemoStockLevels"]
        IMPL -->|"implements"| API
        IMPL --> STOCK
        API --- REQ
    end
    subgraph CHECK["checkout (closed module)"]
        CS["CheckoutDecisionService"]
    end
    CS -->|"allowed: inventory::availability"| API
```

The diagram shows **Java code dependencies**: checkout knows only the `AvailabilityApi` contract and DTOs inside the named interface. It never imports `DemoStockLevels` or `InventoryAvailabilityService`. This is intentional modular structure, not just Java's `public` keyword.

Root Spring Boot class:

```java
// src/main/java/com/example/shop/ShopApplication.java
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

File `inventory/availability/package-info.java`:

```java
/**
 * Read-only stock availability API for other application modules.
 * Do not expose entities, repositories, or implementations on this interface.
 */
@org.springframework.modulith.NamedInterface("availability")
package com.example.shop.inventory.availability;
```

File `checkout/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::availability"
)
package com.example.shop.checkout;
```

**Meaning of `allowedDependencies`:** even if inventory has a default API in its root package, checkout **may only depend** on the `inventory::availability` named interface per the chosen contract. To let checkout use another API, the team must **review and explicitly grant permission** instead of opening the entire module.

### Defining input and output types inside the exposed API itself

```java
// inventory/availability/StockRequest.java
package com.example.shop.inventory.availability;

public record StockRequest(
        String sku,
        int requested
) {
    public StockRequest {
        if (sku == null || sku.isBlank() || requested <= 0) {
            throw new IllegalArgumentException(
                    "Invalid stock request"
            );
        }
    }
}
```

```java
// inventory/availability/StockQuote.java
package com.example.shop.inventory.availability;

public record StockQuote(
        String sku,
        int requested,
        int available,
        boolean canFulfill
) {}
```

```java
// inventory/availability/AvailabilityApi.java
package com.example.shop.inventory.availability;

public interface AvailabilityApi {

    StockQuote check(StockRequest request);
}
```

No signature in this public API returns `inventory.internal.StockEntity` or accepts an internal repository as a parameter. **The API contract uses types consumers are permitted to import**, and records keep outputs explicit rather than returning an opaque boolean.

Design note: the `StockQuote` record here has immutable components and fits simple data. When changing record components or canonical constructors, review **source/binary compatibility** with consumers, not just business tests.

## 4. Provider Implementation Backing the Contract Test

To keep the example focused on **API behavior**, the inventory module uses a fixed in-JVM data source. This is an educational fixture, **not a production inventory repository**.

```java
// inventory/internal/DemoStockLevels.java
package com.example.shop.inventory.internal;

import java.util.Map;
import org.springframework.stereotype.Component;

@Component
public class DemoStockLevels {

    private final Map<String, Integer> levels = Map.of(
            "SKU-101", 5,
            "SKU-EMPTY", 0
    );

    public int available(String sku) {
        return levels.getOrDefault(sku, 0);
    }
}
```

The provider implements the contract via the public interface:

```java
// inventory/internal/InventoryAvailabilityService.java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.availability.AvailabilityApi;
import com.example.shop.inventory.availability.StockQuote;
import com.example.shop.inventory.availability.StockRequest;
import org.springframework.stereotype.Service;

@Service
public class InventoryAvailabilityService
        implements AvailabilityApi {

    private final DemoStockLevels levels;

    public InventoryAvailabilityService(DemoStockLevels levels) {
        this.levels = levels;
    }

    @Override
    public StockQuote check(StockRequest request) {
        if (request == null) {
            throw new IllegalArgumentException(
                    "Stock request must not be null"
            );
        }

        int available = levels.available(request.sku());

        return new StockQuote(
                request.sku(),
                request.requested(),
                available,
                available >= request.requested()
        );
    }
}
```

This is the **provider implementation**. Outside the module, callers know only `AvailabilityApi`; even though internal classes are Java `public` for convenient Spring usage, they still sit outside the `availability` named interface.

**The chosen contract is directly realized:** at the equality boundary, `5 >= 5` is true; unknown SKUs have `available=0`; `null request` is rejected. Tests need not inspect `DemoStockLevels.levels` or implementation class names to verify behavior.

### What if `DemoStockLevels` is replaced by JPA?

In a real application, inventory might use a `StockRepository`, cache, or dedicated stock service. When swapping implementations while preserving the public API and business conditions, **response/validation contract tests remain valid**. However, fixtures must be prepared via a test datasource, migrations, or a **test-scoped fixture interface**; never add debug setters to the production public API just so tests can seed the database.

If the API requires post-commit reads, provider tests can still run under `@ApplicationModuleTest` with a database and proper transactions. **Never infer production transaction consistency** from the `Map.of` fixture in this example.

## 5. Provider Contract Test: Running Through the Real Public API in a Module Test

This is the **centerpiece** test. It resides in `com.example.shop.inventory` to select the right application module, uses `@ApplicationModuleTest(STANDALONE)`, and **injects only `AvailabilityApi`** — never the internal implementation.

```java
// src/test/java/com/example/shop/inventory/
// InventoryAvailabilityContractTest.java
package com.example.shop.inventory;

import com.example.shop.inventory.availability.AvailabilityApi;
import com.example.shop.inventory.availability.StockQuote;
import com.example.shop.inventory.availability.StockRequest;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@ApplicationModuleTest(mode = BootstrapMode.STANDALONE)
class InventoryAvailabilityContractTest {

    @Autowired
    AvailabilityApi api;

    @Test
    void acceptsRequestAtExactStockBoundary() {
        StockQuote quote = api.check(
                new StockRequest("SKU-101", 5)
        );

        assertThat(quote).isEqualTo(new StockQuote(
                "SKU-101", 5, 5, true
        ));
    }

    @Test
    void rejectsRequestExceedingAvailableStock() {
        StockQuote quote = api.check(
                new StockRequest("SKU-101", 6)
        );

        assertThat(quote).isEqualTo(new StockQuote(
                "SKU-101", 6, 5, false
        ));
    }

    @Test
    void acceptsPositiveRequestBelowStock() {
        StockQuote quote = api.check(
                new StockRequest("SKU-101", 3)
        );

        assertThat(quote.sku()).isEqualTo("SKU-101");
        assertThat(quote.requested()).isEqualTo(3);
        assertThat(quote.available()).isEqualTo(5);
        assertThat(quote.canFulfill()).isTrue();
    }

    @Test
    void unknownSkuReturnsUnavailableQuote() {
        StockQuote quote = api.check(
                new StockRequest("SKU-UNKNOWN", 1)
        );

        assertThat(quote).isEqualTo(new StockQuote(
                "SKU-UNKNOWN", 1, 0, false
        ));
    }

    @Test
    void invalidRequestsUseDocumentedExceptionType() {
        assertThatThrownBy(() ->
                new StockRequest(" ", 1))
                .isInstanceOf(IllegalArgumentException.class);

        assertThatThrownBy(() ->
                new StockRequest("SKU-101", 0))
                .isInstanceOf(IllegalArgumentException.class);

        assertThatThrownBy(() ->
                new StockRequest(null, 1))
                .isInstanceOf(IllegalArgumentException.class);

        assertThatThrownBy(() -> api.check(null))
                .isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void repeatedReadOfUnchangedFixtureIsStable() {
        StockRequest request = new StockRequest(
                "SKU-101", 4
        );

        StockQuote first = api.check(request);
        StockQuote second = api.check(request);

        assertThat(second).isEqualTo(first);
        assertThat(second.canFulfill()).isTrue();
    }
}
```

### What exactly does this test verify?

- A bean implementing `AvailabilityApi` **is registered in the inventory module** and injectable by interface.
- Against intentional fixtures, **every rule published in section 2** has an assertion.
- The **exact-stock** case distinguishes `>=` from `>`.
- Consumers can rely on the documented `StockQuote` without parsing log lines.
- Invalid inputs are rejected with **the documented exception type**, independent of mutable error messages.

### Limitations to state explicitly

**First**, `@ApplicationModuleTest` may spin up out-of-module Spring Boot/test infrastructure depending on configuration, yet **application module scope** remains narrowed. A passing test does not mean every production collaborator is present.

**Second**, this is the contract of the **provider backed by `DemoStockLevels`**. It does not prove SQL queries, transaction isolation, or real warehouse integration. When storage changes, keep the same contract semantics while replacing test fixtures/infrastructure for the real backend.

**Third**, `repeatedReadOfUnchangedFixtureIsStable` only guards **an unchanged fixture between two calls**, never guaranteeing real inventory stays unchanged during concurrent checkouts. A read-only availability API **is not a reservation mechanism**.

### Why not assert logger output or implementation class names?

The following checks miss the mark:

```java
// Weak: only shows some bean exists.
assertThat(api).isNotNull();

// Brittle: couples consumers to implementation names.
assertThat(api.getClass().getSimpleName())
        .contains("InventoryAvailabilityService");

// Wrong evidence source: log can fire before real output.
assertThat(capturedOutput).contains("Stock available");
```

Contract tests must fail when **public semantics break**, yet continue PASSING when the team swaps caches, repositories, loggers, or implementation names while honoring the promise.

## 6. Consumer-Driven Contract: Testing Checkout Against the Real Provider

Provider contracts protect `AvailabilityApi`'s general promises. The next step checks **critical usage paths checkout relies on**. This avoids a common failure mode: each team passes tests with its own fake, yet real integration breaks.

The consumer imports only types from the named interface:

```java
// checkout/CheckoutDecision.java
package com.example.shop.checkout;

public record CheckoutDecision(
        String sku,
        int requested,
        boolean accepted
) {}
```

```java
// checkout/CheckoutDecisionService.java
package com.example.shop.checkout;

import com.example.shop.inventory.availability.AvailabilityApi;
import com.example.shop.inventory.availability.StockQuote;
import com.example.shop.inventory.availability.StockRequest;
import org.springframework.stereotype.Service;

@Service
public class CheckoutDecisionService {

    private final AvailabilityApi availability;

    public CheckoutDecisionService(AvailabilityApi availability) {
        this.availability = availability;
    }

    public CheckoutDecision decide(String sku, int quantity) {
        StockQuote quote = availability.check(
                new StockRequest(sku, quantity)
        );

        return new CheckoutDecision(
                quote.sku(),
                quote.requested(),
                quote.canFulfill()
        );
    }
}
```

This is checkout's behavioral facade. It **does not reserve inventory** and creates no payment; it translates the availability contract result into an order-eligibility decision. Never stretch test conclusions to cover payments or order transactions.

### JUnit with `DIRECT_DEPENDENCIES`

Test placed in `com.example.shop.checkout`:

```java
// src/test/java/com/example/shop/checkout/
// CheckoutAvailabilityIntegrationTest.java
package com.example.shop.checkout;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@ApplicationModuleTest(
        mode = BootstrapMode.DIRECT_DEPENDENCIES
)
class CheckoutAvailabilityIntegrationTest {

    @Autowired
    CheckoutDecisionService checkout;

    @Test
    void acceptsExactStockThroughRealProvider() {
        CheckoutDecision decision = checkout.decide(
                "SKU-101", 5
        );

        assertThat(decision).isEqualTo(
                new CheckoutDecision("SKU-101", 5, true)
        );
    }

    @Test
    void refusesInsufficientStockThroughRealProvider() {
        CheckoutDecision decision = checkout.decide(
                "SKU-101", 6
        );

        assertThat(decision).isEqualTo(
                new CheckoutDecision("SKU-101", 6, false)
        );
    }

    @Test
    void rejectsBadQuantityAtPublicBoundary() {
        assertThatThrownBy(() ->
                checkout.decide("SKU-101", -1))
                .isInstanceOf(IllegalArgumentException.class);
    }
}
```

**Why `DIRECT_DEPENDENCIES`?** Checkout directly depends on `inventory::availability`. The test bootstraps **checkout and its real inventory dependency**, injects `InventoryAvailabilityService` as `AvailabilityApi`, and verifies consumer-provider integration does not drift.

This is a **consumer-driven integration check** for what checkout expects from the public API. It neither forces checkout to know inventory's internal classes nor mocks away the provider under verification.

### When consumer unit tests with fakes remain useful

When testing **many internal branches of checkout**, create a fake `AvailabilityApi` returning a scripted `StockQuote` for fast unit tests:

```java
AvailabilityApi fake = request -> new StockQuote(
        request.sku(), request.requested(), 0, false
);
```

Fakes answer "what does checkout do when the provider says out of stock?" However, **they do not prove the real provider behaves right** when stock equals demand or an SKU is unknown. Keep **provider contract tests** and at least one **consumer integration test** in CI to prevent semantic drift between modules.

In systems with multiple consumers, shared contract expectations can be grouped into a **shared test suite** (e.g., a JUnit interface with default test methods or a test-fixture module) so every provider implementation is checked consistently. Share only **contract meaning**, never internal repositories or forced storage structures across providers.

## 7. Using Negative Mutations to Prove the Contract Suite Protects

A contract test passing on baseline is not enough. Intentionally break one rule, run the matching tests, and **revert**. This verifies that contract prose has genuinely become executable assertions.

| Controlled mutation | Provider contract expectation | Consumer integration expectation | What is proven |
| --- | --- | --- | --- |
| Change `available >= requested` to `available > requested` | **FAIL** at quantity = 5 | **FAIL** at quantity = 5 | Tests cover boundary values |
| Always return `canFulfill = true` | **FAIL** at request 6 / unknown SKU | **FAIL** at request 6 | Negative branch covered |
| Unknown SKU throws exception instead of quote `0` | **FAIL** | FAILS only if consumer tests that case | Unknown-SKU semantics protected |
| Remove `request == null` check | **FAIL** on exception type (NPE instead of IAE) | May be unaffected | Error contract has stable type |
| Rename internal implementation class | **PASS** if API behavior stays intact | **PASS** | Tests do not lock down internals |
| Replace `DemoStockLevels` with JPA holding same data/outcomes | **PASS** with matching test infrastructure | **PASS** | Contract survives storage changes |
| Checkout imports `inventory.internal.DemoStockLevels` directly | Provider test may PASS | May PASS if data still matches | **Architecture gate** must block |
| Remove `@NamedInterface("availability")` | May compile within module | Context/model contract may fail | Named interface is an architectural API |
| Change `StockQuote` return type | Consumer source/tests may **fail to compile** | May fail to compile | Compiler is also a gate |
| Change only log format or `INFO` message | **PASS** | **PASS** | Logs are not part of the contract here |

The table lists **practice expectations**, not workspace test runs.

### Targeted mutations must be runnable

If you break architecture using a `package-private` internal class, Java fails to compile and the verifier never evaluates it. To isolate Modulith rules, put a `public` type in `inventory.internal` and give checkout a real field/signature reference to it. Java compiles, while `ApplicationModules.verify()` must FAIL under closed-module/named-interface rules.

Conversely, breaking **semantics** by turning `>=` into `>` touches no packages or metadata; the module graph stays identical, so `verify()` **may still PASS**. That is precisely why separate contract tests are needed.

### Do not treat method-call-counting tests as contracts

A test using Mockito `verify(availability).check(...)` only proves **the consumer called the dependency**, not that **the real provider returns accurate data**. It can help in interaction unit tests when genuinely guarding an interaction, but never replaces a **provider semantics contract**.

## 8. Keeping Contracts Stable When Changing Public Java Types

A public module API within the same repository is still an API: changing it can cause compile failures or semantic regressions in consuming modules. Contract tests should be reviewed alongside these changes.

### 8.1. Source compatibility and behavioral compatibility differ

| Change | Caught by compile errors? | Needs contract test/review? |
| --- | --- | --- |
| Rename `AvailabilityApi.check` | Consumer source usually fails to compile | Yes, callers must migrate intentionally |
| Change `StockRequest` parameter types | Consumer source may fail to compile | Yes, review input semantics and migration |
| Add component to Java record `StockQuote` | Callers using old constructor fail to compile; binary shape changes | Yes, especially consumers constructing records directly |
| Keep signature, change `>=` to `>` | **Not necessarily** | **Mandatory**, this is a behavioral break |
| Keep signature, unknown SKU starts throwing | **No** | Yes, callers may not handle the new error |
| Change internal repository or JPA entity | Usually does not break consumer compilation | Contract must still PASS; DB tests as needed |
| Add default method to interface | May be source-compatible depending on design | Yes, review new semantics and versioning |
| Switch API from synchronous to async | Consumer may fail to compile or timing semantics shift | Yes, waiting/timeout contracts must be designed |

For **Java records**, modifying record components is not a "harmless" field addition: canonical constructors, equality, accessors, and sometimes serialization libraries are affected. Never add components to public records without reviewing how consumers construct or serialize them.

### 8.2. Single-build tests are insufficient for binary compatibility

In a single-repo modular monolith, the compiler catches many signature changes when checkout and inventory build together. However, if a module API is **published as a library/binary** for external systems, a green fresh build **does not prove older binaries still run**.

When external consumers exist, add artifact compatibility checks (e.g., Revapi or japicmp per toolchain), versioning policies, cross-version contract suites, and migration plans. Do not treat `ApplicationModules.verify()` as a binary ABI verifier.

### 8.3. Do not let internal types leak into public signatures

Design counterexample:

```java
// AVOID: public module API returns an internal type.
public interface LeakyAvailabilityApi {
    com.example.shop.inventory.internal.StockRow check(String sku);
}
```

This snippet illustrates **API leakage risk** and assumes `StockRow` has Java visibility permitting reference; it is **not an implemented class** in the example. Consumers trying to use the return type become coupled to internal details.

Fix it with an exposed DTO like `StockQuote`. `ApplicationModules.verify()` guards **dependencies from consumers into unexposed packages**; it is not an absolute guarantee that automatically catches **every internal type hidden inside public signatures not yet used by consumers**. For critical API leakage prevention, rely on code review and consider ArchUnit/reflection rules checking public signatures, including generic type arguments, per organizational policy.

**Contract behavior and module API surface are two sides needing protection:** JUnit suites verify the API **works right**, while the module verifier and API reviews govern **who may use what**.

## 9. Purposefully Combining Contract Tests with Architecture, Events, and Databases

Do not turn a provider contract test into a full-app `@SpringBootTest` when the claim is simply that `AvailabilityApi.check` returns right quotes. Yet when a public module API produces side effects or events, widen scope to match **its published promises**.

### 9.1. Architecture gate for API usage permissions

A static JUnit test running alongside provider/consumer tests:

```java
// src/test/java/com/example/shop/ModulithArchitectureTest.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void consumersOnlyUsePublishedModuleApis() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test guards the `checkout → inventory::availability` relationship, yet **does not confirm** stock 5 accepts a request for 5. The provider contract suite handles that. If the architecture test PASSES while the contract FAILS, fix provider semantics; never solve it by widening `allowedDependencies`.

### 9.2. Transactional command APIs must test post-commit state

If a public API becomes `reserve(ReserveCommand)` promising durable stock reservation, assert:

- Command validation and return values per contract.
- Repository/DB state **after commit** and rollback on error.
- Concurrency and unique/optimistic locking when multiple requests contend for stock.
- Idempotency if clients may retry the same operation key.

A test mocking the repository and asserting a returned DTO **does not prove commit**. Use `@ApplicationModuleTest` with a real test DB inside provider scope, or `@SpringBootTest` if side effects span multiple modules.

### 9.3. Event-exposing APIs need separate event contracts

If inventory or checkout emits events, pick `@RecordApplicationEvents` / `ApplicationEvents` or `Scenario` based on the claim, filtering by `correlationId`/aggregate ID to avoid picking up unrelated events. Distinguish:

| Milestone | Appropriate assertion |
| --- | --- |
| Event of right type and payload published | `ApplicationEvents` or `Scenario` |
| Producer transaction committed | DB/transaction test |
| Another consumer module processed it | Integration test + consumer state |
| Publication marked completed in registry | Matching registry/backend test |

**Seeing an event alone does not prove a consumer updated its DB.** The Event Publication Registry (if used) has its own lifecycle and backend requirements; never infer registry completion from the test recorder.

### 9.4. Do not confuse "contract test" with HTTP API contracts

`AvailabilityApi` here is a **Java API inside a modular monolith**. If the product also exposes HTTP endpoints, OpenAPI schemas, and REST consumers, write HTTP contract tests at that boundary (status codes, media types, JSON fields, error codes). Never assume Java contract tests cover serialization, authentication, or wire compatibility.

## 10. Integrating Public Module Contracts into CI Quality Gates

A PR modifying inventory can break **semantics** without changing the dependency graph. Therefore, CI needs at least **two kinds of gates**, plus consumer tests as needed:

| Gate | Test | Regression blocked |
| --- | --- | --- |
| **Structural** | `ModulithArchitectureTest` | Named-interface violations, dependency cycles, bad `allowedDependencies` |
| **Provider contract** | `InventoryAvailabilityContractTest` | Broken public API boundary/validation/quoting |
| **Consumer integration** | `CheckoutAvailabilityIntegrationTest` | Checkout no longer collaborates with real implementation |
| **Persistence/event integration** (if present) | DB/Event tests in dedicated suite | Commits, listeners, retries, side effects |
| **Compatibility** (if API published as binary) | Build/ABI compatibility check | Broken binary contract |
| **Diagnostic artifacts** | JUnit reports, stack traces | Aids triage; does not replace assertions |

Gradle/JUnit 5 commands:

```bash
# Run provider contract alone while modifying inventory:
./gradlew test --tests 'com.example.shop.inventory.InventoryAvailabilityContractTest'

# Verify consumer with real implementation:
./gradlew test --tests 'com.example.shop.checkout.CheckoutAvailabilityIntegrationTest'

# Run architecture and suites in the test task:
./gradlew test
```

These commands **assume** the project uses the Gradle wrapper, JUnit 5, and configured test discovery. If integration tests live in Gradle `integrationTest` or Maven Failsafe, `test` does not automatically execute those suites.

### Illustrative GitHub Actions workflow

```yaml
name: Modulith public API contract gate

on:
  pull_request:

jobs:
  verify-public-module-api:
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

      - name: Architecture and public module API contracts
        run: bash ./gradlew --no-daemon test

      # Enable if repository defines integrationTest and DB tests:
      # - name: Persistence and event integration
      #   run: bash ./gradlew --no-daemon integrationTest

      - name: Preserve JUnit evidence
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: module-public-api-contract-reports
          path: |
            **/build/test-results/**/*.xml
            **/build/reports/tests/**
          if-no-files-found: warn
```

**This is illustrative YAML**, not executed against the lesson repository. It requires a Gradle wrapper, compatible JDK, Spring Boot/Spring Modulith dependencies, and matching test source sets. To block merges, configure **branch protection/rulesets requiring `verify-public-module-api` to pass**.

`if: always()` only preserves reports when tests FAIL; it **does not turn FAIL into PASS**. Never drop `InventoryAvailabilityContractTest` from the suite, exclude tests via filters, or catch exceptions and merely log warnings.

### When a gate FAILS, read errors by category

- **Compile FAIL:** API signatures, access modifiers, or dependencies changed; inspect consumer source and API contract.
- **Architecture FAIL:** checkout uses an unexposed type/package or disallowed relationship; fix the boundary.
- **Provider contract FAIL:** invalid input/output/validation; check the contract table in section 2.
- **Consumer integration FAIL:** real bean failed to bootstrap, bad wiring, or semantic mismatch between modules.
- **DB/event test FAIL:** transactions, listeners, persistence, retries, or fixtures need investigation; never loosen architecture rules to fix behavior.

Logs help locate causes, yet **JUnit assertions, compiler exit status, and CI required checks** decide the gate outcome.

## 11. Short Hands-On Exercise and Selection Checklist

### Context

The `inventory` module already exposes `AvailabilityApi.check`. In a PR, a developer changes how `canFulfill` is calculated and wants to make `DemoStockLevels` public so checkout can read faster. Reviewers need proof that (a) public API behavior has not regressed and (b) consuming modules do not cross exposed boundaries.

### Exercise

1. **Define the contract** per section 2: in-stock/out-of-stock/unknown-SKU branches, equality boundary, and invalid requests.
2. Create `inventory.availability`, `@NamedInterface("availability")`, `AvailabilityApi`, `StockRequest`, and `StockQuote`.
3. Keep `InventoryAvailabilityService` and `DemoStockLevels` inside `inventory.internal`. Consumers do not import internals.
4. Write `InventoryAvailabilityContractTest` with `@ApplicationModuleTest(STANDALONE)` and **inject only the `AvailabilityApi` interface**.
5. Assert full quotes at quantities 3, **5**, 6, and unknown SKU; test invalid/`null` requests by exception type.
6. Write `CheckoutDecisionService` using the public API and `CheckoutAvailabilityIntegrationTest` with `DIRECT_DEPENDENCIES`; check real results at quantities 5/6.
7. **Mutation A:** change `>=` to `>`. Both provider contract and consumer integration must **FAIL at the equality boundary**, while the architecture test may PASS.
8. **Mutation B:** unknown SKU starts throwing an exception. The unknown-SKU provider contract test must FAIL; note this as a semantic change, not a refactor.
9. **Mutation C:** checkout holds a field of type `inventory.internal.DemoStockLevels`. Java may compile, yet `ApplicationModules.verify()` must FAIL for violating the named interface.
10. **Mutation D:** rename the internal implementation while preserving API/behavior. Contract tests **still PASS**, proving they do not lock down internal details.
11. Review diffs of `package-info.java` and public Java records. Never widen `allowedDependencies` or APIs just to dodge errors without a design decision.
12. Run Gradle/JUnit suites in CI, verify in JUnit XML that tests actually ran, then **revert every mutation** before merging.

### Expected outcome matrix

| Change | Provider contract | Consumer integration | Architecture gate |
| --- | --- | --- | --- |
| Valid baseline | PASS | PASS | PASS |
| Change `>=` to `>` | **FAIL** at stock=5/request=5 | **FAIL** at boundary | May PASS |
| Unknown SKU stops returning quote 0 | **FAIL** | May PASS if unknown untested | May PASS |
| Provider returns `canFulfill=true` always | **FAIL** on insufficient stock | **FAIL** at request 6 | May PASS |
| Rename internal implementation | PASS | PASS | PASS if graph unchanged |
| Checkout imports `inventory.internal` | May PASS | May PASS | **FAIL** |
| Remove `@NamedInterface("availability")` | Module test may still run | Model/dependency config breaks | **FAIL / model error** |
| Public API signature changes | May fail to compile | May fail to compile | Caught before runtime |

The table states **exercise design expectations**, not results executed in the workspace.

### Public module API contract review checklist

- [ ] Public module API is **deliberately exposed**, using default API or appropriate `@NamedInterface`.
- [ ] DTOs/exceptions in public signatures leak no entities, repositories, or internal types.
- [ ] Contract documents **boundary values, errors, unknown inputs, and output semantics** rather than happy paths alone.
- [ ] Provider contract tests inject/call **the public interface**, independent of implementation names.
- [ ] Tests include at least one **equality-boundary** case or case clearly distinguishing plausible wrong implementations.
- [ ] Consumer integration tests use **the real provider** on key flows; fakes only isolate consumer logic.
- [ ] `ApplicationModules.verify()` runs separately to block unauthorized internal imports.
- [ ] When contracts promise databases/events/transactions, integration tests cover **the corresponding milestones**.
- [ ] Public record/signature changes and binary compatibility are reviewed according to how the module is distributed.
- [ ] CI discovers and runs all suites, fails loudly, keeps JUnit reports, and does not rely on grepping logs.
- [ ] Practice mutations are reverted; untested assumptions are explicitly stated.

### Key Takeaways

**Choose contract tests when protecting the promise of a public module API to its consumers:** accepted inputs, output data, errors, and boundary semantics. With Spring Modulith, place the API in an exposed package or `@NamedInterface`, test the real provider using `@ApplicationModuleTest` through its interface, and use `DIRECT_DEPENDENCIES` to verify consumer flows with the real provider when needed. Keep **`ApplicationModules.verify()`** as an independent structural gate — a valid dependency graph does not prove the API returns right results, and passing contract tests do not permit consumers to import internals. When APIs involve events or persistence, extend coverage with matching integration tests. In CI, every claim needs **a check capable of FAILING when the contract breaks**.

### References

- [Spring Modulith Reference — Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Framework Reference — Testing](https://docs.spring.io/spring-framework/reference/testing.html)
- [JUnit 5 User Guide — Writing Tests](https://junit.org/junit5/docs/current/user-guide/)
