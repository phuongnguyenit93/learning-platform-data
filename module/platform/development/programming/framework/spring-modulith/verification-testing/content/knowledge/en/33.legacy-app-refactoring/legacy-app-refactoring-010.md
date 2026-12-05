# Preserving Behavior When Moving Classes Between Modules

> **Scenario:** A Spring Boot application currently keeps pricing logic inside the `order` module. After extracting a `pricing` module, the pricing class moves to its rightful business owner. Spring Modulith can verify the new dependency direction, yet **green architecture tests do not mean legacy behavior was preserved**. This lesson guides locking the business contract first, moving classes step by step, and proving results, Spring bean wiring, and side effects remain equivalent.

## 1. Define what "preserving behavior" means

Moving a class is safe only when everything callers care about stays unchanged. Never settle for matching method signatures or green compilation alone:

| Caller observation | What must stay intact after moving | How to gather evidence |
|---|---|---|
| Return values | Values, decimal precision, ordering/sorting if any | Characterization tests with locked inputs |
| Exceptions | Exception types, failure conditions, messages if part of contract | JUnit `assertThrows` + message assertion if API-bound |
| Side effects | DB rows, external call counts, emitted events | Integration tests or test adapters |
| Transactions | Commit/rollback, flush timing, required isolation | Tests using the same transaction manager and DB |
| Timing | Sync/async, retries, idempotency, acceptable latency | Event/scenario tests with await conditions |
| Runtime wiring | Right Spring beans, scopes/proxies/qualifiers, component scan | `@ApplicationModuleTest` or context tests |
| Data contracts | JSON fields, HTTP statuses, message schemas, table/column names | API/serialization/schema contract tests |

To avoid ambiguity, write an **invariant sheet** upfront for the code being moved: "Given `unitPrice=19.99`, `quantity=2`, `discountRate=0.10`, total returns `35.98`; `HALF_UP` rounding to 2 decimals; identical exception conditions on null; call executes synchronously." This serves as concrete acceptance criteria for the PR.

## 2. Choose low-risk cut lines by class type

Before moving a file, classify what kind of component it is:

1. **Pure Java calculation class:** minimal dependencies and zero I/O; easiest to move, ideal as step one.
2. **Spring `@Component`/`@Service`:** requires checking constructor injection, `@Qualifier`, scopes, proxies, and component scanning.
3. **`@Transactional` service:** moving can alter Spring proxy boundaries or transaction boundaries.
4. **JPA `@Entity`/`@Repository`:** carries risks around entity scanning, table mappings, identifiers, cascades, and schema migrations.
5. **`@EventListener`/`@ApplicationModuleListener`:** involves transaction semantics, event timing, retries, and ordering; requires different tests than synchronous methods.
6. **Public DTOs/events/exported classes:** may constitute contracts over JSON, reflection, or binary compatibility with consumers.

Prefer **extracting a small contract first and moving the implementation second**. Never treat a clean move of a pure Java calculator as proof that moving repositories or event listeners is equally safe.

## 3. Lock behavior with characterization tests before refactoring

Example before moving:

~~~text
com.acme.shop/
  ShopApplication.java
  order/
    OrderManagement.java
    internal/OrderPriceCalculator.java
  inventory/
    ...
~~~

This class sits under the wrong business owner, yet its calculation is already relied upon by customers:

~~~java
// src/main/java/com/acme/shop/order/internal/OrderPriceCalculator.java
package com.acme.shop.order.internal;

import java.math.BigDecimal;
import java.math.RoundingMode;
import org.springframework.stereotype.Component;

@Component
public class OrderPriceCalculator {

    public BigDecimal total(
            BigDecimal unitPrice, int quantity, BigDecimal discountRate) {
        return unitPrice.multiply(BigDecimal.valueOf(quantity))
                .multiply(BigDecimal.ONE.subtract(discountRate))
                .setScale(2, RoundingMode.HALF_UP);
    }
}
~~~

`OrderManagement` is the caller entry point:

~~~java
// src/main/java/com/acme/shop/order/OrderManagement.java (before move)
package com.acme.shop.order;

