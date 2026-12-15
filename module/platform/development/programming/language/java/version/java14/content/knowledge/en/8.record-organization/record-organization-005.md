# Adding Instance Methods for Data-Coupled Behavior in `record` (Modern Java)

## 1. Why Does a `record` Still Need Instance Methods?

A `record` represents a **tuple of data with explicitly declared components** (*record components*). When that data needs to be interpreted, checked, computed upon, or used to produce a new value based on existing state, you can declare **instance methods** directly inside the `record` body. This keeps data-related behavior right next to the data it operates on.

Simple example:

```java
record Rectangle(int width, int height) {
    long area() {
        return (long) width * height;
    }

    boolean isSquare() {
        return width == height;
    }
}
```

This is a complete `record` declaration, though not yet a program with `main`. The two methods `area()` and `isSquare()` are called on **an instance** of `Rectangle`:

```java
Rectangle shape = new Rectangle(4, 6);
System.out.println(shape.area());     // 24
System.out.println(shape.isSquare()); // false
```

The usage snippet sits inside a Java method that can access `Rectangle`.

- `width` and `height` are **state-holding components**; Java generates `private final` fields, the canonical constructor, and the corresponding accessors `width()`/`height()`.
- `area()` and `isSquare()` are **additional behavior**. They are declared by the programmer; Java does not generate these domain methods automatically.
- The area value is **derived data** (*derived value*). We compute it from `width` and `height` when needed, rather than declaring an extra field to store the area.
- Methods can use component names directly inside the record body; from the outside, callers must invoke accessors such as `shape.width()`.

**Version status:** Records appeared in Java 14 as a preview feature, became a standard feature in Java 16, and work normally on JDK 17, 21, and newer releases. All examples in this lesson use stable syntax; `--enable-preview` is not needed.

## 2. Structure of a Record with Additional Behavior

General template:

```java
record RecordName(TypeA first, TypeB second) {
    // Optional: validate and normalize inputs.
    RecordName {
        // validate / normalize first, second
    }

    // Instance method: accesses the instance's state.
    ReturnType calculate() {
        // return result computed from first and second
    }

    // Static method: operates via the type name, no this.
    static RecordName factory(TypeA first, TypeB second) {
        return new RecordName(first, second);
    }
}
```

This is an **illustrative syntax skeleton**: `TypeA`, `TypeB`, and `ReturnType` must be replaced with actual Java types; comments inside the constructor do not establish specific validation rules.

A `record` may declare:

- A canonical constructor or compact constructor to validate/normalize components.
- Regular instance methods, with parameters, return values, thrown exceptions, overloads, and appropriate modifiers such as `public` or `private`.
- `static` methods, `static final` constants, nested classes or interfaces, and interface implementations.
- Permitted overrides such as `toString()`, `equals(Object)`, `hashCode()`, or component accessors when there is a clear reason. In normal cases, let the generated methods preserve record semantics.

However, a `record` **does not allow declaring additional instance fields** beyond those generated from the header; it cannot have instance initializers; it is implicitly `final` and extends `java.lang.Record`, so it cannot extend another class. Methods can still be sophisticated, but **they do not turn a record into a class with arbitrary mutable instance state storage**.

## 3. Using Components and Accessors Inside Instance Methods

Consider a record representing an order line:

```java
record OrderLine(String sku, int quantity, long unitPriceVnd) {
    long totalVnd() {
        return Math.multiplyExact(unitPriceVnd, quantity);
    }

    String summary() {
        return sku + " / " + quantity + " / " + totalVnd();
    }
}
```

This is a syntactically complete record; the example omits validation to focus on demonstrating component access. Calling `new OrderLine("BOOK", 2, 50_000).totalVnd()` returns `100000`.

Inside the record body:

- `sku`, `quantity`, and `unitPriceVnd` are fields of the current instance and can be read directly.
- You can write `this.sku` or `this.quantity()` to clarify intent; when reading components inside the record, either field names or accessors work.
- From the outside, the corresponding instance fields have `private` access; callers must use `line.sku()`, `line.quantity()`, and `line.unitPriceVnd()`.
- `summary()` can call `totalVnd()` just like any other instance method, avoiding duplication of the calculation formula.

