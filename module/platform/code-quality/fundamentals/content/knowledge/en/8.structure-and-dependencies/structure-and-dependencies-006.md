# Dependency Cycles and Their Impact on Testing and Change

One Java class calling another is normal. Problems emerge when components **depend on each other in a circle**: A needs B, B needs C, and C needs A. When that happens, a seemingly local change can force multiple parts to be understood, tested, or deployed together; object creation, module separation, and error handling can also become difficult.

This lesson belongs to the **Structure and Dependencies** chapter of **CODE_QUALITY_FUNDAMENTALS**, aimed at understanding properties that make source code **reliable, understandable, and easy to change**. We will learn how to spot dependency cycles, evaluate their practical impact, and choose verifiable ways to untangle them.

## 1. What Is a Dependency?

A **dependency** is a relationship in which one component relies on another component to compile, execute, or fulfill a responsibility. In Java code, dependencies can appear through using data types, calling methods, inheritance, instantiating objects, declaring parameters, or configuring component wiring.

Example:

~~~java
interface ProductRepository {
    Product findBySku(String sku);
}

final class ProductService {
    private final ProductRepository repository;

    ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    Product load(String sku) {
        return repository.findBySku(sku);
    }
}
~~~

Here, `ProductService` depends on the **contract** `ProductRepository`. That relationship itself is not bad: the service needs a data source to do its job. What to observe is **which direction dependencies point**, **whether contracts are stable**, and **when one part changes, how many parts are affected**.

For representation, adopt the convention that an arrow **A → B** means "A depends on B." When drawing a diagram, state clearly whether it depicts source-code dependencies, object construction dependencies, inter-module references, or runtime calls. Those graphs can differ.

## 2. What Is a Dependency Cycle?

A **dependency cycle** exists when there is a directed path along arrows starting from one component and returning to that same component through one or more dependency relationships.

Example:

~~~mermaid
flowchart LR
    A[OrderService] --> B[PaymentService]
    B --> C[CustomerService]
    C --> A
~~~

In this graph:

- `OrderService` needs `PaymentService`.
- `PaymentService` needs `CustomerService`.
- `CustomerService` in turn needs `OrderService`.

The three components cannot be understood completely independently under the observed relationships. A change to `OrderService`'s contract can affect `CustomerService`; from there the chain of impact can circle back to `OrderService` itself.

Distinguish carefully:

| Situation | Is It a Dependency Cycle? | Notes |
| --- | --- | --- |
| A → B → C | No | Directed graph with no path back to A |
| A → B → A | Yes | Direct cycle between two components |
| A → B → C → A | Yes | Indirect cycle |
| A → B, C → B | No | Multiple consumers using B does not create a cycle |
| A method calling itself recursively | Inconclusive | Call-flow recursion does not automatically mean a component dependency cycle |
| Two services making mutual HTTP calls | Possibly a runtime cycle | Does not necessarily create a compile-time dependency cycle if using external contracts |

In a directed graph, a **strongly connected component (SCC)** consists of nodes reachable from one another via directed paths. Any SCC with two or more nodes definitely contains a cycle; a single-node SCC is a cycle only if it has a self-edge. This forms the basis of many cycle-detection tools.

## 3. At Which Levels Do Cycles Appear?

### 3.1. Class Level

Two classes directly hold references to each other or invoke each other's methods:

~~~java
final class OrderService {
    private final PaymentService paymentService;

    OrderService(PaymentService paymentService) {
        this.paymentService = paymentService;
    }

    // ...
}

final class PaymentService {
    private final OrderService orderService;

    PaymentService(OrderService orderService) {
        this.orderService = orderService;
    }

    // ...
}
~~~

The relationship is `OrderService → PaymentService → OrderService`. If both require each other via constructor, directly instantiating both gets stuck on construction order. Some dependency injection containers also reject constructor cycles; lazy references or setters may bypass construction errors yet **do not resolve the underlying design constraint**.

