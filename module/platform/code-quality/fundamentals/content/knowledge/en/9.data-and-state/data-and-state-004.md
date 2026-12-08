# Object Ownership and Shared References

A method that calculates a shopping cart's total might return the right result during testing, yet later the total changes even though nobody called an "update cart" method. Sometimes the cause is not in the pricing algorithm, but in the fact that **two components both hold a reference to the same mutable object**. One component modifies the data, and the other observes an unexpected change.

In the **Data and State** chapter of `CODE_QUALITY_FUNDAMENTALS`, we study **object ownership** and **shared references**. This topic helps answer an important code quality question: *Who has the right to change state, and which components need to know when state changes?* Clarifying ownership makes code more **reliable, understandable, and easy to change**.

After this lesson, you can identify *aliasing* situations, distinguish sharing a reference from sharing mutable state, apply defensive copying in Java, understand the limits of `final` and `record`, and evaluate options when data must be shared across threads.

## 1. Objects, References, and Ownership

In Java, an object-typed variable holds a **reference value** pointing to an object (or `null`). Two different variables can hold references to **the exact same object**:

```java
import java.util.ArrayList;
import java.util.List;

List<String> first = new ArrayList<>();
first.add("SKU-001");

List<String> second = first;
second.add("SKU-002");

System.out.println(first);  // [SKU-001, SKU-002]
```

The line `second = first` does not create a new list. It copies the **reference value**, so both `first` and `second` point to one `ArrayList`. Calling `second.add(...)` mutates the shared list's state, and `first` sees that change.

The phenomenon where multiple access paths point to the same object is called **aliasing**. Aliasing itself is not a bug. Problems arise when the shared object is **mutable** and the parties lack a clear contract about mutation rights, timing, or coordination.

```mermaid
flowchart TD
    A["first (reference)"] --> L["Shared ArrayList"]
    B["second (reference)"] --> L
    L --> C["SKU-001"]
    L --> D["SKU-002"]
```

**Ownership** in software design is the convention determining **which component is responsible for managing an object's lifecycle, state, and valid changes**. Java has no compiler-enforced static ownership checker like some other languages; therefore, ownership boundaries in Java are typically expressed through encapsulation, APIs, immutable types, data copying, tests, and team conventions.

An object can be **read** in many places, yet only one component should be the **authoritative source** of business changes to it, unless an explicitly designed coordination mechanism exists.

### Distinguishing Related Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **Reference** | A value used to access an object | Variable `List<String> cart` |
| **Aliasing** | Multiple references accessing the same object | `second = first` |
| **Mutable state** | Object state that can change after creation | `ArrayList.add()`, mutating object fields |
| **Ownership** | Responsibility and control over an object's state/lifecycle | `OrderDraft` controls its internal list of order lines |
| **Defensive copy** | Copying on input/output to avoid unintended sharing of mutable state | `List.copyOf(input)` with immutable elements |
| **Immutable object** | Observable state does not change after creation | `String`, a value type composed solely of immutable data |
| **Thread safety** | Behavior remains correct when multiple threads access under contract | State is synchronized or unmodifiable |

**Immutability** and **thread safety** are related but not synonymous: an immutable object, properly constructed and safely published, is generally easier to share safely; a mutable object can still be shared if every access path is consistently synchronized.

## 2. Why Can Sharing References Cause Unpredictable Bugs?

Suppose the checkout component creates an object holding order lines and computes the total. If it keeps the list supplied from outside as-is, another component can alter the data through the original reference.

Simple example:

```java
import java.util.List;

record CartLine(String sku, int quantity, long unitPriceVnd) {}

final class UnsafeOrderDraft {
    private final List<CartLine> lines;

    UnsafeOrderDraft(List<CartLine> lines) {
        this.lines = lines;
    }

    List<CartLine> lines() {
        return lines;
    }

    long totalVnd() {
        long total = 0L;
        for (CartLine line : lines) {
            long lineTotal =
                    Math.multiplyExact(line.quantity(), line.unitPriceVnd());
            total = Math.addExact(total, lineTotal);
        }
        return total;
    }
}
```

