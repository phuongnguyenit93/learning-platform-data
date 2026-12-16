# Distinguishing Enterprise Business Rules from Application-Specific Business Rules

## 1. The problem to solve: not every rule belongs to the same layer

A sales system may have to satisfy two requirements at the same time:

1. **Rule A:** The total discount on an order must not exceed 20% of the merchandise value, regardless of whether the order is created on the website, the mobile app, or in-store.
2. **Rule B:** In the **website** checkout quote flow, the customer must have a confirmed shipping address before the system displays the final total.

Both are business-related, yet they differ in **scope of applicability** and **reasons to change**. If Rule A is only checked in the web controller, a partner order import job could create invalid data. Conversely, if Rule B is hardcoded into the `Order` entity, other flows such as counter sales could be forced to provide a "web shipping address" even when inappropriate.

In **Clean Architecture**, this distinction is typically expressed through two levels of policy:

- **Enterprise Business Rules** — enterprise-wide business rules, typically protected inside **Entities / Domain**.
- **Application Business Rules** — business rules specific to an application or use case, typically organized inside **Use Cases / Application**.

This lesson belongs to the **Policies and Layers** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE` module. The goal is to place business policies where they can remain independent of UI, databases, and frameworks according to the **Dependency Rule**, and from there design entities, use cases, boundaries, adapters, composition roots, and tests at the appropriate level.

**Expected outcome:** After this lesson, you will be able to determine whether a rule belongs in domain or application, justify the choice based on scope of applicability, write code examples separating the two layers, spot misplaced rules, and re-evaluate when requirements change.

## 2. What are Enterprise Business Rules?

**Enterprise business rules** describe policies, constraints, or calculations that are meaningful to the **core business essence**, relatively independent of any specific application, screen, storage technology, or control flow.

Examples:

- An order must not have a negative total.
- A discount must not exceed the maximum allowed by sales policy.
- A refund cannot exceed the eligible refundable amount under business rules.
- Remaining credit limit must be sufficient to approve a new credit extension.

**The key point is not whether "the rule is currently called by multiple applications."** A new product with only one interface can still carry core policies, such as "cannot refund more than the amount collected." We protect that policy because **it must hold true across every applicable business context**, even when the product gains additional access channels.

### 2.1. Where do enterprise policies live?

In the Clean Architecture model, the **Entities** layer carries these rules conceptually. When implemented in code, they can be distributed appropriately across:

- **Entity:** an object with identity and a business lifecycle that protects its own invariants; for example, `Order` rejects negative amounts.
- **Value Object:** a value with its own structure and validity rules, such as `Money`, `DiscountRate`.
- **Domain Service or Domain Policy:** a pure policy involving multiple entities or not naturally belonging to a single entity's responsibility, such as calculating the maximum discount based on product category and membership tier.

Therefore, "enterprise rules live in Entity" is a **statement about policy level**, not a mandate to cram every rule into one giant entity class.

### 2.2. Desirable characteristics

A good domain policy typically:

1. Is expressed in business terms: "credit limit", "order", "refund amount" rather than "HTTP 400", "`orders` table", or "JPA entity".
2. Can be tested with business data and behavior without starting a web server or database.
3. Is enforced consistently across every flow where that policy applies.
4. Changes when **the actual business policy changes**, not merely because a UI or ORM changes.

"Does not depend on the database" should not be conflated with "does not need data." The domain can still receive data that the use case retrieved from outside via a port. What must be avoided is **the domain importing SQL drivers or calling a framework directly to fetch data**.

## 3. What are Application Business Rules?

**Application-specific business rules** orchestrate how a user's goal is carried out in the system: which step runs first, what data is needed, which domain policies to invoke, which processing branch to take, and when to request persistence or send results.

Examples:

- In the website checkout flow, a shipping address must be confirmed before displaying the final quote.
- When a staff member executes the "approve refund" task, the application must look up the request, check action permissions, run the refund policy, and save the result.
- In the CSV order import use case, the application collects valid rows, records per-row errors, and requests order creation through the domain.
- In the send-quote feature, the application gathers the required data, calculates the price according to domain policy, and passes the result to the output boundary.

**An application business rule is still a rule with business meaning**, not all infrastructure code. It describes the goal and workflow of a use case, whereas SQL statements, JSON serialization, or UI callbacks belong to **adapters/frameworks**.

### 3.1. What does a use case typically handle?

- Receiving an HTTP-independent request model tied to an action: `QuoteCheckoutRequest`, `ApproveRefundCommand`.
- Validating input conditions and preconditions of the **use case**.
- Calling input/output ports to retrieve information or trigger external effects.
- Using entities, value objects, and domain services to apply **core rules**.
- Orchestrating outcomes, errors, execution order, and application-level transaction boundaries where appropriate.
- Returning a response model or invoking an output boundary without directly depending on `HttpServletResponse`, `Express.Response`, or ORM data types.

A use case should not become a place that duplicates every domain calculation. If the same calculation is copied across five use cases, ask whether it is actually a shared domain policy.

### 3.2. "Application-specific" does not mean "for a single UI only"

A `PlaceOrder` use case can serve a REST API, a CLI, and a mobile app. "Application-specific" here emphasizes **goal and workflow**, not that the use case is bound to one screen. In this lesson's example, the address confirmation requirement is a rule of the **web checkout quote flow** as stated in the premise; an in-store counter checkout use case can have a different workflow.

## 4. Comparing the two rule levels

| Question | Enterprise Business Rules (Domain / Entities) | Application-Specific Rules (Application / Use Cases) |
| --- | --- | --- |
| What does it answer? | "What must be true about the business?" | "Through what workflow does the system achieve this goal?" |
| Scope of applicability | Across channels and use cases where the policy applies | Specific to an action, business flow, or application |
| When does it change? | When business policy or the business model changes | When workflow, step order, or use case operating conditions change |
| Typical objects | `Order`, `Money`, `CreditLimitPolicy` | `QuoteWebCheckout`, `ApproveRefund`, `ImportOrders` |
| Allowed dependencies | Domain types and appropriate pure contracts | Domain, application ports, and use case request/response models |
| Should not depend on | Controllers, UI, ORM, database drivers, containers | Controllers, SQL schemas, HTTP request/response, specific vendor SDKs |
| Testing focus | Invariants, calculations, and edge cases | Orchestration branches, port contracts, ordering, and outcomes |
| Example | Discount on an order must not exceed 20% of subtotal | Web quote requires a confirmed shipping address |

A rule can **change levels** when its business scope changes. If the enterprise decides that *every* channel must confirm a shipping address before placing an order, that condition should no longer remain locked inside a web use case; consider moving the corresponding policy into the domain or a shared domain policy, while each use case remains responsible for retrieving the information and invoking that policy. The exact decision depends on semantics and bounded contexts, not merely on class names.

## 5. Layer relationships and the Dependency Rule

Clean Architecture organizes code by **dependency direction**: parts containing more stable policies do not know about details on the outside.

```mermaid
flowchart TB
    subgraph Outside["Interface Adapters / Frameworks & Drivers"]
      HTTP["Web Controller"]
      JDBC["SQL Order Adapter"]
      ADDRESS["Address Adapter"]
    end
    subgraph App["Application / Use Cases"]
      QUOTE["QuoteWebCheckout"]
      ORDERS["OrderReader (port)"]
      STATUS["AddressStatus (port)"]
    end
    subgraph Core["Entities / Domain"]
      ORDER["Order: discount limit ≤ 20%"]
    end

    HTTP -->|"calls"| QUOTE
    QUOTE -->|"uses"| ORDER
    QUOTE -->|"references"| ORDERS
    QUOTE -->|"references"| STATUS
    JDBC -.->|"implements"| ORDERS
    ADDRESS -.->|"implements"| STATUS
