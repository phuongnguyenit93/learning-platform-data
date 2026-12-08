# Contracts for Results, Side Effects, and Exceptions

> **Chapter:** Correctness  
> **Module:** CODE_QUALITY_FUNDAMENTALS — Understanding the properties that determine whether source code is reliable, understandable, and easy to change.

A Java method that compiles cleanly and returns a “plausible-looking” value can still be wrong. It might save the wrong data, send a notification twice, mutate state before throwing an error, or return a value the caller interprets differently. To evaluate **correctness**, we must precisely define the behavior the code promises its callers.

A **method contract** describes what callers may assume about **return values**, **side effects**, and **exceptions**, under specified input and state conditions. The contract serves as the shared reference for implementing, testing, reviewing, and changing code without breaking caller expectations.

After this lesson, you will be able to:

- Express the preconditions, postconditions, and invariants of an operation.
- Distinguish contracts for results, mutated state, and failure reporting.
- Design clear behavior when a method throws an exception, including when side effects have occurred.
- Write tests that verify **all observable behavior**, rather than checking only the `return` value.

## 1. What Questions Does a Contract Answer?

A method typically has two possible ways to terminate: **returning normally** or **terminating with an exception**. In both cases, the code may already have produced observable effects.

| Aspect | Question to Answer | Example: Adding Items to a Cart |
| --- | --- | --- |
| **Precondition** | Which inputs and states are accepted? | Quantity must be positive; unit price non-negative |
| **Result** | On success, what is returned, in what unit, and with what meaning? | New total amount, in VND |
| **Side effect** | On success, how do internal state or the external world change? | Cart total amount and item count increase |
| **Exception** | When does it fail, and what error is reported? | Invalid arguments or numeric overflow |
| **Failure guarantee** | If an exception occurs, what changed and what stayed unchanged? | Cart remains unchanged if the operation does not complete |
| **Invariant** | What must hold before and after every valid operation? | Total amount and item count are non-negative |

The contract can be summarized concisely:

```text
If preconditions are satisfied
    and the operation returns normally:
        postconditions must hold.

If the operation fails:
    the exception or error result must follow convention,
    and post-failure state must satisfy the published guarantee.
```

**Preconditions do not themselves dictate how invalid input is handled.** The contract must specify whether the method throws an exception, returns an error result, or treats violations as outside guaranteed behavior. For widely used APIs, handle these cases transparently.

A contract differs from implementation details: callers need to know *what is guaranteed*, not necessarily whether the algorithm uses loops, streams, or a particular data structure.

## 2. Contracts for Return Values

### 2.1. Results Must Have Well-Defined Meaning

Consider a method computing the payable amount after applying a discount:

```java
public static long calculatePayableVnd(long subtotalVnd, long discountVnd) {
    if (subtotalVnd < 0L || discountVnd < 0L || discountVnd > subtotalVnd) {
        throw new IllegalArgumentException("Invalid subtotal or discount");
    }
    return subtotalVnd - discountVnd;
}
```

The contract can be described as:

- **Valid preconditions:** `subtotalVnd >= 0` and `0 <= discountVnd <= subtotalVnd`.
- **Success result:** `payableVnd = subtotalVnd - discountVnd`; unit is Vietnamese Dong.
- **Postcondition:** `0 <= payableVnd <= subtotalVnd`.
- **Side effects:** mutates no shared state, writes no data, calls no other services.
- **Exceptions:** throws `IllegalArgumentException` when arguments violate stated conditions; no side effects before throwing.

Within this valid input domain, subtraction never overflows `long`: both operands are non-negative and the subtrahend does not exceed the minuend. Yet this claim holds only **within the stated contract**. If the function later must handle negative amounts to represent refunds, both the contract and calculation must be redesigned.

### 2.2. Special Values Must Be Specified Explicitly

A user-lookup API might choose:

```java
Optional<User> findUserById(String userId);
```

In this design, `Optional.empty()` may mean **not found**, whereas a data-store connection error is a distinct failure. That convention must be published; you cannot assume `Optional.empty()` represents a normal outcome in every API.

Clarify the meaning of easily confused cases:

| Value or Case | Question the Contract Must Clarify |
| --- | --- |
| `null` | Is it allowed to be returned; if so, what does it mean? |
| Empty list | “No data exists” or “failed to load data”? |
| `false` | Valid rejection, not found, or execution failure? |
| `0` | Actual quantity of zero or an error code? |
| `Optional.empty()` | Only not found, or does it cover other states too? |
| Money or time values | What are the units, rounding rules, and range limits? |

