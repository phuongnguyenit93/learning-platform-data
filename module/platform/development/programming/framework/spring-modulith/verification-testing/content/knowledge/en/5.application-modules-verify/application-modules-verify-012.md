# Limitations of Static Verification Based on Bytecode and Packages in Spring Modulith

## 1. Architecture Verification Is Necessary, Yet It Does Not Verify the Entire System

A Spring Boot application can be split into clear **application modules**, pass `ApplicationModules.verify()`, and still harbor serious issues: two modules modifying the same database table, a listener failing to receive an event, an HTTP adapter calling the wrong endpoint, or a bean failing to initialize in the real environment.

This does not diminish the value of `verify()`. The tool solves **a specific class of problems**: verifying **static dependency structures between Java types and application module boundaries**. It helps catch dependency cycles, internal API usage, and relationships violating `allowedDependencies` before changes make the architecture hard to maintain.

However, **"static verification passed" does not mean "the application has correct business logic, correct data, and runs properly when integrated"**.

This lesson belongs to the **ApplicationModules.verify** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`, aiming to build skills in verifying architectural boundaries and combining `@ApplicationModuleTest`, event testing, database testing, integration testing, and CI quality gates to prevent invalid dependencies and regressions.

After this lesson, you will:

- Describe the inputs, scope, and outputs of `ApplicationModules.verify()`.
- Distinguish **static dependencies visible via bytecode** from **dynamic runtime dependencies**.
- Explain why HTTP, message brokers, reflection, SQL, and shared databases can fall outside direct detection by this check.
- Recognize the limits of determining modules by packages and published APIs.
- Design a **multi-layered testing matrix** to cover precisely what static verification cannot confirm.
- Place appropriate tests into CI, avoiding mistaking a green architecture test for overall system quality.

## 2. What Does `ApplicationModules.verify()` Actually Check?

Suppose an application has the following structure:

```text
com.acme.shop
├── ShopApplication.java
├── catalog
│   ├── ProductCatalog.java
│   └── internal
│       └── ProductJpaRepository.java
├── ordering
│   ├── OrderService.java
│   ├── OrderPlaced.java
│   └── package-info.java
├── payment
│   ├── PaymentPort.java
│   └── internal
│       └── PaymentProcessor.java
└── inventory
    ├── StockAvailability.java
    └── internal
        └── StockRecord.java
```

With the default detection strategy, direct subpackages under the application's root package form four application modules: `catalog`, `ordering`, `payment`, and `inventory`. Types located directly in a module's root package belong to the **default API**; types in unpublished subpackages are considered **internal**.

Spring Modulith builds an application module model and uses an architecture analysis engine based on compiled Java types, through tools such as ArchUnit, to determine static dependency relationships. From those relationships, `verify()` checks foundational rules:

| Rule | Blocked example | Reason |
| --- | --- | --- |
| No cycles between modules | `ordering → payment → ordering` | The dependency graph has a path returning to the originating module. |
| No access to unpublished API parts | `ordering.OrderService` uses `catalog.internal.ProductJpaRepository` | Source module depends on an implementation detail of another module. |
| Comply with `allowedDependencies` if declared | `ordering` may only use `catalog` yet references `payment.PaymentPort` | Relationship falls outside permitted dependency directions. |

Other constraints may be added depending on configuration or integrated libraries. **The static rule set does not automatically infer every architectural decision the team has not described.**

### Example Architecture Verification in JUnit

```java
// src/test/java/com/acme/shop/ModuleArchitectureTests.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void moduleDependenciesStayWithinBoundaries() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        modules.verify();
    }
}
```

When no violations are detected, `verify()` completes normally. When violations exist, it throws an exception so JUnit marks the test as failed, provided the exception is not caught and ignored.

This is **structural verification**. This test normally does not need to start a full Spring application context or database to analyze those static relationships.

## 3. Which Relationships Does Bytecode Reveal?

The architecture analyzer inspects **actual Java type references present in compiled code**, rather than simply counting `import` lines appearing in source files.

For example, module `ordering` uses `catalog`'s API:

```java
package com.acme.shop.ordering;

