# Integrating with Object-Oriented Models and Pure Functions

Declarative programming, object-oriented models, and pure functions can coexist in the same application. Each approach solves a different part of the problem: the object-oriented model organizes state and responsibilities; pure functions compute results from explicit inputs; declarative specifications describe conditions, rules, or desired states; the integration layer orchestrates reading data, calling external systems, and persisting results.

An application does not need to convert entirely to a functional style to leverage pure functions. Nor does it need to turn every object into an immutable structure. What is needed is defining boundaries: which part owns state, which part only computes, which part describes rules, and which part performs side effects.

A useful organization keeps business calculations in a small, easily testable core, while letting an object-oriented application layer coordinate external interactions. This approach is commonly called *functional core, imperative shell*.

## 1. Three Complementary Approaches

| Approach | Focus | Example Responsibility |
|---|---|---|
| Object-Oriented (OOP) | Encapsulating state and behavior | Order protects state transitions from DRAFT to PAID |
| Pure Functions | Computing from inputs and returning outputs | Calculating subtotals, taxes, and eligibility points |
| Declarative | Describing results or rules to satisfy | An order is accepted if it is valid and paid |

OOP clarifies who owns data and who has permission to mutate it. Pure functions express calculations without depending on a database, clock, or network. Declarative specifications separate conditions to satisfy from how those conditions are executed.

Example order processing flow:

1. The application service loads the Order and pricing policy from repositories.
2. Pure functions calculate the discounted price and tax.
3. A declarative specification checks whether the order is eligible for payment.
4. The Order performs the state transition if the conditions hold.
5. The application service saves the Order and publishes events through an adapter.

Each part can use the appropriate style without forcing all logic into a single abstraction.

## 2. Distinguishing Stateful Objects from Calculation-Only Values

In OOP, not every object needs an identity or its own lifecycle.

- An Entity has a stable identity, such as an Order with an `orderId`.
- An Aggregate protects invariants within an update boundary, such as Order and OrderLine.
- A Value Object is defined by its value, such as Money, Address, or DateRange.
- A DTO carries data across API or persistence boundaries.
- A Service coordinates behavior that does not naturally belong to a single entity.
- A Specification represents a composable and evaluable condition.

Objects such as Money or DateRange are usually well-suited to immutability. When a calculation produces a new value, the old object remains unchanged:

~~~java
record Money(BigDecimal amount, Currency currency) {
    Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
    }

    Money plus(Money other) {
        requireSameCurrency(other);
        return new Money(amount.add(other.amount), currency);
    }

    int compareTo(Money other) {
        requireSameCurrency(other);
        return amount.compareTo(other.amount);
    }

    private void requireSameCurrency(Money other) {
        if (!currency.equals(other.currency())) {
            throw new IllegalArgumentException("Currency mismatch");
        }
    }
}
~~~

The `plus` method returns a new `Money`. It does not mutate the amount of the current object, making calculations easier to reason about and test.

Entities such as `Order` may change state, but mutations should be controlled through business-meaningful behaviors rather than allowing arbitrary field edits anywhere.

## 3. Functional Core and Imperative Shell

The functional core contains pure calculations and business rules. The imperative shell performs I/O, orchestration, and lifecycle management.

~~~mermaid
flowchart TD
    A[HTTP / Message / Scheduler] --> B[Application service]
    B --> C[Load entities and policy through ports]
    C --> D[Functional core]
    D --> E[Decision and calculated values]
    E --> F[Domain state transition]
    F --> G[Application service]
    G --> H[Repository / Event publisher / External API]
    H --> I[Database and other systems]
~~~

The functional core should receive preloaded data and return inspectable results. The imperative shell knows which database is used, where transactions begin, how retries work, and which adapter sends events.

Example:

~~~java
record CheckoutInput(
    OrderSnapshot order,
    PricingPolicy policy,
    Instant now
) {}

record CheckoutDecision(
    Money total,
    boolean accepted,
    List<String> reasons
) {}