No single return shape fits all cases. What matters is **avoiding one value carrying multiple indistinguishable meanings** and keeping documentation, method names, and actual behavior aligned.

### 2.3. Properties of Returned Objects Are Also Part of the Contract

When returning a list, map, or object, consider whether callers are permitted to mutate it. For example:

```java
public List<String> getSupportedRegions() {
    return List.copyOf(supportedRegions);
}
```

`List.copyOf(...)` creates a list disallowing additions, removals, or element replacements through the returned reference. However, immutability of the **list structure** does not automatically make its elements immutable if they are mutable objects. In this example `String` is immutable, so that risk does not arise in that way.

If a method returns a direct reference to a mutable internal structure, caller modifications become an unintended side effect. The contract should state ownership and mutability of returned data.

## 3. Contracts for Side Effects

**Side effects** are observable changes beyond the return value: updating object fields, mutating passed-in collections, writing to a database, sending messages, calling a payment gateway, creating files, or emitting events.

Compare:

```java
long newTotalVnd = currentTotalVnd + lineAmountVnd;
```

with:

```java
order.setTotalVnd(order.getTotalVnd() + lineAmountVnd);
orderRepository.save(order);
eventPublisher.publishOrderUpdated(order.getId());
```

The first snippet merely computes a value within an expression. The second can mutate `order`, persist data, and publish a message. To verify correctness of the second snippet, checking `order.getTotalVnd()` alone is insufficient.

### 3.1. Clarify What Changes and When

A contract for `confirmOrder(orderId)` may need to specify:

1. Under what conditions an order transitions from `PENDING` to `CONFIRMED`.
2. Whether confirmation timestamps, inventory holds, or events are recorded.
3. If called twice for the same order, whether the second call returns the same result, becomes a no-op, or throws an error.
4. If persisting state succeeds yet event emission fails, how the system records and handles it.

Here, **ordering** and **multiplicity** of effects can matter just as much as the return value.

### 3.2. Pure Functions vs. State-Mutating Operations

A **pure function** produces the same result for the same inputs and creates no observable side effects. Pure value computations are generally easier to test and reason about.

However, not every business operation can or should be pure. Saving orders, sending emails, and updating inventory require side effects. Code quality here depends on **making side effects explicit, bounded, and controlled**, rather than merely trying to eliminate them.

### 3.3. Idempotency

An operation is **idempotent** when repeating the same operation produces no additional state change beyond executing it once, under defined conditions. For example, “set order status to `CANCELLED`” can be designed to be idempotent; “deduct another 10,000 VND” usually is not.

Idempotency is especially critical when requests may be retried after timeouts. **State idempotency does not necessarily mean every response is identical**; the API must separately specify return values and exceptions for repeated calls.

## 4. Contracts for Exceptions

Exceptions are part of the behavioral interface. Callers must know **which errors can occur, what they mean, and what system state guarantees remain**.

In Java, common cases include:

| Situation | Typical Representation | Points to Clarify |
| --- | --- | --- |
| Argument violates API precondition | `IllegalArgumentException` | Which argument is invalid; did any side effects occur |
| Current state forbids operation | `IllegalStateException` or domain exception | E.g., order locked; is the operation rejected completely |
| Integer arithmetic overflow | `ArithmeticException` | Could partial data mutation happen before failure |
| Record not found in lookup | `Optional.empty()` or a specified error | Is “absent” a valid business outcome |
| I/O or external dependency failure | API-appropriate exception, checked or unchecked | Can it be retried; might the external system have processed the prior request |

**Checked exceptions** (such as `IOException`) must be declared or caught per Java compiler rules; **unchecked exceptions** (such as `IllegalArgumentException`) need not be declared in `throws`. This is a language-mechanism difference, **not the sole criterion** for choosing how to represent errors. Exception design should match the caller's ability to handle errors and the API's style.

Several principles:

- Do not use exceptions for ordinary outcomes when a clear return value is easier to use; yet contract violations may still warrant exceptions.
- Do not catch `Exception` and silently swallow it when the caller needs to know the operation failed.
- Do not collapse all errors into `null` or `false` if doing so erases distinctions between root causes.
- When wrapping exceptions, preserve the original `cause` when helpful for diagnostics, without leaking sensitive details in public messages.
- Do not claim “failure leaves no side effects” unless every execution path is controlled.

