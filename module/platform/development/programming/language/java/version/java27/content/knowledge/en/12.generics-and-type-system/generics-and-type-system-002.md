# Type Bounds and Multiple Bounds with extends

Generics allow classes, interfaces, and methods in Java 27 to work with multiple data types while still being type-checked by the compiler. However, a general type like `T` does not inherently have specialized methods. A **type bound** specifies which actual types are permitted in place of `T` and which capabilities generic code is allowed to use.

For example, an algorithm that needs an object to be both a `Number` and comparable can declare `<T extends Number & Comparable<T>>`. This is **multiple bounds**: the actual type must satisfy **all** bounds, not just one of them.

This article belongs to the **Generics and Type System** chapter in the **Java 27 and Related Knowledge** module. The syntax, rules, and examples below are based on the Java Language Specification (JLS) for Java SE 27. They represent current language features, do not require enabling Preview, and do not use legacy techniques such as raw types to bypass type checking.

## 1. Learning Objectives

After this lesson, learners will be able to:

- Distinguish between unbounded generics, generics with a single upper bound, and generics with multiple bounds.
- Read and write `<T extends SomeClass>`, `<T extends SomeInterface>`, and `<T extends Base & InterfaceA & InterfaceB>`.
- Explain why the `extends` keyword is also used with interfaces in type parameter declarations.
- Determine when an actual type satisfies all bounds and when the compiler rejects it.
- Distinguish `<T extends B>` from wildcards `? extends B` and `? super B`.
- Understand the limitations of type erasure, the significance of the leftmost bound, and the difference between compile-time checking and runtime type information.
- Design APIs with constraints strict enough to be safe without locking out valid implementations.

## 2. From Unbounded Generics to Bounded Type Parameters

### 2.1. Generics Without a Declared Bound

Consider a class that stores a single value:

~~~java
final class Box<T> {
    private final T value;

    Box(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }
}
~~~

Instances can be created with different reference types:

~~~java
Box<String> text = new Box<>("Java 27");
Box<Integer> count = new Box<>(42);

String name = text.get();
int number = count.get(); // unboxing Integer -> int
~~~

Because `T` has no explicit bound, its implicit upper bound is `Object`. Inside `Box<T>`, the compiler only guarantees operations that are valid for every `T` satisfying this bound, such as the public methods of `Object`. You cannot simply call `value.doubleValue()`, because not every type has that method.

Invalid example:

~~~java
final class InvalidBox<T> {
    private final T value;

    InvalidBox(T value) {
        this.value = value;
    }

    // Does not compile: T is not guaranteed to be a Number.
    // double asDouble() {
    //     return value.doubleValue();
    // }
}
~~~

The solution is to declare the exact type requirement rather than casting arbitrarily inside the method body.

### 2.2. A Class Upper Bound

~~~java
final class NumericBox<T extends Number> {
    private final T value;

    NumericBox(T value) {
        this.value = java.util.Objects.requireNonNull(value);
    }

    double asDouble() {
        return value.doubleValue();
    }

    T get() {
        return value;
    }
}
~~~

`T extends Number` means that the type substituted for `T` must be `Number` or a subtype of `Number`. Because `Number` declares `doubleValue()`, the method above is type-valid.

~~~java
NumericBox<Integer> a = new NumericBox<>(42);
NumericBox<Double> b = new NumericBox<>(3.5);

// Invalid: String does not extend Number.
// NumericBox<String> c = new NumericBox<>("42");
~~~

Bounds enable **compile-time type checking** and clearly describe the API contract. They do not guarantee that converting to `double` preserves full precision, because that is a property of `Number.doubleValue()` and the concrete numeric type.

### 2.3. An Interface Upper Bound

`extends` in a type parameter declaration is also used when the bound is an **interface**:

~~~java
static <T extends CharSequence> int lengthOf(T input) {
    return input.length();
}
~~~

The method accepts `String`, `StringBuilder`, and other types implementing `CharSequence`:

~~~java
int a = lengthOf("Java");
int b = lengthOf(new StringBuilder("Generics"));
~~~

The syntax `<T implements CharSequence>` is **invalid**. `implements` is used in a class declaration to implement an interface; in a **type parameter bound**, Java uses `extends` for both classes and interfaces.

### 2.4. An Upper Bound Is Not a Single Concrete Type

`T extends Number` does not mean `T` must be strictly `Number`. It allows a subtype such as `Integer` or `BigDecimal`. The actual type continues to be tracked by the compiler:

~~~java
static <T extends Number> T identity(T input) {
    return input;
}

Integer first = identity(10);
java.math.BigDecimal second =
        identity(new java.math.BigDecimal("12.50"));
~~~

A generic method preserves the relationship between the argument type and the result type via `T`; if it only returned `Number`, the caller might have to deal with a broader type.

## 3. Multiple Bounds: A Type Must Satisfy Multiple Contracts

### 3.1. Standard Syntax

The general syntax for a declaration with multiple bounds is:

~~~java
class Repository<T extends BaseClass & InterfaceOne & InterfaceTwo> {
    // T can use valid members from all three bounds.
}
~~~

If no class bound is needed, you can start with an interface:

~~~java
class Processor<T extends InterfaceOne & InterfaceTwo> {
}
~~~

Here, the `&` symbol describes an **intersection type**: a value of type `T` must belong to all listed types simultaneously. It does **not** represent a boolean AND evaluated at runtime, nor does it create a new object combining the types.

More than two bounds can be used as long as every bound is valid and non-conflicting. `extends` is written **only once**:

~~~java
// Syntactically valid if the types are defined and compatible:
// <T extends BaseClass & InterfaceOne & InterfaceTwo>

// Invalid syntax:
// <T extends BaseClass extends InterfaceOne>
// <T extends BaseClass implements InterfaceOne>
~~~

### 3.2. The Class Bound Must Come First

If there is a class bound, it must appear in the **first** position; bounds following `&` must be interfaces:

~~~java
import java.io.Serializable;

final class NumericHandler<
        T extends Number & Comparable<T> & Serializable> {
    private final T input;

    NumericHandler(T input) {
        this.input = input;
    }

    T get() {
        return input;
    }
}
~~~

`Number` is a class, while `Comparable<T>` and `Serializable` are interfaces. This is a valid ordering. A type like `Integer` satisfies all three requirements.

Invalid ordering examples:

~~~java
// Invalid: Number is a class but is not first.
// class Invalid<T extends Comparable<T> & Number> { }

// Invalid: two class bounds.
// class Invalid<T extends Number & Thread> { }
~~~

Java does not support multiple class inheritance. Multiple bounds do not create an exception to that rule.

### 3.3. Multiple Interface Bounds

You can require an object to have multiple capabilities without forcing it to inherit from an application base class:

~~~java
interface Named {
    String name();
}

interface Validatable {
    boolean valid();
}

record UserCommand(String name, boolean valid)
        implements Named, Validatable {
}

static <T extends Named & Validatable> String acceptedName(T input) {
    if (!input.valid()) {
        throw new IllegalArgumentException("Invalid input");
    }

    return input.name();
}
~~~

`UserCommand` is a record implementing both interfaces. The type of `input` in `acceptedName` is understood by the compiler as satisfying **both** `Named` and `Validatable`. Therefore, both `input.name()` and `input.valid()` are permitted.

~~~java
String name = acceptedName(new UserCommand("deploy", true));
~~~

An implementation that only supports `Named` without supporting `Validatable` cannot be passed to `acceptedName`.

### 3.4. Multiple Bounds Rules Table

