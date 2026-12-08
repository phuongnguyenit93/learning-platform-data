# Temporary Variables or Fields Extending State Unnecessarily

A method needs to calculate an order subtotal and shipping fee. Instead of keeping intermediate results in local variables, a developer places them into **object fields** so other small methods can read and modify them together. The code may run properly on the first call, yet from that moment on, the object always carries values that only have meaning **during calculation**. When another request interleaves or an exception occurs midway, the fields can reflect data from the previous request, an incomplete state, or mixed requests.

In the **Code Smells** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, this topic helps recognize symptoms that make source code unreliable, hard to understand, and hard to change. A **code smell** is not a bug proven merely by looking at a field name. It is a signal that the design may be placing data in a **longer lifetime than necessary**, increasing the number of states readers and the program must manage.

Core principle:

> Data needed only for a single computation should live within the scope of that computation. Store a value in an object field only when it is genuinely part of meaningful state across calls.

## 1. Distinguishing Local Variables, Temporary Fields, and Real State

In Java, a **local variable** is declared inside a method or block. A **field** is a class member and lives for the object's lifecycle or, for a **static field**, for the lifetime of the class in the relevant class loader.

| Data Form | Example | Typical Lifetime | Usually Reasonable When |
| --- | --- | --- | --- |
| Local variable | **long subtotalVnd** in **calculate()** | Within a single method execution | Intermediate value serving only that calculation pass |
| Parameter | **boolean vip** | During the call, per parameter contract | Input supplied by the caller |
| Suspicious temporary field | **this.currentSubtotal** assigned only when **quote()** runs | As long as the object, even though meaning exists only inside **quote()** | Usually should become a local or short-lived calculation object |
| Valid state field | **accountBalanceVnd** of a balance entity | Across multiple controlled operations | Value represents long-lived business state |
| Configuration field | **final PricingPolicy policy** | Across many calls | Shared dependency/configuration supplied at object creation |
| Managed cache | Lookup table of computed results | Across many calls | Backed by measurable reason, cache key, and clear invalidation rules |

**Not every "temporary" variable is bad.** Clearly named local variables like **subtotalVnd**, **discountVnd**, or **isEligible** usually make code easier to read. The smell appears when **short-lived data is promoted to long-lived storage**, creating temporal relationships readers cannot see from the method signature.

### 1.1. How to Spot Temporary Fields

A field warrants inspection when it exhibits one or more signs:

- Assigned and read only within a single **computation pass** or a group of methods always called in sequence.
- Does not represent state the business needs to preserve **between two calls**.
- Must be reset to **null**, **0**, **false**, or manually cleared before or after each pass.
- Valid only during one processing phase; during the rest of the object's lifecycle that field is meaningless.
- A helper method works properly only after another method has assigned the field.
- The current call's result can depend on leftover data from a previous call.
- Calls on the same object are unsafe if executed concurrently.

These signs are **prompts for investigation**, not automatic rules demanding deletion of every field. A cache, a state machine with a clear lifecycle, or an object builder assembled step by step may legitimately need mutable fields.

## 2. Why Extending State Lifetime Complicates Code

### 2.1. Increasing Conditions to Keep in Mind

If a method uses only three local variables, readers can track them within that method's scope. Once they become three fields, readers must ask:

1. Which methods can modify each field?
2. Which call does the current value belong to?
3. Which fields have been assigned, and which still hold stale values?
4. Does any method read them before initialization?
5. Is this object shared across threads?
6. After an exception, is the state still valid?

Every question adds **cognitive load**. A longer lifetime also creates more **state transition paths** to verify.

### 2.2. Dependency on Call Order (*Temporal Coupling*)

Example:

~~~java
public final class ReportDraft {
    private String title;
    private String content;

    public void prepareTitle(String rawTitle) {
        title = rawTitle.trim();
    }

    public void prepareContent(String rawContent) {
        content = rawContent.trim();
    }

    public String render() {
        return title + "\n" + content;
    }
}
~~~

If **render()** is called before both preparation steps, the output can contain literal **null**. If the object is reused for the next report while updating only one field, the new report can contain content from the previous report.

The API requires an **implicit sequence** that types and signatures do not fully express. If a draft genuinely has a multi-step lifecycle, it needs explicit state modeling, validation, and clear contracts. If the goal is merely one-shot formatting, keeping **title** and **content** in fields may be unnecessary.

### 2.3. Stale State and Partial Updates

Suppose a processing pass goes through these steps:

~~~text
Set subtotal for request A
       |
       v
Calculate shippingFee for A
       |
       v
Build result A
~~~

If step two throws an exception, **subtotal** may already have changed while **shippingFee** remains from the previous call. The object then holds a combination representing no complete quote at all.