```

**Source-level import direction**:

```text
web adapter ---------> application/use case ---------> domain/entity
SQL adapter ---------> application/port -------------> domain types
address adapter -----> application/port
composition root ----> application + adapters (to wire objects)
```

At runtime, the use case may call `OrderReader` and the injected instance is actually `SqlOrderReader`. That does not violate the Dependency Rule because **the use case only knows the inner contract**, while the adapter depends on that contract.

This gives each layer its own reason to change:

- Changing the global discount threshold: update the domain policy and corresponding tests.
- Changing the address confirmation order during web quote: update the web use case and tests for that flow.
- Changing database tables or migrating PostgreSQL to another source: update the data adapter and its integration tests, provided the port contract still holds.
- Switching from REST to GraphQL: update the input adapter and wiring; the domain usually remains unchanged.

No boundary guarantees that every database change will touch only a single adapter. If a new data source cannot meet the consistency or latency the use case requires, the contract and workflow must be re-evaluated intentionally.

## 6. End-to-end example: discount policy and checkout quote flow

Business premise:

> For every order, the discount amount must be non-negative and must not exceed **20% of the pre-discount subtotal**. This policy applies across all channels. Specifically, the website checkout quote screen requires confirming the customer's shipping address before displaying the amount due.

We separate:

- **Domain:** `Order` protects the discount invariant and computes the amount due.
- **Application:** `QuoteWebCheckout` checks the web flow's precondition, loads the customer's order, and asks the entity to compute the amount.
- **Ports:** `OrderReader` and `AddressStatus` express only the use case's data-reading needs.
- **Adapters:** SQL or external APIs implement the ports; the HTTP controller converts the request into an input model and converts the result into JSON.
- **Composition root:** instantiates adapters and passes them into the use case; a framework may wire them via a DI container, though it is not required.

### 6.1. Domain: invariants that always hold

The following Java snippets use Java 17+ syntax. Each code block has a corresponding file comment so learners can see package boundaries; these are design examples, and actual database connectivity is implemented separately.

```java
// example/domain/Order.java
package example.domain;