| Declaration | Verdict | Reason |
|---|---|---|
| `<T extends Number>` | Valid | Single class upper bound |
| `<T extends CharSequence>` | Valid | Single interface upper bound |
| `<T extends Number & Comparable<T>>` | Valid | Class first, interface second |
| `<T extends Named & Validatable>` | Valid | Two interfaces |
| `<T extends Runnable & AutoCloseable>` | Valid | Two interfaces, no class bound |
| `<T extends Comparable<T> & Number>` | Invalid | Class `Number` appears after `&` |
| `<T extends Number & Thread>` | Invalid | Additional bound cannot be a class |
| `<T implements Runnable>` | Invalid | Type parameter bounds use `extends` |
| `<T extends Comparable<String> & Comparable<Integer>>` | Invalid | Two bounds share the same erasure with incompatible parameterizations |

The rules also require the erasure of each bound to be distinct; a type variable cannot simultaneously be a subtype of two incompatible parameterizations of the same generic interface.

### 3.5. A Class Bound Still Does Not Admit All Subtypes

In the declaration:

~~~java
static <T extends Number & Comparable<T>> T larger(T first, T second) {
    return first.compareTo(second) >= 0 ? first : second;
}
~~~

`Number` itself does **not** implement `Comparable<Number>`. Consequently, a value whose declared type is `Number` does not automatically satisfy the `Comparable<T>` bound.

~~~java
Integer a = larger(10, 20); // valid
Double b = larger(1.5, 3.0); // valid

Number left = Integer.valueOf(10);
Number right = Integer.valueOf(20);

// Invalid with the declaration above: Number does not satisfy Comparable<Number>.
// Number wrong = larger(left, right);
~~~

Pay attention to the **static type at the call site**. Even though the actual object may be an `Integer`, a variable declared as `Number` does not allow the compiler to assume it implements `Comparable<Number>`.

## 4. Declaring Bounds on Classes, Interfaces, and Methods

### 4.1. Generic Classes

A bound can constrain all objects created from a generic class:

~~~java
final class NumberPair<T extends Number & Comparable<T>> {
    private final T first;
    private final T second;

    NumberPair(T first, T second) {
        this.first = java.util.Objects.requireNonNull(first);
        this.second = java.util.Objects.requireNonNull(second);
    }

    T larger() {
        return first.compareTo(second) >= 0 ? first : second;
    }

    double sumAsDouble() {
        return first.doubleValue() + second.doubleValue();
    }
}
~~~

Throughout the class, `T` can use the methods of `Number` and `Comparable<T>`. For example:

~~~java
NumberPair<Integer> numbers = new NumberPair<>(12, 35);
System.out.println(numbers.larger());      // 35
System.out.println(numbers.sumAsDouble()); // 47.0
~~~

Using `doubleValue()` here illustrates accessing members of a bound, not a recommendation to use `double` for monetary calculations or large integers requiring exact precision.

### 4.2. Generic Interfaces

Interfaces can also have bounded type parameters:

~~~java
interface Metric<T extends Number & Comparable<T>> {
    T measure();
}
~~~

An implementation must choose a valid type:

~~~java
final class TemperatureMetric implements Metric<Double> {
    @Override
    public Double measure() {
        return 36.5;
    }
}
~~~

It is not that the `Metric` interface extends `Number`; rather, the **type parameter T** must satisfy the declared bounds.

### 4.3. Generic Methods

A generic method declares its own type parameter **before the return type**:

~~~java
static <T extends Number & Comparable<T>> T max(T left, T right) {
    return left.compareTo(right) >= 0 ? left : right;
}
~~~

`<T extends ...>` before `T max` is the type parameter declaration. It is separate from the regular parameter list `(T left, T right)`.

The method can reside in a non-generic class. The compiler usually infers `T` from the arguments, so callers do not need to write an explicit type argument:

~~~java
Integer a = max(100, 200);
java.math.BigDecimal b = max(
        new java.math.BigDecimal("19.95"),
        new java.math.BigDecimal("21.50")
);
~~~

You can specify the type explicitly if truly necessary:

~~~java
Integer value = BoundsDemo.<Integer>max(1, 2);
~~~

