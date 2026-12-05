# Measuring Which Architectural Rules Have Tests

A Spring Modulith application has `ModuleArchitectureTests` running `ApplicationModules.verify()` and passing. From that result, can we conclude **every architectural rule in the project has been verified**? **No.** `verify()` enforces a set of rules supported by Spring Modulith; it does not automatically verify every custom policy, every dependency in test source, artifact contents, or runtime behavior. Even within the rule group `verify()` owns, a passing JUnit test only states **no violation was detected in the current code**—not that the test would catch **each intentional fault** when it appears.

To answer **“Measuring which architectural rules have tests”**, establish a rule catalog **independently of existing tests**, assign an ID and owner to each rule, map **rule → verification mechanism → JUnit test or CI gate**, and correlate **execution results** alongside **negative probes** for every critical rule.

```text
Architecture policy inventory
  -> Rule ID / scope / owner / violation example
  -> Verification mechanism: Spring Modulith / ArchUnit / build gate
  -> JUnit class + method or CI job
  -> CI execution result of the current revision
  -> Negative probe: does the gate turn red for the exact violation?
  -> Coverage/gap per rule
```

This lesson belongs to the **Module Coverage** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. The focus is on measuring coverage of **architectural boundary rules**, using `ApplicationModules`, properly scoped `@ApplicationModuleTest`, JUnit 5, ArchUnit, and CI quality gates. Event, database, and integration tests are categorized so they are not miscounted as structural rule evidence. The examples below are Java 17+ learning material and have not been compiled/run against a specific dependency set.

## 1. Defining “Rule Has Tests”: Five Distinct Evidence Levels

### 1.1. Separate *Rule* from *Test*

One `@Test void verifiesModules()` can trigger multiple built-in Spring Modulith rules. Conversely, a rule like “shipping tests must not import `orders.internal`” may require a separate JUnit/ArchUnit rule, because test code does not necessarily belong to the production module model's scope.

Thus, the primary unit of measurement is the **rule ID**, not the count of `*ArchitectureTests.java` files or total assertions.

| Level | Question | Evidence | Must Not Be Inferred |
|---|---|---|---|
| **DEFINED** | Is the rule documented in policy? | Rule ID, description, scope, owner | An automated check exists |
| **MAPPED** | Is there a specific check guarding the rule? | JUnit test method or CI check ID | The check actually ran |
| **EXECUTED** | Did the check run on the revision under review? | JUnit XML/CI log with commit SHA | The check passed |
| **PASSED** | Did the check execute cleanly? | No failures/errors, not skipped | The check is sensitive to the target violation |
| **DETECTION-VERIFIED** | When intentionally introducing a matching violation, does the check turn red? | Red–green probe with fault type | All edge cases are covered |

**Never equate PASSED with DETECTION-VERIFIED.** If an ArchUnit importer only scans empty test classes or module discovery misses a module, a rule can pass green without inspecting the intended target.

### 1.2. Rule Coverage Differs from Code Coverage and Module-Test Coverage

| Metric | Denominator | Example |
|---|---|---|
| Module-test coverage | Application modules needing tests | Module `shipping` has `@ApplicationModuleTest` |
| Public API coverage | Public contract operations/scenarios | `PlaceOrder.place(...)` is verified |
| Event scenario coverage | Required event–scenario pairs | `OrderSubmitted` has negative/replay tests |
| **Architecture rule coverage** | Required architectural rules | “No module cycles,” “no accessing another module's internal API” |
| JaCoCo line/branch coverage | Bytecode lines/branches | Code executed during tests |

These are **five different perspectives**. An `@ApplicationModuleTest` for `orders` with `PublishedEvents` protects the event publishing contract, yet cannot replace `ApplicationModules.verify()` in blocking module dependency cycles.

### 1.3. Conditions to Call a Rule “Covered”

A rigorous report should state:

- **Mapped coverage**: the rule has a designated check and that check exists.
- **Executed coverage**: the rule's check actually ran in CI.
- **Passed coverage**: the check passed per policy.
- **Detection assurance**: critical rules had controlled negative probes and the gate turned red for the right reason.

If a consolidated `verify()` check serves three rules, **one JUnit testcase can map to three rule IDs**. Do not multiply the method count into three physical tests; measure coverage **per rule** while preserving the many-rules-to-one-check relationship.

## 2. Build the Rule Inventory Independently of Existing Tests

### 2.1. Group Rules by Verification Mechanism

Do not construct the rule catalog merely by listing existing JUnit methods. Doing so drops untested rules from the denominator.

A practical inventory includes:

| Rule ID | Specific Policy | Scope | Verification Mechanism | Proposed Owner |
|---|---|---|---|---|
| **MOD-001** | No dependency cycles between application modules | Production module graph | Spring Modulith `verify()` | Architecture team |
| **MOD-002** | No using internal APIs of another module | Production type graph | `verify()` | Module owners |
| **MOD-003** | Dependencies conform to `allowedDependencies`/named interfaces | Production type graph | `verify()` | Module owners |
| **SRC-001** | Production code avoids field injection with `@Autowired` per project policy | Production classes | Custom ArchUnit rule | Architecture team |
| **TST-001** | Shipping tests do not depend on `orders.internal` | Test source | Custom ArchUnit rule | Test/platform team |

These are **five sample mandatory rules for this lesson**, not a claim that every project must ban field injection or enforce a specific `shipping` rule. Add rules matching your real architecture, such as schema ownership, persistence adapter visibility, UI/domain dependency direction, or event contract versioning.

