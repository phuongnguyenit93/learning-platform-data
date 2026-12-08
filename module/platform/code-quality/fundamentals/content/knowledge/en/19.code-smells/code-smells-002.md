# Long Methods and Classes Carrying Too Many Responsibilities

A seemingly small request: "Orders from 500,000 VND get free shipping." A developer opens `CheckoutManager.checkout()` to change one condition, only to find the method also validates input, iterates over products, computes totals, persists data, and sends emails. Inside the same class live order cancellation, CSV report export, payment reconciliation, and notification management. To be sure that changing the shipping fee will not break other features, the developer must understand many unrelated parts and run a very broad test suite.

Two symptoms that often appear together are **Long Method** and **Large Class** (or **God Class**). They are *code smells* — design signals that may warrant inspection — rather than automatic proof that the program has a bug. A long method might solve a cohesive, clear algorithm; a large class might be a reasonable model if its behaviors all serve a single invariant. What needs investigating is **whether the code is hard to understand and change because it mixes different responsibilities**.

This lesson belongs to the **Code Smells** chapter of the `CODE_QUALITY_FUNDAMENTALS` module, aiming to understand the properties that make source code **reliable, understandable, and easy to change**. We will walk through a Java example, identify responsibilities, improve it step by step, and examine refactoring risks.

After this lesson, you can:

- Recognize signs of Long Method, Large Class, and God Class without mechanically relying on line count.
- Distinguish **length** from **cognitive complexity**, and **method count** from **number of reasons to change**.
- Identify mixed responsibilities, data invariants, and side effects.
- Apply techniques such as **Extract Method**, **Extract Class**, **Move Method**, and domain-aligned naming at the right moment.
- Protect behavior with tests before moving logic, especially at data, money, and state boundaries.
- Avoid over-decomposing into many helpers, interfaces, or forwarding classes that add no meaning.

## 1. A "Code Smell" Is an Invitation to Investigate, Not a Verdict

A code analyzer might warn: "This method is 120 lines long" or "This class has 40 methods." The warning helps maintainers see where to look closely, yet **line count alone does not tell whether code is wrong, hard to read, or needs immediate refactoring**.

Compare two cases:

- A 100-line method containing a clearly named mapping table, no side effects, stable tests, and very rare changes.
- A 35-line method with nested conditions, database calls inside a loop, mutations to shared objects, and notification sending; editing a single branch easily causes regressions.

The second case may deserve higher priority despite being much shorter.

A code smell is useful when it prompts a concrete question: **If shipping rules change tomorrow, which parts must I understand and edit?** If a narrow requirement repeatedly forces the team to touch multiple unrelated responsibilities, that is stronger evidence than a fixed line-count threshold.

### Three Levels to Distinguish

| Phenomenon | Observation | What to Investigate? |
| --- | --- | --- |
| **Long Method** | A method with many steps, branches, temporary variables, or side effects | Do the steps serve one clear, cohesive task? |
| **Large Class** | A class with many fields, methods, or lines of code | Do those members share one reason to change? |
| **God Class** | A class knowing too much about multiple domains and orchestrating/implementing almost everything | Are multiple independent responsibilities concentrated in one place? |

A large class is not necessarily a God Class. A 200-line class with consistent operations on the same data type can be easier to maintain than a 70-line class calling six generic registries. The goal is **high cohesion and appropriate coupling**, not hitting an arbitrary small or large file count.

## 2. Recognizing Long Method by Comprehension and Modification Cost

An easy-to-understand method typically has one purpose describable by a clear name. The following signs suggest a method may be doing more work than necessary:

1. **Having to scroll across multiple screens to see the final result**, while containing multiple independent steps.
2. **Many long-lived temporary variables** that change value or are used in distant parts of the method.
3. **Deep nesting** of `if`, `for`, `try`, or negated conditional branches.
4. **Mixing computation logic with I/O**, such as computing fees, calling APIs, writing to the database, and sending emails together.
5. **Multiple levels of abstraction in the same block**, such as "confirm order" right next to "read next JDBC row".
6. **Hard to test one specific rule** because you can only invoke the entire long flow.
7. **A small edit forces understanding lots of unrelated code**, increasing the risk of accidental breakage.
8. **Adding features by appending another large `if` block**, instead of identifying the changing concept.

Do not treat every sign as a defect. A tree-traversal algorithm with many sequential, cohesive steps can naturally be long. The issue is **cognitive cost and blast radius**, not line count alone.

### Mixed Abstraction Levels

The following snippet sits inside a business orchestration method:

```java
boolean eligible = subtotalVnd >= 500_000L;
preparedStatement.setLong(1, customerId);
while (resultSet.next()) {
    // ...
}
mailer.sendReceipt(...);
```

"Eligible", "bind SQL parameter", "read ResultSet", and "send receipt" sit at **different conceptual levels**. Moving SQL details down to a repository and the calculation into a domain rule lets the orchestration layer express the business flow clearly.

