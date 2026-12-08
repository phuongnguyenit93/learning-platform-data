# Separating Computation from Orchestration and Side Effects

A method that simultaneously computes order prices, queries data, charges payment, writes to a database, and sends email is far harder to understand than one that only performs the calculation. Each individual step may look simple, yet inside the same block of code they create multiple error paths, dependencies, and execution orders to keep in mind.

In the **Complexity** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, separating computation from orchestration and side effects is a way to control complexity so code stays **reliable, understandable, and modifiable**. The goal is not to eliminate all side effects: real applications must still read and write data, send requests, and interact with the outside world. The goal is to **place computation rules and external interactions in clearly separated responsibilities**.

## 1. Three Parts of a Business Flow

### 1.1. Computation: Making Decisions from Input Data

**Computation** takes known inputs, applies rules, and produces a result. Examples:

- Calculating totals, discounts, or shipping fees.
- Classifying a transaction's risk level from supplied facts.
- Determining whether a payment deadline has passed given a due timestamp and a provided current timestamp.
- Producing a list of eligible order lines based on input state.

A **pure function** has two main properties:

1. Given the same inputs and rules, it produces the same result or the same input-determined error.
2. It makes no observable changes to external state and does not mutate caller-owned data.

Example:

~~~java
public static long totalVnd(long unitPriceVnd, int quantity) {
    if (unitPriceVnd < 0 || quantity <= 0) {
        throw new IllegalArgumentException("Invalid price or quantity");
    }
    return Math.multiplyExact(unitPriceVnd, quantity);
}
~~~

This function depends solely on two parameters, reads no clock, database, or global state, and performs no writes. For oversized inputs, **Math.multiplyExact** deterministically throws an overflow exception; error checking does not turn a calculation into I/O.

Not every calculation strictly requires a pure function. Still, the more business rules you can express with explicit inputs and outputs, the easier they are to test and analyze independently.

### 1.2. Orchestration: Defining Step Sequencing

**Orchestration** decides which steps run, in what order, how outputs from one step feed the next, and how failures are handled.

Example checkout workflow:

~~~text
Receive request
     |
     v
Fetch product price and customer status
     |
     v
Calculate quote from fetched facts
     |
     v
Send payment charge request
     |
     v
Persist result and send notification
     |
     v
Return response
~~~

Orchestration knows **when** to invoke components. It does not need to contain **how** every pricing, tax, limit, or state rule is calculated.

### 1.3. Side Effects: Interacting with and Changing the Outside World

A **side effect** is an interaction or state change observable outside a function's pure return value. Examples:

| Activity | Why is it a side effect or environmental dependency? |
| --- | --- |
| Writing to DB, files, or shared cache | Changes state observable by other calls |
| Sending email or calling payment APIs | Creates effects outside the process |
| Writing logs or emitting metrics | Sends data to observability systems |
| Reading DB or files | Result depends on external state, so not a pure calculation |
| Reading current time | Identical parameters can return different outcomes over time |
| Generating random numbers or UUIDs | Output depends on randomness or internal state |
| Mutating passed objects or globals | Changes state visible elsewhere |

Note a distinction: **reading external data** may not mutate the data source, yet still makes output depend on the environment. Therefore it also belongs outside pure computation when deterministic behavior is desired.

## 2. Why Mixing All Three Increases Complexity

Consider a method that fetches prices from a repository, calculates promotions, calls a payment gateway, saves the order, and sends a confirmation email. To debug a wrong calculation, readers must trace network and database dependencies; to test a discount threshold, they may have to mock unrelated services.

| Mixing pattern | Complexity created |
| --- | --- |
| Computation coupled to queries | Hard to construct fixed inputs and reproduce bugs |
| Business rules interleaved with I/O calls | Hard to spot conditions and test boundary values |
| State writes inside calculations | Calling again to verify causes unintended effects |
| Time or randomness read deep in a function | Tests right around time thresholds become flaky |
| Network error handling mixed with formulas | One method must manage unrelated failure modes |
| Multiple external effects without clear order | Hard to reason about partial updates or retries |

Line count does not capture all complexity. A short method hiding multiple side-effecting calls can be harder to understand than a slightly longer sequential flow with clean responsibility boundaries.

The pattern commonly called **functional core, imperative shell** can be pictured as:

~~~text
           Outside world
     (DB, network, clock, files)
                 |
                 v
      +----------------------+
      | Orchestration / I/O  |
      | fetch facts, call    |
      +----------------------+
                 |
         explicit inputs
                 |
                 v
      +----------------------+
      | Computation core     |
      | deterministic rules  |
      +----------------------+
                 |
        results / decisions
                 |
                 v
      +----------------------+
      | Orchestration / I/O  |
      | persist, send, reply |
      +----------------------+
~~~

This is an **organizational principle for responsibilities**, not a requirement to create many architectural layers, extra services, or adopt a specific framework.

## 3. Java Example: Pricing Calculation and Payment Orchestration

Suppose an e-commerce app has the contract:

1. Purchased quantity must be positive and unit price non-negative.
2. Members receive **10% off merchandise subtotal**, rounded down to whole VND.
3. Shipping fee is **30,000 VND** if the post-discount subtotal is **less than 500,000 VND**; otherwise free.
4. Total payable equals post-discount merchandise subtotal plus shipping fee.
5. Only after computing the quote does the workflow call the payment gateway and save the order.

This example uses integer **long** for VND instead of **double** to avoid binary floating-point rounding drift. Overflow checks use **Math.multiplyExact**, **Math.subtractExact**, and **Math.addExact**.

### 3.1. Mixing Rules and I/O

~~~java
public final class MixedCheckoutService {
    private final Catalog catalog;
    private final Customers customers;
    private final PaymentGateway payments;
    private final OrderStore orders;
    private final Notifier notifier;

    public MixedCheckoutService(
            Catalog catalog, Customers customers,
            PaymentGateway payments, OrderStore orders,
            Notifier notifier) {
        this.catalog = catalog;
        this.customers = customers;
        this.payments = payments;
        this.orders = orders;
        this.notifier = notifier;
    }

    public CheckoutReceipt checkout(
            String customerId, String sku, int quantity) {
        long unitPriceVnd = catalog.unitPriceVnd(sku);
        boolean member = customers.isMember(customerId);

        if (quantity <= 0 || unitPriceVnd < 0) {
            throw new IllegalArgumentException("Invalid order");
        }

        long subtotalVnd = Math.multiplyExact(unitPriceVnd, quantity);
        long discountVnd = member ? subtotalVnd / 10 : 0L;
        long afterDiscountVnd =
                Math.subtractExact(subtotalVnd, discountVnd);
        long shippingFeeVnd =
                afterDiscountVnd >= 500_000L ? 0L : 30_000L;
        long totalVnd =
                Math.addExact(afterDiscountVnd, shippingFeeVnd);

        String paymentId = payments.charge(customerId, totalVnd);
        orders.save(customerId, sku, quantity, totalVnd, paymentId);
        notifier.sendConfirmation(customerId, paymentId);
        return new CheckoutReceipt(paymentId, totalVnd);
    }
}
~~~

Interfaces **Catalog**, **Customers**, **PaymentGateway**, **OrderStore**, **Notifier**, and type **CheckoutReceipt** are hypothetical application components shown to clarify roles. This method is not wrong simply for being long; the issue is that **two distinct reasons to change** sit in the same place:

- Changing discount or shipping policies.
- Changing payment, order persistence, or notification workflows.

To test the exact 500,000 VND condition, test authors must deal with price lookups, membership lookups, payment charging, and order saving. When debugging a payment error, readers must wade past unrelated arithmetic.

### 3.2. Extracting Pricing Policy into a Pure Function

~~~java
public record PriceQuote(
        long subtotalVnd,
        long discountVnd,
        long shippingFeeVnd,
        long totalVnd) {}

public final class PricingPolicy {
    private static final long FREE_SHIPPING_FROM_VND = 500_000L;
    private static final long STANDARD_SHIPPING_FEE_VND = 30_000L;

    private PricingPolicy() {}

    public static PriceQuote quote(
            long unitPriceVnd, int quantity, boolean member) {
        if (quantity <= 0 || unitPriceVnd < 0) {
            throw new IllegalArgumentException("Invalid order");
        }

        long subtotalVnd = Math.multiplyExact(unitPriceVnd, quantity);
        long discountVnd = member ? subtotalVnd / 10 : 0L;
        long afterDiscountVnd =
                Math.subtractExact(subtotalVnd, discountVnd);
        long shippingFeeVnd =
                afterDiscountVnd >= FREE_SHIPPING_FROM_VND
                        ? 0L : STANDARD_SHIPPING_FEE_VND;
        long totalVnd =
                Math.addExact(afterDiscountVnd, shippingFeeVnd);

        return new PriceQuote(
                subtotalVnd, discountVnd, shippingFeeVnd, totalVnd);
    }
}
~~~

