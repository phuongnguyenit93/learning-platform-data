# Internal Cohesion Within a Code Unit

> **Chapter:** Structure and Dependencies  
> **Module:** Code Quality Fundamentals (`CODE_QUALITY_FUNDAMENTALS`) — understanding the properties that determine whether source code is reliable, understandable, and easy to change.

## Learning Objectives

After this lesson, you will be able to:

1. Explain what **cohesion** means at the method, class, and module levels, and why it affects understandability, testability, and modifiability.
2. Identify when parts inside a code unit serve **a shared purpose** versus when they are grouped together out of convenience, generic naming, or project location.
3. Distinguish **cohesion** from **coupling (inter-unit dependency)**, avoiding treating them as the same metric.
4. Analyze a Java example with mixed responsibilities, propose new boundaries, and point out side effects, benefits, and costs of splitting.
5. Use questions about behavior, reasons to change, data invariants, and testing to evaluate cohesion instead of relying solely on line or method counts.

## 1. What Question Does Cohesion Answer?

Consider a class named `CustomerManager` with methods: calculate order total, export a customer CSV report, send a welcome email, and change shipping address. Everything is "customer-related," yet when a requirement changes the CSV format, price calculations, email content, and address rules have no reason to change alongside it.

Conversely, an `OrderPricing` class has operations to validate line items, calculate pre-discount subtotal, and apply discount policies. These operations together support **one clear responsibility**: determining the payable amount according to given rules.

**Internal cohesion within a code unit** describes the degree to which the unit's internal components **relate to one another to carry out a meaningful responsibility**. Components may be statements inside a method, methods/fields inside a class, or classes inside a module.

A unit with appropriate cohesion usually makes it easy to answer:

- **What job** does it exist to do?
- How does each internal part contribute to that job?
- Which **rules, data, and invariants** is it responsible for protecting?
- When a specific business change occurs, which parts within the unit need to change together?

Cohesion **is not synonymous with small code size**. A long algorithm with one consistent goal can be more cohesive than a short class containing three independent tasks. Nor does it mean every method in a class must access the same variable.

### Relationship to Code Quality

| Quality Aspect | When Cohesion Is Appropriate | When Responsibilities Are Mixed |
| --- | --- | --- |
| Understandability | Readers can identify the unit's purpose and rules | Must hold multiple unrelated concerns in mind |
| Modifiability | Rule edits typically stay localized in the area with clear ownership | Editing one task easily touches code for other tasks |
| Testability | Tests have clear scope and input conditions | Unrelated dependencies must be set up to test one behavior |
| Reliability | Invariants and side-effect boundaries are easy to spot | Unnecessarily shared state can cause cross-effects |
| Reusability | The unit has a clear enough contract to be used in the right context | Consumers are forced to pull in redundant behaviors or dependencies |

This is a design tendency, not an absolute guarantee: two separate units can still depend tightly on each other, making the system hard to modify.

## 2. Evaluating Cohesion at the Right Level

### 2.1. Inside a Method

Ask: *Are all steps necessary to complete one clearly named behavior?*

A method that computes tax, rounds, and adds it to the total can be very cohesive because all steps serve **calculating the after-tax amount**. If the method also resets user passwords and cleans periodic log files, those steps are hard to explain under the same goal.

A method with multiple steps does **not automatically** have low cohesion. An order placement flow may need validation, pricing, payment charging, and order persistence; if the method genuinely acts as a **use-case orchestrator**, consecutive steps can still serve one shared goal. What to check is whether it is implementing details of multiple unrelated rules itself or coordinating components that each own their responsibility.

### 2.2. Inside a Class

Ask: *Do the fields and methods together protect one concept or one group of invariants?*

For example, `BankAccount` has `deposit`, `withdraw`, and `balance`: three behaviors together maintain the invariant "balance must not be negative" if the contract specifies it. Keeping them close clarifies where balance changes are controlled.

A `Utilities` class containing URL encoding, tax calculation, and email sending cannot be explained by a single sufficiently concrete concept. The name "utilities" describes **how code was piled together**, not a responsibility.

A class does not need only one method to be "right." A cohesive class may have multiple helper methods to maintain invariants properly; conversely, a class with only one very long method can still shoulder too many responsibilities.

### 2.3. Inside a Module or Package

Ask: *Which business capability or technical responsibility do the data types and services here serve together?*

A `billing` module containing invoice rules, payment policies, and related integration ports can be cohesive around the billing capability. A `common` package holding everything without an obvious home often obscures ownership and change boundaries.

