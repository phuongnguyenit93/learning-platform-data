# Coupling Level and Dependency Direction Between Units

A minor change in how a database is accessed sometimes forces multiple business logic classes to be modified alongside it. A test for quoting prices might need to boot an entire web service just because it creates its own connection to an external system. These issues often stem from the **degree of connection between code units** (*coupling*) and the **direction in which they depend on one another**.

In the **Structure and Dependencies** chapter of `CODE_QUALITY_FUNDAMENTALS`, this lesson explains how to observe and organize relationships among functions, classes, packages, and modules. The module's goal is to understand the properties that determine whether source code is **reliable, understandable, and easy to change**. When units have clear boundaries and dependency directions, maintainers can localize the impact of a change, test parts individually, and swap technical details with lower risk.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **dependency**, **coupling**, and **internal cohesion**.
2. Read dependency diagrams and identify which unit needs to know the details of which unit.
3. Recognize signs of tight coupling: calling concrete libraries directly, sharing mutable state, passing overly broad data structures, or creating dependency cycles.
4. Apply **Dependency Inversion** and **Dependency Injection** in Java examples without confusing the two concepts.
5. Evaluate when to introduce an abstraction and when a direct dependency is simpler and more effective.
6. Use tests and change-impact analysis to evaluate structural quality.

## 1. Units, Dependencies, and Coupling

In this lesson, a **unit** can be a method, class, package, module, or service. Analyze relationships at whichever level you choose. For example: class `QuoteService` using interface `ProductCatalog` is a class-level dependency; module `application` declaring an import from module `infrastructure` is a module-level dependency.

Unit **A depends on B** when A requires something from B in order to compile, run, or fulfill its contract. Common types of dependencies:

| Type | How Does A Depend on B? | Example |
| --- | --- | --- |
| **Compile-time dependency** | Data types, imports, inheritance, method calls, or libraries. | `QuoteService` uses type `JdbcProductCatalog`. |
| **Runtime dependency** | Actual objects, connections, configuration, or endpoints used during execution. | At runtime, `QuoteService` calls a JDBC adapter. |
| **Data dependency** | Schema, format, table layout, or message structure. | Multiple modules query the same table directly and know individual column names. |
| **Ordering/temporal dependency** | One operation requires another operation to have run beforehand. | `publish()` must run after `initialize()`. |
| **Operational dependency** | Deployment, resources, or liveness requirements of another service. | An API requires a live database or broker. |

**Coupling** describes how tightly units are bound to one another. Coupling is tighter when unit A must understand many internal details of B, when interfaces churn constantly, or when changing B forces A to change too. Coupling is typically looser when A knows only a small, stable contract and does not need to know how B implements it.

**Cohesion** describes how well responsibilities **inside the same unit** serve a related purpose. A class handling only quoting rules usually has higher cohesion than a class that calculates prices, sends emails, writes audit logs, uploads images, and manages login sessions.

The two concepts complement each other:

- **High cohesion:** tasks belonging to the same responsibility are grouped sensibly.
- **Controlled coupling:** boundaries between responsibilities have right-sized interfaces with few implicit assumptions.

Do not treat "fewer dependencies is always better" as an absolute rule. Software must combine units to accomplish work. The goal is **necessary, meaningful, and manageable dependencies**.

## 2. What Does Dependency Direction Indicate?

In the diagrams below, an arrow **A → B** means **A's code depends on the contract or types provided by B**. This is source-code dependency direction unless a diagram explicitly states it shows runtime call flow.

A structure tied to technical details might look like this:

```mermaid
flowchart LR
    API["HTTP Controller"] --> APP["QuoteService"]
    APP --> JDBC["JdbcProductCatalog"]
    JDBC --> DB[("SQL database")]
```

Here `QuoteService` knows the JDBC class name directly. If you switch to reading prices from another API or want to run unit tests without a DB connection, the author may have to edit business code.

Another way to organize it is to make business logic depend on a **contract**, while technical adapters depend on that contract:

```mermaid
flowchart LR
    API["HTTP Controller"] --> APP["QuoteService"]
    APP --> PORT["ProductCatalog interface"]
    APP --> DOMAIN["Product / Quote"]
    JDBC["JdbcProductCatalog"] --> PORT
    JDBC --> DOMAIN
    JDBC --> DB[("SQL database")]
    BOOT["Application wiring"] --> APP
    BOOT --> JDBC
```

In this structure:

- `QuoteService` knows **it needs to look up products by SKU**, without knowing JDBC, SQL, or HTTP.
- `JdbcProductCatalog` implements `ProductCatalog`, so the technical adapter itself depends on the application contract.
- The application startup point (*composition root*) is permitted to know both the service and concrete adapters to wire them together.
- At runtime, calls still flow from `QuoteService` to the `JdbcProductCatalog` object through the interface. **Runtime call direction does not equal source-code dependency direction.**

Using an abstract class instead of an interface can also express a contract; what matters is that **external details do not force business policy to change every time storage technology changes**.

## 3. Java Example: From Depending on a Concrete Class to Depending on a Contract

Suppose a system needs to generate price quotes by SKU, quantity, and unit price expressed in the smallest currency unit. Illustrative rules: quantity must be positive, unit price non-negative; result equals quantity times unit price. To focus on dependency structure, the example omits taxes, discounts, and other currency rules.

### 3.1. Implementation Coupled to JDBC

```java
// Here JdbcProductCatalog is a concrete adapter class.
final class QuoteService {
    private final JdbcProductCatalog catalog;

    QuoteService(javax.sql.DataSource dataSource) {
        this.catalog = new JdbcProductCatalog(dataSource);
    }

    long totalCents(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        Product product = catalog.findBySku(sku).orElseThrow();
        return Math.multiplyExact(product.unitPriceCents(), quantity);
    }
}
```

This is a structural illustration: `Product` and `JdbcProductCatalog` are assumed to exist. The problem is not JDBC itself. The problem is that `QuoteService` directly instantiates the JDBC object and knows `DataSource`, coupling pricing logic to storage details.

Common consequences:

- Unit tests must prepare a `DataSource` or alter the structure to pass in a fake product source.
- Switching from JDBC to another data source touches application code.
- The business class constructor expresses a technical configuration need instead of the business need "a product provider."

### 3.2. Defining Data and a Small, Clear Contract

**`Product.java` — domain data model:**

```java
package example.domain;

public record Product(String sku, long unitPriceCents) {
    public Product {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU is required");
        }
        if (unitPriceCents < 0) {
            throw new IllegalArgumentException(
                    "Unit price must be non-negative");
        }
    }
}
```

**`ProductCatalog.java` — contract needed by the application:**

```java
package example.application;

import example.domain.Product;
import java.util.Optional;

public interface ProductCatalog {
    Optional<Product> findBySku(String sku);
}
```

This contract describes **the capability the application needs**, without putting JDBC, SQL table names, or HTTP addresses into the signature. It also clarifies a normal case: a SKU may not exist (returning `Optional.empty()`).

**`Quote.java` and `QuoteService.java` — application policy:**

```java
package example.application;

public record Quote(String sku, int quantity, long totalCents) {}
```

```java
package example.application;

import example.domain.Product;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class QuoteService {
    private final ProductCatalog catalog;

    public QuoteService(ProductCatalog catalog) {
        this.catalog = Objects.requireNonNull(catalog, "catalog");
    }

    public Quote quote(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        Product product = catalog.findBySku(sku)
                .orElseThrow(() ->
                        new NoSuchElementException("Unknown SKU: " + sku));
        long total = Math.multiplyExact(
                product.unitPriceCents(), quantity);

        return new Quote(product.sku(), quantity, total);
    }
}
```

`QuoteService` now depends on `ProductCatalog` and domain data. The constructor signature expresses the exact need: "to compute a quote, I need a product lookup source." When choosing storage, the application simply passes an implementation fulfilling the contract.

### 3.3. Alternative Adapter in Development or Testing

**`InMemoryProductCatalog.java` — in-memory adapter:**