Even if callers do not access these fields directly, a new method added in the future may accidentally rely on the half-updated state. Debugging becomes difficult because **error paths and leftover state** do not appear in return values.

### 2.4. Risks with Concurrent Calls and Reentrancy

A service reused across multiple requests may execute multiple methods on **the same instance**. If intermediate results live in fields, calls can overwrite each other.

Multithreading is not the only hazard. A method may invoke a callback; that callback calls back into the same object before the earlier pass completes. That is **reentrancy** and can trigger similar bugs when fields hold temporary values.

Using **volatile**, **synchronized**, or **ThreadLocal** alters access properties, yet does not answer the fundamental question: **does that value truly need to be stored in the object?**

## 3. Java Example: Quoting with Intermediate Fields

Suppose a store has an illustrative policy:

- Line item unit prices and quantities must be valid; totals are integer VND.
- VIP customers get free shipping when subtotal is **300,000 VND** or more.
- All customers get free shipping when subtotal is **500,000 VND** or more.
- Remaining orders pay a **30,000 VND** shipping fee.
- The example only computes a quote; it performs no DB queries, payments, or discounts.

### 3.1. Version with the Code Smell

~~~java
import java.util.List;
import java.util.Objects;

public final class StatefulShippingCalculator {
    public record Line(long unitPriceVnd, int quantity) {
        public Line {
            if (unitPriceVnd < 0 || quantity <= 0) {
                throw new IllegalArgumentException("Invalid line");
            }
            Math.multiplyExact(unitPriceVnd, quantity);
        }

        public long amountVnd() {
            return Math.multiplyExact(unitPriceVnd, quantity);
        }
    }

    private long subtotalVnd;
    private long shippingFeeVnd;
    private boolean vip;

    public long quote(List<Line> lines, boolean isVip) {
        Objects.requireNonNull(lines, "lines");
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Empty cart");
        }

        this.vip = isVip;
        this.subtotalVnd = 0L;
        for (Line line : lines) {
            this.subtotalVnd = Math.addExact(
                    this.subtotalVnd, line.amountVnd());
        }

        this.shippingFeeVnd =
                (this.vip && this.subtotalVnd >= 300_000L)
                || this.subtotalVnd >= 500_000L
                        ? 0L : 30_000L;

        return Math.addExact(
                this.subtotalVnd, this.shippingFeeVnd);
    }
}
~~~

Sequentially, when one pass completes normally and nobody mutates input data, the result may be right. Yet the three fields **subtotalVnd**, **shippingFeeVnd**, and **vip** belong only to **a single quote call**. They persist after the method finishes, even though "a quote currently stored inside the calculator" is not part of the contract.

### 3.2. An Execution Schedule That Can Produce Wrong Results

Suppose the same **StatefulShippingCalculator** is used by two requests:

| Time | Request A: VIP, subtotal 400,000 VND | Request B: Regular, subtotal 200,000 VND |
| --- | --- | --- |
| T1 | Sets **vip = true** and **subtotalVnd = 400,000** | Not started |
| T2 | Pauses before computing fee | Sets **vip = false**, resets subtotal and computes **200,000** |
| T3 | Resumes, reads **vip = false** and **subtotalVnd = 200,000**, computes fee **30,000** | May continue computing |
| T4 | Returns total from overwritten fields, possibly **230,000** | B's result depends on scheduling |

Per contract, A's right answer must be **400,000 VND**, because VIP gets free shipping from 300,000 VND. The schedule illustrates how an error can arise **not from the business formula**, but from intermediate data shared across calls.

This is **one possible execution schedule**, not a claim that every multithreaded run produces 230,000. In Java, unsynchronized concurrent access to mutable fields also creates a **data race**; memory visibility and interleaving issues make reasoning even harder.

### 3.3. Why Resetting Fields at Method Start Is Not Enough

The version above already resets **subtotalVnd = 0** each time and updates **vip** from input. Yet:

- Two calls can still interleave and overwrite each other.
- **shippingFeeVnd** can remain from a previous call if a new pass fails midway.
- Adding a helper method later that reads fields can expose half-finished state.
- Reviewers must verify all paths reset all fields, even as rules expand.

**Resetting temporary state** only reduces some sequential bugs; it does not eliminate the root cause of **wrong lifetime and wrong sharing**.

## 4. Refactor: Move Data Into the Scope of One Computation

The simplest approach is usually **Replace Temporary Field with Local Variable**: replace fields lacking a long-term role with local variables or values passed between methods.

### 4.1. Version Without Storing Temporary State in the Object

File **ShippingQuoteCalculator.java**, using JDK 17 or newer:

~~~java
import java.util.List;