Here `BoundsDemo` is the class containing the `max` method; the explicit type argument `<Integer>` specifies the type argument for the generic method. In most cases, let the compiler infer it if the result is clear.

### 4.4. Multiple Type Parameters vs. Multiple Bounds

Commas `,` separate **different type variables**; `&` adds **multiple bounds to the same type variable**:

~~~java
static <K extends Comparable<K>, V extends java.io.Serializable>
void store(K key, V value) {
    System.out.println(key + " -> " + value);
}
~~~

The method above declares two separate type parameters `K` and `V`. It does **not** require `K` to implement `Serializable` or `V` to implement `Comparable<V>`.

By contrast:

~~~java
static <T extends Comparable<T> & java.io.Serializable>
void storeOne(T item) {
    System.out.println(item);
}
~~~

There is only one `T`, and `T` itself must satisfy both interfaces.

### 4.5. A Type Variable Can Be Bounded by Another Type Variable

The following declaration is valid because `U` is bounded by the type variable `T`:

~~~java
static <T, U extends T> T upcast(U value) {
    return value;
}
~~~

`U` must be a subtype of `T`. When using a type variable directly as a bound, Java's grammar does not allow appending additional `&` bounds after that type variable in the same way as with classes/interfaces. Complex relationships should be modeled using appropriate interfaces or type parameters instead of trying to work around syntax rules.

## 5. Self-Contained Example: Using Single and Multiple Bounds

The code below can be saved as `BoundsDemo.java`. It demonstrates three cases: a single class bound, a class plus interface bound, and multiple interface bounds. The example uses stable features of Java 27 without requiring Preview.

~~~java
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;

public final class BoundsDemo {

    interface Named {
        String name();
    }

    interface Validatable {
        boolean valid();
    }

    record Job(String name, int priority)
            implements Named, Validatable {

        Job {
            Objects.requireNonNull(name, "name");
        }

        @Override
        public boolean valid() {
            return !name.isBlank() && priority >= 0;
        }
    }

    static <T extends Named & Validatable> void submit(T job) {
        if (!job.valid()) {
            throw new IllegalArgumentException("Invalid job");
        }
        System.out.println("Submitted: " + job.name());
    }

    static <T extends Number & Comparable<T>> T max(T a, T b) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(b, "b");

        return a.compareTo(b) >= 0 ? a : b;
    }

    static double sum(List<? extends Number> numbers) {
        double result = 0;

        for (Number number : numbers) {
            result += number.doubleValue();
        }

        return result;
    }

    public static void main(String[] args) {
        submit(new Job("index-catalog", 3));

        Integer highestCount = max(15, 8);
        BigDecimal highestPrice = max(
                new BigDecimal("10.25"),
                new BigDecimal("10.40")
        );

        System.out.println(highestCount); // 15
        System.out.println(highestPrice); // 10.40
        System.out.println(sum(List.of(1, 2, 3))); // 6.0
    }
}
~~~

Compile and run:

~~~bash
javac BoundsDemo.java
java BoundsDemo
~~~

Explanation of the bounds:

- `submit` requires a type that is both `Named` and `Validatable`. Because `Job` implements both, the call is valid.
- `max` requires a subtype of `Number` that is `Comparable<T>` in order to compare two values of the same static type.
- `sum` does not need to return the same type `T` or preserve a relationship between parameters. Therefore, using the wildcard `List<? extends Number>` is sufficient, allowing `List<Integer>`, `List<Double>`, and lists of other appropriate element types.

Note: the result of `sum` is a `double` and may incur rounding inaccuracies. When performing monetary calculations or large-integer arithmetic requiring exactness, use an appropriate value domain and algorithm, such as `BigDecimal` with explicit rounding rules.

## 6. Intersection Type: The Meaning of `&`

### 6.1. `T` Satisfies All Bounds

With `<T extends Base & First & Second>`, the compiler treats `T` as a subtype satisfying all of them simultaneously:

~~~text
           Base       First       Second
             \          |          /
              \         |         /
                T: satisfies all three
~~~

Each bound contributes accessible members within Java's visibility rules. That does not mean the compiler ignores constraints on overriding, return types, erasure, or interface validity.

Example:

~~~java
interface HasId {
    long id();
}

interface HasLabel {
    String label();
}

static <T extends HasId & HasLabel> String summary(T item) {
    return item.id() + " - " + item.label();
}
~~~

The `summary` method validly accesses both `id()` and `label()` because they belong to the respective interfaces of the intersection type.

### 6.2. Not an OR Operation and Not a Union Type

`<T extends A & B>` does **not** mean "A or B". If a caller has an object that only implements `A` or only implements `B`, that type is invalid for `T`.

Java does not use `|` to declare a union of type arguments in this way. In Java, the `|` symbol appears in other contexts, such as multi-catch, but does not replace intersection bounds in generics.

### 6.3. Bounds Must Be Compatible

Bounds cannot have conflicting type requirements that make the intersection invalid. For example, two parameterizations of the same generic interface with different type arguments cannot simultaneously serve as bounds for a single type variable.

~~~java
// Invalid because the erasure of both bounds is Comparable:
// class Broken<T extends Comparable<String> & Comparable<Integer>> { }
~~~

If two interfaces declare a method with the same signature but incompatible return types, the intersection can also be rejected by the compiler. This is a compile-time type check, not an exception that occurs only at runtime.

### 6.4. Where Else Do Intersection Types Appear?

Besides type parameter bounds, intersection types can also appear in casts, type inference, and capture conversion according to the JLS. Cast syntax example:

~~~java
interface CloseableTask extends Runnable, AutoCloseable {
}

// Another example of an intersection cast if the object actually
// satisfies both interfaces:
// Runnable r = (Runnable & AutoCloseable) someObject;
~~~

A cast to an intersection type is still subject to runtime type checks where appropriate. It does not turn an object that does not implement an interface into one that satisfies it. The focus of this article is **intersections in type parameter declarations**, not using casts to bypass contract design.

## 7. Comparing Bounded Type Parameters and Bounded Wildcards

### 7.1. Named Type Parameter

~~~java
static <T extends Number> T firstOf(T a, T b) {
    return a;
}
~~~

`T` has a name and can appear multiple times in the signature, creating a type link between arguments and the result.

In a generic method, use a named type parameter when you need to describe a type relationship that a simple wildcard cannot clearly express, such as "the parameters and the result have the same `T`".

### 7.2. Upper-Bounded Wildcard

~~~java
static double total(List<? extends Number> values) {
    double result = 0.0;
    for (Number value : values) {
        result += value.doubleValue();
    }
    return result;
}
~~~

`? extends Number` denotes an **unknown parameter type** that is upper-bounded by `Number`. The method can accept compatible `List<Integer>`, `List<Double>`, or `List<? extends Number>` values.

Because the exact element type is unknown, you cannot arbitrarily add an `Integer` or `Double` to `values`. Reading elements as `Number` is valid. This rule is commonly referenced by the **producer extends** guideline.

~~~java
List<Integer> integers = List.of(1, 2, 3);
System.out.println(total(integers)); // 6.0
~~~

### 7.3. Lower-Bounded Wildcard

~~~java
static void addDefaults(List<? super Integer> target) {
    target.add(0);
    target.add(1);
}
~~~

`? super Integer` allows `List<Integer>`, `List<Number>`, and `List<Object>`, because they can accept values of type `Integer`. When reading an element directly from `target`, the general safe type is `Object`.

This is the **consumer super** part of the **PECS (Producer Extends, Consumer Super)** guideline. PECS is an API design rule based on data flow, not a substitute for the type rules in the JLS.

### 7.4. Wildcards Do Not Use Multiple Bounds Syntax

A named type parameter supports multiple bounds:

~~~java
static <T extends Named & Validatable> void process(T value) {
    // ...
}
~~~

However, an ordinary wildcard in a type argument only has a single upper bound or a single lower bound syntactically:

~~~java
List<? extends Number> numbers;
List<? super Integer> targets;

// Invalid:
// List<? extends Number & Comparable<?>> values;
~~~

When an input value needs multiple capabilities, consider declaring a named type parameter with multiple bounds or publishing an interface that combines the required capabilities.

### 7.5. Generics Are Invariant in Their Type Arguments

Subtype relationships of element types do not automatically make generic parameterized types subtypes of one another:

~~~java
List<Integer> ints = List.of(1, 2, 3);

// Invalid:
// List<Number> nums = ints;

List<? extends Number> nums = ints; // valid
~~~

Even though `Integer extends Number`, `List<Integer>` is not `List<Number>`. Wildcards enable accepting a family of parameterized types in a controlled manner, rather than making all generics covariant.

## 8. Type Erasure and the Leftmost Bound

### 8.1. Bounds Operate Strongly at Compile Time

Java generics use **type erasure**. The compiler checks type constraints in source code and then maps type variables to the appropriate erased type when generating bytecode.

An important rule in JLS §4.6:

> The erasure of a type variable is the erasure of its **leftmost bound**.

Example:

~~~java
class NumericStore<T extends Number & Comparable<T>> {
    T value;
}
~~~

The erasure of `T` here is `Number`. That does **not** mean the compiler ignores `Comparable<T>` when checking source code. The compiler still ensures that usages of members from additional bounds are valid, and the bytecode may require appropriate casts when accessing that interface.

If no bound is declared, the erasure of `T` defaults to `Object`.

### 8.2. Reordering Interfaces Can Change Erasure

If all bounds are valid interfaces, the leftmost interface determines the erasure:

~~~java
interface Readable {
    String read();
}

interface Trackable {
    long version();
}

class First<T extends Readable & Trackable> {
    T value;
}

class Second<T extends Trackable & Readable> {
    T value;
}
~~~

Both require the same set of capabilities at the Java type level, yet the erasure of `T` in `First` is `Readable`, whereas in `Second` it is `Trackable`.

Therefore, bound ordering is not merely a matter of presentation: in a published API, changing the first bound can affect bytecode descriptors, binary compatibility, or how reflection tools inspect the declared type. Do not arbitrarily reorder public bounds simply because they look equivalent at the source level.

### 8.3. Runtime Does Not Know the Concrete Type Argument of Each Generic Object

~~~java
NumericBox<Integer> a = new NumericBox<>(1);
NumericBox<Double> b = new NumericBox<>(2.5);

System.out.println(a.getClass() == b.getClass()); // true
~~~

Two objects created from the same generic class share the same runtime class. You cannot rely on the runtime class of `NumericBox<T>` to determine for certain whether an object was created as `NumericBox<Integer>` or `NumericBox<Double>`.

Generic declarations and bounds may still be preserved in `Signature` metadata and read via reflection, but that does **not** mean each object stores a reified type argument.

Because `T` is not a reifiable type in the general case, the following operations are restricted:

~~~java
class GenericOps<T extends Number> {
    // Invalid:
    // T instance = new T();
    // T[] items = new T[10];
    // boolean isT(Object value) { return value instanceof T; }
}
~~~

When you need to instantiate objects of a specific type, typically pass a factory, constructor reference, `Class<T>`, or an appropriate collaborator, rather than expecting the runtime to instantiate `T` on its own.

### 8.4. Bounds Do Not Automatically Guarantee Non-Type Properties

`T extends Comparable<T>` guarantees that `compareTo` can be called according to the declared signature; it does not guarantee that comparison is consistent with `equals`, does not guarantee immutable data, and does not prove an algorithm is bug-free.

Similarly, `T extends AutoCloseable` allows calling `close()` per the interface contract, but does not guarantee the operation always succeeds or avoids throwing a checked exception. Bounds are **type constraints**, not promises that replace behavioral testing.