```java
package example.infrastructure;

import example.application.ProductCatalog;
import example.domain.Product;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public final class InMemoryProductCatalog implements ProductCatalog {
    private final Map<String, Product> products;

    public InMemoryProductCatalog(Map<String, Product> products) {
        this.products = Map.copyOf(Objects.requireNonNull(products));
    }

    @Override
    public Optional<Product> findBySku(String sku) {
        return Optional.ofNullable(products.get(sku));
    }
}
```

**Object wiring point (`Application` or startup configuration):**

```java
import example.application.ProductCatalog;
import example.application.QuoteService;
import example.domain.Product;
import example.infrastructure.InMemoryProductCatalog;
import java.util.Map;

ProductCatalog catalog = new InMemoryProductCatalog(
        Map.of("SKU-42", new Product("SKU-42", 2_500L)));
QuoteService service = new QuoteService(catalog);

System.out.println(service.quote("SKU-42", 3).totalCents()); // 7500
```

The wiring snippet above shows statements placed inside an initialization method or `main`; by itself it is not a complete Java file. Replacing `InMemoryProductCatalog` with `JdbcProductCatalog` only requires the wiring point to know the new implementation, provided the new adapter honors the `ProductCatalog` contract.

**Limitation to remember:** introducing an interface does not guarantee everything becomes easy to change. If the interface keeps getting edited to serve JDBC-specific quirks, or returns `ResultSet` directly, application code remains tightly bound to the DB despite the interface.

## 4. Dependency Inversion vs. Dependency Injection

Two terms that are easily confused:

| Concept | Question It Addresses | In the Example |
| --- | --- | --- |
| **Dependency Inversion Principle (DIP)** | How can policy depend on abstractions rather than technical details? | `QuoteService` depends on `ProductCatalog`; the JDBC adapter implements this interface. |
| **Dependency Injection (DI)** | How are required objects supplied to a class? | Constructor `QuoteService(ProductCatalog catalog)` receives an implementation from outside. |
| **Composition root** | Who decides how concrete implementations are wired together? | `Application` or startup config creates the adapter and passes it into the service. |

You can use constructor injection **without inverting dependencies**: passing `JdbcProductCatalog` directly into the constructor still makes the application know the concrete JDBC type. Conversely, you can organize dependency inversion with factories or other initialization mechanisms without needing a DI container. Spring is a tool for wiring objects; **the design principle does not depend on using Spring**.

### Not Every Abstraction Is Useful

An interface with only one implementation can still be valuable when it describes a **clear change boundary** or facilitates behavioral testing. Yet creating `IOrder`, `IOrderImpl`, and `OrderFactory` for a simple data class can merely add more places to read without significantly reducing coupling.

Ask before introducing an abstraction:

- Is there a **stable contract** that different implementations can satisfy?
- Does this boundary have failure modes, protocols, state, or a rate of change distinct from the business logic?
- Can the interface be written in **the consumer's language**, rather than mirroring the provider's entire API?
- Does adding an indirection layer help comprehension and testing more than the cost of tracing one extra call step?

If all answers are no, depending directly on a small, stable class with a clear purpose is sometimes better.

## 5. Recognizing Tight Coupling

Coupling cannot be evaluated solely by counting `import` lines. What to look at is **how many details a small change in B forces A to know or edit**.

### 5.1. Direct Dependency on Execution Details

For instance, `ReportService` calls a PDF library directly, constructs file paths itself, and instantiates an HTTP client. When the library or protocol changes, reporting business logic gets dragged along. If this is a meaningful extension point, place an interface such as `ReportExporter` or an adapter at the outer layer.

### 5.2. Sharing Overly Broad Data Structures

```java
void calculateShipping(CustomerEntity customer, OrderEntity order) {
    // Only uses customer.getRegion() and order.getTotalWeight().
}
```

The function must know both entire entities even though it only uses region and total weight. When entities change, the function can suffer indirect effects from ORM, lazy loading, schema, or object lifecycle. With a clear boundary, passing just the needed data can reduce coupling:

```java
Money calculateShipping(Region region, Weight totalWeight) {
    // Calculates fee from exactly the required data.
}
```

`Money`, `Region`, and `Weight` are domain value types assumed to be declared in the example. Not every function has to take primitives: using meaningful value objects with clear invariants is often more readable than a long parameter list.

