# Choosing ApplicationModules.verify for Architectural Rules

A pull request adds a shipping feature. The `shipping` module starts importing `CheckoutService` from `checkout` to read order details, even though the design only allows `shipping` to consume events via `checkout::events`. An end-to-end test may still PASS because the code executes with valid data. However, **the dependency contract between application modules has been broken**.

This is when to choose **`ApplicationModules.verify()`**: the question to answer is **"Does the Java code still obey module architecture rules?"**, not "can a business scenario run?" Spring Modulith can analyze static relationships and report violations **even when the unauthorized import branch has never been executed**.

This lesson belongs to the **Choosing a Testing Strategy** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. The focus is on understanding the exact rules `verify()` checks, defining **closed-module boundaries**, `@NamedInterface`, and `@ApplicationModule(allowedDependencies = ...)`, creating a JUnit architecture gate, and intentionally injecting violations to verify the test genuinely FAILS. `@ApplicationModuleTest`, event/DB tests, and CI appear only as needed to demonstrate **the applicability and limits** of architectural verification.

> **Decision rule:** Use `ApplicationModules.verify()` when the invariant is about **dependencies between application modules, exposed APIs, dependency permissions, or cycles**. If the invariant is about **return values, event payloads, transactions, listeners, or databases**, write a separate behavioral test. For a PR that changes both, **two independent kinds of evidence** are required.

## 1. When Should a Requirement Become a `verify()` Rule?

Express the goal as a falsifiable statement.

| Requirement | Concrete invariant | Is `verify()` the primary tool? |
| --- | --- | --- |
| "Checkout may only query catalog for offers" | Dependencies from `checkout` to `catalog` go only through `catalog::offers` | **Yes** |
| "Shipping must not call checkout service" | `shipping` may only depend on `checkout::events` | **Yes** |
| "No one may use catalog's internal repository" | Other application modules do not reference `catalog.internal` | **Yes**, with closed modules |
| "No cycle between checkout ↔ shipping" | Module graph contains no unauthorized cycles | **Yes** |
| "Out-of-stock offers must be rejected" | Specific input produces the right result/exception | **No**, use a behavioral test |
| "Event carries the request correlation ID" | Published event payload is accurate | **No**, use an event test |
| "Listener retry must not create two shipments" | DB/side effect is idempotent | **No**, use an integration test |
| "Must complete within 500 ms" | Latency under defined environment/load | **No**, use performance/observability |

Changes worth **running the architecture gate** include: moving a class to another module, adding cross-module imports, exposing/modifying a named interface, creating a facade, editing `allowedDependencies`, changing module visibility, or adding a new module. There is no need to wait for an integration test to fail.

### A good invariant must describe the FAIL condition

Vague statement:

> "Modules should be independent and clean."

Testable statement:

> "No class in `shipping` may hold a field, parameter, return type, or call to `checkout.CheckoutService`; shipping may only use types from `checkout::events`."

With the second statement, you can write a **compilable violating class**, run `verify()`, and require JUnit to FAIL. If you cannot think of a case that makes the test FAIL, you may only have written a guidance document rather than an enforceable rule.

## 2. What Does `ApplicationModules.of(...).verify()` Verify?

Core API:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules =
        ApplicationModules.of(ShopApplication.class);

