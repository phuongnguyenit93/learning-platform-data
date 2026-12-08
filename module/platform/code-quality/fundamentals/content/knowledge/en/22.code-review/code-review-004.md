# Checking Contracts, Edge Cases, and Error Flows

A pull request may contain readable Java code, pass formatting checks, and pass all existing tests, yet still contain serious defects: **`>`** instead of **`>=`** at a free-shipping threshold, accepting invalid data, writing part of an order before returning an error, or retrying a payment after a timeout whose outcome is unknown. Such defects do not necessarily reveal themselves when reading a diff sequentially line by line.

In the **Code Review** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, the goal is to understand the properties that make source code **reliable, understandable, and easy to change**. This lesson guides reviews through three interconnected questions: **what contract must be preserved**, **what happens at boundary values**, and **whether the system remains correct when execution goes through an error path**.

> Do not only ask “does the happy path work?”. Ask “across all input groups and critical failure scenarios, are the API's promises still kept?”.

## 1. Code Review Requires an Independent Standard of Correctness

**Code review** is the process of examining changes to detect risks, improve design quality, and share understanding. Reviewers do not merely look for syntax errors: the compiler already checks part of syntax and types. A more important responsibility is comparing code against **the requirements and contracts that dependent components rely on**.

A snippet that looks reasonable:

~~~java
boolean freeShipping(long subtotalVnd) {
    return subtotalVnd > 500_000L;
}
~~~

If the contract says “**from 500,000 VND and up**,” the comparison operator is wrong. If the contract says “**greater than 500,000 VND**,” the exact same expression may be right. A reviewer cannot conclude correctness from the appearance of the statement alone.

Therefore, a **test oracle** must be identified: an independent rule telling which result is right. An oracle source can be an agreed business specification, API contract, decision table, data documentation, compatibility requirement, or confirmed invariant.

### 1.1. Contracts Have Multiple Facets

| Contract Facet | Review Question | Example |
| --- | --- | --- |
| **Precondition** | Which inputs are accepted, and which are rejected? | Quantity from 1 to 100 |
| **Postcondition** | On success, what must the result and state be? | Total equals unit price times quantity |
| **Invariant** | What must always hold before and after the operation? | Persisted order total must not be negative |
| **Errors** | Which errors are signaled and how? | Invalid input throws IllegalArgumentException |
| **Side effects** | Does it write DB, send email, charge money, or mutate cache? | Do not charge money on invalid input |
| **Execution order** | Must any step finish before another step runs? | Authenticate and authorize before writing |
| **Timing and concurrency** | Are there timeouts, retries, races, or idempotency requirements? | Same request ID must not charge twice |
| **Compatibility** | Will existing callers continue to work? | Do not change the meaning of a JSON field |

Not all of these items apply to every function. A pure calculation function may have no side effects; a payment API must clarify multiple failure and retry states.

### 1.2. Where Are Contracts Written?

Contracts may appear in many forms:

- Javadoc specifying parameters, return values, exceptions, and resource responsibilities.
- Data types such as **record**, **enum**, **Optional**, value objects, or result types with error codes.
- DB constraints and API schemas.
- Business rules in acceptance criteria or decision tables.
- Contract tests and regression tests backed by confirmed oracles.
- Documentation on timeouts, retries, idempotency, and support scope.

**Do not treat method names or passing legacy tests as a complete contract.** An API may have longstanding undocumented behavior, or old tests may accidentally assert a legacy bug. When an important requirement is ambiguous, review should highlight the missing piece before approving behavioral changes.

## 2. Reviewers Start at the Change Boundaries

Even a small diff can change contracts outside the edited file. Before inspecting individual expressions, determine **who calls this code, whom this code calls, and which boundaries data crosses**.

~~~text
HTTP/API client
       |
       v
Controller / request validation
       |
       v
Service / business rules
       |
       +--> Repository / DB transaction
       |
       +--> Payment gateway / external service
       |
       +--> Queue / notification
~~~

A change in a service can affect:

1. Response values and JSON fields.
2. How exceptions map to HTTP statuses.
3. Number of calls to the DB or payment gateway.
4. Consistency across records when one step fails.
5. Scheduled jobs or other modules that also call the service.
6. Rolling update and rollback safety.

### 2.1. Distinguishing What May Change from What Must Stay

Consider a PR titled “extract shipping fee logic from controller”:

| Allowed to Change in a Refactor PR | Must Stay Unless Otherwise Required |
| --- | --- |
| Local variable names, method layout | Fee thresholds and VND units |
| Moving the formula into PricingPolicy | Published input-error reporting behavior |
| Adding unit tests | Number/order of order writes |
| Reducing coupling between classes | JSON responses and legacy clients |

If the PR simultaneously changes **500,000 VND** to **600,000 VND**, that is a business change, not a natural consequence of extracting a method. The reviewer must ask for a new oracle and assess impact separately.

### 2.2. Review Scope Does Not Necessarily Equal Diff Scope

A change to a single SQL line requires checking:

- Can inputs be user-controlled?
- Are tenant or access-control filters still applied?
- Does altering sorting/pagination drop or duplicate records?
- Are appropriate indexes or load limits used?
- Who handles errors/timeouts and closes resources?

Reviewers should follow **data flows and contracts** as far as necessary without turning every PR into a system-wide overhaul. When spotting out-of-scope issues, separate **bugs blocking the current change** from **technical debt that can be tracked separately**.

## 3. Reading Inputs with Equivalence Partitioning and Boundary Values

To find bugs missed by the happy path, divide the input domain into **equivalence classes** and locate **behavior transition points** (*boundaries*).

Suppose a quoting API has this contract:

- Each order line has **quantity in range 1..100**, inclusive.
- **unitPriceVnd** is a non-negative integer.
- There is at least one order line.
- VIP customers get free shipping if subtotal is **from 300,000 VND**.
- All customers get free shipping if subtotal is **from 500,000 VND**.
- All other cases pay a **30,000 VND** shipping fee.
- Calculations must not silently overflow the **long** type.