import com.acme.shop.catalog.ProductCatalog;

public class OrderService {

    private final ProductCatalog products;

    public OrderService(ProductCatalog products) {
        this.products = products;
    }
}
```

The field and constructor contain the `ProductCatalog` type. The analyzer can record the **`ordering → catalog`** edge. Common sources of static type references include:

| Type relationship source | Example | Can help detect static edge? |
| --- | --- | --- |
| Field | `ProductCatalog products` | Yes. |
| Constructor parameter | `OrderService(ProductCatalog products)` | Yes. |
| Method parameter or return type | `ProductInfo lookup(ProductId id)` | Possibly, depending on referenced types and metadata collected by the analyzer. |
| Extending or implementing an interface | `implements PaymentPort` | Yes. |
| Instantiation, method call, member access | `new ProductId(...)` | Yes when generating a type reference in bytecode. |
| Generics, annotations, and class metadata | `List<ProductInfo>` | May be detected depending on the information form and analyzer. |
| Unused, redundant `import` | `import com.acme.shop.payment.PaymentPort;` | **Does not by itself prove** a dependency edge. |

The point to remember is that `ApplicationModules.verify()` evaluates **static dependencies detected by the analyzer**, rather than executing every business code branch. A type may be referenced in a branch whose behavior never runs; conversely, a runtime interaction can occur without a direct type reference between two modules.

```mermaid
flowchart TD
    CODE["Compiled Java classes"] --> TYPES["Analyzed static type references"]
    TYPES --> MODULES["Map types to application modules"]
    MODULES --> RULES["Check APIs, allowedDependencies, cycles"]
    RULES --> RESULT["verify(): returns or throws error"]
    RUNTIME["HTTP, SQL, broker, reflection, and runtime behavior"] -.->|"Not automatically in full scope"| RULES
```

This is a scope diagram, not a guaranteed internal algorithm order across all Spring Modulith versions.

## 4. First Limitation: Dynamic Dependencies Do Not Necessarily Create Java Type Edges

Some forms of communication are resolved at **runtime** via configuration strings, URLs, topic names, class names, or external data. They can tightly couple two modules in behavior without forming a static dependency edge between the corresponding types.

### 4.1. HTTP Calls by URL

Suppose `ordering` calls a stock-checking endpoint:

```java
package com.acme.shop.ordering;

import org.springframework.web.client.RestClient;

public class RemoteStockLookup {

    private final RestClient client;

    public RemoteStockLookup(RestClient client) {
        this.client = client;
    }

    public Boolean hasStock(Long productId) {
        return client.get()
                .uri("/inventory/stock/{id}", productId)
                .retrieve()
                .body(Boolean.class);
    }
}
```

At the Java type level, this code references Spring Framework's `RestClient`, not necessarily an `inventory.StockAvailability` class from the `inventory` application module. **The path string `"/inventory/stock/{id}"` does not automatically create a Java type edge `ordering → inventory`** for `verify()` to evaluate.

Nevertheless, runtime still depends on the endpoint, response format, authentication, latency, and provider availability.

**Compensate with:** HTTP integration tests, contract tests, timeout/retry tests, and reviews of inter-module communication rules. If both modules live in the same application, evaluate whether internal HTTP calls are truly necessary or merely complicate boundaries.

### 4.2. Communication via Message Brokers

A publisher may send a message to a topic named `payment-requested`. A consumer in another module reads messages from the corresponding topic. If both sides use only **topic name strings and independently configured payload formats**, the static verifier does not necessarily detect a direct Java type relationship between publisher and consumer.

Conversely, if `payment` declares a listener receiving an event class `ordering.OrderPlaced`, **the reference to the event type itself** can create a `payment → ordering` edge detected by the analyzer. Yet even if `verify()` judges that edge valid, it still **does not confirm** that the event is sent, received, deserialized, handled, or retried properly.

**Compensate with:** event scenario tests, publisher/consumer tests, schema/contract tests, transactions, duplicate handling, and idempotency when appropriate.

### 4.3. Reflection and String-Based Type Names

An illustrative example:

```java
package com.acme.shop.ordering;