modules.verify();
```

`ApplicationModules.of(ShopApplication.class)` builds the application modules model based on the application class's package and **the configured module detection strategy**. `verify()` checks the architectural rules supported by Spring Modulith on that model:

1. **Cycles:** application modules do not form unauthorized dependency cycles.
2. **Published API boundaries:** external modules must not reference **unexposed** parts of a closed module.
3. **Explicit dependencies:** if a module declares `allowedDependencies`, its cross-module references must belong to the allowlist.

`verify()` reads **code relationships and metadata**, without requiring use cases to run or database records to be created. Architecture tests usually **do not need `@SpringBootTest`** or bootstrapping the full Spring `ApplicationContext`.

Pay attention to **scope**: the verifier can only inspect **the modules actually detected by the model** and **the rules currently declared**. If a package is omitted from the model, a module is opened as `OPEN`, or `allowedDependencies` is overly broadened, a PASS may still be valid under **the new configuration** while violating the team's intent. Thus, metadata review remains necessary.

### What `verify()` does not guarantee on its own

- Beans are properly provided by Spring DI across all profiles.
- Services return the right values or apply business rules properly.
- `ApplicationEventPublisher` emits the right payload and listeners process events.
- Transactions commit, the database holds data, or retries are idempotent.
- Reflection, class names in dynamic configuration, or HTTP/SQL behave as expected.
- Processing latency, queue depth, throughput, or production SLOs.

That is the boundary of **structural verification**. Never fix a behavioral bug by loosening `allowedDependencies`, and never use a behavioral test as proof that the entire dependency graph is valid.

## 3. A Three-Module Graph with Explicit Rules

Suppose `ShopApplication` is in `com.example.shop`; direct subpackages are application modules under default detection.

```text
com.example.shop
├── ShopApplication.java
├── catalog/                                  ← catalog module
│   ├── offers/
│   │   ├── package-info.java                ← @NamedInterface("offers")
│   │   └── OfferCatalog.java                ← public contract
│   └── internal/
│       └── StaticOfferCatalog.java          ← internal implementation
├── checkout/                                 ← checkout module
│   ├── package-info.java                    ← allowedDependencies=catalog::offers
│   ├── CheckoutService.java
│   └── events/
│       ├── package-info.java                ← @NamedInterface("events")
│       └── CheckoutPlaced.java
└── shipping/                                 ← shipping module
    ├── package-info.java                    ← allowedDependencies=checkout::events
    ├── ShippingQueries.java
    └── internal/
        └── CheckoutPlacedListener.java
```

Expected **Java dependency** graph:

```mermaid
flowchart LR
    subgraph Catalog["catalog (closed)"]
        Offer["offers: OfferCatalog"]
        Impl["internal: StaticOfferCatalog"]
        Impl -->|"implements"| Offer
    end
    subgraph Checkout["checkout (closed)"]
        Service["CheckoutService"]
        Event["events: CheckoutPlaced"]
        Service -->|"publish"| Event
    end
    subgraph Shipping["shipping (closed)"]
        Listener["CheckoutPlacedListener"]
        Queries["ShippingQueries"]
        Listener --> Queries
    end
    Service -->|"catalog::offers"| Offer
    Listener -->|"checkout::events"| Event
```

**Java dependency direction:** `checkout → catalog::offers` and `shipping → checkout::events`. **Business event direction:** checkout publishes, shipping consumes. Consuming an event **does not mean** checkout imports shipping; as long as checkout uses no shipping types, there is no reverse dependency.

### 3.1. Root application for building the module model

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

Do not treat folder paths alone as sufficient evidence that the model contains exactly three modules; with custom module detection or classes absent from the classpath, verify the detected model against the intended design.

## 4. Creating a Meaningful Named Interface

File `src/main/java/com/example/shop/catalog/offers/package-info.java`:

```java
/**
 * Offer lookup contract for modules outside catalog.
 * Does not expose entities, repositories, or cache implementations.
 */
@org.springframework.modulith.NamedInterface("offers")
package com.example.shop.catalog.offers;
```

Interface in the exposed package:

```java
// catalog/offers/OfferCatalog.java
package com.example.shop.catalog.offers;

import java.util.UUID;

public interface OfferCatalog {
    boolean isAvailable(UUID offerId);
}
```

Implementation owned by the module:

```java
// catalog/internal/StaticOfferCatalog.java
package com.example.shop.catalog.internal;

import com.example.shop.catalog.offers.OfferCatalog;
import java.util.UUID;
import org.springframework.stereotype.Component;

@Component
class StaticOfferCatalog implements OfferCatalog {

