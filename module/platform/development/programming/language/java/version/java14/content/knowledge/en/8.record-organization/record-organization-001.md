# Generic Records and Type Parameter Bounds in Java

## 1. How Can a Record Declare Type Parameters?

A **generic record** is a record class that has one or more **type parameters** declared after the record name, before the list of **record components**. As a result, the same data structure can be used with different reference types while still being type-checked at compile time.

```java
record Box<T>(T value) {}
record Pair<K, V>(K key, V value) {}
```

- `T`, `K`, and `V` are **type variables** (type parameters), not fixed data types.
- `value` and `key` are **record components**. For each component, Java provides a corresponding `private final` instance field and a `public` accessor.
- `Box<String>` represents a `Box` whose component `value` is type-checked as `String`; `Box<Integer>` represents the component being type-checked as `Integer`.
- `Pair<String, Integer>` describes a pair consisting of a `String` key and an `Integer` value.
- A record can use type parameters in its components, constructors, accessors, instance methods, `implements` clauses, and related types, as long as it obeys the scope rules for using type variables.

Example usage inside a method:

```java
Box<String> message = new Box<>("Hello");
Pair<String, Integer> score = new Pair<>("Lan", 95);

System.out.println(message.value()); // Hello
System.out.println(score.key());     // Lan
System.out.println(score.value());   // 95
```

The `<>` syntax when creating an object is called the **diamond operator**: the compiler infers the type arguments from the context or arguments. You can write `new Box<String>("Hello")` if you want to specify it explicitly.

**Version scope:** records became official in **Java 16**, and generic records continue to be supported in current Java releases. The examples here use **Java 17+**, without needing to enable preview features and without relying on experimental record usage from the Java 14 era.

## 2. Which Members Carry the Type Parameter?

Given the declaration:

```java
record Box<T>(T value) {}
```

Java provides, conceptually:

| Member | For `Box<T>` | When a variable has type `Box<String>` |
| --- | --- | --- |
| Component | `T value` | `String value` from the type-checking perspective |
| Corresponding field | `private final T value` | Component type specialized at the source level |
| Accessor | `public T value()` | The result of `value()` is type-checked as `String` |
| Canonical constructor | `Box(T value)` | Accepts `String` for `Box<String>` |
| Other record methods | `equals`, `hashCode`, `toString` | Operate by component; no need to write them manually just because generics are used |

The table above describes the implicitly provided members; **do not copy instance fields into the record body**. The component field remains `private final`, and generics **do not change** the shallow immutability of a record.

Example inside a method:

```java
Box<String> label = new Box<>("ACTIVE");
String upper = label.value().toLowerCase(java.util.Locale.ROOT);
System.out.println(upper); // active
```

The compiler allows calling `String` methods because it knows `label.value()` has type `String` at the source level. There is no need to manually cast `(String) label.value()` when `Box<String>` has been declared properly.

## 3. Constraining Type Parameters with `extends`

A **type bound** places a requirement on **the types allowed to be substituted** for a type parameter. Common syntax:

```java
record NumberBox<T extends Number>(T value) {}
```

`T extends Number` means that `T` must be `Number` or a valid subtype of `Number`. Types such as `Integer`, `Long`, `Double`, and `BigDecimal` satisfy this; `String` does not.

```java
NumberBox<Integer> first = new NumberBox<>(42);
NumberBox<Double> second = new NumberBox<>(3.5);

// INVALID if uncommented:
// NumberBox<String> invalid = new NumberBox<>("42");
// String is not a subtype of Number.
```

Why use a bound? Inside the record, the compiler allows calling methods that the bound guarantees exist, such as `doubleValue()` of `Number`:

```java
record NumberBox<T extends Number>(T value) {
    double asDouble() {
        return value.doubleValue();
    }
}
```

However, a bound **only describes the type**; it does not automatically validate business rules. `T extends Number` does not guarantee that the number is positive, finite, or non-`null`. If the application needs those constraints, they must be validated in the constructor or methods.

### 3.1. Interface Bounds