import java.math.BigDecimal;
import com.acme.shop.order.internal.OrderPriceCalculator;
import org.springframework.stereotype.Service;

@Service
public class OrderManagement {

    private final OrderPriceCalculator calculator;

    public OrderManagement(OrderPriceCalculator calculator) {
        this.calculator = calculator;
    }

    public BigDecimal previewTotal(
            BigDecimal unitPrice, int quantity, BigDecimal discountRate) {
        return calculator.total(unitPrice, quantity, discountRate);
    }
}
~~~

Add characterization tests **going through `OrderManagement`**, because that is the entry point to protect after refactoring:

~~~java
// src/test/java/com/acme/shop/order/OrderPricingContractTest.java
package com.acme.shop.order;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(
        mode = DIRECT_DEPENDENCIES,
        verifyAutomatically = false)
class OrderPricingContractTest {

    @Autowired OrderManagement orders;

    @ParameterizedTest
    @CsvSource({
        "19.99, 2, 0.10, 35.98",
        "0.05, 3, 0.15, 0.13",
        "9.995, 1, 0.00, 10.00",
        "2.50, 3, 1.00, 0.00"
    })
    void returnsSameAmount(
            String unitPrice, int quantity, String discount, String expected) {
        var actual = orders.previewTotal(
                new BigDecimal(unitPrice),
                quantity,
                new BigDecimal(discount));
        assertEquals(new BigDecimal(expected), actual);
    }

    @Test
    void nullPriceStillThrows() {
        assertThrows(NullPointerException.class,
                () -> orders.previewTotal(null, 1, BigDecimal.ZERO));
    }
}
~~~

In this legacy example with other pre-existing violations, temporarily use `verifyAutomatically=false` so behavioral tests do not fail due to **unresolved** app-wide rules; keep dedicated architecture tests running in CI. Once the module is clean, restore `verifyAutomatically=true` (the default). `DIRECT_DEPENDENCIES` boots `order` and its direct dependencies, fitting both before and after `order` depends on `pricing`.

Run the tests before editing and save the PASS output as your baseline. If the real system permits `quantity=0`, negative quantities, or discounts outside `[0,1]`, include those cases matching **existing** behavior; never sneak validation or rounding changes into the same move PR.

## 4. Design the public API before moving the implementation

New target:

~~~mermaid
flowchart LR
    Buyer["Caller / REST"] --> Order["order: OrderManagement"]
    Order --> PricingAPI["pricing: PricingOperations (public API)"]
    PricingAPI --> PricingImpl["pricing.internal: DefaultPricingOperations"]
~~~

In Spring Modulith, `pricing`'s root package is its default API; `pricing.internal` is implementation detail. Define the interface at the boundary, keeping the contract small:

~~~java
// src/main/java/com/acme/shop/pricing/PricingOperations.java
package com.acme.shop.pricing;

import java.math.BigDecimal;

public interface PricingOperations {

    BigDecimal total(
            BigDecimal unitPrice, int quantity, BigDecimal discountRate);
}
~~~

Keeping signatures aligned with current requirements avoids changing request DTOs, currency formatting, and pricing logic all at once. Introduce dedicated DTOs only when there is a specific architectural reason plus characterization tests covering conversions. Module interfaces must **never** return `order.internal.OrderEntity` or `pricing.internal.JpaPriceRow`, as doing so reintroduces coupling to internal persistence details.

## 5. Move the implementation and update constructor injection

Create the implementation inside the new module, preserving the exact expression, `RoundingMode`, and execution timing:

~~~java
// src/main/java/com/acme/shop/pricing/internal/DefaultPricingOperations.java
package com.acme.shop.pricing.internal;

import java.math.BigDecimal;
import java.math.RoundingMode;
import com.acme.shop.pricing.PricingOperations;
import org.springframework.stereotype.Component;

@Component
public class DefaultPricingOperations implements PricingOperations {

    @Override
    public BigDecimal total(
            BigDecimal unitPrice, int quantity, BigDecimal discountRate) {
        return unitPrice.multiply(BigDecimal.valueOf(quantity))
                .multiply(BigDecimal.ONE.subtract(discountRate))
                .setScale(2, RoundingMode.HALF_UP);
    }
}
~~~