    @Override
    public boolean isAvailable(UUID offerId) {
        return offerId != null
                && !offerId.equals(new UUID(0L, 0L));
    }
}
```

`StaticOfferCatalog` is registered as a Spring bean, yet **the class resides in an internal subpackage**; other modules only need to use the `OfferCatalog` interface. A Java class can be `public` and **still not belong to the API exposed by Spring Modulith** if it lives inside the internal part of a closed module.

This illustrates why `@NamedInterface` is not merely documentation: it is a **constraint point** enabling `verify()` to distinguish valid references from unexposed implementation types.

## 5. Declaring Precise Dependency Permissions

File `checkout/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog::offers"
)
package com.example.shop.checkout;
```

File `shipping/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "checkout::events"
)
package com.example.shop.shipping;
```

The syntax `catalog::offers` combines a **module name** and a **named interface name**, not a Java import path. The first clause does not permit checkout to use all subpackages of catalog; the second clause does not permit shipping to use every public class in checkout's root package.

These are two **distinct** questions:

| Rule | What does it ask? |
| --- | --- |
| **Public API boundary** | "Is this type exposed by the owning module?" |
| **`allowedDependencies`** | "Even if the type is exposed, **is the consuming module allowed** to use that API?" |

A type may pass the first check yet be rejected by the second. For instance, `CheckoutService` in checkout's root package may belong to the default API, while shipping is only permitted to use `checkout::events`.

When a module needs an **additional** named interface, make an architectural decision before granting permission:

```java
// Syntax illustration only, assuming payments::api actually exists:
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "catalog::offers",
        "payments::api"
    }
)
package com.example.shop.checkout;
```

**Do not add `payments::api` just to turn a test green.** It must be a real, approved module/API. An explicit dependency list is effective when kept **narrow**, faithfully reflecting the relationships meant to be maintained.

Without declaring `allowedDependencies`, Spring Modulith still checks cycles and closed-module boundaries, but dependencies on **exposed** APIs may grow wider than intended. To enforce "shipping only receives events and does not call CheckoutService," an **explicit dependency policy** is needed.

## 6. Valid Dependencies in Java Code

### 6.1. Checkout imports the right catalog named interface

File `checkout/events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.checkout.events;
```

Event type:

```java
// checkout/events/CheckoutPlaced.java
package com.example.shop.checkout.events;

import java.util.Objects;
import java.util.UUID;

public record CheckoutPlaced(
        UUID checkoutId,
        UUID offerId,
        UUID correlationId
) {
    public CheckoutPlaced {
        Objects.requireNonNull(checkoutId, "checkoutId");
        Objects.requireNonNull(offerId, "offerId");
        Objects.requireNonNull(correlationId, "correlationId");
    }
}
```

Service in checkout's root package:

```java
// checkout/CheckoutService.java
package com.example.shop.checkout;

import com.example.shop.catalog.offers.OfferCatalog;
import com.example.shop.checkout.events.CheckoutPlaced;
import java.util.Objects;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    private final OfferCatalog offers;
    private final ApplicationEventPublisher events;

    public CheckoutService(
            OfferCatalog offers,
            ApplicationEventPublisher events) {
        this.offers = offers;
        this.events = events;
    }

    public UUID start(UUID offerId, UUID correlationId) {
        Objects.requireNonNull(offerId, "offerId");
        Objects.requireNonNull(correlationId, "correlationId");

        if (!offers.isAvailable(offerId)) {
            throw new IllegalStateException("Offer unavailable");
        }

        UUID checkoutId = UUID.randomUUID();

        events.publishEvent(new CheckoutPlaced(
                checkoutId, offerId, correlationId
        ));

        return checkoutId;
    }
}
```

**Actual boundary:** `CheckoutService` has only one cross-module dependency, on `catalog.offers.OfferCatalog`. It never imports `catalog.internal.StaticOfferCatalog`, even though that implementation provides the bean.

This illustration does not persist checkout to a database, uses no transaction, and provides no durable event delivery guarantees. Its purpose is to establish an **analyzable dependency graph**; runtime reliability requires separate tests.

### 6.2. Shipping imports the event without calling checkout service

Query API in shipping's root package:

```java
// shipping/ShippingQueries.java
package com.example.shop.shipping;

import java.util.UUID;

public interface ShippingQueries {
    boolean wasScheduled(UUID checkoutId);
}
```

Internal listener:

```java
// shipping/internal/CheckoutPlacedListener.java
package com.example.shop.shipping.internal;