So that a record can **order-compare** two components of the same type, use the `Comparable` interface:

```java
record Ordered<T extends Comparable<? super T>>(T start, T end) {
    Ordered {
        java.util.Objects.requireNonNull(start, "start");
        java.util.Objects.requireNonNull(end, "end");

        if (start.compareTo(end) > 0) {
            throw new IllegalArgumentException("start > end");
        }
    }

    boolean includes(T item) {
        java.util.Objects.requireNonNull(item, "item");
        return start.compareTo(item) <= 0
                && item.compareTo(end) <= 0;
    }
}
```

`Comparable<? super T>` allows comparing `T` with an object of type `T` or a **supertype of `T`** where that type implements `Comparable`. This is a flexible bound often useful for reading/comparing APIs; `Comparable<T>` can also be used if the problem only requires the exact `T` case.

Valid example inside a method:

```java
Ordered<Integer> numbers = new Ordered<>(10, 20);
System.out.println(numbers.includes(15)); // true

Ordered<String> words = new Ordered<>("apple", "pear");
System.out.println(words.includes("mango")); // true
```

`Integer` and `String` satisfy the `Comparable<? super T>` requirement. Calling `new Ordered<>(20, 10)` is **well-typed**, but the constructor will throw `IllegalArgumentException`: the bound checks **comparability** at compile time, while the condition `start <= end` is a runtime data check.

### 3.2. Multiple Bounds: The Class Must Come Before Interfaces

A type variable can have multiple bounds joined by the `&` symbol:

```java
record Amount<T extends Number & Comparable<T>>(T value) {
    boolean atLeast(T other) {
        return value.compareTo(other) >= 0;
    }

    double asDouble() {
        return value.doubleValue();
    }
}
```

Here, type `T` must simultaneously be a subtype of `Number` **and** implement `Comparable<T>`. Therefore, inside the record you can call both `doubleValue()` and `compareTo()`.

```java
Amount<java.math.BigDecimal> amount =
        new Amount<>(new java.math.BigDecimal("12.5"));

System.out.println(
        amount.atLeast(new java.math.BigDecimal("10"))
); // true
```

**Bound order matters:** if there is a class bound such as `Number`, it **must appear first**. After that come the interface bounds. For example, `<T extends Comparable<T> & Number>` is **invalid** because it places class `Number` after an interface. A type variable can have at most one class bound, but it can have multiple compatible interface bounds.

Bounds also affect **type erasure**: a type variable is erased to its leftmost bound. Section 7 explains this further.

## 4. Type Inference, Diamond, and Generic Static Factories

A generic record allows creating objects in both ways:

```java
Box<String> explicit = new Box<String>("Hi");
Box<String> inferred = new Box<>("Hi");
```

If a record declares its own **static factory method**, that method must declare its own type parameter, because a static context cannot directly use the instance-level type parameter of `Box<T>`:

```java
record Box<T>(T value) {
    static <U> Box<U> of(U value) {
        return new Box<>(value);
    }
}
```

How to call it:

```java
Box<String> word = Box.of("Java");
Box<Integer> count = Box.of(7);
System.out.println(word.value());  // Java
System.out.println(count.value()); // 7
```

`<U>` before the return type in the signature `static <U> Box<U> of(U value)` is the **type parameter of the static method**. It is independent of `T` declared at the record header. You cannot write `static T fallback;` inside `Box<T>`: Java will report **`non-static type variable T cannot be referenced from a static context`**.

### 4.1. Constructors of a Generic Record

You can use a **compact canonical constructor** to validate data:

```java
record Box<T>(T value) {
    Box {
        java.util.Objects.requireNonNull(value, "value");
    }
}
```

The name `value` inside the compact constructor body is the implicit **constructor parameter** of type `T`. When the body completes normally, Java automatically assigns the parameter to the component field. Do not manually write `this.value = value;` inside a compact constructor.

Or use a normal canonical constructor:

```java
record Box<T>(T value) {
    Box(T value) {
        this.value = java.util.Objects.requireNonNull(value, "value");
    }
}
```