public class DynamicAdapterLoader {

    public Class<?> load(String configuredClassName)
            throws ClassNotFoundException {
        return Class.forName(configuredClassName);
    }
}
```

If runtime configuration supplies the name `com.acme.shop.payment.internal.SomeAdapter`, the code only has a direct relationship with Java's reflection API; **there is not necessarily a static type reference** to `SomeAdapter` in `DynamicAdapterLoader`.

Class loading via reflection, plugin discovery, or class names stored in configuration may not show up as inter-module edges in type analysis.

**Compensate with:** startup tests, runtime configuration tests, tests for selected plugins/adapters, and reviews of class-loading allowlists.

## 5. Second Limitation: Data Dependencies Cannot Be Fully Inferred from Packages

A sound module boundary is not only about **who imports whose classes**, but also about **who owns which data**.

Suppose the `catalog` module owns the `products` table. A class in `ordering` might run SQL via a string:

```java
package com.acme.shop.ordering;

import org.springframework.jdbc.core.JdbcTemplate;

public class OrderPricingQuery {

    private final JdbcTemplate jdbc;

    public OrderPricingQuery(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public String findProductName(Long productId) {
        return jdbc.queryForObject(
                "select name from products where id = ?",
                String.class,
                productId
        );
    }
}
```

The code only references `JdbcTemplate` at the type level. The table name `products` is inside a SQL string; `verify()` does not automatically know that this table **is owned by the `catalog` module**, nor can it conclude `ordering` violates data-ownership policy from the module graph alone.

The same thing can happen when:

- Two modules modify the same table using separate repositories or queries.
- Module A reads module B's schema directly over a shared JDBC connection.
- Module A relies on triggers, views, or stored procedures managed by module B.
- Data is shared via cache keys or string-based collection names.

### Why Is This a Risk?

If `catalog` changes the `products` schema, `ordering`'s SQL query can break even though every Java type dependency between modules remains valid. When two modules both write data, transaction and consistency rules can also be violated without creating a cycle or internal package access.

**Compensate with:** explicit table/collection ownership rules per module, SQL and migration reviews, repository tests against real or realistic databases, transaction integration tests, and design-level data access audits.

A usually better solution is to have `catalog` publish a **business query API** such as `ProductCatalog.findName(...)`; other modules use that API instead of reading the table directly. Even then, protecting data ownership still requires rules and additional tests.

## 6. Third Limitation: Valid Structure Does Not Prove Bean Wiring and Correct Behavior

Static verification answers **"is the type dependency direction valid?"**, not **"can the application start up and perform its functions properly?"**.

For example, `ordering` uses only the public interface `catalog.ProductCatalog`. The `ordering → catalog` relationship may be valid according to `verify()`. Yet when starting the Spring context, the application can still fail if:

- No bean implements `ProductCatalog`.
- Multiple beans of the same type exist without an appropriate selection rule.
- A bean depends on unavailable secrets, endpoints, or profiles.
- An implementation respects boundaries yet returns wrong business results.
- Transactions or exception handling do not meet requirements.

An architecturally valid dependency example:

```java
package com.acme.shop.ordering;

import com.acme.shop.catalog.ProductCatalog;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final ProductCatalog products;

    public OrderService(ProductCatalog products) {
        this.products = products;
    }