public final class Order {
    private final String id;
    private final long subtotalVnd;
    private final long discountVnd;

    public Order(String id, long subtotalVnd, long discountVnd) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Invalid order ID");
        }
        if (subtotalVnd < 0 || discountVnd < 0) {
            throw new IllegalArgumentException("Subtotal/discount must be non-negative");
        }
        // Exact 20% of integer VND; integer division rounds down.
        if (discountVnd > subtotalVnd / 5) {
            throw new IllegalArgumentException("Discount exceeds 20%");
        }
        this.id = id;
        this.subtotalVnd = subtotalVnd;
        this.discountVnd = discountVnd;
    }

    public String id() {
        return id;
    }

    public long amountDueVnd() {
        return subtotalVnd - discountVnd;
    }
}
```

**Why is this an enterprise business rule?** Whether an order is loaded from the database, created at the counter, or received from a partner API, the `Order` model always rejects the state "discount exceeds 20%." `Order` knows nothing about the checkout screen, HTTP concepts, or `DataSource`; those details are irrelevant to an order's validity conditions.

This is a simplified example using **integer VND**. When a system handles multiple currencies, taxes, partial refunds, or complex rounding policies, `Money`/`Percentage` and dedicated domain services should be used. One should not implicitly assume `long` is the right monetary model for every business case. Invariants must also be protected during entity updates, not only in the example constructor path.

### 6.2. Application: defining data needs via ports

```java
// example/application/OrderReader.java
package example.application;

import example.domain.Order;
import java.util.Optional;

@FunctionalInterface
public interface OrderReader {
    Optional<Order> findForCustomer(String orderId, String customerId);
}
```

```java
// example/application/AddressStatus.java
package example.application;

