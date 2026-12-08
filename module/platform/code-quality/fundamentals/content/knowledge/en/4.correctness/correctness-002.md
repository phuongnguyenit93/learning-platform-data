# Preconditions, Postconditions, and Invariants

A Java method can compile cleanly, pass a few test cases, and still be wrong: it accepts invalid input data, returns results that violate rules, or corrupts shared state. To evaluate **correctness**, we need to express precisely what must hold **before**, **after**, and **throughout** processing.

In the **CODE_QUALITY_FUNDAMENTALS** module, the three concepts of **precondition**, **postcondition**, and **invariant** help turn requirements from general prose descriptions into constraints that can be reasoned about, tested, and maintained. They also support the broader goal of code quality: software that is reliable, understandable, and easy to change as business logic evolves.

## 1. The Behavioral Contract of a Piece of Code

Consider the `reserve(3)` method on an inventory management object. For the result to be correct, we might require:

- **Before calling:** the reserved quantity is greater than 0 and does not exceed available stock.
- **After a successful call:** available stock decreases by exactly 3, and reserved stock increases by exactly 3.
- **Always true in valid states:** the sum of available stock and reserved stock equals the managed total inventory; quantities are non-negative.

That is a **behavioral contract** (*contract*): conditions that both the code and the caller can rely on to coordinate properly. Instead of merely saying “this method runs fine,” we can ask concrete verification questions.

| Concept | Meaning | Inventory Example | When to Check? |
| --- | --- | --- | --- |
| **Precondition** `P` | What must hold for the operation to be permitted | `quantity > 0` and `quantity <= available` | At input boundaries, before mutating state |
| **Postcondition** `Q` | What must hold when the operation completes successfully | `available = old(available) - quantity` | After the operation succeeds |
| **Invariant** `I` | Property that must be preserved at specified states | `available >= 0`, `reserved >= 0`, `available + reserved = total` | After initialization and at public operation boundaries; or at each loop iteration depending on invariant type |

The notation `old(x)` in the table denotes the value of `x` **immediately before the operation**, not a built-in Java function. Using the old value lets a postcondition state the exact change rather than merely checking that the final result looks plausible.

### 1.1. How to Read a Hoare Triple

In program reasoning, one way to express a contract is a **Hoare triple**:

```text
{ P }  C  { Q }
```

Here `P` is the precondition, `C` is a statement or code block, and `Q` is the postcondition. It reads: **if `P` holds before executing `C`, then when `C` terminates normally, `Q` must hold**. This expresses *partial correctness*. To assert *total correctness*, one must additionally prove that the program terminates.

Small example:

```text
P: amount > 0 and balance >= amount
C: balance = balance - amount
Q: balance = old(balance) - amount and balance >= 0
```

The notation clarifies the meaning of an operation, but **does not automatically prove** the code is correct. You must still examine whether arithmetic can overflow, whether state can be modified concurrently by other actors, and whether the implementation actually preserves the stated conditions.

## 2. Preconditions: When Is a Call Valid?

A precondition defines the **permitted input domain and state** of an operation. Depending on the API contract, it may cover:

1. **Data type and presence:** references must not be `null`, strings must not be blank, objects must have valid structure.
2. **Value ranges:** quantities must be positive; indices within bounds; start date not after end date.
3. **Current state:** an order can only be paid when in an allowed state; cannot release more stock than is currently reserved.
4. **Environmental conditions:** write operations require appropriate permissions or an active transaction.

For the same calculation, these constraints can lead to different behaviors. For example:

```java
static int percentOf(int part, int whole) {
    if (whole <= 0) {
        throw new IllegalArgumentException("whole must be positive");
    }
    if (part < 0 || part > whole) {
        throw new IllegalArgumentException("part must be in [0, whole]");
    }
    return (int) ((100L * part) / whole);
}
```

**Illustrative contract:** `whole > 0` and `0 <= part <= whole`; when called validly, the result is an integer percentage rounded down in the range 0–100. Casting the multiplication to `long` beforehand prevents `int` overflow in this multiplication. If business rules require a different rounding mode or decimal places, the postcondition must change accordingly.

### 2.1. What to Do When a Precondition Is Violated?

A good contract clearly states the behavior for invalid input, especially at public APIs or trust boundaries:

- **Reject and throw an error:** e.g., throw `IllegalArgumentException` when quantity is not positive.
- **Return a domain outcome:** e.g., an “insufficient stock” result if this is an expected scenario the caller must handle.
- **Guarantee no state mutation on failure:** especially essential for state-updating operations.

Do not silently fix invalid data (such as clamping a negative number to 0) unless the contract explicitly specifies that normalization. Checking preconditions as close as possible to the start of state mutation helps clarify responsibility boundaries.

**Important distinction:** checking inputs with `if` and throwing an exception is a way of *enforcing the contract at runtime*. A precondition is a logical rule; it exists even if there is no corresponding check statement in code.

