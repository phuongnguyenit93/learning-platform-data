# Evaluating Module Cohesion in Spring Modulith Architecture

## 1. What is cohesion and why evaluate it?

**Cohesion** reflects how well the components inside a module work together to serve a **meaningful business responsibility**. A highly cohesive module brings together rules, data, behavior, and use cases closely tied to the same business capability; the reasons they need to change also tend to align.

For example, an `orders` module may contain `Order`, `OrderRepository`, `OrderService`, and rules for calculating totals, updating status, and canceling orders. Those components all revolve around the **order lifecycle**. If `orders` is also responsible for sending emails, managing inventory, and integrating payment gateways, the module begins carrying multiple independent reasons to change. That is a signal to evaluate cohesion.

In **SPRING_MODULITH_APPLICATION_EVENTS**, evaluating cohesion helps decide:

- Which components belong **in the same module** to protect business rules and transactions.
- Which components should be **extracted into another module** and receive information via application events.
- Which events represent **genuine business facts**, rather than using events to mask an unclear module design.
- Whether changing one business capability forces edits across multiple modules, and why.

**Note:** Spring Modulith provides tooling to detect modules and verify dependency constraints, yet **there is no single default metric that concludes a module "has high cohesion."** Sound evaluation requires combining domain analysis, code reading, change history, tests, and event flows.

### Learning objectives

After this lesson, you will be able to recognize signs of high and low cohesion, apply a practical evaluation rubric, cross-check using evidence from code and change history, decide when to split or merge modules, and verify refactoring impact with Spring Modulith.

## 2. Distinguish cohesion from coupling

These two concepts often appear together yet answer different questions:

| Aspect | Cohesion | Coupling |
|---|---|---|
| Core question | Do components **inside a module** serve one shared goal? | How much and how do modules **depend on each other**? |
| Observable signals | Responsibilities, domain model, invariants, use cases, reasons to change | Imports, inter-module calls, API/internal dependencies, event contracts |
| Desired design | High cohesion | Low, controlled coupling |
| Common mistake | One module manages orders, sends emails, and calculates shipping fees | `notifications` directly imports `orders.internal.OrderRepository` |
| Supporting tools | Capability review, internal dependency graph, change history, requirement-move experiments | Spring Modulith `ApplicationModules.verify()`, static analysis, dependency graph |

The two issues can exist independently. An `orders` module can stay focused on the order lifecycle while still depending directly on `inventory`'s internals (decent cohesion, poor coupling). Conversely, a `common` module holding unrelated utility functions may have few external dependencies yet **low cohesion**.

Do not equate:

- **Few classes** with **high cohesion**: a small module can still mix three unrelated responsibilities.
- **Many classes** with **low cohesion**: a rich business capability may need many entities, repositories, domain services, and use cases.
- **No dependency cycles** with **good cohesion**: dependency verification can PASS even when responsibility boundaries are drawn poorly.
- **Using events** with **good module design**: events are only a communication medium; a poor event contract can increase semantic coupling.

A helpful diagnostic question is: **"If business rule X changes, why must these classes change together?"** If the answer is consistently a shared business rule, that is a good sign. If the answer is "because they live in the same package," cohesion is not yet proven.

## 3. Evaluate by business responsibility, not package name

### 3.1. Start from business capabilities

A module should have **one clear business purpose expressible in a single sentence**. For example:

| Module | Purpose | Items typically belonging to the module |
|---|---|---|
| `orders` | Manage order lifecycle | Create order, update status, cancel order, store orders, order invariants |
| `inventory` | Manage sellable quantities and reservations | Stock ledger, availability checks, placing/releasing reservations |
| `payments` | Manage payment requests and reconciliation | Payment attempts, payment status, idempotency keys |
| `notifications` | Send notifications across channels | Templates, recipients, email/SMS senders, delivery history |

This is a reference division. Real boundaries depend on the domain: in a ticketing system, "seat reservation" may be inseparable from the booking transaction; in e-commerce, it may belong to the inventory capability. **Identify invariants and when results are required** before locking down boundaries.

