# Modularity and Dependency Coupling

A feature may work properly today yet become hard to modify tomorrow if a small change in one place forces developers to edit many other places. A common culprit is **how modules are divided and how they depend on one another**.

In the **Quality Dimensions** chapter of `CODE_QUALITY_FUNDAMENTALS`, we examine two questions: *Is source code organized into parts with clear responsibilities?* and *How much does each part need to know about the rest?* These are crucial attributes for judging whether code is reliable, understandable, and easy to change.

After this lesson, you can identify module boundaries, distinguish **cohesion** from **coupling**, recognize risky dependencies, and apply several ways to reduce coupling in Java.

## 1. What Is a Module and Why Modularize?

A **module** is a unit of code organization responsible for a group of related responsibilities and exposing a well-defined way for other parts to interact with it. Depending on scale, a module can be a class, a package, a library, a major business area, or an independently deployable component.

In Java, the word *module* also has a specific technical meaning regarding the **Java Platform Module System (JPMS)** and `module-info.java`. This lesson uses *module* in the general software-design sense: a boundary of responsibility, without requiring JPMS or microservices.

For example, a retail system has these responsibilities:

- **Order management:** validate and record new orders.
- **Pricing:** apply pricing and promotion rules.
- **Payment:** integrate with payment gateways and handle outcomes.
- **Notification:** send confirmation messages to customers.

If all responsibilities sit inside one thousand-line class, someone modifying notifications may have to read pricing and payment logic as well. Splitting along sensible boundaries helps developers focus on each part and shrinks the scope to inspect when changes occur.

A well-designed module typically exhibits three traits:

1. **Clear purpose:** You can explain what that part is responsible for in a couple of sentences.
2. **Clear interface:** External parts use the module through published methods or contracts instead of reaching directly into internal details.
3. **Hidden implementation details:** Changing storage mechanisms, algorithms, or internal libraries does not necessarily force external callers to change.

Modularity is valuable because it creates **boundaries for reasoning, testing, and changing**. Clear boundaries also enable multiple team members to work in parallel with minimal interference in the same code areas.

## 2. Cohesion and Coupling: Two Complementary Perspectives

The two most important attributes for evaluating module structure are **cohesion** and **coupling**.

### 2.1. Cohesion: Do the Things Inside a Module Belong Together?

**Cohesion** measures how strongly the elements inside a module work together toward a single meaningful purpose.

Suppose a `Utils` class sends emails, computes taxes, formats dates, and queries a database. Its methods may work fine, yet the class lacks a unified responsibility. This is a sign of **low cohesion**: you must find, understand, and edit unrelated behaviors in the same place.

By contrast, a `TaxCalculator` that handles only tax-calculation rules and helper methods directly supporting those rules usually has **higher cohesion**. Parts of the class change together when tax rules change.

A practical question is: **"Do the functions in this part typically change for the same reason?"** If the answer is no, the module boundary may be bundling distinct responsibilities together.

### 2.2. Coupling: What Must One Module Know About Another?

**Coupling** measures how tightly one module is bound to the interface, structure, implementation details, or behavior of another module.

For instance, `OrderService` instantiates `JdbcOrderRepository` directly, reads SQL table names, and builds queries itself. When the data schema changes, order business logic must change too. This signals **high coupling to storage details**.

If `OrderService` simply calls `OrderRepository.save(order)` while another component implements persistence, the business class depends far less on the specific database.

| Question | Cohesion | Coupling |
| --- | --- | --- |
| Subject of evaluation | Relationships **inside** a module | Relationships **between** modules |
| Usually desired state | Closely related responsibilities (**high**) | Controlled dependencies, minimal unnecessary bindings (**low**) |
| Unfavorable sign | One class doing many unrelated jobs | Small change in module A triggers edits across modules B, C, D |
| Design question | "Does this part have one clear purpose?" | "How many details of the other part must this part know?" |

**High cohesion and low coupling are guiding directions**, not slogans to pursue at any cost. A system still needs modules collaborating to deliver business value; the aim is keeping dependencies **necessary, explicit, and controllable**.

## 3. Where Do Dependencies Form?

