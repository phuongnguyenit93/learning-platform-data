# Avoiding Applying DDD, CQRS, or Microservices All at Once When Requirements Do Not Need Them

Domain-Driven Design (DDD), Command Query Responsibility Segregation (CQRS), and microservices all solve real problems. However, they are not a mandatory bundle to switch on simultaneously for every system. Applying them before the problem demands them can introduce extra abstractions, duplicated models, network boundaries, operational processes, and coordination overhead without improving user outcomes.

In Clean Architecture, the goal is to protect business policies from frameworks and infrastructure details. That **does not require** a project to adopt full DDD, split commands/queries into two models, or divide an application into independently deployed services. A modular monolith with clear module boundaries, testable use cases, and persistence adapters can be a suitable choice for a long time.

This lesson belongs to the **Design Trade-offs** chapter of the Clean Architecture module. The goal is to identify the problem before choosing a technique; know how to apply DDD, CQRS, and microservices at the needed scope; estimate ownership costs; and verify through tests that boundaries genuinely deliver value.

## 1. Start from the Problem, Not from an Architecture Name

An architectural decision should answer three questions:

1. What is the current problem and what evidence shows it is worth solving?
2. Which part of the problem does the chosen technique solve?
3. What new costs will appear when implementing and operating that technique?

| Observed signal | Worth considering | Not enough to conclude |
| --- | --- | --- |
| Pricing, refund, and limit rules change complexly; business terms are often understood differently | Selective DDD: ubiquitous language, bounded context, aggregates, value objects | Merely because the project has many database tables |
| A summary screen requires large joins/aggregations, while commands need a strict write model | CQRS in specific use cases or a dedicated read model | Merely because the API has GET and POST |
| A business domain needs independent deployment/scaling, with distinct ownership and release cadence | Microservice for an already stable bounded context | Merely because the team wants to use Docker or Kubernetes |
| Modules frequently access each other's internal data | Clarify module boundaries, internal APIs, and data ownership | Turning every package into a service |
| Simple CRUD, few rules and low churn | Simple layered or modular monolith | No need for DDD/CQRS/microservices just because they are popular |

Do not use class counts, table counts, or repository size as the sole proxy for business complexity. A module with few tables but many pricing/tax rules may need a rich domain model. A module with many reference tables that is mostly CRUD may not need complex aggregates.

## 2. DDD Is a Tool for Modeling Complex Domains

DDD helps teams understand and model a business domain through a shared language, bounded contexts, and models aligned with business rules. DDD does not mean every entity must have its own repository, every table must become an aggregate, or every module must apply every tactical pattern.

### 2.1. Distinguish Strategic and Tactical DDD

- **Strategic DDD:** identifies domains/subdomains, bounded contexts, ubiquitous language, and relationships between contexts. Useful when multiple teams or systems use the same term differently.
- **Tactical DDD:** uses entities, value objects, aggregates, domain services, repositories, and domain events to express concrete rules. Use only patterns that preserve invariants and keep boundaries clear.

Example in an e-commerce application:

- Rules for order totals, discounts, order status, and refunds belong to the Order/Payment domain.
- Lists of provinces/cities or shipping code catalogs may just be simple reference data.
- There is no need to turn every `Country`, `Color`, or `ProductCategory` table into a behavior-rich aggregate if they are only read and administered simply.

### 2.2. Use Aggregates Where Invariants Exist

If an order must have at least one line item, and the total must be calculated from the line items, an aggregate can protect those rules:

```java
package com.example.shop.order.domain;

import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

record OrderLine(String productId, int quantity, BigDecimal unitPrice) {
    public OrderLine {
        Objects.requireNonNull(productId);
        Objects.requireNonNull(unitPrice);
        if (productId.isBlank() || quantity <= 0 || unitPrice.signum() < 0) {
            throw new IllegalArgumentException("INVALID_ORDER_LINE");
        }
    }

    public BigDecimal subtotal() {
        return unitPrice.multiply(BigDecimal.valueOf(quantity));
    }
}

public final class Order {
    private final UUID id;
    private final List<OrderLine> lines;

    private Order(UUID id, List<OrderLine> lines) {
        this.id = Objects.requireNonNull(id);
        this.lines = List.copyOf(lines);
        if (this.lines.isEmpty()) {
            throw new IllegalArgumentException("ORDER_REQUIRES_LINES");
        }
    }

    public static Order place(UUID id, List<OrderLine> lines) {
        return new Order(id, lines);
    }

    public UUID id() {
        return id;
    }

    public List<OrderLine> lines() {
        return lines;
    }

    public BigDecimal total() {
        return lines.stream()
                .map(OrderLine::subtotal)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
    }
}
```