## 5. Three Levels of State Guarantees on Exception

In stateful systems, what matters is not only *whether an error is thrown*, but also *the state afterward*.

| Guarantee Level | Meaning | Illustrative Example |
| --- | --- | --- |
| **Basic guarantee** (*preserves invariants*) | Object remains valid and usable even if some state changed | Processing part of a batch before failing; processed items remain valid |
| **Strong guarantee** (*no state change on failure*) | A failed operation has the same effect as never having run, within committed state | Computing all new values before updating the cart; on overflow, cart stays unchanged |
| **No-throw guarantee** | Operation by design allows no exceptions to escape under stated conditions | A simple in-memory operation designed to always complete within valid bounds |

These are **ways to describe guarantee levels**, not mechanisms Java automatically provides for every method. Guarantees must also account for external side effects if the method calls other services.

In real applications, guaranteeing zero exceptions under every condition (e.g., severe JVM errors) may be impossible. Therefore, never promise an absolute guarantee you cannot enforce or verify.

## 6. Complete Java Example: Cart Totals and a Consistent Contract

Suppose a class tracks total amount and total item count in a cart. Example business rules:

- Unit price is in VND and non-negative.
- Added quantity must be **greater than 0**.
- On success, total amount increases by `unitPriceVnd * quantity` and total items increases by `quantity`.
- If arguments are invalid or integer arithmetic overflows, **both state fields remain unchanged**.
- Accessor methods on the same object are synchronized to avoid interleaving between additions and reads.

### 6.1. A Pattern Prone to Corrupt State

```java
public long addItem(long unitPriceVnd, int quantity) {
    totalItems += quantity;
    totalVnd += unitPriceVnd * quantity;
    return totalVnd;
}
```

This snippet fails to check negative inputs, can silently overflow integers, and increments `totalItems` even if price computation fails. It lacks a clear failure-path contract.

### 6.2. Compute and Validate First, Update Afterward

```java
public final class CartTotals {
    private long totalVnd;
    private int totalItems;

    /**
     * Adds an item group and returns the new total amount (VND).
     *
     * <p>On success, total amount and item count increase accordingly.
     * If this method throws one of the documented exceptions, both state
     * fields remain unchanged.</p>
     *
     * @param unitPriceVnd non-negative unit price in VND
     * @param quantity number of items to add, must be greater than 0
     * @return new total amount after successful addition
     * @throws IllegalArgumentException if unit price is negative or quantity is non-positive
     * @throws ArithmeticException if multiplication or addition overflows integer bounds
     */
    public synchronized long addItem(long unitPriceVnd, int quantity) {
        if (unitPriceVnd < 0L || quantity <= 0) {
            throw new IllegalArgumentException("Invalid price or quantity");
        }

        long lineTotalVnd = Math.multiplyExact(unitPriceVnd, (long) quantity);
        long updatedTotalVnd = Math.addExact(totalVnd, lineTotalVnd);
        int updatedTotalItems = Math.addExact(totalItems, quantity);

        // Update only after all calculations succeed.
        totalVnd = updatedTotalVnd;
        totalItems = updatedTotalItems;
        return updatedTotalVnd;
    }

    public synchronized long getTotalVnd() {
        return totalVnd;
    }

    public synchronized int getTotalItems() {
        return totalItems;
    }
}
```

Why is this example easier to verify against its contract?

1. **Clear return value:** `addItem(...)` returns the new total after success, not the unit price or single line total.
2. **Bounded side effects:** only `totalVnd` and `totalItems` change. No database writes or external calls occur in this example.
3. **Intentional exceptions:** `IllegalArgumentException` for invalid arguments and `ArithmeticException` when overflow is caught via `Math.multiplyExact` / `Math.addExact`.
4. **No state mutation on failure:** all three calculations complete before the two assignments; no ordinary exceptions are expected during primitive field assignments.
5. **Invariants preserved:** starting from 0 and updating only through this method, total amount and item count stay non-negative; overflow checks prevent wraparound to negative values.
6. **Consistent synchronization:** `synchronized` guards calls on the same `CartTotals` instance so additions and reads cannot interleave to observe half-updated state.

Understand the exact scope of this guarantee: the example performs no network transactions, mutates no external state, and does not handle multiple carts across multiple processes. `synchronized` on a Java object **does not replace** database transactions or distributed synchronization.