However, a module need not contain only one class or one kind of operation. A functional module can include APIs, domain models, persistence adapters, and tests; cohesion should be evaluated by the **module's goal**, not merely syntactic similarity among classes.

### 2.4. Cohesion Depends on Naming and Abstraction Level

A purpose like "handle everything related to the system" is too broad to establish boundaries. A purpose like "calculate the amount payable in VND for an order" is concrete enough to tell which code belongs.

The same code can look different across levels:

~~~text
Module: Ordering
  ├─ CheckoutUseCase: orchestrate checkout completion
  │    ├─ PricingPolicy: calculate price per policy
  │    ├─ PaymentPort: send payment request
  │    └─ OrderStore: persist order state
  └─ OrderQuery: read orders for customers
~~~

`CheckoutUseCase` can be cohesive at the **checkout workflow** level even though it calls multiple services internally. `PricingPolicy` can be cohesive at the **pricing rules** level. You should not require both to do the same kind of work; each unit is judged by its own contract.

## 3. Common Types of Cohesion

Some software design literature distinguishes types of cohesion to explain how activities are grouped. Use them as an **analytical framework**, not a mechanical scorecard or fixed ranking for every architecture.

| Type | How Parts Relate | Example | What to Examine |
| --- | --- | --- | --- |
| **Coincidental** | No clear functional relationship; merely placed side by side | `MiscUtils` both calculates tax and formats CSV | Usually hard to find a valid reason to change together |
| **Logical** | Similar only in technical category of work | A `handle(mode)` function handles print, save, email via flag | May contain independent paths and a hard-to-read contract |
| **Temporal** | Executed at the same time, e.g., startup/shutdown | `initializeEverything()` configures cache, email, database | May be cohesive at lifecycle orchestration; detailed implementations still need clear owners |
| **Procedural** | Called in a shared sequence | Check session, write audit, clear cache in one chain without shared purpose | Execution order alone does not prove shared responsibility |
| **Communicational** | Operate on the same dataset | Functions reading/updating info on one order | Ask whether they protect one concept/invariant or just accept one large object |
| **Sequential** | Output of one step is input to the next | Parse → validate → normalize an identifier | Usually has a clear goal, though steps can split if they have independent change reasons |
| **Functional** | Every part works toward one defined result/responsibility | Validate line items → sum total → apply discount | Often makes understanding and verifying behavior easier |

These types can coexist. For instance, a request-handling method can be both sequential and functional. A bootstrapper coordinating multiple components at startup can be good design; labeling it "temporal cohesion" does not automatically make it a defect.

A more helpful question than category labels is: **"If this step were removed, would the named responsibility still be fulfilled completely and consistently?"** Then ask whether this step has a more suitable owner elsewhere.

## 4. Distinguishing Cohesion from Coupling

The two properties are related but do not overlap:

- **Cohesion** looks **inside a single unit**: do the parts serve a shared goal?
- **Coupling** looks **between units**: how much must they know and rely on one another?

~~~mermaid
flowchart LR
    subgraph P["PricingPolicy — internally shares pricing responsibility"]
        A["Validate line items"] --> B["Sum subtotal"]
        B --> C["Apply discount"]
    end
    X["CheckoutUseCase"] -->|"calls via contract"| P
    X -->|"sends request"| Y["PaymentPort"]
    X -->|"saves order"| Z["OrderStore"]
~~~

In the example above, `PricingPolicy` is evaluated for cohesion between input validation and price calculation; the relation from `CheckoutUseCase` to `PricingPolicy` is an **inter-unit dependency**.

A design can have **high cohesion yet still high coupling** if the pricing class directly accesses dozens of external tables and configurations. Conversely, a class with very few dependencies that contains completely unrelated functions can have low coupling alongside low cohesion.

Splitting a "god class" into multiple classes does not automatically guarantee quality if the new classes constantly exchange internal state, call each other circularly, or force simultaneous edits whenever a policy changes. When proposing a split, evaluate both **internal purpose** and **new dependency boundaries**.

## 5. Signs of Weak Cohesion in a Code Unit

### 5.1. Multiple Independent Reasons to Change

A request to change discount rules, a request to change email templates, and a request to change the CSV schema all force edits to the same `CustomerManager` class. These changes stem from **three distinct decision sources**.

Review question:

> "If next week only one of these policies changes, is there any reason for the remaining parts of this class to be inspected alongside it?"

