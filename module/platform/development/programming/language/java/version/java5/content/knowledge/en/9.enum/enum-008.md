# Distinguishing name(), toString(), and ordinal()

## 1. Why Distinguish These Three Methods?

`enum` was introduced in Java 5 and remains the type-safe way to represent a finite set of values in modern Java. Each enum constant is an object of that enum type; beyond working with `switch`, `EnumSet`, and `EnumMap`, each constant inherits methods from `java.lang.Enum`.

The three most commonly confused methods are:

| Method | Returns | Meaning | Customizable? | Suitable for Persistent Data? |
| --- | --- | --- | --- | --- |
| `name()` | `String` | Constant name **exactly as declared** in source code. | No; `final` method. | Can be used for strictly controlled contracts, though renaming a constant breaks old data/contracts. |
| `toString()` | `String` | Textual representation; defaults to `name()`, can be overridden. | Yes; **not** `final`. | Should not be used as a storage code or API identifier since it can change with presentation needs. |
| `ordinal()` | `int` | Constant position in declaration order, starting at **0**. | No; `final` method. | No. Adding, removing, or reordering constants shifts the index. |

**Rule of thumb:** `name()` is the technical name of the constant, `toString()` is its display string representation, and `ordinal()` is its declaration position. None of these methods automatically provides a **stable business code across enum edits**.

## 2. `name()`: Getting the Exact Constant Name in Source Code

Consider a simple enum:

```java
enum PaymentStatus {
    PENDING,
    PAID,
    REFUNDED
}

public class NameDemo {
    public static void main(String[] args) {
        PaymentStatus status = PaymentStatus.PAID;

        System.out.println(status.name());     // PAID
        System.out.println(status.toString()); // PAID (chưa ghi đè)
        System.out.println(status.ordinal());  // 1
    }
}
```

`name()` always returns the identifier `PAID` from the enum definition, regardless of whether the enum overrides `toString()`. Because `name()` is `final`, it cannot be replaced with a translation or another string.

### `valueOf()` Reads the **Constant Name**, Not the Display String

Java automatically provides the static method `valueOf(String)` for every enum type:

```java
PaymentStatus a = PaymentStatus.valueOf("PAID");
System.out.println(a == PaymentStatus.PAID); // true

// PaymentStatus.valueOf("Paid"); // IllegalArgumentException
// PaymentStatus.valueOf("paid"); // IllegalArgumentException
```

`valueOf()` is case-sensitive and requires an exact match to the constant name. An invalid string throws `IllegalArgumentException`; passing `null` throws `NullPointerException`. If input comes from users or external systems, clearly define validation and error-handling rules before converting.

**Design implication:** using `name()` to store status as `PAID` is a better choice than `ordinal()` when the constant name is considered part of a stable contract. However, if `PAID` is renamed to `SETTLED`, previously stored `PAID` data will no longer be recognized by `valueOf()`. When source-code names might change, define a dedicated code for interchange data.

## 3. `toString()`: Representation for Human Readers

By default `Enum.toString()` returns the same string as `name()`. The difference is that **an enum can override `toString()`** to provide human-friendly text.

```java
enum OrderStatus {
    NEW("N", "Mới tạo"),
    PAID("P", "Đã thanh toán"),
    SHIPPED("S", "Đang giao");

    private final String code;
    private final String label;

    OrderStatus(String code, String label) {
        this.code = code;
        this.label = label;
    }

    public String getCode() {
        return code;
    }

    public String getLabel() {
        return label;
    }

    @Override
    public String toString() {
        return label;
    }

    public static OrderStatus fromCode(String code) {
        for (OrderStatus status : values()) {
            if (status.code.equals(code)) {
                return status;
            }
        }
        throw new IllegalArgumentException("Mã trạng thái không hợp lệ: " + code);
    }
}
```

Suppose we run the following snippet:

```java
OrderStatus status = OrderStatus.PAID;

System.out.println(status.name());      // PAID
System.out.println(status.toString());  // Đã thanh toán
System.out.println(status.ordinal());   // 1
System.out.println(status.getCode());   // P

System.out.println(OrderStatus.valueOf("PAID")); // Đã thanh toán
System.out.println(OrderStatus.fromCode("P"));   // Đã thanh toán
```