### 6.3. Scenarios to Test

| Scenario | Result | State |
| --- | --- | --- |
| Add 3 items at 15,000 VND each | Returns 45,000 VND | `totalVnd = 45000`, `totalItems = 3` |
| Then add 2 items at 5,000 VND each | Returns 55,000 VND | `totalVnd = 55000`, `totalItems = 5` |
| Negative unit price | `IllegalArgumentException` | Unchanged |
| Zero quantity | `IllegalArgumentException` | Unchanged |
| Multiplication or addition overflow | `ArithmeticException` | Unchanged |

Example JUnit 5 tests:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class CartTotalsTest {
    @Test
    void successfulAddReturnsNewTotalAndUpdatesBothFields() {
        CartTotals cart = new CartTotals();

        assertEquals(45_000L, cart.addItem(15_000L, 3));
        assertEquals(55_000L, cart.addItem(5_000L, 2));
        assertEquals(55_000L, cart.getTotalVnd());
        assertEquals(5, cart.getTotalItems());
    }

    @Test
    void invalidQuantityThrowsAndKeepsState() {
        CartTotals cart = new CartTotals();
        cart.addItem(10_000L, 2);

        assertThrows(IllegalArgumentException.class,
                () -> cart.addItem(500L, 0));

        assertEquals(20_000L, cart.getTotalVnd());
        assertEquals(2, cart.getTotalItems());
    }

    @Test
    void overflowingAdditionThrowsAndKeepsState() {
        CartTotals cart = new CartTotals();
        cart.addItem(Long.MAX_VALUE, 1);

        assertThrows(ArithmeticException.class,
                () -> cart.addItem(1L, 1));

        assertEquals(Long.MAX_VALUE, cart.getTotalVnd());
        assertEquals(1, cart.getTotalItems());
    }
}
```

These tests verify **success results**, **exceptions**, and **post-exception state**. They are representative examples and do not prove every scenario. In a real project, also evaluate concurrency requirements, business quantity caps, and other consumers of the class.

## 7. Exceptions After Side Effects: Multi-System Interactions

Consider this simplified flow:

```java
paymentGateway.charge(orderId, payableVnd);
orderRepository.markPaid(orderId);
```

If `charge(...)` succeeds yet `markPaid(...)` throws an exception, the enclosing method may fail even though **money was already charged**. If `charge(...)` times out, the caller cannot even be sure whether the payment gateway processed the request.

Therefore, a payment operation's contract must state clearly:

- Does “success” mean money was charged, the order was marked paid, or both?
- If the method throws an exception, could money already have been charged?
- Can retrying with the same `orderId` and idempotency key create a duplicate charge?
- When payment status and order status diverge, what is the reconciliation and recovery mechanism?

Wrapping both statements in a `try/catch` does not make them an atomic transaction. Nor does a database transaction automatically roll back effects already committed at an external payment gateway. Depending on the system, **idempotency keys, durable state recording, reconciliation, controlled retries, or compensating actions** may be required; all must be designed around real protocols and risks.

For APIs with external side effects, you sometimes cannot promise “throwing an exception means nothing happened.” **An honest contract about uncertain state** helps callers choose safer recovery steps than a false promise.

## 8. Documenting Contracts for Java Methods

A practical contract may appear in Javadoc, API specs, business specifications, or tests. What matters is keeping those sources consistent.

When writing Javadoc, you can structure it as:

```java
/**
 * Calculates the payable amount after discount, in VND.
 *
 * <p>Valid when subtotalVnd >= 0 and 0 <= discountVnd <= subtotalVnd.
 * Mutates no state.</p>
 *
 * @param subtotalVnd merchandise subtotal before the discount under consideration
 * @param discountVnd discount amount applied
 * @return subtotalVnd - discountVnd, within [0, subtotalVnd]
 * @throws IllegalArgumentException if inputs are invalid
 */
