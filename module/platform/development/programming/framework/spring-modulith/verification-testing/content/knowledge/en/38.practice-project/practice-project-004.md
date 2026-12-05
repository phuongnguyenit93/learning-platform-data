# Declaring a Named Interface for the Public API

In the **Store Modular Monolith** practice project, the `inventory` module owns stock data; the `checkout` module only needs to ask *"is there enough stock for this quantity?"*. A quick shortcut is letting `checkout` directly inject `inventory.internal.StockBook`. Java may allow it if the class is `public`, yet that design forces `checkout` to know `inventory`'s storage details. When `inventory` switches to JPA or Redis, `checkout` is easily dragged along.

This lesson's task is to **declare a named interface dedicated to the public API**, rather than exposing all `inventory` code. Learners will create `inventory::availability`, define request/response types with clear semantics, implement an internal adapter, make `checkout` depend solely on the exposed interface, and then **prove with JUnit** that boundaries and contracts hold after refactoring.

This lesson belongs to the **Practice Project** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** track. The key acceptance point is **verifiable results**: the source code compiles under the module model, `ApplicationModules.verify()` PASSes on a valid design and FAILs when intentionally referencing an internal type, and `@ApplicationModuleTest` detects behavioral regressions on the public API.

> **Scope:** This is an exercise in designing and verifying a **Java API in Spring Modulith**, not building HTTP REST endpoints. The example uses fixed in-JVM stock to focus on `@NamedInterface`; when moving to a database or event-driven flow, dedicated integration tests matching those contracts are required.

## 1. Locking Down Requirements and Acceptance Criteria Before Creating Packages

Project business assumption: checkout staff need to verify the fulfillable quantity of a SKU, but must not modify stock or directly read inventory storage.

We select two **application modules**:

- **`inventory`**: owns the data and algorithm determining availability; exposes only one group of types for lookup purposes: `inventory::availability`.
- **`checkout`**: accepts use-case requests and uses `AvailabilityQuery`; does not reference entities, repositories, caches, or internal adapters of `inventory`.

### Criteria Requiring Evidence

| Code | Criterion | Verification Method |
| --- | --- | --- |
| **A1** | `inventory.availability` is exposed under the name `availability` | `package-info.java` + module model/architecture test |
| **A2** | `checkout` depends only on `inventory::availability` | `allowedDependencies` + `ApplicationModules.verify()` |
| **A3** | Classes in `inventory.internal` cannot be used by `checkout` | Public-internal mutation makes the architecture test FAIL |
| **C1** | API accepts valid SKU and quantity, returning enough data for `checkout` to decide | Provider contract test via `AvailabilityQuery` |
| **C2** | Sufficient stock **even when requested quantity equals available** | Boundary JUnit: available = requested |
| **C3** | Unknown SKUs and invalid inputs have deterministic behavior | Negative contract tests |
| **I1** | `checkout` invokes the real provider without importing the implementation | `@ApplicationModuleTest(DIRECT_DEPENDENCIES)` |
| **CI1** | Violating A2/A3 or C2/C3 turns CI red | Test discovery + required status check |

**Project contract definition:** `SKU-101` has 5 units, `SKU-EMPTY` has 0; any other SKU is treated as having 0. `requested` must be greater than 0, and SKU must not be null/blank; invalid input throws `IllegalArgumentException`. Result `fulfillable = (available >= requested)`. This is an **exercise convention**, not a universal rule for every inventory system.

**Out-of-scope non-guarantees:** the lookup command does not reserve stock, does not decrement stock, does not create an order, and does not guarantee stock will not be modified by another transaction. This keeps test assertions exact.

## 2. Creating the Project and Package Layout Reflecting Clean Boundaries

In a Spring Boot project using Java 17+ (e.g., Java 21), place the application class in the **parent** package of the application modules:

```text
src/main/java/com/example/store/
├── StoreApplication.java
├── inventory/                              # application module inventory
│   ├── availability/
│   │   ├── package-info.java              # @NamedInterface("availability")
│   │   ├── AvailabilityQuery.java         # public contract
│   │   ├── AvailabilityRequest.java       # public input
│   │   └── AvailabilityQuote.java         # public output
│   └── internal/
│       ├── FixedStockBook.java            # internal state/adapter
│       └── AvailabilityAdapter.java       # implements public contract
└── checkout/                               # application module checkout
    ├── package-info.java                  # allowedDependencies
    ├── CheckoutDecision.java
    └── CheckoutService.java

src/test/java/com/example/store/
├── ModulithArchitectureTest.java
├── inventory/AvailabilityContractTest.java
└── checkout/CheckoutInventoryIntegrationTest.java
```