However, moving one line `preparedStatement.setLong(...)` into a class named `GenericDatabaseCommandExecutor` does not create improvement on its own. A boundary is only helpful when the new class has a **clear responsibility and contract**.

## 3. Recognizing an Overloaded Class via "Reasons to Change"

Imagine a class named `OrderManager` containing these methods:

```java
class OrderManager {
    void createOrder(...) { /* validate cart, compute price, save order */ }
    void cancelOrder(...) { /* update status, restore inventory */ }
    void sendReceipt(...) { /* format and send email */ }
    void exportOrdersToCsv(...) { /* format CSV and write file */ }
    void syncPaymentProvider(...) { /* communicate with payment API */ }
    void rebuildSearchIndex(...) { /* update search index */ }
}
```

This is illustrative code about **responsibility distribution**, not a class that compiles verbatim since `...` parameters are undefined.

To identify an overloaded class, try asking: "What events cause this class to change?"

| Change Request | Affected Part in `OrderManager` | Knowledge Owner |
| --- | --- | --- |
| Change free-shipping threshold | Fee/pricing calculation | Pricing policy |
| Change email template | `sendReceipt` | Presentation/notifications |
| Change CSV format | `exportOrdersToCsv` | Reporting export |
| Change payment gateway protocol | `syncPaymentProvider` | Payment integration |
| Change cancellation status rules | `cancelOrder` | Order lifecycle |
| Change indexing strategy | `rebuildSearchIndex` | Search |

If these changes are usually **independent**, yet all require editing and testing one large class, the class has multiple unrelated reasons to change. This is one way to apply *Single Responsibility Principle* (SRP) thinking: each component should have one **cohesive reason to change**, not "only one method allowed".

### Common Large/God Class Signs

- Groups of fields serving only a few different methods, e.g. `mailClient` used only in `sendReceipt`, `csvWriter` used only in `exportOrders`.
- Multiple methods sharing neither invariants nor domain data.
- A change in one feature forces recompiling, reviewing, or retesting unrelated parts of the class.
- The class knows details of many libraries and infrastructure layers: SQL, HTTP, SMTP, file formats.
- The constructor takes a long list of dependencies because the class does too much.
- Very broad class names like `Manager`, `Processor`, `Helper`, `Util` with sprawling actual behavior.
- Methods constantly pass around many variables/objects just to carry them past unrelated logic.

A `Manager` name or many dependencies **is only a signal**, not a verdict. An application service coordinating several systems can be reasonable if it does not implement each system's details itself. Examine whether the class **makes every decision and does all the work** or simply **orchestrates clearly separated contracts**.

## 4. Java Example: A Checkout Method Doing Too Much

Suppose a retail system has simple rules:

- Order ID and email must not be blank.
- The cart must have at least one item; SKU must not be blank, quantity positive, unit price in VND non-negative.
- Subtotal equals the sum of `quantity × unitPriceVnd`; detect overflow.
- VIP customers or carts from 500,000 VND get free shipping; otherwise the fee is 25,000 VND.
- Save the order first, then send the receipt. If saving fails, do not send the receipt.

Data model and two I/O contracts:

```java
import java.util.List;

record CartItem(String sku, int quantity, long unitPriceVnd) {}

record CheckoutInput(
        String orderId,
        String email,
        boolean vip,
        List<CartItem> items
) {}

record Receipt(
        String orderId,
        long subtotalVnd,
        long shippingFeeVnd,
        long totalVnd
) {}

interface OrderStore {
    void save(Receipt receipt);
}

interface ReceiptSender {
    void send(String email, Receipt receipt);
}
```

The initial version concentrates most logic into a single method:

```java
import java.util.Objects;

final class CheckoutManager {
    private final OrderStore store;
    private final ReceiptSender sender;

    CheckoutManager(OrderStore store, ReceiptSender sender) {
        this.store = Objects.requireNonNull(store);
        this.sender = Objects.requireNonNull(sender);
    }

    Receipt checkout(CheckoutInput input) {
        if (input == null) {
            throw new IllegalArgumentException("Checkout input is required");
        }
        if (input.orderId() == null || input.orderId().isBlank()) {
            throw new IllegalArgumentException("Order ID is required");
        }
        if (input.email() == null || input.email().isBlank()) {
            throw new IllegalArgumentException("Email is required");
        }
        if (input.items() == null || input.items().isEmpty()) {
            throw new IllegalArgumentException("Cart cannot be empty");
        }

        long subtotalVnd = 0L;
        for (CartItem item : input.items()) {
            if (item == null) {
                throw new IllegalArgumentException("Cart item is required");
            }
            if (item.sku() == null || item.sku().isBlank()) {
                throw new IllegalArgumentException("SKU is required");
            }
            if (item.quantity() <= 0) {
                throw new IllegalArgumentException("Quantity must be positive");
            }
            if (item.unitPriceVnd() < 0L) {
                throw new IllegalArgumentException("Negative unit price");
            }

            long lineTotal = Math.multiplyExact(
                    item.unitPriceVnd(), item.quantity());
            subtotalVnd = Math.addExact(subtotalVnd, lineTotal);
        }

        long shippingFeeVnd;
        if (input.vip() || subtotalVnd >= 500_000L) {
            shippingFeeVnd = 0L;
        } else {
            shippingFeeVnd = 25_000L;
        }

        long totalVnd = Math.addExact(subtotalVnd, shippingFeeVnd);
        Receipt receipt = new Receipt(
                input.orderId(), subtotalVnd, shippingFeeVnd, totalVnd);

        store.save(receipt);
        sender.send(input.email(), receipt);

        return receipt;
    }
}
```