public final class ShippingQuoteCalculator {
    private static final long VIP_FREE_FROM_VND = 300_000L;
    private static final long REGULAR_FREE_FROM_VND = 500_000L;
    private static final long STANDARD_FEE_VND = 30_000L;

    private ShippingQuoteCalculator() {}

    public record Line(long unitPriceVnd, int quantity) {
        public Line {
            if (unitPriceVnd < 0 || quantity <= 0) {
                throw new IllegalArgumentException("Invalid line");
            }
            Math.multiplyExact(unitPriceVnd, quantity);
        }

        public long amountVnd() {
            return Math.multiplyExact(unitPriceVnd, quantity);
        }
    }

    public record Quote(
            long subtotalVnd,
            long shippingFeeVnd,
            long totalVnd) {}

    public static Quote calculate(List<Line> input, boolean vip) {
        List<Line> lines = List.copyOf(input);
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Empty cart");
        }

        long subtotalVnd = 0L;
        for (Line line : lines) {
            subtotalVnd = Math.addExact(
                    subtotalVnd, line.amountVnd());
        }

        boolean getsFreeShipping =
                (vip && subtotalVnd >= VIP_FREE_FROM_VND)
                || subtotalVnd >= REGULAR_FREE_FROM_VND;

        long shippingFeeVnd =
                getsFreeShipping ? 0L : STANDARD_FEE_VND;
        long totalVnd =
                Math.addExact(subtotalVnd, shippingFeeVnd);

        return new Quote(
                subtotalVnd, shippingFeeVnd, totalVnd);
    }
}
~~~

Key changes:

1. **subtotalVnd**, **getsFreeShipping**, **shippingFeeVnd**, and **totalVnd** exist only within one execution pass.
2. **vip** is a parameter and needs no field storage.
3. The function returns a **Quote** whose field names clearly express the result. Callers do not inspect internal calculator state.
4. Thresholds and fee constants are immutable **static final**, not per-request data.
5. **List.copyOf** creates a structural snapshot of the element list; **Line** elements are records holding only primitives, so they cannot mutate during calculation. This assumes input is not mutated concurrently while copying.
6. **Math.addExact** and **Math.multiplyExact** report overflow instead of silently producing wrong numbers.

**Example limitations:** the policy relies solely on item subtotal and VIP flag. There are no taxes, discounts, weight, transactions, or changing data from external systems. Returning a new record **does not automatically guard** against DB race conditions or payment workflow side effects.

### 4.2. Usage Example and Output

~~~java
import java.util.List;

public final class ShippingExample {
    public static void main(String[] args) {
        var cart = List.of(
                new ShippingQuoteCalculator.Line(200_000L, 2));

        var vipQuote = ShippingQuoteCalculator.calculate(cart, true);
        var regularQuote =
                ShippingQuoteCalculator.calculate(cart, false);

        System.out.println(vipQuote.totalVnd());
        System.out.println(regularQuote.totalVnd());
    }
}
~~~

Expected output:

~~~text
400000
430000
~~~

Both calls use the same **contractually immutable** input list yet share no intermediate variables. The VIP call leaves no state behind to affect the regular call.

### 4.3. Brevity Is Not the Goal

The new version may be longer due to adding **Quote**, variable names, and validation. The benefit is not fewer lines, but **fewer object-lifetime global states**, less dependency on call order, and independent testability of rules.

There is no need to create a new class for every intermediate variable. Clearly named local variables are a good choice when they reflect steps of one computation.

## 5. When Splitting Methods, Do Not Accidentally Turn Locals Into Fields

A common reason temporary data gets promoted to fields is wanting to split a long method:

~~~java
public final class InvoiceRenderer {
    private StringBuilder buffer;
    private String title;

    public String render(String rawTitle, String body) {
        buffer = new StringBuilder();
        title = rawTitle.trim();
        appendHeader();
        appendBody(body);
        return buffer.toString();
    }

    private void appendHeader() {
        buffer.append("# ").append(title).append('\n');
    }

    private void appendBody(String body) {
        buffer.append(body);
    }
}
~~~

Both helpers **appendHeader()** and **appendBody()** are short, yet read/write **buffer** and **title** without showing that in their signatures. Someone reading only a helper cannot tell which step must precede it. If the renderer is shared across requests, two render passes can mix contents.

### 5.1. Keep Data Relationships Explicit Through Parameters

~~~java
public final class InvoiceRenderer {
    public String render(String rawTitle, String body) {
        String title = rawTitle.trim();
        StringBuilder buffer = new StringBuilder();

        appendHeader(buffer, title);
        appendBody(buffer, body);
        return buffer.toString();
    }

    private void appendHeader(
            StringBuilder buffer, String title) {
        buffer.append("# ").append(title).append('\n');
    }

    private void appendBody(
            StringBuilder buffer, String body) {
        buffer.append(body);
    }
}
~~~