Naming modules after technical concepts like `services`, `repositories`, or `events` usually scatters a single business capability across multiple modules. A module named `notifications` that holds promotion rules, pricing logic, and order-status updates also carries responsibilities mismatched to its name.

### 3.2. Group components that "move together" during business execution

Consider the **cancel order** use case:

1. Check the current order status.
2. Verify the order is still eligible for cancellation.
3. Mark the order as canceled.
4. Persist the status change.
5. Publish an `OrderCancelled` event after the cancellation decision is recorded.

The first four steps serve **the same order-lifecycle invariant** and typically belong to `orders`. Restocking inventory or sending a cancellation email can belong to event-consuming modules if the business allows post-commit processing.

However, if an order may only be canceled when the payment gateway confirms a refund **within the same workflow**, explicitly design a `CANCELLATION_PENDING` state and confirmation/recovery handling. Never assume turning a synchronous call into a post-commit event preserves business consistency automatically.

### 3.3. Identify "reasons to change"

A practical technique is listing anticipated changes and asking which module must be edited:

| Change request | Expected primary module | Reasonable dependencies |
|---|---|---|
| Add order status `CANCELLED` | `orders` | Consumers may adapt to events if contracts change |
| Update order confirmation email template | `notifications` | No edits needed in `orders` |
| Change warehouse allocation algorithm | `inventory` | No edits needed to order persistence rules |
| Add a payment provider | `payments` | `orders` only needs business outcomes if relevant |
| Add rule forbidding cancellation of shipped orders | `orders` | May need shipment status via a public API |

If every internal change in `notifications` forces edits in `OrderService`, the two modules are coupled too tightly. If changing the warehouse selection algorithm forces edits across a dozen unrelated classes inside `orders`, `orders` itself likely suffers from low cohesion.

## 4. Signs of high and low cohesion

| Observable signal | High cohesion | Low cohesion / needs investigation |
|---|---|---|
| Module name & description | One easily explained business capability | Generic names: `misc`, `utilities`, `manager`, `shared` |
| Responsibilities | Components work toward a shared goal | Module absorbs unrelated tasks out of "convenience" |
| Data | Module owns the capability's data and invariants | Multiple modules directly mutate each other's internal data |
| Use cases | Core flows center inside the module | Routine use cases hop across many modules for one simple decision |
| Changes | Most capability changes stay isolated | Changing an email template requires editing pricing code in the same module |
| Events | Events describe meaningful business transitions | Events like `AnythingChanged`, `RunTask`, or payloads carrying internal objects |
| Tests | Core invariants can be tested cleanly in-module | Testing one simple rule drags in many unrelated modules |
| Team ownership | Clear business owner/team | Every team adds arbitrary logic into the same module |

**Do not infer from a single signal alone.** A genuine shared module can be valid if it contains only stable foundational types. A workflow spanning multiple modules is not necessarily bad design if it coordinates distinct capabilities. Always trace decision-making boundaries and data state.

## 5. Step-by-step cohesion evaluation workflow

### Step 1 — State the module's primary mission

Write a one-sentence description following this pattern:

> The `orders` module is responsible for enforcing rules to create, update, and conclude the order lifecycle, and publishing events about recorded state transitions.

If you have to chain unrelated clauses—such as "manages orders, sends emails, manages billing documents, and picks warehouses"—list them as capabilities to consider separating.

### Step 2 — Map classes, data, and use cases

Build a short table with these columns:

| Component | Role | Capability | Owns data or invariants? |
|---|---|---|---|
| `Order` | Aggregate/domain entity | Orders | Yes: order status |
| `OrderRepository` | Order persistence | Orders | Stores orders state |
| `OrderService` | Orchestrates order creation/cancellation | Orders | Yes: transaction rules |
| `EmailTemplateRenderer` | Renders emails | Notifications | Does not belong to orders |
| `PaymentGatewayAdapter` | Calls payment provider | Payments | Does not belong to orders |
| `OrderPlaced` | Public event contract | Orders | Announces an order was created |

