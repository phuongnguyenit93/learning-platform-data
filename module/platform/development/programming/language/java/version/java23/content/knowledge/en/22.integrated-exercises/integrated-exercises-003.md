# Testing Constructors and Immutable Data Models

> Integrated exercise, updated 29-11-2026. Examples use records, pattern matching for `instanceof`, and stable Java SE APIs; they can be compiled on JDK 27 with `--release 17`. No preview or incubator features are required.

The goal is to build an order model that cannot be mutated accidentally after construction. The exercise uses constructors to enforce invariants, records for value objects, defensive copies for mutable data, and value-based `equals()`/`hashCode()`. At the end, a self-checking program verifies valid cases, invalid inputs, and attempts to mutate data after object creation.

## 1. Learning Outcomes

After completing this exercise, you will be able to:

- Choose between a record and a class with constructors to represent domain objects.
- Validate data inside constructors before an object can be used.
- Distinguish immutable references, shallow immutability, and deep immutability.
- Defensively copy mutable data both on input and on output.
- Explain why `List.copyOf()` does not automatically make its elements immutable.
- Implement `equals()` and `hashCode()` properly when a record has an array field.
- Write tests for invalid construction, mutation attempts, and collection semantics.

## 2. Problem Statement: An Order Must Remain Unchanged After Creation

The system needs to store an order with:

| Attribute | Type | Invariant |
| --- | --- | --- |
| `id` | `String` | Non-null, not empty or whitespace-only |
| `lines` | `List<OrderLine>` | Non-null, non-empty, contains no nulls |
| `createdAt` | `Date` | Non-null; timestamp value must not be mutable from outside |
| `checksum` | `byte[]` | Non-null, exactly 32 bytes; contents must not be mutable from outside |

Each `OrderLine` has `sku`, `quantity`, and `unitPriceUsd`:

- SKU must contain non-blank text.
- Quantity must be greater than 0.
- Unit price in USD must be non-negative and have at most two decimal places.

Assume `OrderLine` is an immutable value object. `String` and `BigDecimal` are immutable; record components must not reference mutable objects that can be modified externally.

## 3. Design Analysis Before Writing Code

### Choosing Records for Value Objects

Records fit data types that primarily carry values, have a fixed set of components, and do not need state changes after creation. A record automatically provides accessors, `equals()`, `hashCode()`, and `toString()` based on its components.

A record does not automatically make an object graph immutable. Record components are `final` fields, yet if a component references a `Date`, array, or mutable collection, its contents can still be modified. Nor does a record automatically copy incoming objects.

### Choosing Constructors to Protect Invariants

A record's compact canonical constructor lets you validate and normalize parameters before the components are assigned. If validation fails, the constructor throws an exception and the object is never created.

Implementation rules:

1. Check for null and required data.
2. Enforce business invariants.
3. Normalize values if the domain defines explicit normalization rules.
4. Copy mutable values into private internal storage.
5. Do not let `this` escape before the constructor completes.

### Defensive Copies in Both Directions

For mutable data, copying on input alone is not enough. If an accessor returns an internal reference, callers can still mutate the object's state.

| Data | On input | On output |
| --- | --- | --- |
| `List<OrderLine>` | `List.copyOf(input)` | Can be returned directly because the list is unmodifiable and elements are immutable |
| `Date` | `new Date(input.getTime())` | Return a new `new Date(...)` copy |
| `byte[]` | `input.clone()` | Return `checksum.clone()` |

For lists, `List.copyOf()` creates an unmodifiable structural snapshot of the input collection; the API does not guarantee creating a new list instance if the input is already unmodifiable. It is only a shallow copy: the elements inside remain the same objects. Because `OrderLine` is designed to be immutable, shallow copying is sufficient in this exercise to make the object graph externally unmodifiable.

## 4. Control Example: Shallow Copy Is Not Deep Immutability

The following snippet intentionally creates a snapshot with an unmodifiable list whose elements remain mutable:

```java
import java.util.List;

public class ShallowCopyDemo {
    private static final class MutableLabel {
        private String value;

        MutableLabel(String value) {
            this.value = value;
        }

        String value() {
            return value;
        }

        void rename(String value) {
            this.value = value;
        }
    }

    private record ShallowSnapshot(List<MutableLabel> labels) {
        ShallowSnapshot {
            labels = List.copyOf(labels);
        }
    }

    public static void main(String[] args) {
        MutableLabel label = new MutableLabel("draft");
        ShallowSnapshot snapshot = new ShallowSnapshot(List.of(label));

        label.rename("changed");
        System.out.println(snapshot.labels().get(0).value()); // changed
    }
}
```