After moving, `OrderManagement` references only `pricing`'s API:

~~~java
// src/main/java/com/acme/shop/order/OrderManagement.java (after move)
package com.acme.shop.order;

import java.math.BigDecimal;
import com.acme.shop.pricing.PricingOperations;
import org.springframework.stereotype.Service;

@Service
public class OrderManagement {

    private final PricingOperations pricing;

    public OrderManagement(PricingOperations pricing) {
        this.pricing = pricing;
    }

    public BigDecimal previewTotal(
            BigDecimal unitPrice, int quantity, BigDecimal discountRate) {
        return pricing.total(unitPrice, quantity, discountRate);
    }
}
~~~

Once all callers have migrated, delete the old `OrderPriceCalculator` bean; never leave two beans implementing the same responsibility and rely on `@Primary` so tests hit the new bean by coincidence. Also never widen component scanning outside the application package to "rescue" a missing bean—fix package ownership or scan settings to fit the new design.

If `pricing` requires explicit dependency permissions, check the direction `order → pricing`. When `order` calls `pricing`, `package-info.java` in **`order`** must declare the allowed dependency; declarations inside `pricing` govern **`pricing → other modules`**, not `order`'s dependencies.

~~~java
// src/main/java/com/acme/shop/order/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = {"pricing"}
)
package com.acme.shop.order;
~~~

If `order` also legitimately depends on `inventory`, include `inventory` in `allowedDependencies`; list updates must reflect approved real dependencies. The expected final shape is `order → pricing`, with no reverse cycle `pricing → order`.

## 6. Re-run architectural verification to prove the new boundary

After modifying code, add a test targeting the **target** architecture:

~~~java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithBoundaryTest {

    @Test
    void verifyModules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

If the app is already violation-free, this test must PASS. If approved architectural debt remains in other legacy areas, verify via the baseline lesson's legacy gate rather than turning on strict `verify()` in CI expecting everything to be green immediately. What is mandatory for this class move is **zero new violations introduced**, while `order → pricing` is permitted and `pricing` never touches `order.internal`.

A classic mistake is moving `OrderPriceCalculator` to `pricing.internal` and having `OrderManagement` directly import `DefaultPricingOperations`. The app still compiles and still returns `35.98`, yet `verify()` flags internal package access. Fix it by injecting `PricingOperations` from `pricing`'s root package. This illustrates how two suites verify two distinct properties: **behavioral tests** guard results, while **architecture tests** guard boundaries.

## 7. Verify Spring bean wiring and module bootstrap

Never skip runtime checks just because Java compiles. The moved class could miss component scanning, create duplicate beans, or leave a `@Qualifier` pointing at an old bean name. `@ApplicationModuleTest` from section 3 boots the Spring context for `order` with its direct dependencies:

~~~java
// A dedicated test to verify the new implementation is injected
package com.acme.shop.order;

import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES;

import com.acme.shop.pricing.PricingOperations;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(
        mode = DIRECT_DEPENDENCIES,
        verifyAutomatically = false)
class PricingWiringTest {

    @Autowired PricingOperations pricing;

    @Test
    void publicPricingApiIsResolvable() {
        assertNotNull(pricing);
    }
}
~~~

Resolving a `PricingOperations` bean proves wiring exists; `OrderPricingContractTest` is still required to verify actual calculations. If `STANDALONE` fails due to a missing `PricingOperations`, that signals a direct dependency now exists. Use `DIRECT_DEPENDENCIES` to start the real `pricing` module, or mock `PricingOperations` when testing `order` behavior completely in isolation—never flip on `ALL_DEPENDENCIES` out of habit when unnecessary.

## 8. For classes with side effects, lock transactions, data, and events

The calculator example is a pure function, yet in practice a moved class may compute, write to DB, and emit events. Before changing module ownership, build a risk matrix:

| Accompanying feature | Common post-move failures | Minimum verification test |
|---|---|---|
| `@Transactional` | Self-invocation bypasses proxy; transactional method made private; altered rollback rules | Throw exception after write, confirm DB rolls back |
| JPA `@Entity` | Entity scan misses new package; different default table naming; lazy relation failures | Boot context, read/write entity, verify schema/tables and cascades |
| `@Repository` | Bean not created, or bound to wrong datasource/entity manager | Integration test invoking methods against test DB |
| Domain events | Switching sync call to async listener alters update timing | Verify event payload, transactions, ordering, and eventual consistency |
| `@Cacheable`/`@Async`/`@Scheduled` | Bean name or proxy changes; scheduled job runs twice | Verify call count, thread, cache key/TTL, or job registration |
| Serialized DTO/event | Renaming package/class breaks consumer deserialization | Golden JSON/schema contracts; serializer compatibility tests |

For transactional services, suppose `OrderManagement.placeOrder()` opens a transaction, computes price, and persists `OrderEntity`. Moving **only the calculation** to `pricing` is safer than moving all of `placeOrder()` to `pricing`: `order` remains the transaction owner and repositories are not dragged across modules. If you truly want to move the transaction boundary, explicitly declare the new owner and test rollback; Spring proxies apply only when calls cross an injected bean proxy.

Never casually convert a synchronous call into `@ApplicationModuleListener` just to lower coupling. Such listeners run with their own event/transaction semantics; callers will not see results inside the same transaction. If business requirements demand "when placing an order finishes, price is calculated and DB is updated," switching to async is a behavioral change needing dedicated design and migration—even if `verify()` passes.

## 9. Incremental rollout and compatibility control

A sequence of commits/PRs makes isolating faults easy:

1. **Commit 1 – Characterize:** Add `OrderPricingContractTest` and record PASS evidence before touching code.
2. **Commit 2 – Expose API:** Add `PricingOperations` in `pricing`; leave callers on the old calculator until new wiring is ready.
3. **Commit 3 – Move implementation:** Copy calculation verbatim into `pricing.internal.DefaultPricingOperations`; update `OrderManagement` to inject the interface.
4. **Commit 4 – Remove old path:** Delete `OrderPriceCalculator`, clean up old imports and bean configs; run regression tests and architecture verification.
5. **Commit 5 – Clean up:** Remove obsolete architectural debt entries; update contract docs and `pricing` ownership records.

Intermediate commits might not be independently deployable if two implementations coexist briefly; the merge/deploy milestone is the **verified final state**. For multi-app repositories or independently deployed consumers, verify binary/source compatibility: renaming a public class's package can break clients compiling against the old FQCN. In that case, keep a public adapter with a deprecation schedule or publish a versioned API, and test consumer compatibility lifecycles.

To prevent two implementations from drifting, never duplicate the formula in the new location and keep editing one side; migrate a single execution path. Keep a thin adapter at the old location only when external consumers need transition time, covered by tests on both the adapter and the new API.

## 10. Verification exercise and completion criteria

**Scenario:** `OrderManagement` directly uses a calculator in `order.internal`. The team wants to move the calculator to `pricing`, preserve exact current math, and forbid `order` from calling `pricing.internal`.

Follow these steps in order:

1. Build a table of at least 6 existing input/output pairs, covering rounding, boundary quantities, and input errors callers currently observe.
2. Place JUnit characterization tests at the public entry point `OrderManagement`; run and observe PASS before moving code.
3. Add `PricingOperations` in `pricing`'s root package; move the implementation to `pricing.internal`; delete the old implementation once callers update.
4. Re-run **the exact same tests** without altering expected values just to turn green.
5. Run `@ApplicationModuleTest(mode = DIRECT_DEPENDENCIES)` to catch broken bean wiring.
6. Run Spring Modulith verification; temporarily import `DefaultPricingOperations` from `order` to confirm the internal-access rule actually catches it.
7. If DB/events are involved, add before/after evidence for rollbacks, payloads, and execution timing.

**Completion criteria:** Every before/after behavioral case matches; Spring context resolves only the new `pricing` bean; zero unauthorized `internal` accesses remain; zero cycles exist; and the diff shows callers migrated cleanly. Passing `verify()` without characterization tests fails the requirement to "preserve behavior."

**References:** [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html), [Spring Modulith – Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html), [ApplicationModuleTest API and BootstrapMode](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html), [Spring Framework – Declarative Transaction Semantics](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html).