public static long calculatePayableVnd(long subtotalVnd, long discountVnd) {
    if (subtotalVnd < 0 || discountVnd < 0 || discountVnd > subtotalVnd) {
        throw new IllegalArgumentException("Invalid subtotal or discount");
    }
    return subtotalVnd - discountVnd;
}
```

Ensure the documentation **promises only what the code actually does**. If a method begins writing data, switches from returning `null` to `Optional`, or changes exception types, that can be a breaking contract change for callers. When modifying public APIs, review call sites and compatibility rules before release.

Documentation need not be long for an obvious method. Yet the higher the risk or the harder failure behavior is to infer, the more clearly results and side effects should be stated.

## 9. Contract-Driven Correctness Testing

A solid test strategy derives from **what is promised**, rather than writing checks merely based on how the implementation works.

| Contract Part | Testing Question | Example |
| --- | --- | --- |
| Preconditions | Are valid and invalid inputs handled as documented? | Quantity 0 is rejected |
| Result | Do return values have the right meaning, units, and range? | New total = old total + line total |
| Side effects | Which exact states change? | Both item count and total amount increase |
| Exceptions | Are exception type and trigger conditions accurate? | Overflow throws `ArithmeticException` |
| Failure state | Is the promised guarantee preserved? | On overflow, cart stays unchanged |
| Invariants | Do core conditions hold after every operation? | No negative total amount or item count |
| Interactions | Do other systems observe consistent outcomes? | Charged amount matches amount saved on order |

Test boundary cases (0, exact threshold, one unit over), state transitions, abnormal inputs, and dependency failures where relevant. For environment-dependent behavior, state the scope of evidence: a unit test does not prove atomicity of cross-service transactions.

### Testing Invariants Across Operation Sequences

Beyond testing each method in isolation, run valid operation sequences and check invariants after every step. For example, total item count in `CartTotals` must never decrease during additions alone; total amount is non-negative and non-decreasing whenever all unit prices are non-negative. Such properties are valuable when scenario combinations exceed a fixed list of examples.

## 10. Common Misconceptions and Design Mistakes

### “Returning the right result means the method is right”

Not enough. An operation can return the right amount while writing duplicate payment records or leaving the object in an inconsistent state.

### “Throwing an exception means nothing happened”

Only true when the contract actually guarantees it. A network call may succeed on the receiver before the sender times out.

### “Catching all exceptions and returning a default value makes the API easy to use”

This conflates errors with valid results. Returning `0` after a pricing error, for instance, can be mistaken for a free order. Keep failure states callers must handle distinguishable.

### “No need to document side effects because the method name is clear enough”

A name like `saveOrder()` hints at persistence, yet says nothing about whether it emits events, reserves stock, or can partially write on failure. Callers need contracts for meaningful effects.

### “Changing an exception type is just an internal refactor”

Callers may rely on exception types to display messages, retry, or roll back. Changing error reporting can break the contract even when success results stay identical.

### “The stricter the contract, the better”

Contracts should be precise without promising unnecessary implementation details. If an API promises element ordering when business logic does not require it, changing data structures later becomes a breaking change. Commit only to guarantees callers need in order to use the API correctly.

## 11. Exercise: Spotting Contract Violations

Suppose a digital wallet maintains a non-negative balance. A withdrawal method is written as:

```java
long withdraw(long amountVnd) {
    balanceVnd -= amountVnd;
    if (balanceVnd < 0) {
        throw new IllegalStateException("Insufficient balance");
    }
    return balanceVnd;
}
```

Analyze:

1. When `amountVnd > balanceVnd` before the call, the method throws an exception—yet how was state modified?
2. If `amountVnd` is negative, what does subtraction do? What should the contract specify?
3. If `long` subtraction overflows, is behavior still correct?
4. Rewrite it to **validate before updating**; specify the exception types for invalid amount and insufficient balance.
5. Write three test groups: success, invalid input, and insufficient balance. In both error cases, assert the balance remains unchanged.

Assume sequential single-object access for this exercise. If multi-threading or database-backed balances are supported, add concurrency contracts and ensure atomic updates appropriate to that system.

One possible contract statement:

> Given `amountVnd > 0` and `balanceVnd >= amountVnd`, the operation returns the new balance and deducts the amount exactly once. For non-positive amounts, it throws `IllegalArgumentException`; for insufficient balance, it throws `IllegalStateException`. In both failure cases, the balance remains unchanged.

Through this exercise, separate three questions: **what is returned on success**, **what changes**, and **what still holds on failure**. These three aspects must be verified together.

## Key Takeaways

Correctness of a method is conformance to its **entire observable contract**: preconditions, results, side effects, exceptions, invariants, and failure guarantees. Write contracts clearly enough for callers to use properly, reviewers to verify against, and tests to prove critical behaviors. Whenever changing code, check both **what the code returns and what the code did**.
