# Responsibility Boundaries of Methods, Classes, and Modules

A feature may work correctly yet be very difficult to change if all rules live inside one large method, a single class both handles business logic and sends emails, or modules continuously access each other's internal details. When that happens, a small request such as "change the free-shipping threshold" can lead to modifying data persistence and notification code, even though those parts have nothing to do with the fee policy.

In the **Structure and Dependencies** chapter of `CODE_QUALITY_FUNDAMENTALS`, we learn how to define **responsibility boundaries for methods, classes, and modules**. This is the foundation for evaluating whether source code is **reliable, understandable, and easy to change**. The key mindset is placing behavior where responsibility is clear, limiting the details each part needs to know, and keeping common changes within a reasonable scope.

After this lesson, you will be able to distinguish responsibilities across three levels, recognize signs that a boundary is being crossed, redesign a simple Java example, and explain why **splitting into more classes** does not necessarily produce a better structure.

## 1. What Is a Responsibility Boundary?

**Responsibility** is the portion of work, rules, or decisions that a unit of code is assigned to execute and maintain. A **responsibility boundary** defines what belongs to that unit, what belongs to other units, and which contract the two sides interact through.

Take an online store's order placement feature as an example:

- Determine the shipping fee based on the order subtotal and VIP customer status.
- Calculate the total amount payable.
- Persist the order result.
- Send a confirmation notification.

These tasks are related within one workflow, yet they **do not necessarily belong to the same responsibility at every level**. An orchestration method may call all four steps to complete an order, while the shipping fee rules, database persistence mechanism, and notification delivery mechanism can still be owned by different components.

Three common levels:

| Level | Question to Answer | What the Boundary Should Express |
| --- | --- | --- |
| **Method** | What named behavior does a single call to this perform? | Inputs, outputs, side effects, and steps that directly serve that behavior |
| **Class** | Which group of rules is this object or service responsible for? | State, invariants, related methods, and allowed collaborator objects |
| **Module** | What capability does this functional/business-domain part own, and what does it expose externally? | Public API, exchanged data types, dependencies, and internal implementation details |

In Java, a module in the design sense can be a **package, a group of packages, a library, or a deployable component**. Java also has the **Java Platform Module System (JPMS)** with `module-info.java`; that is one specific mechanism for organizing code and declaring dependencies. Not every design-level module boundary must be implemented using JPMS or split into a microservice.

**The purpose of boundaries is to reduce what a maintainer must keep in mind when changing a piece of code.** When understanding a rule, they should know where to look, what to test, and which components might be affected.

## 2. Method-Level Boundaries: A Behavior That Is Easy to Call and Understand

A method should have a **consistent purpose** that its name, parameters, and return value clearly express. A good method does not necessarily have only one statement; it can include multiple steps if all of them serve a single behavior at the same level of abstraction.

Example of a shipping fee calculation method:

```java
final class ShippingFeePolicy {
    private static final long FREE_THRESHOLD_VND = 300_000L;
    private static final long STANDARD_FEE_VND = 30_000L;

    long calculate(long subtotalVnd, boolean isVip) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Subtotal must be nonnegative");
        }

        if (isVip || subtotalVnd >= FREE_THRESHOLD_VND) {
            return 0L;
        }

        return STANDARD_FEE_VND;
    }
}
```

The `calculate` method has a task that can be explained concisely: **calculate the shipping fee from the merchandise subtotal and VIP status**. Checking for negative values and selecting the fee tier both directly serve that task. There is no need to extract every `if` statement into another method just to achieve "one thing."

Conversely, the method below begins crossing boundaries:

```java
void calculateAndSaveAndEmail(OrderDraft order) {
    long fee = calculateShippingFee(order);
    long total = Math.addExact(order.subtotalVnd(), fee);
    database.insertOrder(order.id(), total);
    smtp.sendReceipt(order.id(), total);
}
```

The `OrderDraft`, `database`, and `smtp` objects in this example are assumed to already exist; this is a structural illustration. The method mixes **business rule calculation**, **data persistence**, and **external communication**. A change in how the fee is calculated could force a maintainer to open code containing database connections and email sending.

However, a distinction is also needed: a higher-level method named `checkout` *can* sequentially call components that calculate the fee, save the order, and send the confirmation. If its job is **orchestrating the checkout workflow**, calling multiple components may itself be its responsibility.

### 2.1. When Should You Split a Method?

Consider splitting when one or more of these signs appear:

1. **Hard to express with a meaningful name:** The name has to string together too many verbs belonging to different goals.
2. **Code blocks with independent reasons to change:** Updating the fee calculation rule should not require modifying email formatting logic.
3. **Mixed levels of abstraction:** The first half describes business rules, while the second half manipulates individual SQL fields or protocol headers.
4. **Hard-to-control dependencies:** Testing a pure calculation requires opening a network connection or database.
5. **Hard-to-trace inputs, side effects, or error flows:** A method both returns a result and silently mutates state in multiple places.

Before splitting, try **renaming variables, grouping meaningful conditions, using clear data types, and reducing unnecessary branches**. Extracting too many tiny methods can force readers to jump through dozens of calls just to understand a simple algorithm.

### 2.2. The Method Contract Is Part of the Boundary

A method with a clear boundary needs to make explicit:

- **Inputs:** data types, validity constraints, and preconditions.
- **Outputs:** what the result means, and whether it can be empty/null.
- **Side effects:** whether it writes data, sends notifications, mutates state, or makes network calls.
- **Errors:** when it throws an exception or returns a failure state.
- **Guarantees:** which data and invariants remain true after successful completion.

For example, `ShippingFeePolicy.calculate` neither writes data nor makes network calls. Therefore, we can test the rule using concrete inputs without spinning up the entire sales system.

## 3. Class-Level Boundaries: Grouping Behaviors That Share a Reason to Change

A class can contain multiple methods and still have **one cohesive responsibility**. The related property is **cohesion (internal unity)**: do the parts of the class together serve one purpose?

For example, `ShippingFeePolicy` can have a method to calculate the fee and a method to determine free-shipping eligibility. Both relate to the same shipping policy. By contrast, an `OrderManager` class that calculates tax, manages SMTP, builds SQL statements, formats PDFs, and checks authorization is likely bundling multiple responsibilities with different change lifecycles.

The **Single Responsibility Principle (SRP)** is often stated briefly as: a class should have **one reason to change**. A more practical phrasing is: a class should serve one group of rules or change needs with a **clear owner**, rather than mixing decisions coming from independent responsibility groups.

| Where Does the Change Originate? | Component That Should Bear Primary Responsibility |
| --- | --- |
| The free-shipping policy changes its threshold | `ShippingFeePolicy` |
| Order storage migrates from JDBC to another technology | Storage adapter/repository implementation |
| Confirmation content or delivery provider changes | Notification component |
| Checkout workflow sequence changes | Checkout orchestration component |
| Acceptance criteria for input data change | Contract/validation where that rule is owned |

Boundaries cannot be inferred solely from **line count** or **method count**. A 200-line class with one clear responsibility can be easier to maintain than five classes that merely forward data to one another. Conversely, a 50-line class can still contain three unrelated sets of rules.

### 3.1. Hiding Implementation Details

A good class does not merely group functions—it also **retains control over the data and invariants it owns**. For example:

```java
import java.util.Objects;

final class CustomerEmail {
    private final String value;

    CustomerEmail(String value) {
        Objects.requireNonNull(value, "value");
        if (value.isBlank() || !value.contains("@")) {
            throw new IllegalArgumentException("Invalid email");
        }
        this.value = value;
    }

    String value() {
        return value;
    }
}
```

This is a minimal example of a domain-meaningful data type, **not** a full validator for email addresses under every standard. The takeaway is that outsiders cannot directly modify the `value` field, and the constructor enforces the defined condition. If validation requirements become more complex, the contract and logic should be updated accordingly.

Hiding details does not mean every field must automatically get a getter/setter. Exposing operations that carry **meaning in the business domain** usually preserves boundaries better than opening all state for arbitrary modification anywhere.

## 4. Java Example: From a Do-Everything Class to Clear Responsibilities

Suppose the illustrative requirements are: VIP customers get free shipping; regular customers with a merchandise subtotal of **300,000 VND** or more get free shipping; all remaining valid cases pay **30,000 VND**. During checkout, the system calculates the total amount, saves the result, and sends a confirmation notification.

### 4.1. Version Combining Rules, Storage, and Notification