This modern Java example uses **record**, available since Java 16. In a real Java project, **PriceQuote** and **PricingPolicy** reside in their respective source files; both **public** declarations are shown together for reading convenience.

Notable characteristics:

- All calculation inputs are passed as parameters. There are no DB queries, emails, clock reads, or mutable global variables.
- The method does not mutate arguments and returns a **result with clearly named fields**.
- Identical unit price, quantity, and membership yield the exact same quote or error.
- Arithmetic overflow is caught before any payment charge runs.
- Boundary rules can be verified without spinning up a payment gateway or database connection.

The discount uses integer division matching the **round down to VND** policy. Changing the order of discount and shipping fee, or changing rounding rules, is a **behavioral change** requiring business approval and matching tests.

### 3.3. Letting Orchestration Focus on Sequencing and Outcomes

~~~java
public final class CheckoutService {
    private final Catalog catalog;
    private final Customers customers;
    private final PaymentGateway payments;
    private final OrderStore orders;
    private final Notifier notifier;

    public CheckoutService(
            Catalog catalog, Customers customers,
            PaymentGateway payments, OrderStore orders,
            Notifier notifier) {
        this.catalog = catalog;
        this.customers = customers;
        this.payments = payments;
        this.orders = orders;
        this.notifier = notifier;
    }

    public CheckoutReceipt checkout(
            String customerId, String sku, int quantity) {
        long unitPriceVnd = catalog.unitPriceVnd(sku);
        boolean member = customers.isMember(customerId);

        PriceQuote quote =
                PricingPolicy.quote(unitPriceVnd, quantity, member);

        String paymentId =
                payments.charge(customerId, quote.totalVnd());
        orders.save(customerId, sku, quantity,
                quote.totalVnd(), paymentId);
        notifier.sendConfirmation(customerId, paymentId);
        return new CheckoutReceipt(paymentId, quote.totalVnd());
    }
}
~~~

The orchestrator now reads as four clear steps: **fetch facts → compute quote → charge payment → persist and notify**. Readers know pricing rules live in **PricingPolicy**, while I/O ordering lives in **CheckoutService**.

**MixedCheckoutService** and **CheckoutService** serve as architectural comparisons assuming the same external interfaces. This separation does not by itself make the system faster or guarantee distributed transactions. Its main value is clarifying responsibilities, enabling isolated calculation tests, and exposing where side effects occur.

## 4. Testing Computation Without External Infrastructure

For **PricingPolicy**, tests simply pass data and assert results:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class PricingPolicyTest {
    @Test
    void calculatesMemberDiscountAndFreeShipping() {
        PriceQuote quote = PricingPolicy.quote(600_000L, 1, true);

        assertEquals(600_000L, quote.subtotalVnd());
        assertEquals(60_000L, quote.discountVnd());
        assertEquals(0L, quote.shippingFeeVnd());
        assertEquals(540_000L, quote.totalVnd());
    }

    @Test
    void checksShippingThresholdAfterDiscount() {
        PriceQuote quote = PricingPolicy.quote(500_000L, 1, true);

        assertEquals(50_000L, quote.discountVnd());
        assertEquals(30_000L, quote.shippingFeeVnd());
        assertEquals(480_000L, quote.totalVnd());
    }

    @Test
    void checksThresholdForNonMember() {
        assertEquals(529_999L,
                PricingPolicy.quote(499_999L, 1, false).totalVnd());
        assertEquals(500_000L,
                PricingPolicy.quote(500_000L, 1, false).totalVnd());
    }

    @Test
    void rejectsInvalidQuantityBeforeAnyExternalAction() {
        assertThrows(IllegalArgumentException.class,
                () -> PricingPolicy.quote(10_000L, 0, false));
    }

    @Test
    void reportsArithmeticOverflow() {
        assertThrows(ArithmeticException.class,
                () -> PricingPolicy.quote(Long.MAX_VALUE, 2, false));
    }
}
~~~

These tests are fast, deterministic, and reveal rounding rules, free-shipping thresholds, and invalid inputs. They test only the **computation core**.