The new version **still uses a mutable StringBuilder**, yet its ownership stays inside **one render pass**. Helpers explicitly receive the object they modify instead of secretly relying on renderer fields.

What matters is not eliminating every mutable value. Here, **StringBuilder is local data** useful for building strings. It is neither stored in a field nor published externally before completion.

**Example assumptions:** rawTitle and body are non-null, data is text in an illustrative format, with no output-escaping policy or size limits yet. If output renders as HTML or Markdown for end users, consider display context and untrusted input.

### 5.2. When Should a Helper Take Parameters and Return a Value?

A **pure** helper can simply accept needed inputs and return a value:

~~~java
private static long shippingFeeVnd(
        long subtotalVnd, boolean vip) {
    if (vip && subtotalVnd >= 300_000L) {
        return 0L;
    }
    return subtotalVnd >= 500_000L ? 0L : 30_000L;
}
~~~

This method states all dependencies in two parameters. It can be tested independently if it is genuinely a business rule worth separating.

If a helper needs too many parameters because a calculation genuinely has many cohesive inputs, consider **a clearly named data object** rather than turning parameters into service fields. However, avoid creating a giant "context object" holding unrelated data just to lower parameter counts.

## 6. Local Variables Should Also Have Tight-Enough Scope

Not only object fields — **local variables declared too early** can also force readers to track a value longer than necessary:

~~~java
public void sendSummary(Order order) {
    String customerLabel = order.customerName().trim();

    validateOrder(order);
    reserveInventory(order);
    recordOrder(order);

    sendConfirmation(customerLabel);
}
~~~

If **customerLabel** is only needed at the final step, declaring it closer to its use can clarify purpose:

~~~java
public void sendSummary(Order order) {
    validateOrder(order);
    reserveInventory(order);
    recordOrder(order);

    String customerLabel = order.customerName().trim();
    sendConfirmation(customerLabel);
}
~~~

However, the two snippets are **not automatically behaviorally equivalent**. If **validateOrder**, **reserveInventory**, or **recordOrder** can modify customer name, or if **customerName()** has side effects, moving the declaration changes the value or error timing.

Therefore, when narrowing variable scope:

- Check whether the value must be captured **before** a state-mutating operation.
- Check exception-throwing order and important side effects.
- Place the variable **near its use yet at the right business moment**.
- Do not alter execution order solely to satisfy a formatting rule.

A narrow **if**, **for**, or **try** block is often a good place to declare temporary values. Still, a shorter lexical scope **does not guarantee** the JVM collects the object right upon exiting the block; collection timing depends on reachability and JVM mechanics. The surer benefit is **reducing the developer's reasoning scope**.

### 6.1. Do Not Confuse "Intermediate Variables" with "Excess State"

~~~java
long subtotalVnd = calculateSubtotal(lines);
long discountVnd = calculateDiscount(subtotalVnd, member);
long payableVnd = Math.subtractExact(subtotalVnd, discountVnd);
~~~

Three local variables clarify **business steps** and can be easier to read than a deeply nested call expression. There is no reason to eliminate them just because they are "temporary variables".

The smell to fix is **data living too long, unclear ownership, or temporal coupling**, not every calculation with intermediate steps.

## 7. When Are Fields Genuinely Meaningful?

Do not read this lesson as "the fewer fields a Java class has, the better." Object-oriented design needs fields to store **identity, configuration, relationships, and business state with a lifecycle**.

### 7.1. Business State Persisting Across Calls

~~~java
public final class Reservation {
    public enum Status {
        PENDING, CONFIRMED, CANCELLED
    }

    private final String reservationId;
    private Status status = Status.PENDING;

    public Reservation(String reservationId) {
        if (reservationId == null || reservationId.isBlank()) {
            throw new IllegalArgumentException("Invalid reservation ID");
        }
        this.reservationId = reservationId;
    }

    public void confirm() {
        if (status != Status.PENDING) {
            throw new IllegalStateException(
                    "Only pending reservations can be confirmed");
        }
        status = Status.CONFIRMED;
    }

    public Status status() {
        return status;
    }
}
~~~

In this example, **status** is a meaningful part of reservation state across business steps. It is not intermediate scratch data useful only while one calculation method runs. **reservationId** is likewise a long-lived attribute of the object.

This example illustrates an in-memory model only and does not automatically ensure safety across concurrent threads or database persistence. Real systems must guard concurrent state transitions and synchronize with the persistence store appropriately.

### 7.2. Shared Configuration and Dependencies

~~~java
public final class PricingService {
    private final PricingPolicy policy;
    private final PriceRepository repository;

    public PricingService(
            PricingPolicy policy, PriceRepository repository) {
        this.policy = policy;
        this.repository = repository;
    }
}
~~~