```java
final class CheckoutManager {
    private final JdbcOrderRepository database = new JdbcOrderRepository();
    private final SmtpReceiptSender email = new SmtpReceiptSender();

    void checkout(OrderDraft order) {
        long shippingFee = (order.vip()
                || order.subtotalVnd() >= 300_000L)
                ? 0L : 30_000L;

        long total = Math.addExact(order.subtotalVnd(), shippingFee);
        OrderReceipt receipt = new OrderReceipt(
                order.id(), order.subtotalVnd(), shippingFee, total);

        database.save(receipt);
        email.send(receipt);
    }
}
```

This is an **illustration of an initial organization**: the types `OrderDraft`, `OrderReceipt`, `JdbcOrderRepository`, and `SmtpReceiptSender` are assumed to exist, not a standalone runnable snippet. Even if current behavior is correct, `CheckoutManager` depends directly on the fee policy, the storage class, and the email sender class.

There are concrete drawbacks:

- Changing the free-shipping threshold requires editing a class that also contains I/O orchestration.
- Replacing SMTP or the database requires changing the business logic class itself.
- Testing that VIPs get free shipping may become coupled to instantiating and connecting real infrastructure.
- The fee rule risks being duplicated if another place also needs to calculate shipping fees.

### 4.2. Version with Clearly Separated Responsibilities

The Java 17 snippet below can be placed in a single package for illustration and split into corresponding files in a real project:

```java
import java.util.Objects;

record OrderDraft(String id, long subtotalVnd, boolean vip) {
    OrderDraft {
        Objects.requireNonNull(id, "id");
        if (id.isBlank() || subtotalVnd < 0) {
            throw new IllegalArgumentException("Invalid order draft");
        }
    }
}

record OrderReceipt(
        String orderId,
        long subtotalVnd,
        long shippingFeeVnd,
        long totalVnd) {}

final class ShippingFeePolicy {
    private static final long FREE_THRESHOLD_VND = 300_000L;
    private static final long STANDARD_FEE_VND = 30_000L;

    long calculate(OrderDraft order) {
        Objects.requireNonNull(order, "order");
        return (order.vip() || order.subtotalVnd() >= FREE_THRESHOLD_VND)
                ? 0L : STANDARD_FEE_VND;
    }
}

interface OrderRepository {
    void save(OrderReceipt receipt);
}

interface ReceiptSender {
    void send(OrderReceipt receipt);
}

final class CheckoutService {
    private final ShippingFeePolicy feePolicy;
    private final OrderRepository orders;
    private final ReceiptSender receipts;

    CheckoutService(
            ShippingFeePolicy feePolicy,
            OrderRepository orders,
            ReceiptSender receipts) {
        this.feePolicy = Objects.requireNonNull(feePolicy);
        this.orders = Objects.requireNonNull(orders);
        this.receipts = Objects.requireNonNull(receipts);
    }

    OrderReceipt checkout(OrderDraft order) {
        Objects.requireNonNull(order, "order");

        long fee = feePolicy.calculate(order);
        long total = Math.addExact(order.subtotalVnd(), fee);

        OrderReceipt receipt = new OrderReceipt(
                order.id(), order.subtotalVnd(), fee, total);

        orders.save(receipt);
        receipts.send(receipt);
        return receipt;
    }
}
```

Here are the concrete boundaries:

| Unit | Primary Responsibility | What It Does Not Need to Know |
| --- | --- | --- |
| `OrderDraft` | Carry input data and enforce minimum validity rules of a draft order | SQL, SMTP, how fees are calculated |
| `ShippingFeePolicy` | Select the fee tier from the free-shipping policy | Database, email, order saving workflow |
| `OrderReceipt` | Carry calculation results needed between steps | How it is saved, how it is sent |
| `OrderRepository` | Contract for persisting an order receipt | Specific storage technology |
| `ReceiptSender` | Contract for sending confirmation | Specific email or notification provider |
| `CheckoutService` | Orchestrate steps to complete the checkout task | JDBC details, SMTP, specific fee formula |

`CheckoutService.checkout` still has multiple steps: calculate fee, create receipt, save, then send. That is **appropriate** if the class's responsibility is orchestrating the checkout use case. You should not force every call into a new class just to chase "single responsibility."

Infrastructure implementations such as `JdbcOrderRepository` or `SmtpReceiptSender` can implement the two interfaces. The application selects which implementations are passed into the constructor at the wiring location (composition root). This way of providing dependencies is called **constructor injection**; you do not need a DI framework to apply the principle.

**Scope note:** This example focuses on responsibility boundaries and does not yet implement transactions, network error handling, or idempotency. If saving the order succeeds but sending the notification fails, the system could end up in an inconsistent state and the method throws an error after data has already been written. In real production systems, an appropriate mechanism must be designed—such as an outbox, queue, controlled retries, or decoupling notification delivery from the order transaction.