Here an aggregate is useful because it enforces the invariant that an order must have line items and computes the total from valid data. If an entity only holds a few CRUD fields with no invariants to protect, there is no need to add factories, domain services, repositories, and events just to make the code look like DDD.

### 2.3. Do Not Confuse DDD with Clean Architecture

DDD focuses on understanding and modeling the domain. Clean Architecture focuses on boundaries and dependency direction. The two approaches combine well, but do not replace each other:

- You can use DDD inside a modular monolith.
- You can use Clean Architecture with a simple domain model, without full tactical DDD.
- You can use DDD and still get dependencies backwards if the domain imports an ORM or framework.
- A bounded context does not have to be a microservice; it can be an independent module inside the same process.

## 3. CQRS Is Only Worth Using When Read and Write Models Genuinely Differ

CQRS separates handling commands (changing state) from queries (reading data). A sound reason to use CQRS is when the write model needs to protect invariants while the read model needs significantly different projections/aggregations for querying.

CQRS **does not mean** event sourcing, two databases, or two microservices. Commands and queries can be separated at the class/use-case level within the same application and the same database.

### 3.1. When CQRS Is Not Needed

If a screen simply reads product details by ID, the same model can serve both reads and writes. Creating two duplicated models, two repositories, and bidirectional mapping may only increase maintenance.

Suppose `Product` is a domain object, `ProductRepository` is an application port, and `ProductNotFound` is an already defined business error:

```java
package com.example.shop.catalog.application;

import java.math.BigDecimal;
import java.util.Optional;

record ProductView(
        String id, String name, BigDecimal price) {}

public final class ProductService {
    private final ProductRepository products;

    public ProductService(ProductRepository products) {
        this.products = products;
    }

    public Optional<ProductView> find(String id) {
        return products.findById(id)
                .map(p -> new ProductView(p.id(), p.name(), p.price()));
    }

    public void rename(String id, String newName) {
        var product = products.findById(id)
                .orElseThrow(() -> new ProductNotFound(id));
        product.rename(newName);
        products.save(product);
    }
}
```

The example separates queries and commands at the action level, yet does not need two bounded models or an independent read database. Separating methods/use cases does not automatically mean adopting full CQRS.

### 3.2. When CQRS Can Help

Suppose an admin page needs a revenue report by day, store, product category, and payment status. The query must join/aggregate multiple sources and may use an optimized projection. Meanwhile, the `CapturePayment` command must verify payment status, limits, and idempotency.

```mermaid
flowchart LR
    CMD["CapturePayment command"]
    WRITE["Write model / domain"]
    DB[("Primary database")]
    EVENT["OrderPaid event / outbox"]
    PROJECTOR["Projection handler"]
    READDB[("Read projection")]
    QUERY["RevenueReport query"]
    CMD --> WRITE
    WRITE --> DB
    DB --> EVENT
    EVENT --> PROJECTOR
    PROJECTOR --> READDB
    QUERY --> READDB
```

The write model protects invariants and transactions. Projections produce read models tailored for reporting. If projections update asynchronously, the system has **eventual consistency**: immediately after a command succeeds, the report may not yet reflect the change.

Before choosing CQRS, determine:

- Which queries are actually slow or hard to optimize with indexes/queries/materialized views?
- Does the read model have a significantly different shape from the write model?
- What read-update lag is acceptable?
- Who is responsible for rebuilding projections when schemas or logic change?
- How will duplicate events, retries, ordering, and poison messages be handled?
- What state should users see when the projection has not updated yet?