CheckoutDecision decideCheckout(CheckoutInput input) {
    Money total = calculateTotal(input.order(), input.policy());
    List<String> reasons = validateOrder(input.order(), input.now());
    return new CheckoutDecision(
        total,
        reasons.isEmpty(),
        reasons
    );
}
~~~

The decision function does not load the Order itself, read the system clock, or write to a database. All data affecting the result is present in the input.

## 4. Designing Pure Functions for Business Logic

A pure function has two main properties:

1. Given the same inputs, it always returns the same output.
2. It produces no observable side effects such as mutating external state, writing files, making network calls, or changing shared variables.

A pure function may create new objects, throw exceptions according to defined rules, or return a result type. What matters is that the result depends solely on the inputs and calling the function does not alter the outside world.

Example:

~~~java
Money applyDiscount(Money subtotal, DiscountRate rate) {
    BigDecimal multiplier = BigDecimal.ONE.subtract(rate.value());
    return new Money(
        subtotal.amount().multiply(multiplier),
        subtotal.currency()
    );
}
~~~

This function is easy to test with many input values. No database, mock server, or waiting time is required.

By contrast, the following function is impure:

~~~java
Money currentPrice(Order order) {
    BigDecimal rate = remotePricingClient.fetchRate(order.customerId());
    return repository.loadSubtotal(order.id()).multiply(rate);
}
~~~

The result depends on the network and database. During testing, the result can change even when the `order` parameter is identical.

It can be split into two steps: the shell fetches `rate` and `subtotal`; the core receives those values and computes the result.

## 5. Passing Time, Randomness, and Environment as Inputs

Dependencies such as clocks, random generators, locales, timezones, and feature flags often make a function non-deterministic.

Instead of reading the current time inside the function:

~~~java
boolean isExpired(Instant expiresAt) {
    return Instant.now().isAfter(expiresAt);
}
~~~

Pass the evaluation timestamp explicitly:

~~~java
boolean isExpired(Instant expiresAt, Instant evaluatedAt) {
    return evaluatedAt.isAfter(expiresAt);
}
~~~

The application service reads the clock and passes the value:

~~~java
Instant now = clock.instant();
boolean expired = isExpired(token.expiresAt(), now);
~~~

A similar approach applies to randomness:

- The shell generates a seed or random value.
- The core receives that value and computes the result.
- Tests pass a fixed seed to reproduce cases reliably.

For locales or timezones, pass them explicitly if they can alter formatting results or business rules.

## 6. Placing Declarative Rules in the Domain Model

A specification describes a condition an object must satisfy. It can be an immutable object, a logic expression, or a structure compilable to a backend.

Example condition for whether an Order may be submitted:

~~~java
record OrderFacts(
    boolean customerActive,
    boolean addressVerified,
    Money total,
    Money creditLimit
) {}

boolean canSubmit(OrderFacts facts) {
    return facts.customerActive()
        && facts.addressVerified()
        && facts.total().compareTo(facts.creditLimit()) <= 0;
}
~~~

The `canSubmit` function is pure yet declarative: it describes validity conditions via a combined expression without orchestrating data loading or order submission.

When rules need reuse or flexible composition, the Specification pattern can be used:

~~~java
@FunctionalInterface
interface Specification<T> {
    boolean isSatisfiedBy(T candidate);

    default Specification<T> and(Specification<T> other) {
        return candidate ->
            isSatisfiedBy(candidate) && other.isSatisfiedBy(candidate);
    }

    default Specification<T> or(Specification<T> other) {
        return candidate ->
            isSatisfiedBy(candidate) || other.isSatisfiedBy(candidate);
    }

    default Specification<T> not() {
        return candidate -> !isSatisfiedBy(candidate);
    }
}
~~~

A Specification as a Java function can evaluate objects in memory. If the same rule needs to be translated to SQL, a structured representation such as an expression tree is needed; an arbitrary Java lambda does not automatically translate into SQL.

## 7. Separating Business Conditions from Data Access

A single rule may be used in multiple places:

- Validating a newly created Order.
- Filtering a list of Orders in memory.
- Generating a query for database filtering.
- Evaluating a policy in a rule engine.