This is a pragmatic way to apply the *Single Responsibility Principle*: focus on **independent reasons to change** rather than rigidly interpreting it as "each class may only have one method."

### 5.2. Overly Broad Names and Hard-to-Summarize Behavior

Names like `Manager`, `Handler`, `Helper`, or `Common` are not automatically wrong. Yet when you have to explain "this class does A, and B, and unrelated C," that is a signal to investigate.

Giving a very generic name to multiple tasks does not create cohesion; it only hides undefined boundaries.

### 5.3. Groups of Fields/Methods That Do Not Interact in Business Terms

For example, a class holds `smtpClient`, `csvEncoder`, and `discountRate`. Email methods only use `smtpClient`, export methods only use `csvEncoder`, and pricing methods only use `discountRate`. Each group evolves independently and shares no invariant. Such clustering signals that the class covers multiple responsibilities.

However, **not accessing the same field** does not prove lack of cohesion: a stateless orchestrator may have few fields while still fulfilling one clear use case.

### 5.4. Testing One Behavior Requires Setting Up Unrelated Dependencies

Just to verify a discounted price, a test must spin up SMTP, a database, and an Excel exporter—the function or constructor may be bundling multiple behaviors. If every test has to configure many mocks that are mostly irrelevant, re-evaluate the design.

Mock count is only a signal, not absolute proof: an integration test needing many components can be completely reasonable for verifying an end-to-end flow.

### 5.5. Statements Cluster into Unrelated Topics

A method is summing order items and suddenly clears an unrelated cache and sends a newsletter. Abrupt topic switches force readers to reset their mental model.

Contrast this with a valid business flow: "calculate total, then save order, then send confirmation" can be a **use-case coordination sequence**. What is suspect is stuffing the detailed logic of all three responsibilities into the same method instead of expressing them via calls with clear contracts.

## 6. Java Example: A Class Containing Unrelated Responsibilities

Suppose a system has three requirements: compute an order subtotal, generate CSV content for a customer list, and construct a welcome greeting. Because all three relate to customers or orders, they are placed in one class:

~~~java
import java.util.List;
import java.util.Objects;

record OrderLine(long unitPriceVnd, int quantity) {}
record Customer(String displayName, String email) {}

final class CustomerUtility {
    long orderSubtotalVnd(List<OrderLine> lines) {
        long total = 0;
        for (OrderLine line : lines) {
            total += line.unitPriceVnd() * line.quantity();
        }
        return total;
    }

    String customerCsv(List<Customer> customers) {
        StringBuilder csv = new StringBuilder("name,email\n");
        for (Customer customer : customers) {
            csv.append(customer.displayName())
               .append(',')
               .append(customer.email())
               .append('\n');
        }
        return csv.toString();
    }

    String welcomeSubject(Customer customer) {
        return "Chào mừng " + customer.displayName();
    }
}
~~~

This snippet is brief to illustrate responsibilities. **Do not use this CSV export directly with untrusted data**: proper CSV escaping/quoting and spreadsheet formula injection risks must be addressed. The subtotal function also lacks negative-input and overflow checks; those are arithmetic contract bugs independent of cohesion.

Reading from a maintainer's perspective:

| Method | Goal | Primary Reason to Change |
| --- | --- | --- |
| `orderSubtotalVnd` | Sum order line amounts | Pricing rules, quantity, currency unit |
| `customerCsv` | Represent customer list in CSV format | Report columns, encoding/escaping, export format |
| `welcomeSubject` | Build welcome subject line | Communication copy or localization |

There is no **shared invariant** forcing all three to live inside `CustomerUtility`. Someone editing CSV export could accidentally become coupled to pricing sources or email templates if the class keeps growing.

### 6.1. Choosing New Boundaries by Responsibility

A clearer design can split them as:

~~~text
OrderPricing
  └─ Responsibility: calculate valid order totals

CustomerCsvExporter
  └─ Responsibility: export customer data as valid CSV

WelcomeMessageFactory
  └─ Responsibility: construct welcome message content
~~~

The crux is that **each unit has a stateable contract**. You do not need separate interfaces for each class unless there is already a need to swap implementations, test boundaries, or vary independently along that axis. A small stateless utility class remains reasonable when all its functions belong to one meaningful behavior group.

### 6.2. Closer Look at One Cohesive Unit: `OrderPricing`

Business assumptions: prices and totals are integer VND; unit price is non-negative; quantity must be positive; when subtotal is 1,000,000 VND or more, VIP customers get a 10% discount off the pre-discount subtotal; discount uses integer division to match the illustrative policy.