    public boolean canOrder(Long productId) {
        return products.existsById(productId);
    }
}
```

`verify()` does not instantiate the `OrderService` bean to prove a `ProductCatalog` is actually injected. A test with a **Spring application context** or behavioral test is needed to confirm that.

| Runtime issue | Guaranteed to be caught by `verify()`? | Verification approach |
| --- | --- | --- |
| Missing bean implementing interface | No | Spring context test or `@ApplicationModuleTest` |
| Wrong qualifier or bean selection | No | Context and wiring tests |
| `existsById` logic returns wrong result | No | Unit/module tests |
| Wrong entity mapping or SQL query | No | Database integration tests |
| Transaction/rollback error | No | Integration tests with appropriate transactions and database |
| Timeout, auth, TLS, or HTTP contract error | No | HTTP/contract/integration tests |

### What Does `@ApplicationModuleTest` Add?

`@ApplicationModuleTest` provides the ability to test a single application module in an appropriate Spring context. It helps verify beans, configuration, and behavior within module scope; when interacting with other modules, tests must be designed around Spring Modulith's bootstrap/dependency mechanisms and suitable test doubles or fixtures.

Example test skeleton (business assertions must be completed according to the real domain):

```java
package com.acme.shop.ordering;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrderingModuleTests {

    @Autowired
    OrderService orders;

    @Test
    void moduleWiresItsOrderService() {
        assertThat(orders).isNotNull();
    }
}
```

The sample test checks module loading and bean injection, **which is not yet enough to confirm order-placement business logic is correct**. Test cases for inputs, outputs, interactions, transactions, and domain errors of the specific system must be added.

## 7. Fourth Limitation: Dependency-Valid Events Can Still Fail at Runtime

Spring Modulith supports inter-module communication via events. This mechanism can reduce direct dependencies from publisher to consumer, yet **it does not automatically make event handling correct or reliable**.

Suppose `ordering` publishes an event type:

```java
// com/acme/shop/ordering/OrderPlaced.java
package com.acme.shop.ordering;

public record OrderPlaced(Long orderId) {
}
```

Module `payment` has a listener using that type:

```java
// com/acme/shop/payment/internal/PaymentOnOrderPlaced.java
package com.acme.shop.payment.internal;

import com.acme.shop.ordering.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class PaymentOnOrderPlaced {

    private final PaymentProcessor processor;

    PaymentOnOrderPlaced(PaymentProcessor processor) {
        this.processor = processor;
    }

    @EventListener
    void on(OrderPlaced event) {
        processor.requestPayment(event.orderId());
    }
}
```

`PaymentProcessor` in the example is a component inside `payment.internal` itself. Referencing the `OrderPlaced` type creates a static relationship `payment → ordering`. If `ordering` does not reference back to `payment`, the graph can remain acyclic.

Even so, `verify()` **does not verify that**:

- `OrderPlaced` is actually published after the ordering business operation.
- The listener is registered and executes within the right transaction.
- Synchronous, asynchronous, or after-commit execution matches requirements.
- When a listener fails, retry/recovery or publication persistence behaves according to configuration.
- Events are not processed twice in a way causing unintended side effects.
- Event payloads match the consumer's contract and version.

A basic `@EventListener` only illustrates how a listener is registered. It **does not automatically guarantee** asynchronous processing, durable delivery, or retries. Those properties depend on specific mechanisms, configuration, and design.

**Compensate with:** event scenario tests, verifying event publishing/consumption, transaction tests, fault injection, idempotency tests, and integration tests for brokers/event publications when needed.

## 8. Fifth Limitation: The Module Model Is Only Accurate Within the Analyzed Scope

A verification check can "pass" because it **does not see** parts of the application that the team assumes it is checking. Therefore, you must verify the **module model scope itself**, not just the outcome of `verify()`.

### 8.1. Root Package and Detection Strategy

`ApplicationModules.of(ShopApplication.class)` is used to detect modules belonging to the application. With the default strategy, direct subpackages under the application package become application modules. If the application class sits in the wrong package, or if the project customizes the detection strategy, the actual module set may differ from expectations.

For instance, a package `com.acme.shared` outside the detected scope should not be **assumed by default** to be an application module that `verify()` protects in the same way as `catalog`, `ordering`, or `payment`.

**Action needed:** inspect package structure, detected modules, and the choice of root application class in tests. In multi-module builds or multi-application projects, clearly establish which scope is scanned and verified.

### 8.2. Package Changes Can Alter Results Without Improving Design

Suppose a team moves the `catalog.internal.ProductJpaRepository` repository up to `catalog.ProductJpaRepository`. Then the type sits in `catalog`'s default API by convention, so the internal package access error disappears. Yet **from a design perspective**, exposing a persistence repository externally can be even worse.

This shows that **complying with configured policy does not mean the policy itself aligns with business design**. Package names and `@NamedInterface` should reflect real contracts, not be tweaked merely to permit every reference.

### 8.3. `allowedDependencies` Configuration Does Not Infer Business Intent on Its Own

If the team has not declared dependency restrictions for `ordering`, a reference to `payment`'s public API may not violate dependency-direction constraints even though the intended architecture forbids `ordering` from knowing `payment` directly.

A constraint can be added:

```java
// com/acme/shop/ordering/package-info.java
@ApplicationModule(allowedDependencies = "catalog")
package com.acme.shop.ordering;