With default module detection based on direct subpackages of the Spring Boot root, `inventory` and `checkout` are two application modules. If a project configures custom module detection, **you must cross-check the detected model against the two intended modules** before trusting `verify()` results.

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

### Required Dependencies

This is a **`dependencies` snippet**, assuming the build manages compatible Spring Boot and Spring Modulith versions via plugins/BOM and configures JUnit Platform:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter'
    implementation 'org.springframework.modulith:spring-modulith-starter-core'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}
```

You do not need H2, Testcontainers, JPA, or an external broker to verify **a named interface for a read-only API**. Adding a database only adds value if the exercise extends to real repository/migration queries. Do not treat database bootstrapping as a "must-have" prerequisite for a static dependency rule.

## 3. Declaring `@NamedInterface` and Defining the Complete Public Contract

**This is the central step of the project.** Place the annotation **on the package** containing the types to expose, in the exact file `inventory/availability/package-info.java`:

```java
/**
 * Public contract of inventory for availability lookups.
 *
 * Exposes only AvailabilityQuery and the request/response types.
 * Does not expose storage, repositories, or caches.
 */
@org.springframework.modulith.NamedInterface("availability")
package com.example.store.inventory.availability;
```

The value `"availability"` is the **named interface name**. Combined with the application module name `inventory`, consumers use the identifier **`inventory::availability`** in dependency rules. This is not a class name, URL, or Java import string.

### Input: A DTO Belonging to the Exposed Package Itself

```java
// inventory/availability/AvailabilityRequest.java
package com.example.store.inventory.availability;

public record AvailabilityRequest(
        String sku,
        int requested
) {
    public AvailabilityRequest {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException(
                    "SKU must not be blank"
            );
        }
        if (requested <= 0) {
            throw new IllegalArgumentException(
                    "Requested quantity must be positive"
            );
        }
    }
}
```

Using a record makes the request immutable for the declared components and enforces input validation at construction time. `requested` is a unit count, not a price or duration. This rule also means **clients cannot pass quantity=0 and expect the service to keep processing**.

### Output: Expose Required Data Without Exposing Implementation

```java
// inventory/availability/AvailabilityQuote.java
package com.example.store.inventory.availability;

public record AvailabilityQuote(
        String sku,
        int requested,
        int available,
        boolean fulfillable
) {}
```

### Public Interface

```java
// inventory/availability/AvailabilityQuery.java
package com.example.store.inventory.availability;

public interface AvailabilityQuery {

    AvailabilityQuote quote(AvailabilityRequest request);
}
```

Evaluating the three signatures above:

- `AvailabilityRequest`, `AvailabilityQuote`, and `AvailabilityQuery` all belong to the **exposed named interface**.
- No parameter, return type, or public exception forces `checkout` to import `inventory.internal`.
- The result includes `available` so `checkout` can explain its decision rather than receiving an uncontextualized boolean.

**There is no rule saying "every `public` class is a public module API."** Java `public` grants access at the language level; Spring Modulith also enforces **closed module** boundaries and **exposed** API portions. A `public class` in `inventory.internal` remains a module detail that `checkout` must not use.

### Why Must DTOs Reside in the Same Named Interface?

An easy anti-pattern to fall into: placing `AvailabilityQuery` in `inventory.availability` while having a method return `inventory.internal.StockRecord`. When a consumer calls the API, the internal type leaks into the signature and defeats the narrow exposed interface. **The contract must be self-contained regarding types consumers need to know**; with generic types, check generic type arguments and exception types too, not just the interface name.

## 4. Implementing Inside `internal` Without Expanding the Public API

Now create the real implementation. Fixed sample data makes it fast to read and test; internal code can later be swapped to JPA without changing the contract.

```java
// inventory/internal/FixedStockBook.java
package com.example.store.inventory.internal;

import java.util.Map;
import org.springframework.stereotype.Component;