However, sharing the same rule name does not guarantee every execution mechanism has identical semantics. You must define a shared contract for nulls, numeric types, timezones, collations, duplicates, and ordering.

For example, a Specification can have two adapters:

~~~text
OrderSpecification
    |-- In-memory evaluator
    |-- SQL expression translator
~~~

The in-memory evaluator runs over objects. The SQL translator generates predicates and binds parameters. Both must be tested against the same set of examples and the same properties.

If a node cannot be represented in SQL, the translator should report it as unsupported or move that filtering portion to a controlled post-processing step. Never silently drop a condition just to make the query run.

## 8. Do Not Turn Java Lambdas into Database Queries by Assumption

A lambda representing a comparison expression on `Order` is executable code inside the JVM. The database lacks the information needed to understand arbitrary lambdas already compiled into bytecode.

To support multiple backends, rules can be represented as an AST/IR:

~~~text
GreaterThan(
  Field("total.amount"),
  Parameter("limit")
)
~~~

From this representation:

- An evaluator can run over objects.
- A SQL backend can generate a predicate checking `total_amount` greater than a parameter.
- A DSL renderer can display the expression to operators.
- A validator can check fields and types before execution.

A shared representation requires a type system, null semantics, a function registry, and a list of operators supported by backends. Not every Java expression belongs to the translatable subset.

## 9. Using Java Stream as a Pure Transformation Layer

Java Stream fits data transformation pipelines well:

~~~java
List<Money> totals = orders.stream()
    .filter(Order::isSubmitted)
    .map(Order::total)
    .map(total -> applyDiscount(total, discountRate))
    .toList();
~~~

The pipeline above is easy to understand when transformations do not mutate shared objects and do not perform I/O inside lambdas.

Keep repository access outside the pipeline:

~~~java
List<Order> orders = orderRepository.findSubmitted(customerId);

List<OrderSummary> summaries = orders.stream()
    .map(order -> summarize(order, policy))
    .toList();
~~~

Avoid calling repositories or remote APIs inside `map`/`filter` per element. That can cause N+1 queries, unpredictable latency, and hard-to-control side effects.

### Lambdas Are Not Automatically Pure

The following snippet performs mutation:

~~~java
List<String> names = new ArrayList<>();
orders.stream().forEach(order -> names.add(order.customerName()));
~~~

This mutates an external collection. With a parallel stream, a shared mutable collection can also cause race conditions.

Use a collector instead:

~~~java
List<String> names = orders.stream()
    .map(Order::customerName)
    .toList();
~~~

Standard collectors let the engine manage accumulation and combining. If using a custom collector, ensure its supplier, accumulator, combiner, and characteristics obey the contract.

## 10. Keep Behavioral Entities, Use Snapshots for Calculations

An entity can hold invariants and state-transition behavior:

~~~java
final class Order {
    private final OrderId id;
    private OrderStatus status;
    private Money total;

    void markPaid(PaymentReceipt receipt) {
        if (status != OrderStatus.AWAITING_PAYMENT) {
            throw new IllegalStateException("Order is not awaiting payment");
        }
        if (!receipt.amount().equals(total)) {
            throw new IllegalArgumentException("Payment amount mismatch");
        }
        status = OrderStatus.PAID;
    }
}
~~~

A pure function can determine whether a receipt is valid based on an `Order` snapshot, while the state transition remains on the entity or aggregate so invariants are protected where state is owned.

A snapshot is immutable data created for calculations:

~~~java
record OrderSnapshot(
    OrderId id,
    OrderStatus status,
    Money total,
    CustomerId customerId
) {}
~~~

The application service can extract a snapshot from the entity, pass it to the core to compute a decision, and then instruct the entity to perform the corresponding transition.

Do not let the core hold references to mutable entities and mutate them silently. That obscures the boundary between calculation and state transitions.

## 11. Application Services Orchestrate, Domain Objects Protect Invariants

An application service typically executes this sequence:

1. Open a transaction or define the transaction boundary.
2. Load entities and required data through ports.
3. Call pure functions or specifications to compute a decision.
4. Invoke domain behavior to update state.
5. Save changes.
6. Record events or commands via a consistent mechanism.

Example:

~~~java
final class SubmitOrderService {
    private final OrderRepository orders;
    private final CustomerQuery customers;
    private final PricingPolicyRepository policies;
    private final CreditLimitPort creditLimits;
    private final Clock clock;

    SubmitOrderService(
            OrderRepository orders,
            CustomerQuery customers,
            PricingPolicyRepository policies,
            CreditLimitPort creditLimits,
            Clock clock) {
        this.orders = orders;
        this.customers = customers;
        this.policies = policies;
        this.creditLimits = creditLimits;
        this.clock = clock;
    }

    SubmitResult submit(OrderId id) {
        Order order = orders.getRequired(id);
        CustomerSnapshot customer = customers.getSnapshot(order.customerId());
        PricingPolicy policy = policies.currentFor(order.customerId());
        Money limit = creditLimits.currentFor(customer.id());

        SubmitDecision decision = decideSubmit(new SubmitInput(
            order.snapshot(), customer, policy, limit, clock.instant()));

        if (!decision.accepted()) {
            return SubmitResult.rejected(decision.violations());
        }

        order.submit(decision.total());
        orders.save(order);
        return SubmitResult.accepted(order.id());
    }
}
~~~

This illustrates responsibility separation. In a real application, transactions are typically managed by a framework or a decorator at the application boundary. The key rule is that the application service orchestrates, while invariants belong to domain objects or domain services.

## 12. Ports and Adapters Isolate Side Effects

A port is an interface describing a capability the application needs. An adapter connects that interface to a specific database, message broker, or API.

~~~mermaid
flowchart LR
    A[HTTP adapter] --> B[Application service]
    B --> C[Domain model and pure functions]
    B --> D[Repository port]
    B --> E[Payment port]
    D --> F[SQL adapter]
    E --> G[Payment API adapter]
~~~

The application service depends on the port without needing to know whether the repository uses JDBC, JPA, or another database.

Benefits:

- The core does not depend on frameworks.
- Tests can pass data directly to pure functions.
- Adapters can be contract-tested independently.
- Changing databases does not alter business rules.
- Side effects are concentrated at a few clear boundaries.

Do not create an interface for every class just because you can. A port has value when it establishes a real boundary of change, ownership, or testing.

## 13. Distinguishing Domain Services and Application Services

These two service types are often conflated:

| Type | Responsibility | Example |
|---|---|---|
| Domain service | Business rules that do not naturally belong to a single entity | Computing fee allocation across multiple accounts |
| Application service | Orchestrating use cases and I/O | Loading accounts, calling a domain service, saving results |

A domain service can be a pure function if it only computes from passed-in data. If it needs to access external systems, move data retrieval to a port or the application layer.

Example domain service:

~~~java
Allocation allocateFee(
    List<AccountSnapshot> accounts,
    Money fee
) {
    // Allocate by weights and rounding rules.
}
~~~

The application service loads the accounts, calls `allocateFee`, and saves the allocation. As a result, the allocation algorithm is not tied to the database.

## 14. Integrating with Repositories Without Leaking Persistence

A repository is the boundary between the domain/application and persistence. Two common patterns exist:

- The repository returns entities or aggregates so the domain continues protecting invariants.
- A query port returns immutable projections/snapshots for read and calculation tasks.

Avoid passing persistence entities with lazy relationships into the pure core. Accessing a field may trigger hidden queries, depend on an active transaction, or throw exceptions once the session has closed.

For reporting queries, projections are usually a better fit:

~~~java
record OrderRow(
    OrderId id,
    CustomerId customerId,
    Money total,
    OrderStatus status
) {}
~~~

A query adapter can fetch the needed columns and return `OrderRow`. The core computes over the projection without knowing about the ORM or database schema.

## 15. Separating Read Models and Write Models When Needed

The command path and query path have different requirements:

- The write model must protect invariants and execute transitions.
- The read model must return data shaped for queries, reports, or projections.

Not every application needs CQRS, but distinguishing these two needs avoids using mutable entities for every read operation.

Examples:

- Submitting an order loads the aggregate to validate and mutate state.
- A revenue report uses SQL projections and pure aggregation functions.
- A dashboard may read from a materialized view or read replica.

Read models can be optimized independently, provided contracts and consistency expectations are explicitly published.

## 16. Side Effects Must Live at the Orchestration Boundary

A pure function should return what needs to be done instead of performing the action itself:

~~~java
record PaymentCommand(
    OrderId orderId,
    Money amount,
    PaymentAttemptId attemptId,
    String idempotencyKey
) {}

PaymentCommand createPaymentCommand(
        OrderSnapshot order,
        PaymentAttemptId attemptId) {
    return new PaymentCommand(
        order.id(),
        order.total(),
        attemptId,
        "pay-" + attemptId.value()
    );
}
~~~

The application service dispatches the command via `PaymentPort`. The idempotency key should identify a specific payment operation; using only the order ID may be insufficient if an order is allowed multiple payment attempts. The command-creation function can be tested independently; the adapter handles networking, timeouts, and error mapping.

If an external API may process a request whose response is lost, retries can duplicate the effect. The idempotency key must be stable for the same business operation and either supported by the external system or guarded by corresponding state persistence.

## 17. Transactions and Events When Combining OOP with Pure Functions

Pure functions do not start transactions themselves. Transactions belong to the application/persistence boundary.

A use case may need to:

- Change aggregate state.
- Write an outbox event.
- Commit both in the same transaction.
- Have a publisher send the event after commit.

~~~mermaid
sequenceDiagram
    participant App as Application service
    participant Core as Pure decision
    participant DB as Database
    participant Pub as Event publisher
    App->>DB: Load aggregate
    DB-->>App: Entity snapshot
    App->>Core: Evaluate rule and calculate
    Core-->>App: Decision
    App->>DB: Update aggregate and insert outbox
    DB-->>App: Commit
    Pub->>DB: Read outbox
    Pub-->>Pub: Publish event
~~~

Writing to the outbox in the same transaction prevents a state where the database has committed without a durable record of the event to publish. The publisher may send duplicates on retry; consumers must still handle events idempotently.

## 18. Using Result or Explicit Error Types

Pure functions can represent invalid outcomes via exceptions or an explicit result type. For expected business errors, `Result`/`Either` often clarifies the possibilities:

~~~java
sealed interface SubmitResult {
    record Accepted(OrderId id) implements SubmitResult {}
    record Rejected(List<RuleViolation> violations)
        implements SubmitResult {}
}
~~~

The application service can handle each branch:

- `Accepted`: perform the transition and persist.
- `Rejected`: return validation errors to the caller.
- Infrastructure failure: handle retries, timeouts, or system errors at the adapter/application boundary.

Do not collapse every error into boolean `false`. A `false` result fails to distinguish a business rule violation, missing data, or a database failure.

## 19. Keeping Semantics Consistent Between Java and SQL

When the same rule runs in both the JVM and the database, pay attention to differences:

- SQL has `TRUE`, `FALSE`, and `UNKNOWN` due to `NULL`; Java `boolean` only has `true`/`false` unless nullable `Boolean` is used.
- SQL has bag semantics; Stream may preserve duplicates and encounter order.
- Collation and case sensitivity may differ between the database and Java.
- Decimal scale, rounding, and floating-point behavior may differ.
- Timezone and timestamp precision may differ.
- String comparison, Unicode normalization, and null ordering depend on the environment.

Example negated condition:

~~~sql
NOT (country_code = 'VN')
~~~

does not select rows where `country_code` is `NULL` because the expression evaluates to `UNKNOWN`. If a Java evaluator treats `null` as not equal to `'VN'` and returns `true`, the two backends are not equivalent.

Solutions:

1. Define shared semantics in the contract.
2. Use a typed expression/IR instead of arbitrary lambdas.
3. Specify null policies and conversions.
4. Run differential tests on the same data.
5. Reject any backend that cannot preserve the semantics.

## 20. Testing Pure Functions and Object-Oriented Models

Pure functions can be tested directly by input/output:

~~~java
@Test
void appliesTenPercentDiscount() {
    Money result = applyDiscount(
        money("100.00", "USD"),
        discountRate("0.10")
    );

    assertThat(result).isEqualTo(money("90.00", "USD"));
}
~~~

For entities, test behaviors and invariants:

~~~java
@Test
void cannotPayAnOrderTwice() {
    Order order = awaitingPaymentOrder();
    order.markPaid(validReceiptFor(order));

    assertThatThrownBy(() ->
        order.markPaid(validReceiptFor(order))
    ).isInstanceOf(IllegalStateException.class);
}
~~~

For application services, verify the use case through ports:

- Reads the right aggregate.
- Calls the core with the required data.
- Does not save when the decision is rejected.
- Saves the transition when valid.
- Writes the outbox within the same transaction boundary.

For adapters, run contract tests against real databases/APIs or test containers when infrastructure semantics matter.

## 21. Property-Based and Differential Tests for Shared Rules

A rule can be checked over many inputs:

- Allocated totals must equal the original total within the rounding policy.
- Discounts must not produce negative prices if policy forbids it.
- Adding a filter with `AND` must not expand the result set.
- Round-trip DTO conversions preserve contract-required fields.

If you have both a Java evaluator and a SQL backend, run the same fixtures through both and compare according to the contract. Specifically generate data containing `NULL`s, duplicates, decimal boundaries, and timezone boundaries.

The reference evaluator should be independent from the SQL translator. If both share a buggy helper function, differential tests will not catch discrepancies.

## 22. Performance: Do Not Let Abstractions Create N+1 Queries or Excessive Copying

Separating core and shell clarifies boundaries, but poor design can introduce overhead:

- Loading entities one by one inside a loop instead of batching.
- Mapping through multiple unnecessary intermediate DTOs.
- Allocating too many temporary objects in large pipelines.
- Running rules over all data in the JVM when the database can filter safely.
- Calling remote services inside lambdas.

Guidelines:

- Push SQL-translatable predicates down to the database.
- Load only the columns or aggregates needed.
- Batch I/O and avoid N+1 queries.
- Keep pure calculations small enough to profile easily.
- Measure on representative data before optimizing.
- Never sacrifice semantics for a faster query.

## 23. Concurrency and Object Lifecycles

Pure functions are easy to run concurrently because they do not mutate shared state. However, they can still be thread-unsafe if inputs reference mutable objects modified by another thread during calculation.

With OOP:

- Aggregates are typically updated inside transactions or via concurrency control.
- Immutable value objects can be shared safely.
- Singleton services should be stateless or hold only thread-safe dependencies.
- Never store request-scoped data in fields of a shared service.
- When using parallel streams, avoid side effects on shared collections or entities.

If two requests update the same aggregate concurrently, optimistic locking, version checks, or appropriate serialization mechanisms are required. Pure functions only make calculations deterministic; they do not resolve database write conflicts by themselves.

## 24. Evolving Legacy Systems One Boundary at a Time

You do not need to rewrite an OOP application to introduce pure functions. You can evolve incrementally:

1. Pick one business calculation currently mixed with I/O.
2. List all data that calculation needs.
3. Create explicit input/output types.
4. Move the calculation logic into a pure function.
5. Let the application service continue loading data and saving results.
6. Write tests for the new function and keep regression tests for the use case.
7. Once stable, extract a specification or expression tree if multiple backends are needed.

Before:

~~~java
void submit(OrderId id) {
    Order order = repository.get(id);
    Money tax = taxClient.calculate(order);
    if (order.total().plus(tax).compareTo(limitService.limit()) > 0) {
        throw new OrderRejectedException();
    }
    order.markSubmitted();
    repository.save(order);
}
~~~

After extraction:

~~~java
record LimitDecision(Money total, boolean accepted) {}

LimitDecision decideSubmit(
    OrderSnapshot order,
    Money tax,
    Money limit
) {
    Money total = order.total().plus(tax);
    boolean accepted = total.compareTo(limit) <= 0;
    return new LimitDecision(total, accepted);
}
~~~

The application service still loads the order, fetches `tax` and `limit`, calls `decideSubmit`, and tells the entity to transition state and save. The calculation part can now be tested without mocking the tax client or repository.

## 25. Anti-Patterns When Combining Styles

| Anti-pattern | Problem | Improvement |
|---|---|---|
| Entity directly calls an HTTP client | Domain depends on infrastructure and is hard to reproduce | Move I/O out to application ports |
| Pure function reads the system clock | Same inputs can return different results | Pass the evaluation timestamp in |
| Stream lambda writes to database | Side effects and N+1 queries are hard to control | Batch I/O in the shell |
| Every object is mutable | Hard to share and enforce invariants | Use immutable value objects |
| Every object is a record | Can strip entities of identity and behavior | Choose types according to domain roles |
| Using Specification lambdas to generate SQL | JVM lambdas are not expression trees | Use a typed AST/IR |
| Application service contains all rules | Rules are hard to reuse and test | Move calculations to core/domain |
| Domain service manages transactions and networking | Mixes policy with orchestration | Separate domain and application layers |
| Repository returns ORM entities for every query | Lazy loading and schema leak into core | Use projections for read paths |
| Core silently mutates mutable entities | Side effects are hidden | Return a decision and invoke transitions explicitly |
| Catching all exceptions and returning false | Loses root-cause information | Distinguish rejections from infrastructure failures |
| Retrying non-idempotent commands | Can create duplicate effects | Use idempotency keys and deduplication |

## 26. End-to-End Example: Submitting an Order

Suppose the order submission use case needs to:

- Verify the customer is active.
- Verify the shipping address is verified.
- Calculate discount and tax.
- Validate against credit limit.
- Transition Order to `SUBMITTED`.
- Save Order and record an event.

### Domain Types

~~~java
record SubmitInput(
    OrderSnapshot order,
    CustomerSnapshot customer,
    PricingPolicy pricing,
    Money creditLimit,
    Instant evaluatedAt
) {}

record SubmitDecision(
    Money total,
    List<String> violations
) {
    boolean accepted() {
        return violations.isEmpty();
    }
}
~~~

### Pure Decision Function

~~~java
SubmitDecision decideSubmit(SubmitInput input) {
    List<String> violations = new ArrayList<>();

    if (!input.customer().active()) {
        violations.add("CUSTOMER_INACTIVE");
    }
    if (!input.customer().addressVerified()) {
        violations.add("ADDRESS_NOT_VERIFIED");
    }

    Money discounted = applyDiscount(
        input.order().subtotal(),
        input.pricing().discountRate()
    );
    Money total = addTax(discounted, input.pricing().taxRate());

    if (total.compareTo(input.creditLimit()) > 0) {
        violations.add("CREDIT_LIMIT_EXCEEDED");
    }

    return new SubmitDecision(total, List.copyOf(violations));
}
~~~

In a real implementation, helpers must enforce matching currencies, rounding policies, and no input mutation. If `evaluatedAt` participates in expiration rules, the function uses that value instead of reading the clock.

### Application Orchestration

~~~java
SubmitResult submit(OrderId id) {
    Order order = orders.getRequired(id);
    CustomerSnapshot customer = customers.getSnapshot(order.customerId());
    PricingPolicy pricing = pricingPolicies.currentFor(customer.id());
    Money limit = creditLimits.currentFor(customer.id());

    SubmitDecision decision = decideSubmit(
        new SubmitInput(
            order.snapshot(),
            customer,
            pricing,
            limit,
            clock.instant()
        )
    );

    if (!decision.accepted()) {
        return SubmitResult.rejected(decision.violations());
    }

    order.submit(decision.total());
    orders.save(order);
    outbox.append(OrderSubmitted.from(order));
    return SubmitResult.accepted(order.id());
}
~~~