However, merely seeing two classes reference each other does not prove infinite recursion occurs. A **dependency cycle** and **infinite runtime recursion** are two distinct issues.

### 3.2. Package Level

Example:

~~~text
com.example.order      → com.example.payment
com.example.payment    → com.example.customer
com.example.customer   → com.example.order
~~~

In Java, classes across these packages importing each other's types can form package cycles that the compiler still accepts depending on source layout and build setup. Package cycles can blur responsibility boundaries: which classes are core domain logic, which are orchestrators, and which are contracts?

A refactor that breaks a cycle between **classes** may still fail to break the cycle between **packages** if other classes continue cross-importing.

### 3.3. Module and Build Level

For modules or subprojects with build relationships, a cycle like `module-a → module-b → module-a` can make determining compilation, packaging, or release order impossible. Build tools or the Java module system enforce rules preventing circular dependencies across module boundaries.

Therefore, inspect the **actual module graph**. Circular dependencies among packages within the same module might not trigger an immediate build failure, yet still affect architecture and testing. Conversely, having no build cycle **does not prove** there are no runtime interaction cycles.

### 3.4. Service and Workflow Level

Service A may send a request to B, B sends one to C, and C calls back to A to complete the same transaction. This is a cycle in the **interaction graph**. It can increase latency, cause cascading failures, complicate deadlines, or trigger call loops under certain conditions.

Do not conflate this runtime graph with Java import cycles: a system with zero circular imports can still exhibit circular HTTP or event calls. Remedies typically involve workflow design, business ownership, idempotency, and state management alongside code structure.

## 4. Why Do Cycles Make Code Hard to Understand?

Consider an acyclic dependency graph:

~~~mermaid
flowchart LR
    A[PriceQuoteService] --> B[CatalogReader]
    A --> C[DiscountPolicy]
    B --> D[Product]
    C --> D
~~~

A reader can start at `PriceQuoteService`, understand the roles of `CatalogReader` and `DiscountPolicy`, and follow down to `Product`. Lower components do not need to know that the upper orchestration service exists.

When dependencies are circular, understanding A forces inspecting B, then C, then returning to A. Conceptual boundaries blur because each component both uses and is used within the same cluster:

- **Higher mental load:** understanding A's behavior may require understanding part of B's state and decisions.
- **Unclear reasons to change:** a rule belonging to A may be partially implemented in B.
- **Hard-to-spot side effects:** B may call back into A, mutating state while A is still executing.
- **Unstable contracts:** changing one interface immediately impacts a component that ought to sit on the other side of the boundary.

A cycle is a **signal to investigate**, not proof that all code inside the cycle is wrong. Two objects in a bidirectional data structure may legitimately reference each other. What must be evaluated is whether that boundary forces maintainers to understand and modify too many responsibilities at once.

## 5. Impact on Testing

### 5.1. Hard to Instantiate Objects in Unit Tests

With `OrderService(PaymentService)` and `PaymentService(OrderService)`, tests cannot fully construct both simply by calling constructors sequentially without breaking the cycle or deferring linkage.

Test authors easily end up using DI containers, complex factories, multi-layer mocks, or setters just to instantiate an object to verify one simple rule. **Rising test setup cost** signals that responsibility boundaries may be weak.

### 5.2. Mocks Can Mask Real Dependencies

Mocking one participant in a cycle lets tests run, yet does not guarantee real bidirectional interactions hold in production. For instance, a test only checks that `PaymentService` calls `OrderService.markPaid()`, while the real flow also depends on transactions, retries, and network failures.

Mocks fit isolating a responsibility, yet verifying a **cross-component workflow** still requires appropriate integration or contract tests. Do not use a large mock count by itself as proof of good or bad design; examine **what the test is forced to know**.

### 5.3. Hard to Scope Regressions

When A, B, and C lie inside an SCC, editing A may require checking reverse effects from C and B. Test suites tend to need broader runs to stay confident that changes did not break another flow.