~~~java
import java.util.List;
import java.util.Objects;

record OrderLine(long unitPriceVnd, int quantity) {}

final class OrderPricing {
    private static final long VIP_THRESHOLD_VND = 1_000_000L;

    private OrderPricing() {}

    static long subtotalVnd(List<OrderLine> lines) {
        Objects.requireNonNull(lines, "lines");

        long total = 0L;
        for (OrderLine line : lines) {
            Objects.requireNonNull(line, "line");
            if (line.unitPriceVnd() < 0 || line.quantity() <= 0) {
                throw new IllegalArgumentException("Invalid order line");
            }

            long lineAmount = Math.multiplyExact(
                    line.unitPriceVnd(), (long) line.quantity());
            total = Math.addExact(total, lineAmount);
        }
        return total;
    }

    static long amountDueVnd(List<OrderLine> lines, boolean vip) {
        long subtotal = subtotalVnd(lines);

        if (vip && subtotal >= VIP_THRESHOLD_VND) {
            long discount = subtotal / 10;
            return subtotal - discount;
        }
        return subtotal;
    }
}
~~~

These internal behaviors are **functionally related**:

- Validate unit price and quantity so calculations operate within valid bounds.
- Compute each line amount and sum totals using overflow-detecting arithmetic.
- Use the computed subtotal as input to decide and apply the VIP discount.
- Keep threshold rules and discount calculation together in the component responsible for pricing.

In this example, `OrderPricing` holds only static functions and no state; it still has cohesion because its functions serve **order pricing policy**. It can be replaced with a policy object receiving injected dependencies if a real requirement emerges, without needing to do so prematurely.

**Contract note:** an empty list currently returns 0 VND. If the business forbids empty orders, add a constraint. Rounding rules, other promotions, taxes/fees, and currency units must not be guessed from this snippet; they must be specified in the real system.

### 6.3. There Is Still a Place to Coordinate Multiple Units

Separating pricing does not mean every use case must do only one tiny thing. An order placement handler can coordinate:

~~~java
// Use-case-level pseudocode; external types illustrate roles only.
Receipt checkout(CheckoutCommand command) {
    long amount = OrderPricing.amountDueVnd(
            command.lines(), command.vip());

    PaymentResult paid = paymentPort.charge(
            command.paymentToken(), amount);

    orderStore.save(command.toOrder(amount, paid.reference()));
    return new Receipt(paid.reference(), amount);
}
~~~

`CheckoutCommand`, `PaymentResult`, `paymentPort`, and `orderStore` are not defined in this pseudocode block; this is not a standalone compilable example. Its purpose is to show **that a reader immediately sees the steps of a use case**. Transaction control, timeouts, retries, idempotency, and payment status still have to be designed and tested separately; splitting classes does not solve them automatically.

`CheckoutUseCase` can be cohesive at the "complete checkout" level even though it invokes components with distinct roles. If it embeds hundreds of lines calculating every tax type, executing HTTP protocols, formatting emails, and building SQL, consider extracting **implementation details** out of orchestration.

## 7. Cohesion Around Data, State, and Invariants

Methods in a class can be related because they jointly **protect an invariant**.

Assuming an account cannot go negative:

~~~java
final class Account {
    private long balanceVnd;

    Account(long openingBalanceVnd) {
        if (openingBalanceVnd < 0) {
            throw new IllegalArgumentException("Negative balance");
        }
        this.balanceVnd = openingBalanceVnd;
    }

    long balanceVnd() {
        return balanceVnd;
    }

    void deposit(long amountVnd) {
        if (amountVnd <= 0) {
            throw new IllegalArgumentException("Invalid deposit");
        }
        balanceVnd = Math.addExact(balanceVnd, amountVnd);
    }

    void withdraw(long amountVnd) {
        if (amountVnd <= 0 || amountVnd > balanceVnd) {
            throw new IllegalArgumentException("Invalid withdrawal");
        }
        balanceVnd -= amountVnd;
    }
}
~~~

`deposit` and `withdraw` perform different operations, yet both relate directly to **managing a valid balance**. Splitting them into two classes merely because they are different verbs could force invariants to be duplicated and harder to protect.

This snippet illustrates responsibility scope. In a real financial system, concurrency, durable storage, transactions, auditing, and authorization must be addressed; an in-memory `Account` object alone is not enough to guarantee correctness across concurrent requests.

**Core question:** "Do these parts together keep an object or workflow in a valid state?" If yes, keeping them close is sometimes better than over-splitting.