A transaction wraps updating the `Order` and writing to the outbox. If a payment provider must be called, the application service creates a command and orchestrates it through a port using the proper workflow; do not make network calls from `decideSubmit`.

### Corresponding Test Suite

1. Unit tests for `applyDiscount`, `addTax`, and `decideSubmit`.
2. Property tests for invariants involving money and limits.
3. Domain tests for `Order` transitions and invalid states.
4. Application tests verifying port calls and accepted/rejected branches.
5. Integration tests verifying `Order` and outbox commit together.
6. Contract tests for repository and event publisher adapters.
7. Differential tests if the same specification runs on both a Java evaluator and a SQL backend.

## 27. Boundary Design Checklist

When combining OOP, pure functions, and declarative specifications, ask:

1. Which entity or aggregate owns the invariants?
2. Which values should be immutable value objects?
3. Which calculations can receive all inputs and become pure functions?
4. Are clocks, randomness, environment settings, and feature flags passed explicitly?
5. Which rules should be expressed as Specifications or expression trees?
6. Does the same rule need to run over objects and SQL?
7. If multiple backends exist, are `NULL`, arithmetic, and ordering semantics unified?
8. Does the application service clearly establish transaction and I/O boundaries?
9. Does the repository return entities or projections appropriate for the use case?
10. Do side effects have idempotency and retry policies?
11. Do tests separate unit, domain, application, and adapter contract layers?
12. Are there any N+1 queries or remote calls inside pipelines?
13. Do shared objects hold mutable state that could cause race conditions?
14. Can individual use cases evolve without rewriting the entire system?

## 28. Connection to Declarative Programming

Declarative programming describes the results, conditions, or target state to achieve. OOP organizes data with identity, invariants, and behavior. Pure functions perform deterministic calculations on provided data. The application layer connects these three parts to persistence, networking, transactions, and events.

| Component | Role in the System |
|---|---|
| Declarative specification | Describes conditions or policies |
| Pure function | Evaluates and computes results from explicit inputs |
| Entity/aggregate | Owns identity, state, and invariants |
| Value object | Represents immutable values |
| Application service | Orchestrates use cases and transactions |
| Port/adapter | Isolates databases, APIs, and message brokers |
| Test suite | Verifies rules, transitions, and integration |

An effective combination does not come from using as many patterns as possible. It comes from placing state, calculations, specifications, and side effects at the right boundaries. When boundaries are clear, business rules can be tested independently, the domain model still protects invariants, and infrastructure can change without forcing a rewrite of the computation logic.

## 29. Self-Check Questions

An order management system currently uses OOP with an ORM, application services, and some Stream pipelines. Pricing, eligibility, and limit-checking rules are currently mixed with database queries and external API calls.

Propose how to integrate pure functions and declarative specifications:

- Identify entities, aggregates, and value objects.
- Choose one calculation to extract into a pure function.
- Design input/output snapshots for the calculation.
- Express eligibility conditions using a Specification.
- Explain when an AST/IR is needed to translate rules to SQL.
- Place repositories, clocks, and external APIs at the proper boundaries.
- Define the transaction boundary when updating an Order and recording an event.
- Design idempotency for a retried external command.
- Choose tests for the core, domain transitions, application service, and adapters.
- Plan how to refactor one use case at a time without rewriting the entire application.

Then explain:

- Why are OOP and pure functions not mutually exclusive?
- When should a rule be an entity method, a domain service, or a pure function?
- Why do Stream lambdas not automatically become SQL?
- How do you preserve identical semantics between a Java evaluator and a database?
- Why should clocks and randomness be passed into calculations?
- When do immutable value objects make concurrency safe?
- Why should application services own orchestration and transactions?
- How do you separate side effects while still ensuring business consistency?

OOP organizes who owns state; pure functions clarify how calculations work; declarative specifications express conditions to satisfy. Connecting them across clear boundaries allows the application to evolve piecemeal while preserving correctness and testability.
