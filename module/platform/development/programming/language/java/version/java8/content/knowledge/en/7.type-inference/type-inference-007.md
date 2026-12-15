# Intersection Types and Multiple Interface Bounds in Java Type Inference

Java does not support a class extending multiple classes, yet an object can implement **multiple interfaces at once**. Sometimes a method needs an object that **simultaneously** has two or more capabilities—for instance, having both an identifier and comparability, or being both runnable and closeable. In those cases, **intersection types** and **multiple bounds** on type parameters are the exact tools for expressing the contract.

Core point: `A & B` denotes a type satisfying **both A and B**, not choosing A **or** B. In modern Java, intersection types appear through generic bounds, casts, type inference, and certain lambda/method reference target-type contexts. The syntax has existed since Java 8 and remains supported; this lesson focuses on techniques valuable in Java 17+ code.

## 1. Concept: "Both A and B"

Consider two independent interfaces:

```java
interface HasCode {
    String code();
}

interface HasAmount {
    long amount();
}
```

These are **illustrative definitions**, not a standalone program. If a class implements both:

```java
final class Invoice implements HasCode, HasAmount {
    @Override
    public String code() { return "INV-7"; }

    @Override
    public long amount() { return 250L; }
}
```

An `Invoice` satisfies both the `HasCode` and `HasAmount` contracts at once. Passing it only via a `HasCode` variable prevents the method from calling `amount()` directly because the **declared type** does not promise it; likewise with a `HasAmount` variable and `code()`.

With a generic bound:

```java
static <T extends HasCode & HasAmount> String describe(T item) {
    return item.code() + ":" + item.amount();
}
```

This is an **illustrative method**, which must be placed in the same context as the two interfaces above. The compiler guarantees that **every valid `T`** supports both `code()` and `amount()`. Thus, no separate casts for each capability are needed inside `describe`.

Meaning of an intersection type:

```text
             HasCode
                \
                 \   Invoice
                 /   implements both
                /
             HasAmount

T extends HasCode & HasAmount
=> every value of T must satisfy both contracts
```

The diagram above only illustrates type relationships; `&` here is not the bitwise-and or boolean-and operator used in value expressions.

## 2. Multiple Bounds: Exact Generic Syntax

A type parameter can have a first bound and subsequent bounds:

```java
<T extends InterfaceA & InterfaceB & InterfaceC>
```

In this declaration, the keyword `extends` appears **only once**, while bounds are joined by `&`. Every subsequent bound must be an **interface**. The first bound can be a **class or an interface**.

Valid example:

```java
static <T extends CharSequence & Comparable<? super T>>
T later(T left, T right) {
    return left.compareTo(right) >= 0 ? left : right;
}
```

This is an **illustrative method** placed inside a class. It requires `T` to be both a `CharSequence` and comparable with values of type `T`. `String` meets both conditions:

```java
String winner = later("Ada", "Binh"); // "Binh"
```

`CharSequence` provides `length()`, `charAt(...)`, and string-reading capabilities, while `Comparable<? super T>` enables `compareTo` with a compatible compared type. The method body can call matching methods from **any bound**.

### One Class Bound, Followed by Interface Bounds

```java
static <T extends Number & Comparable<T>>
T larger(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}
```

This is an illustrative method. `Number` is the class bound standing **first**; `Comparable<T>` is an interface bound. `Integer` and `BigDecimal` can each serve as `T` in **separate** valid invocations. The method does not promise it can take one `Integer` and one `BigDecimal` to compare directly under the same `T`.

**Invalid** examples:

```java
// WRONG: the class bound must precede interface bounds.
// <T extends Comparable<T> & Number>

// WRONG: cannot use two different class bounds.
// <T extends Number & Thread>

// WRONG: repeating extends for the second bound.
// <T extends Number extends Comparable<T>>
```

The lines above are commented-out error forms, **not runnable code**. Even though a class can implement two independent interfaces with valid methods, Java still permits **at most one class bound and it must come first**.

### Constraints on the Bound List