The code may work correctly for the assumed requirements. Yet to understand `checkout`, readers must switch across at least four groups of work:

1. Validating header input.
2. Validating each item and computing the subtotal.
3. Applying the shipping fee policy.
4. Saving and sending the receipt.

This is a candidate signal for **Extract Method/Extract Class**, not proof that forty classes must be created immediately. A good step is **naming the calculation clearly and separating pure calculation from I/O**, while keeping the processing order unchanged.

### Testability Issues Seen in the Example

To test the 499,999 / 500,000 VND threshold, a test has to call `checkout` and supply `OrderStore` and `ReceiptSender`. While doable with fakes, pricing calculation likely deserves testing as an independent rule.

When changing the fee policy, the function currently has to be read alongside the email and persistence flow. As pricing grows more complex (promotions, taxes, delivery zones), the method will continue to expand.

## 5. Start with Small, Domain-Named Extract Method

**Extract Method** moves a code block doing a clear task into its own method, then calls that method from the original location.

Instead of writing:

```java
long shippingFeeVnd;
if (vip || subtotalVnd >= 500_000L) {
    shippingFeeVnd = 0L;
} else {
    shippingFeeVnd = 25_000L;
}
```

we can have:

```java
private static final long FREE_SHIPPING_THRESHOLD_VND = 500_000L;
private static final long STANDARD_FEE_VND = 25_000L;

private static long shippingFeeVnd(boolean vip, long subtotalVnd) {
    if (vip || subtotalVnd >= FREE_SHIPPING_THRESHOLD_VND) {
        return 0L;
    }
    return STANDARD_FEE_VND;
}
```

The call site becomes:

```java
long feeVnd = shippingFeeVnd(input.vip(), subtotalVnd);
```

The method name tells **what is being computed**; the constants tell **the meaning of the threshold**. This may be enough if the logic is only used in one place and has no independent reason to change yet.

### A Useful Extraction Typically Has Three Traits

- The extracted block has **explainable inputs and output**, without forcing readers to know distant mutable variables.
- The method name describes a **concept or intent**, not just `doStep2` or `processData`.
- The caller reads like the steps of the problem, while lower-level details have their own responsibility.

For example, `validateCartItems` carries more meaning than `helper1`. Yet moving a 5-line block into `calculatePartA` and adding `calculatePartB` just to lower line count can make the code harder to follow.

## 6. Extract Pricing When It Has Its Own Reason to Change

If pricing rules are likely to evolve independently (changing thresholds, adding loyalty tiers or taxes), a small domain-aligned class can be helpful.

Define a named result:

```java
record CheckoutTotals(
        long subtotalVnd,
        long shippingFeeVnd,
        long totalVnd
) {}
```

A class responsible for validating items and calculating fees:

```java
import java.util.List;

final class CartPricing {
    private static final long FREE_SHIPPING_THRESHOLD_VND = 500_000L;
    private static final long STANDARD_FEE_VND = 25_000L;

    CheckoutTotals price(List<CartItem> items, boolean vip) {
        if (items == null || items.isEmpty()) {
            throw new IllegalArgumentException("Cart cannot be empty");
        }

        long subtotalVnd = 0L;
        for (CartItem item : items) {
            if (item == null) {
                throw new IllegalArgumentException("Cart item is required");
            }
            if (item.sku() == null || item.sku().isBlank()) {
                throw new IllegalArgumentException("SKU is required");
            }
            if (item.quantity() <= 0) {
                throw new IllegalArgumentException("Quantity must be positive");
            }
            if (item.unitPriceVnd() < 0L) {
                throw new IllegalArgumentException("Negative unit price");
            }

            long lineTotal = Math.multiplyExact(
                    item.unitPriceVnd(), item.quantity());
            subtotalVnd = Math.addExact(subtotalVnd, lineTotal);
        }

        long shippingFeeVnd =
                vip || subtotalVnd >= FREE_SHIPPING_THRESHOLD_VND
                        ? 0L
                        : STANDARD_FEE_VND;

        long totalVnd = Math.addExact(subtotalVnd, shippingFeeVnd);

        return new CheckoutTotals(
                subtotalVnd, shippingFeeVnd, totalVnd);
    }
}
```