Both final lines print `Đã thanh toán` because `println(Object)` calls `toString()`. That does **not** mean `valueOf("Đã thanh toán")` or `valueOf("P")` is valid: both throw `IllegalArgumentException` in this example. `valueOf("PAID")` looks up by **constant name**; `fromCode("P")` is a conversion rule **we defined ourselves**.

In the example above, the codes `N`/`P`/`S` are business identifiers; the names `NEW`/`PAID`/`SHIPPED` are for source code; Vietnamese labels are for display. Separating these three concepts lets you rename variables or change UI wording without having to alter persisted data.

### When Should You Override `toString()`?

- When you need a short, readable string for general logs or a single-language UI.
- When display information belongs to the enum and does not depend on user context.

However, `toString()` **should not serve as a data exchange contract**: fixing spelling, changing language, or adjusting formatting would inadvertently alter the returned string. For multilingual applications, use `name()` or a dedicated code to look up text in a `ResourceBundle`/UI layer by `Locale`, rather than hardcoding a single language's label into `toString()`.

In addition, `System.out.println(status)`, string concatenation with `status`, and many `%s` formatting cases also call `toString()`. If you need the exact constant name in logs, metrics, or technical tags, call `status.name()` explicitly.

## 4. `ordinal()`: Only the Declaration Order

`ordinal()` returns `0`, `1`, `2`, ... according to the constant's declared position:

```java
enum Priority {
    LOW,    // ordinal() = 0
    MEDIUM, // ordinal() = 1
    HIGH    // ordinal() = 2
}
```

If `URGENT` is later inserted before `HIGH`, `HIGH.ordinal()` becomes `3`. The name `HIGH` is still `HIGH`, but the number no longer stays the same. This is why `ordinal()` should not be stored in databases, JSON, configuration, events, or network protocols.

**Unsafe** example:

```java
int storedValue = Priority.HIGH.ordinal(); // 2

// Một phiên bản sau đó thay đổi thứ tự khai báo:
// enum Priority { LOW, MEDIUM, URGENT, HIGH }
// Priority.values()[storedValue] nay là URGENT, không còn là HIGH.
```

The same problem occurs when removing or reordering constants. Never use `values()[storedNumber]` as a durable decoding format, even if the current values happen to align.

`ordinal()` primarily serves specialized data structures and internal mechanisms based on enum order. When you need a set or map keyed by enum, use **`EnumSet`** and **`EnumMap`** directly instead of manually indexing with `ordinal()`:

```java
import java.util.EnumMap;
import java.util.EnumSet;

EnumSet<Priority> important = EnumSet.of(Priority.HIGH);

EnumMap<Priority, String> descriptions =
        new EnumMap<>(Priority.class);
descriptions.put(Priority.HIGH, "Ưu tiên cao");
```

These two structures accept **strongly typed enum constants** as elements/keys, replacing manual integer index tracking in application code.

### Display Order or Priority Levels Should Be Modeled Explicitly

Declaration order is stable within a single enum version, yet easily altered when editing source code. If business rules require a ranking independent of source-file ordering, add a separate field:

```java
enum Severity {
    CRITICAL(100),
    LOW(10),
    HIGH(50);

    private final int rank;

    Severity(int rank) {
        this.rank = rank;
    }

    public int getRank() {
        return rank;
    }
}
```

`Severity.CRITICAL.ordinal()` is `0`, while its business importance is represented by `getRank() == 100`. Sorting by `rank` or `ordinal` must be an intentional choice, not an accidental side effect of listing order.

## 5. Choosing the Right Representation for Each Need

| Need | Choice | Reason |
| --- | --- | --- |
| Comparing two enum states | `a == b` | Each constant is a unique enum object within the type; compares by constant identity. |
| Writing a technical constant name to logs | `status.name()` | Gets the exact declared name, independent of `toString()`. |
| Short user-facing display | `status.toString()` or `getLabel()` | Customizable formatting; multilingual apps should look up labels via UI resources. |
| Converting a constant-name string to an enum | `OrderStatus.valueOf("PAID")` | Fits when the contract uses the constant name itself, checking exact case. |
| Storing/reading status codes across API, DB, messages | `getCode()` and `fromCode()` | Custom codes stay intact even if constant names or display labels change. |
| Reading a constant's declaration position | `ordinal()` | Meaningful only within the current enum definition version. |
| Creating a set/map keyed by enum | `EnumSet`/`EnumMap` | No need to manually convert enums to indices. |

