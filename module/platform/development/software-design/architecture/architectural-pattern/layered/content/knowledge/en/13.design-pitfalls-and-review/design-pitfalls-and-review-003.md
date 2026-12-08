# Distinguishing an Anemic Domain Model from an Intentionally Simple Model

This lesson belongs to the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module, in the **Design Pitfalls and Review** chapter. The module focuses on organizing software with a layered architecture: presentation receives requests, application orchestrates use cases, business/domain expresses rules, and data access/infrastructure interacts with storage or external systems. The focus here is evaluating whether a domain model is lacking behavior (anemic) or is being kept reasonably simple.

An anemic domain model typically contains only data and getters/setters; business rules are scattered across services or orchestration classes. However, a simple data model is not automatically a poor design. For a CRUD application with few rules, a simple entity paired with an application service can be a clear and economical choice. Evaluation should be based on business complexity, invariants to protect, and the cost of change—not on method count or whether full DDD is applied.

## 1. Two Situations Easily Confused

### 1.1. Anemic Domain Model

In an anemic model, business objects serve primarily as data containers. They allow external callers to read and modify fields and decide state transitions on their own. Important rules are executed in other services, sometimes duplicated across multiple places.

For example, `Order` has only properties and setters:

```java
public class Order {
    private OrderStatus status;
    private BigDecimal total;

    public OrderStatus getStatus() {
        return status;
    }

    public void setStatus(OrderStatus status) {
        this.status = status;
    }

    public BigDecimal getTotal() {
        return total;
    }

    public void setTotal(BigDecimal total) {
        this.total = total;
    }
}
```

An external service computes the total, checks the status, and assigns the result itself:

```java
public void confirm(Order order) {
    if (order.getStatus() != OrderStatus.DRAFT) {
        throw new IllegalStateException("Order is not in draft status");
    }

    BigDecimal total = calculateTotal(order);
    if (total.signum() <= 0) {
        throw new IllegalArgumentException("Invalid total amount");
    }

    order.setTotal(total);
    order.setStatus(OrderStatus.CONFIRMED);
}
```

If multiple services modify orders, each service might write its own partial checks. One flow forgets to check status, while another computes totals differently. The object cannot protect the conditions it must always satisfy.

### 1.2. Intentionally Simple Model

In an internal catalog management application, a record might consist only of a code, display name, and update timestamp. There are no complex state transitions, no business calculations, and no invariants spanning multiple fields. An application service can perform CRUD while a repository saves the simple entity.

Example:

```java
@Entity
class CategoryEntity {
    @Id
    private UUID id;

    private String name;

    private boolean active;
}
```

If the use cases are merely creating, renaming, enabling, or disabling categories according to permissions already checked at the application layer, adding aggregates, factories, domain services, and multiple mapper classes may not yield commensurate benefits.

An intentionally simple model still needs necessary rules. For instance, category names cannot be blank or codes must be unique. These conditions can be protected via validation, application services, and database constraints at an appropriate level. There is no need to build a behavior-rich domain model for every table.

The core distinction is: an anemic model causes important rules to be scattered and hard to protect; an intentionally simple model accurately reflects a low-rule domain, with responsibilities placed clearly where they belong.

## 2. Signs a Domain Model Is Anemic

Do not conclude a model is anemic merely because a class has many getters/setters. Examine how the system enforces its rules.

### 2.1. Rules for the Same Concept Are Duplicated Across Multiple Places

For example, multiple services check `status == DRAFT` before confirming an order. When the rule changes to allow another status, the team must hunt down and update multiple places. A flow can easily be missed.

### 2.2. Objects Can Enter Invalid States

If any caller can invoke `setStatus(CONFIRMED)`, the system could confirm an empty order, an uncalculated order, or an already cancelled order. If an object must always satisfy certain conditions, its constructors and state-changing methods should protect those conditions.

### 2.3. Services Contain Too Many Business Decisions

An application service can coordinate multiple steps, but if it computes prices, applies discounts, decides state transitions, checks limits, and mutates individual fields across multiple objects, business logic is being pulled out of the model.

Names like `OrderManager`, `OrderHelper`, or `OrderService` do not clarify responsibility. What matters is checking whether the service is orchestrating use cases or becoming the container for all domain rules.