If an index or an optimized query solves the problem, there is no need to build an event pipeline and a separate read store yet.

### 3.3. Testing CQRS Semantics

Command tests must verify invariants and state changes. Query tests must verify projections. If using eventual consistency, tests should wait on conditions or invoke the projector directly in tests; do not use arbitrary `Thread.sleep()`.

The test snippet below is a method in a Payment module test class; setup creates a captured payment and configures the use case.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

@Test
void capturePaymentRejectsAlreadyCapturedPayment() {
    var payment = Payment.alreadyCaptured();
    var result = capturePayment.execute(payment.id());

    assertEquals(CaptureResult.ALREADY_CAPTURED, result);
    assertEquals(PaymentStatus.CAPTURED, payment.status());
}
```

Projection tests should verify that processing the same event twice does not double-count revenue. Consumers need idempotency, for instance storing applied event IDs or using versioned upserts.

## 4. Microservices Are a Choice About Deployment and Operational Boundaries

Microservices split an application into services that can be developed, deployed, and operated independently. Each service needs clear ownership, communicates over network contracts, and owns its data.

Microservices can be useful when:

- A bounded context has a clear need for independent scaling.
- A team owns the domain and can release independently.
- Parts of the system have different SLAs, security boundaries, or technologies.
- One domain's rate of change blocks releases for other parts.
- The organization already has observability, automation, incident response, and distributed-operations capability.

They add costs:

- Network timeouts, retries, circuit breakers, and partial failures.
- Eventual consistency, sagas, and distributed transaction handling.
- Service identity/authentication, secrets, and network policies.
- Cross-service logging, tracing, and metrics.
- API/event versioning and backward compatibility.
- Deployment pipelines, container/runtime management, service discovery, and on-call.
- Contract, integration, and end-to-end tests across multiple services.

If the team does not yet need independent deployment or scaling, splitting an application into services turns simple method calls into network calls with failure modes.

### 4.1. Bounded Context Does Not Equal Microservice

A bounded context is a boundary of business models and language. A microservice is a deployment/operational boundary. You can map one context to one service, but it is not a mandatory rule.

A modular monolith can be organized as:

```text
shop/
  order/
    api/
    application/
    domain/
    infrastructure/
  catalog/
    api/
    application/
    domain/
    infrastructure/
  payment/
    api/
    application/
    domain/
    infrastructure/
  bootstrap/
