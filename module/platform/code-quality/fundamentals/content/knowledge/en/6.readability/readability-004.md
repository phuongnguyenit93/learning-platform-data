# Structuring Methods Around an Easy-to-Follow Execution Flow

> **Chapter:** Readability  
> **Module:** CODE_QUALITY_FUNDAMENTALS — Understand the properties that determine whether source code is reliable, easy to understand, and easy to change.

When reading a method, developers usually want to answer in sequence: **are the inputs valid, what is the main operation, how are special cases handled, and where is the result produced?** If steps are scattered across multiple nested branches, state mutations are interleaved with calculations, or function calls have unclear names, readers have to reconstruct the execution story in their heads.

A method with an **easy-to-follow execution flow** lets readers read from top to bottom and recognize the decision sequence without constantly jumping back and forth to guess the purpose. This is an aspect of *readability*, directly tied to correctness, testability, and modifiability: the easier it is to see steps and boundaries, the better basis a maintainer has for assessing the impact of a change.

The goal of this lesson is to learn how to organize **the main flow, exceptional conditions, abstraction levels, intermediate data, and side effects** into a clear sequence—while avoiding refactors that alter existing behavior.

## 1. What Is the “Execution Flow” in a Method?

Think of a method as a concise presentation of a single task. Readers need to see:

1. **Preconditions to start:** which data and states are valid?
2. **Main steps:** in what order does the method transform, validate, or act on data?
3. **Decision branches:** which cases stop early, and which continue?
4. **Result or effects:** what does the method return, what does it mutate, and when does it fail?

A reference diagram for a pure calculation operation:

```mermaid
flowchart TD
    A["Receive parameters"] --> B["Check preconditions"]
    B --> C{"Eligible to process?"}
    C -->|No| D["Signal error or special result per contract"]
    C -->|Yes| E["Compute intermediate values"]
    E --> F["Apply business rules"]
    F --> G["Build and return result"]
```

This is a **thinking model**, not a rigid template. Some methods simply return an expression; others need to open resources, run transactions, or dispatch many cases with `switch`. The core idea is that **code structure reflects meaningful steps in the method's contract**.

### Signs of a Readable Flow

| Sign | What the reader gains |
| --- | --- |
| Invalid input cases appear in easy-to-find locations | Knows when main processing does not happen |
| Success path is placed prominently | Can summarize the method's purpose in one sentence |
| Conditions have domain-reflective names | Understands why a branch is taken |
| Steps operate at a relatively consistent level of detail | Not pulled away from the main story by minor details |
| Intermediate variables are created close to where they are used | Does not have to remember state from far away |
| Side effects are placed and named intentionally | Knows when the system begins changing state |
| Exceptions and exit paths are explicit | Can deduce what happens when an operation does not complete |

Short code is not automatically readable: a single expression packed with operators and negations can be harder to grasp than a few clearly named statements. Conversely, splitting a simple calculation into five helper methods can also cause readers to lose the thread.

## 2. Identifying Structures That Break the Flow

### 2.1. Deep Conditional Nesting When There Is Only One Main Path

```java
void sendConfirmation(Order order) {
    if (order != null) {
        if (order.isPaid()) {
            if (!order.isCancelled()) {
                mailSender.send(order.getCustomerEmail());
            }
        }
    }
}
```

To find the main action `mailSender.send(...)`, the reader has to traverse three levels of `if`. If the rule is genuinely “send email only for paid and non-cancelled orders”, the conditions can be flattened:

```java
void sendConfirmation(Order order) {
    if (order == null) {
        return;
    }
    if (!order.isPaid()) {
        return;
    }
    if (order.isCancelled()) {
        return;
    }

    mailSender.send(order.getCustomerEmail());
}
```

Early `return` statements at the top of a method are called **guard clauses**. They highlight the main path and reduce nesting depth. The two snippets are equivalent regarding **whether the email send is called**, assuming the status-query methods have no unexpected side effects.

Important: if the contract requires `order == null` to throw `IllegalArgumentException` rather than silently ignoring it, switching to `return` changes behavior. Guard clauses only organize flow; they **do not decide business rules on their own**.

### 2.2. Mixing Input Validation, Calculation, and State Mutation

```java
void updateInvoice(Invoice invoice, long discountVnd) {
    invoice.setDiscountVnd(discountVnd);
    if (discountVnd < 0L) {
        throw new IllegalArgumentException("Negative discount");
    }
    invoice.setPayableVnd(invoice.getSubtotalVnd() - discountVnd);
}
```