### 2.2. Classify by Automation Capability

A policy set may span several layers:

- **Static type rules**: module cycles, internal access, named interfaces, package layering; suited for `ApplicationModules.verify()` or ArchUnit.
- **Test-source rules**: tests of one module must not know another module's implementation; requires scanning the proper test output.
- **Build/artifact rules**: test fixtures must not enter production JARs; requires packaging inspection, not necessarily JUnit.
- **Runtime/behavior rules**: listeners run only after commit, data is never written across owner schemas; requires integration tests and data architecture reviews.

Do not force a DB ownership or commit semantics rule onto `verify()` and report it as covered. **Assign the right verification mechanism to each rule.**

### 2.3. Each Rule ID Needs a Tight Definition

A rule entry should record:

```text
id: MOD-002
title: Do not reference another module's implementation/internal API
scope: compiled production application module types
owner: architecture + module owners
verifier: ModuleArchitectureTests#verifiesModuleModel
violationProbe: orders.internal references catalog.internal public type
expectedSignal: ApplicationModules.verify() fails for API boundary
exclusions: none in demo
reviewEvidence: CI JUnit result + isolated negative probe
```

This is an **illustrative structure for a policy registry**, not a file to create for this lesson's task.

If a rule is retired or temporarily waived, record **status/owner/reason/review date**. Never quietly delete a hard-to-test rule just to shrink the denominator.

### 2.4. Policy Catalog Must Be Reviewed When Code Changes

Changes requiring rule inventory updates include:

1. Adding an application module or named interface.
2. Changing `allowedDependencies`.
3. Splitting or merging modules.
4. Adding SQL sources accessing another module's tables.
5. Moving a test fixture into a shared test artifact.
6. Switching events from synchronous to after-commit/broker-based.
7. Adding custom layer/package or DI policies.

An **inventory gate that only compares registered IDs** cannot automatically discover a newly discussed rule not yet written into policy. Independent policy reviews/diffs are needed when architecture changes.

## 3. Sample Application Model and Five Rules to Measure

To avoid abstract debate, let us use a modular monolith with `catalog`, `orders`, and `shipping`.

### 3.1. Expected Packages and Dependencies

```text
src/main/java/com/acme/shop
├── ShopApplication.java
├── catalog
│   ├── ProductLookup.java
│   └── internal
│       └── DemoProductLookup.java
├── orders
│   ├── package-info.java
│   ├── PlaceOrder.java
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderSubmitted.java
│   └── internal
│       └── DefaultPlaceOrder.java
└── shipping
    ├── package-info.java
    └── internal
        └── OnOrderSubmitted.java

src/test/java/com/acme/shop
├── ModuleArchitectureTests.java
├── ModuleDiscoveryTests.java
├── ProductionStyleArchitectureTests.java
├── TestSourceArchitectureTests.java
├── ArchitectureRuleCoverageTests.java
├── orders/OrdersModuleTests.java
└── shipping/ShippingModuleTests.java
```

Production graph:

```mermaid
flowchart LR
    Orders["orders"] -->|"catalog.ProductLookup"| Catalog["catalog"]
    Shipping["shipping"] -->|"orders::events"| Events["orders.events.OrderSubmitted"]
```

In terms of type dependencies, `shipping` **imports the event record of `orders`**. Events emitted by `orders` and received by `shipping` do not create an `orders → shipping` type dependency.

### 3.2. Application Root

File `src/main/java/com/acme/shop/ShopApplication.java`:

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

Placing the root properly lets Spring Modulith detect modules by package under the default configuration. If a project uses custom module detection, discovery assertions must adapt to the real model.

### 3.3. Public Types and Module Metadata

File `catalog/ProductLookup.java`:

```java
package com.acme.shop.catalog;

import java.util.UUID;

public interface ProductLookup {
    boolean exists(UUID productId);
}
```

File `orders/PlaceOrder.java`:

```java
package com.acme.shop.orders;

import java.util.UUID;

public interface PlaceOrder {
    UUID place(UUID productId, int quantity);
}
```

File `orders/events/OrderSubmitted.java`:

```java
package com.acme.shop.orders.events;

import java.util.UUID;

public record OrderSubmitted(
    UUID orderId,
    UUID productId,
    int quantity
) {}
```

File `orders/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog"
)
package com.acme.shop.orders;
```

File `orders/events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

File `shipping/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.acme.shop.shipping;
```

### 3.4. A Minimal Implementation Creating a Real Type Edge

```java
package com.acme.shop.orders.internal;

import com.acme.shop.catalog.ProductLookup;
import com.acme.shop.orders.PlaceOrder;
import com.acme.shop.orders.events.OrderSubmitted;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
class DefaultPlaceOrder implements PlaceOrder {

    private final ProductLookup products;
    private final ApplicationEventPublisher publisher;

    DefaultPlaceOrder(
            ProductLookup products,
            ApplicationEventPublisher publisher) {
        this.products = products;
        this.publisher = publisher;
    }

    @Override
    public UUID place(UUID productId, int quantity) {
        if (productId == null || quantity <= 0) {
            throw new IllegalArgumentException("Invalid item");
        }
        if (!products.exists(productId)) {
            throw new IllegalArgumentException("Unknown product");
        }

        UUID orderId = UUID.randomUUID();
        publisher.publishEvent(
            new OrderSubmitted(orderId, productId, quantity)
        );
        return orderId;
    }
}
```

`DefaultPlaceOrder` belongs to `orders.internal` and is package-private. It depends on public `catalog.ProductLookup`, **not** on a `catalog.internal` adapter.

The shipping listener only knows the public event:

```java
package com.acme.shop.shipping.internal;