### 5.3. Call-Order Dependency

```java
client.initialize(config);
client.authenticate();
client.send(message);
```

If `send()` is only valid after the first two calls, users must remember an implicit protocol. You can use a constructor/factory returning a ready-to-use object or an API that makes state explicit. This reduces **temporal coupling**, though care is needed for resources with complex lifecycles: closing connections, refreshing tokens, retries.

### 5.4. Global State and Shared Data

```java
GlobalSettings.currentCurrency = "VND";
invoiceService.calculate(invoice);
```

Calculation results depend on a global variable mutated elsewhere. Two tests running in parallel or two requests with different currencies can interfere with each other. Passing required configuration via parameters/constructors or using immutable context makes dependencies explicit.

### 5.5. Implicit Dependencies via Data and Events

Two modules that do not import each other yet both update the `orders` table can still be tightly coupled via schema, locking rules, and atomicity. Two services communicating via events can also depend on field names, event semantics, processing order, and duplicate delivery handling.

**Having no direct imports does not mean being independent.** When evaluating architecture, examine data interfaces, message contracts, and operational dependencies as well.

## 6. Dependency Cycles and Module Boundaries

Suppose:

```text
orders → billing → notifications → orders
```

If these are source-code dependencies among three modules, they form a **cycle**. When you want to compile or release one module independently, you may have to pull in the others. A change on one side easily ripples around and blurs responsibility boundaries.

```mermaid
flowchart LR
    O["orders"] --> B["billing"]
    B --> N["notifications"]
    N --> O
```

Do not "fix" a cycle just by renaming packages. Identify **why** each module calls the next.

For example, if `notifications` depends on `orders` solely to look up notification template data, you can:

1. Define a small event contract `OrderPaid` published by the emitter and consumed by the receiver.
2. Have `orders` or `billing` emit the event under an appropriate contract.
3. Let `notifications` consume the event and format content itself, instead of calling back into `orders`'s entire internal API.

Another option is moving a shared, stable rule into a `shared-domain` module if it truly is a **shared concept**. Do not turn `shared` into a dumping ground just to make the graph look acyclic.

**Important:** switching to events can remove compile-time dependencies, yet introduces **dependencies on message contracts and processing latency**. If a synchronous result or atomic transaction is needed, an event architecture may not fit. Always evaluate both source-code coupling and operational coupling.

### Dependency Direction Across Layers

A structure that is often manageable:

```text
api/controller ───────────> application/use-case ───────> domain
                                     │
                                     └──> ports/contracts
infrastructure/adapter ───────────────────> ports/contracts
bootstrap/composition-root ─────> application and infrastructure
```

This is **one way** to organize dependencies, not a mandatory law for every application. A small application may not need all the layers in the diagram. Yet as a project grows, consistent dependency direction keeps **long-lived policies** separate from **fast-changing details**.

## 7. How to Measure Coupling Meaningfully

Measurements help spot areas to inspect, yet there is no "maximum imports" threshold that guarantees good design.

| Signal / Indicator | What Does It Suggest? | What to Check Further |
| --- | --- | --- |
| A class depends on many different services and DTOs. | The class may shoulder too many responsibilities. | Do the dependencies together serve one clear use case? |
| Changing one package forces dozens of packages to recompile/edit. | High change propagation. | Do changes actually go through public APIs? |
| Cycle between packages/modules. | Responsibility boundaries or dependency direction has issues. | Should a contract be extracted or a responsibility moved? |
| Unit tests for pure logic require DB, HTTP, or broker. | Business logic may be tightly coupled to infrastructure. | Is there a small enough contract boundary to substitute? |
| An interface has many unrelated methods. | Consumers are forced to depend on an overly wide interface. | Can the interface be split by actual consumer needs? |
| Every change requires editing a giant DI config file. | Wiring component is becoming complex. | Can modules and configuration points be scoped? |

Two counts sometimes encountered in package analysis:

- **Ca** (*afferent coupling*): number of external units depending on the unit under analysis.
- **Ce** (*efferent coupling*): number of external units that the unit under analysis depends on.

A commonly referenced structural metric is:

```text
I = Ce / (Ca + Ce)     if Ca + Ce > 0
```

This metric is often called *instability* in package metrics: values near 1 indicate many outgoing dependencies relative to incoming ones; values near 0 indicate many other units depend on that package. **"Stability" here refers to resistance to change within the dependency graph; it does not prove a package has fewer bugs, changes less often, or has higher quality.** When `Ca + Ce = 0`, the expression is undefined; do not automatically treat the result as 0.

Counts also depend on how "unit" is defined (class, package, or module) and how tools count edges. Do not game metrics by creating empty interfaces or arbitrarily splitting packages. Use indicators to ask questions, then read the code and inspect real change history.

### Using Change History

If editing pricing policy frequently requires editing JDBC classes, controllers, and web config, that signals responsibilities are too tightly linked. If changing the database only modifies the adapter and wiring while quoting tests remain unchanged, the boundary is working. Tracking *change coupling* (files that frequently change together) can supplement static import graphs.

## 8. Tests as Evidence of Dependency Direction

An easily testable architecture usually lets you verify business rules using **small substitutes** rather than running full infrastructure. JUnit 5 example for `QuoteService` from section 3:

```java
package example.application;

import example.domain.Product;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class QuoteServiceTest {

    @Test
    void calculatesQuoteWithoutDatabase() {
        ProductCatalog catalog = sku ->
                Optional.of(new Product("SKU-42", 2_500L));
        QuoteService service = new QuoteService(catalog);

        Quote quote = service.quote("SKU-42", 3);

        assertEquals("SKU-42", quote.sku());
        assertEquals(3, quote.quantity());
        assertEquals(7_500L, quote.totalCents());
    }

    @Test
    void rejectsInvalidQuantityBeforeLookingUpProduct() {
        AtomicInteger catalogCalls = new AtomicInteger();
        ProductCatalog catalog = sku -> {
            catalogCalls.incrementAndGet();
            return Optional.of(new Product(sku, 1_000L));
        };
        QuoteService service = new QuoteService(catalog);

        assertThrows(IllegalArgumentException.class,
                () -> service.quote("SKU-42", 0));
        assertEquals(0, catalogCalls.get());
    }

    @Test
    void rejectsUnknownProduct() {
        ProductCatalog catalog = sku -> Optional.empty();
        QuoteService service = new QuoteService(catalog);

        assertThrows(java.util.NoSuchElementException.class,
                () -> service.quote("MISSING", 2));
    }
}
```

These tests do not need a DB because the product-reading contract is supplied via `ProductCatalog`. However, they **do not test whether the JDBC adapter queries accurately** or whether DB data matches the schema. Adapters need appropriate integration tests; separating boundaries gives both test types clear purposes.

Beyond unit tests, dependency direction can be checked via:

- **Build/module rules:** the application module declares no dependency on the infrastructure module.
- **Architecture tests:** for example, a rule that "classes in `domain` do not import `infrastructure`."
- **Change review:** does editing an adapter alter the application contract?
- **Cycle checks:** using dependency graph analysis tools at the package/module level.

These rules should reflect the project's real architecture; do not ban every external dependency just to make diagrams look tidy.

## 9. Trade-offs to Weigh

**Where should interfaces live?** If an interface represents a use case's need, placing it near the consumer often makes dependency direction clearer. If multiple modules share a stable, meaningful contract, it can be extracted into a shared-contracts module. Avoid forcing the domain to import an SDK just to satisfy an interface residing in infrastructure.

**Are more modules always better?** No. Too many modules can increase build complexity, dependency configuration, versioning, and change coordination. Start with boundaries backed by clear business or technical reasons; only split into independent build modules when there is observable benefit.

**An interface for every class?** No. Interfaces help when you need stable contracts, swappable implementations, or boundary testing. For immutable value types, pure calculations, and small classes that do not need substitution, direct dependencies are usually clearer.

**Do events always reduce coupling?** Events can reduce direct calls and enable asynchronous processing, yet add schema contracts, ordering, retries, duplicates, and eventual consistency. Evaluate business requirements before choosing them.