This class **does not call a database, email, or system clock**. Given the same input and no external state, it returns the same result or throws the same defined error type. Hence cases like 499,999 / 500,000 VND or overflow can be tested locally.

Do not force `CartPricing` to handle everything related to orders. It should not know how to send emails, catch JDBC errors, or handle payment protocol retries. Naming and responsibility go together.

### Pass Structured Data, Avoid Extracting Methods with Too Many Parameters

A sign of a poor extraction:

```java
long calculate(
        String sku,
        int quantity,
        long unitPrice,
        boolean vip,
        String region,
        String currency,
        long discount,
        long tax,
        boolean weekend) {
    // ...
}
```

If parameters belong to a stable concept, you can use a domain data type with an appropriate name and invariants. However, **do not create a "context" holding all system state** just to avoid parameter lists: `Map<String, Object>` or `GenericContext` often obscures the contract and hides mispassed-argument bugs.

In the pricing example, `List<CartItem>` and `boolean vip` sufficiently describe the inputs; `CheckoutTotals` returns three related values without mutable output parameters.

## 7. The Orchestrating Method After Extracting Responsibilities

`CheckoutService` can keep the responsibility of **orchestrating a single order creation**, while pricing details live in `CartPricing`:

```java
import java.util.Objects;

final class CheckoutService {
    private final CartPricing pricing;
    private final OrderStore store;
    private final ReceiptSender sender;

    CheckoutService(
            CartPricing pricing,
            OrderStore store,
            ReceiptSender sender
    ) {
        this.pricing = Objects.requireNonNull(pricing);
        this.store = Objects.requireNonNull(store);
        this.sender = Objects.requireNonNull(sender);
    }

    Receipt checkout(CheckoutInput input) {
        if (input == null) {
            throw new IllegalArgumentException("Checkout input is required");
        }
        requireText(input.orderId(), "Order ID");
        requireText(input.email(), "Email");

        CheckoutTotals totals = pricing.price(input.items(), input.vip());

        Receipt receipt = new Receipt(
                input.orderId(),
                totals.subtotalVnd(),
                totals.shippingFeeVnd(),
                totals.totalVnd());

        store.save(receipt);
        sender.send(input.email(), receipt);
        return receipt;
    }

    private static void requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " is required");
        }
    }
}
```

In the new version, readers can see the **business sequence** directly inside `checkout`:

```text
Validate required information
          |
          v
Price the cart
          |
          v
Build receipt
          |
          v
Save receipt
          |
          v
Send notification
          |
          v
Return result
```

The benefit is not merely fewer lines. Each component has an easily explainable reason to change:

- `CartPricing`: money calculation rules and line-item validation.
- `CheckoutService`: orchestration order of the checkout flow.
- `OrderStore`: persistence contract.
- `ReceiptSender`: receipt-sending contract.

**Note:** the example does not solve the distributed requirement "saving and sending email must succeed together or fail together". If `store.save` succeeds and `sender.send` fails, the order may already be saved even though the caller receives an exception. This existed in the old version as well. Merely splitting classes **does not automatically fix consistency issues**; a separate business decision and suitable mechanism like outbox/idempotency are needed when required. Never silently alter behavior in a refactoring described as "structure-only".

## 8. From Large Class to Cohesive Components

When a class contains multiple loosely related method groups, **Extract Class** can move a group of data and behavior sharing a reason to change into its own component.

For instance, the original `OrderManager` handled pricing, file export, and notifications. It could be reorganized along boundaries:

| Responsibility | Potential Owning Component | What to Keep Clear |
| --- | --- | --- |
| Subtotal, fees, discounts | `CartPricing` or `OrderPricingPolicy` | Money rules and rounding |
| Checkout orchestration | `CheckoutService` | Sequence, errors, and outcome |
| Save/query orders | `OrderStore` / `OrderRepository` | Data contract, transactions |
| Generate CSV content | `OrderCsvExporter` | Headers, escaping, encoding |
| Send receipts | `ReceiptSender` | Sending contract, errors, and retries |
| Cancel and transition order status | `OrderLifecycleService` or `Order` model | State transitions and invariants |

This is an **illustrative analysis**, not a mandatory architecture for every application. If a class only has two small pricing methods and no independent change requirements, adding a `PricingFactory`, `PricingRegistry`, and `AbstractPricingHandler` can make the system harder to understand.

### Group by Reason to Change, Not by Forcing Every Verb Into a Class

An overreaction might look like:

```text
ValidateOrderService
CalculateSubtotalService
DecideShippingService
ConstructReceiptService
SaveReceiptService
SendReceiptService
CheckoutCoordinatorService
```