`Math.multiplyExact(long, long)` is used to **detect overflow**: when two individually valid values have a product exceeding the `long` range, Java throws `ArithmeticException`. This is a sound choice when monetary or unit-count totals must not silently overflow; when an application needs numbers exceeding `long` or complex tax/currency calculations, choose an appropriate type and calculation policy such as `BigDecimal`.

## 4. Complete Java 17+ Example: Data-Coupled Behavior

The following program uses a record with validation, calculation methods, conditional queries, formatted description, a method producing a new instance, a constant, and a static factory. The record also implements an interface so behavior can be invoked through a shared contract.

**File `Main.java`:**

```java
import java.util.Objects;

public class Main {
    interface Billable {
        long totalVnd();
    }

    record OrderLine(String sku, int quantity, long unitPriceVnd)
            implements Billable {
        private static final int BULK_THRESHOLD = 10;

        OrderLine {
            sku = Objects.requireNonNull(sku, "sku").strip();
            if (sku.isEmpty()) {
                throw new IllegalArgumentException("SKU must not be blank");
            }
            if (quantity <= 0) {
                throw new IllegalArgumentException("Quantity must be positive");
            }
            if (unitPriceVnd < 0) {
                throw new IllegalArgumentException("Price must not be negative");
            }
        }

        @Override
        public long totalVnd() {
            return Math.multiplyExact(unitPriceVnd, quantity);
        }

        public boolean isBulk() {
            return quantity >= BULK_THRESHOLD;
        }

        public OrderLine withQuantity(int newQuantity) {
            return new OrderLine(sku, newQuantity, unitPriceVnd);
        }

        public String description() {
            return sku + ": " + quantity + " x " + unitPriceVnd
                    + " = " + totalVnd() + " VND";
        }

        public static OrderLine gift(String sku) {
            return new OrderLine(sku, 1, 0);
        }
    }

    public static void main(String[] args) {
        OrderLine line = new OrderLine("  JDK-21  ", 3, 120_000);
        System.out.println(line.sku());
        System.out.println(line.totalVnd());
        System.out.println(line.isBulk());
        System.out.println(line.description());

        OrderLine larger = line.withQuantity(12);
        System.out.println(line.quantity());
        System.out.println(larger.totalVnd());
        System.out.println(larger.isBulk());
        System.out.println(line.equals(larger));

        OrderLine same = new OrderLine("JDK-21", 3, 120_000);
        System.out.println(line.equals(same));

        Billable bill = larger;
        System.out.println(bill.totalVnd());

        System.out.println(OrderLine.gift("GIFT").totalVnd());
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac -encoding UTF-8 Main.java
java Main
```

**Exact stdout:**

```text
JDK-21
360000
false
JDK-21: 3 x 120000 = 360000 VND
3
1440000
true
false
true
1440000
0
```

The program is written to run standalone. `OrderLine` and `Billable` are nested types inside `Main`; using a nested `record` like this is completely valid.

### Method-by-Method Breakdown

**`totalVnd()` — computing a value from components**

`3 × 120000 = 360000`. The method can be called repeatedly without storing a precomputed `total` field. Because `unitPriceVnd` and `quantity` are final fields of the record, this result does not change for the same instance when components are primitives. Choosing `Math.multiplyExact` catches products that cannot be represented by `long`.

**`isBulk()` — expressing a business condition**

The condition of quantity `10` or greater is placed in a clearly named method. `line.isBulk()` is `false` when `quantity = 3`, while `larger.isBulk()` is `true` when `quantity = 12`. The constant `BULK_THRESHOLD` is `static final`, shared by the record type, does not become a component, does not appear in the constructor, and does not participate in record equality.

**`description()` — presenting data**

The method uses the components and reuses `totalVnd()` to produce a readable description. This formatting is intended for the example; in large applications, if presentation depends on locale/language or JSON serialization, complex formatting responsibilities should live in a dedicated class rather than stuffing everything into the record.

**`withQuantity(int)` — creating a new value while preserving the original**

`line.withQuantity(12)` creates **a new `OrderLine`**. The constructor runs again so invariants are checked. The `line` instance still has `quantity = 3`, while `larger` has `quantity = 12` and a new total of `1440000`. The two records are not equal because their `quantity` components differ.

**`gift(String)` — `static` factory**

This method is called on the **type name** `OrderLine.gift("GIFT")`, creating an order line with quantity `1` and unit price `0`. Being `static`, it has no `this` and cannot directly read the state of a specific instance. The returned value still passes through the constructor and validation like any other creation path.