Simply writing multiple interface names after `&` is not always valid. The bounds must be consistently satisfiable: the same generic interface cannot appear with two incompatible parameterizations, and method requirements must not produce impossible signatures/return types.

```java
// WRONG: the same generic interface with two different type arguments.
// <T extends Comparable<String> & Comparable<Integer>>
```

Java has no way to create a class implementing both `Comparable<String>` and `Comparable<Integer>` as two independent generic realizations, due to erasure constraints and type-system consistency.

## 3. Why Use Bounds Instead of Accepting `Object` and Casting?

Compare two designs:

```java
// AVOID: taking Object prevents the compiler from enforcing the contract.
static String unsafe(Object input) {
    HasCode code = (HasCode) input;
    HasAmount amount = (HasAmount) input;
    return code.code() + ":" + amount.amount();
}
```

This is an illustrative method. A caller could pass an object implementing only `HasCode`, resulting in a `ClassCastException` at runtime when casting to `HasAmount`.

Generic version:

```java
static <T extends HasCode & HasAmount> String safe(T value) {
    return value.code() + ":" + value.amount();
}
```

Under normal Java invocations with full static types, the compiler rejects any argument that does not satisfy both interfaces. Inside the body, both methods are invoked without casts. This solution is also self-documenting for API documentation and IDEs.

Note: **generic bounds are not an external data validation mechanism**. Raw types, unchecked casts, and reflection can bypass certain compile-time guarantees; runtime types still have their own checks. Good design avoids unsafe casts at API boundaries.

## 4. Intersection Casts: Expressing an Intersection Type in an Expression

Beyond generic declarations, Java allows writing an intersection type in a **cast expression**:

```java
Object unknown = new Invoice();

HasCode view = (HasCode & HasAmount) unknown;
System.out.println(view.code()); // INV-7
```

This is an illustrative snippet depending on `Invoice` defined earlier. The cast requires the runtime object to be compatible with **both interfaces**. The expression `(HasCode & HasAmount) unknown` has an intersection type in expression context, though the variable `view` is declared as `HasCode`, so only `HasCode` methods can be called directly on that variable.

To use both capabilities, pass the **intersection-typed expression itself** into a method requiring multiple bounds:

```java
Object unknown = new Invoice();
String text = describe((HasCode & HasAmount) unknown);
// "INV-7:250"
```

Illustrative snippet depending on `describe` and `Invoice`. This is where **casting** meets **type inference**: the compiler can use the expression's intersection type as proof that the argument satisfies both bounds.

### What Does the Cast Check at Runtime?

If the object implements only one interface:

```java
Object onlyCode = (HasCode) () -> "X";
// describe((HasCode & HasAmount) onlyCode);
// Will fail with ClassCastException at runtime.
```

The first cast line is a valid illustration because `HasCode` has one abstract method and is a functional interface. The next line is commented out: a lambda object created with target `HasCode` does not automatically implement `HasAmount`. **Casting does not add new capabilities** to an object; it only verifies capabilities that actually exist.

Similarly, `(A & B) value` does not mean "accept if it is A, or if not then B is fine too": it is a **conjunctive requirement**, not a union type.

### Do Not Use `&` in Ordinary Variable Declarations

```java
// WRONG: this is not valid local-variable declaration syntax.
// HasCode & HasAmount both = new Invoice();
```

If you need a named type used in many places, define a combined interface:

```java
interface CodedAmount extends HasCode, HasAmount {}
```

Keep in mind that **Java uses nominal typing**: having `Invoice implements HasCode, HasAmount` does not automatically make `Invoice` a subtype of `CodedAmount`. To assign an `Invoice` to a `CodedAmount` variable, `Invoice` must directly or indirectly implement `CodedAmount`. If you do not want to modify the class, a helper with type parameter `<T extends HasCode & HasAmount>` is usually a good choice.

## 5. Intersection Types and Generic Method Type Inference

When calling a generic method, Java gathers **type constraints** from the call and target context to choose an appropriate type argument.

```java
static <T extends HasCode & HasAmount> long doubled(T value) {
    return value.amount() * 2;
}
```

This is an illustrative method. With:

```java
Invoice invoice = new Invoice();
long amount = doubled(invoice); // 500
```

The compiler can infer `T = Invoice`, because `Invoice` satisfies all bounds. Conversely:

```java
HasCode generalView = invoice;
// doubled(generalView); // Compile error: static type does not prove HasAmount.
```

Even though the runtime receiver is `Invoice`, **the variable `generalView` has static type `HasCode`**, so the compiler does not use "behind-the-scenes" runtime knowledge to assume it has `amount()`.

If the data boundary has genuinely verified both interfaces, you can cast validly or design the API to return a type carrying both contracts. However, do not add a cast just to silence a compile-time error without a guarantee about the runtime type.

### Inferring from Multiple Arguments

```java
static <T extends CharSequence & Comparable<? super T>>
T maxText(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}
```

This is an illustrative method. With two `String`s, `T` is determined easily. When arguments have **two different subtypes**, the compiler must find a type fitting *all* constraints and the target context. The result is not always just "the nearest common class name"; modern inference can even produce an intersection type. Therefore, let the compiler check it rather than trying to guess the type from a snippet of the hierarchy.

For complex APIs, you can use a clearly typed intermediate variable, split the method into easier-to-infer steps, or add a type witness like `ClassName.<Type>method(...)` when appropriate. A type witness specifies a type argument; **it does not waive required bounds**.

## 6. Intersection Types and Lambdas: A Valid Function Type Is Required

A lambda requires a **target type carrying a SAM contract**. An intersection can be a valid target if the functional part of the intersection still defines **a single functional interface** under JLS rules.

Example: one functional interface and one marker interface with no abstract methods:

```java
interface Tracked {}

java.util.function.IntUnaryOperator twice =
        (java.util.function.IntUnaryOperator & Tracked) n -> n * 2;
```

This is an illustrative snippet; `Tracked` must be placed in an accessible scope. The intersection `IntUnaryOperator & Tracked` has SAM `int applyAsInt(int)`; `Tracked` serves purely as a marker and adds no abstract method.

You can test:

```java
System.out.println(twice.applyAsInt(5)); // 10
System.out.println(twice instanceof Tracked); // true
```

The syntax `(IntUnaryOperator & Tracked) n -> ...` **does not mean casting an existing lambda to `Tracked`**. It provides an intersection target **when the lambda is converted into an object**, so the created object implements both interfaces according to the contract. This is an important contrast with the `onlyCode` object created earlier.

### Intersecting Two Interfaces That Describe One Compatible Function

An intersection can still be functional if the abstract methods can merge into a single valid SAM.

```java
interface Sender {
    void send(String message);
}

interface Reporter {
    void send(String message);
}

Sender combined = (Sender & Reporter) msg ->
        System.out.println(msg);
```

These are illustrative definitions and statement. Both interfaces share the **same signature and `void` return type**; the functionality can be treated as one shared contract. When creating the lambda with the intersection target, the object implements both interfaces. The variable `combined` is declared as `Sender`; to use it as a `Reporter`, an appropriately typed reference is needed.

### Intersecting Two Incompatible SAMs Is Not a Valid Lambda Target

```java
interface CanRun {
    void run();
}

interface CanClose {
    void close();
}

// WRONG: two distinct abstract methods; not a single SAM.
// Object invalid = (CanRun & CanClose) () -> System.out.println("go");
```

The interfaces above are illustrative definitions; the erroneous assignment is commented out. The two methods `run()` and `close()` cannot become a single functional method merely via an intersection cast.

**However**, an **ordinary class object** can still implement both:

```java
class RunAndClose implements CanRun, CanClose {
    @Override public void run() { System.out.println("go"); }
    @Override public void close() { System.out.println("closed"); }
}
```

The definition above is valid; `(CanRun & CanClose) new RunAndClose()` can cast successfully. **Being able to cast an object** and **being able to target a lambda** are two different things.

## 7. Using Intersections with `Runnable` and `AutoCloseable`

Many applications need an object that is both `Runnable` and `AutoCloseable`. A multiple-bound type parameter expresses this accurately:

```java
static <T extends Runnable & AutoCloseable> void execute(T job)
        throws Exception {
    try (job) {
        job.run();
    }
}
```

This is an illustrative method that must be placed in a class. **Java 9+** allows passing an already-declared, effectively final resource variable into `try (job)`; the example runs on Java 17+. If Java 8 support is required, declare the resource directly inside `try (...)` with a fresh variable, or use an appropriate lifecycle management API.

`try-with-resources` automatically calls `close()` after the block, even if the body throws an exception, following Java's exception-suppression rules. Because `AutoCloseable.close()` can throw checked `Exception`, the method above declares `throws Exception`.

Example implementing class:

```java
final class WorkUnit implements Runnable, AutoCloseable {
    @Override
    public void run() {
        System.out.println("running");
    }

    @Override
    public void close() {
        System.out.println("closed");
    }
}
```

This is an illustrative class. `execute(new WorkUnit())` is valid and **the output order is `running` then `closed`**. If the method took only `Runnable`, the compiler could not guarantee calling `close()`; if it took only `AutoCloseable`, it could not guarantee calling `run()`. Both bounds encode the API's constraint.

### Combined Interface or Generic Bounds?

You could define:

```java
interface ClosableTask extends Runnable, AutoCloseable {}
```

Use a **combined interface** when it represents a **stable domain concept** that implementors intentionally commit to. Use **generic multiple bounds** when a method coordinates **already-independent** capabilities without forcing every class to implement a new interface just to call a helper.

For example, a class that already has `implements Runnable, AutoCloseable` without `implements ClosableTask` is still valid for the generic `execute(T)`; it is not automatically a subtype of `ClosableTask`.

## 8. Class and Interface Bounds: Order Also Affects Erasure

Suppose:

```java
static <T extends Number & Comparable<T>> int compare(
        T left, T right) {
    return left.compareTo(right);
}
```

This is an illustration. Bound ordering matters at multiple levels:

1. **Syntax:** if there is a class bound, the class must come first.
2. **Contract:** every valid `T` must be both `Number` and `Comparable<T>`.
3. **Type erasure:** the erasure of a type variable is determined by the erasure of its **first bound**, so the choice of order even among interface bounds can affect the post-erasure signature and API binary compatibility.

Do not arbitrarily reorder bounds in a **public library API** without considering binary compatibility. The compiler inserts necessary checks/casts so generic code can invoke methods from other bounds; authors should not assume all generic information is preserved at runtime.

### Generics Do Not Generate a Named "Intersection Class" at Runtime

Java generics use **type erasure**. The type parameter `T` is erased to its first bound per JLS rules; no new JVM class named "`Number & Comparable`" is created for each combination. Compile time still validates the bounds, while runtime relies on mechanisms like classes/interfaces, object casts, and bridge methods where needed.

Therefore, **do not use reflection or type name strings** expecting an "intersection object" to exist as a separate class. An intersection type is part of **Java's type system**, not an object type with an independent constructor.

## 9. Wildcards Do Not Directly Support Multiple-Bounds Syntax

A common mistake:

```java
// WRONG: wildcard bounds do not use A & B syntax like type parameters.
// List<? extends HasCode & HasAmount> items;
```

This is an **illustrative error line**. `? extends HasCode` is valid, but wildcard syntax does not allow listing `& HasAmount` the way a type parameter declaration does.

A valid way is to create a generic method with a named type parameter:

```java
static <T extends HasCode & HasAmount> void printAll(
        java.util.List<T> values) {
    for (T value : values) {
        System.out.println(value.code() + ":" + value.amount());
    }
}
```

This is an illustrative method. If the source class already implements both interfaces, such as `Invoice`, `List<Invoice>` can be passed to `printAll`.

Alternatively, define a **named combined interface** and use `List<? extends CodedAmount>` if classes already implement `CodedAmount`. Do not use raw `List` or unchecked casts merely to simulate multiple bounds on a wildcard.

## 10. What Happens If Bounds Have Conflicting Methods?

An intersection type requires that all bounds can be satisfied together. Java does not randomly pick an implementation from two peer interfaces sharing the same default method.