@Component
class FixedStockBook {

    private final Map<String, Integer> available = Map.of(
            "SKU-101", 5,
            "SKU-EMPTY", 0
    );

    int unitsFor(String sku) {
        return available.getOrDefault(sku, 0);
    }
}
```

Both class and method can be **package-private** because the adapter calls it from the same `inventory.internal` package. This shrinks the Java API surface upfront, in addition to Spring Modulith's module rules.

```java
// inventory/internal/AvailabilityAdapter.java
package com.example.store.inventory.internal;

import com.example.store.inventory.availability.AvailabilityQuery;
import com.example.store.inventory.availability.AvailabilityQuote;
import com.example.store.inventory.availability.AvailabilityRequest;
import org.springframework.stereotype.Service;

@Service
class AvailabilityAdapter implements AvailabilityQuery {

    private final FixedStockBook stockBook;

    AvailabilityAdapter(FixedStockBook stockBook) {
        this.stockBook = stockBook;
    }

    @Override
    public AvailabilityQuote quote(AvailabilityRequest request) {
        if (request == null) {
            throw new IllegalArgumentException(
                    "Availability request must not be null"
            );
        }

        int available = stockBook.unitsFor(request.sku());

        return new AvailabilityQuote(
                request.sku(),
                request.requested(),
                available,
                available >= request.requested()
        );
    }
}
```

**Goal of this step:** Spring provides a bean implementing `AvailabilityQuery`, yet consumers **inject the interface**, not `AvailabilityAdapter`. Package-private implementation classes are valid under standard component scanning; the provider test will confirm Spring actually bootstraps the interface.

### Verifying with a Data Table

| Request | `available` | `fulfillable` |
| --- | ---: | --- |
| `("SKU-101", 3)` | 5 | `true` |
| `("SKU-101", 5)` | 5 | `true` |
| `("SKU-101", 6)` | 5 | `false` |
| `("SKU-EMPTY", 1)` | 0 | `false` |
| `("SKU-UNKNOWN", 1)` | 0 | `false` |

The boundary `requested == available` must **be accepted**; mutating `>=` to `>` will make the contract test FAIL. Changing how data is stored while keeping the contract table intact **should not** fail the public test.

## 5. Declaring That the Consumer May Use Only `inventory::availability`

Create `checkout/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::availability"
)
package com.example.store.checkout;
```

This is a **verifiable policy**: `checkout` is permitted to reference types in the `availability` group of `inventory`, but cannot freely access other packages inside `inventory`.

Checkout result API:

```java
// checkout/CheckoutDecision.java
package com.example.store.checkout;

public record CheckoutDecision(
        String sku,
        int requested,
        boolean accepted
) {}
```

Consumer service:

```java
// checkout/CheckoutService.java
package com.example.store.checkout;

import com.example.store.inventory.availability.AvailabilityQuery;
import com.example.store.inventory.availability.AvailabilityRequest;
import com.example.store.inventory.availability.AvailabilityQuote;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    private final AvailabilityQuery inventory;

    public CheckoutService(AvailabilityQuery inventory) {
        this.inventory = inventory;
    }

    public CheckoutDecision evaluate(String sku, int requested) {
        AvailabilityQuote quote = inventory.quote(
                new AvailabilityRequest(sku, requested)
        );

        return new CheckoutDecision(
                quote.sku(),
                quote.requested(),
                quote.fulfillable()
        );
    }
}
```

Here `checkout` **does not import** `FixedStockBook` or `AvailabilityAdapter`. If `inventory` changes its implementation, `checkout` source code continues using the **stable contract**.

### Distinguishing the Two Dependency Aspects

```mermaid
flowchart LR
    subgraph INV["Application module: inventory (closed)"]
        API["inventory::availability"]
        IMPL["inventory.internal"]
        IMPL -->|"implements"| API
    end
    subgraph CHECK["Application module: checkout"]
        USE["CheckoutService"]
    end
    USE -->|"allowed to use"| API
    USE -.->|"forbidden to use"| IMPL