@FunctionalInterface
public interface AddressStatus {
    boolean hasConfirmedShippingAddress(String customerId);
}
```

Both interfaces express the use case's needs, **not** specific APIs of JDBC, JPA, REST, or an address service. `OrderReader.findForCustomer` returns the order belonging to the requested customer; the adapter is responsible for enforcing that criterion when reading data. In a real system, principal authentication and access control must be enforced at a trusted boundary, rather than trusting a self-declared `customerId` from the client.

### 6.3. Application: a use case with its own rules

```java
// example/application/QuoteWebCheckout.java
package example.application;

import example.domain.Order;
import java.util.Objects;

public final class QuoteWebCheckout {
    private final OrderReader orders;
    private final AddressStatus addresses;

    public record Request(String orderId, String customerId) {}
    public record Quote(String orderId, long amountDueVnd) {}

    public QuoteWebCheckout(OrderReader orders, AddressStatus addresses) {
        this.orders = Objects.requireNonNull(orders, "orders");
        this.addresses = Objects.requireNonNull(addresses, "addresses");
    }

    public Quote execute(Request request) {
        Objects.requireNonNull(request, "request");
        if (request.orderId() == null || request.orderId().isBlank()
                || request.customerId() == null || request.customerId().isBlank()) {
            throw new IllegalArgumentException("Missing order/customer ID");
        }

        // Application rule specific to the web checkout quote flow.
        if (!addresses.hasConfirmedShippingAddress(request.customerId())) {
            throw new IllegalStateException("Shipping address confirmation required");
        }

        Order order = orders.findForCustomer(
                request.orderId(), request.customerId())
                .orElseThrow(() -> new IllegalArgumentException(
                        "Customer order not found"));

        // Do not recalculate the discount rule inside the use case.
        return new Quote(order.id(), order.amountDueVnd());
    }
}
```

The decisions are cleanly separated:

1. **The "valid order" condition** lives in `Order`, applying across all channels.
2. **The "address must be confirmed before web quote" condition** lives in `QuoteWebCheckout`, orchestrating this specific use case's flow.
3. **How the address is checked and how the order is found** are delegated through ports; adapters decide whether to query SQL, call an API, or read from cache.
4. **The HTTP response format** is decided by the controller/presenter; `Quote` is neither JSON nor a web framework object.

An in-store counter app could have `QuoteCounterSale` that does not use `AddressStatus` yet still uses `Order` and **cannot create an order violating the discount limit**. Two use cases do not need to share every step just because they share the domain.

### 6.4. Adapters and composition root: details on the outside

In the outer layer, we can implement the ports:

```java
// Illustrates responsibilities; omits SQL/HTTP implementation.
final class SqlOrderReader implements OrderReader {
    // Depends on DataSource/ORM; returns domain Order.
    // findForCustomer(...) queries the exact order belonging to the authenticated customer.
}

final class AddressApiAdapter implements AddressStatus {
    // Calls the address service or trusted data source;
    // translates the result into the boolean of the application contract.
}
```

This illustrative snippet is **not intended to compile standalone**: interface methods and data-access details must be implemented for real. Its role is to show that **adapters depend on ports**, while ports know nothing of adapter implementations.

The composition root wires components using Dependency Injection:

```java
// Bootstrap/composition root in the outer layer; adapters are already instantiated.
OrderReader orderReader = /* SQL adapter */;
AddressStatus addressStatus = /* API or database adapter */;
QuoteWebCheckout quote = new QuoteWebCheckout(orderReader, addressStatus);
```

If using Spring or another IoC container, the container can perform the wiring instead of direct instantiation statements. Whether using manual DI or a container, **the use case's dependencies remain only `OrderReader` and `AddressStatus`**. The framework should not decide the discount policy.

### 6.5. Mapping runtime flow against layers

```mermaid
sequenceDiagram
    participant Web as Web controller
    participant UC as QuoteWebCheckout
    participant A as AddressStatus port
    participant R as OrderReader port
    participant E as Order entity
    Web->>UC: execute(orderId, authenticated customerId)
    UC->>A: hasConfirmedShippingAddress(customerId)
    A-->>UC: true
    UC->>R: findForCustomer(orderId, customerId)
    R-->>UC: Order
    UC->>E: amountDueVnd()
    E-->>UC: Discounted amount
    UC-->>Web: Quote