## 3. Postconditions: What Is Guaranteed Upon Success?

A postcondition describes the outcome the caller can rely on **after the operation succeeds**. It can specify return values, state changes, and what must remain unchanged.

For example, for moving `quantity` items from “available” to “reserved,” assuming preconditions hold:

```text
available_after = available_before - quantity
reserved_after  = reserved_before  + quantity
total_after     = total_before
```

These three lines are stronger than saying “quantities after the operation are valid”: they specify the *exact delta* and *which property does not change*. Constraints stating what stays unchanged are often called a **frame condition**, because they bound the operation's scope of effect.

When writing postconditions, consider at least:

| Question | Example to Clarify |
| --- | --- |
| What is the correct result? | Which rate table and rounding rule apply to the returned shipping fee? |
| Which components may change? | Only `available` and `reserved`; `total` remains unchanged |
| Are boundary cases defined? | Should reserving **exactly** all available stock succeed or fail? |
| Are there side effects on failure? | Must not subtract stock before throwing an exception |
| Are there external effects? | Are database writes or event emissions within the same transaction? |

A success postcondition **does not automatically apply** to calls that throw exceptions. If the system also requires state to remain unchanged on error, document that as a separate failure-path guarantee and test it explicitly.

## 4. Invariants: Conditions That Must Not Be Broken

A **class/object invariant** describes properties that must hold in the observable state of a valid object. For example, for inventory:

```text
I1: available >= 0
I2: reserved >= 0
I3: available + reserved = total
I4: total >= 0 and total is immutable after initialization
```

If just one method forgets to increment `reserved` while decrementing `available`, invariant `I3` is broken. The system may not fail immediately, yet subsequent calculations will rely on inconsistent data.

To preserve invariants, an object should **control all paths of state mutation**: hide fields, initialize validly, update through validated methods, and avoid exposing references that allow direct mutation of internal structures.

Not every invariant must hold **after every single line of code**. Inside an internal operation, temporary intermediate states may exist as long as they cannot be observed illicitly and the invariant is restored when the operation completes normally. For data shared across multiple threads, this requirement also involves synchronization, atomicity, and transaction boundaries.

A **loop invariant** is a related but distinct concept: it must hold **before each evaluation of the loop condition**. It helps reason about why loop iterations accumulate the correct result; it is not necessarily an invariant of the enclosing object.

## 5. End-to-End Java Example: Reserving and Releasing Stock

Consider a class managing the inventory of **a single product SKU in memory**, with three fields:

- `total`: stock quantity managed within this object's scope, fixed at initialization.
- `available`: quantity still available to reserve.
- `reserved`: quantity reserved and not yet released.

This is a bounded teaching model: it does not represent restocking, selling reserved stock, multiple physical warehouses, or database persistence. The rules below apply only within this model's scope.

### 5.1. Defining the Contract Before Writing Code

| Operation | Precondition for Success | Success Postcondition | When Conditions Are Violated |
| --- | --- | --- | --- |
| `new Stock(total)` | `total >= 0` | `available = total`; `reserved = 0` | Reject negative number |
| `reserve(q)` | `q > 0` and `q <= available` | `available' = available - q`; `reserved' = reserved + q` | Throw error, state unchanged |
| `release(q)` | `q > 0` and `q <= reserved` | `available' = available + q`; `reserved' = reserved - q` | Throw error, state unchanged |
| Read methods | Object validly initialized | Return snapshot of current value, no mutation | No failure branch expected in model |

The primes `available'`, `reserved'` denote values after the operation. For every successful operation, invariants `I1–I4` from the previous section must continue to hold.

### 5.2. Implementation with Condition Checks

```java
public final class Stock {
    private final int total;
    private int available;
    private int reserved;

    public Stock(int total) {
        if (total < 0) {
            throw new IllegalArgumentException("total must not be negative");
        }
        this.total = total;
        this.available = total;
        this.reserved = 0;
    }

    public synchronized void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        if (quantity > available) {
            throw new IllegalStateException("not enough available stock");
        }

        available -= quantity;
        reserved += quantity;
    }

    public synchronized void release(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        if (quantity > reserved) {
            throw new IllegalStateException("not enough reserved stock");
        }

        reserved -= quantity;
        available += quantity;
    }

    public synchronized int available() {
        return available;
    }

    public synchronized int reserved() {
        return reserved;
    }

    public int total() {
        return total;
    }
}
```

Decisions in the code follow directly from the contract:

1. **Initialization:** `total >= 0` with `available = total` and `reserved = 0`, so the sum is preserved from the start.
2. **Validate before mutating:** every error case throws an exception before updating any field; thus, the failure path does not alter stock.
3. **Reserving:** because `quantity <= available`, subtraction never produces a negative number. Also `reserved + quantity <= total`, so addition cannot overflow `int` when starting from a valid state.
4. **Releasing:** because `quantity <= reserved`, subtraction never produces a negative number. Likewise, `available + quantity <= total`.
5. **Synchronization:** `synchronized` ensures operations on **the same `Stock` instance** execute sequentially and readers observe values consistent with those updates.

This class **does not guarantee atomicity across multiple processes, multiple objects, or database records**. If stock represents real data in a multi-server system, you must design transaction boundaries, locking, or conditional updates at the data store. Preserving an invariant in the Java layer alone is insufficient to guarantee system-wide correctness.

### 5.3. Short Proof of Invariant Preservation

Assume before calling `reserve(q)`, we have:

```text
available >= 0, reserved >= 0
available + reserved = total
0 < q <= available
```

After updating:

```text
available' = available - q >= 0
reserved'  = reserved + q  >= 0

available' + reserved'
  = (available - q) + (reserved + q)
  = available + reserved
  = total
```

Thus the invariants still hold. The reasoning for `release(q)` is analogous when `0 < q <= reserved`. The key point is that **both the precondition and the update operations are necessary**: omitting the `q <= available` check or forgetting to update `reserved` breaks this proof.

### 5.4. Testing the Contract with JUnit 5

The tests below use JUnit Jupiter (`org.junit.jupiter.api`) and assume `Stock` is in the same package as `StockTest`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class StockTest {
    @Test
    void constructorEstablishesInvariant() {
        Stock stock = new Stock(10);
        assertEquals(10, stock.total());
        assertEquals(10, stock.available());
        assertEquals(0, stock.reserved());
    }

    @Test
    void canReserveExactlyAllAvailableItems() {
        Stock stock = new Stock(10);
        stock.reserve(10);
        assertEquals(0, stock.available());
        assertEquals(10, stock.reserved());
        assertEquals(stock.total(), stock.available() + stock.reserved());
    }

    @Test
    void releaseMovesItemsBackToAvailable() {
        Stock stock = new Stock(10);
        stock.reserve(6);
        stock.release(4);
        assertEquals(8, stock.available());
        assertEquals(2, stock.reserved());
        assertEquals(10, stock.available() + stock.reserved());
    }

    @Test
    void invalidReservationLeavesStateUnchanged() {
        Stock stock = new Stock(5);
        assertThrows(IllegalStateException.class, () -> stock.reserve(6));
        assertEquals(5, stock.available());
        assertEquals(0, stock.reserved());
        assertEquals(5, stock.total());
    }

    @Test
    void invalidReleaseLeavesStateUnchanged() {
        Stock stock = new Stock(5);
        stock.reserve(2);
        assertThrows(IllegalStateException.class, () -> stock.release(3));
        assertEquals(3, stock.available());
        assertEquals(2, stock.reserved());
    }

    @Test
    void rejectsNonPositiveQuantityAndNegativeTotal() {
        Stock stock = new Stock(5);
        assertThrows(IllegalArgumentException.class, () -> stock.reserve(0));
        assertThrows(IllegalArgumentException.class, () -> stock.release(-1));
        assertThrows(IllegalArgumentException.class, () -> new Stock(-1));
        assertEquals(5, stock.available());
        assertEquals(0, stock.reserved());
    }
}
```

The test suite focuses on **the exact boundary equal to available stock**, normal paths, invalid input conditions, and the guarantee of **no state change upon rejection**. These tests support verification; they do not prove all operation sequences or all concurrency scenarios. For production code, property-based testing can be added to generate many valid `reserve/release` sequences and verify `available + reserved == total` after every step.

## 6. Loop Invariants: Reasoning Step by Step to the Final Result

Invariants do not apply only to stateful objects. Consider a method summing non-negative integers:

```java
import java.util.Objects;