This snippet illustrates an **ownership boundary flaw** and does not yet validate inputs fully. `Math.multiplyExact` and `Math.addExact` detect integer overflow in the monetary calculation; they do not stop data from being modified elsewhere.

Look at the calling code:

```java
import java.util.ArrayList;
import java.util.List;

List<CartLine> input = new ArrayList<>();
input.add(new CartLine("SKU-A", 1, 100_000L));

UnsafeOrderDraft draft = new UnsafeOrderDraft(input);
System.out.println(draft.totalVnd());  // 100000

input.add(new CartLine("SKU-B", 1, 50_000L));
System.out.println(draft.totalVnd());  // 150000
```

Nobody called an update method on `draft`, yet the total changed because `draft.lines` and `input` refer to the same list. Callers could even wipe data via `draft.lines().clear()`.

These are **two paths that leak mutability**:

1. **Leak on input:** The constructor keeps the caller-managed mutable list directly.
2. **Leak on output:** The getter returns a reference to the internal mutable list.

Possible consequences include unstable totals, state modified without passing business checks, call-order-dependent tests, and difficulty identifying *who* caused a change.

**Common pitfall:** `private final List<CartLine> lines` only prevents reassigning the **`lines` field** after construction. It does **not** make the `ArrayList` immutable.

## 3. Redesigning: One Object Owns the Order State

If an order draft is expected to be a **snapshot** of data at creation time, the constructor should accept the input and store a version the caller cannot alter through the old reference.

In Java 17, we can use a `record` for an order line containing entirely immutable values, then use `List.copyOf` to produce an unmodifiable list.

```java
import java.util.List;
import java.util.Objects;

record CartLine(String sku, int quantity, long unitPriceVnd) {
    CartLine {
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank() || quantity <= 0 || unitPriceVnd < 0) {
            throw new IllegalArgumentException("Invalid cart line");
        }
    }
}

final class OrderDraft {
    private final List<CartLine> lines;

    OrderDraft(List<CartLine> lines) {
        Objects.requireNonNull(lines, "lines");
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Cart must not be empty");
        }

        // CartLine contains only String and primitive values, so each element
        // has no mutable state requiring extra copying.
        this.lines = List.copyOf(lines);
    }

    List<CartLine> lines() {
        return lines;
    }

    long totalVnd() {
        long total = 0L;
        for (CartLine line : lines) {
            long lineTotal = Math.multiplyExact(
                    (long) line.quantity(), line.unitPriceVnd());
            total = Math.addExact(total, lineTotal);
        }
        return total;
    }
}
```

The code above is a **replacement version** for the `UnsafeOrderDraft` example: the two `CartLine` definitions must not be placed in the same package when compiling. `record` requires Java 16 or later, and the examples use Java 17.

There are three key points:

- **Copying at the input boundary:** `List.copyOf(lines)` creates an unmodifiable list matching the contents at creation time. Modifying the caller's original mutable list afterward does not alter `OrderDraft`'s list.
- **Returning no mutable access path:** The getter returns a list that does not support `add`, `remove`, or `set`. No extra copy in the getter is needed in this specific case, because both the list and each `CartLine` have immutable state.
- **Validating business invariants:** Each `CartLine` has a valid SKU, positive quantity, and non-negative unit price; `OrderDraft` requires a non-empty list. Callers cannot bypass these checks by mutating elements after creation.

`List.copyOf` rejects `null` elements with `NullPointerException`. It may reuse a list that is already unmodifiable rather than always allocating another `List`; **the guarantee to rely on is that list contents cannot be changed through a mutable source**, not that two variables have different memory addresses.

This example chooses data that is **immutable after creation** because it suits a snapshot used in calculations. If the business needs a cart that changes throughout a shopping session, create a component owning a mutable cart with methods like `addItem`, `changeQuantity`, and `removeItem`, then produce an immutable `OrderDraft` when checkout starts. Do not force immutability onto every object at all costs.