**`implements Billable` — implementing an interface**

`totalVnd()` has `public` visibility because interface methods are also `public`. After assigning `Billable bill = larger`, callers can invoke `bill.totalVnd()` without knowing the concrete implementing class. A record is implicitly `final`, yet **implements interfaces normally**.

## 5. Important Distinction: Computed Behavior vs. Stored State

You can add as many sensible methods as needed, but **you cannot add a new instance field** to cache a computed result:

```java
// Intentionally invalid: records do not allow extra declared instance fields.
record InvalidRectangle(int width, int height) {
    private long cachedArea; // Compilation error.
}
```

This code is intentionally invalid to illustrate the rule. A record only has instance fields corresponding to the components listed in the header. If `area` is needed, compute it in a method:

```java
record Rectangle(int width, int height) {
    Rectangle {
        if (width < 0 || height < 0) {
            throw new IllegalArgumentException("Negative dimension");
        }
    }

    long area() {
        return (long) width * height;
    }
}
```

If a derived result is expensive and must be cached per instance, reconsider the model: a regular class or an external cache with an explicit policy may be more appropriate. Do not try to work around this with a `static` field, because `static` is shared at the type level and does not hold a distinct value per object.

### Methods Can Return New Objects

To express a value transformation:

```java
record Point(int x, int y) {
    Point moveBy(int dx, int dy) {
        return new Point(
                Math.addExact(x, dx),
                Math.addExact(y, dy)
        );
    }
}
```

Example:

```java
Point oldPoint = new Point(2, 5);
Point newPoint = oldPoint.moveBy(3, -2);

System.out.println(oldPoint); // Point[x=2, y=5]
System.out.println(newPoint); // Point[x=5, y=3]
```

These are standalone snippets to be placed in an appropriate context, not replacements for `Main.java` above. `moveBy` returns **a new record**, leaving `oldPoint` unchanged. The record's `x` and `y` components have `final` fields and no auto-generated setters.

### Do Not Interpret "Immutable Record" as "All Behavior Is Pure"

A record's components have `final` fields, but Java **does not forbid record methods from performing I/O, mutating static state, or calling mutating methods on a mutable object referenced by a component**. For example:

```java
record CounterView(StringBuilder builder) {
    void append(String suffix) {
        builder.append(suffix);
    }
}
```

This is valid Java code, but `StringBuilder` is **mutable**: calling `append` modifies the builder's contents even though the component reference is final. Hence, records provide only **shallow immutability** (*shallow immutability*). If a record design genuinely requires stable value semantics, choose immutable components or perform proper defensive copying.

## 6. Methods and Invariants in Compact Constructors

Instance methods can assume that invariants were already checked by the constructor before the instance is used normally:

```java
record Distance(int kilometers) {
    Distance {
        if (kilometers < 0) {
            throw new IllegalArgumentException("Distance cannot be negative");
        }
    }

    boolean isLongTrip() {
        return kilometers >= 100;
    }

    Distance plus(Distance other) {
        java.util.Objects.requireNonNull(other, "other");
        return new Distance(Math.addExact(kilometers, other.kilometers));
    }
}
```

This is a standalone record declaration. Because the constructor prevents creating a negative `Distance`, `isLongTrip()` only has to deal with valid data. `plus` produces a new value, invokes the constructor to preserve invariants, and uses `Math.addExact` to avoid silent overflow.

**Special note on compact constructors:** inside the `Distance { ... }` block, the component fields have not yet been assigned by Java from the constructor parameters until the block finishes normally. When validating or normalizing, use the **`kilometers` parameters** directly; do not call an instance method that relies on an unassigned component field assuming it already holds the input value. Once construction completes, instance methods read the established state.

When string normalization is needed:

```java
record Code(String value) {
    Code {
        value = java.util.Objects.requireNonNull(value, "value").strip();
        if (value.isEmpty()) {
            throw new IllegalArgumentException("Blank code");
        }
    }

    boolean startsWithJ() {
        return value.startsWith("J");
    }
}
```

`new Code("  J17  ").startsWithJ()` returns `true` and the `value()` accessor returns `"J17"`. Reassigning the `value` parameter inside the compact constructor ensures that the **stored** value is the normalized one.

## 7. Record Methods and `equals`/`hashCode`/`toString`