These are **two alternative forms** and are not declared simultaneously on the same record. The canonical constructor uses the record's type variable `T`; **do not declare a separate type parameter list** on the canonical constructor like `<U> Box(T value)`.

In addition to the canonical constructor, a record can have secondary constructors with different parameter lists; a secondary constructor must properly delegate to another constructor of the same record.

## 5. Important Limitation: Invariance and Wildcards

Generics in Java are **invariant** by default: even though `Integer` extends `Number`, `Box<Integer>` is **not** a subtype of `Box<Number>`.

```java
Box<Integer> integers = new Box<>(5);

// INVALID: cannot assign Box<Integer> to Box<Number>.
// Box<Number> numbers = integers;
```

If an API only needs to **read** a value that is a subtype of `Number`, use a wildcard:

```java
static void printNumber(Box<? extends Number> box) {
    Number number = box.value();
    System.out.println(number);
}
```

The snippet above is an **illustrative method that needs to be placed inside a class**. Both `printNumber(new Box<>(5));` and `printNumber(new Box<>(3.14));` are valid. With `Box<? extends Number>`, the extracted value can be treated as `Number`.

If no information about the component type is needed, `Box<?>` represents a box with an unknown type argument:

```java
static void printAny(Box<?> box) {
    Object value = box.value();
    System.out.println(value);
}
```

A wildcard does not change the created record instance; it expresses **what the caller is allowed to assume about the type**. You should not fall back to the **raw type** `Box` (omitting `<...>`) to bypass constraints, as that loses type checking and can cause unchecked warnings or casting errors at runtime.

## 6. Type Arguments Must Be Reference Types

Just like generic classes, generic records do not accept primitive types as type arguments:

```java
Box<Integer> good = new Box<>(123);

// INVALID: a generic type argument cannot be primitive int.
// Box<int> bad = new Box<int>(123);
```

Replace `int` with the wrapper `Integer`, `long` with `Long`, etc. In many cases, **autoboxing** allows writing `new Box<>(123)` when the type argument is inferred as `Integer`.

**Do not confuse** this with primitive components of a **non-generic** record:

```java
record Counter(int value) {} // VALID
```

The restriction applies only to **type arguments** of Java generics; it does not forbid a record from having components of primitive types.

## 7. Type Erasure and Runtime Limitations

Java generics use **type erasure**. Type parameters provide compile-time safety, but Java does not generate a separate runtime class for each parameterized usage of a generic record.

Example inside a method:

```java
Box<String> text = new Box<>("hello");
Box<Integer> number = new Box<>(123);

System.out.println(text.getClass().equals(number.getClass())); // true
```

Both instances have the same runtime class `Box`. During compilation, type variable `T` is erased according to its leftmost bound:

- `record Box<T>(T value) {}`: `T` defaults to bound `Object`; the erasure of `T` is `Object`.
- `record NumberBox<T extends Number>(T value) {}`: the erasure of `T` is `Number`.
- `record Amount<T extends Number & Comparable<T>>(T value) {}`: the erasure of `T` is `Number`, because `Number` is the leftmost bound.

This **does not remove** source-level type checking: `Box<String>.value()` is still type-checked by the Java compiler as a `String` result. However, you cannot perform runtime type checks on information that has been erased, such as:

```java
// INTENTIONALLY INVALID: type argument String cannot be checked with instanceof.
// if (someObject instanceof Box<String>) { ... }
```

You can check for an unknown type using `instanceof Box<?>`, and then work with the component as an `Object` or inspect the actual runtime type of the returned value itself. Reflection can inspect the class's type parameter **declarations**, but it cannot tell you the specific type `T` used to declare a reference variable in source code.

**When working with JSON, databases, or reflection:** if a framework needs to know the concrete type argument at runtime, you must provide the type information explicitly according to the framework's mechanism (for example, a type token or type reference), rather than expecting the `record` to store `T = String` inside each object.

## 8. Shallow Immutability of Generic Records and Defensive Copying

A generic record with a reference-type component is often expected to represent value data, but `private final` only prevents changing the **field's reference**, not mutating the object it points to.

