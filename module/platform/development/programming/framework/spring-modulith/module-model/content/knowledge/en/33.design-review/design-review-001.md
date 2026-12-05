# Determining Module Boundaries from Business Responsibilities

A good module groups business rules and data that typically change together, while limiting how other parts of the application use them. During a design review, start from business responsibilities, invariant ownership, and the decisions a group of code must protect. Only after that should you map those responsibilities to Spring Modulith packages, public APIs, and dependency rules.

If you start from controllers, services, repositories, or entities, the team can easily end up creating modules organized by technical layers. Packages such as web, service, and persistence can help organize code inside a module, but they usually do not represent capabilities the business recognizes. The goal of a review is to find boundaries that are meaningful to the business and can be verified in code.

After this lesson, you will be able to:

- Analyze capabilities and business responsibilities to identify module candidates.
- Determine which module owns the data, invariants, and lifecycle of each concept.
- Evaluate cohesion, coupling, and reasons for change across groups of code.
- Distinguish business modules from technical packages, shared utilities, and deployment services.
- Choose appropriate public APIs, named interfaces, and event contracts.
- Read dependency graphs and identify risks of cyclic dependencies.
- Use Spring Modulith to turn design decisions into verifiable rules.
- Write a review conclusion covering boundaries, rationale, risks, and open decisions.

## 1. Start from Business Responsibilities and Outcomes

A module candidate should be describable in a single sentence about its responsibility. That sentence should express an outcome or a group of business rules that the system must protect.

For example:

| Responsibility Description | Module Candidate |
|---|---|
| Manage sellable product information and listed prices | catalog |
| Manage customer profiles and contact information | customer |
| Accept orders, calculate totals, and manage order lifecycle | orders |
| Track sellable quantities and reserve stock for orders | inventory |
| Initiate, confirm, and refund payment transactions | payment |

The following descriptions are not enough to define a module:

- Handle HTTP requests.
- Call the database.
- Contain service classes.
- Convert JSON.
- Share a common library.

Those are technical responsibilities. They can appear across multiple modules and should usually live inside the corresponding business module.

Ask: if this capability's rules change, who is responsible for modifying it? Who decides which data is valid? Who protects invariants when data is created or updated? These answers usually point to where the module boundary should be placed.

## 2. Gather Evidence Before Drawing Packages

A reliable design review needs evidence from how the business operates and how the current code is modified. Do not conclude boundaries solely from class names or file counts.

### Evidence from the Business

Gather:

- End-to-end workflows from start to completion of a business process.
- Business decisions and validity conditions.
- Terms used by users, domain experts, and the development team.
- Exception cases, cancellations, edits, refunds, or reprocessing.
- Changes that are frequently requested together.

For example, placing an order might require looking up a product, checking a customer, creating an order, reserving stock, and processing payment. This is a workflow that spans multiple capabilities. Appearing together in one workflow does not mean everything must live in one module. Check whether each capability has its own rules and data.

### Evidence from Code and Change History

Observe:

- Classes frequently modified in the same change.
- Tests that often fail together after a change.
- Packages imported directly from many areas.
- Repositories or entities written to by multiple groups of code.
- Services containing many conditional branches for different business operations.
- Small changes requiring edits across multiple unrelated packages or tables.

Commit and pull request history can show which code changes together. However, correlation in history does not by itself prove two parts belong in the same module; they may simply be tightly coupled due to the current design. Combine historical evidence with invariants and data ownership.

### Evidence from Operations

Investigate:

- Which operations require the same transaction to protect an invariant?
- Which steps can complete asynchronously?
- When a step fails, does the system need to retry, compensate, or require operator intervention?
- Which data needs its own lifecycle, retention, or access permissions?
- Which changes need to be deployed or controlled independently?

These answers do not determine module boundaries mechanically, but they help assess whether a boundary aligns with consistency and ownership.

## 3. Identify Module Candidates by Capability and Invariant

A capability is a business ability that the system provides. A capability can be fulfilled by multiple use cases and multiple types of adapters. A module is typically where the rules and data needed to fulfill a capability—or part of a capability with clear ownership—are grouped together.

An invariant is a condition that must always hold true for business state. For example:

- A confirmed order must have at least one order line.
- The order total must be calculated from the order lines and applied pricing rules.
- A reservation must not hold more stock than the sellable quantity.
- A payment attempt that has already been captured must not be captured a second time.
- A blocked customer must not be used for a new transaction if policy requires blocking it.

Assign each invariant to the place with enough information and control to protect it. If multiple modules write to the same state without a clear owner, the boundary is problematic.

For example:

| Invariant | Appropriate Owner | Reason |
|---|---|---|
| Valid listed price and product status | catalog | Catalog manages the product lifecycle |
| Consistent order total and order status | orders | Orders owns Order and its order lines |
| Do not reserve more than available stock | inventory | Inventory owns stock and reservations |
| A payment transaction is not recorded as successful twice | payment | Payment owns payment attempts and transaction status |
| Valid customer email and profile status | customer | Customer owns profiles and update rules |

If a rule frequently requires two modules to write data in the same transaction, re-examine ownership. The boundary may be splitting a single invariant into two parts. Or the process may genuinely span multiple capabilities and need a workflow with an explicit consistency model. These two cases require different design approaches.

## 4. Evaluate Cohesion and Reasons for Change

Cohesion describes how closely the elements inside a module serve a single responsibility. A module with good cohesion typically has:

- A consistent set of business terms.
- A set of invariants with a clear owner.
- Data created, updated, and controlled by the same capability.
- Use cases that change for related business reasons.
- A relatively small public API compared to its internal implementation.

Try writing a single responsibility sentence for the module candidate. If that sentence has to use multiple "and" conjunctions to connect unrelated tasks, the module may be too broad.

For example, the sentence "manage products, orders, customers, payments, and inventory" does not describe a cohesive capability. That is multiple distinct ownerships lumped into one place.

Conversely, do not split out a module just because a group only has a few classes. A small module can still be the right boundary if it owns an independent business concept with clear invariants and a clear public contract. The number of classes is not the deciding criterion.

## 5. Evaluate Coupling and Dependency Direction

Coupling reflects how much one part must know about or depend on another. A dependency is acceptable if it goes through a stable contract and reflects an intentional business relationship.

Check:

1. Does the consumer module need a business outcome, or does it need to know the provider module's implementation?
2. Does the consumer access the provider's internal repositories, entities, or services?
3. Does the provider have to change whenever the consumer changes its UI or use case?
4. Is there a reverse dependency preventing the two modules from changing independently?
5. Does one module depend on too many other modules to fulfill its own responsibility?

A good dependency typically points from the consumer to the contract exposed by the module that owns the capability. The consumer knows the contract; the provider retains the freedom to change its implementation.

For example, `orders` needs product information to create a snapshot in `OrderLine`. `orders` can call the `ProductCatalog` API. It does not need to know whether `catalog` uses JPA, MongoDB, or an external service to store products.

If `orders` imports `catalog`'s `ProductRepository` or `ProductEntity`, the consumer depends on persistence details. That causes changes to `catalog`'s schema or storage mechanism to leak into `orders`.

## 6. Worked Example: Defining Boundaries for a Sales Application

Suppose the application currently has packages organized by technical layer:

~~~text
com.acme.shop
├── controller
│   ├── ProductController.java
│   ├── CustomerController.java
│   ├── OrderController.java
│   └── PaymentController.java
├── service
│   ├── ProductService.java
│   ├── CustomerService.java
│   ├── OrderService.java
│   ├── InventoryService.java
│   └── PaymentService.java
├── repository
│   ├── ProductRepository.java
│   ├── CustomerRepository.java
│   ├── OrderRepository.java
│   ├── StockRepository.java
│   └── PaymentRepository.java
└── entity
    ├── ProductEntity.java
    ├── CustomerEntity.java
    ├── OrderEntity.java
    ├── StockEntity.java
    └── PaymentEntity.java
~~~

From this structure, Spring Modulith would detect `controller`, `service`, `repository`, and `entity` as packages under the default direct-subpackages strategy. However, those are modules by technical layer, not by capability.

After reviewing use cases, invariants, and ownership, propose module-level packages:

~~~text
com.acme.shop
├── ShopApplication.java
├── catalog
├── customer
├── orders
├── inventory
└── payment
~~~

Subpackages such as `web`, `application`, `domain`, `persistence`, `api`, `events`, and `internal` are organized inside each module as needed. Not every module is required to have all subpackages.

### Responsibility Map

| Module | Primary Responsibility | Owned Data and Invariants |
|---|---|---|
| catalog | Manage sellable products, descriptions, and listed prices | Product, ProductStatus, PublishedPrice |
| customer | Manage customer profiles, contacts, and status | Customer, CustomerAddress, CustomerStatus |
| orders | Accept orders, determine order lines, totals, and order lifecycle | Order, OrderLine, OrderStatus, snapshot prices |
| inventory | Track sellable stock and reservations | StockItem, Reservation, AvailableQuantity |
| payment | Manage payment requests and transaction outcomes | PaymentAttempt, PaymentStatus, ProviderReference |

### Why Are These Responsibilities Separated?

`catalog` and `orders` may both talk about products, but they protect different decisions. `catalog` manages the current product information. `orders` needs to store a snapshot of the name, code, and price at the time of ordering so order history does not change when `catalog` updates the product later.

`customer` owns the current profile. `orders` only needs `customerId` and the necessary details snapshotted per policy at order placement time, such as the confirmed shipping address. `orders` should not update `CustomerEntity` directly.

`inventory` owns stock quantities and reservations. `orders` can request a reservation process, but should not update `StockEntity` directly. When the process is complex, `inventory` can expose a command API or listen to events according to an agreed contract.

`payment` owns the transaction state with the payment provider. `orders` may need to know that order status should update when payment succeeds, but should not directly modify `PaymentAttempt`.

### Relationships Between Modules

A design can start with the following contracts:

| Consumer | Provider | Contract | Reason |
|---|---|---|---|
| orders | catalog | catalog::api | Look up product info and price to create a snapshot |
| orders | customer | customer::api | Verify customer and fetch details needed for the order |
| inventory | orders | orders::events | Receive OrderPlaced event to create a reservation |
| payment | orders | orders::events | Receive business event to start the payment process |

Code-level dependency graph:

~~~mermaid
flowchart LR
    inventory["inventory"] -->|"orders::events"| orders["orders"]
    payment["payment"] -->|"orders::events"| orders
    orders -->|"catalog::api"| catalog["catalog"]
    orders -->|"customer::api"| customer["customer"]
~~~

This is a dependency graph, not a processing sequence diagram. When `orders` publishes `OrderPlaced`, `inventory` and `payment` can receive the event. Consumers depending on `orders`'s event type create a code edge from the consumer to `orders`.

The graph has no cycles. `catalog` and `customer` do not need to know about `orders`, `inventory`, or `payment`. `orders` uses the public APIs of `catalog` and `customer`; downstream modules use `orders`'s event contract.

## 7. Where to Place the Module Boundary?

Boundaries should be placed where responsibilities, data, and invariants can be owned consistently. Several situations require careful review.

### When a Business Process Spans Multiple Capabilities

Placing an order might include:

1. Validating the customer.
2. Looking up the product.
3. Creating the order.
4. Reserving stock.
5. Collecting payment.

This is a workflow, not necessarily a single module. `customer`, `catalog`, `orders`, `inventory`, and `payment` can remain separate modules because they own different data and rules.

`orders` may orchestrate order creation, but that does not mean it owns all inventory and payment rules. When a process requires multiple steps, retries, or compensation, consider an application workflow/process manager. A workflow coordinates capabilities; it does not take over ownership of their data.

### When Two Capabilities Always Change Together

If two groups of rules are frequently modified together because they protect the same invariant, consider placing them in one module. For example, if product pricing and eligibility only make sense together under one catalog policy, they can stay in `catalog`.

If pricing has independent policies, multiple price sources, effective date ranges, and a separate approval process, `pricing` can become its own capability. In that case, `catalog` uses the `pricing` contract to display prices, or `orders` calls `pricing` according to the defined policy.

Do not split modules just to get a larger module count. Every new module adds contracts and dependencies to manage.

### When Multiple Modules Share a Concept

