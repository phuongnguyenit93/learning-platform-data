# Migrating a Legacy Package to an Open Module

In this hands-on exercise, you will bring an existing legacy package area into Spring Modulith's module model without having to rewrite every consumer all at once. You will identify the legacy package, mark it as an open module, allow existing business flows to keep using legacy classes, then incrementally introduce a public API and migrate consumers to the new contract. Finally, you will close the module and re-verify its boundaries.

Open modules are helpful in the early stages of modularizing a long-lived Spring Boot application. When a module is marked `OPEN`, other modules can access its internal types. This mechanism lets teams migrate incrementally. However, an open module weakens architectural protection: types in subpackages are placed into the unnamed interface, and open modules are excluded from Spring Modulith's dependency cycle detection algorithm. Therefore, the goal of this exercise is to use `OPEN` as a transitional state, then return the module to `CLOSED` once consumers have migrated to exposed APIs.

The architecture test and module integration test examples require Spring Modulith test support. If your project manages versions via a BOM, declare the test dependency without a separate version:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

## 1. Preparing the Legacy Codebase

Assume a shop application with root package `com.acme.shop` and the following structure:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderService.java
│   └── package-info.java
├── customers
│   └── CustomerService.java
└── legacy
    ├── billing
    │   └── internal
    │       └── LegacyTaxCalculator.java
    ├── customer
    │   └── internal
    │       └── LegacyCustomerRepository.java
    └── persistence
        └── LegacyEntityManager.java
```

In this example, `legacy` is a direct subpackage of `com.acme.shop`, so it is recognized as an application module under default detection. The `orders` and `customers` modules currently import types located inside subpackages of `legacy`.

The main application class must sit in the root package:

```java
package com.acme.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

Before making changes, inventory the consumers accessing `legacy`. For instance, `OrderService` directly uses the tax calculation implementation:

```java
package com.acme.shop.orders;

import java.math.BigDecimal;

import com.acme.shop.legacy.billing.internal.LegacyTaxCalculator;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final LegacyTaxCalculator taxCalculator;

    public OrderService(LegacyTaxCalculator taxCalculator) {
        this.taxCalculator = taxCalculator;
    }

    public BigDecimal taxFor(BigDecimal netAmount) {
        return taxCalculator.calculate(netAmount);
    }
}
```

This is a dependency on an internal implementation package. In a `CLOSED` module, Spring Modulith checks and flags internal package accesses from other modules.

## 2. Recording the Baseline State

Create an architecture test referencing the production application class:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleArrangement() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Before opening `legacy`, run the test and save the violations related to the `legacy` package. If the application does not have this module test yet, add it to the test source set. In a codebase that already has an architecture test, use the existing test rather than creating a duplicate gate.

Record dependencies using a table like this:

| Consumer | Legacy package in use | Current purpose | Target contract |
|---|---|---|---|
| `orders` | `legacy.billing.internal` | Calculate order tax | `legacy::api` |
| `customers` | `legacy.customer.internal` | Look up legacy customer data | `legacy::customer-api` or suitable API |
| `orders` | `legacy.persistence` | Access persistence helper | Needs evaluation; do not expose by default |

This list serves as input for tracking the migration. Do not dump every legacy package into the new API simply because it is currently used.

## 3. Marking `legacy` as `OPEN`

Create `src/main/java/com/acme/shop/legacy/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.acme.shop.legacy;
```

Place the annotation on the root package of the legacy module. Do not place it on `com.acme.shop`, because that would open the entire application scope rather than only the module under migration.

With this declaration, Spring Modulith permits other modules to access types in subpackages of `legacy`. Types in the root package and subpackages are placed into the unnamed interface, except for types/packages explicitly assigned to a Named Interface. This lets `orders` continue referencing `LegacyTaxCalculator` during the transition period.

An open module is still an application module in the model. `OPEN` does not change Java visibility modifiers, move classes, auto-register beans, or replace Spring component scanning.

## 4. Keeping Consumer Allowlists Accurate

If a consuming module does not declare `allowedDependencies`, dependencies are governed by the module model's default rules. If the consumer already declares an allowlist, opening the target module does not automatically add that target module's name to the list.

For example, if `orders` has an allowlist, add `legacy` while it still accesses the open module's unnamed interface:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "inventory",
        "legacy"
    }
)
package com.acme.shop.orders;
```

If `orders` already lists other dependencies, keep them and add only the needed entry. Do not overwrite the entire allowlist with a new list missing existing valid dependencies.

After declaring `OPEN` and updating any needed allowlists, re-run the architecture test. Violations for accessing internal packages of `legacy` should disappear because the module is open. Other violations, such as unpermitted dependencies on other modules, still need to be resolved separately.

## 5. Verifying the Module Model and Legacy Consumers

Print the module model to confirm `legacy` is recognized properly:

```java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