**PricingPolicy** and **PriceRepository** are illustrative dependency types. **final** fields holding dependencies used across many calls are not "temporary fields". Even so, verify whether the referenced dependencies themselves are safe to share; **final** fixes the reference, **not** automatically making the referenced object immutable or thread-safe.

### 7.3. Builders or Sessions with Clear Lifecycles

A builder may hold user-supplied values across several **with...** calls and then use **build()** to create the final object. This can be intentional if:

- The builder is newly created for **one build**, not shared indiscriminately.
- Every builder state follows understandable rules.
- **build()** validates all required fields and produces a valid result.
- Documentation states clearly whether the builder is reusable or thread-safe.

By contrast, a singleton service acting simultaneously as a builder for multiple requests and storing fields like **currentCustomer** is usually a dangerous sign.

### 7.4. Distinguishing via Lifecycle Questions

| Question | Sign of a Legitimate Field | Sign of a Temporary Field |
| --- | --- | --- |
| Does the value have meaning after the method ends? | Yes, e.g. reservation status | No, only served summing one pass |
| Does the next call intentionally need the previous result? | Yes, per contract | No, every call must be independent |
| Who is allowed to modify the value? | Controlled state-transition methods | Various helpers writing in arbitrary order |
| Must it reset before each pass? | No, or resetting itself is contracted domain behavior | Yes, solely to prevent stale-data pollution |
| Does it make sense on a shared instance? | Designed and synchronized appropriately | Risk of mixing state across requests |

## 8. Derived State and Caches: Two Easily Confused Cases

### 8.1. Storing Both Source Data and a Recomputed Total

~~~java
public final class MutableCart {
    private final List<Line> lines = new ArrayList<>();
    private long totalVnd;

    public void add(Line line) {
        lines.add(line);
        totalVnd = Math.addExact(totalVnd, line.amountVnd());
    }
}
~~~

**Line** is an illustrative type with **amountVnd()**. This structure tries to keep **totalVnd** synchronized with **lines**. If updating the list succeeds yet **Math.addExact** throws on overflow, the list changed while the total did not update. If a future remove/edit method forgets to update the total, the two data sources contradict each other.

Two options:

1. **Compute the total from source data when needed** if element count is small and cost is acceptable.
2. **Maintain a controlled derived total** if performance or domain rules justify it, with safe update order, invariants, and failure-path tests.

Example computing from source data:

~~~java
public long totalVnd(List<Line> lines) {
    long total = 0L;
    for (Line line : lines) {
        total = Math.addExact(total, line.amountVnd());
    }
    return total;
}
~~~

Avoiding long-lived derived totals reduces the need to **keep two representations of one truth synchronized**. However, do not apply recomputation unconditionally if data is huge and summing is expensive; measure real cost.

### 8.2. Caches Can Be a Valid Exception

Caching across calls can make sense when data is reused and computation cost is high. Yet answer:

- Does the **cache key** include all facts determining the result?
- When source data changes, when is the cache **invalidated**?
- Does the cache bound entry count, memory, or time-to-live?
- Can data leak across customers, tenants, or access permissions?
- When multiple threads read/write simultaneously, is there proper concurrency control?
- If the cache fails or expires, what is the fallback behavior?

A **cache with a clear policy** is designed state. A **lastResult** field added solely to avoid passing a return value from one method to another is usually just a **temporary field with an overextended lifetime**.

### 8.3. Lazy Initialization Needs Its Own Contract

A field computed only on first use can be reasonable if the result is stable and shared across calls. Yet lazy initialization must still address:

- If initialization fails, does it retry or remember the error?
- Can two threads initializing concurrently create two instances?
- Is the result object mutable and safely shared?
- When underlying data changes, does the cached value turn stale?

Do not label every lazily assigned field a code smell. The key difference is **whether the value has a long-lived contractual role**.

## 9. "Quick Fixes" That Miss the Root Cause

### 9.1. Resetting Fields at the End or Inside `finally`

~~~java
try {
    calculateUsingFields();
} finally {
    currentOrder = null;
    subtotalVnd = 0L;
}
~~~

**calculateUsingFields** and **currentOrder** are illustrative components. **finally** can clean up some state after errors, yet while **calculateUsingFields()** runs, another thread can still read or write those temporary fields. Moreover, a reentrant callback on the same object can overlap two passes before reset runs.

**finally** is the right tool for releasing resources or reverting temporary state **that genuinely had to be set**, not an excuse to keep fields that could have been local variables.

### 9.2. Marking the Method `synchronized`

~~~java
public synchronized Quote calculate(Order order) {
    // Still stores one request's data inside fields.
    // ...
}
~~~