The method above **already mutated** `discountVnd` on the invoice before checking validity. When an exception occurs, the invoice may be left in an unintended state.

If the contract requires leaving the invoice unchanged on invalid input, the flow should be:

```java
void updateInvoice(Invoice invoice, long discountVnd) {
    Objects.requireNonNull(invoice, "invoice");

    long subtotalVnd = invoice.getSubtotalVnd();
    if (subtotalVnd < 0L || discountVnd < 0L || discountVnd > subtotalVnd) {
        throw new IllegalArgumentException("Invalid subtotal or discount");
    }

    long payableVnd = subtotalVnd - discountVnd;
    invoice.setDiscountVnd(discountVnd);
    invoice.setPayableVnd(payableVnd);
}
```

This example clarifies three phases: **validate → compute result → update**. However, two `set...` calls do not automatically become an atomic update; if a setter can throw or the object is accessed by multiple threads, design appropriate to the application's contract and concurrency model is still required.

### 2.3. Conditions Hard to Read Because They Both Check and Mutate State

A condition such as:

```java
if (attempts++ < MAX_ATTEMPTS && connect() && !cancelled) {
    // ...
}
```

forces the reader to reason simultaneously about attempt count, evaluation order, side effects of `connect()`, and the meaning of `cancelled`. In Java, `&&` evaluates left to right with short-circuiting; therefore, splitting or reordering components must preserve side-effect behavior.

If those steps have distinct roles, expressing them as separate statements or named methods is an easier-to-verify choice. Never casually swap conditions just to make an expression look “compact”.

## 3. Running Java Example: Calculating a Shipping Quote

Suppose an application has the following **illustrative** quoting rules:

- `subtotalVnd` is the merchandise total before the discount under consideration; `discountVnd` lies between `0` and `subtotalVnd`.
- If the delivery area is unsupported, the quote request is rejected.
- **Express** shipping has a flat fee of **50,000 VND**.
- **Standard** shipping costs **30,000 VND**, but is free when the post-discount merchandise amount is **500,000 VND or more**.
- Total payable = post-discount merchandise amount + shipping fee; if addition overflows `long`, the operation fails with an error.

The example uses integer VND values to avoid decimal and rounding complexity. The values are hypothetical rules for this lesson, not a specific system's policy.

### 3.1. Deeply Nested Version

Suppose `ShippingQuote` is a result class containing three values: `payableVnd`, `shippingFeeVnd`, and `totalVnd`.

```java
public ShippingQuote quote(
        long subtotalVnd,
        long discountVnd,
        boolean deliverySupported,
        boolean express) {

    if (subtotalVnd < 0 || discountVnd < 0 || discountVnd > subtotalVnd) {
        throw new IllegalArgumentException("Invalid amounts");
    }

    if (deliverySupported) {
        long payableVnd = subtotalVnd - discountVnd;
        long shippingFeeVnd = 30_000L;

        if (express) {
            shippingFeeVnd = 50_000L;
        } else {
            if (payableVnd >= 500_000L) {
                shippingFeeVnd = 0L;
            }
        }

        long totalVnd = Math.addExact(payableVnd, shippingFeeVnd);
        return new ShippingQuote(payableVnd, shippingFeeVnd, totalVnd);
    } else {
        throw new IllegalArgumentException("Unsupported delivery area");
    }
}
```

The code may implement the policy correctly, yet most of the core work sits inside an `if` block. The error-throwing `else` branch appears at the bottom, business-significant numbers are unnamed, and fee selection is nested inside quote construction.

### 3.2. Version with a Clear Main Flow

Below is a complete Java example for the calculation; it can live in `ShippingQuoteCalculator.java`:

```java
public final class ShippingQuoteCalculator {
    private static final long STANDARD_FEE_VND = 30_000L;
    private static final long EXPRESS_FEE_VND = 50_000L;
    private static final long FREE_STANDARD_MIN_PAYABLE_VND = 500_000L;

    public ShippingQuote quote(
            long subtotalVnd,
            long discountVnd,
            boolean deliverySupported,
            boolean express) {

        validateAmounts(subtotalVnd, discountVnd);
        if (!deliverySupported) {
            throw new IllegalArgumentException("Unsupported delivery area");
        }

        long payableVnd = subtotalVnd - discountVnd;
        long shippingFeeVnd = calculateShippingFeeVnd(payableVnd, express);
        long totalVnd = Math.addExact(payableVnd, shippingFeeVnd);

        return new ShippingQuote(payableVnd, shippingFeeVnd, totalVnd);
    }

    private static void validateAmounts(long subtotalVnd, long discountVnd) {
        if (subtotalVnd < 0L || discountVnd < 0L || discountVnd > subtotalVnd) {
            throw new IllegalArgumentException("Invalid amounts");
        }
    }

    private static long calculateShippingFeeVnd(
            long payableVnd, boolean express) {

        if (express) {
            return EXPRESS_FEE_VND;
        }
        if (payableVnd >= FREE_STANDARD_MIN_PAYABLE_VND) {
            return 0L;
        }
        return STANDARD_FEE_VND;
    }

    public static final class ShippingQuote {
        private final long payableVnd;
        private final long shippingFeeVnd;
        private final long totalVnd;

        public ShippingQuote(
                long payableVnd, long shippingFeeVnd, long totalVnd) {
            this.payableVnd = payableVnd;
            this.shippingFeeVnd = shippingFeeVnd;
            this.totalVnd = totalVnd;
        }

        public long getPayableVnd() {
            return payableVnd;
        }

        public long getShippingFeeVnd() {
            return shippingFeeVnd;
        }

        public long getTotalVnd() {
            return totalVnd;
        }
    }
}
```

To read `quote(...)`, we can follow the exact order the domain requires:

1. **Validate amounts** and **delivery area** before calculating.
2. **Compute post-discount merchandise amount**.
3. **Determine shipping fee** according to policy.
4. **Calculate total** with overflow check.
5. **Construct result** and return it.

Fee selection is extracted into `calculateShippingFeeVnd(...)` because it is **a named rule of its own**; when the free-shipping threshold needs to change, readers know exactly where to look. Constants explain what the numbers mean. The main flow does not have to dive into `if` details to understand how a quote is assembled.

**Extracting a method is not automatically good.** If `calculateShippingFeeVnd(...)` merely returned an unnamed variable or hid significant side effects, extracting it could hurt readability. Here, the method name expresses a meaningful step with well-defined inputs/outputs and no external state mutations.

### 3.3. Preserving Testable Behaviors

| Input | Post-discount subtotal | Shipping fee | Total / outcome |
| --- | ---: | ---: | --- |
| 499,999 VND, discount 0, supported area, standard | 499,999 | 30,000 | 529,999 |
| 500,000 VND, discount 0, supported area, standard | 500,000 | 0 | 500,000 |
| 600,000 VND, discount 100,000, supported area, standard | 500,000 | 0 | 500,000 |
| 600,000 VND, discount 0, supported area, express | 600,000 | 50,000 | 650,000 |
| 600,000 VND, discount 0, unsupported area | — | — | `IllegalArgumentException` |
| 100,000 VND, discount 120,000 | — | — | `IllegalArgumentException` |
| `Long.MAX_VALUE` VND, discount 0, express | Valid value | 50,000 | `ArithmeticException` on total addition |

Boundary cases demonstrate why refactoring code into readable steps must still be paired with **behavioral equivalence checks**. Accidentally changing the threshold from `>=` to `>` alters the result for exactly 500,000 VND. Removing `Math.addExact` allows `long` addition to overflow silently and produce the wrong total.

### 3.4. Tests Focused on the Business Flow