The goal is not eliminating all internal dependencies. A well-cohesive module can have several classes legitimately depending on one another to uphold a shared business rule.

### Step 3 — Inspect data and invariants

Ask three questions:

1. **Who owns the business truth?** For instance, `orders` decides order status; `inventory` decides available stock quantity.
2. **Which rules must be checked atomically?** For instance, never transitioning `CANCELLED` to `DELIVERED` within the same aggregate.
3. **Is another module directly modifying internal data?** If yes, ownership boundaries are broken.

A group of classes sharing a database table does not automatically have high cohesion. What matters is where decision authority and invariants live. Conversely, one module may own several tables if they jointly express one domain model.

### Step 4 — Analyze call and event flows

Trace three flows: one happy path, one failure path, and one replay/retry path. Mark transaction boundaries.

```mermaid
flowchart LR
    subgraph O["orders: order lifecycle"]
        A["OrderService"] --> B["Order aggregate"]
        A --> C["OrderRepository"]
        A --> D["OrderPlaced"]
    end
    D -->|"post-commit event"| E["inventory: StockListener"]
    D -->|"post-commit event"| F["notifications: MailListener"]
    E --> G["Stock reservation"]
    F --> H["Email delivery"]
```

This diagram has **one module deciding order creation** and two modules executing separate responsibilities. This can be a cohesive design when stock reservation and email are acceptable asynchronous side effects.

If the business requirement is "confirm the order only after stock is reserved," add a state lifecycle and response events such as `StockReserved` / `StockReservationRejected`, or choose appropriate synchronous coordination. Fewer arrows alone do not prove good architecture.

### Step 5 — Review change history

Collect a representative sample of change requests, PRs, or commits over a meaningful period and group them by **business capability**, rather than merely counting files:

- Can a "change email template" request be completed entirely inside `notifications`?
- Is an "add order cancellation status" request concentrated inside `orders`?
- Is any class frequently edited for requests belonging to **different business capabilities**?
- When multiple modules change together, is it due to legitimate business requirements, necessary API/event contract updates, or unnecessary coupling?

Filter out automated commits, repo-wide formatting, dependency bumps, and infrastructure migrations before drawing conclusions. A single commit touching multiple modules does not by itself prove low cohesion.

### Step 6 — Score with an explainable rubric

Use the qualitative scorecard in the next section and record **concrete evidence** for each score. Do not treat the rubric as a rigid gate without domain context.

## 6. A 10-point rubric for module reviews

Score each criterion from **0 to 2** based on available evidence:

- **0:** Clear evidence of problems.
- **1:** Some strengths, but important exceptions remain or evidence is insufficient.
- **2:** Clear responsibilities and boundaries, verified by code and use cases.

| Criterion (0–2) | Question to answer | Appropriate evidence |
|---|---|---|
| **A. Business purpose** | Can the module be described by one cohesive capability? | Use-case list, domain description, class names |
| **B. Invariants and data ownership** | Do core rules and data have a clear owner? | Aggregates, repositories, transactions, schema |
| **C. Component alignment** | Do classes/services inside the module serve that same responsibility? | Internal dependency map, capability tagging of classes |
| **D. Change isolation** | Are capability changes localized to the corresponding module? | Representative PRs/issues, file change history |
| **E. Communication boundaries** | Does the module use clear API/event contracts without leaking implementation details? | Import graph, listener/publisher code, event payloads |

**Illustrative total = A + B + C + D + E**, max 10. Rough interpretation:

| Total score | How to use |
|---|---|
| 0–3 | Prioritize investigating mixed responsibilities. |
| 4–6 | Deeply review criteria scoring 0 or 1; clarify trade-offs. |
| 7–8 | Boundaries are generally sound; verify with edge use cases and failure flows. |
| 9–10 | Good signal; keep monitoring as domain and workload evolve. |

This is a **discussion rubric**, not an official Spring Modulith metric, and cannot be applied mechanically across projects. A low score on **data ownership** is sometimes riskier than the total score, because it can break invariants even when other criteria look strong.