Risk rises when participants share mutable state or call back into one another. A standalone test of A may pass while the interaction chain A → B → C → A still fails in integration.

### 5.4. Common Symptoms

| Symptom in Tests | Possible Underlying Issue | Question to Ask |
| --- | --- | --- |
| Need multiple unrelated services for a pure calculation | Rules mixed with orchestration or circular dependencies | Can the rule be separated from I/O and orchestration? |
| Bean/container initialization test reports circular reference | Cycle in object dependency graph | Which direction should constructors and contracts point? |
| Mocked A, yet testing B still requires configuring A | B knows too much about the part being isolated | Can plain data or a narrower contract be passed instead? |
| Unit tests pass alone, integration tests fail | Cross-boundary interactions are unprotected | Which flow needs contract/integration tests? |
| Editing one class breaks tests in multiple packages | Broadly propagated dependencies | Is a shared contract changing too often? |

**Not every hard test is caused by a cycle.** External resources, static state, time, concurrency, and oversized interfaces can also impede testing. Trace actual dependency paths before choosing a refactor.

## 6. Impact on Change and Release

### 6.1. Wider Change Propagation When Modifying Contracts

If A, B, and C sit inside a circular dependency group, changing a data type or method signature in A can force edits in B; editing B forces edits in C and circles back to A. Thus, even when a new requirement belongs to one feature, review and testing scope can expand.

This reduces **local modifiability**, an essential aspect of long-term code quality.

### 6.2. Reduced Module Independence

When packages or modules constantly cross-import, it becomes hard to extract a shared library, move code to its own module, or hand maintenance to another team independently. Ownership boundaries fail to align with dependency boundaries.

At runtime, call cycles between services can also complicate independent deployment: changing contracts in A and B requires coordinating versions or compatibility mechanisms.

### 6.3. Initialization and Operational Risks

Constructor cycles can break bean creation. Cycles in static initialization or callbacks can yield unpredictable behavior if objects are used before initialization completes. In distributed systems, synchronous cycles can cause timeouts and errors to cascade.

These hazards **do not automatically happen in every cycle**. Inspect the specific dependency type: simple type imports behave differently from synchronous calls, shared state, or callbacks.

## 7. Running Java Example: Product Pricing and Discount Policy

Suppose an application needs to return the **display price** of a product. When the customer is VIP and the product qualifies, the policy gives a **10% discount**, rounded down to integer VND. We examine only reading data and calculating price; ordering or charging is another flow.

### 7.1. Design with a Dependency Cycle

An initial design might look like this (abbreviated code illustrating relationships; data store access is omitted):

~~~java
final class CatalogService {
    private final DiscountService discounts;

    CatalogService(DiscountService discounts) {
        this.discounts = discounts;
    }

    long displayPriceVnd(String sku, boolean vip) {
        return discounts.priceFor(sku, vip);
    }

    Product findBySku(String sku) {
        // Read product data from storage source.
        throw new UnsupportedOperationException("Illustration only");
    }
}

final class DiscountService {
    private final CatalogService catalog;

    DiscountService(CatalogService catalog) {
        this.catalog = catalog;
    }

    long priceFor(String sku, boolean vip) {
        Product product = catalog.findBySku(sku);
        long price = product.priceVnd();
        return vip && product.eligibleForVipDiscount()
                ? price - price / 10
                : price;
    }
}
~~~

The graph is:

~~~mermaid
flowchart LR
    A[CatalogService] --> B[DiscountService]
    B --> A
~~~

The issue lies in **responsibility direction**:

- `CatalogService` needs `DiscountService` to display prices.
- `DiscountService` knows the entire `CatalogService` just to read product data.
- Both constructors demand instances of each other, making straightforward sequential constructor instantiation impossible.
- Unit testing the discount policy becomes coupled to how `CatalogService` is initialized.