### 3.1. Equivalence Partitioning

| Input | Partitions Worth Reviewing | Expectation |
| --- | --- | --- |
| quantity | Less than 1, 1 to 100, greater than 100 | Reject / accept / reject |
| unitPriceVnd | Negative, zero, positive | Reject / accept / accept |
| lines | null, empty, contains null element, valid | Reject / reject / reject / calculate |
| VIP subtotal | Below 300,000, 300,000 and above | Charge fee / free |
| standard subtotal | Below 500,000, 500,000 and above | Charge fee / free |
| Arithmetic result | Representable as long, exceeds limit | Return result / signal error |

There is no need to test every number in 1..100 to verify a simple comparison. However, ensure each **behavioral partition** has a representative and suitable boundaries.

### 3.2. Analyzing Right Around Both Ends of a Range

For **quantity 1..100**, notable values are:

~~~text
0 | 1 | 2 .......... 99 | 100 | 101
    ^                    ^
    Lower bound          Upper bound
~~~

| Value | Reason |
| ---: | --- |
| 0 | Just below lower bound, must be rejected |
| 1 | Exact lower bound, must be valid |
| 2 | Just inside lower bound |
| 99 | Just inside upper bound |
| 100 | Exact upper bound, must be valid |
| 101 | Just above upper bound, must be rejected |

For the VIP threshold **300,000 VND**, check **299,999**, **300,000**, **300,001**. For standard customers, check **499,999**, **500,000**, **500,001**. This catches mix-ups between **`>`** and **`>=`**, or between **`<`** and **`<=`**.

### 3.3. Boundaries Are Not Just Integers

Other boundaries to consider when relevant to the contract:

- **Strings:** null, empty, whitespace-only, length 1, max length, max + 1; Unicode with accents or combining characters.
- **Lists:** empty, single element, duplicate elements, null elements, at/above size limits.
- **Time:** just before, right at, just after expiration; leap days, timezones, and DST if business logic depends on them.
- **State:** transition from PENDING to PAID, repeated action when already PAID, forbidden state transitions.
- **Access control:** authorized vs. unauthorized users; same-tenant vs. cross-tenant resources.
- **Capacity and resources:** exhausted connection pool, 0-byte file, oversized results, timeouts.
- **Numeric types:** **Integer.MAX_VALUE**, **Long.MAX_VALUE**, negative numbers, rounding or overflow cases.

A username containing apostrophes or Vietnamese diacritics may be **unusual yet valid data** and should not be rejected by default. Data validation rules must rest on the specific field contract, not a hunch about what looks “rare.”

### 3.4. Looking for Combinations Instead of Single Dimensions Alone

Some defects only surface when multiple conditions coincide:

- VIP right at the threshold with a zero-priced line item.
- An order with many lines whose total overflows long even though each individual line is valid.
- A voucher expiring at the exact instant a wallet balance equals the minimum threshold.
- Two requests using the same idempotency key with different payloads.

With many input fields, do not enumerate every combination mechanically because the count grows exponentially. Prioritize **rule-driven or real-risk interactions**; pairwise testing can help sample combinations, though it does not replace understanding domain invariants.

## 4. Java Example: Reviewing a Quoting API

Consider a snippet that looks short and works for typical orders:

~~~java
public long quote(long unitPriceVnd, int quantity,
                  boolean vip) {
    long subtotalVnd = unitPriceVnd * quantity;
    boolean free = vip && subtotalVnd > 300_000L
            || subtotalVnd > 500_000L;
    return subtotalVnd + (free ? 0L : 30_000L);
}
~~~

Questions the reviewer needs to ask:

1. Does the method reject **negative unitPriceVnd** and **quantity outside 1..100**?
2. When subtotal is exactly **300,000** or **500,000 VND**, does the condition match “from threshold and up”?
3. Can multiplication and addition **overflow long**?
4. Does the API handle multiple order lines, or must callers sum them manually?
5. Is **return** the subtotal or the payable total including fee? Does the name **quote** make currency units and price components clear?
6. If this code serves an endpoint, does the API execute side effects before validating input?

Not every problem must be solved inside one function. Yet review must call out **missing contracts or unstated assumptions**, rather than approving just because happy-path examples work.

### 4.1. A Version with a Clearer Contract

File **QuoteCalculator.java** (Java 17 or newer):

~~~java
import java.util.List;

public final class QuoteCalculator {
    private static final long VIP_FREE_FROM_VND = 300_000L;
    private static final long ALL_FREE_FROM_VND = 500_000L;
    private static final long STANDARD_FEE_VND = 30_000L;

    private QuoteCalculator() {}

    public record Line(long unitPriceVnd, int quantity) {
        public Line {
            if (unitPriceVnd < 0 || quantity < 1 || quantity > 100) {
                throw new IllegalArgumentException("Invalid order line");
            }
        }

        public long subtotalVnd() {
            return Math.multiplyExact(unitPriceVnd, quantity);
        }
    }

    public record Quote(
            long subtotalVnd,
            long shippingFeeVnd,
            long payableVnd) {}

    /**
     * Computes a quote in whole VND without external side effects.
     *
     * @param lines non-null, non-empty list of non-null lines;
     *              caller must not mutate the list during calculation
     * @param vip whether the customer has VIP shipping privileges
     * @return merchandise subtotal, shipping fee and payable amount
     * @throws IllegalArgumentException for invalid input
     * @throws ArithmeticException if arithmetic overflows long
     */
    public static Quote quote(List<Line> lines, boolean vip) {
        if (lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException("Missing order lines");
        }

        long subtotalVnd = 0L;
        for (Line line : lines) {
            if (line == null) {
                throw new IllegalArgumentException("Null order line");
            }
            subtotalVnd = Math.addExact(
                    subtotalVnd, line.subtotalVnd());
        }

        boolean freeShipping =
                (vip && subtotalVnd >= VIP_FREE_FROM_VND)
                || subtotalVnd >= ALL_FREE_FROM_VND;
        long shippingFeeVnd =
                freeShipping ? 0L : STANDARD_FEE_VND;
        long payableVnd =
                Math.addExact(subtotalVnd, shippingFeeVnd);

        return new Quote(
                subtotalVnd, shippingFeeVnd, payableVnd);
    }
}
~~~