## 9. Recursive Bounds and `Comparable<? super T>`

### 9.1. Self-Referential Bounds

Java allows a type parameter to appear inside its own bound, provided the declaration is valid and does not create a prohibited cyclic type-variable dependency:

~~~java
interface Mergeable<T extends Mergeable<T>> {
    T merge(T other);
}

record Score(int points) implements Mergeable<Score> {
    @Override
    public Score merge(Score other) {
        return new Score(this.points + other.points);
    }
}
~~~

This is a form of **F-bounded polymorphism**. It expresses a relationship between the implementing type and the argument/result type in the contract:

~~~java
Score result = new Score(10).merge(new Score(5));
System.out.println(result.points()); // 15
~~~

This constraint is useful for self-referential APIs, operations returning the concrete type, and certain builder patterns. However, it is not a runtime check that the type argument always matches the concrete class exactly. Designers still need to consider the subtype model and contract.

### 9.2. Why Is `Comparable<? super T>` Commonly Used?

The declaration:

~~~java
static <T extends Comparable<T>> T max(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}
~~~

works when `T` implements `Comparable<T>`. However, sometimes a subtype merely inherits the ability to compare against its **supertype**.

Example:

~~~java
class BaseValue implements Comparable<BaseValue> {
    private final int rank;

    BaseValue(int rank) {
        this.rank = rank;
    }

    @Override
    public int compareTo(BaseValue other) {
        return Integer.compare(rank, other.rank);
    }
}

final class DetailedValue extends BaseValue {
    DetailedValue(int rank) {
        super(rank);
    }
}
~~~

`DetailedValue` inherits comparison via `BaseValue`, so it is `Comparable<BaseValue>` rather than automatically `Comparable<DetailedValue>`.

A more flexible expression is:

~~~java
static <T extends Comparable<? super T>> T greaterOf(T left, T right) {
    return left.compareTo(right) >= 0 ? left : right;
}
~~~

`? super T` allows comparison to be declared on `T` or an appropriate supertype of `T`:

~~~java
DetailedValue high = greaterOf(
        new DetailedValue(10),
        new DetailedValue(20)
);
~~~

This is a practical application of a lower-bounded wildcard **inside** the `Comparable` interface, combined with an upper bound on the type parameter `T`. The syntax `<T extends Comparable<? super T>>` is valid and standard.

### 9.3. Combining a Class Bound with `Comparable<? super T>`

If you need both the methods of `Number` and the ability to compare with `T` or an appropriate supertype:

~~~java
static <T extends Number & Comparable<? super T>>
T greaterNumber(T first, T second) {
    return first.compareTo(second) >= 0 ? first : second;
}
~~~

This is still multiple bounds: the `Number` class first, followed by the `Comparable<? super T>` interface. It expresses the ability to use the numeric API while not requiring the comparison interface to be parameterized strictly with `T`.

## 10. Common Errors and How to Fix Them

| Error or Misconception | Correct Explanation / Fix |
|---|---|
| `<T extends X>` is only valid if X is a class | X can be a class or an interface |
| Using `<T implements Runnable>` | Type parameter bounds must use `extends` |
| Treating `A & B` as "A or B" | It is an intersection: both A **and** B must be satisfied |
| Placing a class after `&` | If there is a class bound, the class must come first |
| Using two class bounds | Java does not allow multiple class bounds |
| Using `<T extends Number>` and calling `compareTo` | `Number` does not promise `Comparable`; add an appropriate bound |
| Assuming `Number` satisfies `Comparable<Number>` | `Number` does not implement this contract; check the static type of arguments |
| Using `List<Number>` to accept `List<Integer>` | Generics are invariant; use `List<? extends Number>` when only reading Numbers |
| Writing `? extends A & B` | Standard wildcards do not have multiple bounds syntax; use a named type parameter |
| Assuming all bounds are preserved as runtime type arguments | Type erasure erases type arguments; the leftmost bound determines the erasure of a type variable |
| Arbitrarily reordering interface bounds in a public API | The leftmost bound determines erasure and can impact binary compatibility |
| Using raw types or unchecked casts to bypass bound errors | Usually breaks type checking; fix the type model/API instead of hiding warnings |
| Using `Comparable<T>` everywhere even when comparison relies on a supertype | Consider `Comparable<? super T>` when the contract needs that flexibility |
| Thinking bounds guarantee object immutability or algorithm correctness | Bounds control type capabilities at compile time, not domain invariants |