The snippet does not necessarily cause infinite recursion: `displayPriceVnd` calls `priceFor`, then `priceFor` calls `findBySku` and can terminate. The **design reference cycle** exists even when this call flow is finite.

### 7.2. Clarifying Dependency Direction

We separate three responsibilities:

1. **Reading product data:** `ProductReader` contract, needing no knowledge of discount policies.
2. **Calculating price:** `DiscountPolicy`, a calculation function operating on `Product` data.
3. **Orchestration:** `PriceQuoteService` fetches the product and invokes the policy.

New graph:

~~~mermaid
flowchart LR
    Q[PriceQuoteService] --> R[ProductReader]
    Q --> D[DiscountPolicy]
    R --> P[Product]
    D --> P
~~~

There is no longer a dependency path circling back to `PriceQuoteService`. Each part has a clear purpose and can be tested according to its responsibility.

### 7.3. Java Version After Splitting

Example using Java 17+ for `record` declarations:

~~~java
import java.util.Objects;

record Product(String sku, long priceVnd,
               boolean eligibleForVipDiscount) {}

interface ProductReader {
    Product findBySku(String sku);
}

final class DiscountPolicy {
    long finalPriceVnd(Product product, boolean vip) {
        Objects.requireNonNull(product, "product");

        long price = product.priceVnd();
        if (price < 0) {
            throw new IllegalArgumentException(
                    "priceVnd must not be negative");
        }

        if (vip && product.eligibleForVipDiscount()) {
            // Example rule: 10% off, rounded down to integer VND.
            return price - price / 10;
        }
        return price;
    }
}

final class PriceQuoteService {
    private final ProductReader products;
    private final DiscountPolicy discounts;

    PriceQuoteService(ProductReader products,
                      DiscountPolicy discounts) {
        this.products = Objects.requireNonNull(products, "products");
        this.discounts = Objects.requireNonNull(discounts, "discounts");
    }

    long quoteVnd(String sku, boolean vip) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is required");
        }

        Product product = products.findBySku(sku);
        if (product == null) {
            throw new IllegalArgumentException("Unknown sku: " + sku);
        }

        return discounts.finalPriceVnd(product, vip);
    }
}
~~~

In this example, `DiscountPolicy` does not call back to `PriceQuoteService` or `ProductReader`. The policy knows only its input data. When switching data sources or adding caching, the discount calculation policy needs no knowledge of those details.

The `ProductReader` contract does not make the architecture right automatically. It helps because the data consumer depends on the **capability to read products**, while the repository implementation simply fulfills the contract. Merely extracting `CatalogService` into an overly broad interface in the same layer while keeping a package cycle leaves the cycle intact.

### 7.4. Testing When Boundaries Are Clear

The policy can be tested independently of any database:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class DiscountPolicyTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Test
    void discountsEligibleVip() {
        Product product = new Product("P-01", 100_000L, true);
        assertEquals(90_000L, policy.finalPriceVnd(product, true));
    }

    @Test
    void keepsPriceForNonVip() {
        Product product = new Product("P-01", 100_000L, true);
        assertEquals(100_000L, policy.finalPriceVnd(product, false));
    }

    @Test
    void rejectsNegativePrice() {
        Product product = new Product("P-01", -1L, true);
        assertThrows(IllegalArgumentException.class,
                () -> policy.finalPriceVnd(product, true));
    }
}
~~~

For `PriceQuoteService`, a small stub verifies the orchestration path:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class PriceQuoteServiceTest {
    @Test
    void obtainsProductAndAppliesPolicy() {
        ProductReader reader = sku -> {
            if (!"P-01".equals(sku)) {
                return null;
            }
            return new Product("P-01", 200_000L, true);
        };

        PriceQuoteService service =
                new PriceQuoteService(reader, new DiscountPolicy());

        assertEquals(180_000L, service.quoteVnd("P-01", true));
        assertEquals(200_000L, service.quoteVnd("P-01", false));
    }
}
~~~