### Using Enums with `switch`

`switch` on an enum relies on the **enum constant itself**, not the result of `toString()`:

```java
OrderStatus status = OrderStatus.PAID;

switch (status) {
    case NEW:
        System.out.println("Chưa thanh toán");
        break;
    case PAID:
        System.out.println("Đã thanh toán");
        break;
    case SHIPPED:
        System.out.println("Đang vận chuyển");
        break;
}
```

Even though `OrderStatus.PAID.toString()` returns `Đã thanh toán`, the `case` label remains `PAID`. Overriding `toString()` also does not affect comparing two constants with `==`.

### With JPA and JSON: Define the Serialization Contract

When persisting enums via an ORM or sending JSON, results can depend on framework/serializer configuration. For instance, in JPA, mapping by **ordinal** easily corrupts data if constant order changes; mapping by **name** avoids positional risk yet still breaks if a constant is renamed. If an API or database requires a long-lived custom code, build an explicit bidirectional converter between the enum and `code`. Do not assume frameworks will call `toString()` by default to persist enums.

## 6. Confusions to Avoid in Code Reviews

1. **“`name()` and `toString()` are always identical.”** They are only identical by default; `toString()` can be overridden.
2. **“`valueOf()` understands strings printed by `toString()`.”** `valueOf()` looks up exact constant names. Display strings are not default lookup keys.
3. **“`ordinal()` is a stable unique ID.”** It is merely a position; changing declaration order can make old IDs point to different constants.
4. **“`name()` is stable enough that a separate code is never needed.”** `name()` is stable within one enum definition, but renaming a constant changes its return value and breaks data/contracts relying on the old name.
5. **“Overriding `toString()` changes `switch` logic.”** `switch` operates on enum constants, not string representations.
6. **“I need numeric order, so I will use `ordinal()` as a `Map` key.”** Use enum constants directly with `EnumMap`, or a `rank`/`code` field if that is an actual business rule.

## 7. Check Quiz

**Question 1.** For `OrderStatus.PAID` in the example, what do `name()`, `toString()`, and `ordinal()` return?

**Answer:** `"PAID"`, `"Đã thanh toán"`, `1`.

**Question 2.** After adding `VALIDATING` before `PAID`, which of the three methods changes on `PAID` if the rest of the code stays the same?

**Answer:** `ordinal()` changes from `1` to `2`. `name()` remains `PAID` and `toString()` still returns the label `Đã thanh toán`.

**Question 3.** An API currently stores status as `"P"` and needs to allow renaming `PAID` to another constant name in a future update. Should you choose `valueOf()`, `ordinal()`, or another approach?

**Answer:** Keep the business code `"P"` using `getCode()`/`fromCode()`, with validation for unknown values. `valueOf()` is tied to the constant name, while `ordinal()` depends on declaration order.

**Question 4.** A developer changes `toString()` of `PAID` from `Đã thanh toán` to `Thanh toán hoàn tất`. What happens to `OrderStatus.valueOf("PAID")`?

**Answer:** It still returns `OrderStatus.PAID`; only the textual representation provided by `toString()` changes.

## Takeaways

- Use **`name()`** when you need the exact declared constant name; treat renaming as a contract change if external data depends on it.
- Use **`toString()`** for customizable representations; do not assume this string is a storage key.
- Use **`ordinal()`** when declaration position at runtime is genuinely needed; avoid storing, sending over the network, or using it as a business code.
- When stable identifiers across versions are needed, declare a **dedicated `code`**, provide bidirectional conversion, and validate invalid inputs.

### References

- [Java SE API — `java.lang.Enum`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Enum.html): official contract for `name()`, `toString()`, `ordinal()`, and `valueOf()`.
- [Java Language Specification — Enum Classes, §8.9](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.9): syntax, enum constants, and enum behavior.
- [Java SE API — `EnumMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumMap.html) and [`EnumSet`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumSet.html): data structures designed specifically for enums.