import com.acme.shop.orders.events.OrderSubmitted;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OnOrderSubmitted {

    @EventListener
    void on(OrderSubmitted event) {
        // Demo: shipping will handle the event according to its own business logic.
        // Do not call internal repositories/implementations of orders.
    }
}
```

In this minimal sample, the listener has no observable side effect yet; verifying consumer behavior requires adding a query/projection or separate integration outcome. **Do not count a context bootstrap test as event behavior coverage** just because the listener class is present.

### 3.5. Why Does Metadata Belong in Production?

`@ApplicationModule` and `@NamedInterface` declarations belong to **production architecture**; never place them in `src/test` to secretly relax policy. Tests read and verify that model rather than defining a looser architecture solely for testing.

## 4. Spring Modulith verify() and Three Foundational Architectural Rules

A JUnit `verify()` test is the starting point, but you must know **which rules it maps to** and **what scope it scans**.

### 4.1. JUnit Verifying the Module Graph

File `src/test/java/com/acme/shop/ModuleArchitectureTests.java`:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesModuleModel() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

For the default Spring Modulith model, `verify()` typically enforces structural rules, including:

- **MOD-001**: no dependency cycles between modules.
- **MOD-002**: no accessing another module's internal package/types outside its public API.
- **MOD-003**: dependencies respect declared `allowedDependencies` and named interfaces.

Exact detection can be affected by version, architecture plugins on the classpath, and how application modules are constructed. Do not attribute custom policies outside `verify()`'s actual scope to this JUnit method.

### 4.2. One Test Method Can Map to Three Rule IDs

```text
MOD-001 --+
MOD-002 --+--> ModuleArchitectureTests#verifiesModuleModel
MOD-003 --+
```

This is **valid at the mapping level**. However, three IDs do not equal three independent JUnit tests. If the method is skipped in CI, **all three rules lose execution evidence**.

If the method passes, we know the current module model passed `verify()` for its supported rules. To confirm **each rule can detect its corresponding violation**, three separate canaries are required in section 8.

### 4.3. Do Not Skip Module Discovery

File `src/test/java/com/acme/shop/ModuleDiscoveryTests.java`:

```java
package com.acme.shop;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleDiscoveryTests {

    @Test
    void discoversAllExpectedModules() {
        ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

        assertThat(modules.getModuleByName("catalog")).isPresent();
        assertThat(modules.getModuleByName("orders")).isPresent();
        assertThat(modules.getModuleByName("shipping")).isPresent();
    }
}
```

The discovery test is a **verification scope guard**, not automatically a test for one of the five rule IDs. It prevents scenarios where `verify()` turns green simply because the model failed to recognize an expected module.

Checking `contains(...)` against known modules does not ensure a newly added fourth module isn't missed when policy requires **full** coverage. If stricter coverage is needed, output the actual module ID list and reconcile against the organization's independent module inventory.

### 4.4. Common Misconceptions

- A green `@SpringBootTest` does **not** prove the module graph is acyclic.
- A green `ApplicationModules.verify()` does **not** prove constructor injection has no missing beans.
- A green `orders` `@ApplicationModuleTest` with mocked `ProductLookup` does **not** prove internal-access rules still hold in another production class.
- A JUnit method named `checksArchitecture` is **not** enough to know which rule engines it invokes.

**Measuring rules** means measuring the rule and verifier contract, not guessing from class names.

## 5. Custom Rules: ArchUnit for Production and Test Source

Not every project policy is a built-in Spring Modulith rule. For example, a team requires production code **not to use field injection**, and `shipping` tests **not to import internal types of `orders`**. These two rules require dedicated verification.

### 5.1. Rule SRC-001 — Forbid @Autowired on Production Fields

File `src/test/java/com/acme/shop/ProductionStyleArchitectureTests.java`:

```java
package com.acme.shop;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noFields;

import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.core.importer.ImportOption;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

class ProductionStyleArchitectureTests {

    private static JavaClasses productionClasses() {
        return new ClassFileImporter()
            .withImportOption(new ImportOption.DoNotIncludeTests())
            .importPackages("com.acme.shop");
    }

    @Test
    void productionDoesNotUseFieldInjection() {
        JavaClasses production = productionClasses();

        noFields()
            .should().beAnnotatedWith(Autowired.class)
            .check(production);
    }
}
```

This rule enforces a **team-specific policy**: constructor injection makes dependencies explicit for analysis and testing; it is **not** a rule every Spring Modulith application is required to follow.

**Validity condition:** `DoNotIncludeTests` excludes test classes per ArchUnit/classpath conventions. With custom build layouts, verify the importer actually contains production classes. If the class set is empty, a rule passes vacuously.

### 5.2. Rule TST-001 — Shipping Tests Must Not Depend on orders.internal

File `src/test/java/com/acme/shop/TestSourceArchitectureTests.java`:

```java
package com.acme.shop;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;
import static org.assertj.core.api.Assertions.assertThat;

import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.core.importer.ImportOption;
import org.junit.jupiter.api.Test;

class TestSourceArchitectureTests {