```

Even with multiple packages inside `inventory`, the **architectural unit of decision** remains the application module. `inventory::availability` represents **an exposed set of APIs** within that module; it does not create an entirely new application module.

**Do not merely edit `allowedDependencies` after an unauthorized import appears.** If `checkout` genuinely needs new functionality, discuss opening a narrow named interface or intentionally adding a method to the existing contract, backed by behavioral contract tests and compatibility review.

## 6. Architecture JUnit: Proving Boundaries Are Accepted by the Verifier

Create the test in the application's root package:

```java
// src/test/java/com/example/store/ModulithArchitectureTest.java
package com.example.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void moduleDependenciesRespectPublishedInterfaces() {
        ApplicationModules.of(StoreApplication.class).verify();
    }
}
```

This test **does not need `@SpringBootTest`** and does not need a database. It verifies only the module model and the rules Spring Modulith supports, such as circular dependencies, accessing non-exposed parts of a closed module, and `allowedDependencies`.

### What Can a PASS Result Conclude?

- Static dependencies visible to the analyzer obey the rules across **the modules detected by the model**.
- `checkout` referencing `inventory.availability` is a valid relationship per metadata.
- No other violations supported by `verify()` exist in the current model.

**Do not infer:** that stock lookups calculate accurately, Spring beans are actually instantiated, transactions commit, or events reach consumers. Those conclusions require corresponding behavioral tests.

### An Inspection Call Not to Be Confused with the Verifier

```java
ApplicationModules modules =
        ApplicationModules.of(StoreApplication.class);

// Use when inspecting/investigating the model:
System.out.println(modules);

// Condition that makes JUnit FAIL if architecture is violated:
modules.verify();
```

`toString()` is a diagnostic aid; **do not snapshot its verbatim text** to replace `verify()`. Logging `"modules OK"` is not an assertion either.

### Test Evidence to Preserve

When running JUnit via Gradle/Maven, confirm that **`ModulithArchitectureTest` was actually discovered by the runner** in the test report. If the class was skipped due to filters, missing annotations, or skipped tasks, a green CI run does not mean the rules were verified.

## 7. Provider Contract Test and Consumer Module Test: Proving the API Works

A valid named interface name does not guarantee the implementation returns the right results. Therefore, the practice exercise requires **two layers of behavioral evidence** alongside `verify()`.

### 7.1. Provider Test Running Through the Exposed Interface

```java
// src/test/java/com/example/store/inventory/
// AvailabilityContractTest.java
package com.example.store.inventory;

import com.example.store.inventory.availability.AvailabilityQuery;
import com.example.store.inventory.availability.AvailabilityRequest;
import com.example.store.inventory.availability.AvailabilityQuote;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@ApplicationModuleTest(mode = BootstrapMode.STANDALONE)
class AvailabilityContractTest {

    @Autowired
    AvailabilityQuery availability;

    @Test
    void exactStockBoundaryIsFulfillable() {
        AvailabilityQuote result = availability.quote(
                new AvailabilityRequest("SKU-101", 5)
        );

        assertThat(result).isEqualTo(new AvailabilityQuote(
                "SKU-101", 5, 5, true
        ));
    }

    @Test
    void shortageDoesNotFulfillRequest() {
        AvailabilityQuote result = availability.quote(
                new AvailabilityRequest("SKU-101", 6)
        );

        assertThat(result).isEqualTo(new AvailabilityQuote(
                "SKU-101", 6, 5, false
        ));
    }

    @Test
    void unknownSkuIsUnavailable() {
        AvailabilityQuote result = availability.quote(
                new AvailabilityRequest("SKU-UNKNOWN", 1)
        );

        assertThat(result.available()).isZero();
        assertThat(result.fulfillable()).isFalse();
    }

    @Test
    void invalidInputIsRejectedByPublicContract() {
        assertThatThrownBy(() ->
                new AvailabilityRequest("", 1))
                .isInstanceOf(IllegalArgumentException.class);

        assertThatThrownBy(() ->
                new AvailabilityRequest("SKU-101", 0))
                .isInstanceOf(IllegalArgumentException.class);

        assertThatThrownBy(() -> availability.quote(null))
                .isInstanceOf(IllegalArgumentException.class);
    }
}
```

**Why inject `AvailabilityQuery` instead of `AvailabilityAdapter`?** The test must protect the promise visible to consumers. When the internal adapter switches from a map to JPA, the contract test can remain unchanged, needing only appropriate fixture/infrastructure configuration.

**Why test the equality boundary?** If the implementation is altered from `available >= requested` to `available > requested`, many happy-path tests still PASS; only the `5 == 5` case FAILs and pinpoints the contract regression.

### 7.2. Consumer Test Using Real Inventory, Not a Fake Provider

```java
// src/test/java/com/example/store/checkout/
// CheckoutInventoryIntegrationTest.java
package com.example.store.checkout;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest(
        mode = BootstrapMode.DIRECT_DEPENDENCIES
)
class CheckoutInventoryIntegrationTest {