Concrete benefits:

- **Lower test setup:** no need to construct two circularly referencing services.
- **Focused tests:** discount rules are tested without network, database, or DI container.
- **Easier data-source swap:** swap `ProductReader` implementations without changing discount logic.
- **Clearer review:** orchestration, data reading, and calculation have separate contracts.

Still, these unit tests only verify simulated logic. The real system still needs integration tests for product reading, data-contract tests, and business-verified rounding/pricing rules. **Breaking a cycle does not by itself prove the system is correct.**

## 8. Techniques for Breaking Cycles

### 8.1. Move Orchestration to a Separate Component

When A and B call each other to complete a workflow, sometimes a dedicated **coordinator** or application service should call both A and B. Instead of A → B → A, we get Coordinator → A and Coordinator → B.

This fits when A and B own independent business responsibilities while their combination sequence belongs to the use-case flow.

**Trade-off:** a coordinator can become oversized if it absorbs all business logic. Scope it to one use case or related workflow group.

### 8.2. Extract Shared Concepts into a Stable Component

If two packages cross-import merely to share one type or rule, consider placing the **clearly owned concept** into a shared module:

~~~text
Before:
orders → payments
payments → orders

After, if both genuinely share a contract:
orders   → contracts
payments → contracts
~~~

Do not create a `common` package for everything hard to classify. Sharing is valuable only when it represents a stable concept with a clear contract that does not depend back on its consumers.

### 8.3. Depend on an Interface at the Right Layer

**Dependency inversion** can reverse dependency direction: business logic depends on a required contract, while infrastructure implements that contract.

For example, `PriceQuoteService → ProductReader ← DatabaseProductReader`. Place the interface at the layer dictated by dependency policy. If A defines an interface inside package B and B still imports internal classes of A, the package cycle persists; adding an interface merely to rename something solves nothing.

### 8.4. Pass Data or Results Instead of Calling Back into the Full Service

In the pricing example, `DiscountPolicy` only needs `Product`, not all of `CatalogService`. Passing validated data objects breaks the cycle and narrows dependency scope.

Pay attention to **data ownership** and immutability. Passing a shared mutable object across layers can create state coupling even when the import graph looks clean.

### 8.5. Use Events When Asynchronous Decoupling Is Genuinely Needed

Some workflows do not require bidirectional synchronous calls. Component A can emit an event and B handles it later. This can reduce direct coupling yet introduces other concerns: duplicate handling, ordering, eventual consistency lag, retries, monitoring, and reconciliation.

**Do not introduce an event bus just to make a diagram acyclic.** If the business requires an immediate outcome or an atomic transaction, asynchronous splitting can make requirements harder to meet. Identify contracts and risks first.

### 8.6. Merge Back If Two Components Are Truly One Responsibility

Sometimes a cycle exists because a team split one cohesive concept into two overly small classes or packages. If A and B always change together and lack a sensible boundary for independent testing, **merging responsibilities** can be simpler than adding interfaces.

"More modules" does not always mean better architecture. The goal is boundaries reflecting real semantics and change needs.

## 9. Detecting and Evaluating Cycles in a Project

### 9.1. From Dependency Graphs

Code can be modeled as a directed graph:

- **Nodes:** classes, packages, modules, or services depending on evaluation level.
- **Edges:** A depends on B under the chosen definition.
- **Cycles:** directed paths returning to the starting node.
- **Strongly connected components:** regions of mutually dependent nodes; inspect internal responsibilities.

Before drawing conclusions, clarify **what the graph measures**. Static import dependencies, method calls, bean injection, runtime HTTP calls, test-only dependencies, and build dependencies have different scopes.

### 9.2. Tools and Possible Checks

In the Java ecosystem, you can use:

- **IDE:** inspect package/module diagrams, find usages, imports, and cycle-forming references.
- **`jdeps`:** analyze static dependencies from compiled bytecode/artifacts; helps inspect package/module relations, though it misses reflection, DI wiring, or network calls.
- **ArchUnit:** express architectural rules as tests—for instance requiring packages/slices to be cycle-free, depending on package layout and library version.
- **Build reports or dependency graphs:** check dependency direction across modules, separating production from test dependencies.
- **Tracing/runtime observability:** discover real call cycles among services, including asynchronous flows.

An illustrative ArchUnit rule showing intent (adjust patterns to match your packages and project config):

~~~java
import static com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices;

import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.lang.ArchRule;

final class ArchitectureRules {
    static void verifyNoPackageCycles() {
        JavaClasses classes = new ClassFileImporter()
                .importPackages("com.example");

        ArchRule rule = slices()
                .matching("com.example.(*)..")
                .should()
                .beFreeOfCycles();

        rule.check(classes);
    }
}
~~~

Here, `(*)` groups top-level packages beneath `com.example`; if your code is structured differently, choose a fitting pattern. Running `rule.check(classes)` in an architecture test or CI step catches newly introduced cycles at the chosen level.

**Limitation:** rules rely on loaded classes and the chosen pattern. Omitting modules or grouping classes into a single slice fails to reflect the whole system. Nor should tool alerts become an automatic verdict that every cycle needs immediate refactoring.

### 9.3. How to Prioritize Remediation

| Criterion | Question to Evaluate |
| --- | --- |
| Size of cyclic group | Is the cycle two small classes or dozens of business packages? |
| Rate of change | Are the components edited frequently and by multiple teams? |
| Impact of failure | Does the cycle sit on payment, authorization, or critical data paths? |
| Testing friction | Does it force container startup, multi-layer mocking, or overly broad integration tests? |
| Ease of decoupling | Is there an independent contract or responsibility to redirect dependencies? |
| Refactoring cost | Will changes affect public APIs, stored data, execution order, or compatibility? |

A small, stable, intentional cycle inside an object model may carry lower priority than a cycle spanning packages modified weekly. Document reasoning and review triggers rather than using raw cycle counts as an absolute metric.

## 10. Safe Cycle-Refactoring Workflow

**Step 1 — Lock down behavior to preserve.** Confirm requirements, input/output contracts, side effects, exceptions, and critical operation ordering. Write regression tests for main flows and error cases.

**Step 2 — Map the smallest cycle.** Identify which edges form the cycle and why each participant needs them. Distinguish data access, business calls, workflow orchestration, and object construction.

**Step 3 — Find misplaced responsibilities.** Ask "why does B need to know all of A?" and "does B actually need a value, a pure function, a narrow contract, or a different workflow orchestrator?"

**Step 4 — Pick the cycle-breaker with minimal behavior change.** Extract policy, pass data, add a coordinator, relocate a contract, or merge classes if appropriate. Avoid changing structure and business rules simultaneously unless strictly necessary.

**Step 5 — Verify at the right boundaries.** Run unit tests for pure responsibilities, integration/contract tests for real dependencies; verify object instantiation and side-effecting flows.

**Step 6 — Re-inspect the graph.** Confirm the cyclic edge vanished **at the target level**. If the cycle merely shifted into another package or module, the refactor missed its goal.

**Step 7 — Record the decision.** State the new boundaries, rationale, trade-offs, and checks to prevent regression. Consider adding an architecture test or import-direction convention.

A good change simultaneously **reduces bidirectional coupling**, preserves correct behavior, and clarifies future edits. Just "getting the container to boot" or "turning a tool check green" is not enough.

## 11. Common Misconceptions

**"Having a cycle guarantees infinite recursion."** False. Type reference cycles and non-terminating call loops are different phenomena; inspect the execution flow.

**"Simply adding an interface breaks any cycle."** False. If the interface lives in the wrong layer or packages still cross-reference, the architectural dependency cycle remains.

**"Using lazy injection eliminates system cycles."** No. It may defer object creation or allow instantiation, yet bidirectional coupling still warrants examination.

