# Local Records for Intermediate Data in Methods

## Objectives

When processing data, a method often needs a **multi-component intermediate value**: a product SKU along with total price and priority level, a composite key consisting of warehouse and product SKU, or a temporary group of metrics used inside a pipeline. If that data type **only has meaning inside a single block**, Java allows declaring a **local record class** right there.

This lesson focuses on using **local records to organize intermediate data inside methods** without elevating an internal-only helper type to the class or package level.

After this lesson, you will be able to:

- Declare and use a `record` directly inside a method body, understanding type-name scope and object lifetime.
- Use a local record as an **intermediate value in a Stream** or a **composite `Map` key**, leveraging the automatically generated accessors, `equals`, `hashCode`, and `toString`.
- Explain why a local record is **implicitly `static`** and cannot directly access local variables, method parameters, or instance state outside of it.
- Apply constructors, data validation, and record immutability limitations.
- Choose appropriately between a **local record**, a **member record**, a shared domain type, or simple local variables.
- Compile and run Java 17 examples with deterministic output.

**Applicable versions:** `record` was previewed in Java 14 and became a standard feature in **Java 16** per [JEP 395](https://openjdk.org/jeps/395). The syntax in this lesson uses **Java 17 and later**, without requiring `--enable-preview`. This also meets the requirement of using Java knowledge that remains current today.

## 1. What Is a Local Record?

A regular record:

~~~java
record Position(int row, int column) {}
~~~

defines a data class with two components. Java automatically provides:

- Two `private final` component fields.
- Accessors `row()` and `column()`.
- A canonical constructor accepting the components in declaration order.
- `equals(Object)` and `hashCode()` based on the components.
- `toString()` to represent the components as text.

A **local record** retains all of these characteristics, but is **declared directly inside a block**, usually a method body:

~~~java
import java.util.List;

class Example {
    static int sumPrices(List<Integer> prices) {
        record PriceLine(int index, int value) {}

        PriceLine first = new PriceLine(0, prices.get(0));
        return first.value();
    }
}
~~~

This is a **syntax illustration snippet**: it assumes `prices` is non-null and contains at least one element; its purpose is to show `record PriceLine(...)` living inside `sumPrices`. For a calculation so simple that a single variable suffices, in practice you **should not create a redundant record**. A local record is most valuable when an intermediate record consists of **multiple related fields**.

The name `PriceLine` can only be referenced within the valid declaration scope of that block. Another method cannot declare a return type of `PriceLine` because the type name is not in its scope.

**Distinguish type-name scope from object lifetime:** an object created from a local record is still a normal Java object on the heap and can outlive the method call if referenced through an interface or `Object`. The word "local" describes **the declaration site and the scope of the type name**, not that the JVM destroys the object as soon as the method returns.

## 2. When Do Local Records Make Code Clearer?

### 2.1. Replacing an Unnamed "Tuple" for Fields

Imagine a pipeline that needs to carry at the same time:

- `sku`: product code;
- `amountCents`: computed line total;
- `level`: priority level of the line item.

These three values share a **temporary business meaning** and must pass through multiple `map`, `sorted`, and `filter` steps. Instead of stuffing them into `Object[]` or `Map<String, Object>` and casting manually, we give them explicit names:

~~~java
record LineSummary(String sku, long amountCents, String level) {}

LineSummary row = new LineSummary("BOOK", 25_000, "HIGH");
System.out.println(row.amountCents()); // 25000
~~~

**This illustrative snippet must be placed inside a suitable block or method** if `LineSummary` is intended as a local record; it is not a standalone program.

The component names serve as both a type contract and inline documentation. `row.amountCents()` is far less ambiguous than `values[1]`; the compiler checks the `long` type instead of requiring casts from `Object`.

### 2.2. Combining Multiple Stream Steps

In a pipeline:

~~~java
record Classified(String code, long amountCents, boolean high) {}

var result = sales.stream()
        .map(sale -> {
            long total = Math.multiplyExact(sale.quantity(), sale.unitCents());
            return new Classified(
                    sale.code(), total, total >= thresholdCents);
        })
        .filter(Classified::high)
        .toList();
~~~

This is an **illustrative snippet and does not compile standalone**: `sales`, `thresholdCents`, and the accessors on `sales` elements must be defined inside an actual method.

The local record acts as a **named intermediate type**, allowing the result of one step to be used in later steps without recomputing `total`. `Stream.toList()` is a standard API since Java 16 and is used in the Java 17 example in Section 7; the list returned by `toList()` is **unmodifiable**.

**Not every Stream requires a local record.** For a pipeline that simply converts `int` to `String` without bundling multiple values, a direct `map` call is easier to read.

### 2.3. Composite Keys for `Map` or `groupingBy`

Sometimes a group is identified by **two or more keys simultaneously**: for example, a warehouse and a product code. If you concatenate strings like `warehouse + "|" + sku` to form a key, you have to handle delimiters, escaping, and collision edge cases.

A local record lets you represent the exact key structure:

~~~java
record GroupKey(String warehouse, String sku) {}

Map<GroupKey, Integer> unitsByKey = new HashMap<>();
GroupKey key = new GroupKey("N", "BOOK");
unitsByKey.merge(key, 2, Integer::sum);
unitsByKey.merge(new GroupKey("N", "BOOK"), 1, Integer::sum);
System.out.println(unitsByKey.get(key)); // 3
~~~

This snippet **requires importing `java.util.Map` and `java.util.HashMap`**, and must sit inside the same block after the local record declaration.

The two `new GroupKey("N", "BOOK")` objects have **the same record type and the same component values**, so the default `equals`/`hashCode` lets the `Map` merge them into a single key. This is a very practical real-world use case.

**Note:** If the key's components are `String` or suitable immutable types, maintaining key stability is straightforward. If a component contains an array or mutable object, the default `equals`/`hashCode` **does not guarantee deep equality or immutability**; redesign the key before using it as a `Map` key.

## 3. Syntax, Scope, and `static` Rules

### 3.1. A Local Record Must Be Declared Inside a Block

~~~java
class Processor {
    void process() {
        record Row(String id, int count) {}
        Row row = new Row("A", 2);
        System.out.println(row.id());
    }

    void anotherMethod() {
        // Row row = ...; // ERROR: Row from process() is not in scope here.
    }
}
~~~

This **illustrative snippet** shows that a local record's name cannot escape the block containing its declaration. A local record can be placed inside a method block, constructor block, or other valid blocks; this lesson uses methods because intermediate data is needed there.

Do not add access modifiers such as `public`, `private`, `protected`, or the `static` keyword directly to a **local record declaration**:

~~~java
// INVALID when written inside a method body:
public record Row(int value) {}  // local declaration cannot use public
static record Key(String id) {}  // local declaration cannot write static
~~~

Even though the `static` keyword is omitted, **a local record is always implicitly `static`** per the Java specification. This is an important difference from a regular **local normal class**.

### 3.2. "Implicitly static" Prevents a Record from Capturing Outer Local Variables

The following example **does not compile**:

~~~java
// Error illustration code, placed inside a method.
long threshold = 20_000;

record Total(long cents) {
    boolean isHigh() {
        return cents >= threshold; // ERROR: record does not capture threshold.
    }
}
~~~

Reason: a local record is **implicitly `static`**. The record body has no enclosing instance and cannot directly use local variables/parameters of the enclosing method or instance fields of the enclosing class like a local inner class can.

**Correct approach: compute the value outside the record, then pass it to the constructor**:

~~~java
// Illustrative snippet inside a method.
long threshold = 20_000;

record Total(long cents, boolean high) {}

long cents = 25_000;
Total total = new Total(cents, cents >= threshold);
System.out.println(total.high()); // true
~~~

Or, if the relationship to the threshold is genuinely part of the data to retain, include the threshold in the record as a component:

~~~java
record Total(long cents, long threshold) {
    boolean high() {
        return cents >= threshold;
    }
}
~~~

In both approaches, the record body accesses only **its own components**. Inside a `stream.map(...)` expression wrapping the `new Total(...)` call, a **lambda** can read the method's `threshold` variable if it is *final or effectively final*; the lambda's capture capability **does not carry over into the local record's body**.

### 3.3. Does Not Capture Type Parameters of a Generic Method

Because a local record is implicitly `static`, it cannot directly use a type parameter declared on the enclosing method as a component type:

~~~java
// Error illustration: T belongs to the enclosing generic method.
// static <T> void process(T value) {
//     record Box(T data) {} // Invalid: T in a static context.
// }
~~~

When needed, define a type parameter **on the record itself**:

~~~java
// Illustrative snippet inside a generic method.
record Box<U>(U data) {}
// Box<T> box = new Box<>(value);
~~~

The commented usage of `Box<T>` makes sense when `T` and `value` exist in the generic method. This is a normal generic record feature, not a trick to "capture" the method's type parameter.

### 3.4. Local Records Can Still Have Constructors and Methods

Like class-level records, a local record can use a **compact canonical constructor** to validate and normalize components:

~~~java
// Illustrative snippet inside a method.
record Amount(long cents) {
    Amount {
        if (cents < 0) {
            throw new IllegalArgumentException("Amount must be nonnegative");
        }
    }

    long doubled() {
        return Math.multiplyExact(cents, 2);
    }
}
~~~

When using a compact constructor, after the body completes normally, Java automatically assigns the (possibly normalized) parameters to the component fields. Do not manually write `this.cents = cents` inside a compact constructor.

The record can also contain static methods and fields according to general record rules. However, if a local record's logic balloons into multiple responsibilities, consider extracting that data type into a member record or a separate type.

## 4. Choosing a Local Record or Another Type?

| Situation | Consider | Reason |
|---|---|---|
| A method needs a temporary tuple for filtering/sorting | **Local record** | Names fields right where used, type-safe. |
| A method needs a composite key for a `Map` | **Local record** | `equals` and `hashCode` by components, no manual string concatenation. |
| Multiple methods reuse the same structure | **Member record** (e.g. `private record` in a class) or separate type | All methods need access to the type name; avoids duplicate definitions. |
| Type returned publicly in an API | Record with suitable visibility, DTO/domain type | A local record's name cannot appear in an API signature outside the block. |
| Only a single integer or intermediate string is needed | Simple local variable | Avoid creating a new type just to wrap one value unnecessarily. |
| Object with complex lifecycle, mutable state, changing identity | Regular class / appropriate domain object | Records model data values; record components are final. |
| Need to directly capture local variables from the method inside the type body | Consider a lambda or local normal class | Local records are implicitly static and do not capture enclosing state. |
| Data exchanged across multiple system layers | Shared domain/API type | Avoid internalizing a contract that is genuinely reused. |

**Selection principle:** A local record fits when **data has clear structure, yet that structure belongs solely to one local computation**. Do not turn a local record into an implicit exchange type for the entire application.

## 5. Applied Example: Enriching Sales Lines in a Stream

Suppose the input consists of sales lines containing a product SKU, quantity, and unit price in **the smallest currency unit** (`unitCents`); the method needs to:

1. Compute each line's total amount.
2. Mark `HIGH` if the line's total reaches a caller-provided threshold.
3. Sort descending by total amount, breaking ties by product SKU.
4. Output formatted text lines for display/reporting.

The **intermediate data** consists of `sku`, `amountCents`, and `level`. It is useful only inside the processing method, so we place:

~~~java
record LineSummary(String sku, long amountCents, String level) {}
~~~

**directly inside the method** `classify(...)`. Subsequent Stream steps then use `LineSummary::amountCents` and `LineSummary::sku` for sorting without resorting to `Object[]` or type casting.

At the step:

~~~java
.map(s -> {
    long amount = Math.multiplyExact(s.units(), s.unitCents());
    String level = amount >= highThresholdCents ? "HIGH" : "NORMAL";
    return new LineSummary(s.sku(), amount, level);
})
~~~

This is an **excerpt from the complete method in Section 7**, and does not run standalone.

- The lambda accesses `highThresholdCents` (a method parameter that is not reassigned, hence effectively final).
- The `LineSummary` object stores only the three **components** passed explicitly; the local record body does not capture `highThresholdCents`.
- `Math.multiplyExact` prevents an amount exceeding `long` range from silently overflowing: if overflow occurs, it throws `ArithmeticException`.
- The labels `HIGH` and `NORMAL` are **illustrative rules**; a real system might use an `enum` or richer domain type.

**Performance impact:** Every `new LineSummary(...)` still creates an object value semantically; do not assume the JVM allocates local records on the stack or automatically makes them faster than regular classes. In large pipelines, measure with real benchmarks when performance is a requirement; readability and clear contracts are usually the primary benefits.

## 6. Applied Example: Using a Local Record as a Composite Key

Suppose an inventory dispatch list has lines `warehouse`, `sku`, and `units`; we need to total quantities by the **pair** of warehouse and product.

Inside the aggregation method:

~~~java
record GroupKey(String warehouse, String sku) {}
Map<GroupKey, Integer> totalUnits = new HashMap<>();
~~~

We can write:

~~~java
for (WarehouseSale sale : sales) {
    GroupKey key = new GroupKey(sale.warehouse(), sale.sku());
    totalUnits.merge(key, sale.units(), Math::addExact);
}
~~~

This is an **excerpt** from the full program in Section 7; `WarehouseSale` and `sales` are declared there.

Example:

- First occurrence: key `("N", "BOOK")` has `2` units.
- Second occurrence: key with the same values adds `1` unit.
- `Map.merge` invokes addition to produce `3` units for that composite key.

Because the local record has `equals` and `hashCode` based on components, two keys instantiated at different times are still recognized as **the same key by value**. `Math::addExact` reports integer overflow instead of silently producing a wrong sum if `int` exceeds its limit.

**Determinism of output:** `HashMap` does not guarantee iteration order. When deterministic output is needed, apply `sorted(...)` by warehouse then SKU, as shown in the Section 7 program.

## 7. Complete Java 17 Program

Save as **`LocalRecordIntermediateDemo.java`**:

~~~java
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public class LocalRecordIntermediateDemo {
    record Sale(String sku, int units, long unitCents) {
        Sale {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() || units <= 0 || unitCents < 0) {
                throw new IllegalArgumentException("Invalid sale");
            }
        }
    }

    record WarehouseSale(String warehouse, String sku, int units) {}

    static List<String> classify(List<Sale> sales, long highThresholdCents) {
        if (highThresholdCents < 0) {
            throw new IllegalArgumentException("Invalid threshold");
        }

        // Local record: needed only inside the classify method.
        record LineSummary(String sku, long amountCents, String level) {
            LineSummary {
                Objects.requireNonNull(sku, "sku");
                Objects.requireNonNull(level, "level");
                if (amountCents < 0) {
                    throw new IllegalArgumentException("Negative amount");
                }
            }
        }

        return sales.stream()
                .map(s -> {
                    long amount = Math.multiplyExact(s.units(), s.unitCents());
                    String level = amount >= highThresholdCents ? "HIGH" : "NORMAL";
                    return new LineSummary(s.sku(), amount, level);
                })
                .sorted(Comparator.comparingLong(LineSummary::amountCents)
                        .reversed().thenComparing(LineSummary::sku))
                .map(r -> r.sku() + " | " + r.amountCents() + " | " + r.level())
                .toList();
    }

    static List<String> groupByWarehouse(List<WarehouseSale> sales) {
        // Local record: composite key needed only in this aggregation method.
        record GroupKey(String warehouse, String sku) {}

        Map<GroupKey, Integer> totalUnits = new HashMap<>();
        for (WarehouseSale sale : sales) {
            GroupKey key = new GroupKey(sale.warehouse(), sale.sku());
            totalUnits.merge(key, sale.units(), Math::addExact);
        }

        return totalUnits.entrySet().stream()
                .sorted(Comparator
                        .comparing((Map.Entry<GroupKey, Integer> e) ->
                                e.getKey().warehouse())
                        .thenComparing(e -> e.getKey().sku()))
                .map(e -> e.getKey().warehouse() + "/" + e.getKey().sku()
                        + "=" + e.getValue())
                .toList();
    }

    public static void main(String[] args) {
        List<Sale> sales = List.of(
                new Sale("BOOK", 2, 12_500),
                new Sale("PEN", 3, 2_000),
                new Sale("NOTE", 1, 7_500));

        classify(sales, 20_000).forEach(System.out::println);
        System.out.println("-- grouped --");

        List<WarehouseSale> warehouseSales = List.of(
                new WarehouseSale("N", "BOOK", 2),
                new WarehouseSale("S", "PEN", 3),
                new WarehouseSale("N", "BOOK", 1));
        groupByWarehouse(warehouseSales).forEach(System.out::println);
    }
}
~~~