If each service only contains a forwarding call, readers must open many files to understand one simple workflow. Good decomposition needs **meaningful boundaries**, not just splitting line counts.

One `CartPricing` class can own several related pricing operations because they may share rounding rules, currency units, and invariants. There is no need to split `addLineTotals` and `checkShippingThreshold` into two independent services when they change together and have no separate dependencies.

## 9. Cohesion and Coupling: Checking After Extraction

Two concepts help evaluate refactoring results:

**Cohesion:** do the methods and data inside a component serve a shared concept/purpose?

**Coupling:** to change or test this component, how many other components must be understood and affected?

For example, `CartPricing` has relatively clear cohesion: inputs are cart items and VIP status, outputs are money amounts. It needs no SMTP or SQL dependencies.

`CheckoutService` still depends on `OrderStore` and `ReceiptSender`, but depends at the **contract level**, because it must orchestrate saving and sending. An orchestrator with multiple dependencies is not necessarily a God Class if it does not implement each adapter's details itself.

A pragmatic evaluation:

- When email formatting changes, does `CartPricing` need editing?
- When fee rules change, does the JDBC adapter need editing?
- When the email provider changes, does the money formula need editing?
- When adding a CSV column, does the checkout flow need editing?
- When running fee threshold tests, must a database be started?

If most answers are **no**, the boundaries have likely improved independence. Yet also avoid creating so many abstraction layers that every small change requires editing a factory, registry, and configuration.

## 10. Refactoring Risks: Preserve Behavior Before Improving Design

Splitting a long method can unintentionally alter behavior, even when the goal is merely "easier to read".

Risk areas in the checkout example:

1. **Validation order:** a case missing both email and having an invalid item previously reported the email error first; changing order alters the observable error result.
2. **Boundary conditions:** `>= 500_000` differs from `> 500_000`.
3. **Arithmetic:** `Math.addExact` and `Math.multiplyExact` report overflow; replacing them with regular operators can produce wrong values.
4. **Side effects:** `store.save` must occur before `sender.send` under the current contract.
5. **Failure timing:** invalid input or invalid calculation must be rejected before writing data.
6. **Collection nature:** copying, sorting, or re-filtering the cart can alter order or contents.
7. **Transactions and retries:** moving calls across transaction boundaries or changing exception catching can alter consistency.

A safe refactoring requires identifying **current behavior** before editing. If old behavior is found to actually be a bug, it can be fixed, but should be treated as a **separate functional change** with corresponding tests and impact assessment.

### Do Not Accidentally Turn Exceptions Into Default Values

For example, when `CartPricing` detects a negative price, it rejects the order. If a new helper "conveniently" uses `Math.max(0, price)`, renaming and splitting code has quietly turned invalid data into a zero price. That is no longer a pure structural refactoring.

For money and access-control logic, preserving exact error semantics is usually more important than reducing branch count.

## 11. Write Characterization Tests Before Moving Logic

A small test suite can protect critical rules. JUnit 5 example for `CartPricing`:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class CartPricingTest {
    private final CartPricing pricing = new CartPricing();

    @Test
    void nonVipBelowThresholdPaysShipping() {
        CheckoutTotals result = pricing.price(
                List.of(new CartItem("A", 1, 499_999L)),
                false);

        assertEquals(499_999L, result.subtotalVnd());
        assertEquals(25_000L, result.shippingFeeVnd());
        assertEquals(524_999L, result.totalVnd());
    }

    @Test
    void exactThresholdAndVipAreFree() {
        CheckoutTotals exactThreshold = pricing.price(
                List.of(new CartItem("A", 1, 500_000L)),
                false);
        CheckoutTotals vip = pricing.price(
                List.of(new CartItem("A", 1, 100_000L)),
                true);

        assertEquals(0L, exactThreshold.shippingFeeVnd());
        assertEquals(0L, vip.shippingFeeVnd());
    }

    @Test
    void rejectsInvalidInputAndOverflow() {
        assertThrows(IllegalArgumentException.class, () ->
                pricing.price(List.of(), false));
        assertThrows(IllegalArgumentException.class, () ->
                pricing.price(List.of(new CartItem("A", 0, 100L)), false));
        assertThrows(ArithmeticException.class, () ->
                pricing.price(
                        List.of(new CartItem("A", 2, Long.MAX_VALUE)),
                        false));
    }
}
```

These tests prove the conditions **for the tested set**, not that every business state is covered. Additional tests can be added for negative unit prices, blank SKUs, multi-line subtotal overflow, and null inputs.

When migrating from `CheckoutManager` to `CheckoutService`, workflow behavioral tests should retain the role of verifying I/O sequence:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class CheckoutServiceTest {
    @Test
    void savesBeforeSendingAndReturnsReceipt() {
        List<String> events = new ArrayList<>();
        OrderStore store = receipt -> events.add("saved");
        ReceiptSender sender = (email, receipt) -> events.add("sent");

        CheckoutService service =
                new CheckoutService(new CartPricing(), store, sender);

        Receipt receipt = service.checkout(new CheckoutInput(
                "O-1",
                "buyer@example.test",
                false,
                List.of(new CartItem("A", 1, 500_000L))));

        assertEquals(500_000L, receipt.totalVnd());
        assertEquals(List.of("saved", "sent"), events);
    }

    @Test
    void invalidCartDoesNotWriteOrSend() {
        List<String> events = new ArrayList<>();
        OrderStore store = receipt -> events.add("saved");
        ReceiptSender sender = (email, receipt) -> events.add("sent");

        CheckoutService service =
                new CheckoutService(new CartPricing(), store, sender);

        assertThrows(IllegalArgumentException.class, () ->
                service.checkout(new CheckoutInput(
                        "O-1",
                        "buyer@example.test",
                        false,
                        List.of(new CartItem("A", 0, 100L)))));
        assertTrue(events.isEmpty());
    }

    @Test
    void storageFailureDoesNotSendReceipt() {
        OrderStore store = receipt -> {
            throw new IllegalStateException("Store unavailable");
        };
        List<String> events = new ArrayList<>();
        ReceiptSender sender = (email, receipt) -> events.add("sent");

        CheckoutService service =
                new CheckoutService(new CartPricing(), store, sender);

        assertThrows(IllegalStateException.class, () ->
                service.checkout(new CheckoutInput(
                        "O-1",
                        "buyer@example.test",
                        false,
                        List.of(new CartItem("A", 1, 500_000L)))));
        assertTrue(events.isEmpty());
    }
}
```

