# Identifying Business Logic Scattered Across Controllers, Queries, and Shared Utilities

An application can be divided into controllers, services, repositories, and utility packages and still lack clear business boundaries. Discount rules might live in a controller; conditions for whether a customer can reorder might be embedded in an SQL query; a `CommonUtils` function might decide which orders can be cancelled. When the same policy appears in multiple places, each flow can interpret the business rules differently. Changing rules becomes hard to control, and testing requires setting up many unrelated technical components.

This lesson belongs to the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, aimed at learning how to organize software using a layered architecture. In the **Design Pitfalls and Review** chapter, we focus on identifying business logic scattered across controllers, queries, and shared utilities, understanding the consequences, and refactoring step by step to bring business decisions to a place where they can be consistently protected, tested, and reused.

## What Does Scattered Business Logic Look Like?

A business rule is a policy or invariant that decides what the system is allowed to do and which outcomes are valid. Examples in an online store:

- Gold-tier customers receive a 10% discount on certain product groups.
- An order can only be cancelled before it transitions to the shipping state.
- Customers with overdue balances are not allowed to place postpaid orders.
- Shipping fees are waived when the order total qualifies and the address is within the supported area.

These rules can become scattered across many places:

| Location | Symptom | Risk |
|---|---|---|
| Controller | Many `if` branches deciding price, status, or permissions based on domain policy | REST, admin UI, and background jobs may apply different rules |
| SQL/JPQL queries | Policy hidden in `WHERE` conditions, `CASE` expressions, or hard-to-spot joins | Rules are difficult to invoke from other flows and hard to test in isolation |
| Shared utility | Generic functions like `isEligible`, `calculateFinalPrice`, `canCancel` containing decisions for a specific domain | Unclear who owns the rule; shared modules can become tightly coupled to one another |
| Multiple different services | Each service rewrites the same condition on its own | Versions of the rule gradually drift apart when changes occur |

Not every condition in a controller or query is wrong. Controllers still need to validate request format and handle HTTP conversion; queries still need to filter data; utilities are still appropriate for general, pure operations. The problem arises when domain policies are hidden inside technical details or copied to multiple execution points.

## Controllers Doing the Business Layer's Job

Consider the order creation example below. The controller receives the request, calculates the price, decides promotions, and saves the data:

```java
@RestController
class OrderController {
    private final OrderRepository orders;

    OrderController(OrderRepository orders) {
        this.orders = orders;
    }

    @PostMapping("/orders")
    OrderResponse create(@RequestBody CreateOrderRequest request) {
        BigDecimal total = request.items().stream()
            .map(item -> item.unitPrice()
                .multiply(BigDecimal.valueOf(item.quantity())))
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        if ("GOLD".equals(request.customerTier())) {
            total = total.multiply(new BigDecimal("0.90"));
        }

        if (total.compareTo(new BigDecimal("500000")) >= 0) {
            total = total.subtract(new BigDecimal("30000"));
        }

        Order order = Order.create(request.customerId(), total);
        orders.save(order);
        return OrderResponse.from(order);
    }
}
```

The code can run, but the controller is deciding pricing policy based on customer tier and total amount thresholds. If the application adds an order-creation API for staff, an order import job, or scheduled order processing, those flows may have to duplicate the logic. When the Gold discount rate changes, the development team has to find and update every copy; missing even one place results in inconsistent final prices.

A controller should handle protocol concerns: receiving data, validating input structure, mapping to a command, invoking the use case, and converting the result into an HTTP response. Decisions about pricing and ordering conditions should be placed in the appropriate business component or application service.

## Business Policies Hidden in Queries

A repository might contain a query like the following:

```sql
select o.*
from orders o
join customers c on c.id = o.customer_id
where c.overdue_balance = 0
  and o.status in ('PENDING', 'CONFIRMED')
  and o.created_at >= :cutoff
  and (c.tier = 'GOLD' or o.total >= :minimum_total)
```

This query both fetches data and expresses part of the eligibility criteria for participating in a business program. If those conditions are only used to narrow down a dataset for a report, a repository query can be a reasonable place. However, if the same policy is used to decide whether a customer can place a postpaid order, receive a promotion, or extend an order, hiding it in SQL makes the rule hard to recognize and hard to reuse.