### 3.1. Testing Ownership Separation with JUnit 5

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class OrderDraftTest {
    @Test
    void laterChangesToInputDoNotChangeDraft() {
        List<CartLine> input = new ArrayList<>();
        input.add(new CartLine("SKU-A", 1, 100_000L));

        OrderDraft draft = new OrderDraft(input);
        input.add(new CartLine("SKU-B", 1, 50_000L));

        assertEquals(1, draft.lines().size());
        assertEquals(100_000L, draft.totalVnd());
    }

    @Test
    void returnedListCannotBeModified() {
        OrderDraft draft = new OrderDraft(
                List.of(new CartLine("SKU-A", 1, 100_000L)));

        assertThrows(UnsupportedOperationException.class, () ->
                draft.lines().add(new CartLine("SKU-B", 1, 50_000L)));
    }

    @Test
    void invalidLineAndEmptyDraftAreRejected() {
        assertThrows(IllegalArgumentException.class, () ->
                new CartLine("SKU-A", 0, 100_000L));
        assertThrows(IllegalArgumentException.class, () ->
                new OrderDraft(List.of()));
    }
}
```

These tests verify the ownership boundary contract: **mutating the input source cannot mutate the snapshot**, the getter forbids list modification, and invalid data is rejected. They do not yet prove that checkout processes payment, persists the order, or sends notifications properly; those parts require separate tests.

A test for immutability should check **observable behavior** rather than requiring two objects to have different memory addresses. An API may reuse an immutable object and still honor its contract.

## 4. Java Passes Arguments by Value, Including References

A common misconception is that Java "passes objects by reference." The more accurate statement is: **Java always passes arguments by value**. When an argument is a reference, the value copied is the **reference** to the object, so both caller and callee can access the same mutable object.

```java
import java.util.List;
import java.util.ArrayList;

static void addItem(List<String> items) {
    items.add("SKU-B");
}

static void replaceList(List<String> items) {
    items = new ArrayList<>();
    items.add("ONLY-LOCAL");
}
```

If the caller holds `List<String> cart = new ArrayList<>(List.of("SKU-A"))`:

- Calling `addItem(cart)` gives `cart` an added `"SKU-B"`, because the method mutates **the referenced object**.
- Calling `replaceList(cart)` does not change the caller's `cart` variable, because the method only **reassigns its local copy of the parameter reference**.

This distinction helps when analyzing side effects. Do not merely ask "Does the method return a new value?"; ask **"Does it mutate an object to which the caller also holds a reference?"**.

## 5. Shallow Copies, Deep Copies, and Unmodifiable Lists

Not every "copy" separates ownership to the required degree. In particular, **copying the list structure** and **copying the objects inside it** are two different things.

| Technique | Is the list object independent? | Are inner elements copied? | What to watch out for |
| --- | --- | --- | --- |
| `List<T> alias = original` | No | No | Both variables access the same `List` |
| `new ArrayList<>(original)` | Yes | No | **Shallow** copy: elements still share references |
| `Collections.unmodifiableList(original)` | No; it is a **view** | No | Cannot mutate via view, but edits to `original` show in view |
| `List.copyOf(original)` | List contents isolated from mutable source | No | Unmodifiable list; may reuse an already immutable source |
| Copying each mutable element | Depends on implementation | Yes, if copied thoroughly | Must define which layers need copying |

### 5.1. Why Doesn't a Shallow Copy Protect Mutable Elements?

```java
import java.util.ArrayList;
import java.util.List;

final class MutableLine {
    private int quantity;

    MutableLine(int quantity) {
        this.quantity = quantity;
    }

    int quantity() {
        return quantity;
    }

    void setQuantity(int quantity) {
        this.quantity = quantity;
    }
}

MutableLine line = new MutableLine(1);
List<MutableLine> source = new ArrayList<>(List.of(line));

List<MutableLine> copy = List.copyOf(source);
line.setQuantity(10);