Synchronization can stop two threads from running **this method concurrently on one instance**, provided all related accesses follow the same lock. Yet it:

- Forces requests to wait on each other and reduces concurrency.
- Does not protect **other methods** reading/writing those fields without matching synchronization.
- Does not clear leftover state after a failed pass.
- Does not turn a field meaningful only during one calculation into legitimate domain state.

If intermediate data can stay local, **not sharing it in the first place** is usually simpler than using locks to coordinate unnecessary sharing.

### 9.3. Making Fields `volatile`

**volatile** provides certain visibility and memory-ordering guarantees for a single variable. It **does not turn a multi-step sequence** like "set subtotal, compute shipping, return total" into an atomic transaction. Two requests can still overwrite one another across multiple fields.

Do not fix a shared-state code smell by slapping **volatile** on every field and assuming thread safety.

### 9.4. Using `ThreadLocal` for Request Data

**ThreadLocal** provides thread-bound storage. It has uses in certain thread-context mechanisms, yet should not be the default when data can simply be passed as parameters:

- Thread pools **reuse threads**, so stale values can persist if not removed properly.
- Asynchronous flows can hop across **different threads**; context does not propagate automatically in every model.
- Context leaks can mix data or cause security issues.
- Code hides its data dependencies because they do not appear in signatures.

When thread-scoped context is needed, clarify ownership, scope, cleanup in `finally`, and propagation across tasks; do not treat ThreadLocal as a drop-in replacement for local variables.

## 10. When a Calculation Is Too Complex for One Method

Some algorithms require many steps and intermediate values, where passing ten parameters across many helpers becomes noisy. Two solutions still avoid long-lived fields on a service.

### 10.1. Use Immutable Intermediate Result Objects

~~~java
public record Totals(
        long subtotalVnd,
        long discountVnd,
        long shippingFeeVnd) {

    public long payableVnd() {
        long afterDiscount =
                Math.subtractExact(subtotalVnd, discountVnd);
        return Math.addExact(afterDiscount, shippingFeeVnd);
    }
}
~~~

One step can produce **Totals** and pass it to the next step. Related data belonging to one concept is grouped, yet **does not sit in fields of a service shared across requests**.

Creating a record does not guarantee every field combination is valid; if **discountVnd** cannot exceed subtotal, add validation in the constructor or factory per contract.

### 10.2. Create a Single-Use Calculation Object (*Method Object*)

If an algorithm genuinely needs substantial intermediate state to coordinate steps, encapsulate it inside a short-lived object **created fresh for each calculation pass**:

~~~java
public final class QuoteUseCase {
    public Quote execute(QuoteRequest request) {
        QuoteCalculation calculation =
                new QuoteCalculation(request);
        return calculation.run();
    }
}
~~~

This is **design-level Java pseudocode**: **Quote**, **QuoteRequest**, and **QuoteCalculation** are undeclared types here. The key point is that each pass constructs its own **QuoteCalculation**, and never stores that object in a service field.

A method object still has mutable fields, so it is **not pure** and not automatically thread-safe by itself. Its benefit is **narrowing state lifetime and ownership**. This solution should be a reasoned exception when standard locals/helpers cannot express the algorithm clearly.

## 11. Testing Behavior After Refactoring

Moving fields to locals looks simple, yet still requires checking the **existing contract**: boundary values, exceptions, side-effect order, and invalid inputs.

### 11.1. JUnit 5 Tests with Explicit Inputs

Here is a test example for **ShippingQuoteCalculator** from section 4. JUnit Jupiter and JUnit Jupiter Params are external test dependencies beyond the JDK:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ShippingQuoteCalculatorTest {
    @ParameterizedTest
    @CsvSource({
        "true, 299999, 30000, 329999",
        "true, 300000, 0, 300000",
        "false, 499999, 30000, 529999",
        "false, 500000, 0, 500000"
    })
    void respectsFreeShippingThresholds(
            boolean vip, long subtotalVnd,
            long expectedShippingVnd, long expectedTotalVnd) {
        var line = new ShippingQuoteCalculator.Line(
                subtotalVnd, 1);
        var quote = ShippingQuoteCalculator.calculate(
                List.of(line), vip);

        assertEquals(subtotalVnd, quote.subtotalVnd());
        assertEquals(
                expectedShippingVnd, quote.shippingFeeVnd());
        assertEquals(expectedTotalVnd, quote.totalVnd());
    }

    @Test
    void twoCallsWithDifferentCustomersRemainIndependent() {
        var cart = List.of(
                new ShippingQuoteCalculator.Line(200_000L, 2));

        var vip = ShippingQuoteCalculator.calculate(cart, true);
        var regular = ShippingQuoteCalculator.calculate(cart, false);

        assertEquals(400_000L, vip.totalVnd());
        assertEquals(430_000L, regular.totalVnd());
        assertEquals(400_000L, vip.totalVnd());
    }

    @Test
    void rejectsInvalidLines() {
        assertThrows(IllegalArgumentException.class,
                () -> new ShippingQuoteCalculator.Line(100L, 0));
        assertThrows(IllegalArgumentException.class,
                () -> ShippingQuoteCalculator.calculate(
                        List.of(), false));
    }

    @Test
    void detectsOverflowWhenAddingLines() {
        var lines = List.of(
                new ShippingQuoteCalculator.Line(
                        Long.MAX_VALUE, 1),
                new ShippingQuoteCalculator.Line(1L, 1));

        assertThrows(ArithmeticException.class,
                () -> ShippingQuoteCalculator.calculate(lines, false));
    }
}
~~~