## 11. Principles for Designing Bounded APIs

Bounds should express the **capabilities genuinely required**, not every kind of object the author can think of.

- Use `<T extends Number>` when the method body genuinely needs the `Number` API.
- Use `<T extends Named & Validatable>` when the algorithm needs both naming and validation capabilities; do not create a rigid base class solely to bundle two independent behaviors.
- Use `<T extends Number & Comparable<? super T>>` when you genuinely need both to read numeric values and to compare values.
- If a type parameter appears in only one position and does not express a relationship between arguments and the result type, an appropriate wildcard can make the API simpler.
- Do not expand the number of bounds just as future-proofing; extra bounds prevent other valid implementations from calling the API.
- For public APIs, treat bound ordering and binary compatibility as part of the release contract.
- When working with collections, decide whether a collection is a **source to read from** or a **destination to receive values** before choosing `? extends` or `? super`.
- Do not use raw types, unchecked casts, or reflection to circumvent constraint design if the contract itself can be fixed properly.

A good API avoids both extremes: **too broad**, where the compiler cannot help detect errors, and **too narrow**, where callers must change types or cast unnecessarily.

## 12. Self-Check Questions

1. What is the difference between `class Box<T>` and `class Box<T extends Number>`?
2. Why is `<T extends Runnable>` valid even though `Runnable` is an interface?
3. In `<T extends Number & Comparable<T>>`, why must `Number` come first?
4. Does `<T extends Named & Validatable>` accept an object that only implements `Named`? Why?
5. When is `List<? extends Number>` more appropriate than `List<Number>`?
6. Why is `? extends Number & Comparable<?>` not valid wildcard syntax?
7. What is the erasure of `T` if `T extends Readable & Trackable`?
8. Are the two parameterized types `NumericBox<Integer>` and `NumericBox<Double>` two distinct runtime classes?
9. What situation does `Comparable<? super T>` solve where `Comparable<T>` might be overly restrictive?
10. In a method using `<T extends Number>`, why is calling `T.compareTo()` not guaranteed to be valid?
11. When should you use multiple type parameters separated by commas instead of a single type parameter with multiple bounds?
12. Before changing the order of bounds in a public generic API, what must you check?

## 13. Official Documentation for Java SE 27

- [JLS Java SE 27 — §4.4 Type Variables](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-4.html#jls-4.4): `TypeBound` syntax, multiple bounds, class/interface ordering, and compatibility limits.
- [JLS Java SE 27 — §4.5.1 Type Arguments of Parameterized Types](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-4.html#jls-4.5.1): `? extends` and `? super` wildcards and ways to express type relationships.
- [JLS Java SE 27 — §4.6 Type Erasure](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-4.html#jls-4.6): type variable erasure taken from the leftmost bound.
- [JLS Java SE 27 — §4.9 Intersection Types](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-4.html#jls-4.9): meaning of intersection types and accessible members.
- [JLS Java SE 27 — §8.1.2 Generic Classes and Type Parameters](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.1.2): type parameters in class declarations.
- [JLS Java SE 27 — §8.4.4 Generic Methods](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.4.4): method-level type parameter declarations.
- [Java SE 27 API — Comparable](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Comparable.html): the `Comparable<T>` contract and comparison rules.
- [Java SE 27 API — Number](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Number.html): methods of the `Number` upper bound.