    @Test
    void shippingTestsAvoidOrdersInternalTypes() {
        JavaClasses testClasses = new ClassFileImporter()
            .withImportOption(new ImportOption.OnlyIncludeTests())
            .importPackages("com.acme.shop");

        // Guard against empty scan or wrong scope.
        assertThat(testClasses.stream()
            .map(type -> type.getName()).toList())
            .contains(
                "com.acme.shop.shipping.ShippingModuleTests"
            );

        noClasses()
            .that().resideInAPackage("com.acme.shop.shipping..")
            .should().dependOnClassesThat()
                .resideInAPackage("com.acme.shop.orders.internal..")
            .check(testClasses);
    }
}
```

Key points:

- **Test source** is not automatically covered by `ApplicationModules.verify()` in the way you might expect. This dedicated rule protects test helpers and test classes.
- Tests belonging to **`orders` itself** may inspect `orders.internal`; the policy here only blocks **`shipping → orders.internal`**.
- `OnlyIncludeTests` relies on output/classpath paths; if the project has custom source sets, inspect the real importer.
- ArchUnit relies on bytecode/type references; SQL queries, bean name strings, or reflection need other checks.

### 5.3. Do Not Try to Replace ArchUnit with @ApplicationModuleTest

`@ApplicationModuleTest` verifies Spring context/behavior within a single module and may require `@MockitoBean` for external collaborators. It is **not a drop-in replacement** for an ArchUnit rule scanning all test sources or `DoNotIncludeTests` production code.

A green module behavior test can easily coexist with a shipping test helper importing `orders.internal.PublicOrderRepository` in another class.

### 5.4. What Other Custom Rules Might Be Needed?

A larger project may have:

- Infrastructure adapters in `..internal.persistence..` must not depend on UI/API transport.
- Controllers must not reference repositories from other modules.
- Application layer classes use only public ports.
- Test resources and fake beans must not be packaged into production artifacts.
- Database schema access must stay within the owner module, verified via integration/schema tests.

Do not assign these rules to `noFields()` or `verify()` if their code does not actually check those conditions. Each rule must have its **own rule ID and verifier**, even if triggered in the same CI job.

## 6. Rule-to-Test Registry: JUnit Inventorying Real Mappings

A ledger kept in a wiki easily goes stale; add a **JUnit inventory test** verifying every required rule ID maps to a real method with `@Test` in the right class.

### 6.1. Sample Mapping Table

| Rule ID | Test Method | Engine | What Documentation Must Prove |
|---|---|---|---|
| MOD-001 | `ModuleArchitectureTests#verifiesModuleModel` | Spring Modulith | No module cycles |
| MOD-002 | `ModuleArchitectureTests#verifiesModuleModel` | Spring Modulith | Public/internal API |
| MOD-003 | `ModuleArchitectureTests#verifiesModuleModel` | Spring Modulith | Allowed dependencies |
| SRC-001 | `ProductionStyleArchitectureTests#productionDoesNotUseFieldInjection` | ArchUnit | No field injection |
| TST-001 | `TestSourceArchitectureTests#shippingTestsAvoidOrdersInternalTypes` | ArchUnit | Test source boundary |

That is **five rules and three JUnit methods**. Measuring coverage by rule gives a maximum numerator of five; reporting test method count gives three. The two numbers do not substitute for one another.

### 6.2. ArchitectureRuleCoverageTests — Reflection Inventory Gate

File `src/test/java/com/acme/shop/ArchitectureRuleCoverageTests.java`:

```java
package com.acme.shop;

import static org.assertj.core.api.Assertions.assertThat;

import java.lang.reflect.Method;
import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;

class ArchitectureRuleCoverageTests {

    // Set of required IDs reviewed as architectural policy.
    private static final Set<String> REQUIRED = Set.of(
        "MOD-001",
        "MOD-002",
        "MOD-003",
        "SRC-001",
        "TST-001"
    );

    private record Evidence(
        String testClass,
        String testMethod,
        String verificationEngine
    ) {}

    private static final Map<String, Evidence> MAPPINGS = Map.of(
        "MOD-001", new Evidence(
            "com.acme.shop.ModuleArchitectureTests",
            "verifiesModuleModel", "Spring Modulith"
        ),
        "MOD-002", new Evidence(
            "com.acme.shop.ModuleArchitectureTests",
            "verifiesModuleModel", "Spring Modulith"
        ),
        "MOD-003", new Evidence(
            "com.acme.shop.ModuleArchitectureTests",
            "verifiesModuleModel", "Spring Modulith"
        ),
        "SRC-001", new Evidence(
            "com.acme.shop.ProductionStyleArchitectureTests",
            "productionDoesNotUseFieldInjection", "ArchUnit"
        ),
        "TST-001", new Evidence(
            "com.acme.shop.TestSourceArchitectureTests",
            "shippingTestsAvoidOrdersInternalTypes", "ArchUnit"
        )
    );

    @Test
    void everyRequiredRuleHasAnEvidenceMapping() {
        assertThat(MAPPINGS.keySet())
            .containsExactlyInAnyOrderElementsOf(REQUIRED);
    }

    @Test
    void everyMappedJUnitMethodExistsAndHasTestAnnotation()
            throws Exception {

        for (var entry : MAPPINGS.entrySet()) {
            Evidence evidence = entry.getValue();

            Class<?> type = Class.forName(
                evidence.testClass(),
                false,
                getClass().getClassLoader()
            );

            Method method = type.getDeclaredMethod(
                evidence.testMethod()
            );

            assertThat(method.isAnnotationPresent(Test.class))
                .as("Rule %s -> %s#%s",
                    entry.getKey(),
                    evidence.testClass(),
                    evidence.testMethod())
                .isTrue();

            assertThat(evidence.verificationEngine())
                .isNotBlank();
        }
    }
}
```