### Scoring example

A hypothetical `orders` module handles order creation, email sending, warehouse selection, payment integration, uses shared repositories, and emits an `OrderChanged` event containing the entire entity:

| Criterion | Example score | Reason |
|---|---|---|
| A. Business purpose | 0 | Contains multiple distinct capabilities. |
| B. Invariants and data ownership | 1 | Order data lives here, yet inventory/payment logic is mixed in. |
| C. Component alignment | 0 | Many classes do not serve the order lifecycle. |
| D. Change isolation | 0 | Changing email templates still modifies `orders`. |
| E. Communication boundaries | 0 | Event leaks the entity and couples many components. |
| **Illustrative total** | **1/10** | Plan a refactor backed by business-preserving tests. |

Moving emails to `notifications`, stock to `inventory`, payments to `payments`, keeping order invariants in `orders`, and using well-defined events **can** improve the score. Re-score using real post-refactor evidence rather than assuming a split module is automatically better.

## 7. Quantifying to support evaluation, not replace domain review

No single metric fully captures the cohesion of an application module. Several numbers help **spot anomalies** and track trends.

### 7.1. Isolated change ratio

Among requirements belonging to the `orders` capability, count how many are resolved primarily through changes within `orders` and its public contracts.

```text
Isolated change ratio
= capability requests completed without editing
  business logic of other capabilities
  / total sampled requests for the capability
```

For example, out of 20 requests related to the order lifecycle, 16 did not touch business logic in `inventory`, `notifications`, or `payments`, giving a reference ratio of **16/20 = 80%**.

This indicates **change isolation**, not a standard cohesion score. Legitimate updates to event contracts or cross-capability workflows can cause multiple modules to change together. Document the sample, time window, and classification rules clearly.

### 7.2. Capability focus ratio

For each class in a module, assign the primary capability it serves. If a module has 25 classes where 18 serve orders, 4 handle email, and 3 handle payments, that structure warrants review.

Do not conclude "18/25 classes = 72% cohesion," since large and small classes do not carry equal weight and shared helpers may be legitimate. Numbers only highlight which classes **merit questioning**.

### 7.3. Co-change clusters

Observe which classes routinely change together for the same business requirement (co-change). `Order`, `OrderService`, and `OrderPolicy` frequently changing together for an order-status rule likely form a cohesive cluster. If `EmailTemplateRenderer` frequently changes for email-channel requests unrelated to orders, placing it inside `orders` is questionable.

Watch out for bundled commits: "same commit" does not mean "same reason to change." Cross-reference pull requests and business issues.

### 7.4. LCOM and dependency metrics are not verdicts

**LCOM (Lack of Cohesion of Methods)** originally targets **class-level** cohesion based on method-to-field relationships. You cannot compute LCOM on a class and extrapolate directly to the business cohesion of a Spring Modulith application module.

Metrics such as `Ca` (afferent coupling), `Ce` (efferent coupling), cross-module import counts, or event subscriber counts mostly describe **coupling and blast radius**; they complement cohesion analysis but never replace it.

## 8. Refactoring example: from "OrderService does everything" to cohesive modules

### 8.1. Before refactoring

```java
@Service
class OrderService {
    private final OrderRepository orders;
    private final PaymentGateway paymentGateway;
    private final StockRepository stock;
    private final EmailSender emailSender;

    @Transactional
    UUID placeOrder(PlaceOrderCommand command) {
        Order order = orders.save(Order.from(command));
        paymentGateway.charge(command.payment());
        stock.reserve(command.items());
        emailSender.sendConfirmation(order.id());
        return order.id();
    }
}
```

This code is an **illustrative sketch**, omitting type definitions and error handling. It shows one service forced to know details of multiple capabilities. Beyond cohesion issues, calling payment and email inside a database transaction **does not create atomicity** with external systems. An exception can roll back the database even after payment succeeded, or an email can be sent before the order rolls back.

In the package layout:

```text
com.example.shop.orders
├── OrderService
├── OrderRepository
├── PaymentGateway
├── StockRepository
├── EmailSender
└── Order
```