### 2.4. The Same Rule Produces Different Results Across Flows

If APIs, background jobs, and message consumers each have their own fee calculation logic, results can diverge. A shared rule should live in a domain model or business policy that all flows can invoke.

### 2.5. Testing Rules Requires Booting Too Much Infrastructure

If verifying that "an order cannot be confirmed without order lines" requires starting Spring, mocking multiple repositories, and creating a database, the rule may be tied too tightly to application/infrastructure. A pure business invariant can usually be unit tested directly on the domain object.

These signs should be considered together. A long service can signal unclear responsibility, but it is not sole proof. A CRUD application with a simple orchestration service does not necessarily need restructuring.

## 3. Example of Moving Rules to the Domain Model

Suppose a sales system has the following rules:

- An order must have at least one valid line.
- Each line's quantity must be greater than zero.
- Only orders in draft status can be confirmed.
- The total amount is computed from order lines and cannot be modified arbitrarily from outside.

Instead of letting a service mutate individual fields, let the domain model own the behavior:

```java
public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines;
    private OrderStatus status;

    private Order(OrderId id, List<OrderLine> lines) {
        if (lines == null || lines.isEmpty()) {
            throw new InvalidOrderException(
                    "Order must have at least one line");
        }
        this.id = id;
        this.lines = new ArrayList<>(lines);
        this.status = OrderStatus.DRAFT;
    }

    public static Order draft(
            OrderId id,
            List<OrderLine> lines) {
        return new Order(id, lines);
    }

    public void confirm() {
        if (status != OrderStatus.DRAFT) {
            throw new InvalidOrderStateException(
                    "Only draft orders can be confirmed");
        }
        status = OrderStatus.CONFIRMED;
    }

    public OrderId id() {
        return id;
    }

    public OrderStatus status() {
        return status;
    }

    public Money total() {
        return lines.stream()
                .map(OrderLine::subtotal)
                .reduce(Money.zero(), Money::add);
    }
}
```

`OrderLine` can protect its own quantity and compute its subtotal:

```java
public record OrderLine(
        ProductId productId,
        int quantity,
        Money unitPrice) {

    public OrderLine {
        Objects.requireNonNull(productId);
        Objects.requireNonNull(unitPrice);

        if (quantity <= 0) {
            throw new IllegalArgumentException(
                    "Quantity must be greater than zero");
        }
    }

    public Money subtotal() {
        return unitPrice.multiply(quantity);
    }
}
```

The application service still exists and still plays an important role. It loads required data, invokes the domain, saves the result, and defines transaction boundaries:

```java
@Service
class ConfirmOrderService {
    private final OrderRepository orderRepository;

    ConfirmOrderService(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    @Transactional
    public void confirm(OrderId id) {
        Order order = orderRepository.findById(id)
                .orElseThrow(() -> new OrderNotFoundException(id));

        order.confirm();

        orderRepository.save(order);
    }
}
```

In this design:

- The domain protects order state and rules.
- The application service orchestrates loading, invoking behavior, and saving.
- The repository is responsible for data access.
- The controller translates the HTTP protocol into a use case call.

The domain model does not need to know about Spring MVC, JSON, table names, or ORM annotations if the team wishes to isolate those details. Still, JPA entities can be used directly as business models in simple applications if requirements and data lifecycles align. Separating entities and domain objects is a decision based on practical benefit, not a prerequisite for having business behavior.

## 4. Do Not Turn Every Piece of Logic into an Entity Method

Moving rules to the domain does not mean every line of code must live inside an entity. Distinguish between responsibilities:

| Responsibility Type | Usually Suitable Location | Example |
|---|---|---|
| Single-object invariant | Entity or value object | Line item quantity must be positive |
| State transition rule | Entity/aggregate | Only draft orders can be confirmed |
| Rule using data from multiple objects | Domain service or domain policy | Calculating membership eligibility |
| Use case orchestration | Application service | Load order, check permissions, save, and emit command |
| External system access | Adapter/infrastructure | Read database, call shipping service |
| Contract conversion | Boundary mapper | Request DTO to command |