## 8. High Cohesion Does Not Mean Splitting Code as Small as Possible

Some superficial ways of "increasing cohesion" can actually lower quality:

- **Splitting one formula into meaningless functions:** readers must jump through six methods just to see one multiplication.
- **Creating an interface for every operation:** adds indirection layers without a clear need for substitution, extension, or testing.
- **Scattering methods that protect the same invariant across classes:** validation logic gets fragmented, and multiple places can corrupt state.
- **Turning temporary state into shared objects:** to let steps communicate, new classes share internal data unnecessarily, increasing coupling and concurrency risk.
- **Grouping everything by technical verb:** putting all `validate` functions in one class and all `save` functions in another even when they belong to different domains.

Conversely, **do not force everything into one class** merely because it all belongs to the same feature. If pricing policy changes independently of CSV export, they have a clear reason to be separated.

A sound boundary must simultaneously help:

1. **State a simple purpose:** a newcomer reading the name and contract can understand what it does.
2. **Keep related rules together:** a change has a clear scope without duplicating policy across places.
3. **Keep dependencies intentional:** splitting does not create roundabout calls or arbitrary shared state.
4. **Test at the right level:** test rules independently and have integration tests for the full workflow.
5. **Respect real change costs:** invest structural complexity proportional to the component's complexity and change frequency.

## 9. Can Automated Metrics Measure Cohesion?

Research metrics and tools such as **LCOM (Lack of Cohesion of Methods)** focus on how much methods in a class share data fields. Some LCOM variants or similar heuristics help detect **classes containing method groups with little state connection**.

However, read their limitations accurately:

- There are **multiple LCOM formula variants** with different scales; do not apply one tool's threshold to another without knowing its definition.
- **Stateless** orchestrator or policy classes can be functionally cohesive even when methods share no fields.
- Two methods using the same field does not prove they serve one responsibility: a shared `config` field can be used by completely unrelated tasks.
- Frameworks, generated code, data-transfer objects, adapters, and specialized utility types may not fit criteria meant for domain classes.

Therefore, automated metrics should be used to **flag candidates for review**, not to declare a class "bad" or force every class under one threshold. Decisions still require understanding responsibilities and reasons to change.

### Useful Signals to Observe During Review

| Signal | Follow-Up Question |
| --- | --- |
| Class name is too broad | Can a more concrete purpose be stated? |
| Three method groups with little connection | Do the groups have independent reasons to change? |
| Constructor has many functionally unrelated dependencies | Does one behavior group really need all these dependencies? |
| Testing one method requires many unrelated mocks | Can pure rules be separated from side effects? |
| An email pull request edits the tax calculation class | Why are these two responsibilities coupled? |
| Changing one invariant requires editing many units | Is a boundary over-split? |
| A huge object must be passed through every function | How many fields does each function actually use and why? |

Do not use method count, commit frequency, or class count alone to score individuals or architectural quality.

## 10. Testing After Adjusting Boundaries

Before splitting a mixed class, **record existing behavior** and distinguish structural refactoring from business bug fixes. For example, `CustomerUtility.orderSubtotalVnd` does not check for overflow; `OrderPricing.subtotalVnd` uses `Math.*Exact`, which **changes behavior** on overflowing inputs. If the project has such data, determine the proper handling and introduce it as an intentional change rather than hiding it inside a refactor.

JUnit 5 tests for the pricing rules described:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.List;

class OrderPricingTest {
    @Test
    void sumsLinesWithoutVipDiscount() {
        long amount = OrderPricing.amountDueVnd(
                List.of(
                        new OrderLine(100_000L, 2),
                        new OrderLine(50_000L, 1)),
                false);

        assertEquals(250_000L, amount);
    }

    @Test
    void appliesVipDiscountAtThreshold() {
        long amount = OrderPricing.amountDueVnd(
                List.of(new OrderLine(1_000_000L, 1)), true);

        assertEquals(900_000L, amount);
    }

    @Test
    void rejectsNegativePriceAndInvalidQuantity() {
        assertThrows(IllegalArgumentException.class,
                () -> OrderPricing.subtotalVnd(
                        List.of(new OrderLine(-1L, 1))));
        assertThrows(IllegalArgumentException.class,
                () -> OrderPricing.subtotalVnd(
                        List.of(new OrderLine(10L, 0))));
    }