Contract of the example:

- **Line** requires non-negative unit price and quantity in **1..100**.
- The **lines** list must not be null, empty, or contain null. Invalid values raise **IllegalArgumentException**.
- Money is **whole long VND**, with no rounding or currency conversion.
- Multiplications/additions exceeding **long** range throw **ArithmeticException** from **Math.multiplyExact/Math.addExact**; silent overflow is prohibited.
- The **quote** method writes no DB, sends no notifications, and mutates no external state; it retains no request data in fields.
- Callers must not mutate the list while the method iterates. Record **Line** is immutable over its primitive fields, though the **List** structure can be mutable if the caller passes an ArrayList.

This is an **illustrative fee policy**; real systems may have to consider taxes, discounts, per-order quantity caps, currencies, and other delivery policies. **Do not treat illustrative thresholds as real production rules without a matching business contract.**

### 4.2. Re-Reading the Implementation Against Each Promise

| Promise | Where Reviewer Checks | Residual Risk |
| --- | --- | --- |
| Quantity only 1..100 | Line compact constructor | Is there any other API path constructing Line? |
| Reject negative prices | Condition **unitPriceVnd < 0** | Is price 0 valid according to the contract? |
| Reject null/empty | Start of quote and loop | Could the List be mutated concurrently while iterating? |
| No numeric overflow | **multiplyExact/addExact** | Do callers handle ArithmeticException properly? |
| Thresholds inclusive | **>=** in both comparisons | Do thresholds match the right policy version? |
| No I/O | No repository, gateway, or logger side effects | Do upstream callers trigger side effects before quote? |
| Clear output meaning | Record Quote has three fields and VND units | Do discounts or taxes also need representation? |

A method that is **locally contract-compliant** does not mean the entire order workflow is correct. Review should follow through to **orchestration boundaries** if the API is used to create orders or collect payment.

## 5. Reviewing Error Flows as First-Class Execution Paths

Error paths are not “rare exceptions you can ignore.” Invalid data, lost connections, timeouts, or state contention happen during normal system operation.

A useful review technique is to mark **every point that can fail** and ask: *up to this point, what has the system already changed?*

### 5.1. Input Errors: Reject Before Causing Side Effects

Consider a service with inverted ordering:

~~~java
public void submit(OrderRequest request) {
    orderRepository.saveDraft(request);
    validate(request);
    paymentGateway.capture(request);
}
~~~

**OrderRequest**, **orderRepository**, **validate**, and **paymentGateway** are illustrative components. If **validate** throws an exception, **saveDraft** has already run. Whether that is wrong or right depends on the contract: does the system intentionally save invalid drafts? If the requirement is **“invalid data must not create orders,”** the sequence above violates the contract.

One direction to examine:

~~~java
public void submit(OrderRequest request) {
    validate(request);
    Quote quote = pricing.quote(request.lines(), request.vip());
    orderRepository.saveDraft(request, quote);
    paymentGateway.capture(request, quote);
}
~~~

The second snippet **only illustrates ordering validation and calculation before writing**; types/objects are not fully defined. It **does not yet solve** the scenario where saveDraft succeeds and capture fails. Reviewers must not mark “atomicity guaranteed” merely because two lines were reordered.

### 5.2. Failure Matrix at Every Boundary

| Time of Failure | What May Already Have Happened | What Reviewers Need to Ask |
| --- | --- | --- |
| Before validation | No side effects created | Are errors clear without leaking sensitive data? |
| During calculation | Intermediate results in memory | Could overflowed results or invalid data be returned? |
| When saving to DB | Maybe unwritten, or partially written depending on transaction | What are transaction, rollback, and post-error state? |
| After DB, before gateway call | Draft order already exists | Are there follow-up states and cleanup? |
| Gateway returns explicit error | Could be declined or operational failure | Is retry allowed; what state is the order in? |
| Gateway timeout/lost response | External system **may have processed it** | Are idempotency, status lookup, and reconciliation present? |
| Gateway succeeds, DB update fails | Money may be collected while order is not PAID | Is there recovery, reconciliation, or compensation? |
| Sending event or email fails | Order may be saved and paid | Is there suitable outbox/retry, or is skipping allowed? |
| Request is retried | Earlier steps may already have run | Is duplicate order/charge/notification prevented? |

Every row in this table cannot be solved with a single **try/catch(Exception)**. These risks require designing **states, idempotency, transaction boundaries, and observability**.

### 5.3. Exceptions Do Not Automatically Undo Side Effects

~~~java
paymentGateway.capture(paymentId, amountVnd);
orderRepository.markPaid(orderId);
~~~

If the first statement collected payment and the second fails, throwing a **RuntimeException** only reports an error to the caller; it **does not reverse** the transaction at the payment system.

Similarly, a DB transaction only controls operations within **the same DB transaction scope**; it does not magically turn network calls, message brokers, and the DB into one atomic transaction.

Resolution depends on the domain:

- **Idempotency key** with an explicit contract for retryable operations.
- Order states such as **PENDING, PAYMENT_UNKNOWN, PAID, FAILED** tightly defined.
- Querying external state after a timeout instead of guessing failure.
- **Outbox pattern** or persisting event-publishing intent inside the DB transaction when message loss must be avoided.
- Controlled **reconciliation** and compensation processes for un-rollbackable side effects.