Example:

```java
record Snapshot<E>(java.util.List<E> elements) {
    Snapshot {
        elements = java.util.List.copyOf(elements);
    }
}
```

When passed a mutable `ArrayList`, the compact constructor replaces the `elements` parameter with an unmodifiable list. This is an appropriate design if the record's data needs to stay stable:

```java
java.util.ArrayList<String> input =
        new java.util.ArrayList<>(java.util.List.of("java"));

Snapshot<String> snapshot = new Snapshot<>(input);
input.add("changed");

System.out.println(snapshot.elements()); // [java]
```

However, `List.copyOf` performs a **shallow copy**. If `E` is a mutable type, the element objects themselves can still be mutated. A generic bound such as `E extends SomeInterface` does not automatically guarantee deep immutability or `null` control. The decision to make defensive copies should be based on the nature of the data and the API contract.

### 8.1. Records Can Implement Generic Interfaces

A generic record cannot use `extends SomeClass` to inherit from a user-chosen class, because records extend `java.lang.Record` by language definition. However, a record **can `implements` one or more interfaces**, including generic interfaces:

```java
interface Identified<T> {
    T id();
}

record Entry<T>(T id) implements Identified<T> {}
```

The `id()` accessor of `Entry<T>` fulfills the `Identified<T>` interface contract. When an interface method matches, the compiler can use the implicitly generated accessor as the implementation; there is no need to write the `id()` method manually.

### 8.2. Nested Records Are Semantically `static`

A record declared inside a class is **implicitly static**. It does not capture the enclosing class's instance or type variables:

```java
class Outer<T> {
    record Slot<U>(U value) {} // VALID: declares its own U
    // record Bad(T value) {} // INVALID: Outer's T is not in this static context
}
```

This does not forbid generic records; it simply requires a nested record to declare and use **its own type parameters**, or concrete types. Generic records can be declared at the top level, as member types, or as local records inside methods, following their respective scoping rules.

## 9. Complete, Compilable, and Runnable Java 17+ Program