### 6.3. Scope Proven by the Gate

If a rule ID is removed from `MAPPINGS`, a method is renamed, or the JUnit annotation is dropped, the gate turns red. However, it **does not check whether the method body actually calls `verify()` or `ArchRule.check()`**.

For example, if someone empties `verifiesModuleModel()` while keeping `@Test`, the registry still passes. Therefore, you need:

- Code review to map rule IDs to the right verifiers.
- Controlled negative probes for critical rules.
- Execution reports from JUnit/CI, not reflection alone.
- A policy source maintained **independently** from the mapping implementation.

Having `REQUIRED` and `MAPPINGS` in one class is a runnable illustration; if both are edited together to drop a rule, the gate cannot catch it. In real systems, the rule inventory should be version-controlled/reviewed independently or backed by a clearly governed policy source.

### 6.4. When Using @ArchTest Instead of JUnit @Test

ArchUnit also supports `@ArchTest` on fields/methods with `@AnalyzeClasses`. When choosing that model, the registry must recognize the **corresponding annotation/method shape** and the ArchUnit JUnit engine's test execution report.

The lesson examples use **JUnit 5 `@Test` calling `ArchRule.check(...)`**, so `getDeclaredMethod(...)` reflection checks it directly. Never treat an `@ArchTest` field as missing a test just because the current inventory check only knows `@Test`.

## 7. Execution Evidence: JUnit XML and Rule-Level Status

An existing mapping is **MAPPED**; it does not prove CI executed the test. Join **rule ID → JUnit class/method → testcase result** on the exact revision.

### 7.1. Where Should Reports Come From?

Under standard Maven/Gradle configurations:

```text
Maven Surefire: target/surefire-reports/TEST-*.xml
Maven Failsafe: target/failsafe-reports/TEST-*.xml
Gradle test:    build/test-results/test/TEST-*.xml
Gradle integrationTest (if present):
                build/test-results/integrationTest/TEST-*.xml
```

These locations are conventions, not guaranteed if the build is customized. CI should clean report outputs or use a fresh workspace to avoid reading stale results.

Abbreviated JUnit XML result example:

```xml
<testsuite tests="1" errors="0" failures="0" skipped="0">
  <testcase
      classname="com.acme.shop.ModuleArchitectureTests"
      name="verifiesModuleModel"/>
</testsuite>
```

This single testcase links to **MOD-001/002/003**. If the test was excluded by a filter, all three rules are **NOT_EXECUTED**; do not mark them PASSED simply because the inventory knows the class.

### 7.2. Algorithm to Join Back to Rule IDs

```text
requiredRules = policy inventory, independent of tests
mappings      = ruleId -> className + methodName + engine
results       = JUnit XML of CURRENT CI run / commit

for rule in requiredRules:
    if no mapping:
        status = UNMAPPED
        continue

    testcase = find exact JUnit result for mapping[rule]

    if no testcase:
        status = NOT_EXECUTED
    else if testcase skipped:
        status = SKIPPED
    else if testcase contains failure/error:
        status = FAILED
    else:
        status = PASSED

    detectionVerified = targeted negative probe result
    # Do not infer it from PASSED

fail CI if a REQUIRED rule lacks acceptable execution
or fails its explicit policy
```

This is **pseudocode**, not an executed script. With dynamic/parameterized tests or custom test engines, adjust `classname` and `name` matching to real reports.

### 7.3. Verify the Right Result Source

- JUnit results must belong to the **commit SHA** under merge review.
- Class/method names must match the mapping exactly; do not loosely match by suffix.
- `@Disabled` and excluded tests must be recorded as **SKIPPED/NOT_EXECUTED**.
- If the registry method ran while `verifiesModuleModel` did not, IDs MOD-001/002/003 **have no execution proof**.
- The module discovery guard must also run and pass, even if reported in a **scope assurance** column rather than folded into the rule numerator.
- If a JUnit report is absent because a CI job was skipped, do not use `BUILD SUCCESS` from another job to mark PASS.

### 7.4. Machine-Readable Report per Rule

```text
ruleId: MOD-003
scope: production module graph
testCase: com.acme.shop.ModuleArchitectureTests#verifiesModuleModel
mapped: yes
executed: yes
passed: yes
detectionVerified: yes
negativeProbe: shipping -> catalog public API
revision: <CI commit identifier>
```

For `SRC-001` or `TST-001`, `negativeProbe` must differ and match the importer scope. Do not attach the same random failure to every rule.

## 8. Negative Testing per *Rule Category*, Not Just a Green verify()

This is the decisive step to know **the test guards the intended rule**, especially when one `verify()` maps to multiple rules.

### 8.1. MOD-001 — Intentionally Create a Module Cycle

The valid application already has `orders → catalog`. On a **temporary test branch**, add a type in production `catalog` with a field referencing `orders.PlaceOrder`:

```java
// Temporary file in catalog.internal, used only on the canary branch.
package com.acme.shop.catalog.internal;

import com.acme.shop.orders.PlaceOrder;

class CycleProbe {

    private PlaceOrder orders;
}
```