import com.example.shop.checkout.events.CheckoutPlaced;
import com.example.shop.shipping.ShippingQueries;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class CheckoutPlacedListener implements ShippingQueries {

    private final Set<UUID> scheduled =
            ConcurrentHashMap.newKeySet();

    @EventListener
    void on(CheckoutPlaced event) {
        scheduled.add(event.checkoutId());
    }

    @Override
    public boolean wasScheduled(UUID checkoutId) {
        return scheduled.contains(checkoutId);
    }
}
```

Here `shipping` references **`checkout.events.CheckoutPlaced`**, which belongs to the permitted named interface. There is no import of `checkout.CheckoutService`.

The default synchronous `@EventListener` simply gives the example an easily observable event flow without transactions. If switched to an after-commit `@ApplicationModuleListener`, dedicated transaction/listener tests are needed; **`verify()` does not observe runtime timing**.

## 7. Standalone JUnit Architecture Test

Place the test in the root package to verify **the entire application module model** rather than a single service:

```java
// src/test/java/com/example/shop/ModulithArchitectureTest.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void dependenciesRespectPublishedModuleContracts() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This is a minimal JUnit 5 test. Neither `@SpringBootTest`, `@Autowired`, nor a datasource is required when solely checking module dependencies. The verifier analyzes the code structure and **fails** if any supported violation is found; the call finishes normally when the model is valid.

You could wrap `verify()` in `assertDoesNotThrow`, though it is unnecessary: calling it directly states clearly **what the oracle is**. Do not assert the text of `ApplicationModules.toString()` or search for `"No violations"` in logs.

### Why must test discovery be verified?

An architecture test **never executed by the JUnit runner** protects nothing, even though the file sits in the repository. When inspecting CI results:

- Ensure `ModulithArchitectureTest` appears in JUnit XML/reports.
- Verify no `skipTests`, `-x test`, or filter drops the test.
- Confirm the root class `ShopApplication` resolves to **the intended set of modules**.
- Inject an intentional violation and verify **the job status turns FAIL**.

## 8. Mutation 1: Java `public` Yet Still Violating Internal API

This is a strong test case for **closed-module visibility**.

Temporarily create a public type **inside** catalog:

```java
// catalog/internal/CatalogSnapshot.java — for testing only
package com.example.shop.catalog.internal;

public class CatalogSnapshot {
    public String storageKey() {
        return "catalog-only";
    }
}
```

Create a class in checkout with a real dependency on that type:

```java
// checkout/internal/IllegalCatalogAccess.java — counterexample
package com.example.shop.checkout.internal;

import com.example.shop.catalog.internal.CatalogSnapshot;

class IllegalCatalogAccess {

    private final CatalogSnapshot snapshot;

    IllegalCatalogAccess(CatalogSnapshot snapshot) {
        this.snapshot = snapshot;
    }

    String readInternalKey() {
        return snapshot.storageKey();
    }
}
```

**Expected outcome:**

1. Java compiles because `CatalogSnapshot` is `public`.
2. `verify()` **FAILS** because checkout uses a part of catalog not exposed via `catalog::offers`.
3. Behavior tests that never touch `IllegalCatalogAccess` may still PASS — hence they cannot replace the architecture gate.

**Important detail:** merely adding an unused `import` statement might not create a dependency in bytecode. To exercise the verifier, genuinely use the type in a **field, method signature, or invocation**. If the class were package-private, the compiler would block the import before `verify()` ran, failing to isolate the Modulith rule.

After the mutation, remove both temporary classes to return to baseline.

## 9. Mutation 2: Already `public` Type, Yet Consumer Lacks Permission

`CheckoutService` lives in checkout's root package, which is part of the closed module's default API. However, `shipping` only has permission for `checkout::events`.

Add a temporary class in shipping:

```java
// shipping/internal/IllegalServiceAccess.java — counterexample
package com.example.shop.shipping.internal;

import com.example.shop.checkout.CheckoutService;

class IllegalServiceAccess {

    private final CheckoutService checkoutService;

    IllegalServiceAccess(CheckoutService checkoutService) {
        this.checkoutService = checkoutService;
    }
}
```

**Expected outcome:** Java compiles. `verify()` **FAILS** on `allowedDependencies`, even though `CheckoutService` belongs to the module's default API. This highlights the distinction:

| Rule | `CheckoutService` in root package | Conclusion |
| --- | --- | --- |
| API boundary | Root class may be exposed by default | Not necessarily a visibility violation |
| `shipping.allowedDependencies = "checkout::events"` | Does not belong to the `events` named interface | **Violates explicit dependency policy** |

If `allowedDependencies` were removed, this reference **might** no longer be blocked by the explicit dependency rule; that is why you must specify the exact policy the team wants to protect.