```java
interface Left {
    default String label() {
        return "L";
    }
}

interface Right {
    default String label() {
        return "R";
    }
}

// This class cannot remain as-is without resolving the conflict.
// class Broken implements Left, Right {}
```

This is an illustrative example with the erroneous class commented out. How to implement it:

```java
class Combined implements Left, Right {
    @Override
    public String label() {
        return Left.super.label() + "/" + Right.super.label();
    }
}
```

The class above is valid and `new Combined().label()` returns `"L/R"`. **Multiple bounds do not bypass interface default-method inheritance/overriding rules.** If a combination of interfaces cannot be validly implemented together, neither casting nor type inference can "force" it into an implementable contract.

When bounds have abstract methods with compatible signatures, a class can implement a single method satisfying both contracts. When return types are incompatible, the compiler detects the inconsistency in the appropriate place. Always check **full signatures, return types, generic erasure, and accessibility**, not just method names.

## 11. Multiple Bounds and Method References

A method reference, like a lambda, is a **poly expression** and requires a matching target type. You can use it in generic APIs taking functions with type bounds, though you should not assume just looking at `Type::method` reveals all required capabilities.

Example:

```java
static <T extends CharSequence & Comparable<? super T>>
String report(T first, T second) {
    T winner = first.compareTo(second) >= 0 ? first : second;
    return winner.toString() + " (" + winner.length() + ")";
}
```

This is an illustrative method. Java knows `T` has `compareTo` and `length` from the two bounds. Usage:

```java
String result = report("An", "Binh"); // "Binh (4)"
```

A lambda scenario with an interface inheriting multiple capabilities:

```java
@FunctionalInterface
interface NamedRule extends java.util.function.Predicate<String>,
                            java.io.Serializable {
}
```

This is an **illustrative definition**: `Predicate<String>` supplies `boolean test(String)`, and `Serializable` is a marker interface; therefore, `NamedRule` has a valid SAM for lambdas:

```java
NamedRule rule = s -> s.length() > 2;
System.out.println(rule.test("Java")); // true
```

Combining a marker interface with a functional interface works. **Do not infer that every lambda serializes safely for long-term storage** just because a target includes `Serializable`. Lambda objects can change representation across code/runtime versions; serialization requires its own compatibility contract and strategy. If you only want to attach business metadata, an explicit class is usually easier to control.

## 12. Intersection Casts: Do Not Use Them to Replace Clear API Design

Intersection casts are useful, yet should be an intentional tool. Consider when a library returns `Object`:

```java
Object response = getResponseFromLegacyBoundary();
// Runtime type of response is uncertain.
```

This is a **mock illustrative snippet** (the method `getResponseFromLegacyBoundary` does not exist in the JDK). Writing directly:

```java
// RISKY: only runs if the runtime object actually satisfies both.
// String output = describe((HasCode & HasAmount) response);
```

carries the risk of `ClassCastException`. Modern design prefers returning a type with an exact contract from the start: generic return types, named combined interfaces, sealed hierarchies when suitable, or clear DTO classes. If data is genuinely dynamic, **check each capability** before handling:

```java
if (response instanceof HasCode code
        && response instanceof HasAmount amount) {
    System.out.println(code.code() + ":" + amount.amount());
} else {
    throw new IllegalArgumentException(
            "Response lacks required capabilities");
}
```

This is an **illustrative snippet requiring `response` in scope**, using pattern matching for `instanceof` standardized in Java 16. It clearly expresses both valid and error branches instead of letting a cast throw an uncontextualized error.

**Important note:** the syntax `instanceof HasCode & HasAmount` **is invalid**. Here there are **two separate `instanceof` checks** combined with logical `&&`. Intersection type syntax in a *casting context* uses `(HasCode & HasAmount) expression`, not a single `instanceof` check.

## 13. Complete Java 17+ Program: All Key Techniques

The following example verifies in one file:

- A class implementing two independent interfaces passed through a multi-bound generic method.
- Inferring `T` with the intersection of `CharSequence` and `Comparable<? super T>`.
- A lambda with an intersection target combining a functional interface and a marker interface.
- An object cast to an intersection type at a call site.
- A resource that is both `Runnable` and `AutoCloseable` used in `try-with-resources`.
- A pattern-matching `instanceof` branch checking two interfaces without relying on an unchecked cast.

Save as **IntersectionBoundsDemo.java**:

```java
import java.util.List;
import java.util.function.IntUnaryOperator;

public class IntersectionBoundsDemo {

    interface HasCode {
        String code();
    }

    interface HasAmount {
        long amount();
    }

    static final class Invoice implements HasCode, HasAmount {
        private final String code;
        private final long amount;

        Invoice(String code, long amount) {
            this.code = code;
            this.amount = amount;
        }

        @Override
        public String code() {
            return code;
        }

        @Override
        public long amount() {
            return amount;
        }
    }

    static <T extends HasCode & HasAmount> String describe(T item) {
        return item.code() + ":" + item.amount();
    }

    static <T extends CharSequence & Comparable<? super T>>
    T later(T first, T second) {
        return first.compareTo(second) >= 0 ? first : second;
    }

    interface Tracked {
    }

    static final class WorkUnit implements Runnable, AutoCloseable {
        boolean closed;

        @Override
        public void run() {
            System.out.println("running");
        }

        @Override
        public void close() {
            closed = true;
            System.out.println("closed");
        }
    }

    static <T extends Runnable & AutoCloseable> void execute(T job)
            throws Exception {
        try (job) {
            job.run();
        }
    }

    public static void main(String[] args) throws Exception {
        Invoice first = new Invoice("INV-7", 250L);
        Invoice second = new Invoice("INV-8", 75L);

        System.out.println("direct: " + describe(first));

        List<String> descriptions = List.of(first, second)
                .stream()
                .map(IntersectionBoundsDemo::describe)
                .toList();
        System.out.println("mapped: " + descriptions);

        System.out.println("later: " + later("Ada", "Binh"));

        IntUnaryOperator twice = (IntUnaryOperator & Tracked)
                value -> value * 2;
        System.out.println("lambda: " + twice.applyAsInt(7));
        System.out.println("tracked: " + (twice instanceof Tracked));

        Object fromBoundary = second;
        System.out.println("cast: " +
                describe((HasCode & HasAmount) fromBoundary));

        WorkUnit work = new WorkUnit();
        execute(work);
        System.out.println("closedFlag: " + work.closed);

        Object candidate = first;
        if (candidate instanceof HasCode code
                && candidate instanceof HasAmount amount) {
            System.out.println("checked: "
                    + code.code() + ":" + amount.amount());
        }
    }
}
```

Compile and run with **JDK 17 or later**:

```bash
javac IntersectionBoundsDemo.java
java IntersectionBoundsDemo
```

**Expected output (stdout):**

```text
direct: INV-7:250
mapped: [INV-7:250, INV-8:75]
later: Binh
lambda: 14
tracked: true
cast: INV-8:75
running
closed
closedFlag: true
checked: INV-7:250
```

**Step-by-step explanation:**

1. `Invoice` implements both `HasCode` and `HasAmount`, so `describe(first)` is accepted without casting.
2. `map(IntersectionBoundsDemo::describe)` uses a method reference to a **generic method**; on a `Stream` of `Invoice`, the compiler infers the appropriate type and produces the two formatted strings.
3. `later("Ada","Binh")` receives `String` satisfying `CharSequence & Comparable<? super String>`; lexicographical `String.compareTo` orders `"Binh"` greater than `"Ada"`.
4. `(IntUnaryOperator & Tracked) value -> value * 2` is a lambda target-typed with a functional intersection type, so `applyAsInt(7)` returns `14` and the object answers `true` to `instanceof Tracked`.
5. `fromBoundary` is declared as `Object`, yet holds `Invoice` at runtime, so casting to `HasCode & HasAmount` succeeds. If replaced by an object not satisfying both interfaces, the cast would fail at runtime.
6. `execute(work)` receives `WorkUnit` satisfying both `Runnable` and `AutoCloseable`. The block invokes `run()` first; on exiting the block, `try-with-resources` calls `close()`. Thus `running`, `closed`, and `closedFlag: true` appear in that exact order.
7. Two `instanceof` patterns check capabilities independently before accessing them; this case outputs `INV-7:250`.