    @Test
    void rejectsOverflowInsteadOfSilentlyWrapping() {
        assertThrows(ArithmeticException.class,
                () -> OrderPricing.subtotalVnd(
                        List.of(new OrderLine(Long.MAX_VALUE, 2))));
    }
}
~~~

These tests show that **a cohesive group of rules** can be verified independently using simple data. However, pricing tests alone do not guarantee the checkout use case works end-to-end: gateway calls, order persistence, error handling, and returned data still need integration-level verification.

When splitting code in a real product:

1. Write tests describing **intentional current behavior**; document unverified anomalies.
2. Define new boundaries by task and reason to change.
3. Move pieces incrementally with minimal disruption; preserve API names/contracts when compatibility is needed.
4. Check results and side effects before/after on representative and boundary cases.
5. Re-examine new coupling: do classes call each other circularly or share too much state?
6. Only alter business rules once specifications and expected tests have been confirmed.

## 11. Discussing Cohesion in Code Review

Effective feedback should tie to a **concrete change or difficulty**, rather than just saying "this class lacks cohesion."

Example of a constructive comment:

> "In `CustomerUtility`, the CSV export method and the order subtotal method change under two independent sets of requirements. When updating the report schema, we're having to edit and retest the class containing pricing logic. Could we move CSV handling to `CustomerCsvExporter` and keep pricing rules in `OrderPricing`, while adding tests for pricing and CSV escaping?"

This comment has three parts: **observable evidence**, **practical cost**, and **a testable improvement direction**. Conversely, "the class has 200 lines so split it into 5" is not enough to prove the new boundaries make sense.

### Pre-Split Evaluation Checklist

- [ ] I can state the unit's primary responsibility in one concrete sentence.
- [ ] Each code group contributes to that responsibility or protects the same invariants.
- [ ] I have identified independent reasons to change across code groups.
- [ ] I know which data is internal state and which can simply be passed as parameters.
- [ ] I distinguish orchestrating a use case from implementing details of multiple responsibilities directly.
- [ ] I have considered both cohesion **and** coupling after splitting.
- [ ] I have a way to verify correctness and side effects when moving logic.
- [ ] I am not adding interfaces or intermediate classes just to hit a target line count.

## 12. Common Misconceptions

**"A class with many methods means low cohesion."** Multiple methods may jointly protect one invariant or implement one clear responsibility.

**"A class with only one method is guaranteed high cohesion."** That method may still perform multiple independent tasks and hide unrelated side effects.

**"Using the same variable means sharing the same responsibility."** Field sharing is a structural cue; business meaning and reasons to change ultimately determine responsibility.

**"Running together at startup means belonging in the same class."** A bootstrapper can coordinate cohesively, yet configuration details of each dependency still need appropriate owners.

**"Splitting into more classes always increases cohesion."** Over-splitting can make readers lose track of behavior and introduce new coupling.

**"Cohesion and coupling are two names for the same thing."** Cohesion concerns **internal** relationships; coupling concerns dependencies **between** units.

**"LCOM alone is enough to judge whether a design is good or bad."** Formulas and class contexts differ; combine metrics with reading code, domain logic, and change history.

**"If you're refactoring structure, might as well fix every bug at the same time."** Behavioral fixes should have separate specifications and tests so reviewers can distinguish risk and root cause.

## 13. Self-Check Questions

1. Why might a class containing pricing, CSV export, and email sending have low cohesion even though all three relate to customers?
2. Compare cohesion at the level of a **pricing function**, a **balance management class**, and an **ordering module**.
3. Give an example of a unit with high cohesion yet high coupling. What needs to change?
4. Is a method that orchestrates validation, pricing, payment, and order saving necessarily lacking cohesion? Why or why not?
5. Is two methods both reading `config` sufficient proof that they belong to the same responsibility?
6. If `CustomerUtility` is split into three units, which business changes become better localized? What new costs could splitting introduce?
7. Why can `Math.multiplyExact` represent a behavioral change compared to regular multiplication during a refactor?
8. What kind of review can LCOM support? What situations make it hard to interpret?
9. Choose a class you have read, write a one-sentence description of its responsibility, and name two signs supporting or refuting its cohesion.
10. Propose one small change that improves cohesion while retaining a plan to verify correctness and side effects.

## Key Takeaways

**Good cohesion means the parts inside a code unit have a clear reason to exist together and share a responsibility.** Evaluate it based on purpose, invariants, data flow, and observable reasons to change—at the right method, class, or module level. Keep related rules close, separate independently changing responsibilities when there is practical benefit, and verify coupling and correctness after structural adjustments.