This introduces a `catalog → orders` edge, combining with `orders → catalog` to form a cycle. Expect `ModuleArchitectureTests#verifiesModuleModel` to **turn red due to a module cycle**, not an unrelated error.

Never keep the canary on the main branch. If a field is stripped from bytecode by compiler/tooling in a special case, use a real dependency in a method/signature so the analyzer detects it.

### 8.2. MOD-002 — Use Another Module's Internal API

`orders` is allowed to depend on public `catalog`. On the test branch, add a **Java-public type** in `catalog.internal` and make a production `orders` class use it:

```java
// Canary illustration only: CatalogInternalPort is a public type
// in package com.acme.shop.catalog.internal.
package com.acme.shop.orders.internal;

import com.acme.shop.catalog.internal.CatalogInternalPort;

class ForbiddenCatalogDependency {

    private CatalogInternalPort internal;
}
```

Module `orders` is still permitted to depend on `catalog` at the module level, yet **must not enter internal APIs**. Expect `verify()` to report a public/internal boundary violation.

**Why pick a public type?** If the type were Java package-private, the Java compiler would block it, and the test would not prove the Spring Modulith rule works. The negative probe must compile so the architecture verifier gets a chance to catch the error.

### 8.3. MOD-003 — Violate allowedDependencies Without Violating Visibility

`shipping` is only allowed to depend on `orders::events`. On the test branch, add a type reference in `shipping` to **catalog's public API**:

```java
// Temporary canary for shipping: public catalog API, yet
// shipping is not allowed to depend on catalog per policy.
package com.acme.shop.shipping.internal;

import com.acme.shop.catalog.ProductLookup;

class ForbiddenCatalogShortcut {

    private ProductLookup lookup;
}
```

Here `ProductLookup` is a valid public type of `catalog`. The violation is **`allowedDependencies`**, not internal visibility. `verify()` must report a policy-violating dependency.

### 8.4. SRC-001 — Field Injection in Production

On the test branch, give a **production** Spring component an `@Autowired` field:

```java
package com.acme.shop.orders.internal;

import com.acme.shop.catalog.ProductLookup;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Component;

@Component
class FieldInjectionProbe {

    @Autowired
    private ProductLookup products;
}
```

Expect `ProductionStyleArchitectureTests#productionDoesNotUseFieldInjection` to turn red. If it stays green, check whether the ArchUnit importer actually sees the class in production output.

This canary only violates a **project-defined code style/DI policy**, not a universal Spring Modulith rule.

### 8.5. TST-001 — Shipping Test Imports orders.internal

Place a temporary **Java-public type** inside `orders.internal`. Make `src/test/java/com/acme/shop/shipping/ShippingModuleTests.java` reference it in a field or method:

```java
// Fragment inserted into shipping test on the canary branch.
// Assumes PublicOrdersInternalProbe is Java-public
// and resides in package orders.internal.
private com.acme.shop.orders.internal.PublicOrdersInternalProbe
    forbidden;
```

Expect `TestSourceArchitectureTests#shippingTestsAvoidOrdersInternalTypes` to turn red. If the importer only sees production classes or misses `ShippingModuleTests`, the rule can pass falsely; the guard in section 5 helps catch part of this failure mode.

### 8.6. In Negative Testing, Distinguish “Red for the Right Reason” from “Accidental Red”

A compile error, test infrastructure startup failure, or an assertion failing in another test does **not** prove the target rule is sensitive to violations. Verify:

1. Exactly one violation category is injected on a temporary branch/commit.
2. The code still compiles (when testing bytecode rules).
3. The exact target architecture test/gate executes.
4. The failure message names the target type/dependency/rule.
5. Reverting the canary turns it **green** under the same configuration.
6. Faulty code is never committed to `main`.

`DETECTION-VERIFIED` should only be claimed after an appropriate negative probe or equivalent automated proof, never because an arbitrary error once occurred.

## 9. Coverage Formulas and Gap-Revealing Reports

### 9.1. Four Metrics by Rule ID

Let:

- `R`: set of required rules in policy.
- `M`: set of rules with valid mappings.
- `X`: set of rules whose required checks actually ran in CI.
- `P`: set of rules whose required checks ran and passed.
- `D`: set of rules with a negative probe catching the right violation.

For `|R| > 0`:

\[
\operatorname{MappedRuleCoverage}
=\frac{|R\cap M|}{|R|}\times100\%
\]

\[
\operatorname{ExecutedRuleCoverage}
=\frac{|R\cap X|}{|R|}\times100\%
\]

\[
\operatorname{PassedRuleCoverage}
=\frac{|R\cap P|}{|R|}\times100\%
\]

\[
\operatorname{DetectionVerifiedCoverage}
=\frac{|R\cap D|}{|R|}\times100\%
\]

If `R` is empty, report **N/A — policy inventory not yet confirmed** rather than defaulting to 100%.

### 9.2. Sample Report Showing Real Gaps

Suppose five rules are mapped. In CI, `ModuleArchitectureTests` and `ProductionStyleArchitectureTests` pass, but `TestSourceArchitectureTests` did not run due to a task filter:

| Rule ID | Mapped | Executed | Passed | Detection-Verified | Gap |
|---|---|---|---|---|---|
| MOD-001 | Yes | Yes | Yes | Yes | None |
| MOD-002 | Yes | Yes | Yes | Yes | None |
| MOD-003 | Yes | Yes | Yes | No | Allowed-deps canary not yet tested |
| SRC-001 | Yes | Yes | Yes | No | Field-injection canary not yet tested |
| TST-001 | Yes | No | No data | No | Test-source rule filtered out |