public class QuantityMath {
    public static long sumNonNegative(int[] values) {
        Objects.requireNonNull(values, "values");
        long sum = 0;

        for (int i = 0; i < values.length; i++) {
            if (values[i] < 0) {
                throw new IllegalArgumentException("negative quantity");
            }
            sum += values[i];
        }
        return sum;
    }
}
```

**Success contract:** `values != null`, all elements are non-negative; the returned result equals the sum of the elements. If an element is negative, the method throws an exception; if `values == null`, it throws `NullPointerException`. Using `long` ensures the sum of `int` elements does not overflow across any array length representable in Java.

We choose a loop invariant at the start of each iteration:

```text
0 <= i <= values.length
sum = values[0] + values[1] + ... + values[i - 1]
```

Three parts of the argument:

1. **Initialization:** when `i = 0`, no elements have been added yet; `sum = 0` is the sum of the empty prefix.
2. **Maintenance:** if the invariant holds at the start of iteration `i`, adding `values[i]` and incrementing `i` makes `sum` equal to the sum of the first `i + 1` elements. For valid inputs, no exception interrupts the success path.
3. **Termination:** when `i == values.length`, the invariant implies `sum` equals the sum of the entire array, satisfying the postcondition.

In addition, the quantity `values.length - i` is a non-negative integer that decreases after each iteration, which explains why the loop terminates for a finite array input. That is the additional step moving from partial correctness to total correctness.

## 7. Turning Contracts into Tests and Code Reviews

To avoid testing only the “happy path,” you can use the following matrix when receiving a requirement:

| Condition Type | Testing Question | Example |
| --- | --- | --- |
| Valid precondition | Are valid boundary values accepted? | `reserve(available)` must succeed |
| Invalid precondition | Is it rejected cleanly without mutating state? | `reserve(available + 1)` is rejected |
| Postcondition | Are the result and exact delta correct? | Reserving 3 decreases `available` by 3 and increases `reserved` by 3 |
| Frame condition | Were any out-of-scope properties modified? | `total` stays unchanged |
| Invariant | Do relationships between fields hold across sequences of operations? | `available + reserved == total` after multiple reserve/release calls |
| Failure cases | At which step can failure occur; is there a partial update? | Insufficient-stock operation does not lose items |
| Concurrency | Can multiple actors observe or update state against the rules? | Two concurrent reservations must not exceed total stock |

In code reviews, ask the author to briefly state: **the contract before the change**, **the contract to preserve**, and **verification evidence**. When adding new business rules, update the contract first, then adjust code and tests to match the same definition.

### Tools and Their Limits

- **`if` + exceptions** are useful at API boundaries to enforce preconditions and describe errors clearly.
- **JUnit** checks selected cases; parameterized tests and property-based tests broaden scenario coverage.
- **Java `assert`** is suitable for checking internal assumptions during development, but is typically disabled unless `-ea` is passed. Do not use `assert` as the sole mechanism protecting inputs or business rules in production.
- **Static analysis, type systems, and data type design** can rule out some invalid states; they do not by themselves replace business constraints or verifying actual runtime behavior.
- **Concurrency and transaction tests** are necessary when invariants depend on multiple actors. An object's local contract does not automatically cover the entire system.

## 8. Common Conceptual Pitfalls

| Misconception | Consequence | Correction |
| --- | --- | --- |
| “No exception thrown means the result is right.” | Output can be wrong while still having a valid type | Define postconditions with exact values and relationships |
| “Validating inputs is enough.” | Update logic can still break invariants | Verify both postconditions and post-operation state |
| “Invariants must hold on every single line of code.” | Confuses temporary internal states with observable state | Define clear boundaries where invariants must hold; ensure proper atomicity |
| “100% test coverage proves the contract.” | Can still miss boundary values, operation sequences, or concurrent interactions | Derive tests from every clause of the contract |
| “`assert` will always guard inputs.” | Assertions are not executed in many runtime configurations | Use explicit checks for conditions that must be enforced in production |
| “Using `int` is always safe because the type matches.” | Intermediate calculations can overflow | Check value ranges, operation order, wider types, or checked arithmetic |

## 9. Practice Exercise

A system has a `Wallet` object managing a balance in the smallest currency unit. It supports `deposit(amount)` and `withdraw(amount)`. Requirements: balance is non-negative; cannot withdraw more than the balance; must not produce a balance exceeding the data type's range.

Complete these steps yourself:

1. Write the **preconditions** for both operations (mind positive amounts, current balance, and overflow risk on deposit).
2. Write the success **postconditions** using `old(balance)`; specify the state when a call is rejected.
3. Identify the **invariants** that must hold after creating a wallet and after every public operation.
4. Propose boundary test cases: `amount = 0`, `amount = balance`, `amount > balance`, balance near type limits, and consecutive deposit/withdraw sequences.
5. Explain what is still missing if the wallet is updated concurrently from multiple services.

**Reference hint:** For `withdraw(amount)`, if it returns successfully then `amount > 0`, `amount <= old(balance)`, `balance = old(balance) - amount`, and `balance >= 0`. For `deposit(amount)`, you must ensure addition does not exceed the maximum value before writing—for example checking `amount <= Long.MAX_VALUE - balance` when both are non-negative and using `long`. In a distributed system, a transaction mechanism or conditional update at the data store is needed to protect the invariant across multiple actors.

## 10. Key Takeaways

**Preconditions** answer “when may it be called?”, **postconditions** answer “when it succeeds, what exactly is true?”, and **invariants** answer “what must always be preserved at the defined boundaries?”.

Together, the three concepts form a practical workflow: state the rules first, choose a design that prevents invalid states, test boundaries and failure paths, and use tests and reasoning to confirm the code fulfills its contract. When constraints are stated explicitly, maintainers can change implementations more safely because they know what may change and what must be preserved.