Dependencies do not only appear when one class `import`s another. They can form at multiple levels:

| Dependency form | Example | Risk to check |
| --- | --- | --- |
| **Source-code dependency** | `OrderService` calls `JdbcOrderRepository` directly | Swapping implementation forces callers to edit or recompile |
| **Contract dependency** | Two modules share the `save(Order)` API | Changing signature, data meaning, or error rules impacts consumers |
| **Data dependency** | Two modules both mutate the orders table directly | Schema, rule, and data-lifecycle changes spread easily |
| **Temporal / ordering dependency** | Must call `initialize()` before `send()` without the API enforcing it | Calling in the wrong order causes runtime-only bugs |
| **Infrastructure dependency** | Business logic reads env vars or opens SMTP connections directly | Hard to test and hard to switch service providers |

This leads to a key observation: **fewer `import` lines do not equal fewer dependencies**. Two components that never call each other directly can still be tightly coupled through the same database table or an implicit convention.

### Cascading Change Scenario

Suppose operations switches email providers. If `OrderService` knows the SMTP sender class name, authentication setup, connection creation, and message formatting, developers may have to alter business code just to swap the notification channel.

```mermaid
flowchart LR
    A[OrderService] --> B[SmtpClient]
    A --> C[SMTP config]
    A --> D[Email template]
```

The diagram shows the business class depending directly on multiple technical details of sending email. When notification and order-business responsibilities intertwine, maintaining either becomes difficult.

## 4. Java Example: Reducing Coupling to Implementation Details

Consider the operation **place an order and send a confirmation**. To keep the example concise, assume `Order` data is already valid and components are wired at application startup. The issue under analysis is dependency boundaries, not the full transaction workflow.

### 4.1. Tightly Bound to Infrastructure

In an application with existing `JdbcOrderRepository` and `SmtpReceiptSender` classes, business code might be written as:

```java
final class PlaceOrderService {
    private final JdbcOrderRepository orders = new JdbcOrderRepository();
    private final SmtpReceiptSender receipts = new SmtpReceiptSender();

    void place(Order order) {
        orders.save(order);
        receipts.send(order.id());
    }
}
```

This is illustrative code; `JdbcOrderRepository`, `SmtpReceiptSender`, and `Order` are assumed to exist in the project. The code may behave as expected under normal conditions, yet `PlaceOrderService` **knows and instantiates** two concrete implementation classes.

Consequences:

- Replacing JDBC with another storage mechanism requires editing the business class.
- Testing without connecting to a database or SMTP server is hard because objects are hard-wired inside.
- Infrastructure configuration risks leaking into business orchestration code.

### 4.2. Passing Dependencies Through Explicit Contracts

We define the capabilities the business logic actually needs and pass objects providing those capabilities from outside via the constructor:

```java
import java.util.Objects;

record Order(String id, long totalVnd) {}

interface OrderRepository {
    void save(Order order);
}

interface ReceiptSender {
    void send(String orderId);
}

final class PlaceOrderService {
    private final OrderRepository orders;
    private final ReceiptSender receipts;

    PlaceOrderService(OrderRepository orders, ReceiptSender receipts) {
        this.orders = Objects.requireNonNull(orders);
        this.receipts = Objects.requireNonNull(receipts);
    }

    void place(Order order) {
        Objects.requireNonNull(order);
        orders.save(order);
        receipts.send(order.id());
    }
}
```

The example uses `record` (Java 16+) to keep order data concise. `totalVnd` illustrates a domain field, even though this simple placement operation does not use it yet.

`PlaceOrderService` still **depends** on saving orders and sending confirmations; what changed is that it depends on **stable contracts shaped by business needs** instead of class names, libraries, or infrastructure protocols. For example, `JdbcOrderRepository` and `SmtpReceiptSender` can implement the respective interfaces.

```mermaid
flowchart TB
    S[PlaceOrderService] --> R[OrderRepository]
    S --> N[ReceiptSender]
    J[JdbcOrderRepository] --> R
    E[SmtpReceiptSender] --> N
```