System.out.println(copy.get(0).quantity()); // 10
```

`copy` is structurally unmodifiable, yet **the `MutableLine` element is still a shared object**. Someone holding the `line` reference can change `quantity`, and `copy.get(0)` observes the new value.

If a true snapshot is needed, switch elements to an immutable value type such as `record CartLine(...)`, or create independent copies of each element and any mutable sub-objects the element owns.

**Do not conclude "I used `List.copyOf`, so the entire object graph is immutable."** It only guarantees immutability of **the returned list structure**, plus a snapshot boundary at the list level.

### 5.2. Why Can `Collections.unmodifiableList` Be Surprising?

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A"));
List<String> view = Collections.unmodifiableList(source);

source.add("B");
System.out.println(view); // [A, B]
```

`view.add("C")` throws `UnsupportedOperationException`, yet `view` still reflects changes from `source`. It is a **wrapper that disallows mutation through that access path**, not an independent snapshot.

If the requirement is a snapshot, use `List.copyOf(source)` when elements fit, or `Collections.unmodifiableList(new ArrayList<>(source))` when compatibility with older Java versions is needed (still a shallow copy).

## 6. `final`, `record`, and Arrays: Limits You Need to Know

### 6.1. `final` Protects the Reference Variable, Not Freezing the Object

```java
final List<String> tags = new ArrayList<>();
tags.add("paid");   // Valid: mutates the referenced object.
// tags = new ArrayList<>(); // Invalid: reassigning a final variable.
```

Similarly, a `private final List<String> tags` field only prevents the reference from being reassigned; if it points to an `ArrayList`, the list can still change through methods or other aliases.

### 6.2. `record` Does Not Automatically Provide Deep Immutability

A `record` gives `private final` fields, accessors, and default `equals`, `hashCode`, and `toString`, but if a component is an array or mutable object, the data can still be mutated.

```java
record Scores(int[] values) {}

int[] source = {10, 20};
Scores scores = new Scores(source);

source[0] = 99;
System.out.println(scores.values()[0]); // 99

scores.values()[1] = 88;
```

Here `record` holds a **reference to the array**, and the default accessor returns that exact reference. Because arrays are mutable, both sides can edit it.

If you truly need to own a snapshot of an array, copy it both on **input** and on **output**:

```java
import java.util.Objects;

record SafeScores(int[] values) {
    SafeScores {
        Objects.requireNonNull(values, "values");
        values = values.clone();
    }

    @Override
    public int[] values() {
        return values.clone();
    }
}
```

In a `record`'s **compact canonical constructor**, Java automatically assigns fields from parameters after the constructor body; assigning `values = values.clone()` ensures the field receives the copied array. The `values()` accessor returns a new array so callers cannot obtain and directly mutate the internal array.

**Note:** The integer array in the example holds only primitive values. For an array of mutable objects, `clone()` still creates only a **shallow copy** of the array; consider copying the elements as well.

### 6.3. When Is Copying Unnecessary?

Unconditionally copying everything creates extra allocations and processing overhead. When data is genuinely immutable—such as `String` or a `record` composed purely of immutable values—multiple components can share the object without worrying about mutation.

Some cases suit **borrowing a reference** by convention: short internal operations with clear boundaries that neither retain the reference after the call nor mutate the object. However, Java does not enforce a "do not retain reference" rule; public APIs should express contracts clearly or avoid relying on fragile agreements.

## 7. Ownership and Concurrency: When Multiple Threads Access Together

Shared references become especially critical when **multiple threads** exist. One thread reading while another mutates the same mutable state can cause a **data race**, inconsistent state observation, or broken invariants.

Inventory counter example:

```java
final class UnsafeStock {
    private int available = 1;

    boolean reserveOne() {
        if (available > 0) {
            available--;
            return true;
        }
        return false;
    }
}
```

Two threads calling `reserveOne()` can both read `available > 0` before either decrements the value, and both think they reserved the item. `available--` is a read–compute–write sequence and is **not automatically atomic**. Failures depend on execution scheduling, so running a test a few times without seeing a bug does not prove safety.

If all relevant operations run on **the same instance within the same JVM**, you can synchronize the entire check-and-update step:

```java
final class SynchronizedStock {
    private int available = 1;

    synchronized boolean reserveOne() {
        if (available <= 0) {
            return false;
        }

        available--;
        return true;
    }

    synchronized int available() {
        return available;
    }
}
```