Alongside constructors and accessors, Java automatically provides `equals(Object)`, `hashCode()`, and `toString()` based on the record components (if the developer does not override them).

```java
record Product(String code, long priceVnd) {
    boolean isFree() {
        return priceVnd == 0;
    }
}
```

`new Product("A", 0)` and another `new Product("A", 0)` instance are **equal according to `equals`**, because their components are equal. The `isFree()` method **is not a component**, so it does not directly participate in the comparison. This makes sense because `isFree()` is completely derived from `priceVnd`.

Changing the code of `isFree()` does **not automatically change** how the record is constructed or which parts are compared. By contrast, adding a new component to the header affects the constructor, accessors, and default equality; that is a data-contract change that requires careful review.

Occasionally there is reason to override `toString()` to control displayed output, or override `equals` and `hashCode` for special domain rules. When doing so, you must maintain the equality contract, consistency with components, and record requirements. For objects simply representing a data tuple, **keeping the defaults is usually clearer and less error-prone**.

## 8. Instance Methods vs. `static` Methods

| Question | Instance method | `static` method |
| --- | --- | --- |
| How is it called? | `line.totalVnd()` | `OrderLine.gift("GIFT")` |
| Does it have `this`? | Yes | No |
| Can it read the current instance's components directly? | Yes | No, unless it receives an instance as a parameter |
| What is it used for? | Calculations, checks, transformations based on an object's state | Factories, standalone utilities, type-wide logic |
| Does it become a record component? | No | No |

Example of a static helper vs. instance operation working with provided data:

```java
record Pair(int left, int right) {
    int sum() {
        return Math.addExact(left, right);
    }

    static Pair zeros() {
        return new Pair(0, 0);
    }
}
```

`new Pair(1, 2).sum()` returns `3`; `Pair.zeros().sum()` returns `0`. You cannot write `static int sum() { return left + right; }` without a concrete object, because `left` and `right` are instance state.

**Choose an instance method** when the logic makes direct sense on the record's state and calling `object.method()` communicates intent clearly. Choose `static` when constructing instances or performing computations not tied to an existing object.

## 9. Implementing Interfaces and Controlling Visibility

A record can implement interfaces, including interfaces declaring behavioral methods:

```java
interface HasArea {
    long area();
}

record Box(int width, int height) implements HasArea {
    Box {
        if (width < 0 || height < 0) {
            throw new IllegalArgumentException("Dimensions must be non-negative");
        }
    }

    @Override
    public long area() {
        return (long) width * height;
    }
}
```

These are two type declarations; to run them, place them in a valid location inside a Java file or enclosing class.

`@Override` lets the compiler verify the exact signature; the method implementing an interface method must be `public`. A record can implement **multiple interfaces**, though it still cannot `extends` a chosen class or be subclassed itself (since records are `final`).

Helper methods that do not belong in the public API can be declared `private`:

```java
record EmailLabel(String value) {
    String masked() {
        return value.length() <= 3 ? "***" : firstThree() + "***";
    }

    private String firstThree() {
        return value.substring(0, 3);
    }
}
```

`masked()` is an instance method using the `private` helper `firstThree()`. This is an illustrative example of code organization; it lacks validation for `value`, and the example's masking rule should not be used as a real security measure. If an application needs to hide sensitive data, apply proper security policies and validation.

## 10. Situations Requiring Special Attention

### 10.1 Do Not Try to Write Setters Like a Mutable Data Class

The following code is **intentionally invalid**:

```java
record Counter(int value) {
    void setValue(int value) {
        this.value = value; // Error: component field is final.
    }
}
```

To update a value type, return a new record:

```java
record Counter(int value) {
    Counter increment() {
        return new Counter(Math.addExact(value, 1));
    }
}
```

`increment()` produces a new value; the old instance keeps its original `value`.

### 10.2 Do Not Add Instance-Level Cache Fields

`record Item(int price) { private int cachedTax; }` is **invalid** because records forbid declaring extra instance fields. If the problem genuinely requires cached state, consider another model or an external cache with explicit rules. Do not add a component to the header merely as a workaround when you do not want it to become public data and part of equality.

### 10.3 Do Not Confuse Accessors with JavaBean Getters

`record User(String name) {}` generates the `name()` method. It **does not generate** `getName()`. If a specific framework relies on legacy JavaBean conventions, check its version and actual record/constructor binding support. You can add an extra `getName()` method when genuinely necessary:

```java
record User(String name) {
    String getName() {
        return name;
    }
}
```

However, adding fallback getters to every record is not a mandatory rule; with modern APIs that already support records, the `name()` accessor is usually sufficient.

### 10.4 Validation and Overflow

A method can throw an exception even when the constructor succeeded in creating the record. In `Main.java`, `totalVnd()` uses `Math.multiplyExact`; if the product of unit price and quantity exceeds `Long.MAX_VALUE`, it throws `ArithmeticException`. Depending on requirements, you can validate the product at record construction time or detect it at calculation time, provided the contract is documented clearly and tested.

### 10.5 Do Not Treat a "Record with Methods" as a Mutable Entity

Records fit **values** and data snapshots, even when they have many methods. If an object requires stable identity, a long lifecycle, continuous state mutation, a framework-mandated no-arg constructor, or mutable properties, a regular class may be more suitable. Adding a `rename()` method to a record does not make it a mutable entity: the clean approach for a value-oriented design is to return a new record.

## 11. Testing Record Methods

When testing additional methods, cover both calculation results and value-preservation contracts:

1. **Correct calculation:** `new OrderLine("A", 2, 50_000).totalVnd()` must equal `100000`.
2. **Boundary conditions:** `isBulk()` must be `false` at `9` and `true` at `10`.
3. **Original instance unchanged:** after `withQuantity(10)`, `original.quantity()` retains its initial value.
4. **Invariant preservation:** `withQuantity(0)` must be rejected by the constructor just like `new OrderLine(..., 0, ...)`.
5. **Equality remains component-based:** two records with identical components are equal, regardless of how many computed methods they have.
6. **No silent arithmetic overflow:** if the total exceeds `long` range, expect `ArithmeticException` from `Math.multiplyExact`.

Example check right inside a `main` method or Java test that can access `OrderLine`:

```java
OrderLine one = new OrderLine("A", 9, 100);
OrderLine two = one.withQuantity(10);

System.out.println(one.isBulk());        // false
System.out.println(two.isBulk());        // true
System.out.println(one.quantity());      // 9
System.out.println(two.totalVnd());      // 1000
```

In this standalone test snippet, `OrderLine` must be accessible; if kept nested inside `Main`, you can reference `Main.OrderLine` from another class in the same package when visibility permits.

To test arithmetic errors, you can use JUnit Jupiter if the project already has that dependency, for example:

```java
// Snippet inside a @Test method, with JUnit Jupiter:
org.junit.jupiter.api.Assertions.assertThrows(
        ArithmeticException.class,
        () -> new OrderLine("A", 2, Long.MAX_VALUE).totalVnd()
);
```

`new OrderLine("A", 2, Long.MAX_VALUE)` is permitted by the current validation; `totalVnd()` throws when multiplying. This is a **test snippet requiring JUnit Jupiter** and will not compile standalone with `javac` unless the library is on the classpath.

## 12. When Should Behavior Live Inside a Record?

Put an instance method inside a record when:

- The method computes a result **directly and stably derived** from its components, such as `area()`, `totalVnd()`, or `isBulk()`.
- The method expresses a small rule on the value, making call sites shorter and avoiding duplicated conditions.
- The method produces **a new value** from the old one, such as `withQuantity(...)`, while reusing validation.
- The method fulfills an interface that makes sense for the record's value.

Consider placing logic elsewhere if the operation requires network/database connections, depends on multiple external services, maintains mutable state over time, or represents a large business workflow that no longer belongs specifically to the record's data. Placing methods near data should bring **clarity of responsibility**, not merely reduce the number of classes.

**Key takeaway:** A `record` lets you define regular **instance methods** to compute, validate, interpret, and derive new values from components. These methods **do not add extra instance fields**, do not alter default component-based equality, and do not make records mutable objects. Combine compact constructors to guard invariants, instance methods for data-coupled behavior, and static factories/interfaces when genuinely needed.

### Official References

- [JEP 395 — Records (standard since Java 16)](https://openjdk.org/jeps/395)
- [Java Language Specification — `8.10 Record Classes](https://docs.oracle.com/javase/specs/jls/se21/html/jls-8.html#jls-8.10)
- [Java SE API — Math.multiplyExact](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Math.html#multiplyExact(long,long))