Arrows in the diagram indicate **source-code dependencies**: both business classes and implementations depend on the contracts, while the application decides which implementation to pass at initialization. When swapping SMTP for another provider without changing the `ReceiptSender` contract, you typically only update the implementation class and wiring configuration.

Here are two related but distinct ideas:

- **Dependency Injection (DI):** `PlaceOrderService` receives its dependencies via constructor instead of creating them itself. This is a way of supplying dependencies and does not necessarily require a framework.
- **Dependency Inversion Principle (DIP):** High-level business rules and low-level technical implementations both depend on appropriate abstractions, so technical details do not dictate business design. DI can help realize DIP, though the two concepts are not synonymous.

### 4.3. Easier Isolated Testing

Because dependencies are supplied from outside, we can test orchestration behavior using small substitutes without opening real connections:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class PlaceOrderServiceTest {
    @Test
    void savesOrderAndSendsReceipt() {
        List<Order> saved = new ArrayList<>();
        List<String> sentIds = new ArrayList<>();

        OrderRepository fakeRepository = order -> saved.add(order);
        ReceiptSender fakeSender = orderId -> sentIds.add(orderId);

        PlaceOrderService service =
                new PlaceOrderService(fakeRepository, fakeSender);
        Order order = new Order("ORD-001", 120_000);

        service.place(order);

        assertEquals(List.of(order), saved);
        assertEquals(List.of("ORD-001"), sentIds);
    }
}
```

This is a JUnit 5 test for the version in Section 4.2. It verifies the order is passed to the repository and the order ID to the receipt sender; this test **does not verify the ordering of the two calls** even though the method name suggests it. To verify ordering, record into a shared event list or use a call-verification tool. Integration tests remain necessary to verify the JDBC connection, real notification delivery, and application runtime wiring.

**Important limitation:** Splitting two interfaces does not automatically solve the scenario where saving the order succeeds but sending confirmation fails. In a real system, you may need retries, an outbox, or appropriate transaction handling. Good dependency design clarifies responsibilities; business consistency still must be designed and verified separately.

## 5. Identifying Circular Dependencies and Dependency Direction

A form of coupling that easily makes design hard to change is a **circular dependency**.

```mermaid
flowchart LR
    A[Order] --> B[Payment]
    B --> C[Notification]
    C --> A