A concept referenced by multiple modules does not mean all of them must own it together. Choose one owner and expose an appropriate representation.

For example, `ProductDetails` can be a DTO in `catalog::api`. `orders` stores a snapshot of the required fields in `OrderLine`. `inventory` only needs `productId` to reserve stock. No module needs to share `ProductEntity` or `ProductRepository`.

### When There Is a Common or Shared Package

Do not put business logic into `common` just because multiple modules need it. Distinguish between:

- Shared utility: pure technical functions containing no business concepts or invariants.
- Shared contract: small DTOs or interfaces intentionally made public.
- Shared kernel: a set of domain models co-owned by parties and changed under a clear coordination process.

A shared kernel increases organizational and technical coupling. Use it only when there is a real reason, shared ownership, and a change-control process. Otherwise, one module should own the concept and other modules should use its contract.

## 8. Choosing Public API, Named Interface, or Event

After defining boundaries, decide how other modules should interact.

### Public API for Queries or Commands Needing Immediate Results

Use an API when the consumer needs an answer within the same processing flow or needs to ask the provider to perform an operation with a clear result.

For example:

- `orders` calls `catalog` to look up product information.
- `orders` calls `customer` to verify the customer is allowed to place an order.

The API should express domain language, without exposing repositories or persistence models.

### Event When a Business Fact Has Occurred

Use an event when the provider publishes a meaningful fact and consumers can react independently.

For example:

- `orders` publishes `OrderPlaced`.
- `inventory` creates a reservation.
- `payment` starts the payment process.

An event should state what happened, carrying enough data for consumers to process according to the contract. Avoid events carrying mutable objects or references to internal services/repositories.

Events do not automatically make a workflow properly eventually consistent. The review must determine whether consumers run synchronously or asynchronously, how retries work, whether events can be published multiple times, and when the business operation is considered complete.

### Named Interface to Restrict Exposed Packages

In Spring Modulith, a module's root package is the default unnamed interface. Subpackages can be exposed as named interfaces using `@NamedInterface`. This lets a module expose specific API groups while keeping other packages internal.

For example:

~~~java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.catalog.api;
~~~

The `orders` module can restrict its dependency to `catalog::api`:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "catalog::api"
)
package com.acme.shop.orders;
~~~

If a module has multiple valid dependencies, declare each one explicitly:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = {
                "catalog::api",
                "customer::api"
        }
)
package com.acme.shop.orders;
~~~

A named interface is not a new module. It is an exposed package contract inside the module that owns it.

## 9. Keep the Dependency Graph Acyclic

A dependency cycle is usually a sign that two modules are sharing responsibilities or have an improper contract.

For example:

~~~mermaid
flowchart LR
    orders["orders"] --> inventory["inventory"]
    inventory --> orders
~~~

If `orders` calls `InventoryService` and `inventory` references `OrderEntity` to update the order, the two modules depend on each other. When a change affects both sides, the boundary becomes hard to control.

Trace each edge back to its root cause:

- What answer does `orders` need from `inventory`?
- What data does `inventory` need from `orders`?
- Can a one-way command API or event contract decouple the dependency?
- Which module actually owns the state and invariant being updated by both?
- Is there a workflow that should coordinate the two modules instead of having them call each other back and forth?

For example, if `inventory` only needs to know an order was created, `orders` publishes `OrderPlaced` and `inventory` depends on `orders::events`. `orders` does not import `InventoryService`. If `orders` must know that reservation succeeded before confirming the order, design a contract that returns a result or a multi-step process with explicit state; do not disguise a synchronous call inside a fire-and-forget event.

## 10. Distinguish Module Boundaries from Transaction Boundaries

The two concepts are often related but not identical:

- Module boundaries define ownership, APIs, and code dependencies.
- Transaction boundaries define the group of state changes that must be committed or rolled back together.

A module should usually protect its own invariants within a transaction. When a business operation spans multiple modules, do not assume a single large database transaction is the only way to ensure correctness.

Identify the consistency requirement:

| Business Need | Design Direction to Consider |
|---|---|
| An invariant belongs to one aggregate/module | Execute and commit within the owner module |
| Consumer only needs to know a fact after provider finishes | Domain event and downstream processing |
| Multiple steps can be retried independently | Workflow/process manager with progress state |
| Failure in a later step requires undoing an earlier business action | Compensating action or saga |
| Events must not be lost if the process stops | Transactional publication, outbox, or an appropriate registry mechanism |