modules.forEach(System.out::println);
```

Look for the following details in the output:

- The module's logical name is `legacy`.
- The base package is `com.acme.shop.legacy`.
- Beans in the legacy area are attached to the right module.
- Any declared Named Interfaces are still listed separately.

Next, check the legacy consumers. During this phase, `OrderService` can keep injecting `LegacyTaxCalculator` so the system does not have to migrate every flow simultaneously. However, track this as a temporary dependency and assign an owner and target removal date.

## 6. Creating a Public API for Tax Calculation

Choose a small contract representing what consumers actually need. In this exercise, `orders` only needs the ability to calculate tax—it does not need to know the legacy implementation class or how tax rules are stored.

Create the `com.acme.shop.legacy.api` package and mark the Named Interface in `src/main/java/com/acme/shop/legacy/api/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.legacy.api;
```

Define the public interface:

```java
package com.acme.shop.legacy.api;

import java.math.BigDecimal;

public interface TaxCalculator {

    BigDecimal calculate(BigDecimal netAmount);
}
```

Adjust the legacy implementation to implement the new interface:

```java
package com.acme.shop.legacy.billing.internal;

import java.math.BigDecimal;

import com.acme.shop.legacy.api.TaxCalculator;
import org.springframework.stereotype.Component;

@Component
public class LegacyTaxCalculator implements TaxCalculator {

    @Override
    public BigDecimal calculate(BigDecimal netAmount) {
        return netAmount.multiply(new BigDecimal("0.10"));
    }
}
```

The implementation remains in the internal package. Consumers only need to know `TaxCalculator` in the `legacy::api` Named Interface.

## 7. Migrating Consumers to the Named Interface

Update `OrderService` to inject the public interface:

```java
package com.acme.shop.orders;

import java.math.BigDecimal;

import com.acme.shop.legacy.api.TaxCalculator;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final TaxCalculator taxCalculator;

    public OrderService(TaxCalculator taxCalculator) {
        this.taxCalculator = taxCalculator;
    }

    public BigDecimal taxFor(BigDecimal netAmount) {
        return taxCalculator.calculate(netAmount);
    }
}
```

Once `LegacyTaxCalculator` is no longer imported, narrow `orders`'s allowlist to the Named Interface:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "inventory",
        "legacy::api"
    }
)
package com.acme.shop.orders;
```

`legacy::api` represents the `api` Named Interface exposed by the `legacy` module. Consumers do not need access to the entire unnamed interface or other internal packages.

If `customers` also accesses `legacy.customer.internal`, repeat the process: identify the exact data or behavior needed, create an appropriate DTO/interface in a Named Interface, migrate the consumer, and narrow its allowlist. Do not merge unrelated contracts into one giant interface just to minimize package count.

## 8. Tracking Remaining Internal Usage

After migrating each consumer, update the migration tracking table:

| Consumer | Old dependency | New contract | Status |
|---|---|---|---|
| `orders` | `legacy.billing.internal.LegacyTaxCalculator` | `legacy::api.TaxCalculator` | Migrated |
| `customers` | `legacy.customer.internal.LegacyCustomerRepository` | `legacy::customer-api.CustomerLookup` | Pending migration |
| `orders` | `legacy.persistence.LegacyEntityManager` | Undetermined | Needs ownership review |

You can use source-code search or ArchUnit rules in your project to find any remaining imports pointing to `legacy.internal` or similar implementation packages. Check constructor parameters, fields, method parameters, return types, and generic type arguments as well; dependencies do not appear only in import lines.

Set clear completion criteria:

- No consumer outside `legacy` references internal implementation packages.
- Shared contracts reside in the public root package or an intentionally defined Named Interface.
- Each consumer's allowlist permits only the modules or Named Interfaces it genuinely needs.
- Business tests continue to pass with the implementation injected via the new API.
- Dependency cycles involving `legacy` have been reviewed separately during the open phase.

## 9. Closing the Module After Migration

Once consumers have migrated to the public APIs, return `legacy` to the `CLOSED` state. If `package-info.java` was created solely to open the module, you can remove the `OPEN` annotation. If you want to state the status explicitly, use:

```java
@org.springframework.modulith.ApplicationModule(
    type = org.springframework.modulith.ApplicationModule.Type.CLOSED
)
package com.acme.shop.legacy;
```

When the module is closed, subpackages revert to internal visibility except for packages exposed as Named Interfaces. `legacy.api` remains exposed because it carries `@NamedInterface("api")`.

Re-run:

```java
ApplicationModules.of(ShopApplication.class).verify();
```

If any consumer still accesses `legacy.billing.internal`, `legacy.customer.internal`, or `legacy.persistence`, verification will report a package boundary violation. Use the source/target details in the violation to locate remaining consumers and migrate them to the proper API.

After closing the module, re-check for dependency cycles. While `legacy` was an open module, it was excluded from Spring Modulith's cycle detection algorithm; therefore, a passing `verify()` while the module was open does not prove the full graph is acyclic. Once closed, re-run verification to restore cycle checking for this module.