```

Modules run in the same process yet have clear public APIs and data ownership. The `Order` module does not directly access `Payment`'s internal tables; it calls a public API or dispatches internal commands/events across a defined boundary.

This structure lets the team validate boundaries before considering splitting deployments. If later `Payment` needs independent scaling/releasing and its boundary is stable, it can be extracted into a service with controlled changes.

### 4.2. When Not to Split Services Yet

- A small team owns the entire application and releases on the same cadence.
- Modules frequently require shared ACID transactions.
- Domain boundaries are still shifting constantly.
- The system lacks tracing, metrics, deployment automation, and distributed incident-handling capability.
- Benefits of independent scaling/releasing have not been measured.

Do not use microservices merely to fix package coupling. First establish module boundaries, reduce cross-module data access, and test dependencies. If boundaries inside the same process are still unstable, splitting over the network makes coordination harder.

## 5. Comparing Costs and Benefits

| Option | Main benefit | Cost/risk | Evidence to have before choosing |
| --- | --- | --- | --- |
| Strategic DDD | Shared language, clear contexts, fewer domain misunderstandings | Workshops, glossary, context mapping, and team coordination | Conflicting terminology, multiple contexts, or multiple teams |
| Tactical DDD | Invariants protected inside models | Aggregates, factories, repositories, mapping, and learning curve | Complex rules, important state transitions |
| Simple CQRS | Separates write/read use cases, easier query optimization | More handlers and models | Queries and commands have different needs |
| CQRS with projections/events | Specialized read models, independent read scaling | Eventual consistency, projection rebuilds, retries/idempotency | Heavy queries, clearly different read/write workloads |
| Microservices | Independent deploy/scale/ownership | Network, observability, security, and distributed operations | Measured independence needs, team and platform readiness |
| Modular monolith | Clear module boundaries, single-process operations | Requires dependency discipline and data ownership | Want domain isolation without separate deployments yet |

Each technique can be applied in degrees. DDD does not mean turning on every tactical pattern; CQRS can be just two use cases; microservices can be a future target after a modular monolith proves the boundaries.

## 6. Example: Choosing Solutions for an E-Commerce System

Suppose a team builds an e-commerce application with features: catalog management, ordering, payment, and revenue reporting.

### Step 1: Classify Complexity

- Catalog: mostly CRUD, simple rules.
- Order: invariants around line items, price at order time, and state transitions.
- Payment: provider integrations, idempotency, retries, and asynchronous states.
- Revenue report: query aggregating multiple sources, no millisecond-level instant updates needed.

### Step 2: Choose Targeted Techniques

| Module | Initial choice | Reason |
| --- | --- | --- |
| Catalog | Simple CRUD/module | No significant domain complexity |
| Order | Selective DDD | Aggregate protects order invariants |
| Payment | Domain model + application ports/adapters | Separates payment policies from provider SDKs |
| Revenue report | Read projection if query is genuinely heavy | Read shape differs from write model |
| Whole system | Modular monolith | No requirement for independent deploy/scale yet |

### Step 3: Measure Before Expanding

Track query latency, database load, release times, cross-team conflict frequency, and integration failures. If reports still meet SLAs with simple queries/indexes, a CQRS projection is unnecessary. If Payment gains a need for independent deployment, its boundary is stable, and the team has on-call/platform support, then evaluate splitting it into a service.

Decisions can evolve with evidence. There is no need to commit upfront that the entire system will become microservices.

## 7. Test to Prove Abstractions Earn Their Keep

Architecture is not judged merely by interface count. Tests must prove boundaries protect behavior or reduce coupling.

### 7.1. Unit Tests for Domain Policies

```java
package com.example.shop.order.domain;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderTest {

@Test
void orderTotalIsCalculatedFromValidatedLines() {
    var order = Order.place(
            UUID.fromString("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"),
            List.of(
                    new OrderLine("keyboard", 2, new BigDecimal("25.00")),
                    new OrderLine("mouse", 1, new BigDecimal("10.00"))
            ));

    assertEquals(new BigDecimal("60.00"), order.total());
}

@Test
void orderCannotBeCreatedWithoutLines() {
    assertThrows(
            IllegalArgumentException.class,
            () -> Order.place(
                    UUID.fromString("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"),
                    List.of()));
}
}
```

This test runs without Spring or a database. In real tests, use fixed UUIDs in invalid cases too so results stay reproducible.

### 7.2. Application Tests with Fake Ports

Use cases can be tested with a fake repository and ID generator. Tests verify commands invoke the right ports, persist valid aggregates, and return expected outcomes. There is no need to mock an ORM adapter if the use case does not depend on it.

### 7.3. Contract Tests for Multiple Adapters

If both JPA and JDBC adapters implement the same port, run the same contract test suite against both. Contracts should check semantics such as save/find, not found, transaction boundaries, and optimistic locking. This matters more than both adapters merely compiling against the interface.

### 7.4. Architecture Tests for Module Boundaries

ArchUnit can prevent modules from accessing internal packages of other modules:

```java
package com.example.shop.architecture;