Do not fix this by turning `shipping` into `OPEN` or deleting the rule. If shipping needs checkout data, design a **deliberate new named interface** or add an appropriate event contract, then review the impact before granting permission.

## 10. Mutation 3: Cycles Remain Illegal Even When Each Edge Is Permitted

In the baseline, shipping depends on checkout via the event type. Intentionally make checkout reference back into shipping:

```java
// checkout/internal/IllegalShippingBackReference.java
package com.example.shop.checkout.internal;

import com.example.shop.shipping.ShippingQueries;
import java.util.UUID;

class IllegalShippingBackReference {

    private final ShippingQueries shipping;

    IllegalShippingBackReference(ShippingQueries shipping) {
        this.shipping = shipping;
    }

    boolean wasScheduled(UUID checkoutId) {
        return shipping.wasScheduled(checkoutId);
    }
}
```

Now the graph has **both directions**:

```text
shipping   --> checkout::events
checkout   --> shipping
```

With the original `checkout.allowedDependencies = "catalog::offers"`, the new relationship also violates explicit dependencies. To **isolate the cycle rule** in a practice branch, temporarily permit the second edge:

```java
// ONLY FOR CYCLE EXPERIMENTATION; DO NOT KEEP.
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "catalog::offers",
        "shipping"
    }
)
package com.example.shop.checkout;
```

Both edges are now declared **allowed** under explicit dependencies, yet they still form a **module cycle**, so `verify()` must **FAIL due to the cycle**. This proves that **allowing a dependency does not permit a cycle**.

After observing the FAIL, delete the invalid class and restore `allowedDependencies = "catalog::offers"`.

## 11. Mutation 4: Removing `@NamedInterface` Breaks the Contract

At baseline, package `catalog.offers` has:

```java
@org.springframework.modulith.NamedInterface("offers")
package com.example.shop.catalog.offers;
```

Try removing the annotation while keeping:

- `CheckoutService` still importing `catalog.offers.OfferCatalog`;
- `checkout/package-info.java` still stating `allowedDependencies = "catalog::offers"`.

Then the named interface `catalog::offers` **is no longer exposed as before**. `verify()` or building/validating the module model **must not PASS as at baseline**; the exact error reporting depends on version and configuration.

This experiment matters because **a `public` Java interface in a subpackage does not automatically become a Modulith named interface**. Moving `OfferCatalog` to the `catalog` root package is also an API change, even though imports could be adjusted to compile.

### A note on modifying metadata

If a team **intentionally** moves an internal repository into an exposed package, or widens `allowedDependencies` to legitimize an import, the verifier may PASS because it is enforcing **the new rules**. Therefore, do not merely ask "is CI green?"; review **`package-info.java` diffs**, public API scope, and the architectural decision behind the change.

## 12. Violation Verification Matrix

| Variant | Rule protected | Expected `verify()` | Behavioral test needed? |
| --- | --- | --- | --- |
| Checkout uses `catalog.offers.OfferCatalog` | Exposed named interface + permission | PASS if rest of model is valid | Yes, to verify offer availability |
| Checkout uses `catalog.internal.CatalogSnapshot` | Closed-module boundary + allowedDependencies | **FAIL** | Not needed to catch bad import |
| Shipping uses `checkout.CheckoutService` | Explicit dependency allows events only | **FAIL** | Behavior may still PASS |
| Shipping uses `checkout.events.CheckoutPlaced` | Right named interface | PASS if rest of model is valid | Yes, to verify event handling |
| Checkout ↔ shipping with both edges temporarily allowed | Module cycle | **FAIL** | Not needed to catch cycle |
| Remove `@NamedInterface("offers")` | Module API no longer matches declaration | **FAIL / model error** | May still need wiring tests |
| Event emitted with wrong correlation ID | Runtime payload | May PASS | **Yes** |
| Listener fails to create shipment | Runtime side effect | May PASS | **Yes** |
| Transaction rolls back after publish | Transaction/data consistency | May PASS | **Yes** |
| Switch module to open / loosen rules | Rules themselves changed | May PASS under new rules | **Requires architecture review** |

These are **design-grounded expectations**, not JUnit output run locally. Specific exception class names and message strings can vary, so avoid using log regexes as primary tests.