`synchronized` on the two instance methods uses the monitor of **the same object**. When every access path to `available` respects that monitor, the "check stock then decrement" step becomes an operation that two threads cannot interleave on this instance; reads through `available()` are also synchronized.

Yet an important limitation remains: **a single instance's lock in one JVM does not coordinate multiple instances or multiple servers**. If inventory is shared in a database and multiple applications update it, you need transactions, conditional updates, locking, or appropriate contention mechanisms **where the true data is owned**.

### Common Concurrency Confusions

- `volatile int available` provides **visibility** of changes and volatile memory-ordering guarantees, but does **not turn** `if (available > 0) available--` into an atomic operation.
- `ConcurrentHashMap` makes many map operations safer under concurrency; however, a "`get` then `put`" sequence can still be wrong when an atomic operation is needed. Where appropriate, use `compute`, `putIfAbsent`, or atomic operations provided by the API.
- `List.copyOf` prevents structural edits through the returned list; if elements are mutable and shared, race conditions remain.
- `final` is no substitute for synchronization when internal fields reference mutable state.
- Even an immutable object must be **safely constructed and published**; avoid letting `this` escape before the constructor finishes.

Clear ownership shrinks the synchronization surface: instead of letting many places mutate the same object, delegate all mutations to one component while others receive immutable snapshots or send **operation requests** to the state owner.

## 8. Common Ownership Patterns

No single reference-management strategy fits every system. Several patterns are useful:

| Pattern | How it works | When appropriate | What to check |
| --- | --- | --- | --- |
| **Exclusive ownership (by convention)** | One component manages a mutable object; exposes no direct mutation path | Business aggregates, internal accumulators | Can any alias escape via getters/callbacks? |
| **Immutable snapshot** | Produces data unmodifiable by consumers | Read DTOs, reports, data passed between stages | Are sub-components truly immutable? |
| **Read-only sharing** | Multiple consumers access unchanging data | Validated config tables, domain constants | Does anything still keep a mutable reference? |
| **Coordinated mutable sharing** | Parties share state; all edits go through synchronization and transactions | Caches, queues, counters, or shared stores | Does any update path bypass coordination? |
| **Ownership handoff (by convention)** | Caller hands over an object and promises not to modify/reuse it | Buffers or high-performance structures with strict contracts | Java does not enforce it; who is responsible on violation? |

Do not rely on **implicit intent** such as "this function probably won't mutate the list" when data crosses multiple modules and lives long. When strong guarantees are needed, it is usually safer for APIs to accept only **immutable values** or for the owner to copy at the boundary.

### State Boundary Model Diagram

```mermaid
flowchart LR
    UI["UI / mutable data source"] -->|Create snapshot| D["Immutable OrderDraft"]
    D -->|Read| C["Calculator"]
    D -->|Read| V["Validator"]
    D -->|Result data| S["Checkout Service"]
    S -->|Request change| R["Repository / owner of persisted state"]
```

The diagram illustrates one design choice: the UI may maintain a mutable cart, while checkout calculation receives a consistent snapshot. The repository manages updates to persisted data under contract. If business rules demand the freshest data at every instant, a fixed snapshot may not suffice and state must be re-checked before committing the transaction.

## 9. Practical Trade-offs and Limits

**Excessive copying raises cost.** `List.copyOf`, `clone`, and deep copies add allocations, memory usage, and CPU work. If data is huge, constant copying can degrade performance or latency. In real systems, choose boundaries that actually need snapshots and measure impact before optimizing.

**Immutability does not mean data is always fresh.** Snapshots provide consistency within a processing step, yet can become stale relative to external state. For instance, product prices captured inside `OrderDraft` do not automatically reflect subsequent price changes. The business must decide when prices are "locked in," when inventory is confirmed, and how to behave if data changes.

**Encapsulation does not solve distributed consistency by itself.** A class with a clean API that persists data to a shared database still needs transactions, versioning, or concurrent-update controls across processes.