```

This is a **runtime call diagram**. At execution time, calls through ports are dispatched to concrete adapters. That does not mean the application imports adapters: **flow of control and source-code dependency direction are two different concepts**.

## 7. Testing at both policy levels

Proper layer separation lets you test each kind of rule without booting the entire system.

### 7.1. Unit testing domain invariants

```java
// example/domain/OrderTest.java — JUnit 5
package example.domain;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OrderTest {
    @Test
    void acceptsMaximumAllowedDiscount() {
        var order = new Order("O-1", 100_000L, 20_000L);
        assertEquals(80_000L, order.amountDueVnd());
    }

    @Test
    void rejectsDiscountAboveEnterpriseLimit() {
        assertThrows(IllegalArgumentException.class,
                () -> new Order("O-2", 100_000L, 20_001L));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> new Order("O-3", -1L, 0L));
    }
}
```

These tests verify the **enterprise discount policy**. They know nothing about the website, shipping addresses, or SQL.

### 7.2. Unit testing use case orchestration rules

```java
// example/application/QuoteWebCheckoutTest.java — JUnit 5
package example.application;

import example.domain.Order;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class QuoteWebCheckoutTest {
    @Test
    void returnsQuoteWhenAddressIsConfirmed() {
        OrderReader fakeOrders = (orderId, customerId) ->
                Optional.of(new Order("O-1", 100_000L, 10_000L));
        AddressStatus confirmed = customerId -> true;
        var useCase = new QuoteWebCheckout(fakeOrders, confirmed);

        var result = useCase.execute(
                new QuoteWebCheckout.Request("O-1", "C-1"));

        assertEquals("O-1", result.orderId());
        assertEquals(90_000L, result.amountDueVnd());
    }

    @Test
    void rejectsUnconfirmedAddressBeforeReadingOrder() {
        OrderReader failIfCalled = (orderId, customerId) -> {
            throw new AssertionError("Order must not be read at this point");
        };
        AddressStatus unconfirmed = customerId -> false;
        var useCase = new QuoteWebCheckout(failIfCalled, unconfirmed);

        assertThrows(IllegalStateException.class,
                () -> useCase.execute(
                        new QuoteWebCheckout.Request("O-1", "C-1")));
    }
}
```

The first test verifies that the use case uses domain data properly. The second checks **orchestration order**: if the address is unconfirmed, the order must not be read. Both use fake ports without requiring a database, HTTP server, or IoC container.

However, **integration tests** are still needed for real adapters: whether the SQL query filters by the right customer, how the address adapter handles timeouts, whether database rows produce valid `Order` instances, and whether the composition root wires the right port implementations. Application unit tests **do not replace** those checks.

## 8. How to decide whether a rule belongs in domain or use case

Before placing a rule in a class, ask in order:

1. **Does the rule describe a business truth or the sequence of performing a task?** "Maximum 20% discount" is a constraint on an order; "confirm address before getting a web quote" is a condition of a workflow.
2. **Must it hold across every relevant channel and use case?** If bypassing the rule would create an **invalid business state** through any entry point, prefer protecting it in the domain.
3. **Does it depend on external information or operations?** To fetch a customer profile or save an order, the use case needs ports. If a domain policy needs multiple pieces of data, pass business data into the entity/domain service instead of letting the domain know about repositories or HTTP.
4. **What is the reason for change?** If changing a business policy changes the rule, it usually belongs in the domain. If changing a feature's workflow changes the step order and branches, it usually belongs in the application.
5. **Who is responsible for consistency?** An invariant must be protected at all points that can create or modify data; an orchestration step must have tests for its branches and execution order.

### Classifying practical rules

| Rule / condition | Suggested location | Rationale and conditions to verify |
| --- | --- | --- |
| Total refund amount must not exceed eligible refundable amount | Domain | Refund invariant shared across all applicable channels |
| Staff refund approval flow must find the request, check permissions, and save the result | Application | Use case orchestration; general business authorization policy may be a separate domain policy |
| Line item `quantity` must be greater than 0 | Domain/value object | Line item is invalid if violated, regardless of input source |
| Web form requires a phone number before proceeding to the next page | UI/application, depending on business | Presentation/flow condition; if phone number is mandatory for every delivery order, the rule may belong in domain |
| API returns HTTP 404 when order is not found | HTTP adapter | Protocol mapping of use case outcome, not a domain rule |
| Fetching data via `SELECT ... FROM orders` | Persistence adapter | Technical detail; not a business rule |
| Orders over 50 million require manager approval | Domain **if** applied enterprise-wide; application if only a step in one specific flow | Must clarify scope of applicability before deciding |
| CSV import use case processes at most 100 rows per run and aggregates per-row errors | Application or processing mechanism, depending on contract | Rule of the import task; limit may stem from operations rather than enterprise policy |

### Three tricky questions worth asking properly

**A rule is used in two use cases—so it must be domain?** No. Two flows might both call an application helper service for an operation. Code sharing does not automatically turn a workflow into a domain invariant.

**A rule needs to query the database—so it must live in the use case?** Not necessarily. A domain policy on credit limits may require an aggregated balance. The use case/adapter gathers the data and passes an appropriate value object or snapshot to a domain service to decide. The domain does not need to open the database itself.

**The application only has one web API—so every rule is application-specific?** No. The current number of channels does not define policy level. Classify by business meaning and whether it should remain true as the system evolves.

## 9. Common mistakes and their consequences

### 9.1. Putting domain rules in the controller

```java
// Anti-example: only the web endpoint checks the discount.
if (request.discountVnd() > request.subtotalVnd() / 5) {
    return badRequest("Discount too high");
}
repository.save(request.toEntity());
```

Another job or adapter could bypass the check and write invalid data. The fix is for **the domain to protect invariants**, while the controller only translates requests, responses, and errors.

### 9.2. Pushing the entire workflow into the entity

```java
// Anti-example: Order depends on infrastructure and web sequencing.
order.checkWebSession(session);
order.loadAddressFromHttp(addressClient);
order.sendConfirmationByEmail(emailSdk);
```

The entity now has to know about sessions, an HTTP client, and an email SDK. Those behaviors belong in the appropriate use case, adapters, and ports. The domain should only protect true business conditions and calculations using the provided input data.

### 9.3. Treating "a use case is just a service calling a repository"

```java
// Anti-example: the same discount policy is rewritten across multiple use cases.
long due = order.subtotalVnd() - Math.min(discount, order.subtotalVnd() / 5);
```

The snippet computes an amount but silently **clamps an invalid discount** instead of explicitly rejecting or accepting per business rules. If multiple use cases compute it differently, the system can become inconsistent. Place the policy in the domain and have use cases invoke a clearly defined behavior.

### 9.4. Sharing one domain model across every bounded context

"Enterprise" does not mean a **God Entity** applied uniformly across sales, accounting, warehouse, and customer care. Bounded contexts may interpret "order" differently or have distinct invariants. The goal is consistent policy **within the business scope it governs**, with clear integration contracts between contexts. Avoid creating an "all-in-one" model solely for code reuse.

### 9.5. Checking an invariant in one place without controlling other write paths

Checking the discount in the constructor is not enough if an ORM/batch update bypasses the domain, raw SQL updates run directly, or another service writes the same data. Update paths, transactions, concurrency control, and sometimes supporting database constraints must be designed to uphold the invariant. **Database constraints can serve as an extra line of defense**, not a reason to put SQL into entities.

## 10. When rules evolve: how to refactor

Consider three new requirements in the example system:

| Change | Appropriate action | What to avoid |
| --- | --- | --- |
| Maximum discount raised from 20% to 25% across all channels | Update domain policy, test invariants, consider data migration if needed | Updating the threshold in every controller and use case |
| Website allows viewing a quote before confirming an address | Update `QuoteWebCheckout` and orchestration tests, keep `Order` | Changing `Order`'s monetary invariant just because UX changed |
| All channels must confirm an address before **placing** a delivery order | Establish a shared domain policy, have use cases provide address status and enforce before placing; coordinate transactions if needed | Copying the check across controllers, or forcing the entity to call HTTP for confirmation |

For the third case, there is no need to shove "call address verification API" into the entity. The domain can hold the condition: *a delivery order can only be finalized with valid address proof*. The use case is responsible for fetching that proof via a trusted port and orchestrating finalization. If the address can change mid-processing, the team must consider consistency and transactions; layering alone does not solve race conditions.

A safe refactoring workflow includes:

1. **Capture existing behavior:** add tests for valid, boundary, and rejected cases.
2. **Determine the rule's scope:** write it as one sentence in business language, specifying which channels/use cases it applies to.
3. **Move core policies into the domain:** use entities/value objects/domain services and keep this layer framework-independent.
4. **Let use cases orchestrate:** turn workflow conditions into explicit branches, calling the domain rather than duplicating formulas.
5. **Place external interactions behind ports:** adapters implement SQL/HTTP, and the composition root wires dependencies.
6. **Verify impact scope:** changing a domain rule should not require editing formulas in use cases; changing a workflow should leave the domain intact; run integration tests for affected adapters.

## 11. Self-assessment exercises

### Exercise 1. Classify and explain

For a room booking platform:

- (A) Two guests cannot book the same room for overlapping confirmed time intervals.
- (B) In the web booking flow, the system displays a cancellation policy confirmation step before proceeding to payment.
- (C) The controller translates the "room unavailable" error into HTTP 409.
- (D) The use case calls the room schedule store, applies the overlap policy, and saves the booking.

**Hint:** (A) is a business invariant to protect in the domain, though concurrency also requires appropriate transactions/locking; (B) belongs to the use case/UI flow if only applicable to web; (C) belongs to the HTTP adapter; (D) is application orchestration and needs an output port for persistence.

### Exercise 2. Spot dependency violations

An `Order` class in the domain receives `HttpServletRequest` to get the user, calls `JpaRepository` to check the credit limit, and then sends via `EmailClient`. Separate it into domain, use case, and adapter responsibilities.

**Hint:** the controller/auth adapter provides a trusted identity; the use case fetches limit data via a port, invokes a domain policy to decide, persists via a port, and dispatches notification via a port; adapters implement JPA/email. Neither the entity nor domain service needs to know HTTP, JPA, or SDKs.

### Exercise 3. Analyze a requirement change

Initially only the web app required manager approval for refund requests. Six months later, the business applies that condition to both in-store and partner channels. Propose how to check scope, extract the approval policy to a shared place, and design tests so no flow bypasses the condition.

**Hint:** confirm which contexts and refund types the rule applies to. If it is indeed a shared invariant, move approval state/conditions into a domain policy or the refund model and protect state transitions; each use case still orchestrates data retrieval and records the decision, backed by domain tests and integration tests across write paths.

## 12. Key takeaways

**Enterprise Business Rules** describe what must be true for the business, independent of any specific interface or implementation. **Application Business Rules** describe how a use case achieves its goal by orchestrating data, checking preconditions, and invoking domain policies.

In Clean Architecture, **the domain protects invariants**, **use cases orchestrate actions**, **ports express needs**, **adapters handle technical details**, and **the composition root wires implementations**. Placing a rule in the right layer prevents duplicated logic, simplifies testing, and isolates impact when changing enterprise policies, application workflows, or infrastructure technologies.