Reviewers should ask for a **recovery path description** commensurate with the risk, rather than merely suggesting another catch block.

## 6. Other Error Paths Commonly Overlooked in Review

### 6.1. Overly Broad Catch Blocks Can Hide Error Types

~~~java
try {
    return repository.load(orderId);
} catch (Exception ignored) {
    return null;
}
~~~

This illustrative snippet collapses multiple situations into **null**: order not found, DB connection lost, data corruption, and programming bugs. Callers cannot distinguish “does not exist” from “unable to query.”

During review, check against the contract:

- Is **not found** a normal outcome represented by **Optional.empty()** or an explicit result type?
- Does **infrastructure failure** need to be surfaced to callers for retry/investigation?
- Is returning stale cached data permitted when the DB fails, or does that break consistency?
- Is root-cause information or important exception context being dropped?

There is no universal rule that “every error must throw an exception.” But **cases where callers must behave differently must be distinguishable**.

### 6.2. Check Ordering Can Alter the Error Contract

~~~java
public long calculate(long unitPriceVnd, int quantity) {
    long amountVnd = Math.multiplyExact(unitPriceVnd, quantity);
    if (quantity < 1 || quantity > 100) {
        throw new IllegalArgumentException("Invalid quantity");
    }
    return amountVnd;
}
~~~

If **quantity = 101** and **unitPriceVnd** is very large, multiplication may throw **ArithmeticException** **before** the system reports that quantity is out of range. That may violate the API's error contract.

If the requirement is to validate input domains before any calculation, place validation first:

~~~java
public long calculate(long unitPriceVnd, int quantity) {
    if (unitPriceVnd < 0 || quantity < 1 || quantity > 100) {
        throw new IllegalArgumentException("Invalid line");
    }
    return Math.multiplyExact(unitPriceVnd, quantity);
}
~~~

When multiple conditions fail simultaneously, reviewers need to know **which error takes precedence**, or whether the contract only requires “rejection” without promising validation order. Do not make tests brittle against messages or ordering that the API never promised.

### 6.3. Timeouts Do Not Prove an Operation Did Not Finish

Suppose an application calls an external service with a 2-second timeout. With no response after 2 seconds, the caller **cannot reliably conclude**:

- The service never received the request.
- The service received it but has not processed it.
- The service completed the side effect but the response was lost.

Automatically retrying a charge request without **idempotency** and reconciliation risks duplicate actions. When reviewing retries, establish **which conditions are safe to retry** and **how undetermined outcomes are handled**.

### 6.4. Cancellation and Interruption Are Cooperative Mechanisms

In Java, **Future.cancel(true)** attempts cancellation by requesting an interrupt if the task runs on an interruptible thread. It **does not guarantee** the task has stopped or undone I/O.

A common mistake:

~~~java
try {
    Thread.sleep(1_000L);
} catch (InterruptedException ignored) {
    // Ignore stop signal.
}
~~~

Unless the method handles interruption under a specific contract, a commonly appropriate option is to **restore the interrupt flag** and finish work:

~~~java
try {
    Thread.sleep(1_000L);
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    return;
}
~~~

This snippet assumes a **void method** that can safely return after interruption. In another API, rethrowing **InterruptedException** rather than catching it may be required. Reviewers must ensure resources or business state are not abandoned in an unsafe way.

### 6.5. Are Resources Closed on Every Path?

~~~java
InputStream input = Files.newInputStream(path);
String text = new String(
        input.readAllBytes(), StandardCharsets.UTF_8);
input.close();
return text;
~~~

If **readAllBytes()** throws an exception, `close` may never execute. A commonly suitable approach:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    return new String(
            input.readAllBytes(), StandardCharsets.UTF_8);
}
~~~

The code assumes appropriate imports for **Files**, **InputStream**, **Path**, and **StandardCharsets**, plus declaring/propagating **IOException**. **Try-with-resources** ensures closing occurs on block exit per Java semantics, including error paths; closing itself can also fail, and close failures are handled via Java's exception/suppressed-exception mechanism.

Reviewers must also check **ownership**: should this method close that connection/stream, or is the object managed by a transaction manager or another caller?

### 6.6. Logs Must Be Useful Without Leaking Data

Failures need observability, yet **passwords, tokens, payment details, or personal data** must not be logged carelessly. Reviewers need to balance:

- Are **correlation IDs**, operation types, states, and error codes sufficient for diagnosis?
- Is the same exception logged redundantly across multiple layers, creating noise?
- Could logging untrusted data corrupt log structure or forge log entries?
- Are stack traces or internal details exposed to end users?
- Are metrics available to distinguish input errors, dependency failures, and timeouts?

Logging and monitoring help detect incidents; **they do not turn a broken error flow into a correct one**.

## 7. Tests Support Review; They Do Not Replace Review

A trustworthy PR should have tests **tied to promises that can break**, instead of merely increasing test counts. Check:

1. Does the **oracle** come from an independent contract or was it copied from the implementation?
2. Do test cases cover **exact boundaries**, not only large or small values?
3. Do invalid inputs **cause no side effects** when required by the contract?
4. Do tests distinguish **expected errors** from **operational failures**?
5. Is post-error state tested, not merely asserting an exception was thrown?
6. Are there dependencies on wall-clock time, test execution order, or shared state making tests flaky?

### 7.1. Oracle Table for QuoteCalculator

| Case | VIP | Unit Price VND | Quantity | Expected Fee | Total Payable |
| --- | --- | ---: | ---: | ---: | ---: |
| T1 – VIP below threshold | true | 299,999 | 1 | 30,000 | 329,999 |
| T2 – VIP at threshold | true | 300,000 | 1 | 0 | 300,000 |
| T3 – VIP above threshold | true | 300,001 | 1 | 0 | 300,001 |
| T4 – standard below threshold | false | 499,999 | 1 | 30,000 | 529,999 |
| T5 – standard at threshold | false | 500,000 | 1 | 0 | 500,000 |
| T6 – standard above threshold | false | 500,001 | 1 | 0 | 500,001 |
| T7 – zero-priced item | false | 0 | 1 | 30,000 | 30,000 |