import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(
        packages = "com.example.shop",
        importOptions = ImportOption.DoNotIncludeTests.class
)
class ModuleBoundaryTest {
    @ArchTest
    static final ArchRule catalog_must_not_depend_on_order_internals =
            noClasses()
                    .that().resideInAPackage("..catalog..")
                    .should().dependOnClassesThat()
                    .resideInAPackage("..order.internal..");
}
```

Adjust package patterns to project conventions. This test preserves boundaries even when modules share a process. It does not prove full behavior or transaction semantics; matching unit/integration tests are still required.

### 7.5. Operational Tests for Microservices

If splitting services, add tests for API/event contracts, timeouts, retries, duplicate events, out-of-order events, service unavailability, and backward compatibility. A use case unit test cannot prove a distributed system handles partial failures properly.

## 8. Signs of Overengineering

Consider simplifying when:

- A use case passes through multiple interfaces/decorators where each layer just forwards parameters.
- Two databases/read models exist while actual queries remain simple.
- A CRUD entity is split into multiple aggregates/services just to match pattern naming.
- Services call each other over HTTP despite sharing the same team, same release, and needing synchronous transactions.
- The team spends more time maintaining event schemas/projections than the value reports deliver.
- Nobody knows which module owns data because every service accesses the same database.
- Many abstractions exist with no tests proving contracts or boundaries are needed.

Do not remove an abstraction merely because there is more code. Ask which invariant, ownership, or change it protects. If the answer is clear and backed by tests, the cost may be worthwhile. If it exists only for formal convention, consider removing it.

## 9. Verifiable Decision Process

1. Describe the problem using a concrete scenario without naming patterns.
2. Gather evidence: latency, errors, change frequency, coupling, release time, and scaling needs.
3. Identify policy/domain boundaries and data ownership.
4. Pick the smallest solution that solves the problem.
5. Write tests for invariants, port contracts, and module dependencies.
6. Measure before/after results: performance, lead time, defects, and operational cost.
7. Record trade-offs, assumptions, revisit conditions, and owners.
8. Expand only when new evidence shows current limits have been reached.

A short Architecture Decision Record (ADR) should state: context, choice, alternatives, positive/negative consequences, and revisit conditions. For example: "Keep Payment as a module inside the modular monolith until independent deployment or a measured differing SLA is needed".

## 10. Practice Exercises

**Exercise A — Choosing DDD:** For a `Catalog` module that only CRUDs names and descriptions, determine whether aggregates/repositories/domain services are needed. For `Order` with pricing and state rules, identify which invariants need domain-model protection.

**Exercise B — Choosing CQRS:** An order list screen only filters by status and date. Compare an optimized query/index against a separate read model. State what evidence would make you choose a projection.

**Exercise C — Choosing microservices:** Payment needs provider integration yet still releases alongside the Order team. Evaluate a modular monolith with a dedicated adapter versus an independent service; account for network failures and operations.

**Exercise D — Boundary testing:** Write an ArchUnit rule forbidding `Catalog` from depending on `Order`'s internal package; then add a violating class on an experimental branch to verify the rule catches it.

**Exercise E — CQRS consistency:** Describe UI behavior when a command succeeds but the read projection has not updated yet. Define a freshness SLA and how to test an idempotent consumer.

**Exercise F — ADR:** Write a one-page ADR deciding to keep the system as a modular monolith. Clearly list which signals would prompt the team to consider splitting a bounded context into a microservice.

### Self-Check Questions

1. Why are DDD, CQRS, and microservices not a mandatory architectural bundle?
2. How does Strategic DDD differ from Tactical DDD?
3. When does an aggregate provide value?
4. Must a bounded context map one-to-one to a microservice?
5. How does CQRS differ from simply having GET and POST methods?
6. Does CQRS require event sourcing or two databases?
7. How does eventual consistency affect user experience?
8. Why do microservices increase failure modes and operational costs?
9. How does a modular monolith protect boundaries?
10. What evidence is strong enough to split a service?
11. Which tests prove adapters conform to the same port?
12. How can architecture tests protect module boundaries?
13. When does an abstraction become overengineering?
14. Which trade-offs should an ADR record?
15. How do you measure benefits after applying a pattern?

## 11. Conclusion

**Avoiding applying DDD, CQRS, or microservices all at once when requirements do not need them** is a deliberate design decision. DDD helps model complex domains; CQRS is useful when read and write needs differ significantly; microservices fit when independent ownership, deployment, or scaling are needed and the organization is ready to operate distributed systems.

Start from policies and observable problems. Use DDD where invariants and business language need protection; separate queries when read workloads genuinely differ from the write model; keep a modular monolith when independent deployment boundaries are not yet required. Unit tests, contract tests, architecture tests, and operational metrics help validate choices. The goal is an architecture simple enough to understand and solid enough to meet current requirements, with an upgrade path when evidence changes.