Run with **JDK 17 or later**:

~~~bash
javac --release 17 -encoding UTF-8 LocalRecordIntermediateDemo.java
java LocalRecordIntermediateDemo
~~~

Output verified with `javac --release 17` and `java`:

~~~text
BOOK | 25000 | HIGH
NOTE | 7500 | NORMAL
PEN | 6000 | NORMAL
-- grouped --
N/BOOK=3
S/PEN=3
~~~

**Output explanation:**

1. `BOOK`: `2 × 12500 = 25000` cents, exceeding the `20000` threshold, so `HIGH`.
2. `NOTE`: `1 × 7500 = 7500` cents, `NORMAL`.
3. `PEN`: `3 × 2000 = 6000` cents, `NORMAL`.
4. After `sorted(...)`, the three lines are ordered descending by `amountCents`.
5. Two `WarehouseSale("N", "BOOK", ...)` entries are merged by `GroupKey` under the **same pair** `("N", "BOOK")` to `3`.
6. The `entrySet().stream().sorted(...)` step ensures the output order does not depend on `HashMap`'s internal iteration order.

**Choosing the declaration site:** `Sale` and `WarehouseSale` are **member records** of `LocalRecordIntermediateDemo` because different methods and inputs need to reference those type names at the class level. `LineSummary` and `GroupKey` are **local records** because only the internals of each individual computation need their names. This is the data-organization boundary this lesson demonstrates.