### 4.3. Tests Demonstrate How the New Boundaries Aid Verification

Because the fee calculation sits separately and side-effecting dependencies are injected through interfaces, behavior can be verified without a real SMTP server or database.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class CheckoutServiceTest {
    @Test
    void chargesStandardShippingThenSavesAndSends() {
        List<String> calls = new ArrayList<>();

        OrderRepository fakeOrders =
                receipt -> calls.add("save:" + receipt.orderId());
        ReceiptSender fakeSender =
                receipt -> calls.add("send:" + receipt.orderId());

        CheckoutService service = new CheckoutService(
                new ShippingFeePolicy(), fakeOrders, fakeSender);

        OrderReceipt receipt =
                service.checkout(new OrderDraft("ORD-1", 250_000L, false));

        assertEquals(30_000L, receipt.shippingFeeVnd());
        assertEquals(280_000L, receipt.totalVnd());
        assertEquals(List.of("save:ORD-1", "send:ORD-1"), calls);
    }

    @Test
    void vipAndThresholdOrdersHaveFreeShipping() {
        ShippingFeePolicy policy = new ShippingFeePolicy();

        assertEquals(0L,
                policy.calculate(new OrderDraft("VIP", 50_000L, true)));
        assertEquals(0L,
                policy.calculate(new OrderDraft("AT-LIMIT", 300_000L, false)));
        assertEquals(30_000L,
                policy.calculate(new OrderDraft("BELOW", 299_999L, false)));
    }
}
```

These JUnit 5 tests check the calculation, boundary cases, and **call ordering in the orchestration flow**. They do not verify the real database adapter or real notification service themselves; those components require corresponding integration tests.

The new structure lets us test **"Is the free-shipping rule right?"** without knowing storage details, and **"In what order does checkout invoke its steps?"** without connecting to infrastructure. That is concrete evidence of the benefit of boundaries, rather than a vague remark that "the code is cleaner."

## 5. Module-Level Boundaries: Who Owns Contracts and Dependencies?

When many classes collaborate, another layer of organization is needed: **modules**. A module boundary delineates a group of capabilities, data types, and APIs that other parts are allowed to use, while hiding internal implementation.

In a small system, you can start with a logical organization like this:

```text
checkout/
  domain/
    OrderDraft.java
    OrderReceipt.java
    ShippingFeePolicy.java
  application/
    CheckoutService.java
    OrderRepository.java
    ReceiptSender.java
  infrastructure/
    JdbcOrderRepository.java
    SmtpReceiptSender.java
  api/
    CheckoutController.java
```

This is an **illustrative organization**, not a mandatory layout. In real products, where data types and contracts live depends on the business domain, module size, and architectural conventions. The files in section 4.2 will need appropriate `package` declarations and visibility modifiers when split across packages.

The key point to notice is **source-code dependency direction**:

```mermaid
flowchart LR
    API["API / Controller"] --> APP["Application / Checkout"]
    APP --> DOM["Domain / ShippingFeePolicy"]
    DB["Infrastructure / Database adapter"] --> APP
    MSG["Infrastructure / Notification adapter"] --> APP