## 13. `@ApplicationModuleTest` Complements Rather Than Replaces `verify()`

An `@ApplicationModuleTest` bootstraps the module's Spring context and exercises behavior. It is suited for verifying bean injection, input conditions, and event payloads. Example testing `checkout` with the real `catalog` module:

```java
// src/test/java/com/example/shop/checkout/CheckoutBehaviorTest.java
package com.example.shop.checkout;

import com.example.shop.checkout.events.CheckoutPlaced;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;
import org.springframework.test.context.event.ApplicationEvents;
import org.springframework.test.context.event.RecordApplicationEvents;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
@RecordApplicationEvents
class CheckoutBehaviorTest {

    @Autowired
    CheckoutService checkout;

    @Autowired
    ApplicationEvents recordedEvents;

    @Test
    void publishesCheckoutEventWithSameCorrelation() {
        UUID offerId = UUID.randomUUID();
        UUID correlationId = UUID.randomUUID();

        UUID checkoutId = checkout.start(
                offerId, correlationId
        );

        var matches = recordedEvents.stream(CheckoutPlaced.class)
                .filter(event ->
                        correlationId.equals(event.correlationId()))
                .toList();

        assertThat(matches).hasSize(1);
        assertThat(matches.get(0).checkoutId())
                .isEqualTo(checkoutId);
        assertThat(matches.get(0).offerId())
                .isEqualTo(offerId);
    }
}
```

`DIRECT_DEPENDENCIES` tells the checkout test to bootstrap the catalog module as a direct dependency, supplying the real `OfferCatalog`. In `STANDALONE`, a stub for that interface might be needed.

**However, this test does not actively verify** whether a class in shipping illegally imports `CheckoutService`. Shipping is an event **consumer**, not automatically a dependency of checkout; the checkout test may not bootstrap shipping at all. `ApplicationEvents` only records events **published within the Spring Test context**, without proving that shipping processed them or the database committed.

| Claim | Primary check |
| --- | --- |
| No unauthorized cross-module imports | `ApplicationModules.verify()` |
| Checkout injects `OfferCatalog` | `@ApplicationModuleTest(DIRECT_DEPENDENCIES)` |
| Checkout publishes right `CheckoutPlaced` | `ApplicationEvents` / `Scenario` |
| Shipping listener updated state | Integration test including publisher + consumer |
| Transaction/order/shipment committed | DB/integration test with real transactions |
| Registry pending/completed/retry is accurate | Appropriate publication backend/API test |

Do not switch to `@SpringBootTest` to "check if there are architecture violations": Spring can happily wire boundary-breaking dependencies. Conversely, when verifying `AFTER_COMMIT` listeners and JDBC/JPA, `verify()` alone cannot be used.

## 14. Integrating the Architecture Gate into CI

Because `verify()` is a **Java API**, the practical setup is invoking it from JUnit and running the test runner. There is no built-in `./gradlew verify` task by default.

Example with Gradle:

```bash
# Run the architecture test during development:
./gradlew test --tests 'com.example.shop.ModulithArchitectureTest'

# Run all tests attached to the test task:
./gradlew test
```

With configured Maven/Surefire:

```bash
mvn -B -Dtest=ModulithArchitectureTest test
```

Running only `test` does not guarantee that integration suites split into Gradle `integrationTest` or Maven Failsafe will execute. **The architecture gate should belong to a mandatory task/job**, while transaction/event/DB tests are added to appropriate jobs.

### GitHub Actions example

```yaml
name: Modulith architecture verification

on:
  pull_request:

jobs:
  structural-gate:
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

      - name: Verify module architecture
        run: bash ./gradlew --no-daemon test --tests 'com.example.shop.ModulithArchitectureTest'

      - name: Run module behavior tests
        run: bash ./gradlew --no-daemon test

      - name: Keep JUnit reports on failure
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: modulith-architecture-reports
          path: |
            **/build/test-results/**/*.xml
            **/build/reports/tests/**
          if-no-files-found: warn
```

This is an **illustrative pipeline**, not executed against the lesson repository. It requires a Gradle wrapper, compatible JDK, and properly managed Spring Modulith/JUnit dependencies. For tests requiring a database, separate infrastructure and integration tasks must be added.