**Limitations of the example:** `WarehouseSale` omits validation to keep the illustration focused on local records; production code should validate input components per the system contract. The `cents` unit is just an integer-based example to avoid floating-point noise; real currency domains may have different decimal precision rules and limits.

## 8. General Record Rules Still Apply Locally

### 8.1. Component Fields Are Final, Not Deeply Immutable

~~~java
// Illustrative snippet inside a method.
record Row(String id, List<String> tags) {}
~~~

The record has a `tags` field of type `private final List<String>`, but if the caller retains an `ArrayList`, mutating the original list can still change the data observed through `row.tags()`.

If intermediate data must be protected from unintended mutation:

~~~java
record Row(String id, List<String> tags) {
    Row {
        Objects.requireNonNull(id, "id");
        tags = List.copyOf(Objects.requireNonNull(tags, "tags"));
    }
}
~~~

This is an **illustrative snippet inside a method**, requiring `java.util.List` and `java.util.Objects` imports as in the main example.

`List.copyOf` creates an unmodifiable list copy; it does not deep-clone every element. With `String`, elements are immutable, so this is typically a good solution. If components hold mutable objects, consider another data-carrier design or making appropriate element copies.

### 8.2. Records Support Value-Based `equals`/`hashCode` on Components

~~~java
// Illustrative snippet placed inside a block.
record Key(String region, String sku) {}