**"No build cycle means no problem."** Incorrect. Class/package cycles or runtime call cycles can exist even when build modules are acyclic.

**"A class with many dependencies must be in a cycle."** No. High outgoing edge count (*fan-out*) differs from having a path returning to the class itself.

**"Splitting one class into several reduces coupling."** Not necessarily. Merely scattering work while keeping cross-imports can even increase dependency edges.

**"Breaking a cycle means integration tests can be dropped."** Incorrect. Contracts and real interactions across components still need risk-appropriate verification.

**"Every bidirectional dependency is bad design."** Context matters. Intentional parent-child links in a data structure or well-managed callbacks can be reasonable; the issue is the comprehension, initialization, change, and testing cost they impose.

## 12. Applied Exercises

### Scenario A — Cycle Between Two Packages

Graph: `orders → payments → common → orders`. The team plans to move `OrderStatus` from `orders` to `common`, yet `common` still calls `OrderService` to check status.

**Question:** Is moving `OrderStatus` enough to break the cycle?

**Hint:** Not enough if `common → orders` remains. Find why `common` invokes business logic in `orders`: move orchestration up to the application layer or place a stable contract where appropriate. Do not turn `common` into a package allowed to know every domain.

### Scenario B — Tests Cannot Instantiate Services

`InvoiceService` needs `CustomerService`; `CustomerService` needs `InvoiceService` to compute customer tier. Unit tests for tier calculation must construct both.

**Question:** Where should investigation start?

**Hint:** Identify what data tier calculation actually requires. If it only needs total spend or invoice history, consider supplying data via a narrow read contract or letting an application service coordinate and pass data to a pure policy. Test the policy with sample data without building the service cycle.

### Scenario C — HTTP Cycle Between Services

Service A calls B to verify an order; B calls A to fetch extra order details within the same request. When A slows down, both experience rising latency and thread exhaustion.

**Question:** Can removing cross-imports in Java solve this?

**Hint:** No. Examine the runtime topology: pass sufficient data in one direction, define specialized contracts, enforce deadlines, avoid circular calls within the same workflow, or move coordination responsibility to the proper component. When fixing, test both timeout scenarios and business outcomes.

### Scenario D — Keeping an Intentional Cycle

A `TreeNode` structure holds a reference to `parent` and a list of `children`. It is easy to read, simple to test, and rarely changes.

**Question:** Must all bidirectional references be eliminated?

**Hint:** Not necessarily. Control invariants when attaching/detaching nodes, guard traversals against infinite loops, and clarify state ownership rules. The goal is safety and maintainability, not deleting every back-arrow across all models.

## 13. Checklist for Structure and Dependency Review

When faced with a tool-reported cycle, ask:

1. **At what level is the graph?** Class, package, module, startup objects, or runtime services?
2. **What is the exact cycle?** Can you trace the concrete path A → B → … → A?
3. **Which responsibility formed the cycle?** Data sharing, orchestration, calculation, callbacks, or technical dependency?
4. **What consequences does the cycle cause?** Hard test setup, change propagation, startup failures, deployment friction, or a low-impact warning?
5. **Which cycle-breaking approach fits best?** Extract data, policy, contract, coordinator, events, or merge responsibilities?
6. **Is behavior preserved?** Are there tests for rules, errors, side effects, and required compatibility?
7. **Was it broken at the right level?** Did the cycle merely move to another module or package?
8. **How is recurrence prevented?** Are dependency direction conventions, documented architecture, and appropriate checks in place?

Dependency cycles are an important signal because they blur boundaries between responsibilities. Resolving them properly yields **better-isolated tests, narrower change propagation, and clearer control flow**. In **CODE_QUALITY_FUNDAMENTALS**, the goal is not merely erasing a back-edge on a diagram, but building source code that is **reliable, understandable, and easy to change** grounded in real responsibilities and contracts.