**An immutable wrapper is not the same as deep immutability.** `Collections.unmodifiableList` is a view, and `List.copyOf` only fixes the list structure—it does not make mutable elements immutable.

**Sharing data can be beneficial.** Initialized configurations, strings, and immutable value types can be reused efficiently. There is no need to make copies merely because multiple variables reference the same object.

When choosing a strategy, ask **"Which component must be allowed to change this data, and do the other parties need a snapshot or a live data source?"**. The answer dictates copying, access APIs, synchronization, and tests.

## 10. Checklist When Reviewing Code with Shared State

1. **Who creates and who owns the data?** Which component is responsible for preserving invariants and managing lifecycle?
2. **Is the data mutable?** Distinguish `final` fields from referenced objects; inspect nested components as well.
3. **Do references escape?** Does the constructor retain a caller's list? Does a getter return a mutable collection or array directly? Do callbacks retain references after the call?
4. **Is the copy contract clear?** Is it a view, shallow copy, or deep copy? Do consumers understand the guarantee level?
5. **Can values change unexpectedly?** Could repeated calculations yield different results even though the API exposes no mutators?
6. **Are there multiple threads or processes?** Are all state updates properly coordinated at the true owner?
7. **Are leak paths tested?** Test mutating the input after passing it in, mutating getter results, mutable elements, and risky concurrency cases.
8. **Do cost and freshness fit?** Is the snapshot fresh enough for business rules? Does copying incur significant overhead?
9. **Can we reduce how many actors are allowed to mutate?** Route changes through explicit business methods instead of exposing mutable lists or fields.

## 11. Self-Assessment Exercises

**Question 1.** A class has a `private final List<String> roles` field, and its constructor takes `List<String> roles` and assigns `this.roles = roles`. Why can you not conclude the role list is safe?

*Hint:* `final` only prevents reassigning the field; the caller may still hold the `roles` reference and mutate the `ArrayList`. Define an ownership contract or create a snapshot in the constructor.

**Question 2.** Does `List<MutableLine> copy = List.copyOf(source)` guarantee that each order line's quantity cannot change?

*Hint:* No, if `MutableLine` is a mutable object still shared elsewhere. `List.copyOf` only fixes the list structure; it does not deep-copy each element.

**Question 3.** Why can `Collections.unmodifiableList(source)` display additional elements after `source` is modified?

*Hint:* It is a **view** disallowing edits through the view, not a snapshot. It still reflects the state of the underlying list.

**Question 4.** In `record Scores(int[] values) {}`, why is it possible to modify `scores.values()[0]`? What can be done to protect the data?

*Hint:* Arrays are mutable; the record stores and returns the array reference. Copy the array in both constructor and getter, or switch to an appropriate immutable data type.

**Question 5.** Two threads call `reserveOne()` on the same `UnsafeStock`. Why can both receive `true` even when only one item remains?

*Hint:* Reading the condition and decrementing the count is a non-atomic sequence of operations. Synchronize the entire check-and-update step or use an appropriate atomic mechanism.

**Question 6.** Does using `synchronized` on a `SynchronizedStock` instance guarantee against overselling if three servers jointly manage one inventory table?

*Hint:* No. A Java monitor only coordinates threads sharing one instance in a single JVM. Contention control is needed at the database or inventory-owning system.

**Question 7.** Why shouldn't you always deep-copy an entire object graph on every parameter pass?

*Hint:* It incurs memory, CPU, and complexity costs. Copy only across ownership boundaries at the required guarantee level; immutable data can be shared safely once properly constructed and published.

## Key Takeaways

**Shared references become a major risk only when multiple parties can mutate the same state without a clear contract and coordination mechanism.** In Java, variable assignment, parameter passing, `final`, and `record` do not automatically grant exclusive ownership or deep immutability.

Design data boundaries around who **owns mutation rights**, who **only needs to read**, and when a **stable snapshot** is required. Apply encapsulation, validation, defensive copying, immutable types, and synchronization in the right places, while weighing copying costs and data freshness. When ownership rules are reflected in APIs and tests, code becomes **easier to understand, easier to verify, and more reliable** as the system grows.