```

In the diagram, arrows indicate **which side needs to know the other's contract or types at compile time**, not necessarily the runtime call direction. `CheckoutService` calls `OrderRepository.save`; the JDBC adapter implements the interface published by application and therefore has a source-code dependency on the application contract. The composition root passes an adapter instance to the service. This mindset keeps the application layer from directly importing concrete connection types.

### 5.1. What to Expose and What to Hide

A well-communicating module should expose **needed capabilities**, for example:

- `checkout(orderDraft)`: accepts a checkout request with a clear contract.
- `calculate(orderDraft)`: calculates fees according to rules owned by the module.
- `save(orderReceipt)`: persistence contract with defined error semantics.

Other parts should not need to know SQL table names, how emails are constructed, internal configuration variables, or temporary internal algorithm state. If changing those details still forces updates across multiple other modules, the boundary may be leaking.

**Information hiding** does not mean wrapping everything in an interface. The goal is to isolate decisions that are likely to change and expose only what callers genuinely need.

### 5.2. Do Not Confuse Module Boundaries with Process Splitting

Splitting a Java package into a build module or microservice can enable independent deployment, but it simultaneously increases communication overhead, monitoring complexity, API versioning, and distributed error handling. **Responsibility boundaries can be enforced right inside a monolith application.**

When there is no reason for independent deployment, a monolith with clear modular organization is often sufficient to achieve understandability and maintainability. If you must split into separate services, you also need to evaluate data ownership, network contracts, consistency, and operational workflows.

## 6. Relationship Between Cohesion, Coupling, and Responsibility

Two concepts frequently appear when evaluating boundaries:

- **Cohesion (internal unity):** Do the methods and data together serve one meaningful responsibility?
- **Coupling (degree of interdependence between parts):** How many details of another part must a part know, and how far do changes on one side ripple into the other?

Typically, we aim for **high cohesion** and **controlled coupling**. Yet "low coupling" does not mean zero dependencies. `CheckoutService` still needs the repository and receipt-sender contracts; those dependencies reflect real workflow requirements.

Several dependency patterns to watch out for:

| Dependency Pattern | Example | Possible Consequence |
| --- | --- | --- |
| Dependency on infrastructure details | Service opens JDBC connections or configures SMTP itself | Hard to swap technology, hard to test in isolation |
| Dependency on internal data | Another module directly reads internal tables or fields | Data structure changes ripple widely |
| Circular dependency | Package A imports B, B imports C, C imports A | Unclear ownership, hard to split and test |
| Dependency on implicit convention | Must call `init()` before `send()`, though the API does not show it | Wrong call order causes hard-to-find bugs |
| Reasonable contract dependency | Service uses `OrderRepository` with a clear `save` method | Collaborates without knowing implementation details |

You cannot count `import` statements and conclude code quality. Two modules that do not import each other can still be tightly coupled by **mutating the same database table** or relying on an implicit call order. Conversely, multiple classes importing one stable contract can be a sound design.

## 7. Recognizing Misplaced Boundaries

During code review, look for evidence in **actual change requests** rather than judging purely by file size.

| Symptom | Investigation Question | Improvement Direction |
| --- | --- | --- |
| One method handles multiple kinds of side effects | Can a single primary behavior be described clearly? | Extract steps belonging to other responsibilities; keep an orchestration method if needed |
| One class has multiple independent reasons to change | Do these rules share an owner and lifecycle? | Regroup responsibilities that have genuine cohesion |
| Every database change requires editing business logic | Does the business component know too many storage details? | Define an appropriate contract and adapter at the infrastructure boundary |
| Modules A and B constantly mutate each other's state | Who truly owns that data or invariant? | Clarify ownership and permitted operations |
| Testing a calculation requires booting the whole app | Are there unnecessary or hardcoded dependencies? | Isolate the calculation and make dependencies explicit |
| One small change requires editing many places | Is a rule duplicated or is a contract too broad? | Consolidate the rule at its authoritative owner; narrow the interface |
| Many classes are just one-line pass-throughs | Does this layering provide a useful boundary? | Merge classes or remove abstractions that add no value |

### Thought Exercise: Imagine a Change

Ask: **"If tomorrow we lower the free-shipping threshold to 250,000 VND, where do we have to make edits?"**

With the structure in section 4.2, the primary place responsible is `ShippingFeePolicy` along with its rule tests. `CheckoutService` still calls the fee policy through the same contract and does not need to know the concrete threshold number.

If you switch notification delivery from email to another service while keeping the `ReceiptSender` contract, the change can stay concentrated in the adapter and composition root. If a new requirement shifts from "send email" to "send via the customer's chosen channel," the contract itself may also need to change; **a good boundary does not guarantee every change touches only a single file**.

## 8. Common Mistakes When Trying to Split Responsibilities

### 8.1. Treating "Single Responsibility" as "One Line" or "One Method"

There is no need to turn every addition, condition, and function call into its own class. Doing so increases the number of places to search and causes readers to lose context. Responsibility is defined by **purpose and reason to change**, not statement count.

### 8.2. Creating a `Utils` Class to Dump Everything Without a Home

Names like `Utils`, `CommonHelper`, or `Manager` can be reasonable if their scope is genuinely well defined, but they often hide overly broad responsibilities. Do not move every hard-to-categorize snippet into one bucket; ask **which domain the rule belongs to and who is responsible for maintaining it**.

### 8.3. Adding an Interface for Every Class Without Creating a Boundary

Adding an interface with only one implementation does not automatically reduce coupling. An interface is useful when it **expresses a consumer's need**, isolates changing details, or enables appropriate testing and substitution. If it brings no clear benefit, a concrete class with a small API can be easier to understand.

### 8.4. Hiding Dependencies Behind a Pointless Wrapper

A wrapper that forwards every parameter and behavior of an external library verbatim may fail to create a good boundary. If the new interface mirrors the entire infrastructure API, business code remains tied to that library's model. A contract should reflect **business needs**, not merely rename a class.

### 8.5. Splitting Modules Too Early

A small system can start with a few clearly named packages. Setting up dozens of build modules, complex dependency graphs, and separate publishing pipelines can outweigh the benefits gained. Design should match the team's scale, change frequency, and operational capacity.

### 8.6. Splitting Classes Without Addressing Transaction Correctness

For example, `CheckoutService` saves the order and then sends confirmation. Separating the repository and sender helps manage dependencies, yet **does not automatically guarantee** both operations succeed together. You must consider business guarantees, network failures, transactions, retries, and idempotency. Good boundaries support reliable design; they do not replace error handling.

## 9. A Practical Process for Setting Responsibility Boundaries

When designing new code or improving existing code, you can follow this sequence:

1. **Write goals in business language.** For example: "Calculate shipping fee," "Record order," "Send confirmation."
2. **Identify what can change independently.** Fee policy, storage location, delivery channel, and orchestration flow have different change sources.
3. **Choose method-level responsibilities.** Names should state behavior; avoid mixing very low-level technical steps with high-level business rules.
4. **Group methods and data into classes with clear cohesion.** A class owns closely related invariants or rules.
5. **Define module-level APIs and ownership.** Expose needed capabilities, hide internal details, and choose intentional dependency directions.
6. **Trace the path of a change request.** Test scenarios like changing the fee threshold, switching providers, or adding a notification channel: which places must be edited?
7. **Verify with tests and real maintenance practice.** Can the policy be tested alone, orchestration alone, and adapter alone? Can a newcomer find the right place to edit?
8. **Adjust granularity based on evidence.** If many intermediate layers cause more confusion than help, simplify. If changes keep spreading, revisit misplaced boundaries.

You do not need to optimize every structure on the first draft. For code that rarely changes, a simple and clear design is usually better than anticipating too many unsubstantiated future cases.

## 10. Self-Check Questions

**Question 1.** A `checkout()` method calls `calculateFee()`, `save()`, and `send()`. Does it definitely violate the Single Responsibility Principle?

*Hint:* No. If `checkout()`'s responsibility is orchestrating the order placement use case, the three calls can belong to the same high-level task. What to examine is whether each step hides its own details and whether ordering, side effects, and errors are controlled.

**Question 2.** `OrderManager` is 40 lines long but both writes SQL and formats emails. `ShippingFeePolicy` is 180 lines long but only handles multiple fee rules. Which class deserves a boundary review first?

*Hint:* `OrderManager` shows signs of mixing independent responsibilities despite having fewer lines. `ShippingFeePolicy` can still be cohesive if all methods serve the shipping fee policy together.

**Question 3.** After introducing the `OrderRepository` interface, swapping storage technology no longer changes `CheckoutService`. What does that prove, and what does it not prove?

*Hint:* It indicates that orchestration code has been decoupled from storage details. However, it does not prove that the new adapter works correctly, that the error-handling contract is adequate, or that the transaction is reliable.

**Question 4.** Two modules do not import each other, yet both write directly to the same orders table. Can we conclude coupling is low?

*Hint:* No. They still depend on the data structure and state transition rules. Data ownership and operational contracts need to be defined.

**Question 5.** Should `ShippingFeePolicy` be extracted into a microservice right away just to make it easier to test?

*Hint:* Usually unnecessary. A class or module within the same application with a clear API and dedicated tests can already achieve that goal. Splitting into an independent service adds network, operational, and consistency complexity.

## Key Takeaways

**Good responsibility boundaries clarify what behavior a method performs, which group of rules a class owns, and what capability a module provides to the rest of the system.** Methods should have clear purposes, classes should have high cohesion, and modules should expose necessary contracts while hiding implementation details.

Evaluate boundaries with one concrete question: **When a requirement changes, which parts truly need to change with it?** If changes frequently ripple into unrelated parts, that is a sign to revisit responsibilities and dependency directions. A sound structure makes source code **easier to understand, easier to test, and safer to change** over long-term development.