The `orders` module has at least four groups of reasons to change: orders, payments, inventory, and notifications.

### 8.2. After reassigning responsibilities

```text
com.example.shop
├── ShopApplication
├── orders
│   ├── OrderPlaced
│   ├── OrderService
│   └── internal
│       ├── Order
│       └── OrderRepository
├── inventory
│   └── internal
│       ├── StockReservationListener
│       └── StockRepository
├── payments
│   └── internal
│       ├── PaymentRequestListener
│       └── PaymentGateway
└── notifications
    └── internal
        ├── NotificationListener
        └── EmailSender
```

In this example, post-order-creation capabilities are modeled as a **stateful** workflow. The `orders` module can record a new order in `PENDING` state; the final status depends on `StockReserved`, `PaymentSucceeded`, or corresponding failure events. The design must explicitly define business ordering and appropriate rollback/compensation mechanisms, never assuming payment and reservation happen atomically.

The public event can carry only the needed data:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(UUID orderId, Instant occurredAt) {}
```

The publisher emits the event after updating the business data under its responsibility:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    public OrderService(OrderRepository orders, ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public UUID placeOrder(PlaceOrderCommand command) {
        Order order = orders.save(Order.pending(command));
        events.publishEvent(new OrderPlaced(order.id(), Instant.now()));
        return order.id();
    }
}
```

`OrderRepository`, `Order`, and `PlaceOrderCommand` here are hypothetical domain types; the snippet illustrates **the publisher boundary** rather than a complete application.

The consumer in the `notifications` module handles notification responsibilities itself:

```java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class NotificationListener {

    private final NotificationSender sender;

    NotificationListener(NotificationSender sender) {
        this.sender = sender;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        sender.sendOrderReceived(event.orderId());
    }
}
```

`@ApplicationModuleListener` supports post-commit transactional and asynchronous event handling when backed by appropriate Spring Modulith infrastructure. Enable async processing, configure a transaction manager/executor, and consider the Event Publication Registry if recovery from listener failures is required.

Be careful to distinguish **"order received"** from **"payment/reservation confirmed."** `OrderPlaced` is not sufficient basis for a "your order has been paid" email. If the business requires a final confirmation email, the consumer should listen to an event representing the final state, such as `OrderConfirmed`.

### 8.3. Why is the redesigned layout usually more cohesive?

- `orders` decides and protects order lifecycle state.
- `inventory` owns how stock is reserved and released.
- `payments` owns provider integration and payment transaction states.
- `notifications` owns templates, channels, and delivery history.
- The `OrderPlaced` contract describes a business event without forcing consumers to access the publisher's entities or repositories.

Each module has clearer reasons to change. However, **the overall system becomes more complex in coordinating multi-step flows**; you must test error handling, pending states, compensation, and retries. If a rule demands immediate consistency, keeping it within the same transactional boundary may be more accurate than splitting merely to raise a rubric score.

## 9. What does Spring Modulith help evaluate?

Spring Modulith can **detect modules by package**, verify dependencies, and support testing. These provide supplementary technical evidence, not a direct cohesion score.

### 9.1. Verifying architectural dependencies