The numbers in the table are derived from the illustrative contract. **Do not compute expected values using the same `quote` method under test**, because the test would then confirm the implementation's own bugs.

### 7.2. JUnit 5 Checking Normal and Boundary Cases

File **QuoteCalculatorTest.java** (requires JUnit Jupiter and JUnit Jupiter Params dependencies):

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class QuoteCalculatorTest {
    @ParameterizedTest
    @CsvSource({
        "true, 299999, 30000, 329999",
        "true, 300000, 0, 300000",
        "true, 300001, 0, 300001",
        "false, 499999, 30000, 529999",
        "false, 500000, 0, 500000",
        "false, 500001, 0, 500001",
        "false, 0, 30000, 30000"
    })
    void checksShippingThresholds(
            boolean vip,
            long subtotalVnd,
            long expectedShippingVnd,
            long expectedPayableVnd) {
        var lines = List.of(
                new QuoteCalculator.Line(subtotalVnd, 1));

        var quote = QuoteCalculator.quote(lines, vip);

        assertEquals(subtotalVnd, quote.subtotalVnd());
        assertEquals(
                expectedShippingVnd, quote.shippingFeeVnd());
        assertEquals(expectedPayableVnd, quote.payableVnd());
    }
}
~~~

A test with a clear name, meaningful data, and contract-aligned assertions is stronger evidence than one that only calls **assertNotNull(quote)**.

### 7.3. JUnit 5 Checking Errors and Overflow

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class QuoteCalculatorInvalidTest {
    @ParameterizedTest
    @ValueSource(ints = {-1, 0, 101, 1_000})
    void rejectsQuantityOutsideContract(int quantity) {
        assertThrows(IllegalArgumentException.class,
                () -> new QuoteCalculator.Line(100L, quantity));
    }

    @Test
    void rejectsNegativePrice() {
        assertThrows(IllegalArgumentException.class,
                () -> new QuoteCalculator.Line(-1L, 1));
    }

    @Test
    void rejectsMissingOrEmptyLines() {
        assertThrows(IllegalArgumentException.class,
                () -> QuoteCalculator.quote(null, false));
        assertThrows(IllegalArgumentException.class,
                () -> QuoteCalculator.quote(List.of(), false));
    }

    @Test
    void rejectsNullLineElement() {
        List<QuoteCalculator.Line> lines =
                new java.util.ArrayList<>();
        lines.add(null);

        assertThrows(IllegalArgumentException.class,
                () -> QuoteCalculator.quote(lines, false));
    }

    @Test
    void detectsOverflowInLineAmount() {
        var line = new QuoteCalculator.Line(
                Long.MAX_VALUE, 2);
        assertThrows(ArithmeticException.class,
                () -> QuoteCalculator.quote(
                        List.of(line), false));
    }

    @Test
    void detectsOverflowAcrossLines() {
        var lines = List.of(
                new QuoteCalculator.Line(Long.MAX_VALUE, 1),
                new QuoteCalculator.Line(1L, 1));

        assertThrows(ArithmeticException.class,
                () -> QuoteCalculator.quote(lines, false));
    }
}
~~~

The case **detectsOverflowInLineAmount** shows that individually valid inputs do not guarantee their product is representable. The case **detectsOverflowAcrossLines** tests summing multiple lines. Using overflow-checking arithmetic in the implementation is a decision grounded in the contract **never return silently corrupted numbers**.

### 7.4. What These Tests Do Not Yet Prove

Even when boundary and error tests pass, we still cannot assert:

- JSON requests map properly to **Line** for all missing/null cases.
- Users are authorized to buy or view prices for every product.
- Repository results are always trustworthy unit prices.
- Two concurrent requests will not overwrite order state.
- The payment gateway is called exactly once across retries.
- Taxes, discounts, or other currencies are calculated correctly.

**The scope of tests must match the scope of claims.** Unit tests for a pure function do not prove an entire workflow.

## 8. Checking “Must Not Happen” When Errors Occur

Many reviews only look at assertions for exceptions or error responses. For services with side effects, a critical part of the contract is **calls that must not execute upon failure**.

### 8.1. Separating Validation from Persistence

File **CheckoutService.java** below uses a simple interface for illustration:

~~~java
import java.util.List;

public final class CheckoutService {
    public interface OrderWriter {
        void savePayable(long payableVnd);
    }

    private final OrderWriter writer;

    public CheckoutService(OrderWriter writer) {
        this.writer = java.util.Objects.requireNonNull(writer);
    }

    public long submit(
            List<QuoteCalculator.Line> lines,
            boolean vip) {
        var quote = QuoteCalculator.quote(lines, vip);
        writer.savePayable(quote.payableVnd());
        return quote.payableVnd();
    }
}
~~~

Here, computation and validation finish **before** the save operation. **OrderWriter** is a simplified boundary to test invocation order; it is not a complete repository with transactions, order IDs, and authorization checks.