`List.copyOf()` prevents callers from adding or removing elements via the returned list, but it does not prevent callers from mutating `MutableLabel`. The snapshot still observes the new value. This is shallow immutability.

To achieve deep immutability, child objects must also be immutable, or each element must be deep-copied into an immutable representation. Deep copying is not always trivial: you must decide how to handle cyclic object graphs, shared references, subclasses, and object identity. In domain models, using immutable value objects as elements is usually the clearer solution.

## 5. Implementation Requirements

Create a file `ImmutableOrderExercise.java` with a public class of the same name. Inside the file:

1. Create record `OrderLine` and validate SKU, quantity, and unit price.
2. Create record `PurchaseOrder` with the four specified components.
3. In `PurchaseOrder`'s constructor, use `List.copyOf`, copy `Date`, and clone `byte[]`.
4. Override the `Date` and `byte[]` accessors to return defensive copies.
5. Override `equals()` and `hashCode()` to compare array contents rather than array identity.
6. Write simple test helpers without JUnit so the file runs standalone.
7. Prove that mutations to input arguments and returned accessor values do not alter the object.
8. Prove that two objects with equal values behave properly in a `HashSet`.

### Complete Reference Code

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Date;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public class ImmutableOrderExercise {

    // This exercise assumes unit prices are expressed in USD.
    public record OrderLine(String sku, int quantity, BigDecimal unitPriceUsd) {
        OrderLine {
            sku = requireText(sku, "sku");

            if (quantity <= 0) {
                throw new IllegalArgumentException("quantity must be greater than 0");
            }

            Objects.requireNonNull(unitPriceUsd, "unitPriceUsd");
            try {
                unitPriceUsd = unitPriceUsd.setScale(2, RoundingMode.UNNECESSARY);
            } catch (ArithmeticException ex) {
                throw new IllegalArgumentException(
                        "unitPriceUsd may have at most two decimal places", ex);
            }

            if (unitPriceUsd.signum() < 0) {
                throw new IllegalArgumentException("unitPriceUsd must not be negative");
            }
        }
    }

    public record PurchaseOrder(
            String id,
            List<OrderLine> lines,
            Date createdAt,
            byte[] checksum) {

        public PurchaseOrder {
            id = requireText(id, "id");

            Objects.requireNonNull(lines, "lines");
            lines = List.copyOf(lines);
            if (lines.isEmpty()) {
                throw new IllegalArgumentException("lines must not be empty");
            }

            Objects.requireNonNull(createdAt, "createdAt");
            createdAt = new Date(createdAt.getTime());

            Objects.requireNonNull(checksum, "checksum");
            checksum = checksum.clone();
            if (checksum.length != 32) {
                throw new IllegalArgumentException("checksum must be exactly 32 bytes");
            }
        }

        // Mutable Date: do not expose the internal reference.
        @Override
        public Date createdAt() {
            return new Date(createdAt.getTime());
        }

        // Mutable array: return a copy on every access.
        @Override
        public byte[] checksum() {
            return checksum.clone();
        }

        // Default record compares arrays by identity; compare by contents instead.
        @Override
        public boolean equals(Object other) {
            if (this == other) {
                return true;
            }
            if (!(other instanceof PurchaseOrder that)) {
                return false;
            }
            return id.equals(that.id)
                    && lines.equals(that.lines)
                    && createdAt.equals(that.createdAt)
                    && Arrays.equals(checksum, that.checksum);
        }

        @Override
        public int hashCode() {
            int result = Objects.hash(id, lines, createdAt);
            return 31 * result + Arrays.hashCode(checksum);
        }

        // Do not print checksum bytes to logs or string representations.
        @Override
        public String toString() {
            return "PurchaseOrder[id=" + id
                    + ", lineCount=" + lines.size()
                    + ", createdAt=" + createdAt
                    + ", checksumLength=" + checksum.length + "]";
        }
    }

    // Intentionally mutable example to demonstrate List.copyOf is only a shallow copy.
    private static final class MutableLabel {
        private String value;

        MutableLabel(String value) {
            this.value = Objects.requireNonNull(value);
        }

        String value() {
            return value;
        }

        void rename(String value) {
            this.value = Objects.requireNonNull(value);
        }
    }

    private record ShallowSnapshot(List<MutableLabel> labels) {
        ShallowSnapshot {
            labels = List.copyOf(labels);
        }
    }

    private static String requireText(String value, String name) {
        Objects.requireNonNull(value, name);
        if (value.isBlank()) {
            throw new IllegalArgumentException(name + " must not be blank");
        }
        return value;
    }

    private static void check(boolean condition, String description) {
        if (!condition) {
            throw new AssertionError("FAIL: " + description);
        }
        System.out.println("PASS: " + description);
    }

    private static void expectThrows(
            Class<? extends RuntimeException> expectedType,
            Runnable action,
            String description) {
        try {
            action.run();
        } catch (RuntimeException actual) {
            if (expectedType.isInstance(actual)) {
                System.out.println("PASS: " + description);
                return;
            }
            throw new AssertionError(
                    "Expected " + expectedType.getSimpleName()
                            + " but got " + actual.getClass().getSimpleName(), actual);
        }
        throw new AssertionError("Expected " + expectedType.getSimpleName()
                + ": " + description);
    }

    private static byte[] checksumWithFirstByte(int firstByte) {
        byte[] value = new byte[32];
        value[0] = (byte) firstByte;
        return value;
    }

    private static void runChecks() {
        OrderLine line = new OrderLine(
                "SKU-100", 2, new BigDecimal("12.5"));

        List<OrderLine> inputLines = new ArrayList<>();
        inputLines.add(line);
        Date inputDate = new Date(1_700_000_000_000L);
        byte[] inputChecksum = checksumWithFirstByte(42);

        PurchaseOrder order = new PurchaseOrder(
                "PO-1001", inputLines, inputDate, inputChecksum);

        // Mutating inputs after construction does not change the order.
        inputLines.clear();
        inputDate.setTime(0L);
        inputChecksum[0] = 0;

        check(order.lines().size() == 1,
                "constructor decouples list structure from input");
        check(order.createdAt().getTime() == 1_700_000_000_000L,
                "constructor copies input Date");
        check(order.checksum()[0] == 42,
                "constructor clones input byte array");

        expectThrows(UnsupportedOperationException.class,
                () -> order.lines().add(line),
                "lines does not allow adding elements");

        Date exposedDate = order.createdAt();
        exposedDate.setTime(0L);
        check(order.createdAt().getTime() == 1_700_000_000_000L,
                "Date accessor returns defensive copy");

        byte[] exposedChecksum = order.checksum();
        exposedChecksum[0] = 0;
        check(order.checksum()[0] == 42,
                "checksum accessor returns defensive copy");

        MutableLabel mutableLabel = new MutableLabel("draft");
        ShallowSnapshot snapshot = new ShallowSnapshot(List.of(mutableLabel));
        mutableLabel.rename("changed");
        check(snapshot.labels().get(0).value().equals("changed"),
                "List.copyOf does not make mutable elements immutable");

        PurchaseOrder equalOrder = new PurchaseOrder(
                "PO-1001",
                List.of(new OrderLine(
                        "SKU-100", 2, new BigDecimal("12.50"))),
                new Date(1_700_000_000_000L),
                checksumWithFirstByte(42));

        check(order.equals(equalOrder),
                "two orders with identical values are considered equal");
        check(order.hashCode() == equalOrder.hashCode(),
                "two equal orders have the same hashCode");

        Set<PurchaseOrder> orders = new HashSet<>();
        orders.add(order);
        check(orders.contains(equalOrder),
                "HashSet finds value-equivalent order");

        expectThrows(IllegalArgumentException.class,
                () -> new PurchaseOrder(" ", List.of(line),
                        new Date(), checksumWithFirstByte(1)),
                "rejects blank order id");
        expectThrows(IllegalArgumentException.class,
                () -> new PurchaseOrder("PO-2", List.of(),
                        new Date(), checksumWithFirstByte(1)),
                "rejects order with no lines");
        expectThrows(IllegalArgumentException.class,
                () -> new OrderLine(" ", 1, new BigDecimal("1.00")),
                "rejects blank SKU");
        expectThrows(IllegalArgumentException.class,
                () -> new OrderLine("SKU-2", 0, new BigDecimal("1.00")),
                "rejects non-positive quantity");
        expectThrows(IllegalArgumentException.class,
                () -> new OrderLine("SKU-2", 1, new BigDecimal("-1.00")),
                "rejects negative unit price");
        expectThrows(IllegalArgumentException.class,
                () -> new OrderLine("SKU-2", 1, new BigDecimal("1.234")),
                "rejects unit price exceeding two decimal places");
        expectThrows(IllegalArgumentException.class,
                () -> new PurchaseOrder("PO-3", List.of(line),
                        new Date(), new byte[16]),
                "rejects checksum not equal to 32 bytes");

        System.out.println("All checks passed.");
    }

    public static void main(String[] args) {
        runChecks();
    }
}
```

## 6. Running the Exercise

Save the code above as `ImmutableOrderExercise.java`. Open a terminal in the file's directory and use JDK 27:

```powershell
New-Item -ItemType Directory -Force out | Out-Null
javac --release 17 -encoding UTF-8 -d out ImmutableOrderExercise.java
java -cp out ImmutableOrderExercise
```

`--release 17` confirms the exercise only uses features stabilized in Java 17 or earlier, while running on JDK 27. No `--enable-preview` flag is needed.

### Expected Output

The program prints `PASS` lines for each check, ending with:

```text
All checks passed.
```

If an invariant is skipped, a defensive copy is missing, or `equals()`/`hashCode()` is wrong, at least one check throws an `AssertionError` and the program exits with an error.

## 7. Post-Run Analysis Questions

1. If you remove `List.copyOf(lines)` and store only the `lines` reference, which test fails after calling `inputLines.clear()`? Why?
2. If you clone `checksum` in the constructor but return the internal array from the accessor, which test catches the bug?
3. Why does `Date` require copying both on input and on output, whereas `String` does not?
4. Why is `List.copyOf()` insufficient if `OrderLine` contains a mutable `Date` and returns that `Date` directly?
5. Records auto-generate `equals()` and `hashCode()`. Why must `PurchaseOrder` still override both methods when it has a `byte[]` component?
6. Why might two `BigDecimal` values with equal numeric values but different scales fail `equals()`? What problem does scale normalization in the constructor solve?
7. If the domain must preserve line-item order, why shouldn't you replace `List` with `Set` solely to eliminate duplicates?
8. If an object graph contains cyclic references or multiple fields pointing to the same mutable object, how must a deep copy preserve identity?

## 8. Extensions

Once the basic exercise passes, extend it on your own:

- Add `customerId` and validate its format according to domain rules.
- Add `status` as an enum and define valid state transitions via a method returning a new object.
- Add a `withStatus(newStatus)` method returning a new `PurchaseOrder` without mutating the old one.
- Add `totalAmount()` returning `BigDecimal` and verify the total is non-negative.
- Write tests verifying that two orders differing in any single component are not equal.
- Try replacing `Date` with `Instant` to eliminate the mutable date object if the domain only needs an absolute point in time.
- Try replacing `byte[] checksum` with a dedicated immutable value type; compare API simplicity and copy cost.

You do not need to deep-copy every object mechanically. Analyze the object graph: immutable values can be shared safely; mutable inputs must be copied or converted; collections need structural protection; mutable elements must be made immutable or deep-copied per the domain contract.

## 9. Completion Criteria

| Criterion | Evidence |
| --- | --- |
| Constructor protects invariants | All invalid construction tests throw the expected exceptions |
| List cannot be mutated externally | Modifying the input list does not affect the order; accessor prevents structural edits |
| Mutable inputs are copied | Modifying input `Date`/`byte[]` does not alter state |
| Accessors do not leak state | Modifying returned `Date`/`byte[]` does not alter state |
| Deep immutability is understood | Control test exists for shallow snapshot with mutable elements |
| Value-based equality | Equivalent objects have `equals()` return true and identical `hashCode()` |
| Correct collection contract | `HashSet` locates value-equivalent objects |
| Code runs on target JDK | `javac --release 17` and `java` complete with `All checks passed.` |

## References

- [Java SE 27 — Record Classes](https://docs.oracle.com/en/java/javase/27/language/records.html)
- [Java SE 27 — `Record`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Record.html)
- [Java SE 27 — `List.copyOf`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection))
- [Java SE 27 — `Object.equals`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Object.html#equals(java.lang.Object))
- [Java SE 27 — `Object.hashCode`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Object.html#hashCode())
- [Java SE 27 — `BigDecimal`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/math/BigDecimal.html)
- [Java SE 27 — `Date`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Date.html)
- [Java Language Specification — Record Classes](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html#jls-8.10)