These tests use fakes/lambdas to observe behavior without depending on a real database or email system. They **do not replace integration tests** for transactions, persistence, and delivery protocols. When changing data boundaries or error handling, additional verification at the appropriate level is required.

### Equivalence Testing Between Old and New Versions

You can run both `CheckoutManager` and `CheckoutService` with the same inputs and separate fakes, then compare `Receipt` and event sequences. On a representative input set, this helps catch unintended differences. However, if both implementations share a business bug, equivalence comparison cannot detect that bug; requirement-based tests are still needed.

## 12. Refactoring Techniques for Long Methods: Choosing the Right Tool

| Technique | When to Consider | Risks to Watch For |
| --- | --- | --- |
| **Extract Method** | A block has a clear intent and clear inputs/outputs | Generic names, passing too many variables, hiding side effects |
| **Introduce/Extract Parameter Object** | Several parameters share one concept or always travel together | Creating an overly broad, mutable "context" lacking validation |
| **Replace Temp with Query** | A temporary variable merely holds a clearly named pure result | Repeated recomputation adding cost or changing behavior |
| **Guard Clauses** | Early-exclusion cases reduce nesting | Condition ordering and exceptions may shift |
| **Split Phase** | A workflow has natural stages: parse → validate → compute | Changing side-effect order or losing needed state |
| **Extract Class** | A group of methods and data has its own reason to change | Increasing cross-dependencies, breaking invariants when moving data |
| **Move Method** | Behavior mostly uses another component's data and rules | Accidentally widening internal APIs or creating circular dependencies |

These techniques can be combined rather than forming a mandatory sequence. Sometimes renaming variables and using early returns is enough without adding new classes.

### The "Temporary Variables" and State Scope Problem

A long method often uses variables like `subtotal`, `discount`, `tax`, `fee`, `total`, `error`, and `result`. When extracting a calculation block, having to pass 12 variables in and out is a sign to examine:

- Which values belong to one concept like `CheckoutTotals`?
- Can an immutable result be returned instead of passing mutable output parameters?
- Do computation and persistence phases need separating?
- Are some variables only used because earlier steps mutate shared state?

Do not "fix" this by turning every local variable into a class field. Doing so can create **shared state and concurrency bugs** when the service handles multiple requests.

## 13. Refactoring a Large Class: Preserving Invariants and Ownership Boundaries

Extracting logic out of a large class requires knowing who **owns the data and ensures consistency**. For example, an `Inventory` class manages quantities, computes shipping fees, and writes logs. Pricing can be separated from inventory. Yet deducting stock should not be split across three independent classes if they must coordinate atomically to protect invariants.

A wrong decision:

```text
InventoryReader reads remaining quantity
       |
       v
InventoryPolicy decides deduction is possible
       |
       v
InventoryWriter writes new quantity
```

If two requests run concurrently, both may read "1 remaining" and both decide to succeed. "Splitting responsibilities" does not replace transactions or atomic updates.

For invariants involving shared state, consider:

- Keeping decision and update within an appropriate transaction boundary.
- Using conditional updates or locking/versioning when guarding against concurrent overwrites.
- Separating pure calculation from I/O **without breaking an atomic operation**.
- Clearly specifying which outcomes remain uncertain when external dependencies time out.