For example, a discount policy might require customer type, total amount, and promotional campaigns. If the rule does not naturally belong to a specific `Order` or `Customer`, a domain service or clearly named policy object can be appropriate.

Do not let entities directly call repositories, send emails, or make HTTP calls. Those operations are I/O and typically belong in application/infrastructure. The domain can return domain events or outcomes for the application layer to process after saving.

## 5. When a Simple Data Model Is the Right Choice

An intentionally simple model is usually appropriate when:

- Data is primarily created, read, updated, and deleted.
- Business rules are few, straightforward, and rarely change.
- There are few states or complex transitions.
- Operations do not require coordinating multiple objects to uphold invariants.
- A short application service can fully express the use case.
- The API model, persistence model, and internal concepts share nearly identical lifecycles.
- The cost of adding abstractions, mappers, and domain classes outweighs the benefits gained.

For instance, managing a list of provinces/cities, color catalogs, or display settings may not need complex aggregates. A service with CRUD operations, validation, and a repository is clear enough.

Simple JPA entities can also be kept if the data carries little behavior. Database constraints are still needed to protect uniqueness, foreign keys, and data integrity. Application-level validation is still needed to check permissions and use case preconditions. "Simple" does not mean skipping checks.

## 6. When Should You Enrich the Domain Model with Behavior?

Moving from a simple model to a behavioral model is usually worthwhile when one or more of these signs appear:

- Multiple rules must always hold true for the same object.
- There are multiple states with constrained state transitions.
- Calculation rules or policies are reused across multiple use cases.
- API flows, background jobs, and message consumers require the exact same behavior.
- A service begins accumulating business branches and direct mutations of entity fields.
- Bugs frequently occur because one call path forgot to check or apply a rule.
- The team needs to test business logic independently of frameworks and databases.
- Domain concepts with stable language and meaning need to be expressed using clear data types.

There is no need to restructure the entire module at once. You can start with one duplicated invariant, move it into a domain method, add tests, and continue when there is evidence of benefit.

## 7. DDD Is Not the Only Criterion for Evaluation

Domain-Driven Design provides useful techniques such as entities, value objects, aggregates, domain services, repositories, and ubiquitous language. These techniques can support complex domains, but not every application needs full adoption.

An appropriate level can be chosen:

| Complexity | Potentially Suitable Design |
|---|---|
| Simple CRUD | DTOs/entities and short application services |
| A few shared rules | Small domain objects or plain Java policies |
| Many invariants and states | Entities/aggregates with clear behavior, value objects |
| Rules coordinating multiple concepts | Clearly named domain services or policies |
| Multiple business domains and independent teams | Consider bounded contexts and module boundaries |

Do not create aggregates for every table, repositories for every entity, or interfaces for every service just to mimic an idealized architecture. Conversely, do not use "it's a CRUD app" as an excuse to ignore an important rule that has started to emerge.

A good design can be simple across most of the system and have a rich behavioral domain model in a few complex business areas. Not every package needs the same level of abstraction.

## 8. Mistakes When Refactoring a Domain Model

### 8.1. Moving All Code from Services into Entities

A giant entity that knows how to access the database, send emails, call external services, and orchestrate the entire workflow will be hard to test and hard to change. Move only rules and behaviors belonging to the domain concept into the model. Application still orchestrates; adapters still handle I/O.

### 8.2. Creating Methods Just to Wrap Setters

A method like `changeName(String name)` that only calls `this.name = name` without protecting any rule or expressing business meaning may offer little value. Methods should express behavior or enforce a meaningful condition.

### 8.3. Keeping a Giant Service and Renaming It to a Domain Service

Renaming a class does not change its responsibility. If the class still coordinates HTTP, transactions, repositories, emails, and rules, it needs to be split according to actual responsibilities.

### 8.4. Creating Abstractions Before They Are Needed

Adding interfaces and multiple speculative implementations increases reading and navigation overhead. Create abstractions when there is a substitution boundary, testing need, or dependency to protect.

### 8.5. Using a JPA Entity to Hold Every Decision Just Because It Already Has the Data