To verify **orchestration**, separate tests with test doubles or integration environments are still required, such as:

1. When fetching price fails, the payment gateway is not called.
2. When quote computation throws, no payment charge occurs.
3. When payment succeeds, the exact **total from PriceQuote** is passed to order persistence.
4. When notification fails, payment result and order state follow the business contract.
5. When retried or run concurrently, duplicate charges do not occur if idempotency is required.

Test doubles can verify call ordering and arguments, yet cannot substitute for integration tests covering DB, transactions, network timeouts, or retry mechanisms.

## 5. Separating Computation from Clocks and Randomness

A time comparison may look pure, yet calling **Instant.now()** inside ties the result to the runtime environment:

~~~java
boolean isExpired(Instant expiresAt) {
    return !Instant.now().isBefore(expiresAt);
}
~~~

With the exact same **expiresAt**, the result can flip from **false** to **true** between two calls. That makes tests right around the deadline flaky.

Pass the current time in as data:

~~~java
import java.time.Instant;

public final class ExpirationPolicy {
    private ExpirationPolicy() {}

    public static boolean isExpired(Instant expiresAt, Instant now) {
        return !now.isBefore(expiresAt);
    }
}
~~~

At the orchestration boundary, choose the time source:

~~~java
import java.time.Clock;
import java.time.Instant;

public boolean checkExpiration(Instant expiresAt, Clock clock) {
    Instant now = Instant.now(clock);
    return ExpirationPolicy.isExpired(expiresAt, now);
}
~~~

Orchestration tests can pass **Clock.fixed(...)** to control time, while policy tests simply pass two concrete **Instant** values.

The same holds for randomness: the orchestration layer can generate an ID or sample a random value and pass that generated value into computation. If a policy genuinely requires randomness, clearly document the random source and test reproducibility instead of pretending it is deterministic.

## 6. Separating Decisions from Execution

Not every decision is arithmetic. For example, a system may decide **whether to send a payment reminder** based on due date, outstanding balance, and invoice status.

~~~java
import java.time.LocalDate;

public record InvoiceSnapshot(
        long outstandingVnd,
        LocalDate dueDate,
        boolean cancelled) {}

public enum ReminderDecision {
    SEND_REMINDER,
    SKIP
}

public final class ReminderPolicy {
    private ReminderPolicy() {}

    public static ReminderDecision decide(
            InvoiceSnapshot invoice, LocalDate today) {
        if (invoice.cancelled() || invoice.outstandingVnd() <= 0) {
            return ReminderDecision.SKIP;
        }

        return today.isAfter(invoice.dueDate())
                ? ReminderDecision.SEND_REMINDER
                : ReminderDecision.SKIP;
    }
}
~~~

**InvoiceSnapshot**, **ReminderDecision**, and **ReminderPolicy** are shown together for illustration; in Java projects, each public declaration belongs in its own source file.

**ReminderPolicy** sends no email and marks no invoice as reminded. It only answers “given these facts, should a reminder be sent?” Orchestration loads data, supplies today's date, and executes side effects:

~~~java
InvoiceSnapshot invoice = invoiceRepository.findSnapshot(invoiceId);
LocalDate today = LocalDate.now(clock);

ReminderDecision decision = ReminderPolicy.decide(invoice, today);
if (decision == ReminderDecision.SEND_REMINDER) {
    reminderSender.send(invoiceId);
    reminderHistory.recordSent(invoiceId, today);
}
~~~

**invoiceRepository**, **clock**, **reminderSender**, and **reminderHistory** are hypothetical dependencies of the orchestration layer.

**Reliability note:** this sequence of sending and then recording history still has a failure window. If sending succeeds yet recording history fails, the next run may send a duplicate. Separating the decision from side effects makes that risk **easier to spot**, though it does not fix it by itself. A production system may need an idempotency key, a queue with an idempotent consumer, a transactional outbox, or an appropriate reconciliation job.

## 7. Controlling Input Data and State Boundaries

Purity can break even without I/O:

~~~java
public static long sumAndSort(List<Long> amounts) {
    amounts.sort(Long::compareTo); // Mutates the caller's list.

    long sum = 0L;
    for (long amount : amounts) {
        sum = Math.addExact(sum, amount);
    }
    return sum;
}
~~~