The example uses only currently supported APIs. It has no external dependencies, does not serialize lambdas, and uses no raw types or unchecked casts.

## 14. Common Mistakes When Using Intersections and Multiple Bounds

### Mistake 1 — Using a Comma Instead of `&`

```java
// WRONG:
// static <T extends HasCode, HasAmount> void show(T x) {}
```

Commas in a generic declaration separate **different type parameters**, not multiple bounds on **the same type parameter**. To require a single `T` to satisfy both, write:

```java
static <T extends HasCode & HasAmount> void show(T x) {
    System.out.println(x.code() + ":" + x.amount());
}
```

This is an illustrative method; the two previously defined interfaces are required.

### Mistake 2 — Writing Two Classes in One Bound

```java
// WRONG: Java classes do not have multiple inheritance via extends.
// <T extends Number & Thread>
```

A type parameter can have **multiple interface bounds**, but at most one bound may be a class and it must come first.

### Mistake 3 — Thinking `implements A, B` Means `implements C extends A, B`

```java
interface A {}
interface B {}
interface C extends A, B {}

class AB implements A, B {}

// WRONG: AB is not automatically a subtype of C.
// C value = new AB();
```

The definitions in the illustrative snippet are valid; the erroneous assignment is commented out. Java is **nominally typed**. If type `C` is required, the class must explicitly implement `C` or extend a type that implements `C`. Do not use unchecked casts to bypass this rule.

### Mistake 4 — Thinking an Intersection Cast Grants Extra Interfaces

```java
Object value = new Object();
// WRONG AT RUNTIME: this Object does not satisfy Runnable and AutoCloseable.
// Object both = (Runnable & AutoCloseable) value;
```

Casting only checks; it does not "equip" behavior. When combined with a lambda, an intersection target can cause the generated lambda object to implement additional marker interfaces, but that is **target-typed lambda creation**, not upgrading an existing object.

### Mistake 5 — Creating a Lambda for Two Independent SAMs

```java
interface Openable { void open(); }
interface Closable { void close(); }

// WRONG: intersection of two incompatible SAMs is not functional.
// Object action = (Openable & Closable) () -> {};
```

You need a **concrete** class/record or adapter implementing both, or redesign the interface if both behaviors actually form a single contract.

### Mistake 6 — Assuming Generics Guarantee No Runtime Casts

In generic code, erasure removes many type arguments. The compiler inserts necessary checks/casts when using additional bounds. Although that is proper Java compilation, it does not make an unsafe cast or raw type safe. Ensure call sites and declared types match the contract.

### Mistake 7 — Making Serialization the Main Reason to Use Intersection Lambdas

The syntax `(Runnable & Serializable) () -> ...` is type-valid, yet persisting serialized lambdas to restore across code versions is a maintenance hazard. Unless there is an explicit serialization contract, use a data type with a stable format to store state and recreate behavior from data at runtime.

### Mistake 8 — Overengineering

If every value in a system shares one clear domain concept, repeating `<T extends A & B & C>` across many methods can make the API hard to read. Consider a named combined interface to express the role. Conversely, if only a temporary utility method needs two independent capabilities, multiple bounds are a reasonable tool without creating another hierarchy.

## 15. Procedure for Inferring and Testing Intersection Types

When reading a signature like `<T extends A & B>`:

1. **Define the contract:** what methods or properties do `A` and `B` actually provide? Are there conflicting default or abstract methods?
2. **Check bound placement:** is there a class bound? If so, is it first? Are all remaining bounds interfaces?
3. **Determine the argument's static type:** a variable of type `A` does not qualify for `T extends A & B` even if the runtime object also happens to be `B`.
4. **Inspect type inference:** can the compiler find a `T` satisfying every constraint from arguments and target context?
5. **If using an intersection cast:** does the runtime object genuinely implement every component? Otherwise it throws `ClassCastException`.
6. **If using a lambda/method reference:** does the intersection have a valid SAM? Marker/default methods add no abstract methods, while two incompatible SAMs make the target invalid.
7. **If it is a public API:** should a clearer named combined interface be used? Does it affect erasure/binary compatibility?
8. **Test failure cases:** argument satisfying only `A`, only `B`, two interfaces with conflicting defaults, input coming from `Object`, unexpected generic types.