An ORM entity can be a pragmatic choice, but pay attention to lifecycle, lazy loading, and the fact that frameworks may instantiate objects in incomplete states. If constructors or factories cannot protect invariants, design appropriate creation and reconstitution mechanisms.

### 8.6. Relying on Controller Validation Instead of Domain Protection

HTTP validation provides early feedback on malformed input. However, a message consumer or background job can invoke the application without passing through the controller. Business invariants need to be protected in the domain or where the use case executes so all call paths comply.

## 9. Testing to Confirm the Model Has Appropriate Responsibilities

When rules reside in the domain, behavior can be tested directly:

```java
class OrderConfirmationTest {
    @Test
    void cannotConfirmCancelledOrder() {
        Order order = Order.draft(
                new OrderId("O-100"),
                List.of(new OrderLine(
                        new ProductId("P-10"),
                        1,
                        Money.of("100000", "VND"))));

        order.cancel();

        assertThrows(
                InvalidOrderStateException.class,
                order::confirm);
    }
}
```

This test does not need Spring or a database. It protects a state transition rule. The application service still needs its own tests to verify loading the order, invoking behavior, and saving the result. The repository needs integration tests when mapping or transactions need verification.

If the model is intentionally simple, testing can focus on application services, validation, and repository contracts. There is no need to write unit tests for individual getters/setters when there is no behavior to protect.

Evaluate tests by what they prove:

- Domain unit tests prove that rules on objects work correctly with input data.
- Application tests prove orchestration steps and error handling.
- Repository integration tests prove queries, mappings, and storage constraints.
- Web/contract tests prove the contract with callers.
- Selective E2E tests prove critical flows across layers.

Do not eliminate integration tests just because the domain has unit tests. A behavior-rich model cannot by itself prove that transactions or SQL are correct.

## 10. Step-by-Step Evaluation and Improvement Process

When reviewing a module, you can proceed in this order:

1. **List actual rules:** find conditions, calculations, and state transitions currently executed in services, controllers, or repositories.
2. **Find duplicated rules:** identify flows handling the same concept with differing logic.
3. **Identify invariants:** ask which object must always uphold which conditions, even when invoked from APIs, background jobs, or message consumers.
4. **Choose appropriate responsibilities:** put invariants in entities/value objects, cross-concept policies in domain services, and keep orchestration in application.
5. **Keep models simple when there are no rules:** do not create classes or abstractions merely for structural uniformity.
6. **Add tests protecting behavior:** create tests for rules before or alongside refactoring.
7. **Monitor post-change costs:** see if class count, mappers, complexity, and flow comprehensibility genuinely improved.

You can use the following review table:

| Question | If the Answer Is "Yes" | Direction to Examine |
|---|---|---|
| Are rules for the same concept duplicated across services? | Risk of behavioral drift | Move to a shared domain model/policy |
| Can an object be mutated into an invalid state? | Invariants are unprotected | Restrict setters, use checked behavioral methods |
| Does the service only load, invoke, and save? | May be reasonable application orchestration | Keep the service simple |
| Does the service contain many business branches and calculations? | May be taking on domain responsibilities | Extract behaviors or policies by concept |
| Is the data purely CRUD with few rules? | A behavior-rich domain model may be overkill | Keep the model simple |
| Does a framework change force editing business rules? | Technical dependencies may have leaked | Consider adapters and separate models |
| Does splitting models increase mappers without creating a boundary? | Cost may outweigh benefit | Consider sharing a model |

## 11. Key Takeaways

- An anemic domain model typically leaves critical rules scattered in services and allows objects to enter invalid states.
- A simple data model is not automatically anemic; low-rule CRUD can use simple entities and short application services.
- Evaluate based on invariants, state transitions, shared rules, change risk, and testability—not on method or class counts.
- Domain should own behavior and concept rules; application services orchestrate; adapters perform I/O.
- Do not move all orchestration into entities or create methods merely to wrap setters.
- DDD provides tools for complex domains but is not mandatory for every module.
- Models can be enriched incrementally: pick one duplicated rule, move it to its rightful place, and add protective tests.
- Domain unit tests do not replace integration tests for repositories, transactions, or cross-layer contracts.
- Keep abstraction levels proportional to the actual risk and complexity of each area of software.