### 8.2. Testing That Persistence Does Not Run When Validation Fails

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class CheckoutServiceTest {
    @Test
    void invalidCartDoesNotCallWriter() {
        AtomicInteger saveCalls = new AtomicInteger();
        CheckoutService.OrderWriter writer =
                amount -> saveCalls.incrementAndGet();

        var checkout = new CheckoutService(writer);

        assertThrows(IllegalArgumentException.class,
                () -> checkout.submit(List.of(), false));
        assertEquals(0, saveCalls.get());
    }

    @Test
    void validCartSavesOnceAndReturnsPayable() {
        AtomicInteger saveCalls = new AtomicInteger();
        long[] savedValue = {-1L};

        CheckoutService.OrderWriter writer = amount -> {
            savedValue[0] = amount;
            saveCalls.incrementAndGet();
        };
        var checkout = new CheckoutService(writer);

        long result = checkout.submit(
                List.of(new QuoteCalculator.Line(500_000L, 1)),
                false);

        assertEquals(500_000L, result);
        assertEquals(500_000L, savedValue[0]);
        assertEquals(1, saveCalls.get());
    }

    @Test
    void writerFailureIsNotReportedAsSuccess() {
        CheckoutService.OrderWriter writer = amount -> {
            throw new IllegalStateException("Storage unavailable");
        };
        var checkout = new CheckoutService(writer);

        assertThrows(IllegalStateException.class,
                () -> checkout.submit(
                        List.of(new QuoteCalculator.Line(100L, 1)),
                        false));
    }
}
~~~

This is a **unit test with a fake dependency**, writing to no real DB. It verifies that validation runs before save and how many times the service **calls** the writer in specific scenarios.

**One cannot conclude from a fake test that the DB committed exactly one record.** If the writer times out or fails after the real DB already wrote, callers still might not know the outcome. Those cases require integration tests and idempotency/reconciliation mechanisms at the storage boundary.

## 9. Checking Error-Contract Changes at the API Layer

When a service returns or throws errors, the API layer may need to map them to caller responses. For example:

| Situation | Illustrative HTTP Contract | What to Review |
| --- | --- | --- |
| Quantity 0 | 400 Bad Request | Order not created; message clear enough |
| Unauthorized user | 403 Forbidden or policy-appropriate choice | Do not leak another user's data |
| Resource not found | 404 Not Found | Do not confuse with DB error |
| Order state conflict | 409 Conflict | Only valid state transitions allowed |
| Unexpected DB error | Appropriate 5xx | Do not falsely report success; log safely |
| Gateway timeout, unknown outcome | Contract-defined state | Do not infer payment did not happen |

These codes are **context-dependent design suggestions**, not mandatory mappings for every API. For instance, choosing 403 vs. 404 for sensitive resources depends on policies avoiding existence disclosure; an asynchronous flow might return 202 Accepted and ask clients to poll status.

### 9.1. Avoiding Accidental Breaking Changes When “Cleaning Up Errors”

If the old version returned **Optional.empty()** when an order was not found, switching to throwing **IllegalStateException** can break callers even if the new code looks “stricter.” Reviewers should ask:

- Is this a **bug fix**, contract change, or refactor?
- Do current clients rely on the old error type to decide retries or UI display?
- Is versioning or a compatibility phase needed?
- Were contract tests updated from requirements or merely adjusted to match the new code?

**Do not automatically treat exception changes as implementation details.** For many APIs, error types, error timing, and retryability are part of the public contract.

### 9.2. Do Not Turn Every Error into “Success with a Default Value”

~~~java
try {
    return pricingApi.fetchPrice(productId);
} catch (Exception error) {
    return 0L;
}
~~~

If **0 VND** is a valid selling price, collapsing a fetch failure into price 0 can make the system give away items for free. Distinguish **no data**, **valid unit price 0**, and **unable to fetch data** per contract; use explicit result types, typed exceptions, or explicit error statuses.

Fallback values can be valid in certain problems (e.g., stale cache allowed), yet there must be an **explicit policy and limits**, never arbitrarily chosen just to avoid throwing an exception.

## 10. From Findings to Actionable Code Review Comments

A useful comment does not merely say “this is wrong,” but identifies the **related contract, reproduction scenario, impact, and verification proposal**.

### 10.1. Grounded Comment Templates

Instead of:

> The comparison operator here looks wrong. Fix it.

Write:

> Per the requirement for free shipping *from 500,000 VND*, a 500,000 VND order must have a fee of 0. The condition **subtotalVnd > 500_000L** currently charges 30,000 right at the threshold. Suggest using **>=** and adding tests for **499,999 / 500,000 / 500,001**.

Instead of:

> Catching exception like this isn't great.

Write:

> This **catch(Exception)** returns price 0 even when the price service loses connectivity. Because 0 is a valid price, callers could mistake an operational outage for a free item. Please separate “price not found” from “unable to query,” and add a test for the service-timeout branch.

Instead of:

> This could be a race condition.

Write:

> **currentOrderId** is a mutable field in a service shared across requests. Two parallel calls can overwrite it before **markPaid** reads it, updating the wrong order. Pass orderId as a per-call parameter or clarify single-request scope; add a test with two concurrent requests using different IDs.

Structure template:

~~~text
Observation:
  Which specific condition or operation carries risk?

Contract:
  Which rule must be preserved?

Scenario:
  Which input, timing, or state triggers the issue?

Impact:
  Wrong output, leaked data, duplicate writes, held resources, or broken compatibility?

Action:
  How should code be fixed, contract clarified, tests added, or risk mitigated?
~~~

### 10.2. Prioritizing Severity

Internal priority tiers can help authors know what must be resolved before merge:

| Review Tier | Example | Communication Approach |
| --- | --- | --- |
| **Blocking for contract or safety breach** | Double-charging, missing authorization, wrong value at confirmed threshold | State scenario and require fix or approved mitigation |
| **Blocking or design decision required** | No plan on gateway timeout, migration may lose data | Clarify contract, owner, and strategy before deployment |
| **Quality improvement worth doing** | Ambiguous naming, duplicated logic hindering tests | Explain benefit and suitable scope |
| **Non-blocking suggestion** | Line wrapping, minor variable naming preferences | Let formatters/shared conventions handle whenever possible |

These are **suggested categories**, not a universal P0/P1/P2 standard for every organization. Severity must weigh **likelihood, consequence, deployment scope, and mitigations**, not solely static-tool labels.

### 10.3. When Information Is Incomplete

Reviews should distinguish **confirmed findings** from **hypotheses needing verification**:

- “Code uses **>** while acceptance criteria specify **>=**” is a verifiable discrepancy.
- “This method may be called concurrently; is the instance shared?” is a question about runtime configuration.
- “Does this write path execute within the same DB transaction?” is a question requiring inspection of repository/transaction manager contracts.

When unsure, ask a **specific question answerable with evidence** instead of asserting an unproven bug. At the same time, do not stay silent on high risks merely because the diff omits full configuration.

## 11. Review Workflow Focused on Contracts, Boundaries, and Error Flows

### Step 1 — Confirm the Purpose of the Change

Read the PR description, requirements, and acceptance criteria. Clearly separate **behavior-preserving refactors**, **bug fixes**, and **business-requirement changes**. If the goal is unclear, a reviewer cannot easily tell whether a difference is intentional.

### Step 2 — Map the Contract

Briefly note:

- Which inputs are accepted or rejected?
- Which outputs, exceptions, and side effects are promised?
- Which invariants must hold before and after the call?
- What do existing callers, external systems, and historical data depend on?

A short outline is usually enough:

~~~text
API: createOrder(...)

Precondition:
  - Request has been authenticated and authorized.

Success:
  - Persist one order with policy-computed total.
  - Return orderId and published status.

Failure:
  - Invalid data creates no order.
  - Payment errors have queryable status.
  - Retries must not create duplicate payments.
~~~

This is only an **illustrative contract template**. In practice, many workflows intentionally save draft orders when payment fails. What matters is that the contract **explicitly specifies that state**, rather than assuming every failure rolls back all systems.

### Step 3 — Walk Through Data Partitions and Boundary Values

Use equivalence partitioning, thresholds, and state transitions. Specify concrete inputs rather than leaving a generic “add edge-case tests” comment.

For example, with quantity **1..100** and threshold **500,000**, a focused set could include **0/1/100/101** and **499,999/500,000/500,001**.

### Step 4 — Trace Every Error Path

For each statement that can throw an exception or time out:

1. Before failing, were any DB writes, network requests, or state updates already made?
2. On error, what does the program return to callers?
3. Are prior changes kept, rolled back, or recovered, and how?
4. Are any resources left open?
5. Could a retry repeat a side effect?

If multiple systems participate, draw before–after states instead of trying to deduce everything from one **try/catch** block.

### Step 5 — Check Accompanying Evidence

Read test code and CI results within scope:

- Are there assertions checking **business correctness**, not just “does not throw”?
- Are there tests for identified **boundaries and errors**?
- Are there tests verifying **no side effects** on invalid branches?
- Are there integration/contract tests where behavior relies on DB, gateway, or serialization?
- Are any source areas, modules, or configs skipped by the pipeline?

No test suite proves every concurrent schedule is bug-free. For critical concurrency invariants, combine proper synchronization/transaction design, coordinated tests, and review.

### Step 6 — Record Risk-Based Comments and Verify Fixes

Prioritize comments with **reproducible scenarios and verification criteria**. If the author supplies valid evidence or clarifies requirements, the reviewer should update their conclusion. The objective is reducing defects and building shared understanding, not maximizing comment count.

## 12. Review Must Also Examine Verification Depth

### 12.1. Coverage and Static Analysis Are Useful Within Limits

**Code coverage** reflects which code ran under metrics such as line or branch coverage; it does not directly measure whether the oracle is right. A test that calls a method without checking its output can raise coverage while missing boundary defects.

**Static analysis** can catch bug patterns like null dereferences, unclosed resources, string concatenation in SQL, or misleading constructs. Yet tools do not inherently know a free-shipping policy requires **>=** unless given a matching rule.

**Mutation testing** can flip comparison operators in the implementation to check whether tests distinguish behaviors. If changing **>=** to **>** leaves all tests green, review testing at the **exact threshold**. Mutation testing also has limits, does not replace review, and not every mutant corresponds to a realistic bug.

### 12.2. Flaky Tests Reduce Evidence Value

Tests using **Thread.sleep** to guess when tasks finish can pass or fail depending on machine speed. Tests reading system time can be affected by timezones and execution moments. Tests sharing a DB can depend on execution order.

When reviewing tests:

- Inject **Clock** or fixed timestamps if rules depend on time.
- For concurrency, use **CountDownLatch/CyclicBarrier** or proper coordination primitives instead of vague sleeps.
- Do not share mutable test data without resetting state.
- Do not call unstable external services in unit tests meant to be reproducible.

A test passing upon retry does not prove the bug vanished. Investigate the root cause of instability.

### 12.3. Tests Must Distinguish “Was Called” from “Succeeded”

A fake recording **writer.save(...) called once** is evidence of **the service's interaction with a dependency**, not proof that a record committed exactly once in the real DB. A fake gateway recording a capture call does not prove funds were collected or not collected twice.

When evaluating tests, ask: **at which layer is this behavior observed?** If the test runs at the service layer while conclusions assert DB and gateway atomicity, the conclusions exceed the evidence.

## 13. Practical Code Review Scenario

A development team receives requirements:

- Users submit order ID, amount, and an **idempotency key**.
- Processing fee is **0 VND** for amounts **from 500,000 VND** and up; below the threshold it charges **20,000 VND**.
- Input **amountVnd** must be non-negative.
- Repeating the same idempotency key with the same request payload must not cause duplicate payment.
- When an external call times out, the system must not assume payment definitely failed.

The author submits this illustrative snippet:

~~~java
public PaymentResult pay(
        String orderId, String idempotencyKey, long amountVnd) {
    long fee = amountVnd > 500_000L ? 0L : 20_000L;
    long total = amountVnd + fee;

    repository.markProcessing(orderId);
    try {
        gateway.capture(orderId, total);
        repository.markPaid(orderId);
        return PaymentResult.success(total);
    } catch (Exception error) {
        repository.markFailed(orderId);
        return PaymentResult.failed();
    }
}
~~~