    @Autowired
    CheckoutService checkout;

    @Test
    void checkoutConsumesThePublishedApi() {
        assertThat(checkout.evaluate("SKU-101", 5))
                .isEqualTo(new CheckoutDecision(
                        "SKU-101", 5, true
                ));

        assertThat(checkout.evaluate("SKU-101", 6))
                .isEqualTo(new CheckoutDecision(
                        "SKU-101", 6, false
                ));
    }
}
```

`DIRECT_DEPENDENCIES` boots `checkout` **and the `inventory` module it directly depends on**, allowing the test to exercise the real `inventory` implementation through the named interface. If using `STANDALONE` for `checkout`, you would normally have to supply an `AvailabilityQuery` test double; that test could check `checkout` logic, yet **it would not prove integration with the real provider**.

Another consumer test using a fake makes sense to isolate multiple `checkout` branches, but **fakes do not replace the provider contract**. The pair of tests above establishes two pieces of evidence: the provider implements the API accurately, and the consumer uses it properly inside a Spring context.

## 8. Running Negative Probes to Prove the Named Interface Is Protected

This is the most important part of the *practice project*: introduce a mutation, run the corresponding tests, record the expected failure, and **revert**. Tests that only PASS on the baseline are not enough to prove the gate catches violations.

### Mutation A — `public` Class Yet Inside `inventory.internal`

Temporarily create a Java `public` type:

```java
// inventory/internal/InternalStockState.java — only to test a violation
package com.example.store.inventory.internal;

public class InternalStockState {

    public int debugCount() {
        return 999;
    }
}
```

In `checkout`, add a **real** dependency:

```java
// checkout/IllegalInventoryAccess.java — DO NOT KEEP
package com.example.store.checkout;

import com.example.store.inventory.internal.InternalStockState;

class IllegalInventoryAccess {

    private final InternalStockState internal;

    IllegalInventoryAccess(InternalStockState internal) {
        this.internal = internal;
    }