To block merges, the repository needs **branch protection/rulesets requiring the `structural-gate` job to succeed**. Uploading JUnit reports with `if: always()` aids investigation rather than turning FAIL into PASS.

### When the gate FAILS, what should you read first?

1. The **source** module introducing the dependency, e.g., shipping.
2. The **target** module, package, and type being referenced.
3. Which rule failed: boundary, explicit dependencies, or cycle.
4. Which commit/file added the dependency.
5. The proper fix is removing the internal import, exposing a narrow contract, or reversing the dependency direction — **not automatically loosening rules**.

Do not assert on the log string `"Modules verified"`. `verify()` itself establishes the JUnit PASS/FAIL condition; logs and diagrams only assist diagnosis.

## 15. Ways to Turn the Gate Green While Breaking Design

| Hasty workaround | Consequence | Better approach |
| --- | --- | --- |
| Add every module to `allowedDependencies` | Loses dependency restrictions | Permit only purposeful named interfaces |
| Convert module to open | May expose too many implementation details | Keep closed module and create a narrow API |
| Move internal repository to root API | Leaks persistence details | Use facade/port/event contract |
| Remove architecture test from CI | Stops catching static regressions | Require status check for `verify()` |
| Print `ApplicationModules.toString()` only | Produces diagram with no assertion | Call `verify()` |
| Catch exception and log warning only | Test PASSES despite violations | Let exception FAIL JUnit |
| Snapshot exact verifier error text | Brittle across versions | Verify rules, inspect diagnostics |
| Assume every package is a module | May miss parts of codebase | Check model scope |
| Use `@SpringBootTest` instead of architecture rules | Wiring may succeed despite bad imports | Combine two independent gates |

If shipping genuinely needs to query checkout state, evaluate whether the **event payload** lacks stable data or whether a **narrow query named interface** should be exposed. API decisions must stem from domain needs and the dependency model, not from "adding permissions to stop the test from being red."

## 16. Limitations of `verify()` and Complementary Rules

`ApplicationModules.verify()` is a strong baseline for the **application module model**, not a checker for every organizational rule.

- **Runtime/dynamic references:** reflection or class names in configuration can create runtime links without appearing as ordinary static dependencies.
- **Layering inside a module:** rules such as "controllers must not call repositories directly" within the same module may need supplemental ArchUnit/custom rules.
- **Already-widened APIs:** the verifier enforces **current** rules, unaware of historical intent if a PR expands the public surface.
- **Behavioral correctness:** valid dependencies do not guarantee business conditions, idempotency, transactions, or event listeners work properly.
- **Operational correctness:** CPU, memory, latency, database locks, and retries require metrics, load tests, or integration tests.

When internal invariants fall outside default rules, add **dedicated ArchUnit rules** in a separate JUnit architecture suite. Yet there is no need to rebuild application module boundary rules from scratch when Spring Modulith already provides `verify()`.

## 17. Hands-On Exercise: Proving the Gate Catches Boundary Violations

### Context

The team is reviewing a change that makes `shipping` call `CheckoutService` directly. The original architectural requirement is that shipping only consumes `checkout::events`. You need clear enough evidence so that a PR with an invalid dependency is blocked by CI, and a PR that only breaks the event payload is blocked by **behavioral tests**.

### Steps

1. Create the three modules `catalog`, `checkout`, and `shipping` matching the package tree in section 3.
2. Expose `catalog::offers` and `checkout::events` via `@NamedInterface`.
3. Declare `allowedDependencies = "catalog::offers"` and `allowedDependencies = "checkout::events"` on the respective consuming modules.
4. Make `CheckoutService` depend on the `OfferCatalog` interface rather than `StaticOfferCatalog`.
5. Write `ModulithArchitectureTest` with `ApplicationModules.of(ShopApplication.class).verify()`.
6. Run the architecture test; inspect the JUnit report and detected module scope.
7. **Mutation A:** place public `CatalogSnapshot` inside `catalog.internal` and reference it for real from checkout; expect gate **FAIL**.
8. Revert. **Mutation B:** give shipping a field of type `checkout.CheckoutService`; expect gate **FAIL** even though the target is in the default API.
9. Revert. **Mutation C:** have checkout reference `ShippingQueries`, temporarily allowing the edge to isolate the cycle; expect gate **FAIL** due to checkout ↔ shipping cycle.
10. Revert. **Mutation D:** remove `@NamedInterface("offers")`; confirm the model no longer honors the old contract.
11. Write a checkout behavioral test with `DIRECT_DEPENDENCIES` and `ApplicationEvents`, asserting `CheckoutPlaced` with correlation ID.
12. Corrupt the payload; `verify()` may PASS, yet the event test must **FAIL**.
13. Add the architecture test and module behavior tests to CI; retain JUnit XML; verify required status checks.
14. Revert all mutations and temporary metadata. Never keep permission-widening changes just to make the test suite green.