### Exercise 1 — Adding a Capability

Given `interface HasName { String name(); }` and `interface HasAge { int age(); }`, write `static <T extends HasName & HasAge> String summary(T person)` combining name and age. **Hint:** the compiler allows calling both `name()` and `age()` on the `T` variable.

### Exercise 2 — Static Type vs. Actual Type

A class `Person` implements `HasName` and `HasAge`, yet a variable is declared as `HasName p = new Person();`. Why does `summary(p)` fail even though the runtime object is `Person`? **Answer:** static type `HasName` does not guarantee the `HasAge` bound. You must express the full contract at the call site.

### Exercise 3 — Lambda Intersection with a Marker

Create `interface Marked {}` and write a lambda of the form `(IntPredicate & Marked) n -> n > 0`. Check `test(5)` and `instanceof Marked`. **Guided answer:** `true` and `true`.

### Exercise 4 — Two Different SAMs

Why can't you write `(Runnable & AutoCloseable) () -> ...` directly to get both `run` and `close`? **Answer:** this intersection does not have a single valid SAM; a class implementing both is needed.

### Exercise 5 — Risky Casts

An API returns `Object`. Write a check combining `instanceof HasName` and `instanceof HasAge` with `&&` before accessing them. Explain why this check is not the same as `instanceof HasName & HasAge` (which is syntactically invalid).

### Exercise 6 — Bound Signatures and Erasure

Evaluate two signatures:

```java
static <T extends CharSequence & Comparable<? super T>>
int compareText(T a, T b) {
    return a.compareTo(b);
}

static <T extends Number & Comparable<T>>
int compareNumber(T a, T b) {
    return a.compareTo(b);
}
```

**Question:** what do the two bounds enforce? From which bound does the erasure of `T` start in each method? **Answer:** both require two capabilities simultaneously; the first bounds are `CharSequence` and `Number`, respectively, which serve as the basis for erasing the type variable.

### Exercise 7 — API Design

When should you create `interface IdentifiedAndPriced extends HasCode, HasAmount`, and when should you choose `<T extends HasCode & HasAmount>`? **Hint:** consider whether this is a stable domain role or just a method-level requirement, and whether existing classes already implement the combined interface.

## 16. Concise Takeaways

- **Intersection type** `A & B` expresses **must satisfy both A and B simultaneously**.
- **Multiple bounds** `<T extends A & B>` let generic code access capabilities from both interfaces with compile-time checking.
- **Class bound**, if present, must come first; subsequent bounds must be interfaces.
- **Intersection cast** `(A & B) expression` checks runtime capabilities; it does not add interfaces to an object.
- **Lambda target intersection** is valid only when the intersection type has a single SAM under Java's rules; a functional interface + marker interface is the common case.
- **Nominal typing** means implementing `A` and `B` separately does not automatically implement a new interface `C extends A,B`.
- **Type inference** relies on static types and all bounds, not on the compiler "knowing" which runtime object will appear.
- **Erasure** still applies; the first bound matters when designing generic APIs and binary compatibility.
- Use casts only when justified by runtime types. Prefer clear type and API contracts before reaching for casting tricks.

### Official Documentation

- [JLS §4.9 — Intersection Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.9)
- [JLS §4.4 — Type Variables and Bounds](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.4)
- [JLS §5.5 — Casting Contexts](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.5)
- [JLS §9.8 — Functional Interfaces](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.8)
- [JLS §18 — Type Inference](https://docs.oracle.com/javase/specs/jls/se25/html/jls-18.html)
- [Java SE 25 — java.util.function.IntUnaryOperator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/IntUnaryOperator.html)