```

If the three modules in the diagram depend on one another at the source-code level, they may have to be edited, compiled, or tested together. A lower-level module can also call back into a higher-level module in unpredictable ways. Not every dependency cycle causes immediate bugs, yet cycles commonly blur responsibility boundaries and enlarge the impact scope of changes.

Options to untangle cycles based on the actual root cause:

1. **Identify shared responsibility:** If multiple modules repeatedly call back and forth to enforce the same rule, consider placing that rule under one clear owner.
2. **Place the contract on the consumer side:** The business module can define the interface it needs; an external implementation provides behavior through that interface.
3. **Use events when appropriate:** After recording an order, the notification component can react to an event rather than requiring the order module to know about notifications. Switching to events means also designing delivery, error handling, and consistency mechanisms.
4. **Avoid meaningless middleman modules:** Routing a dependency cycle through a catch-all "Helper" class usually only hides the problem.

A helpful organizing direction is having stable business rules depend on **business-defined contracts**, while adapters connecting to databases or external services depend on those contracts. However, not every project needs a full multi-layered architecture: scope and complexity must fit actual needs.

## 6. How to Evaluate Modularity in a Project

Do not judge solely by class count, package count, or file length. A project with dozens of tiny classes can still be tangled, while a somewhat longer class owning one cohesive responsibility can be easier to maintain.

When reading a section of code, check for these signals:

| Observable sign | Inspection question | Potential improvement to consider |
| --- | --- | --- |
| One class does many different jobs | How many independent reasons could force edits to this class? | Separate responsibilities with distinct change lifecycles |
| Many classes read deeply into each other's internal state | Is there a clear interface for the needed behavior? | Encapsulate data and expose meaningful operations |
| Changing a library forces edits to business code | Does business logic depend on infrastructure details? | Introduce adapter boundaries or suitable contracts |
| Two packages import each other | Is there a dependency cycle or unclear responsibility split? | Review dependency direction and rule ownership |
| Unit tests always require opening DB or network calls | Are dependencies hard-coded or hidden in code? | Inject dependencies explicitly; use fakes/stubs where appropriate |
| A small requirement change touches numerous files | Which contracts is the change propagating through? | Reduce rule duplication, stabilize interfaces, place logic in the right home |

Dependency analysis tools can reveal which packages reference one another, and which modules have high outgoing dependencies (*fan-out*) or many dependents (*fan-in*). These numbers are **signals for investigation**, not absolute quality scores. For example, a core contract used by many modules can have high fan-in while still being well designed.

### Probing with a Hypothetical Change Request

A realistic evaluation technique is asking: **"If we switch email providers tomorrow, which parts must we edit?"**

- If edits stay localized to the email-sending adapter, wiring config, and related tests, boundaries are working well.
- If `OrderService`, `PricingService`, and `PaymentService` must all change because they embed SMTP details, technical coupling has spread too wide.
- If the change alters the business contract—such as shifting from "send email" to "notify via customer's chosen channel"—re-evaluate the API and rules. Do not force-fit the old interface just to avoid editing code.

Posing a concrete change helps the team see the **impact scope** instead of relying on subjective feelings about architectural elegance.

## 7. Trade-offs in Modularization

Good modularization does not mean splitting as small as possible.

**Too few modules:** Responsibilities pile into one place, branching multiplies, and finding the right edit spot is hard. As the team grows, developers frequently collide in the same code.

**Too many modules:** A simple business operation passes through numerous interfaces, adapters, DTOs, and pass-through classes. Readers constantly jump across files; wiring, debugging, and grasping the end-to-end flow become costly.

**Misplaced abstractions:** Creating a single-use interface merely to wrap a stable class that needs no substitution and forms no real responsibility boundary can just add busywork. Conversely, if an external library changes frequently or hinders testing, a small adapter yields practical value.

**Over-indirection:** Not every interaction should become an event or indirect call. When direct calls between two components sharing a concern are simple and stable, a clear method call can be far easier to follow than multiple intermediary layers.

Choose the level of modularization based on **well-grounded expected changes, current complexity, and operational cost**, while keeping a request's execution path reasonably easy to trace.

## 8. Self-Assessment Exercises

**Scenario 1.** An `OrderManager` class has methods `calculateTax()`, `saveOrder()`, `sendEmail()`, and `createPdfInvoice()`. What issue does this class exhibit?

*Hint:* Likely low cohesion due to multiple responsibilities with different reasons to change. Define the order module's core responsibility, then consider moving tax calculation, persistence, notifications, and PDF invoice generation to dedicated components; keep a coordination point if the workflow requires one.

**Scenario 2.** Two packages, `order` and `payment`, import classes from each other. What should you do first?

*Hint:* Map dependency directions and examine why they call back and forth. Check rule ownership, data-exchange contracts, and whether one dependency can move behind an interface or different boundary. Do not restructure just to erase an arrow on a diagram.

**Scenario 3.** After applying constructor injection, `PlaceOrderService` tests no longer need a real SMTP server. Can we conclude all email sending is now guaranteed correct?

*Hint:* No. Tests with fakes only verify the coordinator's behavior against the contract. You still need to verify the SMTP implementation, configuration, network errors, and failure-handling behavior in real deployment conditions.

**Scenario 4.** A package has 30 classes, all serving a single shipping-rate calculation rule. Must you split it into multiple packages solely to reduce class count?

*Hint:* No. Examine cohesion, understandability, public interfaces, and change scope. Class count alone is insufficient to evaluate modularity.

## Key Takeaways

**Good modularity** means dividing software into units with understandable responsibilities and clear interaction boundaries. **Cohesion** evaluates whether parts inside a module serve a unified purpose; **coupling** evaluates how tightly modules bind to one another.

When designing or reviewing Java code, favor necessary, explicit dependencies pointing toward suitable contracts, and avoid letting business code know excessive technical details. The ultimate goal is **changes with bounded scope, easy testability, and minimal cascading effects** — making source code reliable and evolvable over time.