A commonly used test:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTests {

    @Test
    void moduleBoundariesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is the Spring Boot application class in `com.example.shop`. By convention, direct subpackages typically represent application modules. `verify()` checks architectural rules supported by Modulith, including invalid dependencies per module configuration.

For example, `notifications` should import `orders.OrderPlaced` (public API) rather than `orders.internal.OrderRepository`. If `verify()` PASSES, that **does not prove** all classes inside `orders` serve a single capability.

### 9.2. Focused testing on a single module

You can use `@ApplicationModuleTest` to bootstrap a test context for a module and evaluate its use cases:

```java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrderModuleTests {

    @Autowired OrderService orders;
    @Autowired PublishedEvents publishedEvents;

    @Test
    void creatingOrderPublishesOrderPlaced() {
        PlaceOrderCommand command = OrderFixtures.validCommand();
        var id = orders.placeOrder(command);

        assertThat(publishedEvents.ofType(OrderPlaced.class))
                .anySatisfy(event ->
                        assertThat(event.orderId()).isEqualTo(id));
    }
}
```

`OrderFixtures.validCommand()` is merely an illustrative fixture helper to define in a real project. This test verifies that **the publisher emits the event**, not that an async consumer handled it or that the registry marked the publication completed.

When evaluating cohesion, use module tests to ask: "Can this module's core use cases and invariants be expressed and tested consistently right inside this module?" If an order test always has to spin up the mail sender, payment adapter, and inventory persistence just to check a single order rule, that is a signal worth investigating. Still, complex test dependencies can also come from suboptimal Spring context setup; distinguish test configuration issues from architectural problems.

### 9.3. Using module diagrams and event flows in reviews

Spring Modulith's module documentation features, when configured for your version, reveal dependencies and interaction types between modules. During reviews:

1. Check whether modules import another module's API intentionally.
2. Check whether events in business flows have the right **owner** and **semantics**.
3. Compare actual dependencies against the goal of one capability per module.
4. Check whether event-publishing or event-receiving classes carry too many integration responsibilities.

Do not use event count as a measure of cohesion. A module with multiple well-justified lifecycle events can still be highly cohesive; a module with a single `GenericChanged` event can still hide multiple unrelated responsibilities.

## 10. Checking cohesion across application event communication

Application events reduce coupling at the call site, yet **cannot fix a low-cohesion module on their own**. Distinguish four cases.

### 10.1. Events describing a business fact

`OrderPlaced`, `PaymentSucceeded`, or `StockReservationRejected` clearly state **what happened** and which module has the authority to assert it. Consumers can react within their own scope of responsibility.

Event contracts should be stable, carry just enough data, and avoid directly passing entities with lazy loading or internal object references. Payloads carrying `orderId` can be used to query a public API when genuinely needed, while avoiding coupling consumers to the publisher's private repository.

### 10.2. Events overused to replace internal calls

If `OrderService` emits `CalculateTotalRequested` and a listener in the same module handles it to perform a mandatory calculation before returning a result, control flow becomes hard to follow without improving cohesion. A synchronous method or domain-service call inside the same module is usually clearer.

Use events when there is a **business event** with independent producers/consumers or a need for post-commit handling. There is no need to turn every method call into an event.

### 10.3. Events forming a cross-module business workflow

An order may transition through `PENDING` → `RESERVED` → `PAID` → `CONFIRMED`. High cohesion in each module can still be maintained if:

- Each module owns the **state and rules** of its own capability.
- The coordination mechanism has clear accountability and handles event ordering, timeouts, and failure branches.
- Consumers are idempotent when receiving redelivered events from retries or replay.
- No module directly modifies another module's internal data.

If listeners everywhere must understand the entire business logic of other modules, capability boundaries are misaligned or choreography has become unmanageable.

### 10.4. Splitting modules while leaking invariants

For example, `orders` creates a `CONFIRMED` order immediately when publishing `OrderPlaced`, while `inventory` may fail to reserve stock post-commit. When the business defines "`CONFIRMED` = stock guaranteed," an invariant has been violated.

The fix does not always require merging classes back together; you can adjust order states, coordinate the workflow, or use synchronous calls when consistency must be immediate. **Evaluating cohesion must always stay anchored to business correctness**, not merely package splits.

## 11. Balancing cohesion with operational complexity

### 11.1. When should you split a module?

Consider splitting when multiple pieces of evidence align:

- Two groups of use cases have distinct purposes and data owners.
- Change history shows they usually change for independent reasons.
- Their data and invariants can be governed across clear public boundaries.
- Communication via APIs or application events has clear error-handling semantics.
- Maintainability and testing gains outweigh coordination overhead.

If ownership and transaction boundaries are not yet clear, moving classes into new packages may only be a **cosmetic split**.

### 11.2. When should you merge modules?

Consider merging or adjusting boundaries when:

- Two modules always change together for a single shared invariant.
- Most use cases require tight, continuous, back-and-forth synchronous calls.
- Most events merely mimic internal method-call steps.
- Core behavior requires an atomic transaction that the split design is awkwardly simulating.
- A single data owner cannot be identified despite attempts to design public APIs.

Merging does not mean arbitrarily increasing coupling. The goal is creating boundaries **truer to the domain**.

### 11.3. Avoid overly granular modules

A module containing a single entity, repository, or event is not inherently more cohesive. Over-fragmentation multiplies interfaces, events, transaction boundaries, dependencies, and test setups. Think in terms of **the size of a business capability**, rather than aiming for "one class per module."

### 11.4. Avoid bloating a `common` module

Truly technical, stable components can be shared. However, when `common` holds `OrderCalculator`, `PaymentRules`, `StockPolicy`, and `EmailTemplate`, it has become a catch-all for unrelated responsibilities.

Review each class by asking: "What makes this class change, and which capability owns that decision?" Then move it back to its rightful module; keep only genuinely shared, sufficiently stable abstractions.

## 12. Review checklist and hands-on exercises

### Pre-conclusion checklist

- [ ] The module can be described by one consistent business capability.
- [ ] Core classes serve the same use cases, data, and rules.
- [ ] Key invariants have a defined owner and transaction boundary.
- [ ] Unrelated changes can evolve relatively independently.
- [ ] No other module directly edits internal repositories or entities.
- [ ] Event contracts describe business outcomes without leaking implementations.
- [ ] Post-commit listeners are not mistaken for atomic synchronous execution.
- [ ] Duplicate events, failures, replay, and stale publications are handled when required by the business.
- [ ] `ApplicationModules.verify()` PASSES for the defined module boundaries.
- [ ] The rubric is documented with evidence and business exceptions are explained.

### Exercise 1 — Evaluate an overloaded module

Given a system with a `sales` package containing `OrderEntity`, `OrderRepository`, `OrderService`, `MailSender`, `StockUpdater`, and `PaymentProviderClient`. Build a capability table for each class, score the 5-criterion rubric, and propose a post-review module structure. Specify which parts must run inside the order-creation transaction and which can run post-commit.

**Hint:** You might propose `orders`, `inventory`, `payments`, and `notifications`. Before making payment or stock reservation asynchronous, clarify order states and mandatory invariants.

### Exercise 2 — Compare two event patterns

Consider two options:

**Option A:** `orders` publishes `OrderPlaced` after saving the order; `notifications` listens to send an "order received" email.

**Option B:** `orders` sequentially publishes `CalculatePriceRequested`, `ValidateAddressRequested`, and `SaveOrderRequested` so listeners complete three mandatory steps before `placeOrder()` returns.

Answer which option better fits application-event communication and why. Assess the risks if Option B's steps execute post-commit or asynchronously.

**Hint:** A is a business event with relatively independent side effects. B resembles scattering one transaction and one core use case across hard-to-control steps; review module boundaries and synchronous calls instead.

### Exercise 3 — Cross-check with change history

Take 10–20 representative business changes from an application, group them by capability, and compute the isolated change ratio as defined in Section 7.1. Pick three cross-module changes and explain whether they stem from:

1. Valid business coordination.
2. Necessary event/API contract evolution.
3. A misaligned responsibility boundary.

From there, propose **one** high-value refactoring and write the tests that must remain stable before and after refactoring.

## 13. Key takeaways

**High cohesion** means components within a module collaborate on one clear business responsibility, have consistently owned data and invariants, and change together for closely aligned reasons. Cohesion evaluation must start from the domain and concrete evidence; counting classes, imports, or events only helps spot anomalies.

In **Spring Modulith Application Events**, use application events so modules with distinct responsibilities communicate through well-defined contracts, especially for side effects that can run post-commit. When refactoring, protect synchronous invariants, transaction boundaries, idempotency, and publication recovery. Spring Modulith tooling helps **verify boundaries and test behavior**; deciding whether a module boundary is truly cohesive still rests on the development team's domain design.