    int read() {
        return internal.debugCount();
    }
}
```

**Expected:** Java compiles because `InternalStockState` is `public`. Yet `ApplicationModules.verify()` must **FAIL** because `checkout` used a **non-exposed** part of `inventory` outside `inventory::availability`. Provider behavior tests may still PASS because they do not invoke the offending class.

If you only write an unused `import` line, the compiler may strip the dependency from bytecode. That is why the mutation uses **a real field and method call**. Leaving `InternalStockState` package-private causes the compiler to block it before reaching the verifier; that tests Java visibility, not Spring Modulith boundaries.

### Mutation B — Type in the Default API Yet Outside `checkout`'s Permission

Suppose `inventory` has `public class InventoryAdmin` in the root package `com.example.store.inventory`. A type in the root package may belong to `inventory`'s **default API**, yet `checkout` is granted only **`inventory::availability`**. Have `checkout` hold a field of type `InventoryAdmin` and run `verify()`: expect **FAIL due to `allowedDependencies`**.

This experiment distinguishes two layers:

| Layer | Question |
| --- | --- |
| Exposed API | Is the class in the default API / named interface or internal? |
| Consumer dependency permission | Is this consumer permitted to use **that part of the API**? |

A type may pass the first layer while violating the second. Never delete `allowedDependencies` just to "let it pass" if the design policy restricts usage to availability only.

### Mutation C — Removing `@NamedInterface`

Delete the annotation in `inventory/availability/package-info.java` while **keeping** `allowedDependencies = "inventory::availability"` and the imports in `checkout`. At that point, the model no longer has the declared named interface `availability`; the verifier or module-model builder must report an error incompatible with the baseline. Exact error wording depends on the Spring Modulith version and **should not be asserted verbatim**.

### Mutation D — Breaking API Semantics

Change in `AvailabilityAdapter.quote(...)`:

```java
// Intentionally WRONG boundary mutation:
available > request.requested()
```

instead of `available >= request.requested()`. The architecture gate may still PASS because the dependency graph is unchanged, yet `AvailabilityContractTest.exactStockBoundaryIsFulfillable` and `CheckoutInventoryIntegrationTest` must FAIL.

**The four probes prove two distinct protections:** A/B/C confirm **named interfaces and dependency permissions** are enforced, while D confirms **API usage contracts** are protected.

### Expected Matrix

| Change | Compile | `verify()` | Provider Contract | Consumer Integration |
| --- | --- | --- | --- | --- |
| Valid baseline | PASS | PASS | PASS | PASS |
| `checkout` uses public class in `inventory.internal` | May PASS | **FAIL** | May PASS | May PASS |
| `checkout` uses ungranted default API | PASS | **FAIL** | May PASS | May PASS |
| Remove `@NamedInterface("availability")` | Java may compile | **FAIL/module model error** | May PASS | May be affected |
| Change `>=` to `>` | PASS | May PASS | **FAIL** on 5/5 | **FAIL** on 5/5 |
| Only rename internal implementation | PASS | PASS if graph unchanged | PASS | PASS |
| Put internal entity in API signature | May compile | Depends on dependency detected by model | Needs additional signature/API review | May affect compilation |

The cells above represent **design expectations**, not a report of having executed Gradle in the workspace. Do not keep mutations after testing; record the red → green evidence per test.

## 9. Keeping a Named Interface Valuable as Public APIs Evolve

Declaring `@NamedInterface` must not become a habit of "marking every package usable." A good public API has **a clear owner**, **stable semantics**, and **a narrow surface**.

### Changes That Must Be Reviewed as Contract Changes

| Change | Potential Impact | Verification Needed |
| --- | --- | --- |
| Rename `@NamedInterface("availability")` to `"stock"` | Consumer `allowedDependencies` loses the old identifier | Update intentionally, run `verify()` |
| Move `AvailabilityQuote` to an internal package | Consumer must import a non-exposed type | Compilation/architecture + API review |
| Change `quote(AvailabilityRequest)` signature | Consumers may fail to compile | Build + contract/integration tests |
| Keep signature yet change `>=` rule to `>` | Consumers compile yet semantics break | Provider/consumer contract tests |
| Add internal `StockEntity` to return type | Leaks persistence details into public API | Signature/generic type argument inspection |
| Swap internal map to JPA | Can preserve the public contract | Contract tests with appropriate fixtures/schema |
| Add default public API at `inventory` root | Can widen shared surface | Review, check `allowedDependencies` |
| Turn `inventory` into an open module | Can eliminate internal exposure limits | Requires explicit architectural decision |

**Compatibility note:** A `public` Java record is not an insignificant detail. Changing components of `AvailabilityQuote` affects its canonical constructor, accessors, equality, and potentially serialization. When consumers build in the same repository, the compiler catches many signature breaks; if the public API is also distributed as a binary/library, separate ABI and versioning checks are needed — `verify()` is not a binary compatibility tool.

### Avoiding Named Interface Abuse

- Do not mark all of `inventory.internal` as a named interface just so `checkout` can import repositories.
- Do not put JPA entities or `JdbcTemplate` into public signatures for consumer query convenience.
- Do not create duplicate named interfaces with overlapping meanings just to legalize existing bad dependencies.
- Do not allow `inventory::*` or open modules out of habit; grant explicit permissions matching policy and framework syntax supported by your version.
- Do not treat Java `public` and **public module API** as identical concepts.

If the module later needs to publish **events** to other modules, you can create a **second named interface** such as `inventory::events` in its own package. Event types/payloads and consumer permissions must then be reviewed/tested separately; do not mix event contracts into `availability` merely because both are "public."

### Boundary Between Structural and Behavioral QA

`ApplicationModules.verify()` inspects the detected dependency graph; it **does not guarantee every public signature is free of internal types that have no active consumer yet**. For strict API leakage policies, you can add ArchUnit or custom rules checking public method signatures; keep contract JUnit tests to protect semantics. Never over-interpret an architecture PASS as "every API design is flawless."

## 10. Running Acceptance, CI Quality Gate, and Extension Exercises

### 10.1. Running Tests in the Project

With Gradle and JUnit Platform configured:

```bash
# Check module boundaries:
./gradlew test --tests 'com.example.store.ModulithArchitectureTest'