SQL can also be an efficient way to execute a policy that filters large datasets. There is no need to move every condition into Java and load millions of records into memory. What is needed is to express the policy in an abstraction with a clear name and contract, then choose an appropriate execution strategy. For example, an `OrderEligibilitySpecification` can define the condition; the repository adapter translates the specification into JPQL/SQL when database-level filtering is needed. That way, the query stays optimal while the policy's meaning has an owner and can be tested.

Distinguish between:

- **Data retrieval criteria:** finding orders by customer ID, pagination, sorting, filtering by user-requested date ranges.
- **Business decisions:** whether a customer is eligible for postpaid purchases, which order statuses can be cancelled, or which discount rate applies.

The two groups can work together. An application service can ask the repository to fetch the necessary facts; a policy or domain object decides the valid action. For large datasets, part of the business criteria can be pushed down into the query as an optimization, provided the same policy remains explicit and protected by tests.

## Shared Utilities Becoming Policy Dumping Grounds

Another symptom is a `common` or `utils` package or an `ApplicationHelper` class accumulating functions with business meaning:

```java
public final class CommonUtils {
    public static boolean canCancel(Order order) {
        return order.getStatus() == OrderStatus.PENDING
            || order.getStatus() == OrderStatus.CONFIRMED;
    }

    public static BigDecimal finalPrice(Customer customer, BigDecimal total) {
        if (customer.getTier() == CustomerTier.GOLD) {
            return total.multiply(new BigDecimal("0.90"));
        }
        return total;
    }
}
```

The name `CommonUtils` does not tell you which policy belongs to orders and which belongs to pricing. When the order cancellation rule changes, the person making the edit has to know where this function is used and whether all callers share the same context. Utilities can also depend on entity types or enums from multiple modules, turning the shared package into a tight coupling point.

Place functions near the concept they express. `Order` can protect its own state transition rules; `PricingPolicy` can determine prices; `OrderCancellationPolicy` can describe cancellation conditions when the decision depends on multiple facts outside the aggregate. General operations such as string normalization or checksum calculation still fit well in pure utilities because they do not own policies specific to a domain.

## Consolidating Rules into Places with Clear Responsibility

A post-refactoring organization might look like this:

```mermaid
flowchart TD
    A[HTTP Controller] --> B[PlaceOrderService]
    B --> C[PricingPolicy]
    B --> D[Order domain model]
    B --> E[OrderRepository]
    E --> F[(Database)]
```

The controller converts the request into a command. The application service orchestrates the use case, loads required data, invokes the policy/domain, and saves the result. The domain model protects internal invariants; a dedicated policy handles decisions that coordinate multiple objects or facts. The repository handles data retrieval and persistence.

Example of a pricing policy:

```java
public class PricingPolicy {
    private static final BigDecimal GOLD_RATE = new BigDecimal("0.10");
    private static final BigDecimal DISCOUNT_THRESHOLD =
        new BigDecimal("500000");
    private static final BigDecimal ORDER_DISCOUNT =
        new BigDecimal("30000");

    public Money calculate(Customer customer, List<OrderLine> lines) {
        Money subtotal = lines.stream()
            .map(OrderLine::lineTotal)
            .reduce(Money.zero(), Money::add);

        Money afterTierDiscount = customer.isGold()
            ? subtotal.multiply(BigDecimal.ONE.subtract(GOLD_RATE))
            : subtotal;

        if (afterTierDiscount.isAtLeast(Money.of(DISCOUNT_THRESHOLD))) {
            return afterTierDiscount.subtract(Money.of(ORDER_DISCOUNT));
        }
        return afterTierDiscount;
    }
}
```

This is a simplified example; the `Money` type should protect currency, scale, and rounding rules appropriate for the system. The constants illustrate policy values, which in a real application could be configured or read from a versioned policy table. The key point is that pricing calculation has a name, clear inputs, and can be tested without starting a web server.

The application service can use that policy:

```java
@Service
class PlaceOrderService {
    private final CustomerRepository customers;
    private final ProductRepository products;
    private final OrderRepository orders;
    private final PricingPolicy pricingPolicy;

    PlaceOrderService(
            CustomerRepository customers,
            ProductRepository products,
            OrderRepository orders,
            PricingPolicy pricingPolicy) {
        this.customers = customers;
        this.products = products;
        this.orders = orders;
        this.pricingPolicy = pricingPolicy;
    }

    @Transactional
    public OrderResult place(PlaceOrderCommand command) {
        Customer customer = customers.getById(command.customerId());
        List<OrderLine> lines = command.items().stream()
            .map(item -> OrderLine.from(
                products.getById(item.productId()), item.quantity()))
            .toList();

        Money total = pricingPolicy.calculate(customer, lines);
        Order order = Order.create(customer.id(), lines, total);
        orders.save(order);
        return OrderResult.created(order.id(), total);
    }
}
```

The controller now only translates the HTTP contract:

```java
@PostMapping("/orders")
ResponseEntity<OrderResponse> create(
        @Valid @RequestBody CreateOrderRequest request) {
    OrderResult result = placeOrder.place(
        new PlaceOrderCommand(request.customerId(), request.items())
    );
    return ResponseEntity.status(HttpStatus.CREATED)
        .body(OrderResponse.from(result));
}
```

This example shows that the pricing rule has a single point of ownership. Another API or background job can invoke the same application use case or policy under an appropriate contract without duplicating the formula. Not every rule has to live inside an entity; decisions that depend on multiple objects or policies that change via configuration often fit better in a dedicated policy/service.

## Refactoring Step by Step, Avoiding Mechanical Code Movement

When scattered business logic is discovered in a running system, refactor in a controlled manner:

1. **Pick one specific rule.** For example, order cancellation conditions or discount calculation. Document the inputs, outputs, exceptions, and all flows currently applying that rule.
2. **Find duplicates.** Search controllers, services, queries, and utilities that contain the same condition. Compare whether they truly represent the same policy or only look syntactically similar.
3. **Write characterization tests for the rule.** Include boundary cases, invalid states, and meaningful variants. Tests preserve behavior while moving code.
4. **Choose the owner.** Put invariants in domain objects; decisions coordinating multiple facts in policies/domain services; use case sequencing in application services; data retrieval in repositories.
5. **Migrate callers one by one.** Replace controllers or utilities with calls to the new abstraction. If SQL optimization is needed, keep the query execution strategy while sharing the same policy definition or equivalent tests.
6. **Remove old duplicates once no callers remain.** Then search again for references to avoid keeping two parallel versions of the rule.

Do not move every `if` out of controllers or every condition out of SQL. Request validations like `@NotBlank`, HTTP status code mapping, pagination, and filtering by search criteria still belong at the interface boundary or in queries. Move decisions that express domain policies and must remain consistent across multiple flows.

## Testing to Catch Rule Drift

A useful testing strategy consists of multiple levels:

| Test Level | Goal | Example |
|---|---|---|
| Domain/policy unit tests | Verify rules independently of frameworks | Gold receives the right discount; shipped orders cannot be cancelled |
| Application service unit tests | Verify orchestration and side effects | If policy rejects, repository does not save the order |
| Repository integration tests | Verify actual queries and mappings | Filters by tenant, status, and date return the expected data |
| API tests | Verify HTTP contract | Malformed requests return 400; rejection results map properly |
| Cross-flow regression tests | Verify all entry points use the same policy | REST API and background job calculate the same price |

If a policy is pushed down into SQL for optimization, test the query with realistic boundary data and compare its results against the policy definition. Testing a Java function cannot prove that a production query filters correctly; conversely, query tests do not replace unit tests for rules that can be executed independently.

## Design Review Checklist

When reviewing a change in a layered module, ask yourself:

- Is the controller deciding pricing, business permissions, state transitions, or product policies?
- Does the same condition appear in multiple endpoints, jobs, or services?
- Does a query have a business name without a clear contract for its conditions and meaning?
- Does a shared utility depend on entities, states, or concepts of a specific domain?
- Can a single responsible place be pointed to for each important rule?
- Does the rule have independent unit tests and integration tests for how data is retrieved?
- Does any SQL optimization preserve the exact same semantics as the business policy?

A good design does not necessarily have more classes or packages. The goal is for readers to be able to locate where a policy is decided, understand the facts it relies on, and know how to test it. When rules are placed close to the concept that owns them, controllers become leaner, repositories stay focused on data, utilities do not become dumping grounds for business logic, and different flows can maintain a shared understanding of the problem domain.