JUnit 5 example for the `ShippingQuoteCalculator` class defined above:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ShippingQuoteCalculatorTest {
    private final ShippingQuoteCalculator calculator =
            new ShippingQuoteCalculator();

    @Test
    void standardShippingIsFreeAtThreshold() {
        ShippingQuoteCalculator.ShippingQuote quote =
                calculator.quote(600_000L, 100_000L, true, false);

        assertEquals(500_000L, quote.getPayableVnd());
        assertEquals(0L, quote.getShippingFeeVnd());
        assertEquals(500_000L, quote.getTotalVnd());
    }

    @Test
    void standardShippingCostsFeeBelowThreshold() {
        ShippingQuoteCalculator.ShippingQuote quote =
                calculator.quote(499_999L, 0L, true, false);

        assertEquals(30_000L, quote.getShippingFeeVnd());
        assertEquals(529_999L, quote.getTotalVnd());
    }

    @Test
    void expressShippingKeepsItsFeeAboveThreshold() {
        ShippingQuoteCalculator.ShippingQuote quote =
                calculator.quote(600_000L, 0L, true, true);

        assertEquals(50_000L, quote.getShippingFeeVnd());
        assertEquals(650_000L, quote.getTotalVnd());
    }

    @Test
    void unsupportedAreaIsRejected() {
        assertThrows(
                IllegalArgumentException.class,
                () -> calculator.quote(600_000L, 0L, false, false));
    }

    @Test
    void totalOverflowIsRejected() {
        assertThrows(
                ArithmeticException.class,
                () -> calculator.quote(Long.MAX_VALUE, 0L, true, true));
    }
}
```

The tests above protect several important cases. They **do not by themselves prove the entire system is correct**; if taxes, rounding, tiered discounts, or multi-zone delivery also exist in reality, the contract and test suite must be expanded to cover those rules.

## 4. Where Should Guard Clauses Be Placed?

Guard clauses are typically well-suited when cases **cannot or should not enter the main flow**:

```java
Customer loadActiveCustomer(String customerId) {
    if (customerId == null || customerId.isBlank()) {
        throw new IllegalArgumentException("Customer ID is required");
    }

    Customer customer = repository.findById(customerId);
    if (customer == null) {
        throw new CustomerNotFoundException(customerId);
    }
    if (!customer.isActive()) {
        throw new CustomerInactiveException(customerId);
    }

    return customer;
}
```

This example uses `Customer`, `repository`, and domain exceptions as hypothetical application components. Notice that **rejection reasons are placed before the valid outcome**. To understand the success flow, readers simply pass through the checks and reach `return customer`.

However, many `return` statements scattered inside a large method can make exit points and mutated state hard to track. Consider:

- Does the failure case have its own contract? If so, express it explicitly rather than just `return null`.
- Are there resources to close or transactions to complete? Prefer `try-with-resources` and appropriate transaction management when needed.
- Have any side effects already happened before `return`? If so, readers need to understand the state after exiting.
- Are both branches equally important main business flows? If so, `if/else`, `switch`, or separate handling can be clearer than framing one branch as “abnormal”.

**There is no rule saying “always have only one return” or “always use early return”.** A readable flow depends on the contract and how many steps a reader must hold in mind.

## 5. Maintain a Consistent Abstraction Level in the Main Flow

Consider this example:

```java
void submitOrder(Order order) {
    validateOrder(order);
    long totalVnd = 0L;
    for (OrderLine line : order.getLines()) {
        totalVnd = Math.addExact(
                totalVnd,
                Math.multiplyExact(line.getUnitPriceVnd(), line.getQuantity()));
    }
    reserveInventory(order);
    orderRepository.save(order);
}
```

`validateOrder`, `reserveInventory`, and `save` are named business operations, yet the sum loop sits directly between them. If the loop holds its own non-trivial rules, it can be expressed at a more consistent level:

```java
void submitOrder(Order order) {
    validateOrder(order);
    long totalVnd = calculateTotalVnd(order);
    reserveInventory(order);
    saveSubmittedOrder(order, totalVnd);
}
```

The step names show a progression: **validate → calculate → reserve inventory → save**. However, the second snippet is only a sketch; to preserve behavior, `calculateTotalVnd` must retain the overflow checks, and `saveSubmittedOrder` must persist the exact total as before per the contract. Furthermore, reserving inventory and then saving can still leave partial state if one step fails. Extracting methods **does not automatically provide atomicity**.

A useful criterion when extracting a method: **does the new method's name explain the intent the reader needs?** If the name is just `doStep1()`, `handleData()`, or `process()`, readers still have to open its body to understand it. Conversely, creating too many methods containing a single trivial statement can break flow continuity.

### When Should Details Stay Inline?

A step like:

```java
long payableVnd = subtotalVnd - discountVnd;
```

can be perfectly clear inline when both variables already carry clear meaning and the subtraction matches the specification. Adding `subtractDiscountFromSubtotal(...)` just to wrap subtraction forces readers to jump elsewhere without learning anything new. Prioritize **semantic boundaries** over aiming for every method to have very few lines.

## 6. Group Steps by Data Relationships

A common cause of tangled flow is declaring a variable too early and mutating it across multiple branches:

```java
long feeVnd = 0L;
// ... many unrelated steps ...
if (express) {
    feeVnd = 50_000L;
}
// ... many other steps ...
if (!express && payableVnd < 500_000L) {
    feeVnd = 30_000L;
}
```

Readers must remember the current value of `feeVnd` to see whether a later branch overwrites an earlier one. If the fee can be determined in a single step:

```java
long feeVnd = calculateShippingFeeVnd(payableVnd, express);
```

then related information is gathered in one place. For data assigned only once, `final` can express that the local variable is never reassigned:

```java
final long payableVnd = subtotalVnd - discountVnd;
final long feeVnd = calculateShippingFeeVnd(payableVnd, express);
```

`final` does not make objects immutable; for reference variables, it only prevents reassigning the reference. The main benefit here is reducing the need to track variables mutated across many steps.

When constructing a large object, multiple setup statements may be required. If ordering matters in that process, express it via grouped steps or a result type/constructor with a clear contract. Avoid letting partially valid data circulate outside the scope that needs it.

## 7. Order Side Effects According to True Meaning

In a method that writes data or calls external services, ordering is no longer just presentation. For example:

```java
void confirmOrder(Order order) {
    orderRepository.markConfirmed(order.getId());
    inventoryService.reserve(order);
    notificationService.sendOrderConfirmed(order);
}
```

Reading top to bottom, one might interpret that the order is marked confirmed **before** reserving inventory. If `reserve(...)` fails, stored data could already be in `CONFIRMED` status without reserved inventory. Whether that is a bug or a valid intermediate state depends on the business design.

Refactoring “to look cleaner” must never arbitrarily reorder those three calls or hide them under a name like `processOrder()`, because that can mask critical states. Clarify first:

1. Which completed steps define success?
2. If the second or third step fails, what side effects have prior steps already produced?
3. Are there transactions, compensation mechanisms, safe retries, or reconciliation protecting consistency?
4. Does the caller know if an operation completed partially or entered an indeterminate state?

An easy-to-follow flow should **make important ordering visible**, hiding only unnecessary minutiae. If a method executes multiple side effects across different contracts, a clearly named orchestration layer may help, though splitting layers alone does not fix failure consistency.

## 8. Organizing Branches When There Are Multiple Main Paths

Guard clauses usually fit clear rejection conditions. But if a method handles three equally valid request types, `switch` or dispatching by type can be better than a chain of nested conditionals:

```java
long calculateFeeVnd(DeliveryType type, long payableVnd) {
    switch (type) {
        case STANDARD:
            return payableVnd >= 500_000L ? 0L : 30_000L;
        case EXPRESS:
            return 50_000L;
        case PICKUP:
            return 0L;
        default:
            throw new IllegalArgumentException("Unsupported delivery type");
    }
}
```

With an enum `DeliveryType` containing `STANDARD`, `EXPRESS`, and `PICKUP`, every branch describes a valid business decision. This structure makes all options visible in one place. If each type grows many complex steps in the future, separate strategies can be considered—but only when real complexity actually arrives.

Do not force every condition into a long *ternary* expression or a map of functions if that makes the rules harder to see. **The shortest syntax is not necessarily the most readable flow.**

## 9. Safe Refactoring Process to Improve Readability Without Changing Behavior

When encountering a hard-to-follow method, proceed in a controlled sequence:

### Step 1: State the Current Contract

Identify valid inputs, return values, exceptions, and side effects. Note important cases such as `null`, comparison boundaries, service call ordering, and early-termination conditions. If the contract is unclear, investigate before restructuring the flow.

### Step 2: Read and Retell the Flow in Business Language

For example: “validate amounts, verify delivery area, calculate post-discount subtotal, select shipping fee, return quote.” If you cannot state a concise story because the method performs unrelated responsibilities, that is a signal to consider separating responsibilities.

### Step 3: Mark Exit Branches and Side Effects

Pay attention to `return`, `throw`, `break`, `continue`, data-write calls, and message dispatches. These are places where moving statements easily alters behavior. Be especially careful with expressions that have side effects or depend on evaluation order.

### Step 4: Improve in Small Changes

- Rename variables, methods, and constants to reflect purpose.
- Move input checks to clarify the flow **only when behavior is equivalent**.
- Flatten branches wrapping the main path when appropriate.
- Group computations with a shared goal and narrow local variable scope.
- Extract methods along clear business rules or responsibilities.
- Keep intentional side effects and critical failure cases in prominent locations.

You do not need to apply every technique to every method. Choose the changes that help readers understand accurately with fewer mental steps.

### Step 5: Verify Behavior After Changes

Run relevant test suites, add missing edge cases, and review callers. Compare not only `return` values but also **exception types, timing of state mutations, and dependency call counts** if required by the contract. For methods with side effects, mock-based tests can help check call order or counts at an appropriate level, though integration tests are still needed when correctness depends on external systems.

A readability refactor succeeds when **the flow is clearer while observable contracts remain preserved**. If you intentionally change business behavior, treat it as a separate behavioral change and test against the new requirements.

## 10. Common Misconceptions and Trade-offs

| Misconception | What to consider |
| --- | --- |
| “Every method should have only one `return`.” | Multiple guard clauses often clarify the main flow; too many exits after side effects are hard to follow |
| “Fewer lines in a function is always better.” | Logical density and semantic clarity matter more than raw line count |
| “Extracting more methods always increases readability.” | Too many tiny methods force readers to jump around constantly |
| “Moving all checks to the top is always good.” | Moving checks with side effects or state dependencies can alter behavior |
| “Naming something `process` or `handle` is enough.” | Generic names fail to tell readers what step actually happens |
| “Readable code is guaranteed to be correct.” | Clear structure helps spot bugs, but does not replace testing and understanding the contract |
| “Service calls can be reordered to look cleaner.” | Side-effect order is part of behavior and can corrupt state or transactions |

A long method can still be easy to understand if it represents a sequence best seen as a whole with clearly named steps. A short method can still be obscure if it hides key decisions behind vague function names. Evaluate by **ease of re-reading and accurate explanation**, not solely by a mechanical metric.

## 11. Execution Flow Review Checklist

When opening an unfamiliar method, answer:

1. Can I state the method's **main goal** in one sentence?
2. Can I quickly locate **rejection conditions** and the **success path**?
3. Can I list the steps in **business order** without opening too many helper methods?
4. Do conditional branches state clear reasons and keep nesting reasonable?
5. Are intermediate variables named, scoped, and short-lived enough to follow?
6. Are calculations, validations, and side effects clearly separated?
7. If a step fails mid-way, is it clear what the method has already modified?
8. Is the abstraction level consistent, and do extracted methods have names that explain intent?
9. Are there edge cases or execution orders that refactoring could accidentally alter?
10. Can a newcomer explain the method along **inputs → decisions → processing → result**?

Not every question needs to lead to an edit. The checklist helps spot places that force readers to guess and gives the team concrete topics to discuss.

## 12. Practice Exercise

A system only allows issuing an invoice for orders that are paid, not cancelled, and have a valid total amount. Consider this illustrative snippet:

```java
void issueInvoice(Order order) {
    if (order != null) {
        if (!order.isCancelled()) {
            if (order.isPaid()) {
                if (order.getTotalVnd() >= 0) {
                    invoiceRepository.save(Invoice.from(order));
                    notificationService.sendInvoice(order.getCustomerId());
                }
            }
        }
    }
}
```

Complete the following tasks:

1. Rewrite the method's purpose in one business sentence, including the eligibility conditions for issuing an invoice.
2. Convert the rejection checks into guard clauses if appropriate, then re-read to see if the invoice creation call becomes easier to spot.
3. Evaluate whether to extract a `validateInvoiceEligibility(order)` method. What would its name and contract need to state clearly?
4. Preserve the existing behaviors during refactoring: **invalid orders are ignored**, and the invoice is saved **before** sending the notification. If you want to change how invalid input is handled, record that as a separate requirement.
5. Analyze the case where `invoiceRepository.save(...)` succeeds but `notificationService.sendInvoice(...)` fails. Is reordering the code enough to keep the system consistent? What contracts or recovery mechanisms still need clarification?
6. Sketch tests for these cases: `order == null`, cancelled order, unpaid order, negative total amount, and valid order. Check **call counts for saving the invoice / sending the notification** alongside the condition outcomes.

**Extension question:** If a future requirement allows draft invoices for unpaid orders, how would you structure the flow so both “official invoice” and “draft invoice” paths remain clear without excessive nesting?

## Key Takeaways

Organizing a method around an easy-to-follow execution flow means letting **code structure tell the business story**: check preconditions, execute required steps, handle special cases, and produce results. Use guard clauses, clear names, narrowly scoped variables, and helper methods with well-defined responsibilities whenever they genuinely aid the reader. Above all, preserve **side-effect ordering, exceptions, and boundary cases** when refactoring. A clear execution flow helps the next person understand, test, and change code with less guesswork.