Then:

- **Mapped**: 5/5 = **100%**.
- **Executed**: 4/5 = **80%**.
- **Passed**: 4/5 = **80%**.
- **Detection-verified**: 2/5 = **40%**.

This is an **illustrative report**, not results collected from a repository. Because `TST-001` did not run, report **NOT_EXECUTED**, not **FAILED**.

### 9.3. Do Not Inflate Ratios with Artificial Rule IDs

Do not split a single rule “forbid importing `orders.internal`” into dozens of sub-package rule IDs just to increase the count of mapped rules. Each ID must reflect an **independent policy verifiable by a concrete test**.

Conversely, if a rule actually comprises two non-equivalent obligations—e.g., “event published” and “event committed”—**split** them, while keeping them in **behavior/integration coverage** instead of adding them to static architecture rule coverage.

### 9.4. Separate Guards and Diagnostics

Also report:

- **Module discovery PASS/FAIL**: does the model detect all expected application modules?
- **Test import scope PASS/FAIL**: does ArchUnit scan the right test sources?
- **Packaging PASS/FAIL**: do test fixtures leak into the production JAR?
- **@ApplicationModuleTest behavior PASS/FAIL**: do module contracts pass?
- **Event/DB integration PASS/FAIL**: do producer, consumer, commit, and retry have separate evidence?

Only include items in the **rule coverage denominator** when they are defined as a rule with a specific owner and check. Keep labels consistent so dashboard meanings do not drift across sprints.

## 10. CI Quality Gate, Hands-On Exercise, and Handover Checklist

### 10.1. Pipeline Must Catch Both Mapping and Execution

```mermaid
flowchart TD
    PR["PR / commit"] --> POLICY["Policy inventory / rule IDs"]
    PR --> MODEL["Module discovery + verify()"]
    PR --> CUSTOM["ArchUnit production / test-source rules"]
    POLICY --> MAP["ArchitectureRuleCoverageTests"]
    MODEL --> RESULT["JUnit execution results"]
    CUSTOM --> RESULT
    MAP --> CHECK{"All required rules mapped?"}
    CHECK -->|No| FIX["Block merge, add gate/test"]
    CHECK -->|Yes| XML["Collect JUnit XML of current commit"]
    RESULT --> XML
    XML --> JOIN["Join rule ID -> test method -> result"]
    JOIN --> PASS{"Required checks executed/passed?"}
    PASS -->|No| FIX
    PASS -->|Yes| SENS["Targeted negative probes on schedule/rule changes"]
    SENS --> REVIEW["Review coverage gaps then merge"]
```

Negative probes can run on a controlled branch/canary workflow when changing the rule engine or policy, **without** injecting violating code into every production PR. However, for any new rule, red–green proof should exist before the team trusts the rule.

### 10.2. Reference Build Commands, Not Executed Results

```bash
# Maven: configure Surefire/Failsafe and appropriate test profiles.
./mvnw -B clean verify

# Gradle: custom integrationTest tasks must be invoked explicitly if present.
./gradlew clean test
```

CI must collect real JUnit XML for the exact build task and commit. Never treat a `BUILD SUCCESS` line as proof that every architecture test class ran.

### 10.3. Common Implementation Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Counting `*ArchitectureTests.java` files | One file may verify many or zero rules | Use rule IDs and mappings |
| Building policy from existing test names | Untested rules vanish from denominator | Independent policy inventory |
| Assuming `verify()` covers all project rules | Ignores ArchUnit/test scope/artifacts | Record verifier per scope |
| Reporting passed once class/method maps | No execution evidence | Cross-check JUnit XML |
| Skipping module discovery checks | `verify()` passes on an incomplete model | Scope assertions |
| Empty ArchUnit imports | Rule passes vacuously | Guards/canaries and negative probes |
| Claiming rule sensitivity on compile errors | Does not prove the rule catches violations | Must fail in target engine/rule |
| Putting test sources in production denominator | Mixes distinct policy scopes | Separate scopes cleanly |
| Changing rules without updating registry | Coverage drift | Policy diff review + CI |
| Ignoring skipped tests | False-green coverage | Required execution check |

### 10.4. Round-by-Round Red–Green Exercise

**Context:** a modular monolith with `catalog`, `orders`, and `shipping`. The team currently has a single `ApplicationModules.verify()` test and claims “architecture is 100% tested.”

**Round A — Build the rule catalog.**

1. Define the five rule IDs `MOD-001/002/003`, `SRC-001`, `TST-001` from section 2.
2. Record scope, owner, violation example, and checker tool for each rule.
3. Classify `ModuleDiscoveryTests` as a scope guard rather than counting it as one of the five rules.
4. Mark organizational rules not yet automated as **UNMAPPED** instead of deleting them from policy.

**Round B — Write architecture tests.**

1. Create `ModuleArchitectureTests#verifiesModuleModel` calling `ApplicationModules.of(ShopApplication.class).verify()`.
2. Create `ModuleDiscoveryTests` confirming expected modules are discovered.
3. Create `ProductionStyleArchitectureTests` forbidding `@Autowired` fields in production.
4. Create `TestSourceArchitectureTests` blocking `shipping` tests from importing `orders.internal`.
5. Check import scopes; the test-source rule must see at least one `shipping` test class.

**Round C — Inventory mappings.**