boolean same = new Key("N", "BOOK")
        .equals(new Key("N", "BOOK")); // true
~~~

This works well with `Map`/`Set` and grouping. However, if components are arrays, array `equals` uses reference equality rather than element content; do not expect a local record containing an array to automatically provide deep value semantics.

### 8.3. Accessors Have the Same Name as the Component Without a `get` Prefix

For `record GroupKey(String warehouse, String sku) {}`, the methods are `warehouse()` and `sku()`. Do not write `getWarehouse()` unless you add that method manually for a reason. Expressions like `GroupKey::sku` in a `Comparator` are method references to the record's accessor.

### 8.4. Local Records Do Not Automatically Have Special Performance

A local record is still a compiled class whose objects are instantiated with `new`. The JVM may optimize based on context, but there is no general guarantee that a local record is "zero-allocation" or "always stack-allocated". If intermediate records are high-volume or a pipeline affects performance, measure with appropriate tools before drawing conclusions.

## 9. Common Errors and Fixes

| Error | Why it is wrong or hard to maintain | Fix |
|---|---|---|
| Assuming a local record can read the method's `threshold` inside a record instance method | Local records are implicitly static and do not capture outer variables | Compute in the enclosing lambda/method and pass the result into a component |
| Writing `static record Key(...) {}` inside a method | Explicit `static` modifier is invalid on local declarations | Write `record Key(...) {}`; it is already implicitly static |
| Putting `private record Temp(...) {}` inside a method | Local declarations do not accept access modifiers | Remove the modifier or promote to a member record if `private` is needed |
| Returning a local record type in a method signature | The type name is not in scope of the signature | Return a suitable public DTO/interface or promote the type to member level |
| Using `Object[]` and casting numbers/strings by index | Lacks field names and compile-time type checking | Use a local record with named, strongly typed components |
| Returning `List<Object>` holding local records without describing a contract | Callers outside the method cannot name the concrete type | Convert to a result type with proper scope before returning |
| Using a local record holding a mutable `List` without protection | Component reference is final, but the list object can still be mutated | Make a defensive copy on construction; consider protecting mutable elements |
| Sharing a local record across multiple methods via duplicate definitions | Duplicated logic/naming, hard to keep in sync | Extract to a member record or separate type if genuinely reused |
| Using a local record for just a single simple addition | Unnecessary structural boilerplate | Use a meaningful local variable |
| Assuming `HashMap` outputs groups in insertion order | `HashMap` does not guarantee order | Sort the output if order is a requirement |
| Mistakenly thinking local records are currently a preview feature because they debuted in Java 14 | Records were standardized in Java 16 | On Java 17+, use them normally without `--enable-preview` |