## 10. Testing Behavior After Migrating to the API

Create a module integration test for `orders` to confirm Spring injects the implementation via the public interface:

```java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES)
class OrderTaxIntegrationTests {

    @Autowired
    OrderService orders;

    @Test
    void calculatesTaxThroughPublicContract() {
        assertThat(orders.taxFor(new BigDecimal("100.00")))
                .isEqualByComparingTo("10.0000");
    }
}
```

This test uses `DIRECT_DEPENDENCIES` to bootstrap `orders` together with the `legacy` module it depends on, then exercises the flow through the `TaxCalculator` implementation registered in the Spring context. If another test bootstraps only `orders`, use a test double or include the needed dependency according to the test's goal. Do not use `sharedModules` to turn a business dependency into global shared configuration.

Keep architecture tests separate to verify the module graph and boundaries. Integration tests verify runtime wiring and behavior; `ApplicationModules.verify()` verifies structural rules. The two complement each other.

## 11. Common Issues During Migration

| Symptom | Possible cause | Resolution |
|---|---|---|
| `legacy` missing from module model | Package not under application root or detection strategy does not match | Check root package and module detection before adding `OPEN` |
| Consumer still flagged for disallowed dependency | Source module declares `allowedDependencies` without permitting `legacy` | Add the exact module/interface to the existing allowlist |
| `verify()` passes yet internal imports remain | `OPEN` allows access to subpackages | Use source search or ArchUnit rules to track internal access |
| Consumer cannot find bean after switching to interface | Implementation not registered or component scan misses the package | Check stereotypes, package location, and Spring context |
| Module test fails to bootstrap legacy implementation | Dependency module excluded by bootstrap mode | Use `DIRECT_DEPENDENCIES`, `ALL_DEPENDENCIES`, `extraIncludes`, or mocks depending on test intent |
| Verification fails after closing the module | Consumer still references an internal package | Migrate consumer to API/Named Interface and re-run |
| Cycles not reported while module is `OPEN` | Open modules are excluded from cycle detection | Review the dependency graph separately and re-verify after closing the module |

## 12. Hands-On Exercise

Perform the migration on a dedicated working branch with these requirements:

1. Create or select `com.acme.shop.legacy` as a direct subpackage of the application root.
2. Document at least two consumers importing types from subpackages of `legacy`.
3. Create an architecture test calling `ApplicationModules.of(ShopApplication.class).verify()` and record the initial violations.
4. Add `package-info.java` with `@ApplicationModule(type = ApplicationModule.Type.OPEN)` for `legacy`.
5. Update consumer allowlists if they declare `allowedDependencies`.
6. Re-run verification and confirm legacy internal access is allowed during the transition period.
7. Create the Named Interface `legacy::api` with a small business contract, such as `TaxCalculator`.
8. Migrate at least one consumer from the internal implementation to the public interface.
9. Narrow that consumer's allowlist to `legacy::api` if an allowlist is used.
10. Find remaining internal imports and record owners and a migration plan.
11. Once no external consumer accesses internal packages, close `legacy`.
12. Re-run `ApplicationModules.verify()` and check for dependency cycles after closing the module.
13. Run a module integration test confirming the implementation bean is injected through the new API.

Results to record:

| Milestone | Evidence of completion |
|---|---|
| Before migration | Module map and list of consumers accessing internals |
| After opening module | `legacy` appears in the model as `OPEN`; legacy consumers continue compiling and passing analysis |
| After creating API | Named Interface `legacy::api` contains a stable business contract |
| After migrating consumer | Consumer imports the public interface instead of the internal implementation |
| Before closing | No remaining external internal access; allowlists narrowed |
| After closing | `ApplicationModules.verify()` passes and dependency cycles are checked again |

## 13. Self-Check Questions

| Question | Expected answer |
|---|---|
| When should you use an open module? | When bringing a legacy codebase into the module model and migrating consumers incrementally. |
| Where is `OPEN` declared? | In `package-info.java` of the legacy module's root package. |
| What does `OPEN` allow? | Other modules can access internal types of the open module; types are placed in the unnamed interface unless assigned to a Named Interface. |
| Does opening a module automatically add it to consumer allowlists? | No. The consuming module's allowlist must still reflect permitted dependencies. |
| Why should a module not stay `OPEN` permanently? | It weakens package boundary protection and is excluded from dependency cycle detection. |
| When can the module be closed? | Once external consumers have migrated to the root package or Named Interfaces and no internal access remains. |
| What must be checked after closing? | Package accesses, allowlists, dependency cycles, and integration behavior through the new API. |

You have completed this exercise when you can explain why an open module is a transitional step, design an API with clear ownership, migrate consumers off internal implementations, and close the module without breaking required business flows.

## References

- [Spring Modulith — Fundamentals: Open Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html#modules.advanced.open)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith API — `ApplicationModule`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith API — `NamedInterface`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/NamedInterface.html)