Because the method sorts the passed-in list in place, callers observe mutated element order. If sorting is unrelated to the requirement, the simpler choice is **do not sort**:

~~~java
public static long sum(List<Long> amounts) {
    long sum = 0L;
    for (long amount : amounts) {
        sum = Math.addExact(sum, amount);
    }
    return sum;
}
~~~

The second example assumes the list and its elements are non-null and not concurrently modified by another thread during calculation. The function does not actively mutate its input, yet for reliable determinism, **inputs must remain stable throughout computation**.

For mutable objects, consider:

- Snapshots or immutable values as computation inputs.
- Records and value classes with immutably designed fields.
- Defensive copies when ownership must be isolated.
- Clear contracts specifying which component is permitted to mutate input data.

Note: **records do not guarantee deep immutability**. If a record holds a mutable **List**, the list's contents can still change unless copied or wrapped defensively.

## 8. Correctness and Error Handling Remain System Responsibilities

Separating computation eases rule testing, yet a business flow still has to preserve correctness across multiple side effects.

In the checkout example, examine the failure points:

| Failure point | Computation outcome | Orchestration issue to solve |
| --- | --- | --- |
| Failed to fetch product price | Not enough facts to calculate | Return appropriate error, do not charge |
| Invalid quantity | Computation throws IllegalArgumentException | Do not execute subsequent side effects |
| Payment declined | Quote already exists | Do not confirm order as paid |
| Payment succeeded, order save failed | Quote is still correct | Reconcile or recover payment charge state |
| Order saved, confirmation email failed | Quote is still correct | Retry notification or track failure |
| Caller timed out and retried | Quote can be recomputed | Determine whether charging again is allowed |

These scenarios show that **correctness of calculation** and **correctness of the whole workflow** are two distinct verification scopes.

System-level solutions vary:

- Use **DB transactions** when multiple writes can share one commit boundary.
- Use **idempotency keys** for side effects at risk of duplication on retry.
- Use a **transactional outbox** when event intent must be saved atomically with data changes.
- Design **intermediate states** and compensating actions for workflows spanning independent systems.
- Keep logs/traces/metrics at the orchestration layer or integration ports to diagnose live production flows.

These mechanisms complement code organization; they are not a reason to dump all business rules and I/O calls back into one giant method.

## 9. How Much Separation Is Enough?

**There is no need to turn every addition, Boolean expression, or one-line method into a separate service.** Separation helps only when the boundary lets readers understand, test, or modify an independent responsibility.

| Situation | Separation usually helps | When it may be excessive |
| --- | --- | --- |
| Pricing formula changes with business rules | Separate pricing policy from payment gateway | Creating separate classes for every small addition and comparison |
| Checking deadlines against current time | Pass timestamp into rule, read clock at boundary | Building multiple layers just to wrap one Instant.now call |
| API handling with many dependencies | Group rules into computation, keep I/O sequence clear in orchestrator | Forcing readers through chains of purposeless interfaces |
| Making decisions from data | Return a domain-meaningful result type | Returning an object stuffed with flags and no clear contract |
| Side effects with retries and state | Clarify I/O ports, commit steps, and recovery paths | Hiding side-effect order behind a generic name like executeEverything |

Some changes shorten a method while **merely relocating complexity**. If you have to open five files just to understand a simple rule, splitting may not improve readability. Nor do you need a functional programming library to build a pure computation core: static methods or ordinary Java classes work fine.

### Costs of Separation

- Designing explicit input and output types; sometimes records or decision objects are needed.
- Potentially passing more parameters from orchestration into computation.
- Increasing class, interface, or file counts if applied mechanically.
- Rapidly changing state or rules tied to heavy external data may require snapshotting and consistency controls.

These are real trade-offs. Weigh **rule volatility**, **testing difficulty**, **external dependency count**, **partial-update risk**, and **reader navigability**.

## 10. Practical Workflow to Reduce Complexity

When facing a method that mixes computation and side effects, proceed in order:

1. **Write down the current contract:** valid inputs, outputs, exceptions, side effects, required ordering, and data that must be persisted.
2. **Mark boundaries:** separate data reads, calculation/decision making, and steps changing external state.
3. **Gather facts needed by the rules:** pick values passable via parameters or snapshots, including timestamps and externally fetched state.
4. **Extract a meaningful rule:** name it after the business concept, pick a return type expressing the full result, and avoid mutating inputs.
5. **Place input checks appropriately:** invariant checks belong in the core; authorization, session info, or fresh DB state checks still occur at the proper system boundary.
6. **Keep orchestration easy to trace:** clearly show read order, computation, side effects, error handling, and response.
7. **Test at two levels:** pure tests for decision tables and boundary values; orchestration/integration tests for calls, transactions, timeouts, and retries.
8. **Compare before and after:** confirm the behavioral contract holds and verify readers can locate rules and I/O more easily.

The desired outcome is **reducing how many things must be reasoned about at once**. Reading the computation core focuses on rules; reading orchestration focuses on sequencing and external failure points.

## 11. Common Misconceptions

**“A pure function just avoids calling the database; anything else goes.”** Mutating a passed-in list, reading mutable globals, or calling the system clock also breaks purity under the contract.

**“Separating calculation from I/O automatically fixes all transaction bugs.”** It clarifies side-effect boundaries, yet does not by itself provide atomicity, isolation, or exactly-once guarantees.

**“All input validation belongs in the orchestrator.”** Domain-level rules like positive quantities or non-negative prices fit cleanly inside the pricing policy. Checks relying on current user, permissions, or live DB state need facts supplied at the appropriate boundary.

**“You need a multi-layered architecture to have pure computation.”** A small, clear Java method with no I/O is already an isolated computation unit; do not build heavy structural ceremony for a simple problem.

**“Code without side effects cannot be buggy.”** Formulas can still use wrong thresholds, round incorrectly, or overflow. Purity makes bugs easier to reproduce and test—it does not prove correctness.

**“The shorter the orchestrator method, the better.”** A clear flow with well-named steps is often far more maintainable than an indirection chain hiding step order and error handling.

**“Reading the DB is pure because it does not mutate data.”** Query results depend on state outside parameters; the same query can return different data at two points in time. Passing fetched data in as inputs is what keeps decision logic pure.

## 12. Practice Scenario

A delayed-order alert service follows this flow:

~~~java
void notifyIfLate(long orderId) {
    Order order = repository.findById(orderId);
    if (LocalDate.now().isAfter(order.expectedDeliveryDate())
            && !order.isDelivered()
            && order.delayHours() >= 24) {
        sender.sendDelayEmail(order.customerEmail());
        repository.markNotified(orderId);
    }
}
~~~

Assume **Order**, **repository**, and **sender** are valid application components. Identify:

1. Which step reads external data? Which step computes/decides? Which step creates side effects?
2. Why might tests near the expected delivery date be flaky?
3. How could you design a decision function with explicit inputs?
4. If the email sends successfully yet **markNotified** fails, what happens on the next run?
5. Does extracting the decision function automatically prevent duplicate emails?

One way to separate responsibilities:

~~~java
public static boolean shouldNotify(
        LocalDate today,
        LocalDate expectedDeliveryDate,
        boolean delivered,
        long delayHours) {
    return today.isAfter(expectedDeliveryDate)
            && !delivered
            && delayHours >= 24;
}
~~~

The orchestrator can load an order snapshot, read **today** from a configured **Clock**, call **shouldNotify**, then send the email and record status as needed. This preserves the original conditions assuming reads are stable and side-effect-free. A real design also needs rules for “already notified” status, duplicate email prevention, concurrent updates, and error recovery.

**Reference hint:** Repository lookup and reading time are external dependencies; the comparison expression is the decision; sending email and updating state are side effects. Extracting the decision lets you test dates and the 24-hour boundary with fixed inputs. If email succeeds and status update fails, a later run may send duplicates. Idempotency or a reliable outbox/notification-intent tracking mechanism is needed alongside separating computation.

## 13. Key Takeaways

- **Computation** takes facts and produces outcomes; **orchestration** defines step order; **side effects** interact with or change external state.
- Separating rules from I/O reduces dependencies readers must hold in mind, stabilizes tests, and eases policy changes.
- Pure functions need explicit inputs and must not alter external state; clocks, randomness, globals, and mutable objects can all introduce hidden dependencies.
- Orchestration remains responsible for **operation order, I/O errors, transactions, retries, and state recovery**; purity does not replace those mechanisms.
- Pick **meaningful boundaries**, avoiding mechanical micro-splitting. Measure improvement by how easy rules are to understand, test, and safely change rather than line or class counts.