This is **review-level illustrative Java**, not a complete program declaring **PaymentResult**, **repository**, and **gateway**. The reviewer does not yet know exact gateway APIs, transaction scopes, or data schemas and should ask appropriate questions.

### 13.1. Points That Must Be Identified

1. **Input contract:** Are negative amounts or missing/invalid orderId/idempotencyKey checked?
2. **Boundary:** At **500,000 VND**, does **>** compute the right 0 fee?
3. **Overflow:** Can `amount + fee` overflow long, and is the total verified before changing state?
4. **Ordering:** **markProcessing** runs before any validation; on invalid input, is state mutated unintentionally?
5. **Timeouts:** Catching all exceptions and marking FAILED—does that reflect the possibility that the gateway already collected money?
6. **Retries:** `idempotencyKey` is passed into the method but never used; do the gateway or repository enforce matching constraints?
7. **Partial updates:** If capture succeeds but **markPaid** fails, the catch block calls **markFailed**; isn't that a wrong state?
8. **Secondary failures:** If **markFailed** also fails, which exception reaches the caller and what is the real DB state?
9. **Security:** Who is authorized to pay for this `orderId`, and does the amount come from the client or server-verified data?
10. **Evidence:** What tests are needed for boundaries, invalid inputs, timeouts, capture-success/DB-failure, and replays?

### 13.2. An Improvement Direction Requiring Contract Clarification

Before editing:

- Establish a **trusted amount source**, access control, and order validity.
- Compute fees via a dedicated policy with boundary tests and overflow-safe arithmetic.
- Define a state for **undetermined payment outcomes** and a lookup/reconciliation mechanism.
- Define how the idempotency key binds to **order + request payload**, how outcomes are stored, and how mismatched-payload replays are handled.
- Ensure DB data and states transition via transactions, constraints, or suitable mechanisms.
- Separate sending payment requests from recovery logic if possible, clarifying which retries are safe.

A state sketch for discussion:

~~~text
VALIDATED
    |
    v
PAYMENT_REQUESTED
    |
    +---- Gateway confirms success -------> PAID
    |
    +---- Gateway explicitly declines ----> DECLINED
    |
    +---- Timeout / lost response --------> PAYMENT_UNKNOWN
                                                  |
                                                  v
                                          Lookup / reconcile
                                                  |
                                       +----------+---------+
                                       v                    v
                                      PAID              DECLINED
~~~

The diagram above is only an **illustrative model**. Real systems also involve retry states, cancellations, refunds, and other incident-handling mechanisms. A diagram cannot serve as a correctness guarantee without matching contracts and state persistence.

### 13.3. Suggested Test Table to Require Before Merge

| Group | Scenario | What to Verify |
| --- | --- | --- |
| Normal | amount 200,000, no error | Fee 20,000 per policy; single valid result |
| Boundary | amount 499,999 / 500,000 / 500,001 | Fee 20,000 / 0 / 0 |
| Invalid input | amount -1, missing idempotency key | Rejected before any side effects |
| Numeric boundary | amount = Long.MAX_VALUE | Fee 0, total stays Long.MAX_VALUE; no overflow |
| Explicit gateway error | Payment declined | State reflects declined, not confused with timeout |
| Timeout | Gateway outcome unconfirmed | Not marked FAILED as if certainly uncharged |
| DB failure after capture | Capture succeeds, markPaid fails | Recovery/reconciliation path exists, no false reporting |
| Retry same payload | Repeated same idempotency key | Not charged twice per contract |
| Retry different payload | Same key, different content | Rejected or handled per published policy |
| Concurrency | Two requests with same key run together | No duplicate side effects despite race |
| Authorization | User does not own order | Gateway not called and data not leaked |

**Comparison note:** The **`>`** expression violates the threshold policy. Catching **Exception** and marking FAILED is dangerous when the gateway outcome is unknown or already succeeded. An unused **idempotency key** signals the retry contract is unimplemented in the snippet. Fix according to **risks and business states**, not by replacing one catch with several catches while still lacking reconciliation.

## 14. Common Misconceptions

**“Readable code and green CI mean the review is done.”** Code can still have wrong thresholds, missing validation, or duplicate side effects. Check against contracts.

**“Lots of happy-path cases are enough.”** Most critical defects live at boundaries, invalid inputs, and failing steps, not in typical data.

**“Calling assertThrows is enough to test an error path.”** Inspect post-exception state and side effects as well.

**“With a DB transaction, everything rolls back.”** A DB transaction does not automatically roll back external gateway calls, events, or emails.

**“Timeout means the operation failed.”** A timeout usually only means the caller did not receive a result in time; the external task may have processed.

**“Retries always make systems more reliable.”** Retrying without idempotency, stop conditions, and undetermined-outcome handling can corrupt data.

**“Unusual inputs must be rejected.”** Unicode, quotes, or long strings may be valid depending on the field; validate by contract, not gut feeling.

**“100% coverage proves there are no bugs.”** Coverage does not verify the oracle, input domains, or external systems.

**“Finding one risk means demanding a full module rewrite.”** Effective reviews separate blocking defects from separate improvements and propose controlled-scope fixes.

## 15. Key Takeaways

- **Contract-driven review:** identify preconditions, postconditions, invariants, errors, side effects, and compatibility before concluding code is right.
- **Boundary review:** use equivalence partitions and values just below/at/above thresholds; also inspect missing data, overflow, time, state, and risky combinations.
- **Error-flow review:** trace what happened before the error point, remaining state, recoverability, resources, retries, and idempotency.
- **Evidence review:** test oracles must be independent, verify **what must not happen**, and conclusions must not exceed test scope.
- **Review as engineering collaboration:** cite a concrete scenario, affected contract, consequence, and verification method. Never turn personal style preferences into blocking requirements without corresponding risk.