## 10. Workflow for Applying Local Records in Project Code

1. **Identify intermediate data that genuinely has multiple related parts.** For example, computed total + product SKU + priority level.
2. **Check usage scope:** if limited to a single block/method, start with a local record; if multiple places need the type, move it to a member or domain record.
3. **Choose meaningful names:** `LineSummary`, `GroupKey`, `RiskResult` rather than `Tmp` or `Data`.
4. **Store only the necessary components**; avoid duplicating easily derived information that risks inconsistency.
5. **Ensure the record does not read enclosing locals inside its body**; all required data must be passed explicitly via the constructor.
6. **Add validation for invariants** if inputs can be invalid; for mutable components, consider defensive copying.
7. **Return a clear contract type** from the method; convert the local record into a suitable public result or confine its use entirely within the method.
8. **Verify outputs and especially `Map`/`Set` keys**, duplicate values, nulls, arithmetic overflow, and sort order if applicable.
9. **Optimize only after measuring** if the volume of intermediate records is large; do not sacrifice code clarity based on performance guesses.

## 11. Self-Check

**Question 1.** A method takes `List<OrderLine>`, computes the total amount and discount rate for each line, and then sorts by total amount. Those three values are only needed inside this method. Where should the intermediate type be declared?

**Answer:** A local record right inside the method, such as `record ComputedLine(String sku, long totalCents, int discountPercent) {}`, if it helps the processing steps preserve multiple named, strongly typed fields.