**Does Dependency Injection always require a framework?** No. Constructor injection and a simple initialization point suffice for small applications. A framework can help manage many objects, yet it cannot fix a wrong source-code dependency direction.

**Can reducing coupling make code harder to read?** Yes, if classes simply forward calls through layers of meaningless abstractions. A good balance is when readers look at an interface and grasp the business need, and tracing from use case to implementation does not pass through unnecessary hops.

## 10. Safe Process for Improving Structure

1. **Map current dependencies.** For a specific feature, note which class imports, instantiates, and calls which; include DB/message dependencies if relevant.
2. **Pinpoint evidence-backed pain points.** For example, pricing logic must be edited whenever switching data sources, or unit tests cannot run without a DB.
3. **Define the minimal contract the consumer needs.** For quoting, only `findBySku` is needed; no need to expose the entire JDBC query API.
4. **Place the contract at a sensible boundary.** Have the use case depend on the contract type and let the adapter implement it.
5. **Wire objects at the startup point.** Keep `new Jdbc...` and SDK configurations out of business classes.
6. **Protect behavior with tests.** Unit test business contracts with fakes; integration test adapters; test end-to-end flows across components.
7. **Migrate callers incrementally and remove the old path.** Verify no direct imports of infrastructure details or leftover cycles remain.
8. **Evaluate results by practical modifiability.** Try swapping an implementation or adding a small feature: did edit points decrease, and is the code still readable?

Do not refactor the entire system when there is only one localized problem. Start at a boundary where changes repeat often or cause bugs, then expand based on evidence.

## 11. Self-Check Questions

**Question 1.** `QuoteService` only reads product prices, yet its constructor requires `DataSource` and creates `JdbcProductCatalog` itself. What does this say about coupling?

*Hint:* The class containing quoting logic depends directly on storage technology. It can instead accept a small contract like `ProductCatalog`, with the JDBC adapter wired from outside.

**Question 2.** `QuoteService` accepts `JdbcProductCatalog` via constructor instead of calling `new` itself. Is that already Dependency Inversion?

*Hint:* That is a form of Dependency Injection, yet the application still references the concrete JDBC type. To invert dependencies, the application needs to depend on an abstraction owned or used by the business boundary.

**Question 3.** `orders` depends on `billing`, `billing` depends on `notifications`, and `notifications` depends on `orders`. Why is this a sign to investigate?

*Hint:* The graph forms a cycle, making responsibilities and change boundaries hard to separate. Examine the business relationships and consider extracting a shared contract, inverting a dependency, or changing the communication mechanism where appropriate.

**Question 4.** Two modules do not import each other, yet both update the `orders` table directly. Are they independent?

*Hint:* Not necessarily. They remain coupled to the schema, update rules, and shared state. Examine data ownership boundaries and consistency.

**Question 5.** A class depends on three small, stable, immutable value classes. Should three interfaces be created just to reduce dependency count?

*Hint:* Usually unnecessary. A few meaningful dependencies are normal; interfaces are only useful when clarifying contracts or guarding real change boundaries.

**Question 6.** Why is unit testing `QuoteService` with a fake `ProductCatalog` insufficient to conclude the system reads SQL data accurately?

*Hint:* The fake verifies use-case logic and contract consumption. Mapping errors, SQL queries, transactions, or schema mismatches belong to the adapter and require separate integration tests.

## Key Takeaways

- **Coupling** is about the degree of binding **between** units; **cohesion** is about unity of responsibility **within** a unit.
- **Source-code dependency direction** must be distinguished from **runtime call direction**. Code can call a technical adapter at runtime while still depending on a stable interface at compile time.
- **Dependency Inversion** is a principle about dependency direction; **Dependency Injection** is a way of supplying objects. The two concepts are related, not synonymous.
- **Dependency cycles, shared state, and data contracts** can tightly couple modules even when import counts are small.
- **Intentional direct dependencies** are sometimes better than redundant abstractions. Evaluate by change propagation, contract clarity, and testability rather than just counting classes.

**Review question to apply:** "If I change a technical detail or a rule in this unit, which other units are forced to know or change with it? Do the current dependency arrows accurately reflect their responsibilities?"