The destination of refactoring is **clearer ownership**, not scattering every step into independent services and hoping state stays consistent.

## 14. Long Methods Caused by Complex Business Conditions: How to Handle?

Not every long method should be split merely by length. Sometimes the issue is a rule table or state machine.

Example:

```java
if (status == PENDING && paymentConfirmed) {
    // ...
} else if (status == PAID && refundRequested) {
    // ...
} else if (status == CANCELLED && paymentConfirmed) {
    // ...
}
```

Many branches may indicate the process has **states and transitions** needing modeling. A transition table, enum, or domain-behavior methods can be clearer than splitting every `if` into `check1()`, `check2()`.

When conditions depend on multiple dimensions such as delivery region, customer tier, effective date, and product, specialized policies can be used if they **genuinely change independently**. Yet do not build a dynamic rule engine for a few stable conditions just because one method got long.

Guiding question: "Are readers struggling because they must **remember too many conditions**, because **rules are mixed together**, or because **the rules themselves are genuinely complex**?" Each cause requires a different measure.

## 15. Line Count, Complexity, Coupling, and Churn: Supporting Signals

Analysis tools can report:

- **Method length / line count:** the method has many details to read.
- **Cyclomatic complexity:** number of independent control-flow decision points per the tool's convention.
- **Cognitive complexity / nesting depth:** sign that readers must hold lots of context.
- **Class size / field count / dependency count:** the class has broad scope or many elements to know.
- **Churn:** a file/class changes often over a time window.
- **Regression bugs:** code areas where incidents frequently follow edits.

There is no threshold like "over 30 lines must definitely be split" that fits all projects. Complexity score definitions can vary across tools or versions. These metrics should yield an **investigation candidate list**, then be combined with change history and business risk.

A hypothetical analysis table:

| Component | Signal | Context | Investigation Priority |
| --- | --- | --- | --- |
| `CheckoutManager` | Multiple responsibilities, edited constantly | Fee, email, and storage edits frequently conflict | High |
| `CsvParser.parse` | 120 lines, many branches | Stable code, well tested, few bugs | Evaluate before changing |
| `PaymentStateMachine` | Many states | Genuinely complex domain model, high risk | High even if not a God Class |
| `ReportFormatter` | Many lines building output | One clear responsibility, transparent inputs/outputs | Not necessarily worth refactoring |

**Ratings in the table are illustrative examples only**, not measurements from a specific repository.

A practical technique is choosing **the intersection of hard to understand, frequently changing, and high impact**, rather than simply picking the longest file.

## 16. Safe Step-by-Step Refactoring Process

When a Long Method or Large Class needs improvement, you can use the following process:

### Step 1: Pick a Concrete Change Requirement

For example: "Change the free-shipping policy without changing persistence or email sending." Do not start by deleting an entire class just because a tool flagged it.

### Step 2: Document the Contract and Side Effects

List valid inputs, outputs, exceptions, I/O order, and invariants. If transactions exist, identify current transaction boundaries. For `CheckoutManager`, the sequence "validate → calculate → save → send" is one part to watch.

### Step 3: Write or Strengthen Characterization Tests

Protect cases at thresholds, empty/negative inputs, overflow, persistence errors, and side-effect ordering. If current behavior has a bug with no fix request yet, note the issue to separate functional changes from refactoring.

### Step 4: Extract Clearly Named Methods

Pick an independent block such as `calculateShippingFeeVnd` or `validateItems`. Check whether the extracted snippet introduces too many variables or hidden dependencies.

### Step 5: Extract a Class Only When There Is an Independent Reason to Change

If pricing continues to evolve and benefits from independent testing, move it to `CartPricing`. If it is just a stable two-line comparison, keeping a small method in the class may suffice.

### Step 6: Preserve and Verify Consistency Boundaries

Do not move DB calls outside transactions, do not alter event-sending order, and do not swallow errors just to shorten code. For I/O operations, add integration tests when needed.

### Step 7: Re-Run Tests and Read as a Maintainer

Passing tests is not enough if the new code forces readers through too many classes. Simulate a new requirement: "add remote-area fee." If the edit location is clearer and impact is narrower, the refactoring likely met its goal.

### Step 8: Record Decisions in Review

Describe which responsibilities were separated, which behaviors were preserved, and which tests protect them. Where important, note unresolved issues such as email failing after order persistence.

Working in small steps makes it easy to revert if an unintended behavior change is discovered.

## 17. Common Wrong Fixes

**Splitting solely by line count.** A method handling a clear mapping table can be long yet cohesive; splitting it may only increase the number of places to open.

**Giving helpers generic names.** `stepOne`, `processPart`, `doWork` do not help readers understand the domain, even if they shorten the original method.

**Creating a class for every small calculation.** A `SubtractDiscountService` class with one line and its own interface can add indirection without reducing risk.