# Test API provided by inventory:
./gradlew test --tests 'com.example.store.inventory.AvailabilityContractTest'

# Test consumer using the real provider:
./gradlew test --tests 'com.example.store.checkout.CheckoutInventoryIntegrationTest'

# Run the entire suite under the test task:
./gradlew test
```

With Maven/Surefire configured accordingly:

```bash
mvn -B test
```

**These are practice instructions, not commands executed during documentation authoring.** If the project has a separate `integrationTest` task/source set, invoke the right task with appropriate databases/containers; `test` does not automatically include every suite.

### 10.2. GitHub Actions Quality Gate

```yaml
name: Inventory named-interface verification

on:
  pull_request:

jobs:
  modulith-public-api:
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

      - name: Architecture and public API contracts
        run: bash ./gradlew --no-daemon test

      - name: Preserve test results
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: named-interface-reports
          path: |
            **/build/test-results/**/*.xml
            **/build/reports/tests/**
          if-no-files-found: warn
```

This workflow is illustrative; using it requires the wrapper, compatible Java, and appropriate dependencies/test tasks. To **block merges**, configure branch protection/rulesets requiring `modulith-public-api` to PASS. `if: always()` only preserves reports even when tests turn red; **it does not turn FAIL into PASS**.

### 10.3. Short Extension Exercises

Keep `AvailabilityQuery` intact, then perform:

1. **Intentionally** add `StockQuote.explanationCode` if the team needs to distinguish `INSUFFICIENT` from `UNKNOWN`; update the public contract, constructor calls, and tests. Discuss why changing Java record components impacts consumers.
2. Migrate `FixedStockBook` to an implementation reading a test database (JPA/JDBC) **without modifying `checkout`'s imports**. Keep the behavior assertions and add migration/transaction tests where needed.
3. Introduce mutation `checkout → inventory.internal`, prove the architecture gate turns red; revert.
4. Introduce mutation `available > requested`, prove the contract gate turns red; revert.
5. Propose another named interface `inventory::events` if business events need publishing. Specify which consumers are permitted to use it, and test event payloads with `ApplicationEvents` or `Scenario` once code actually publishes events.

### 10.4. Practice Handover Checklist

- [ ] `inventory/availability/package-info.java` properly declares `@NamedInterface("availability")`.
- [ ] `AvailabilityQuery` along with request/quote DTOs belong to the exposed package; no internal types appear in signatures.
- [ ] `FixedStockBook` and `AvailabilityAdapter` reside in `inventory.internal`; `checkout` injects only the interface.
- [ ] `checkout/package-info.java` restricts `allowedDependencies = "inventory::availability"`.
- [ ] `ModulithArchitectureTest` invokes `ApplicationModules.of(StoreApplication.class).verify()` and **is discovered by the runner**.
- [ ] `AvailabilityContractTest` tests the `5 == 5` boundary, shortage, unknown SKU, and invalid input.
- [ ] `CheckoutInventoryIntegrationTest` runs with `DIRECT_DEPENDENCIES` and the real provider.
- [ ] Internal-import mutation makes the architecture test **FAIL**; comparison mutation makes the contract test **FAIL**.
- [ ] All mutations have been reverted; the build and required tests PASS.
- [ ] CI runs the full suite, archives JUnit reports, and enforces a required status check.
- [ ] The team explicitly documents what is **not yet tested**: database transactions, concurrency, event delivery, and SLOs (none inferred from this lesson).

### Conclusion

**A named interface has value when the public API is narrowly exposed, consumer rules are explicit, and tests prove the boundary is genuinely enforced.** In this project, `@NamedInterface("availability")` defines what `inventory` exports; `allowedDependencies = "inventory::availability"` constrains `checkout`; `ApplicationModules.verify()` blocks shortcuts into `internal`; and `@ApplicationModuleTest` tests the contract through the real interface. Only when both the **architecture gate** and the **behavioral contract gate** work together can implementation migrations or package refactors proceed with low risk of silently breaking modularity.

### References

- [Spring Modulith Reference — Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Framework Reference — Testing](https://docs.spring.io/spring-framework/reference/testing.html)