import org.springframework.modulith.ApplicationModule;
```

Then, if `ordering` directly references `payment`'s API, `verify()` has grounds to report a relationship outside the permitted scope.

**Not declaring a rule means the tool lacks sufficient information to enforce that rule.** Important architectural decisions must be encoded as module APIs, named interfaces, `allowedDependencies` constraints, or appropriate supplementary verification rules.

### 8.4. Uncompiled Code or Code Excluded from the Analysis Set

Because verification relies on classes and metadata accessible to the analyzer, do not assume uncompiled source code, a deployment-only plugin, or an artifact absent from the analysis classpath is checked alongside application code.

**Compensate with:** running builds with the right scope, using appropriate test dependencies and configuration, checking source sets/classpaths, and ensuring all application modules requiring protection are present in the model.

## 9. Sixth Limitation: Dependency Checking Does Not Replace Design Principles

A relationship can be completely valid under package boundaries yet still be a **poor architectural choice**:

- A public API exposes too many methods, making callers depend broadly on internals.
- Module A knows too many business concepts of module B even without touching internal packages.
- A public interface returns data types tied to a persistence technology.
- A "common" module becomes a dumping ground for cross-cutting DTOs and helpers, obscuring ownership.
- Two modules have no cycle yet still must be released together because of a volatile contract.
- A system has valid Java dependency limits yet lacks clear ownership over data, transactions, and integration SLAs.

`verify()` helps enforce **rules recognized by the tool**, not prove that an architecture is optimal in domain boundaries, business coupling, latency, or independent deployability.

To evaluate design quality, teams still need to review module responsibilities, API surfaces, data ownership, and how contracts evolve over time.

## 10. Matrix for Selecting Checks per Risk

Based on the limitations above, build a multi-layered verification strategy:

| Risk | Appropriate check | Expectation |
| --- | --- | --- |
| Module references another module's internal package | `ApplicationModules.verify()` | Blocks static dependencies violating APIs. |
| Modules form a dependency cycle | `ApplicationModules.verify()` | Blocks closed dependency loops in the module graph. |
| Module depends against `allowedDependencies` | `ApplicationModules.verify()` | Blocks undeclared dependency directions. |
| Missing or wrongly injected bean | `@ApplicationModuleTest` / context integration test | Catches wiring/configuration and startup errors. |
| Buggy business logic inside a module | Unit tests, `@ApplicationModuleTest` | Verifies outputs, error branches, invariants, and side effects. |
| Listener misses or mishandles event | Event scenario tests and integration tests | Confirms publishing and delivery/consumption under the chosen mechanism. |
| Wrong entity mapping or SQL query | Database integration tests | Confirms persistence against schema and transactions. |
| Two modules modify the same table | Ownership review + integration tests + SQL/data permission checks | Prevents coupling outside Java APIs. |
| HTTP or message contract changes | Contract tests + integration tests | Catches endpoint, payload, and interaction errors. |
| Misconfigured reflection/plugin loading | Runtime/context tests | Catches class name, bean, and configuration errors. |
| Post-merge regressions | CI required checks | Enforces passing of appropriate test groups. |

This matrix does not mean every test must hit a real database or external service on every run. Choose **fast unit tests**, **scoped module tests**, **integration tests with reliable fixtures**, and **fast architecture tests** according to feature risk.

## 11. A Testing Strategy from Fast to Deep

You can order the pipeline to provide fast feedback:

```mermaid
flowchart TD
    PR["Pull request"] --> STATIC["JUnit: ApplicationModules.verify()"]
    STATIC -->|"Structural violation"| BLOCK["CI fails"]
    STATIC -->|"Pass"| UNIT["Unit tests and @ApplicationModuleTest"]
    UNIT -->|"Fail"| BLOCK
    UNIT -->|"Pass"| EVENT["Event scenario / transaction tests"]
    EVENT -->|"Fail"| BLOCK
    EVENT -->|"Pass"| INTEG["Database, HTTP, broker, and integration tests"]
    INTEG -->|"Fail"| BLOCK
    INTEG -->|"Pass"| DONE["Eligible to merge per required checks"]