**Turning local variables into shared fields.** This can cause concurrency bugs, state leaks across requests, and harder testing.

**Using a huge "Context" to pass everything.** A `Map<String, Object>` or DTO with dozens of unrelated attributes hides the contract and increases coupling.

**Splitting by layer without checking invariants.** Moving update operations outside a transaction can break atomicity.

**Changing conditions during refactoring.** A `>` turning into `>=`, flipping branch order, or altering error catching can change behavior.

**Equating many dependencies with God Class.** An orchestrator class can be sound when its dependencies are clear contracts and it does not implement all details itself.

**Spreading logic across too many classes.** Per-method complexity drops while cross-class reading paths grow longer; overall maintainability can worsen.

**Keeping everything untouched because "it runs fine."** If a code region makes every change risky and already causes regressions, ignoring the code smell also has a real cost.

## 18. When Not to Rush Refactoring

There are situations where keeping a relatively large method or class is a justified choice:

- A multi-step linear algorithm serving one goal, clearly named and tested, easy for readers to follow end-to-end.
- Code describing a complex state table or layout that rarely changes; splitting it breaks the bird's-eye view.
- Auto-generated code should not be edited by hand; change the generator or schema if there truly is an issue.
- Very old, stable, rarely modified code that is high-risk to split; strengthen tests/observability first.
- A domain object that must keep multiple operations around one invariant; splitting may lose state ownership.

**Avoiding refactoring** does not mean "doing nothing." You can add tests, document tricky rules, or prepare change boundaries before the next feature arrives.

Conversely, if a method causes frequent conflicts, a class is edited by multiple teams for unrelated responsibilities, or testing a small rule always requires booting the whole system, that is real evidence to prioritize improvement.

## 19. Case Study Exercises

### Scenario A: A 150-Line Method That Is One Algorithm

A 150-line CSV parser handles reading characters, recognizing quotes, handling escapes, and terminating records. The code is well tested and rarely changes.

Will you decide to refactor based on line count or evaluate state-tracking readability? If splitting, which boundaries help readers understand without breaking the state machine's consistency?

### Scenario B: A 2,000-Line Order Management Class

`OrderManager` calculates prices, manages inventory, sends emails, generates PDFs, and calls payment gateways. Teams changing email templates frequently conflict with changes to payment logic.

Build a table of "reason to change → method/field group → new owner". Choose one responsibility to extract first and identify the tests needed to protect it.

### Scenario C: Refactoring Breaks a Transaction

An old method updated inventory and created an order in the same transaction. After splitting into `InventoryService` and `OrderService`, the two operations are called independently and can partially succeed.

Distinguish separating responsibilities from moving atomic boundaries. Propose where transaction orchestration belongs and an integration test for when the second step fails.

### Scenario D: More Helpers Yet Harder to Read

An originally 30-line `calculateShippingFee` method is split into 12 helpers named `partA`…`partL` and three interfaces; changing one condition now requires opening six files.

Explain why reducing lines in the original method is not enough proof of improvement. Propose naming and grouping logic by concept rather than line count.

### Scenario E: Off-by-One Bug at Money Threshold

While moving logic into `CartPricing`, a developer changes `subtotalVnd >= 500_000L` to `subtotalVnd > 500_000L`. Existing tests only used 400,000 and 600,000 VND so they still pass.

Write tests at 499,999, 500,000, and 500,001 VND. Explain why boundary testing matters during Extract Method/Class.

### Scenario F: Email Fails After Successful Save

A checkout system saves the order successfully, then the email service times out. The new classes are cleanly separated, yet users retry and create duplicate orders because the API returns an error.

Distinguish **the multi-responsibility code smell** from **the distributed consistency and idempotency problem**. What boundary did class extraction help expose, and what business decisions/extra tests are needed before changing behavior?

For each scenario, answer along the chain: **symptom → mixed responsibilities → cause and risk → smallest change → verification test → new abstraction cost**.

## 20. Takeaways

**Long methods** and **classes concentrating too many responsibilities** are signals to question comprehension, modification, and testing costs, not automatic conclusions from line count.

- For long methods, look for business blocks, mixed abstraction levels, long-lived temporary variables, and interleaved side effects.
- For large classes, analyze **independent reasons to change** and cohesive groups of behavior and data.
- Start with clear naming and Extract Method; only use Extract Class when a genuine responsibility boundary exists.
- Keep business orchestration easy to follow without pushing logic into dozens of helpers or generic registries.
- Take special care to protect boundary conditions, error handling, side-effect order, and transactions when refactoring.
- Use behavioral tests, change history, complexity metrics, and review feedback to evaluate real benefit.
- A long yet cohesive class can be acceptable; a short class with multiple responsibilities can still be a code smell.

A quality design does not necessarily have the fewest lines or the most classes. It helps maintainers see **where each responsibility belongs, why edits go there, and how to verify changes without breaking other parts**.