1. Create `ArchitectureRuleCoverageTests` with five required IDs and binding fields.
2. Confirm each ID points to a real class/method.
3. Remove one binding and run the inventory test; expect red.
4. Restore it and rename the mapped test method; expect red via reflection.

**Round D — Verify detection capability.**

1. Introduce a module cycle via field type `catalog → orders`.
2. Introduce an internal-API violation from `orders` to a `catalog.internal` Java-public type.
3. Introduce an `allowedDependencies` violation from `shipping` to `catalog`'s public API.
4. Introduce a production `@Autowired` field.
5. Introduce a test-source cross-internal dependency `shipping → orders.internal`.
6. Inject **one** violation at a time, run the exact gate, inspect the failure message, revert, and verify green.

**Round E — Measure real CI.**

1. Run all required architecture tests on the commit to merge.
2. Collect JUnit XML from the exact Maven/Gradle tasks.
3. Map the five rule IDs to method results.
4. If `TestSourceArchitectureTests` is filtered out, report `TST-001 = NOT_EXECUTED`.
5. Output the Mapped/Executed/Passed/Detection-verified table and document gaps.

**Round F — Conclusion.** Explain why a green `orders` `@ApplicationModuleTest` or green `PublishedEvents` test does not prove `MOD-001`, `MOD-002`, `MOD-003`, or `TST-001` were verified. Keep behavioral/module/event/database tests on separate evidence tracks.

### 10.5. Rule Coverage Review Checklist

| # | Question | Expected Evidence |
|---|---|---|
| 1 | Are policy rule IDs governed independently of tests? | Reviewed registry/diff |
| 2 | Does each rule have a clear owner, scope, and violation case? | Rule definition |
| 3 | Are built-in vs. custom rules categorized properly? | Verifier mapping |
| 4 | Does the Spring Modulith model detect the right modules? | Discovery JUnit |
| 5 | Does `verify()` run independently? | JUnit result |
| 6 | Does custom production ArchUnit have the right import scope? | Production class set + red–green |
| 7 | Does the test-source rule see the right test classes? | Test import guard |
| 8 | Does every rule ID point to a real class/method? | Inventory JUnit |
| 9 | Does the registry miss any new rules? | Policy diff review |
| 10 | Did the JUnit testcase run on the current commit? | XML artifact + commit SHA |
| 11 | Are failed, skipped, and not-executed distinguished? | Per-rule status |
| 12 | Is one test mapping to multiple rules reported honestly? | Rule-to-check trace |
| 13 | Have critical rules undergone targeted negative probes? | Targeted failure |
| 14 | Did the red probe fail due to the right rule, not compile/setup? | Failure diagnostics |
| 15 | Was the canary reverted and green confirmed? | Git diff/CI evidence |
| 16 | Are runtime/event/DB policies mistakenly marked covered? | Scope review |
| 17 | Does CI enforce required checks/branch protection? | Pipeline config/report |
| 18 | Do gaps have owners and remediation plans? | Coverage table |

### 10.6. Review Questions

**1. Can one `ModuleArchitectureTests` running `verify()` map to three rules?** Yes, if all three rules are genuinely enforced by the verifier; however, it remains **one JUnit method**, and separate probes are needed to prove each violation category is caught.

**2. Why build the rule inventory before counting tests?** If rules are derived from test names, untested rules vanish from the denominator.

**3. Does a passing `@ApplicationModuleTest` protect against module cycles?** No. It tests the Spring module context/behavior within its bootstrap scope, not full architecture verification.

**4. Does `verify()` automatically check every dependency from `src/test`?** Do not assume so. Use a test-source rule with the right importer and negative probes.

**5. Why does an ArchUnit rule need an import scope guard?** A rule running over an empty or mis-scoped class set can pass without protecting target code.

**6. Is a test mapping with `@Test` enough to report a rule PASSED?** No. JUnit execution results from the current revision are required.

**7. Why must an internal-API violation probe use a Java-public type in the internal package?** So the code compiles and gives the architecture verifier a chance to catch it, rather than being blocked early by the Java compiler.

**8. How do you distinguish an `allowedDependencies` violation from an internal-API violation?** Pick a public type in a module **disallowed as a dependency**, whereas the internal-API canary uses an internal type inside an already-allowed module.

**9. Can we report “5/5 rules mapped” when a test is skipped?** Yes at the mapping level, but execution/pass coverage must drop; never collapse it into 100% tested.

**10. Do Testcontainers or `PublishedEvents` count as static architecture rule tests?** Only if defined as an explicit policy with matching scope and checker. Normally they are separate integration/behavior evidence.

## Conclusion

**Measuring which architectural rules have tests** does not mean counting `*ArchitectureTests` files or seeing a green `ApplicationModules.verify()` and declaring victory. It requires **rule IDs with scope and owners**, **mappings to concrete verifiers**, **JUnit/CI execution evidence**, and—for critical rules—**negative probes proving the verifier catches the exact violation**.

In **SPRING_MODULITH_VERIFICATION_TESTING**, `ApplicationModules.verify()` is the foundation guarding module cycles, internal APIs, and `allowedDependencies`; ArchUnit or build checks enforce custom production/test-source policies; `@ApplicationModuleTest`, `PublishedEvents`, and database/integration tests supply separate behavioral evidence. Keeping these evidence types distinct in the **CI quality gate** exposes which rules **lack a check**, **have a check that didn't run**, or **passed without a detection probe**—instead of an unsubstantiated “100% architecture coverage” metric.