Boundary cases derive from policy: VIP **300,000** is free, regular **500,000** is free. Tests also verify two consecutive calls do not alter earlier returned results.

**Limits of the evidence:** a passing sequential test does not prove all shared-instance code is concurrency-safe. The new version is designed with local intermediate variables and **immutable Line records**, so non-sharing of calculation state can be reasoned directly from code structure. If caches, I/O, or other mutable objects are added, re-verify.

### 11.2. Concurrency Testing When Real Risk Exists

For a service actually called by multiple threads, add tests or coordinated interleavings at sensitive shared spots. For example:

- Two requests sharing one instance with different VIP flags and subtotals.
- One request throwing midway while another begins right after.
- A callback invoking the service again before the earlier call finishes.
- Multiple requests sharing connections, caches, or collections.

**CountDownLatch**, **CyclicBarrier**, or suitable test harnesses can drive critical interleavings. However, concurrency tests cannot exhaustively enumerate every interleaving. **Designs that eliminate unnecessary sharing** usually offer stronger evidence than merely running many random test loops.

### 11.3. Guarding Against Behavior Changes During Refactoring

Moving fields to locals sometimes exposes an **implicit dependency the system was relying on**. Before editing, check:

1. Does any API read **lastComputedTotal** after calculation?
2. Do callbacks or hooks inspect internal state while the method runs?
3. Does any method contractually require data from the previous call?
4. Do any I/O operations or error checks change order?
5. Are any mutable objects shared through parameters or return values?

If **lastComputedTotal** is genuinely a public feature, design a clear contract for it: which request it belongs to, how long it lives, and whether concurrent updates are possible. Do not delete a field and label the change "pure refactoring" if it can break callers.

## 12. Practical Workflow When Encountering Temporary Fields

A controlled approach:

1. **Record the current contract:** inputs, outputs, errors, side effects, and cross-call relationships.
2. **Locate field reads and writes:** which methods use the field, and is it read outside one calculation pass?
3. **Determine the right lifetime:** one expression, one method, one request, or the entity's entire lifecycle?
4. **Spot temporal assumptions:** must helpers run after a setup step, or reset at start/end?
5. **Prefer locals first:** if data only makes sense within one call, move it to locals and pass via parameters/return values.
6. **Extract clearly named rules:** do not turn a service into a set of helpers relying on hidden fields.
7. **Consider short-lived objects when needed:** construct per pass, make ownership clear, and avoid sharing carelessly.
8. **Audit derived state:** must it persist, or should it be computed from source data?
9. **Run relevant tests:** normal, boundary, error, multi-call, and concurrent cases if instances are shared.
10. **Review outcome:** did fewer fields clarify API usage and reduce invalid state paths?

**Success criterion** is not "how many fields were deleted", but that every value lives **in its rightful owner**, dependencies are explicit, and passes cannot accidentally interfere with one another.

## 13. Signals for Reviewers and Tools Together

### 13.1. Code Review Checklist

| Question | Signal to Re-Examine |
| --- | --- |
| Is the field re-initialized at the start of every request? | May simply be a local variable promoted to class level |
| Must the field be nulled out after each use? | Value lifetime may be shorter than object lifetime |
| Do parameterless helpers read multiple mutable fields? | Hidden dependencies and temporal coupling |
| Does a service have fields named currentX/lastX with no history contract? | May retain previous request's data |
| Does a field hold a value fully computable from other fields? | Check invariants and update mechanisms |
| Is the instance shared across requests/threads? | Request-scoped state in fields risks data races |
| Must constructors or methods be called in an undocumented order? | API may be under-representing state |
| Are there manual resets, cleanups, or "initialized" flags? | Likely holding state too long |

### 13.2. How Far Static Analysis Can Help

A tool can flag **fields written in one method and read in only a few spots**, unused variables, classes with too many mutable fields, or unsynchronized access patterns. Yet not every tool can accurately infer **business lifecycles**.