If a design only works correctly when two modules update each other's tables in a single transaction, that is a sign to review ownership. Either the two parts belong in the same module, or a workflow with an explicitly documented consistency model is needed.

## 11. Turn Design Decisions into Spring Modulith Packages

After reviewing responsibilities and dependencies, map module candidates to direct subpackages of the application root:

~~~text
com.acme.shop
├── ShopApplication.java
├── catalog
│   ├── api
│   └── internal
├── customer
│   ├── api
│   └── internal
├── orders
│   ├── events
│   └── internal
├── inventory
│   └── internal
└── payment
    └── internal
~~~

With the default direct-subpackages detection strategy, Spring Modulith recognizes `catalog`, `customer`, `orders`, `inventory`, and `payment` as application modules. Subpackages are organized according to each module's API and implementation.

For example, package metadata for `orders`:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = {
                "catalog::api",
                "customer::api"
        }
)
package com.acme.shop.orders;
~~~

Defining the event contract:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
~~~

The `inventory` module can restrict itself to only depend on `orders`'s event contract:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events"
)
package com.acme.shop.inventory;
~~~

The `payment` module can use the same event contract if the business determines it begins processing when an order is created:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events"
)
package com.acme.shop.payment;
~~~

Remember that `allowedDependencies` restricts the outgoing dependencies of the declared module. It does not block other modules from depending on that module's API. Public APIs still need to be designed and reviewed from an ownership perspective.

## 12. Verify the Design with ApplicationModules

Once packages and metadata are in place, use `ApplicationModules` to verify the module model:

~~~java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ApplicationModuleArchitectureTests {

    @Test
    void verifiesApplicationModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

Verification checks the dependency graph and module rules such as:

- No dependency cycles.
- Closed modules only access exposed APIs of other modules.
- Dependencies conform to `allowedDependencies` if the module declared an allowlist.

If verification fails, do not simply add the dependency to the allowlist. Determine whether that dependency reflects a necessary business relationship or whether the consumer is accidentally accessing internal implementation. Every newly exposed API should have a clear reason and owner.

Module integration tests can test a module independently with dependencies mocked or bootstrapped as needed:

~~~java
package com.acme.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrdersModuleTests {

    @Test
    void startsOrdersModuleInIsolation() {
        // Add assertions for orders use cases.
    }
}
~~~

Architecture tests verify structure. Module integration tests verify capability behavior. Both protect boundary decisions after the review.

## 13. Signs a Boundary Needs Re-evaluation

| Sign | Possible Issue | Review Question |
|---|---|---|
| One module contains controllers, services, and repositories for multiple capabilities | Module is split by technical layer | Which invariant does each capability own? |
| Multiple modules write to the same entity or table | Unclear ownership | Who is the single owner of the state? |
| Consumer imports provider's repository or persistence entity | Coupling to implementation | Which business contract does the consumer need? |
| Two modules depend on each other | Dependency cycle | Can one owner be identified and communication made one-way? |
| One module has many unrelated public classes | API too broad or module too large | Which classes are truly contracts for consumers? |
| A module has many dependencies to complete a simple use case | Capability split too finely or unclear orchestration | Which parts protect the same invariant together? |
| A `common` package contains pricing, order, or inventory rules | Business ownership obscured | Which capability does that rule belong to? |
| Every module shares a single entity graph | Shared model causes coupling | Can IDs, DTOs, or event contracts be used instead? |
| A module remains `OPEN` long-term without a plan to close | Boundary not yet tightened | Which consumers still need internal packages and why? |
| Tests for one module require booting almost the entire application | Module has too many dependencies or tests are not isolated | Which dependencies can be replaced by contracts or test doubles? |

Not every sign means you must split a module. A large module can be reasonable if it owns a broad capability and related invariants. The goal is to explain the decision through responsibilities, ownership, and actual changes.

## 14. Review a Boundary Proposal Systematically

When receiving a design proposal, review it in the following order:

### Responsibilities

- Does each module have a clear responsibility statement?
- Does the description use business language?
- Is any module defined solely by technology or technical layer?

### Ownership

- Does every aggregate, entity, and invariant have an owner?
- Do other modules update the owner's data directly?
- Are snapshots or appropriate contracts used when data is needed elsewhere?

### APIs and Dependencies

- Does every dependency have a clear business purpose?
- Do consumers use public APIs/named interfaces instead of implementation?
- Is the dependency direction consistent and cycle-free?
- Does the allowlist reflect truly necessary dependencies?

### Consistency and Operations

- Do transaction boundaries properly protect invariants?
- Can events be published multiple times or processed slowly by consumers?
- Have retries, idempotency, and compensating actions been defined where needed?
- Are there requirements not to lose events or to maintain an audit trail?

### Verification

- Is the module model built from the correct application root?
- Does `ApplicationModules.verify()` run in tests?
- Are there module integration tests for critical capabilities?
- Do package names, named interfaces, and `allowedDependencies` match the design?

## 15. Review Example: An Ordering Service Doing Too Much

Suppose the current `OrderService` looks like this:

~~~java
public class OrderService {

    public Order placeOrder(PlaceOrderCommand command) {
        Customer customer = customerRepository.findById(command.customerId())
                .orElseThrow();

        Product product = productRepository.findById(command.productId())
                .orElseThrow();

        stockRepository.decrease(command.productId(), command.quantity());

        Order order = orderRepository.save(
                Order.create(customer, product, command.quantity())
        );

        paymentRepository.createPendingPayment(order.getId());

        return order;
    }
}
~~~

Design issues:

- `OrderService` directly reads repositories from `customer` and `catalog`.
- `orders` updates inventory owned by `inventory`.
- `orders` creates a payment record owned by `payment`.
- One service coordinates multiple invariants and multiple persistence models.
- Tests for `orders` must know the schemas or repositories of multiple capabilities.

Post-review proposal:

1. `customer` exposes `CustomerCheckoutProfile` via `customer::api`.
2. `catalog` exposes `ProductOffering` via `catalog::api`.
3. `orders` uses both APIs to validate input and store snapshots in `Order`.
4. `orders` publishes `OrderPlaced` after the order is created.
5. `inventory` receives `OrderPlaced` and manages reservations.
6. `payment` receives `OrderPlaced` and manages payment attempts.
7. A workflow tracks inventory/payment outcomes if the business only confirms the order after these steps complete.

After refactoring, `OrderService` can focus on order ownership:

~~~java
public class OrderService {

    private final CustomerCheckoutProfile customers;
    private final ProductCatalog catalog;
    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    public OrderConfirmation placeOrder(PlaceOrderCommand command) {
        var customer = customers.findCheckoutProfile(command.customerId())
                .orElseThrow();

        var product = catalog.findById(command.productId())
                .orElseThrow();

        Order order = Order.place(
                customer.id(),
                customer.shippingAddress(),
                product.id(),
                product.name(),
                product.unitPrice(),
                command.quantity()
        );

        orders.save(order);
        events.publishEvent(new OrderPlaced(
                order.getId(),
                command.productId(),
                command.quantity()
        ));

        return OrderConfirmation.from(order);
    }
}
~~~

This illustrates responsibility structure, not a complete implementation. When using events, clearly determine when `OrderPlaced` is published relative to transaction commit and how publication is guaranteed. If an order is only considered valid after `inventory` reserves stock and `payment` succeeds, a workflow must track those results before transitioning to the final status.

## 16. Record Boundary Decisions for the Team to Maintain

A good review should produce a decision record that can be revisited as the system evolves. You can record it using this template:

| Field | Content to Record |
|---|---|
| Module candidate | Module name and capability |
| Responsibility | One or two sentences describing responsibility |
| Owned concepts | Aggregates, entities, data, and invariants belonging to the module |
| Public contracts | Exposed APIs, named interfaces, or events |
| Allowed dependencies | Modules/interfaces the module is permitted to use |
| Consumers | Modules that use the contracts |
| Consistency | Transactions, event timing, retries, and eventual consistency |
| Alternatives | Other partitioning options considered |
| Consequences | Trade-offs, risks, and evolution direction |
| Verification | Required architecture tests and module tests |

Short decision example:

~~~text
Module: inventory
Responsibility: Manage sellable stock quantities and reservations.
Owned concepts: StockItem, Reservation, AvailableQuantity.
Public contracts: InventoryAvailability API if consumers need synchronous queries.
Incoming contracts: orders::events / OrderPlaced.
Outgoing dependencies: orders::events.
Consistency: Reservations are processed after OrderPlaced is published;
consumers need idempotency by orderId.
Verification: inventory does not access orders outside the events named interface.
~~~

Record incomplete decisions as well. If the team does not yet know whether a rule belongs to `catalog` or `pricing`, note the missing evidence and who is responsible for verifying it. Do not turn assumptions into rigid boundaries before understanding the business.

## 17. Design Review Exercise

A ticket booking system currently has these packages:

~~~text
com.acme.booking
├── controller
├── service
├── repository
├── entity
└── integration
~~~

Current features:

- Manage events, venues, seat maps, and ticket prices.
- Manage buyer profiles.
- Hold seats for a period of time.
- Create bookings and calculate totals.
- Collect payments and issue refunds.
- Send e-tickets after a booking is confirmed.

Perform a review:

1. Write the business responsibility for each capability candidate.
2. Assign owners for `Event`, `Seat`, `SeatHold`, `Booking`, `Payment`, and `Ticket`.
3. List the key invariants for each owner.
4. Identify APIs requiring synchronous responses and events that can be published after a fact occurs.
5. Draw the code-level dependency graph and check for cycles.
6. Propose the Spring Modulith package tree.
7. Write `allowedDependencies` for modules with outgoing dependencies.
8. List the necessary architecture and module tests.

One possible boundary direction could be:

| Module | Ownership |
|---|---|
| eventcatalog | Event, venue, seat map, and pricing policy |
| customers | Buyer profiles |
| bookings | Booking, booking status, and price snapshot |
| seating | Seat hold, hold expiration, and seat status |
| payments | Payment attempt, capture, and refund |
| ticketing | Ticket issued after booking meets conditions |

This is only a hypothesis. The `eventcatalog` module manages events open for sale; domain events like `BookingConfirmed` are integration messages emitted by the module owning the business process. If `SeatHold` and `Booking` must protect a synchronous invariant within the same transaction, consider placing them closer together or designing a reservation process with explicit state. If `ticketing` only creates tickets from the `BookingConfirmed` event, it can be a separate consumer. Explain using ownership and consistency rather than relying solely on names.

## 18. Design Review Completion Checklist

- [ ] Each module has a clear capability and responsibility statement.
- [ ] No module is defined solely by controller, service, or repository.
- [ ] Every aggregate, piece of data, and invariant has a specific owner.
- [ ] Modules do not directly update each other's persistence models.
- [ ] Consumers only use the public APIs or named interfaces they need.
- [ ] Event contracts have an owner, business meaning, and sufficient data.
- [ ] The dependency graph is acyclic or has documented rationale for exceptions.
- [ ] `allowedDependencies` accurately reflects outgoing dependencies.
- [ ] Transaction and consistency models align with invariants.
- [ ] Cross-module workflows have retries, idempotency, or compensation where needed.
- [ ] Module packages are properly detected from the application root.
- [ ] `ApplicationModules.verify()` is executed in architecture tests.
- [ ] Decisions, trade-offs, and unresolved questions are documented.

## 19. Key Takeaways

Define module boundaries from business responsibilities, invariants, and data ownership. A module should group cohesive parts and expose a small contract to consumers. Business processes can span multiple modules; workflows coordinate them without taking over data ownership of each capability. In Spring Modulith, module-level packages represent boundaries, named interfaces expose sub-APIs, `allowedDependencies` restricts outgoing dependencies, and `ApplicationModules.verify()` validates the dependency graph. A design review is only complete when the team can explain why each module exists, what data belongs to it, who is allowed to depend on it, and how consistency is guaranteed.

## References

- [Spring Modulith – Fundamentals and Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith – Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith – Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith – API Documentation](https://docs.spring.io/spring-modulith/docs/current/api/)