### Acceptance matrix

| Change | Java compile | `verify()` | Behavior test |
| --- | --- | --- | --- |
| Valid baseline | PASS | PASS | PASS with valid fixtures |
| Checkout uses public `catalog.internal.CatalogSnapshot` | May PASS | **FAIL** | May PASS |
| Shipping uses `checkout.CheckoutService` | PASS | **FAIL** on explicit dependencies | May PASS |
| Both cycle edges temporarily permitted | PASS if types valid | **FAIL** on cycle | Not needed to detect |
| Remove `offers` named interface | May PASS | **FAIL / model error** | May PASS |
| `CheckoutPlaced` carries wrong correlation ID | PASS | May PASS | **FAIL** |
| `OfferCatalog` bean not registered | PASS | May PASS | **FAIL** on bootstrap |
| Loosen rules to legitimize import | PASS | May PASS under new rules | May PASS; **requires review** |

The table reflects **design expectations**, not test results executed inside the workspace.

### Self-assessment questions

**1. Why choose `verify()` instead of only running `@SpringBootTest` when forbidding internal imports?** Because the invariant concerns static dependencies, whereas Spring can bootstrap and run properly despite boundary-violating dependencies.

**2. Is a Java `public` class in checkout's root package automatically usable by shipping?** No. It must also be permitted by shipping's `allowedDependencies` policy.

**3. Why did the mutation use a public type in `internal`?** So the compiler accepts it and Modulith rules — rather than Java visibility — are what detect the invalid relationship.

**4. What if `verify()` PASSES yet the listener fails to persist data?** Transaction, event, database, or integration tests are needed; do not alter architecture rules when the bug is runtime behavior.

**5. Why might an unused `import` line fail to trigger FAIL?** Because dependency analysis examines actual code relationships present in the model/bytecode; unused imports may be elided during compilation.

**6. How do you know the architecture gate is actually executed by CI?** Check test discovery, JUnit reports, exit codes / required checks, and a controlled mutation that forces the job to FAIL.

## 18. Checklist Before Finalizing a PR

- [ ] The claim being protected is a **module boundary, exposed API, explicit dependency, or cycle**.
- [ ] `ShopApplication` passed to `ApplicationModules.of(...)` accurately covers all modules under check.
- [ ] Named interfaces expose proper contracts; repositories/implementations remain internal.
- [ ] `allowedDependencies` reflects least-privilege permissions, not widened merely to avoid FAIL.
- [ ] JUnit calls `verify()` directly without catching exceptions and returning PASS.
- [ ] CI genuinely runs `ModulithArchitectureTest` and FAILS when testing an unauthorized import.
- [ ] Changes to `package-info.java` metadata are reviewed as API/architecture changes.
- [ ] Runtime behavior — event payloads, commits, listeners, DB, retries — has matching tests where needed.
- [ ] Logs, diagrams, or `toString()` are not used in place of assertions on invariants.
- [ ] Experimental mutations have been completely reverted.

## 19. Conclusion

**Choose `ApplicationModules.verify()` when the question is "Does the application modules' Java code still comply with architectural rules?"** Turn design intent into **closed-module boundaries, named interfaces, `allowedDependencies`, and cycle-free rules**; run an **independent JUnit architecture gate**, then intentionally violate it to prove it truly FAILS. Putting this gate in CI blocks bad dependencies even when behavioral tests remain green.

`verify()` does not verify transactions, event payloads, listeners, or production latency. For those goals, keep `@ApplicationModuleTest`, event/DB/integration tests, and observability as **complementary sources of evidence**, rather than stretching one check beyond its scope.

### References

- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [ArchUnit — Architecture Tests](https://www.archunit.org/)