**Question 2.** Why is the snippet below invalid?

~~~java
// Illustrative code inside a method.
int minimum = 10;
record Score(int value) {
    boolean passed() {
        return value >= minimum;
    }
}
~~~

**Answer:** Local records are implicitly static; their body cannot capture the enclosing method's `minimum` variable. You can pass a precomputed boolean `passed` or include `minimum` in the components if the threshold really needs to be stored.

**Question 3.** Do `new Key("N", "BOOK")` and `new Key("N", "BOOK")` merge into a single key in `HashMap<Key, ...>` if `Key` is `record Key(String warehouse, String sku) {}`?

**Answer:** Yes, because the default `equals`/`hashCode` uses the component values; the two strings have equal contents.

**Question 4.** Does declaring a local record inside a method guarantee that every instance dies as soon as the method returns?

**Answer:** No. **Type-name** scope and **object** lifetime are different. An object can remain referenced through a type visible to the caller, though when a stable API is needed, the result type should be defined outside the method.

**Question 5.** A local record has two components: `String sku` and `List<Item> items`. Can you claim the object is completely immutable right after `new`?

**Answer:** No. The `items` field is final, but the list and the `Item` elements inside it can be mutable. Consider copying the structure, protecting accessors, and handling mutable elements as required.

**Question 6.** Does Java 17 require `--enable-preview` when declaring local records?

**Answer:** No. Records became a standard feature in Java 16, so `javac --release 17` compiles this syntax directly.

## References

- [Oracle Java 17 — Record Classes, Local Record Classes section](https://docs.oracle.com/en/java/javase/17/language/records.html): example of a local record inside a method for aggregated data; implicitly static restriction and auto-generated members.
- [Java Language Specification SE 17 — `14.3 Local Class and Interface Declarations](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.3): scope and valid modifiers for local records.
- [JLS SE 17 — `8.10 Record Classes](https://docs.oracle.com/javase/specs/jls/se17/html/jls-8.html#jls-8.10): structure, component fields, constructors, and record rules.
- [JLS SE 17 — `6.3 Scope of a Declaration](https://docs.oracle.com/javase/specs/jls/se17/html/jls-6.html#jls-6.3): scope of locally declared type names.
- [OpenJDK JEP 395 — Records](https://openjdk.org/jeps/395): standardization milestone of records in Java 16.
- [Java SE 17 — `Stream.toList()`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Stream.html#toList()): collecting results into an unmodifiable list.
- [Java SE 17 — `Map.merge()`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Map.html#merge(K,V,java.util.function.BiFunction)): accumulating values by composite key.

**Key takeaway:** A local record is a **named, type-checked data type declared solely within the scope where it is needed**. It is especially useful when a method builds multi-component intermediate tuples or needs value-based composite keys. Because local records are **implicitly static**, pass data into their components rather than letting the record body depend on outer local variables.