Save with the exact filename **`GenericRecordDemo.java`**:

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public class GenericRecordDemo {
    record Box<T>(T value) {
        Box { Objects.requireNonNull(value, "value"); }
        static <U> Box<U> of(U value) { return new Box<>(value); }
    }

    record Pair<A, B>(A left, B right) {}

    record Ordered<T extends Comparable<? super T>>(T start, T end) {
        Ordered {
            Objects.requireNonNull(start, "start");
            Objects.requireNonNull(end, "end");
            if (start.compareTo(end) > 0) {
                throw new IllegalArgumentException("start > end");
            }
        }

        boolean includes(T item) {
            Objects.requireNonNull(item, "item");
            return start.compareTo(item) <= 0
                    && item.compareTo(end) <= 0;
        }
    }

    record Amount<T extends Number & Comparable<T>>(T value) {
        boolean atLeast(T other) {
            return value.compareTo(other) >= 0;
        }
    }

    record Snapshot<E>(List<E> elements) {
        Snapshot { elements = List.copyOf(elements); }
    }

    interface Identified<T> { T id(); }
    record Entry<T>(T id) implements Identified<T> {}

    static void showValue(Box<? extends Number> number) {
        Number value = number.value();
        System.out.println("number=" + value);
    }

    public static void main(String[] args) {
        Box<String> message = Box.of("java");
        System.out.println(message.value().toUpperCase(Locale.ROOT));

        Pair<String, Integer> pair = new Pair<>("age", 21);
        System.out.println(pair.left() + "=" + pair.right());

        Ordered<Integer> range = new Ordered<>(10, 20);
        System.out.println("includes15=" + range.includes(15));

        Amount<BigDecimal> amount = new Amount<>(new BigDecimal("12.5"));
        System.out.println("atLeast10="
                + amount.atLeast(new BigDecimal("10")));

        Entry<String> entry = new Entry<>("R-7");
        System.out.println("id=" + entry.id());

        ArrayList<String> mutable = new ArrayList<>(List.of("java"));
        Snapshot<String> snapshot = new Snapshot<>(mutable);
        mutable.add("changed");
        System.out.println("snapshot=" + snapshot.elements());
        try {
            snapshot.elements().add("another");
        } catch (UnsupportedOperationException ex) {
            System.out.println("unmodifiable");
        }

        Box<Integer> integerBox = Box.of(42);
        showValue(integerBox);
        System.out.println("sameClass="
                + message.getClass().equals(integerBox.getClass()));
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac --release 17 GenericRecordDemo.java
java GenericRecordDemo
```

Exact output:

```text
JAVA
age=21
includes15=true
atLeast10=true
id=R-7
snapshot=[java]
unmodifiable
number=42
sameClass=true
```

### Why Does the Program Print These Exact Lines?

1. `JAVA`: `Box.of("java")` infers `U = String`; the accessor returns `String`, allowing `toUpperCase` to be called.
2. `age=21`: `Pair<String, Integer>` has two components with two independent types.
3. `includes15=true`: `Integer` implements `Comparable<Integer>`; the number 15 lies within the range 10..20.
4. `atLeast10=true`: `BigDecimal` satisfies both `Number` and `Comparable<BigDecimal>`; 12.5 is greater than 10.
5. `id=R-7`: the record's `id()` accessor also fulfills the method in the generic interface.
6. `snapshot=[java]`: the compact constructor copied the list before the caller added `"changed"` to the original list.
7. `unmodifiable`: the list held in the record is from `List.copyOf`, so it does not support `add`.
8. `number=42`: `Box<Integer>` is accepted by the `Box<? extends Number>` parameter.
9. `sameClass=true`: different parameterized instantiations share the same runtime class due to type erasure.

The records in the example are member records of class `GenericRecordDemo`, so they have `static` semantics by default; running them does not require creating an instance of the enclosing class.

## 10. Common Compile-Time Errors

### 10.1. Passing a Type Argument Outside the Bound

```java
// INTENTIONALLY INVALID: fails to compile.
record WrongBound<T extends Number>(T value) {}

class InvalidUsage {
    WrongBound<String> wrong = new WrongBound<>("oops");
}
```

`String` does not satisfy `T extends Number`, so the compiler reports something like `type argument String is not within bounds of type-variable T` and may add an error stating it cannot infer type arguments. Fix this by using an appropriate component type (such as `WrongBound<Integer>`), or revise the bound **only if** the data requirements genuinely differ.

### 10.2. Writing Multiple Bounds in the Wrong Order

```java
// INTENTIONALLY INVALID:
record WrongOrder<T extends Comparable<T> & Number>(T value) {}
```

`Number` is a class, so it must appear **before** interfaces:

```java
record RightOrder<T extends Number & Comparable<T>>(T value) {}
```

Not every subtype of `Number` necessarily implements `Comparable<T>`. Only types that **satisfy both requirements** can be used.

### 10.3. Referencing the Record's Type Variable from a Static Context

```java
// INTENTIONALLY INVALID:
record InvalidStatic<T>(T value) {
    static T fallback;
}
```

`T` is tied to the type parameter of an instance and cannot be used as the type of a `static` field. If you need a general static factory, declare its **own** type parameter on the method:

```java
record Factory<T>(T value) {
    static <U> Factory<U> of(U value) {
        return new Factory<>(value);
    }
}
```

### 10.4. Adding Separate Type Parameters to a Canonical Constructor

```java
// INTENTIONALLY INVALID:
record InvalidGeneric<T>(T value) {
    <U> InvalidGeneric(T value) {
        this.value = value;
    }
}
```

A canonical constructor **must not declare its own type variables**. The compiler reports `canonical constructor must not declare type variables`. Fix by using `InvalidGeneric(T value) { this.value = value; }` or the compact form `InvalidGeneric { ... }`.

### 10.5. Confusing Generic Bounds with Value Validation

`record Amount<T extends Number>(T value) {}` allows `new Amount<Integer>(-1)` and `new Amount<Integer>(null)` at the type level if there are no additional checks. A bound does not automatically reject `null`, check for negative numbers, or turn mutable data into immutable data. Validate business contracts in the constructor.

### 10.6. Trying to Check `instanceof Box<String>`

```java
// INTENTIONALLY INVALID:
// if (obj instanceof Box<String>) { ... }
```

The type argument `String` is not reifiable at runtime. Use `obj instanceof Box<?>` to recognize the general record type, and then inspect the component as needed, or pass type information explicitly through the API.

## 11. Comprehension Check Exercises

**Question 1.** Can `Box<Integer>` be assigned directly to a `Box<Number>` variable? Why or why not?

**Answer:** No. Generics are invariant. If you only want to read numeric types, consider `Box<? extends Number>`.

**Question 2.** In `record Choice<T extends CharSequence>(T text) {}`, is `Choice<String>` valid, and can `text.length()` be called inside the record?

**Answer:** Yes. `String` implements `CharSequence`, so the bound allows calling `length()`. However, `Choice<Integer>` does not satisfy the bound.

**Question 3.** Given `record Pair<K, V>(K key, V value) {}`, does `Pair<String, Integer>` create a different runtime class from `Pair<Long, String>`?

**Answer:** No. Generic records are type-checked differently at the source level by the compiler, but at runtime they share the same `Pair` class due to type erasure.

**Question 4.** Why use `T extends Number & Comparable<T>` instead of only `T extends Number` when `compareTo` is needed?

**Answer:** `Number` does not guarantee that every subtype has `compareTo`; adding `Comparable<T>` ensures the appropriate comparison method exists at the type level.

**Question 5.** Does `record Snapshot<E>(List<E> elements) { Snapshot { elements = List.copyOf(elements); } }` make every element of type `E` deeply immutable?

**Answer:** No. `List.copyOf` creates an unmodifiable list and performs a shallow copy; elements of type `E` can still be mutable.

**Question 6.** Why is `record Box<T>(T value) { static <U> Box<U> of(U x) { return new Box<>(x); } }` valid even though `static T defaultValue;` is invalid?

**Answer:** `<U>` is declared separately right on the static method, so it exists within the method's scope; `T` is the generic record's type variable and cannot be used directly in a static context.

## 12. Generic Record Design Checklist

- [ ] Place type parameters `<T>`, `<K, V>` **after the record name** and **before the header**.
- [ ] Choose the lowest bound that still satisfies the required operations; do not add `Number`/`Comparable` just to "restrict" when there is no need.
- [ ] With multiple bounds, the class (if any) must come before interfaces; verify that the bounds are compatible.
- [ ] Use the diamond `<>` or a dedicated generic static factory so the compiler can infer types properly.
- [ ] Avoid raw types and unchecked casts. Use wildcards when an API needs to accept multiple related type arguments.
- [ ] Remember that generics do not accept primitive type arguments; use wrappers when needed.
- [ ] Do not assume an object's type arguments are available at runtime; consider type erasure when working with reflection or serialization.
- [ ] Perform separate runtime data checks: `null`, ordering, valid values, mutable references, and defensive copying.
- [ ] Do not use the record's type variable directly in a static context; declare `<U>` on static methods if needed.
- [ ] Constructors, fields, and accessors must still follow general record rules, even when the record is generic.

## Applicable Official Documentation

- [Java Language Specification, Java SE 27 — Chapter 8, `8.10 Record Classes](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.10): record syntax with `TypeParameters`, component fields, accessors, and constructors.
- [Java Language Specification, Java SE 27 — Chapter 4, `4.4 Type Variables](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-4.html#jls-4.4): type constraints with `extends`, multiple bounds, and ordering.
- [Java Language Specification, Java SE 27 — Chapter 4, `4.5–`4.8](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-4.html#jls-4.5): parameterized types, wildcards, type erasure, and raw types.
- [Oracle — Record Classes (Java 17)](https://docs.oracle.com/en/java/javase/17/language/records.html): guide to records as a finalized feature, with constructors and implicitly generated members.