```

Example command to run only the architecture test while refactoring:

```bash
# Maven Wrapper
./mvnw -Dtest=ModuleArchitectureTests test

# Gradle Wrapper
./gradlew test --tests "com.acme.shop.ModuleArchitectureTests"
```

Example running tests via build lifecycle:

```bash
# Maven
./mvnw verify

# Gradle with Java plugin
./gradlew check
```

**Distinction:** the `verify` phase in Maven is not the Java method `ApplicationModules.verify()`. A JUnit test must actually call this method and be discovered and run by Maven/Gradle. Inspect test reports to avoid situations where the job succeeds while the architecture verification test was skipped.

For the quality gate to work, CI must run on relevant pull requests and configure the appropriate jobs as **required checks** on the target branch. Passing static architecture checks cannot replace necessary event, data, or integration tests.

## 12. Analysis Scenario: `verify()` Is Green, Yet Payment Still Fails

Suppose an application has the intended architecture:

- `ordering` publishes the `OrderPlaced` event.
- `payment` listens for `OrderPlaced` and sends a request to the payment gateway.
- `catalog` owns product information.
- `inventory` owns stock data.

When running `ApplicationModules.verify()`, no violations are detected: modules have no dependency cycles, referenced types go through published APIs, and relationships stay within `allowedDependencies`.

However, end-to-end testing uncovers **two bugs**:

1. `payment` processes the same event twice, calling the payment gateway twice.
2. `ordering` reads the stock table directly via SQL when placing an order, so a schema change in `inventory` breaks the query.

### Analyzing Through Tool Limitations

| Bug | Why could `verify()` still pass? | How to verify and fix |
| --- | --- | --- |
| Double payment | Valid event type dependency does not prove idempotency or delivery behavior. | Test duplicate events, add idempotency rules and appropriate handling/recording mechanisms. |
| SQL directly reading `inventory` table | Table name is a SQL string; does not necessarily create a Java type edge to `inventory`. | Review data ownership, move query behind a module API, add database integration tests. |

After fixing, **re-run `verify()`**, because changing the communication design can introduce new type dependencies. Also run **event, database, and module tests**, because passing static verification does not confirm the two original bugs are gone.

**Lesson:** a green verification result is **bounded evidence for the checked rules**, not an unconditional quality certificate.

## 13. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "No dependency in the graph means two modules are completely independent." | They can still depend via HTTP, SQL, brokers, cache keys, or runtime configuration. |
| "`verify()` inspects every Java file directly." | Verification depends on compiled types and metadata accessible to the analyzer. |
| "Code compiles and `verify()` passes means the Spring context can start." | Wiring, configuration, bean conditions, and runtime errors require separate tests. |
| "Events create no dependencies between modules." | If a listener references an event type from another module, a static dependency still exists in that direction. |
| "A valid event means it is delivered and processed exactly once." | Delivery, retries, idempotency, and transactions are runtime concerns requiring design/testing. |
| "No internal access errors means the module API is good enough." | An overly broad API or leaked business responsibility can still be valid under configuration. |
| "Having `allowedDependencies` protects all data constraints." | It governs allowed relationships between modules/interfaces, without knowing table or schema ownership. |
| "A green architecture test is enough for CI." | Unit, module, event, database, integration tests, and required checks are needed according to risk. |

## 14. Self-Check Exercises

Suppose a project has four application modules `ordering`, `catalog`, `payment`, and `inventory`. The test `ApplicationModules.of(ShopApplication.class).verify()` has passed.

**Question 1.** `ordering` uses `RestClient` to call `/inventory/stock`. Will `verify()` definitely record this as an `ordering → inventory` edge?

**Answer:** No. URL strings do not necessarily create Java type references to the `inventory` module. HTTP contract/integration tests and communication-direction reviews are needed.

**Question 2.** `payment` has a listener receiving the `ordering.OrderPlaced` type. Is there an inter-module static dependency?

**Answer:** Likely yes: the listener signature references `ordering`'s event type, which can create a `payment → ordering` edge. Yet `verify()` does not confirm the listener actually receives or processes the event properly.

**Question 3.** `ordering` runs SQL `SELECT * FROM products`, a table owned by `catalog`. Why can the architecture test still stay green?

**Answer:** Table sharing is expressed in a SQL string, without necessarily creating a dependency on a Java type of the `catalog` module. Data ownership checks and database integration tests are needed.

**Question 4.** `ordering` injects the `catalog.ProductCatalog` interface, a public and permitted API. Does `verify()` guarantee a bean implementing the interface exists at runtime?

**Answer:** No. `@ApplicationModuleTest` or context integration tests are needed to verify bean wiring, and behavioral tests to confirm logic.

**Question 5.** The team moves all repositories from `catalog.internal` to the `catalog` root package so `verify()` stops failing. Has the architecture improved?

**Answer:** Not necessarily; doing so widens the default API and can increase coupling. Repositories should stay internal while publishing stable business contracts.

**Question 6.** If `verify()` misses the `inventory` module in the model due to choosing the wrong root class, is a green CI trustworthy?

**Answer:** No. You must determine the proper module detection scope and classpath/build setup, then re-run the test.

**Question 7.** Which tests should be chosen to catch duplicate event handling bugs and transaction errors?

**Answer:** Event scenario tests and transaction/database integration tests, adding duplicate/idempotency cases per business requirements; not just running `verify()`.

## 15. Checklist When Evaluating the Scope of `verify()`

Before trusting architecture verification results, check:

- **Scope:** application class, root package, detected modules, and compiled artifacts match expectations.
- **Rules:** default APIs, `@NamedInterface`, and `allowedDependencies` reflect intended architectural policy.
- **Static relationships:** internal dependencies, cycles, and dependency directions are verified with `verify()` in an actually executed JUnit test.
- **Dynamic dependencies:** HTTP, brokers, reflection, configuration, and data resources have separate testing/review strategies.
- **Behavior:** `@ApplicationModuleTest`, event tests, transactions, database tests, and integration tests run against business scenarios.
- **CI:** essential checks run on pull requests, fail accurately, and are required before merging.

**Takeaway:** `ApplicationModules.verify()` is a **static structural verification guardrail based on bytecode and package/application module boundaries**, not a test suite for all runtime interactions. It catches invalid dependencies early that Java still lets compile, yet it does not automatically see all SQL, HTTP, brokers, reflection, or correctness of transactions and events. To genuinely prevent regressions, use `verify()` together with `@ApplicationModuleTest`, event testing, database testing, integration testing, and CI quality gates.