For example, a **reservationStatus** field may change rarely yet still be real state; a **currentInvoice** field assigned on every request may still be a temporary field even if read across many helpers.

Therefore, code smell warnings are **review inputs**, not automated refactoring commands. Accurate assessment requires combining **usage analysis**, **API contracts**, **object-scope deployment**, and **testing**.

## 14. Common Misconceptions

**"All temporary variables are bad."** Local variables naming a business step usually improve readability. The problem is **unnecessary lifetime**, especially when request data is stored in fields.

**"Resetting fields each time makes it safe."** Resetting does not stop interleaved calls, does not protect state after exceptions, and does not clarify hidden dependencies among helpers.

**"Adding synchronized fixes the design."** Locking may guard some access paths, yet still leaves unnecessary shared state as something to manage.

**"Marking final makes an object immutable."** A final field can point to a mutable **List**, **Map**, or object. Final does not copy or freeze the referenced object's state.

**"Using ThreadLocal is standard for all request data."** ThreadLocal binds to threads, not automatically to full async requests; it needs cleanup and propagation. Passing data explicitly as parameters is usually simpler.

**"A class with no mutable fields is automatically thread-safe."** You must still consider static state, shared dependencies, input/output objects, and external side effects.

**"Caches are temporary fields so delete them."** A cache with a clear contract, bounds, and invalidation can be a valid optimization; evaluate against real risk and cost.

**"Splitting into many parameterless helpers makes code cleaner."** If helpers rely on fields assigned in an earlier step, short methods can still hide temporal coupling.

**"Testing the happy path after refactoring is enough."** Boundary, error, repeated-call, and concurrent cases are needed to catch unwanted reliance on old state.

## 15. Practice Exercise

An application generating order notification emails uses the following service:

~~~java
public final class OrderEmailComposer {
    private StringBuilder body;
    private String customerName;
    private long totalVnd;

    public String compose(Order order) {
        body = new StringBuilder();
        customerName = order.customerName();
        totalVnd = order.totalVnd();

        appendGreeting();
        appendTotal();
        return body.toString();
    }

    private void appendGreeting() {
        body.append("Hello, ").append(customerName).append('\n');
    }

    private void appendTotal() {
        body.append("Total: ").append(totalVnd).append(" VND");
    }
}
~~~

Assume **Order** has stable accessor methods and **OrderEmailComposer** can be shared across multiple requests.

### Questions

1. Which three fields only have meaning within a single **compose** call?
2. If two requests call **compose** on the same instance, which values can get mixed?
3. If **order.customerName()** throws an exception after **body** was reset, is the composer's state still consistent?
4. Why are adding **synchronized** or resetting fields in **finally** not the simplest solution?
5. Rewrite using local variables and parameter-taking helpers.
6. Name at least three test cases covering returned text, repeated calls, and invalid inputs per contract.
7. If an email template cache is needed later, what cache would be valid state and what rules would it need?

### One Reference Refactoring

~~~java
public final class OrderEmailComposer {
    public String compose(Order order) {
        String name = order.customerName();
        long totalVnd = order.totalVnd();
        StringBuilder body = new StringBuilder();

        appendGreeting(body, name);
        appendTotal(body, totalVnd);
        return body.toString();
    }

    private static void appendGreeting(
            StringBuilder body, String customerName) {
        body.append("Hello, ")
                .append(customerName)
                .append('\n');
    }

    private static void appendTotal(
            StringBuilder body, long totalVnd) {
        body.append("Total: ")
                .append(totalVnd)
                .append(" VND");
    }
}
~~~

**Comparison notes:** **body**, **customerName**, and **totalVnd** all belong to a single email-composition pass and do not need to live inside the composer. The refactored version keeps a mutable **StringBuilder**, yet only within the current call. If the service is used across threads, local variables stay isolated per call so the composer itself cannot mix them. However, the example **does not check for null** order/name or HTML security requirements; those contracts must be defined separately. If templates are cached, distinguish shared immutable template content from per-request customer data and establish clear cache-update rules.

## 16. Takeaways

- A **temporary field** is a field meaningful only during a brief phase yet living for the object's lifetime; it can cause **stale state, temporal coupling, partial updates, and concurrency bugs**.
- **Local variables** are not a code smell by themselves. Keep scope small, use clear names, and pass results via parameters or return values when appropriate.
- Fixes like **reset, synchronized, volatile, and ThreadLocal** address specific issues yet do not eliminate unnecessary state sharing by themselves.
- **Business state with a clear lifecycle, dependencies, builders, or controlled caches** are cases where fields can be appropriate.
- Good refactoring preserves contracts, tests boundaries and errors, and makes **who owns a value, how long it lives, and when it can change** easy to understand.
